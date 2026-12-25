#!/usr/bin/env python3
"""Verify source/dependency provenance, combine outputs, register JIT resources."""
from pathlib import Path
import hashlib
import json
import os
import plistlib
import subprocess
import tarfile
import urllib.request

root=Path.cwd();app=root/'app';ios=app/'src/ios';report=root/'reports'/os.environ['GITHUB_RUN_ID']
expected={'official':'91901db77349579890c2449d607a19e93caf5274','ish':'8a61cd5d3a6e226d6a56cfd556123b8658225f69','pro':'3266dc7d4694096aff518da1ef3d5dbb91a99408','modkit':'ed1f10e5807918f3492157519a2ba228b8768e8b','ISH_JIT':1}

def api(path):
 request=urllib.request.Request('https://api.github.com'+path,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'})
 with urllib.request.urlopen(request,timeout=60) as response:return json.load(response)

def patch_system_libarchive_stub(script):
    """Accept Apple's system libarchive.tbd on macOS runners.

    The pinned iSH prerequisite script predates the current macOS SDK and
    checks only .dylib/.a/.so. Meson can link Apple's /usr/lib/libarchive.tbd;
    this changes only the host-side prerequisite check, not the shipped app.
    """
    stub=Path('/usr/lib/libarchive.tbd')
    if not stub.is_file() or not script.is_file():
        return
    text=script.read_text()
    old='if [ -f "$dir/lib/libarchive.dylib" ] || [ -f "$dir/lib/libarchive.a" ] || [ -f "$dir/lib/libarchive.so" ]; then'
    new='if [ -f "$dir/lib/libarchive.dylib" ] || [ -f "$dir/lib/libarchive.a" ] || [ -f "$dir/lib/libarchive.so" ] || [ -f "$dir/lib/libarchive.tbd" ]; then'
    if old in text and 'libarchive.tbd' not in text:
        if text.count(old) != 1:
            raise RuntimeError('unexpected libarchive prerequisite check count')
        script.write_text(text.replace(old,new))
        print('Accepted macOS system libarchive.tbd for host rootfs assembly', flush=True)

runs={}
for label,var in [('source','SOURCE_RUN'),('native','NATIVE_RUN')]:
 data=api('/repos/'+os.environ['GITHUB_REPOSITORY']+'/actions/runs/'+os.environ[var])
 assert data['conclusion']=='success',(label,data['conclusion'])
 runs[label]={'id':data['id'],'head_sha':data['head_sha'],'conclusion':data['conclusion']}
inputs=json.loads((root/'native-payload/native-inputs.json').read_text());assert inputs==expected,inputs
native=root/'native-payload/native-deps.tar.gz'
with native.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
assert actual==(root/'native-payload/native-deps.tar.gz.sha256').read_text().split()[0]
for archive in [root/'source-payload/ported-source.tar.gz',native]:
 with tarfile.open(archive) as tf:
  for member in tf:
   assert not Path(member.name).is_absolute() and '..' not in Path(member.name).parts,member.name
  tf.extractall(app,filter='fully_trusted')
# The official host script checks for Homebrew's libarchive names only. On
# current Intel macOS images Apple's system linker stub is the available
# libarchive implementation, so make that pinned host check accurate before
# ModKit invokes it to build fakefsify/rootfs.
patch_system_libarchive_stub(app/'deps/prepare_alpine_rootfs.sh')
# Complete JIT script resource lookup without touching the official pbxproj.
jit=ios/'Resources/husk-jit.js';assert jit.is_file()
resources=ios/'iSH/Terminal/ProFeatures/Resources';resources.mkdir(exist_ok=True)
(resources/'husk-jit.js').write_bytes(jit.read_bytes())
p=ios/'Info.plist';info=plistlib.loads(p.read_bytes())
queries=info.setdefault('LSApplicationQueriesSchemes',[])
for scheme in ['stikjit','apple-magnifier','stikdebug']:
 if scheme not in queries:queries.append(scheme)
p.write_bytes(plistlib.dumps(info))
subprocess.run(['python3','modkit/build/prepare_reverse_tools.py','--upstream',str(app),'--input-tar',str(root/'reverse-payload/reverse-rootfs.tar'),'--report-dir',str(report)],check=True)
source_hash=hashlib.sha256()
for file in sorted(ios.rglob('*')):
 if file.is_file() and file.suffix in ('.swift','.m','.h','.entitlements','.plist'):
  source_hash.update(str(file.relative_to(ios)).encode());source_hash.update(file.read_bytes())
provenance={'inputs':expected,'runs':runs,'native_sha256':actual,'source_manifest_sha256':source_hash.hexdigest(),'device_validation':'not-run'}
(report/'assembly-provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
print(json.dumps(provenance,indent=2))
