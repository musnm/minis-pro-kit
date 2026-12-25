#!/usr/bin/env python3
"""Repair the two Objective-C categories split by the 1.15/1.16 merge."""
from pathlib import Path
import sys

app = Path(sys.argv[1])
p = app / "src/ios/iSH/ISHKernel.m"
s = p.read_text()

# resolve_sources.py closes the official TransparentNet category before the
# donor JIT category. Git's merge context also leaves the donor category's
# closing brace/@end after the conflict. In this one file that produces a
# second closing pair at EOF, which clang reports as an extraneous brace.
extra_tail = "}\n\n@end\n"
bad_tail = extra_tail + extra_tail
if s.endswith(bad_tail):
    s = s[:-len(extra_tail)]
elif s.endswith(extra_tail):
    raise SystemExit("ISHKernel.m has no duplicated category tail to repair")
else:
    raise SystemExit("ISHKernel.m tail does not match the expected Objective-C category structure")

if "<<<<<<<" in s or ">>>>>>>" in s or "|||||||" in s:
    raise SystemExit("ISHKernel.m still contains merge markers")
if s.count("@implementation ISHKernel (TransparentNet)") != 1:
    raise SystemExit("TransparentNet category count is not exactly one")
if s.count("@implementation ISHKernel (JITSubstrate)") != 1:
    raise SystemExit("JITSubstrate category count is not exactly one")

p.write_text(s)
print("PASS: removed duplicate ISHKernel category tail; Objective-C category structure is balanced")
