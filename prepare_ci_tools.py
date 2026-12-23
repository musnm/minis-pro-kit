#!/usr/bin/env python3
import hashlib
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
temp = pathlib.Path(os.environ['RUNNER_TEMP'])
for tool in ['meson', 'ninja']:
    if not shutil.which(tool):
        run(['python3', '-m', 'pip', 'install', '--user', '--break-system-packages', tool])
user_bin = pathlib.Path(subprocess.check_output(['python3', '-m', 'site', '--user-base'], text=True).strip()) / 'bin'
os.environ['PATH'] = str(user_bin) + os.pathsep + os.environ['PATH']
candidates = [prefix / 'opt/llvm@20', prefix / 'opt/llvm', *sorted((prefix / 'opt').glob('llvm@*'), reverse=True)]
llvm = next((p for p in candidates if (p / 'bin/clang').is_file()), None)
if llvm is None:
    run(['brew', 'install', '--force-bottle', 'llvm@20'])
    llvm = prefix / 'opt/llvm@20'
linkers = [llvm / 'bin/ld.lld', prefix / 'opt/lld@20/bin/ld.lld', prefix / 'opt/lld/bin/ld.lld']
lld = next((p for p in linkers if p.is_file()), None)
if lld is None:
    run(['brew', 'fetch', '--bottle-tag=sonoma', 'lld@20'], 240)
    bottle = pathlib.Path(subprocess.check_output(['brew', '--cache', '--bottle-tag=sonoma', 'lld@20'], text=True).strip())
    expected = 'd4a01c675382bd918542b3a035a8731dd338c94cf1d67769fa2aa5cc84ef4a15'
    assert hashlib.sha256(bottle.read_bytes()).hexdigest() == expected, 'LLD bottle checksum mismatch'
    destination = temp / 'lld20-bottle'
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(bottle) as source:
        source.extractall(destination, filter='data')
    found = list(destination.glob('lld@20/*/bin/ld.lld'))
    assert len(found) == 1, 'Expected one ELF linker in LLD bottle: ' + str(found)
    lld = found[0]
    binaries = [lld.resolve(), *sorted(lld.parent.parent.joinpath('lib').glob('*.dylib'))]
    for binary in binaries:
        dependencies = run(['otool', '-L', str(binary)], 30).stdout.splitlines()[1:]
        for dependency in dependencies:
            original = dependency.strip().split(' (compatibility version', 1)[0]
            relocated = original.replace('@@HOMEBREW_PREFIX@@', str(prefix)).replace('@@HOMEBREW_CELLAR@@', str(prefix / 'Cellar'))
            if relocated != original:
                run(['install_name_tool', '-change', original, relocated, str(binary)], 30)
assert lld.is_file(), 'ELF linker was not installed: ' + str(lld)
run([str(lld), '--version'], 30)
archive = prefix / 'opt/libarchive'
if not (archive / 'lib/libarchive.dylib').is_file():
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
    stream.write(str(user_bin) + '\n' + str(llvm / 'bin') + '\n' + str(lld.parent) + '\n')
with open(os.environ['GITHUB_ENV'], 'a') as stream:
    stream.write('PKG_CONFIG_PATH=' + str(archive / 'lib/pkgconfig') + '\n')
os.environ['PATH'] = str(llvm / 'bin') + os.pathsep + str(lld.parent) + os.pathsep + os.environ['PATH']
source = pathlib.Path('app/deps/build_ish.sh')
source.write_text(source.read_text().replace('"/usr/local/opt/llvm/bin/clang"', '"/usr/local/opt/llvm/bin/clang" "' + str(llvm / 'bin/clang') + '"'))
source = pathlib.Path('app/deps/prepare_alpine_rootfs.sh')
text = source.read_text().replace('for dir in ', 'for dir in "' + str(archive) + '" ')
assert text.count('-Dguest_arch=arm64') == 1
text = text.replace('-Dguest_arch=arm64', '-Dguest_arch=x86')
source.write_text(text)
for arch in ['arm64', 'x86']:
    source = pathlib.Path('app/deps/ish/vdso') / arch / 'meson.build'
    text = source.read_text()
    text = text.replace("clang = find_program(", "clang = find_program('" + str(llvm / 'bin/clang') + "', ", 1)
    assert text.count("'-fuse-ld=lld'") == 1
    text = text.replace("'-fuse-ld=lld'", "'-fuse-ld=" + str(lld) + "'")
    source.write_text(text)
