#!/usr/bin/env python3
"""Remove only line-equivalent compatibility churn before a real three-way merge."""
from pathlib import Path
import difflib
import json
import re
import subprocess
import sys

app, donor, base, report = sys.argv[1:]
app, donor, report = Path(app), Path(donor), Path(report)


def canonical(line):
    s = line.strip()
    # These wrappers do not add a feature: 1.16 already localizes these literals.
    for _ in range(3):
        s = re.sub(r'\b(?:AppLocalized|LKey)\(("(?:[^"\\]|\\.)*")\)', r'\1', s)
    s = re.sub(r'Section\(header: Text\((.*)\)\) \{', r'Section(\1) {', s)
    for old, new in {
        'CompatNavigationStack': 'NavigationStack',
        '.foregroundColor(': '.foregroundStyle(',
        'Color(UIColor.tertiaryLabel)': '.tertiary',
        'Color.compatCyan': '.cyan', 'Color.compatIndigo': '.indigo',
        '.compatTopBarLeading': '.topBarLeading', '.compatTopBarTrailing': '.topBarTrailing',
        'presentationMode.wrappedValue.dismiss()': 'dismiss()',
        '@Environment(\\.presentationMode) private var presentationMode': '@Environment(\\.dismiss) private var dismiss',
        'Compat14LocalizationValue': 'String.LocalizationValue',
        'URLSession.shared.compat14Data(': 'URLSession.shared.data(',
        '.compat14Data(': '.data(', '.compat14Bytes(': '.bytes(',
    }.items():
        s = s.replace(old, new)
    s = re.sub(r'\.compat14([A-Z])(\w*)', lambda m: '.' + m[1].lower() + m[2], s)
    s = re.sub(r'\.compat([A-Z])(\w*)', lambda m: '.' + m[1].lower() + m[2], s)
    s = re.sub(r'\.font\(\.system\((\.\w+), design: \.monospaced\)\)', r'.font(\1.monospaced())', s)
    return s

changed = subprocess.check_output(['git', '-C', str(donor), 'diff', '--name-only', base], text=True).splitlines()
restored = []
for rel in changed:
    if not rel.endswith('.swift'):
        continue
    p = donor / rel
    if not p.is_file():
        continue
    old = subprocess.run(['git', '-C', str(app), 'show', base + ':' + rel], capture_output=True)
    if old.returncode:
        continue
    before = old.stdout.decode().splitlines(keepends=True)
    after = p.read_text().splitlines(keepends=True)
    matcher = difflib.SequenceMatcher(None, [canonical(x) for x in before], [canonical(x) for x in after], autojunk=False)
    result = []
    count = 0
    for tag, a, b, c, d in matcher.get_opcodes():
        if tag == 'equal':
            result.extend(before[a:b])
            count += sum(x != y for x, y in zip(before[a:b], after[c:d]))
        else:
            result.extend(after[c:d])
    if count:
        p.write_text(''.join(result))
        restored.append({'path': rel, 'line_equivalent_shims_removed': count})
(report / 'compatibility-normalization.json').write_text(json.dumps(restored, indent=2) + '\n')
# Inspect the remaining functional delta, not a derived IPA or an old overlay.
with (report / 'normalized-pro-delta.patch').open('wb') as out:
    subprocess.run(['git', '-C', str(donor), 'diff', '--no-ext-diff', '--', 'src/ios', 'deps/build_ish.sh'], stdout=out, check=True)
print('Normalized compatibility-only lines in', len(restored), 'files')
