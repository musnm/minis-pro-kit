#!/usr/bin/env python3
"""Use the Intel runner's preinstalled LLVM; never build Homebrew upgrades from source."""
import os
import pathlib
import shutil
import subprocess


def run(args, timeout=600):
    print('+', ' '.join(map(str, args)), flush=True)
    return subprocess.run(args, check=True, timeout=timeout)


os.environ['HOMEBREW_NO_AUTO_UPDATE'] = '1'
os.environ['HOMEBREW_NO_INSTALL_CLEANUP'] = '1'
run(['brew', 'list', '--versions'], 30)
prefix = pathlib.Path(subprocess.check_output(['brew', '--prefix'], text=True).strip())
for tool in ['meson', 'ninja']:
    if not shutil.which(tool):
        run(['python3', '-m', 'pip', 'install', '--user', '--break-system-packages', tool])
user_bin = pathlib.Path(subprocess.check_output(['python3', '-m', 'site', '--user-base'], text=True).strip()) / 'bin'
os.environ['PATH'] = str(user_bin) + os.pathsep + os.environ['PATH']
with open(os.environ['GITHUB_PATH'], 'a') as stream:
    stream.write(str(user_bin) + '\n')
candidates = [prefix / 'opt/llvm', *sorted((prefix / 'opt').glob('llvm@*'), reverse=True)]
llvm = next((p for p in candidates if (p / 'bin/clang').is_file() and (p / 'bin/ld.lld').is_file()), None)
if llvm is None:
    run(['brew', 'install', '--force-bottle', 'llvm@20'])
    llvm = prefix / 'opt/llvm@20'
if not (prefix / 'opt/libarchive/lib/libarchive.dylib').is_file():
    run(['brew', 'install', '--force-bottle', 'libarchive'])
if not shutil.which('pkg-config'):
    run(['brew', 'install', '--force-bottle', 'pkgconf'])
with open(os.environ['GITHUB_PATH'], 'a') as stream:
    stream.write(str(llvm / 'bin') + '\n')
os.environ['PATH'] = str(llvm / 'bin') + os.pathsep + os.environ['PATH']
source = pathlib.Path('app/deps/build_ish.sh')
source.write_text(source.read_text().replace('"/usr/local/opt/llvm/bin/clang"', '"/usr/local/opt/llvm/bin/clang" "' + str(llvm / 'bin/clang') + '"'))
for args in [['meson', '--version'], ['ninja', '--version'], ['go', 'version'], [str(llvm / 'bin/clang'), '--version']]:
    run(args, 30)