for args in [['meson', '--version'], ['ninja', '--version'], ['go', 'version'], [str(llvm / 'bin/clang'), '--version']]:
    run(args, 30)

# Resolve syntax left by the 1.15 compatibility / 1.16 source merge.
repairs = [
    ('Agent/Background/BackgroundKeepAliveManager.swift', [(
        '''        UNUserNotificationCenter.current().setBadgeCount(total) { err in
            if let err {
                logger.error("[Badge] setBadgeCount failed: \\(err.localizedDescription)")
            }
        } else {''',
        '''        if #available(iOS 16.0, *) {
            UNUserNotificationCenter.current().setBadgeCount(total) { err in
                if let err {
                    logger.error("[Badge] setBadgeCount failed: \\(err.localizedDescription)")
                }
            }
        } else {''')]),
    ('Views/Skills/SkillsManagementView.swift', [(
        '            }, alignment: .bottom)\n            .navigationTitle(fileName)',
        '            }\n            .navigationTitle(fileName)')]),
    ('Views/ContentView/ContentView+SectionHeaders.swift', [(
        '                    }, alignment: .bottomTrailing)\n                    .overlay(Group {',
        '                    }\n                    .overlay(Group {')]),
    ('Views/Chat/ScheduledTaskDetailView.swift', [(
        '        }, alignment: .bottom)\n        .compatTask { await store.load() }',
        '        }\n        .compatTask { await store.load() }')]),
    ('Views/ContentView/Sidebar/SessionRow.swift', [(
        '                }\n                .animation(reduceMotion ? .easeInOut(duration: 0.15)',
        '                }, alignment: .topTrailing)\n                .animation(reduceMotion ? .easeInOut(duration: 0.15)')]),
    ('Views/Chat/Media/ImagePreview.swift', [(
        '                .padding(.top, 2)\n            }\n            .task {',
        '                .padding(.top, 2)\n            }, alignment: .topLeading)\n            .task {')]),
    ('Agent/Chat/AIChatViewModel+ConcurrentTools.swift', [(
        'executeCommand(command, timeout: timeout) { [weak self] line in',
        'executeCommand(command, timeout: timeout, lineCallback: { [weak self] line in'),
        ('import Foundation\n', 'import Foundation\nimport UIKit\n')]),
    ('Views/Chat/OffloadPermissionDialog.swift', [(
        '''                    header

                        Text("Permission Request")
                            .font(.title3.bold())

                        Text("The agent wants to use **\\(request.commandName)**")
                            .font(.subheadline)
                            .foregroundStyle(.secondary)
                            .multilineTextAlignment(.center)
                    }
                    .padding(.top, 24)
                    .padding(.bottom, 16)
''',
        '                    header\n'), (
        '''                    if !request.description.isEmpty {
                        Text(request.description)
                            .font(.footnote)
                            .foregroundColor(.secondary)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(.horizontal, 20)
                    }
''', '')]),
]
swift_sources = []
for relative, replacements in repairs:
    source = pathlib.Path('app/src/ios') / relative
    text = source.read_text()
    for old, new in replacements:
        assert text.count(old) == 1, 'Expected one merge repair site: ' + relative
        text = text.replace(old, new, 1)
    source.write_text(text)
    swift_sources.append(str(source))
run(['xcrun', 'swiftc', '-frontend', '-parse', *swift_sources], 120)
