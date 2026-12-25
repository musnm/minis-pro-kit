#!/usr/bin/env python3
"""Validate the actual network/JIT category boundary, not just the file tail."""
from pathlib import Path
import subprocess
import sys

app = Path(sys.argv[1])
rel = "src/ios/iSH/ISHKernel.m"
s = (app / rel).read_text()
official = subprocess.check_output(
    ["git", "-C", str(app), "show", "91901db77349579890c2449d607a19e93caf5274:" + rel],
    text=True,
)
network = "// MARK: - [T-netfs-host-call] Network mounts"
jit = "#pragma mark - JIT substrate (public)"
for marker in (network, jit):
    if s.count(marker) != 1:
        raise SystemExit("ISHKernel.m boundary marker count is not one: " + marker)
if any(marker in s for marker in ("<<<<<<<", ">>>>>>>", "|||||||")):
    raise SystemExit("ISHKernel.m still contains merge markers")

# diff3 has two complete additions at EOF. An extra }/@end inserted BETWEEN
# them (archive 51827041547:4114/4116) is invisible to an endswith() tail check.
# Compare the entire official network addition up to the donor JIT pragma.
start, end = s.index(network), s.index(jit)
if start >= end:
    raise SystemExit("ISHKernel.m network/JIT category order is incorrect")
expected = official[official.index(network):].rstrip()
actual = s[start:end].rstrip()
if actual != expected:
    raise SystemExit("ISHKernel.m network categories differ from official 1.16 or contain extra boundary tokens")
for category in ("Netfs", "TransparentNet", "JITSubstrate"):
    if s.count("@implementation ISHKernel (" + category + ")") != 1:
        raise SystemExit(category + " category count is not exactly one")
jit_text = s[end:].strip()
if jit_text.count("@end") != 1 or not jit_text.endswith("}\n\n@end"):
    raise SystemExit("ISHKernel.m donor JIT category is not complete")
print("PASS: complete official netfs/xnet code is byte-identical; no extra network/JIT boundary closings; one complete JIT category")
