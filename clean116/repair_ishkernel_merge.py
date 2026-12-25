#!/usr/bin/env python3
"""Repair or validate the Objective-C category tail produced by the 1.15/1.16 merge."""
from pathlib import Path
import sys

app = Path(sys.argv[1])
p = app / "src/ios/iSH/ISHKernel.m"
s = p.read_text()

# resolve_sources.py closes TransparentNet before appending the donor's JIT
# category. Depending on the merge output, the final category close can occur
# once (already correct) or twice (the archive failure seen in run 51827041547).
extra_tail = "}\n\n@end\n"
bad_tail = extra_tail + extra_tail
removed_duplicate = False
if s.endswith(bad_tail):
    s = s[:-len(extra_tail)]
    removed_duplicate = True
elif not s.endswith(extra_tail):
    raise SystemExit("ISHKernel.m tail does not match the expected Objective-C category structure")

if "<<<<<<<" in s or ">>>>>>>" in s or "|||||||" in s:
    raise SystemExit("ISHKernel.m still contains merge markers")
if s.count("@implementation ISHKernel (TransparentNet)") != 1:
    raise SystemExit("TransparentNet category count is not exactly one")
if s.count("@implementation ISHKernel (JITSubstrate)") != 1:
    raise SystemExit("JITSubstrate category count is not exactly one")

p.write_text(s)
if removed_duplicate:
    print("PASS: removed duplicate ISHKernel category tail; Objective-C category structure is balanced")
else:
    print("PASS: ISHKernel category tail is already balanced; no duplicate tail found")
