#!/usr/bin/env python3
"""Build native dependencies from pinned sources on supported macOS ARM64."""
from pathlib import Path
import json,os,shutil,subprocess,sys
root=Path.cwd();app=root/'app';report=root/'reports'/os.environ['GITHUB_RUN_ID'];report.mkdir(parents=True,exist_ok=True)

def run(args,cwd=root,env=None):
 print('+',' '.join(map(str,args)),flush=True);subprocess.run(list(map(str,args)),cwd=cwd,env=env,check=True)

run(['xcodebuild','-version']);run(['uname','-m'])
# macOS 26 ARM64 uses official Homebrew bottles; don't auto-upgrade the entire dependency graph.
for tool in ('ninja','llvm','libarchive','pkg-config','lld'):
 if subprocess.run(['brew','list',tool],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
  run(['brew','install',tool])
venv=Path(os.environ['RUNNER_TEMP'])/'build-tools';run(['python3','-m','venv',venv]);run([venv/'bin/pip','install','meson'])
llvm=subprocess.check_output(['brew','--prefix','llvm'],text=True).strip();lld_prefix=subprocess.check_output(['brew','--prefix','lld'],text=True).strip()
env=os.environ.copy();env['PATH']=str(venv/'bin')+':'+llvm+'/bin:'+lld_prefix+'/bin:'+env['PATH']
env['CC']=subprocess.check_output(['xcrun','--find','clang'],text=True).strip();env['ISH_JIT']='1';env['GOEXPERIMENT']='nojsonv2'
archive=subprocess.check_output(['brew','--prefix','libarchive'],text=True).strip();env['PKG_CONFIG_PATH']=archive+'/lib/pkgconfig:'+env.get('PKG_CONFIG_PATH','')
run(['git','apply','--check',root/'pro-input/ish-jit.patch'],cwd=app/'deps/ish');run(['git','apply',root/'pro-input/ish-jit.patch'],cwd=app/'deps/ish')
p=app/'deps/build_ish.sh';s=p.read_text();needle='    # Check if already configured\n';assert s.count(needle)==1
s=s.replace(needle,'    ISH_JIT_EMIT="false"\n    if [ "${ISH_JIT:-0}" = "1" ]; then ISH_JIT_EMIT="true"; fi\n\n'+needle).replace('-Djit_emit=false\n','-Djit_emit="$ISH_JIT_EMIT"\n');p.write_text(s)
run(['python3','modkit/build/prepare_ish_ci.py','--upstream',app],env=env)
for path in (app/'deps').rglob('*'):
 if path.is_file() and (path.suffix=='.sh' or path.name in ('configure','config.guess','config.sub','depcomp','install-sh','missing','ltmain.sh','compile')):path.chmod(path.stat().st_mode|0o111)
steps=[('lame',['./deps/build_lame.sh']),('ffmpeg',['./deps/build_ffmpeg.sh']),('ish',['./deps/build_ish.sh','release']),('rootfs',['./deps/prepare_alpine_rootfs.sh']),('rclone',['./deps/build_rclone_ios.sh'])]
for name,cmd in steps:
 with (report/(name+'.log')).open('wb') as log:
  process=subprocess.Popen(cmd,cwd=app,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  for line in process.stdout:log.write(line);log.flush();sys.stdout.buffer.write(line);sys.stdout.buffer.flush()
  rc=process.wait()
 if rc:raise SystemExit(f'{name} failed: {rc}')
 if name=='ish':
  symbols=subprocess.check_output(['nm',str(app/'deps/libs/libish_emu.a')],stderr=subprocess.DEVNULL,text=True)
  hits=[line for line in symbols.splitlines() if ' _ish_jit_install_region' in line and ' U ' not in line]
  assert hits,'JIT region installer symbol missing from freshly compiled emulator';(report/'jit-symbol.txt').write_text('\n'.join(hits)+'\n')
out=root/'out';out.mkdir(exist_ok=True);run(['tar','-czf',out/'native-deps.tar.gz','-C',app,'deps/libs','deps/include','deps/frameworks','deps/resources','deps/lame-build'])
with (out/'native-deps.tar.gz.sha256').open('wb') as f:subprocess.run(['shasum','-a','256',out/'native-deps.tar.gz'],stdout=f,check=True)
(out/'native-inputs.json').write_text(json.dumps({'official':'91901db77349579890c2449d607a19e93caf5274','ish':'8a61cd5d3a6e226d6a56cfd556123b8658225f69','pro':'3266dc7d4694096aff518da1ef3d5dbb91a99408','modkit':'ed1f10e5807918f3492157519a2ba228b8768e8b','ISH_JIT':1},indent=2)+'\n')
