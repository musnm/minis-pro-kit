#!/usr/bin/env python3
"""Use String formatting for every pinned relay quota value (not SwiftUI interpolation)."""
from pathlib import Path
import sys

path = Path(sys.argv[1]) / "src/ios/iSH/Terminal/ModKit/web_RelaySettingsView.swift"
lines = path.read_text().splitlines()
formats = {
    "余额": ('quota.balance', 'String(format: "%.2f", quota.balance) + " " + quota.currency'),
    "已用": ('quota.used', 'String(format: "%.2f", quota.used)'),
    "额度": ('limit', 'String(format: "%.2f", limit)'),
}
for label, (value, expression) in formats.items():
    rows = [i for i, line in enumerate(lines)
            if f'LabeledContent("{label}"' in line and value in line]
    if len(rows) != 1:
        raise SystemExit(f"expected one {label} quota value row, found {len(rows)}")
    index = rows[0]
    indent = lines[index][:len(lines[index]) - len(lines[index].lstrip())]
    lines[index] = f'{indent}LabeledContent("{label}", value: {expression})'
if any("specifier:" in line for line in lines):
    raise SystemExit("unsupported String interpolation specifier remains in relay settings")
path.write_text("\n".join(lines) + "\n")
print("PASS: balance, used and limit quota rows use String(format:) with no unsupported interpolation")
