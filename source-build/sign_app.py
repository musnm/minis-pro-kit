#!/usr/bin/env python3
"""Ad-hoc sign bundles without iOS launch-prohibited entitlements."""
from pathlib import Path
import argparse
import json
import plistlib
import subprocess
import tempfile

p = argparse.ArgumentParser()
p.add_argument('--app', type=Path, required=True)
p.add_argument('--source', type=Path, required=True)
p.add_argument('--report', type=Path, required=True)
a = p.parse_args()
ios = a.source / 'src/ios'
required = ('platform-application', 'com.apple.private.security.no-sandbox',
            'com.apple.security.cs.allow-jit',
            'com.apple.security.cs.allow-unsigned-executable-memory',
            'com.apple.security.cs.disable-library-validation', 'get-task-allow',
            'com.apple.developer.kernel.increased-memory-limit')
# These cause process-launch termination on iOS 15+ A12+, even in TrollStore.
# https://github.com/opa334/TrollStore#banned-entitlements
banned = ('com.apple.private.cs.debugger', 'dynamic-codesigning',
          'com.apple.private.skip-library-validation')


def read(path):
    return plistlib.loads(path.read_bytes())


def sign(path, ent=None):
    cmd = ['codesign', '--force', '--sign', '-', '--timestamp=none']
    if ent is not None:
        for key in banned:
            ent.pop(key, None)
        f = Path(tmp) / 'entitlements.plist'
        f.write_bytes(plistlib.dumps(ent))
        cmd += ['--entitlements', str(f), '--generate-entitlement-der']
    subprocess.run(cmd + [str(path)], check=True)


# Normal ad-hoc signing only. JIT permissions remain subject to the OS; the
# existing debugger activation route is retained, not a protection bypass.
records = []
with tempfile.TemporaryDirectory() as tmp:
    for fw in sorted(a.app.rglob('*.framework'), key=lambda x: len(x.parts), reverse=True):
        sign(fw)
    for lib in sorted(a.app.rglob('*.dylib')):
        if '.framework' not in str(lib.relative_to(a.app)):
            sign(lib)
    for ext in sorted(a.app.glob('PlugIns/*.appex')):
        info = read(ext / 'Info.plist')
        bid = info['CFBundleIdentifier']
        matches = []
        for path in ios.rglob('*.entitlements'):
            if path.name == 'Minis-TrollStore.entitlements':
                continue
            names = {'MinisShare.appex': 'ShareExtension', 'MinisFileProvider.appex': 'FileProvider', 'AgentWidgetExtension.appex': 'AgentWidget'}
            if names.get(ext.name) in path.parts:
                matches.append(path)
        if len(matches) != 1:
            raise SystemExit(f'{ext.name}: expected one entitlement source, got {matches}')
        ent = read(matches[0])
        ent.update({'application-identifier': 'TROLLTROLL.' + bid,
                    'com.apple.developer.team-identifier': 'TROLLTROLL',
                    'get-task-allow': True,
                    'keychain-access-groups': ['TROLLTROLL.' + bid]})
        sign(ext, ent)
        records.append((ext, ent))
    ent = read(ios / 'Minis.entitlements')
    troll = read(ios / 'Minis-TrollStore.entitlements')
    for key in required:
        assert troll.get(key) is True, key
    for key, value in troll.items():
        if isinstance(value, list):
            ent[key] = sorted(set(ent.get(key, [])) | set(value))
        else:
            ent[key] = value
    info = read(a.app / 'Info.plist')
    bid = info['CFBundleIdentifier']
    ent.update({'application-identifier': 'TROLLTROLL.' + bid,
                'com.apple.developer.team-identifier': 'TROLLTROLL',
                'keychain-access-groups': ['TROLLTROLL.' + bid]})
    assert 'group.com.openminis.app' in ent['com.apple.security.application-groups']
    sign(a.app, ent)
    records.append((a.app, ent))
    report = []
    for bundle, expected in records:
        actual = plistlib.loads(subprocess.check_output(['codesign', '-d', '--entitlements', ':-', str(bundle)], stderr=subprocess.DEVNULL))
        assert not set(banned).intersection(actual), (bundle.name, 'launch-prohibited entitlement')
        for key, value in expected.items():
            assert actual.get(key) == value, (bundle.name, key, actual.get(key), value)
        subprocess.run(['codesign', '--verify', '--strict', str(bundle)], check=True)
        report.append({'bundle': bundle.name, 'entitlements': actual})
    a.report.parent.mkdir(parents=True, exist_ok=True)
    a.report.write_text(json.dumps({'signatures': report, 'banned_entitlements': list(banned), 'banned_entitlements_absent': True, 'device_jit_validation': 'not-run'}, indent=2) + '\n')
print('PASS: signatures match the launch-safe entitlement set; no prohibited entitlement in any app or extension')
