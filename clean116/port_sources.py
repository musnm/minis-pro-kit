#!/usr/bin/env python3
"""Assemble the original functional delta on the pinned official 1.16 checkout."""
from pathlib import Path
import json
import os
import subprocess
import sys

UPSTREAM = '91901db77349579890c2449d607a19e93caf5274'
root = Path.cwd()
app, pro = root / 'app', root / 'pro-donor'
reports = root / 'reports' / os.environ.get('GITHUB_RUN_ID', 'local')
reports.mkdir(parents=True, exist_ok=True)


def run(*args, cwd=app, check=True):
    p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if check and p.returncode:
        raise RuntimeError(' '.join(map(str, args)) + '\n' + p.stdout.decode(errors='replace'))
    return p


def git_bytes(ref, path):
    return run('git', 'show', f'{ref}:{path}').stdout


assert run('git', 'rev-parse', 'HEAD').stdout.decode().strip() == UPSTREAM
run('git', 'config', 'user.name', 'OpenMinis build')
run('git', 'config', 'user.email', 'build@localhost')
run('git', 'fetch', '--no-tags', 'origin', 'refs/tags/1.15:refs/tags/1.15')
base = run('git', 'rev-parse', '1.15^{commit}').stdout.decode().strip()
assert base.startswith('6eda552'), base
run('git', 'worktree', 'add', '--detach', str(pro), base)
patch = root / 'pro-input/feature.patch'
run('git', 'apply', '--binary', '--whitespace=nowarn', '--include=src/ios/*', '--include=deps/spm/*', '--include=deps/build_ish.sh', str(patch), cwd=pro)
about = 'src/ios/Views/Settings/AboutView.swift'
(pro / about).write_bytes(git_bytes(base, about))
(pro / 'src/ios/Resources/minis-pro-contributor.jpg').unlink(missing_ok=True)
pbx = pro / 'src/ios/Minis.xcodeproj/project.pbxproj'
pbx.write_text('\n'.join(line for line in pbx.read_text().split('\n') if 'minis-pro-contributor' not in line))
for folder in (pro / 'src/ios', pro / 'deps/spm'):
    for path in folder.rglob('*'):
        if not path.is_file():
            continue
        try:
            value = path.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        if 'Minis Pro' in value:
            path.write_text(value.replace('Minis Pro', 'Minis'))
for name in ('normalize_compat.py', 'adapt_donor.py'):
    args = [str(app), str(pro), base, str(reports)] if name == 'normalize_compat.py' else [str(app), str(pro), UPSTREAM, str(reports)]
    subprocess.run([sys.executable, str(root / 'kit/clean116' / name), *args], check=True)
run('git', 'add', '-A', cwd=pro)
run('git', '-c', 'user.name=OpenMinis build', '-c', 'user.email=build@localhost', 'commit', '-qm', 'Original Pro functional donor', cwd=pro)
donor = run('git', 'rev-parse', 'HEAD', cwd=pro).stdout.decode().strip()
run('git', 'config', 'merge.conflictStyle', 'diff3')
merge = run('git', 'merge', '--no-commit', '--no-ff', donor, check=False)
(reports / 'merge.txt').write_bytes(merge.stdout)
resolver = root / 'kit/clean116/resolve_sources.py'
if resolver.exists():
    subprocess.run([sys.executable, str(resolver), str(app), str(pro), UPSTREAM, str(reports)], check=True)
conflicts = run('git', 'diff', '--name-only', '--diff-filter=U').stdout.decode().splitlines()
summary = {'official': UPSTREAM, 'patch_base': base, 'pro_input': run('git', 'rev-parse', 'HEAD', cwd=root / 'pro-input').stdout.decode().strip(), 'modkit_input': run('git', 'rev-parse', 'HEAD', cwd=root / 'modkit').stdout.decode().strip(), 'conflicts': conflicts, 'status': 'merge-conflicts' if conflicts else 'source-merged', 'device_validation': 'not-run'}
for rel in conflicts:
    path = app / rel
    out = reports / 'conflicts' / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        try:
            path.read_text()
            out.write_bytes(path.read_bytes())
        except UnicodeDecodeError:
            pass
    (out.parent / (out.name + '.diff.txt')).write_bytes(run('git', 'diff', '--cc', '--', rel, check=False).stdout)
for rel in run('git', 'diff', '--name-only', base, donor).stdout.decode().splitlines():
    if not rel.startswith('src/ios/') or not rel.endswith(('.swift', '.m', '.h')):
        continue
    out = reports / 'pro-delta' / (rel + '.patch')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(run('git', 'diff', '--unified=3', base, donor, '--', rel).stdout)
(reports / 'changed-paths.txt').write_bytes(run('git', 'diff', '--name-status', base, donor).stdout)
(reports / 'summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n')
print(json.dumps(summary, indent=2, ensure_ascii=False))
if conflicts:
    raise SystemExit(2)
# Do not claim that a source merge proves compilation or on-device behavior.
print('Source merge complete; integration/build/device checks remain pending.')
