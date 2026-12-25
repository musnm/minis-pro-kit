#!/usr/bin/env python3
"""Final native-API corrections found by the clean source check."""
from pathlib import Path
import json
import re
import sys

app, report = map(Path, sys.argv[1:3])
ios = app / 'src/ios'
p = ios / 'Views/Settings/OffloadPermissionSettingsView.swift'
s = p.read_text().replace('CompatRoleButton(.destructive) {', 'Button(role: .destructive) {').replace('CompatAlertAction(', 'Button(')
p.write_text(s)
# The catalog registration was intentionally moved to a synchronized source
# folder; it must not remain a second compile unit at its old location.
assert not (ios / 'Agent/Chat/AIChatViewModel+ToolLoading.swift').exists()
assert (ios / 'iSH/Terminal/ProFeatures/AIChatViewModel+ToolLoading.swift').is_file()
# Fail with exact remaining production use sites, not a silent module exclusion.
remaining = []
for path in ios.rglob('*.swift'):
    if any(x in path.parts for x in ('MinisTests','MinisUITests','MinisTestHost')):
        continue
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if line.lstrip().startswith(('//','///','*')):
            continue
        if re.search(r'\bCompat(?:14|Navigation|Alert|Role|Photo|Swipe|Material)\w*|\.compat\w+', line):
            remaining.append({'path':str(path.relative_to(ios)), 'line':n, 'code':line})
(report / 'remaining-native-api-uses.json').write_text(json.dumps(remaining, ensure_ascii=False, indent=2) + '\n')
if remaining:
    raise SystemExit('Unadapted compatibility API in production source: ' + json.dumps(remaining, ensure_ascii=False))
print('PASS: no compatibility wrappers used by production Swift sources')
