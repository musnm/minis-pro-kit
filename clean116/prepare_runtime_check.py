#!/usr/bin/env python3
"""Prepare an isolated Simulator build of the actual pinned merged app."""
from pathlib import Path
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
import tarfile
import xml.etree.ElementTree as ET

root = Path.cwd()
app = root / 'app'
ios = app / 'src/ios'
kit = root / 'kit'
report = root / 'reports'
report.mkdir(exist_ok=True)

def run(*args, cwd=app):
    subprocess.run(list(map(str, args)), cwd=cwd, check=True)

assert subprocess.check_output(['git', '-C', str(app), 'rev-parse', 'HEAD'], text=True).strip() == '91901db77349579890c2449d607a19e93caf5274'
archive = root / 'source-payload/ported-source.tar.gz'
with tarfile.open(archive) as stream:
    for member in stream.getmembers():
        path = Path(member.name)
        if path.is_absolute() or '..' in path.parts:
            raise SystemExit('Unsafe source archive member: ' + member.name)
    stream.extractall(app, filter='data')
run('python3', kit / 'clean116/launch_runtime_fixups.py', app)
run('python3', kit / 'clean116/check_persona_defaults.py', app)

# Ordinary Simulator execution; no device install or private host privileges.
for path in ios.rglob('*.entitlements'):
    if path.name == 'Minis-TrollStore.entitlements':
        continue
    groups = plistlib.loads(path.read_bytes()).get('com.apple.security.application-groups')
    path.write_bytes(plistlib.dumps({'com.apple.security.application-groups': groups} if groups else {}))
# The pinned UI test template requires 26.2 although the app targets 16.0.
# This isolated runner has iOS 18.5; change only the disposable UI test target.
project = ios / 'Minis.xcodeproj/project.pbxproj'
project_text = project.read_text()
ui_config_count = 0
def ui_deployment(match):
    global ui_config_count
    block = match[0]
    if 'PRODUCT_BUNDLE_IDENTIFIER = com.openminis.MinisUITests;' not in block:
        return block
n    ui_config_count += 1
    assert block.count('IPHONEOS_DEPLOYMENT_TARGET = 26.2;') == 1
    return block.replace('IPHONEOS_DEPLOYMENT_TARGET = 26.2;', 'IPHONEOS_DEPLOYMENT_TARGET = 18.5;', 1)
project_text = re.sub(r'^\t\t\w+ /\*[^\n]+\*/ = \{\n\s*isa = XCBuildConfiguration;.*?^\t\t\};', ui_deployment, project_text, flags=re.M | re.S)
assert ui_config_count == 3, ui_config_count
project.write_text(project_text)
schemes = ios / 'Minis.xcodeproj/xcshareddata/xcschemes'
scheme = ET.parse(schemes / 'Minis.xcscheme')
testables = scheme.getroot().find('TestAction/Testables')
for entry in list(testables):
    reference = entry.find('BuildableReference')
    if reference is None or reference.get('BlueprintName') != 'MinisUITests':
        testables.remove(entry)
scheme.getroot().find('TestAction').set('buildConfiguration', 'Release')
scheme.write(schemes / 'MinisLaunchCheck.xcscheme', encoding='UTF-8', xml_declaration=True)
tests = ios / 'MinisUITests'
if tests.exists():
    shutil.rmtree(tests)
tests.mkdir()
shutil.copyfile(kit / 'clean116/ProviderLaunchUITests.swift', tests / 'ProviderLaunchUITests.swift')
test_file = tests / 'ProviderLaunchUITests.swift'
test_source = test_file.read_text()
assert test_source.endswith('}' + chr(10))
test_file.write_text(test_source[:-2] + (kit / 'clean116/SettingsNavigationRegression.swift').read_text() + '}' + chr(10))
shutil.copyfile(ios / 'Configs/ProviderCustomization.xcconfig.example', ios / 'Configs/ProviderCustomization.xcconfig')
run('git', 'submodule', 'update', '--init', '--recursive', '--depth', '1', '--', 'deps/ish')
assert subprocess.check_output(['git', '-C', str(app / 'deps/ish'), 'rev-parse', 'HEAD'], text=True).strip() == '8a61cd5d3a6e226d6a56cfd556123b8658225f69'
run('git', 'apply', '--check', root / 'pro-input/ish-jit.patch', cwd=app / 'deps/ish')
run('git', 'apply', root / 'pro-input/ish-jit.patch', cwd=app / 'deps/ish')
# Build the actual Simulator libraries, not host-side fakefsify.
tools = app / 'deps/ish/tools/meson.build'
text = tools.read_text()
anchor = "libarchive = dependency('libarchive', required: false)"
if text.count(anchor) != 1:
    raise SystemExit('Unexpected pinned iSH host-tools anchor')
head, tail = text.split(anchor, 1)
tools.write_text(head + 'if not meson.is_cross_build()\n' + '\n'.join('    ' + line for line in (anchor + tail).splitlines()) + '\nendif\n')
build = app / 'deps/build_ish.sh'
text = build.read_text()
old = "c = ['clang', '-arch', 'arm64', '-isysroot', '$IOS_SDK', '$MIN_VERSION_FLAG']"
new = "c = ['$(xcrun --find clang)', '-arch', 'arm64', '-isysroot', '$IOS_SDK', '$MIN_VERSION_FLAG']"
if text.count(old) != 1:
    raise SystemExit('Unexpected pinned iSH compiler anchor')
build.write_text(text.replace(old, new, 1))
linker = Path(subprocess.check_output(['brew', '--prefix', 'lld'], text=True).strip()) / 'bin/ld.lld'
vdso = app / 'deps/ish/vdso/arm64/meson.build'
text = vdso.read_text()
if '-fuse-ld=lld' not in text:
    raise SystemExit('Unexpected pinned VDSO linker anchor')
vdso.write_text(text.replace('-fuse-ld=lld', '--ld-path=' + str(linker)))
for path in (app / 'deps').rglob('*'):
    if path.is_file() and (path.suffix == '.sh' or path.name in {'configure', 'config.guess', 'config.sub', 'depcomp', 'install-sh', 'missing', 'ltmain.sh', 'compile'}):
        path.chmod(path.stat().st_mode | 0o111)
(report / 'runtime-check-inputs.json').write_text(json.dumps({
    'official': '91901db77349579890c2449d607a19e93caf5274',
    'source_run': os.environ['SOURCE_RUN'],
    'source_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
    'scope': 'actual merged app; provider lifecycle, settings back navigation and empty persona defaults',
    'device_validation': 'not-run',
}, indent=2) + '\n')
print('Prepared actual merged app for isolated Simulator runtime check')
