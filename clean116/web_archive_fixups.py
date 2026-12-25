#!/usr/bin/env python3
"""Adapt the donor quota's unsupported String interpolation to Xcode 26."""
from pathlib import Path
import sys

app = Path(sys.argv[1])
path = app / "src/ios/iSH/Terminal/ModKit/web_RelaySettingsView.swift"
text = path.read_text()
old = 'LabeledContent("已用", value: "\\(quota.used, specifier: "%.2f")")'
new = 'LabeledContent("已用", value: String(format: "%.2f", quota.used))'
count = text.count(old)
if count != 1:
    raise SystemExit(f"expected one quota.used interpolation, found {count}")
text = text.replace(old, new, 1)
if old in text:
    raise SystemExit("quota.used interpolation remains")
path.write_text(text)
print("PASS: adapted quota.used formatting for Xcode 26")
