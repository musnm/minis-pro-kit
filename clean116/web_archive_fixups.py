#!/usr/bin/env python3
"""Adapt the pinned ModKit quota interpolation to the Xcode 26 Swift SDK."""
from pathlib import Path
import sys

app = Path(sys.argv[1])
path = app / "src/ios/iSH/Terminal/ModKit/web_RelaySettingsView.swift"
lines = path.read_text().splitlines()
rows = [i for i, line in enumerate(lines) if 'LabeledContent("已用"' in line and "quota.used" in line]
if len(rows) != 1:
    raise SystemExit(f"expected one used-quota LabeledContent line, found {len(rows)}")
index = rows[0]
if "specifier:" in lines[index]:
    lines[index] = '                        LabeledContent("已用", value: String(format: "%.2f", quota.used))'
if "specifier:" in lines[index]:
    raise SystemExit("unsupported format specifier remains in used-quota line")
path.write_text("\n".join(lines) + "\n")
print("PASS: adapted used-quota formatting for Xcode 26")
