#!/usr/bin/env python3
"""Use the Intel image's existing LLVM; build only the missing native libarchive."""
import os
import pathlib
import shutil
import subprocess
import tarfile
import sys
import traceback


def annotate_exception(kind, value, tb):
    message = ''.join(traceback.format_exception(kind, value, tb))
    message = message.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
    print('::error title=Build tool preparation failed::' + message, flush=True)
    sys.__excepthook__(kind, value, tb)


sys.excepthook = annotate_exception


def run(args, timeout=600):
    print('+', ' '.join(map(str, args)), flush=True)
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    print(result.stdout, end='', flush=True)
    if result.returncode:
        message = '\n'.join(result.stdout.splitlines()[-30:])
        message = message.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
        print('::error title=Native tool command failed::' + message, flush=True)
        result.check_returncode()
    return result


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
archive = prefix / 'opt/libarchive'
if not (archive / 'lib/libarchive.dylib').is_file():
    temp = pathlib.Path(os.environ['RUNNER_TEMP'])
    download = temp / 'libarchive-3.7.7.tar.xz'
    run(['curl', '-fL', '--retry', '3', '--connect-timeout', '20', '--max-time', '180', '-o', str(download), 'https://www.libarchive.org/downloads/libarchive-3.7.7.tar.xz'], 200)
    with tarfile.open(download) as source:
        source.extractall(temp, filter='data')
    source = temp / 'libarchive-3.7.7'
    build = temp / 'libarchive-build'
    archive = temp / 'libarchive-native'
    run(['cmake', '-S', str(source), '-B', str(build), '-G', 'Ninja', '-DCMAKE_POLICY_VERSION_MINIMUM=3.5', '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_INSTALL_PREFIX=' + str(archive), '-DENABLE_TEST=OFF', '-DENABLE_TAR=OFF', '-DENABLE_CPIO=OFF', '-DENABLE_CAT=OFF', '-DENABLE_OPENSSL=OFF', '-DENABLE_MBEDTLS=OFF', '-DENABLE_NETTLE=OFF', '-DENABLE_LIBB2=OFF', '-DENABLE_LZMA=OFF', '-DENABLE_LZ4=OFF', '-DENABLE_ZSTD=OFF', '-DENABLE_BZip2=OFF', '-DENABLE_LIBXML2=OFF', '-DENABLE_EXPAT=OFF'])
    run(['cmake', '--build', str(build), '--parallel', '3'])
    run(['cmake', '--install', str(build)])
if not shutil.which('pkg-config'):
    run(['brew', 'install', '--force-bottle', 'pkgconf'])
with open(os.environ['GITHUB_PATH'], 'a') as stream:
    stream.write(str(llvm / 'bin') + '\n')
with open(os.environ['GITHUB_ENV'], 'a') as stream:
    stream.write('PKG_CONFIG_PATH=' + str(archive / 'lib/pkgconfig') + '\n')
os.environ['PATH'] = str(llvm / 'bin') + os.pathsep + os.environ['PATH']
source = pathlib.Path('app/deps/build_ish.sh')
source.write_text(source.read_text().replace('"/usr/local/opt/llvm/bin/clang"', '"/usr/local/opt/llvm/bin/clang" "' + str(llvm / 'bin/clang') + '"'))
source = pathlib.Path('app/deps/prepare_alpine_rootfs.sh')
source.write_text(source.read_text().replace('for dir in ', 'for dir in "' + str(archive) + '" '))
for args in [['meson', '--version'], ['ninja', '--version'], ['go', 'version'], [str(llvm / 'bin/clang'), '--version']]:
    run(args, 30)
