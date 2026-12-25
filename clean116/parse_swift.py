#!/usr/bin/env python3
"""Parse the actual generated app Swift sources (not examples or packages)."""
from pathlib import Path
import subprocess
import sys

app = Path(sys.argv[1])
failures=[];total=0
for path in sorted((app/'src/ios').rglob('*.swift')):
    if any(x in path.parts for x in ('MinisTests','MinisUITests','MinisTestHost','.build')):
        continue
    total+=1
    p=subprocess.run(['xcrun','swiftc','-frontend','-parse',str(path)],capture_output=True,text=True,timeout=60)
    if p.returncode:
        failures.append(str(path));print(p.stdout+p.stderr,flush=True)
print('Production Swift files:',total,'; parse failures:',len(failures),flush=True)
if failures:raise SystemExit(1)
