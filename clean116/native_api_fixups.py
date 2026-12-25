#!/usr/bin/env python3
"""Native API and structure corrections evidenced by source checks."""
from pathlib import Path
import json
import re
import subprocess
import sys

app, report = map(Path, sys.argv[1:3])
ios = app / 'src/ios'
official = '91901db77349579890c2449d607a19e93caf5274'

# The donor asks AppLocalized for each explicit language bundle, but the
# official 1.16 helper intentionally has no bundle parameter. Use Foundation's
# bundle-aware localized-string API at this one enumeration site so every
# shipped language remains recognized without changing official localization.
p = ios / 'Agent/Session/SessionForkManager.swift'
s = p.read_text()
old = 'AppLocalized( "Copy (session duplicate suffix)", bundle: bundle)'
new = 'String(localized: String.LocalizationValue("Copy (session duplicate suffix)"), bundle: bundle)'
if old in s:
    assert s.count(old) == 1, s.count(old)
    s = s.replace(old, new)
    p.write_text(s)
assert new in p.read_text(), 'localized bundle API adaptation missing'

# The official 1.16 source contains iOS 27.0/27.1-only Swift SDK symbols.
# This archive uses Xcode 26.5 SDK. Preserve the public helper contracts, but
# make those future-only paths a safe no-op rather than referring to symbols
# unavailable to the archive SDK.
fold = ios / 'Views/ContentView/Support/FoldAvoidance.swift'
fold_text = fold.read_text()
old_fold = r'let folds = proxy.reservedRegions(kind: .division).filter(\.isActive).map(\.frame)'
new_fold = 'let folds: [CGRect] = [] // reservedRegions is unavailable in the archive SDK'
if old_fold in fold_text:
    assert fold_text.count(old_fold) == 1, fold_text.count(old_fold)
    fold.write_text(fold_text.replace(old_fold, new_fold))
else:
    assert 'let folds: [CGRect] = []' in fold_text, 'FoldAvoidance SDK adaptation missing'

(ios / 'Views/ContentView/Support/ToolbarVisibilityPriority.swift').write_text('''//
//  ToolbarVisibilityPriority.swift
//  Minis
//
//  iOS 27 toolbar visibility symbols are not present in the Xcode 26.5 SDK
//  used for this archive. Keep the official modifier contract as a no-op on
//  this SDK; the surrounding toolbar hierarchy remains unchanged.
//
import SwiftUI

enum MinisToolbarPriority {
    case low, standard, high, highest
}

extension ToolbarContent {
    @ToolbarContentBuilder
    func minisVisibilityPriority(_ priority: MinisToolbarPriority) -> some ToolbarContent {
        self
    }
}
''')

(ios / 'Views/ContentView/Support/VerticalBarProbe.swift').write_text('''//
//  VerticalBarProbe.swift
//  Minis
//
//  The iOS 27.1 vertical-bar trait symbols are not present in the Xcode 26.5
//  SDK used for this archive. Preserve the probe interface and report the
//  same false/no-fold result that older iOS versions receive.
//
import SwiftUI
import UIKit

struct VerticalBarProbe: UIViewRepresentable {
    @Binding var usesVerticalBar: Bool

    final class ProbeView: UIView {
        var onChange: ((Bool) -> Void)?
        private var last: Bool?

        override init(frame: CGRect) {
            super.init(frame: frame)
            isUserInteractionEnabled = false
            isHidden = true
        }

        @available(*, unavailable)
        required init?(coder: NSCoder) { fatalError("init(coder:) is not used") }

        override func didMoveToWindow() {
            super.didMoveToWindow()
            if window != nil { report() }
        }

        func report() {
            let vertical = false
            guard vertical != last else { return }
            last = vertical
            let onChange = onChange
            DispatchQueue.main.async { onChange?(vertical) }
        }
    }

    @MainActor
    static func sceneUsesVerticalBar() -> Bool { false }

    func makeUIView(context: Context) -> ProbeView {
        let view = ProbeView(frame: .zero)
        let binding = $usesVerticalBar
        view.onChange = { value in
            if binding.wrappedValue != value { binding.wrappedValue = value }
        }
        return view
    }

    func updateUIView(_ uiView: ProbeView, context: Context) {}

    func sizeThatFits(_ proposal: ProposedViewSize, uiView: ProbeView, context: Context) -> CGSize? {
        .zero
    }
}
''')

p = ios / 'Views/Settings/OffloadPermissionSettingsView.swift'
s = p.read_text().replace('CompatRoleButton(.destructive) {', 'Button(role: .destructive) {').replace('CompatAlertAction(', 'Button(')
p.write_text(s)

# The raw merge split two non-adjacent brace insertions in the Pro title hunk.
# Port against complete official block anchors instead of partial diff chunks.
rel = 'src/ios/Views/Chat/AIChatView/AIChatView+NavigationTitle.swift'
s = subprocess.check_output(['git', '-C', str(app), 'show', official + ':' + rel], text=True)
old = '            titleLocked: titleIsVisuallyLocked\n'
assert s.count(old) == 1
s = s.replace(old, '            titleLocked: titleIsVisuallyLocked,\n            environmentTag: DeviceEnvironmentInfo.current.shortLabel\n')
old = '                if let detail = resolved {\n'
assert s.count(old) == 1
s = s.replace(old, '                HStack(spacing: 4) {\n' + old)
old = '                    }\n                }\n            }\n            .padding(.horizontal, 8)'
assert s.count(old) == 1
s = s.replace(old, '                    }\n                }\n                    ProDeviceEnvironmentTag()\n                        .padding(.bottom, legacyLayout ? 1 : 4)\n                }\n            }\n            .padding(.horizontal, 8)')
(app / rel).write_text(s)

(ios / 'iSH/Terminal/ProFeatures/ProDeviceEnvironmentTag.swift').write_text('''import SwiftUI

struct ProDeviceEnvironmentTag: View {
    @State private var info = DeviceEnvironmentInfo.current

    var body: some View {
        Text(info.shortLabel)
            .font(.system(size: 8, weight: .medium))
            .foregroundStyle(info.supportsDeviceShell ? Color.orange : ChatColors.tertiaryText)
            .lineLimit(1)
            .truncationMode(.tail)
            .fixedSize(horizontal: false, vertical: true)
            .accessibilityLabel(Text("Runtime environment"))
            .accessibilityValue(Text(info.shortLabel))
            .onReceive(NotificationCenter.default.publisher(for: .deviceEnvironmentDidUpdate)) { _ in
                info = DeviceEnvironmentInfo.current
            }
    }
}
''')

assert not (ios / 'Agent/Chat/AIChatViewModel+ToolLoading.swift').exists()
assert (ios / 'iSH/Terminal/ProFeatures/AIChatViewModel+ToolLoading.swift').is_file()
remaining = []
for path in ios.rglob('*.swift'):
    if any(x in path.parts for x in ('MinisTests', 'MinisUITests', 'MinisTestHost')):
        continue
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if line.lstrip().startswith(('//', '///', '*')):
            continue
        if re.search(r'\bCompat(?:14|Navigation|Alert|Role|Photo|Swipe|Material)\w*|\.compat(?:14|[A-Z])\w*', line):
            remaining.append({'path': str(path.relative_to(ios)), 'line': n, 'code': line})
(report / 'remaining-native-api-uses.json').write_text(json.dumps(remaining, ensure_ascii=False, indent=2) + '\n')
if remaining:
    raise SystemExit('Unadapted compatibility API: ' + json.dumps(remaining, ensure_ascii=False))
print('PASS: native feature APIs; complete official title structure with live device tag')
