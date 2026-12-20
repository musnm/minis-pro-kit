#!/usr/bin/env python3
"""Reassemble ios-only.patch from part-*.b64 in this directory."""
import base64, hashlib, pathlib, sys

here = pathlib.Path(__file__).resolve().parent
parts = sorted(here.glob("part-*.b64"))
if not parts:
    sys.exit("no part-*.b64 found")
out = here.parent / "ios-only.patch"
with out.open("wb") as fh:
    for p in parts:
        fh.write(base64.b64decode(p.read_text().strip()))
sha = hashlib.sha256(out.read_bytes()).hexdigest()
print(f"{out}  {out.stat().st_size} bytes  sha256={sha}")
if sha != "ecb1a0773d7c07b37715c76360bb0724c8ebdfd22804cf1b9bf18a126241171d":
    sys.exit("SHA-256 mismatch")
