#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,os,subprocess,tarfile,urllib.request
root=Path.cwd();app=root/'app';report=root/'out';report.mkdir(exist_ok=True)
def patch_host_rootfs_compat(script):
    """Adapt only host-side fakefsify configuration for an Intel runner.

    fakefsify is the only artifact needed here. The pinned Meson project also
    configures an x86 guest VDSO, which needs Homebrew LLD but is unrelated to
    fakefsify and is not shipped. Replace that target with a host-only stub.
    Use Apple's macOS SDK libarchive linker stub and host compatibility headers
    to build fakefsify. The Alpine payload itself remains aarch64.
    """
    text=script.read_text()
    old='            -Dguest_arch=arm64\n'
    new='            -Dguest_arch=x86\n'
    if text.count(old) != 1:
        raise RuntimeError('unexpected rootfs guest_arch setting count')
    script.write_text(text.replace(old,new))
    ish=script.parent/'ish'
    vdso=ish/'vdso/x86/meson.build'
    if not vdso.is_file():
        raise RuntimeError('pinned x86 VDSO Meson file is missing')
    original=vdso.read_text()
    if 'fuse-ld=lld' not in original or 'custom_target' not in original:
        raise RuntimeError('unexpected pinned x86 VDSO Meson file')
    vdso.write_text("""# Host-only fakefsify assembly does not need the guest x86 VDSO.\nvdso = custom_target('vdso-host-stub',\n    output: 'libvdso.so.elf',\n    command: ['touch', '@OUTPUT@'])\n""")
    subprocess.run(['python3', str(Path(__file__).with_name('prepare_host_libarchive_headers.py')), str(script.parent.parent)], check=True)
    tools=ish/'tools/meson.build'
    tool_text=tools.read_text()
    marker="libarchive = dependency('libarchive', required: false)\n"
    sdk_setup="""# Apple moved system libarchive into the macOS SDK linker stubs.\nmacos_sdk = run_command('xcrun', '--sdk', 'macosx', '--show-sdk-path', check: true).stdout().strip()\nlibarchive = dependency('libarchive', required: false)\n"""
    if tool_text.count(marker) != 1:
        raise RuntimeError('unexpected libarchive dependency marker count')
    tool_text=tool_text.replace(marker,sdk_setup)
    old="""        # Apple Silicon Homebrew\n        libarchive_lib = cc.find_library('archive', dirs: ['/opt/homebrew/opt/libarchive/lib'], required: false)\n        if libarchive_lib.found()\n            libarchive = declare_dependency(dependencies: [libarchive_lib], include_directories: include_directories(['/opt/homebrew/opt/libarchive/include']))\n        endif\n"""
    new="""        # Apple Silicon Homebrew\n        libarchive_lib = cc.find_library('archive', dirs: ['/opt/homebrew/opt/libarchive/lib'], required: false)\n        if libarchive_lib.found()\n            libarchive = declare_dependency(dependencies: [libarchive_lib], include_directories: include_directories(['/opt/homebrew/opt/libarchive/include']))\n        else\n            # Intel macOS runners expose Apple's system libarchive as an SDK stub.\n            # Pass the SDK linker path explicitly: Apple clang's find_library\n            # rejects this .tbd in some Xcode 26 SDKs even though -larchive works.\n            libarchive = declare_dependency(\n                link_args: ['-L' + macos_sdk / 'usr/lib', '-larchive'],\n                include_directories: include_directories([macos_sdk / 'usr/include']))\n        endif\n"""
    if tool_text.count(old) != 1:
        raise RuntimeError('unexpected libarchive Homebrew fallback block count')
    tools.write_text(tool_text.replace(old,new))
    print('Selected host fakefsify build without guest VDSO and with SDK libarchive', flush=True)
def patch_system_libarchive_stub(script):
    """Let the upstream host prerequisite check find Apple's selected SDK."""
    text=script.read_text()
    old='    # Check for libarchive\n'
    new='''    # Apple's host libarchive linker stub lives in the macOS SDK.\n    local MACOS_SDK\n    MACOS_SDK="$(xcrun --sdk macosx --show-sdk-path)"\n    # Check for libarchive\n'''
    if text.count(old) != 1:
        raise RuntimeError('unexpected libarchive prerequisite marker count')
    text=text.replace(old,new)
    old='for dir in "/opt/homebrew/opt/libarchive" "/usr/local/opt/libarchive" "/usr"; do'
    new='for dir in "/opt/homebrew/opt/libarchive" "/usr/local/opt/libarchive" "/usr" "$MACOS_SDK/usr"; do'
    if text.count(old) != 1:
        raise RuntimeError('unexpected libarchive directory check count')
    text=text.replace(old,new)
    old='if [ -f "$dir/lib/libarchive.dylib" ] || [ -f "$dir/lib/libarchive.a" ] || [ -f "$dir/lib/libarchive.so" ]; then'
    new='if [ -f "$dir/lib/libarchive.dylib" ] || [ -f "$dir/lib/libarchive.a" ] || [ -f "$dir/lib/libarchive.so" ] || [ -f "$dir/lib/libarchive.tbd" ]; then'
    if text.count(old) != 1:
        raise RuntimeError('unexpected libarchive prerequisite check count')
    script.write_text(text.replace(old,new))
    print('Added selected macOS SDK to host libarchive prerequisite check', flush=True)
repo=os.environ['GITHUB_REPOSITORY'];run=os.environ['NATIVE_RUN']
req=urllib.request.Request('https://api.github.com/repos/'+repo+'/actions/runs/'+run,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'})
with urllib.request.urlopen(req,timeout=60) as response: evidence=json.load(response)
assert evidence['conclusion']=='success' and evidence['path']=='.github/workflows/clean116-native.yml',evidence
native=root/'native-payload/native-deps.tar.gz'
with native.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
assert actual==(root/'native-payload/native-deps.tar.gz.sha256').read_text().split()[0]
inputs=json.loads((root/'native-payload/native-inputs.json').read_text())
assert inputs['ish']=='8a61cd5d3a6e226d6a56cfd556123b8658225f69' and inputs['ISH_JIT']==1,inputs
with tarfile.open(native) as tf:
 for member in tf:
  assert not Path(member.name).is_absolute() and '..' not in Path(member.name).parts,member.name
 tf.extractall(app,filter='fully_trusted')
script=app/'deps/prepare_alpine_rootfs.sh'
patch_system_libarchive_stub(script);patch_host_rootfs_compat(script)
subprocess.run(['python3','modkit/build/prepare_reverse_tools.py','--upstream',str(app),'--input-tar',str(root/'reverse-payload/reverse-rootfs.tar'),'--report-dir',str(report)],check=True)
source=subprocess.check_output(['git','-C',str(app),'rev-parse','HEAD'],text=True).strip()
modkit=subprocess.check_output(['git','-C','modkit','rev-parse','HEAD'],text=True).strip()
assert source==os.environ['GITHUB_SHA']
(report/'build-provenance.json').write_text(json.dumps({'source_commit':source,'modkit_commit':modkit,'native_run':run,'native_sha256':actual,'native_inputs':inputs,'device_validation':'not-run'},indent=2)+chr(10))
print('Prepared current committed source with verified native dependencies')
