#!/usr/bin/env python3
"""Apply the remaining Xcode 26 source-level fix in the connected web module."""
from pathlib import Path
import sys

app = Path(sys.argv[1])
path = app / "src/ios/iSH/Terminal/ModKit/web_RelaySettingsView.swift"
text = path.read_text()
old = r'LabeledContent("已用", value: "\(quota.used, specifier: "%.2f")")'
new = 'LabeledContent("已用", value: String(format: "%.2f", quota.used))'
if text.count(old) != 1:
    raise SystemExit(f"expected one quota.used interpolation, found {text.count(old)}")
text = text.replace(old, new)
if "specifier:" in text:
    raise SystemExit("unsupported String interpolation specifier remains in relay settings")
path.write_text(text)
print("PASS: replaced relay quota String interpolation with Foundation formatting")
