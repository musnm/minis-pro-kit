#!/usr/bin/env python3
"""Native API and structure corrections evidenced by source checks."""
from pathlib import Path
import json
import re
import subprocess
import sys

app,report=map(Path,sys.argv[1:3]);ios=app/'src/ios';official='91901db77349579890c2449d607a19e93caf5274'
# The donor asks AppLocalized for each explicit language bundle, but the
# official 1.16 helper intentionally has no bundle parameter. Use Foundation's
# bundle-aware localized-string API at this one enumeration site so every
# shipped language remains recognized without changing official localization.
p=ios/'Agent/Session/SessionForkManager.swift';s=p.read_text()
old='AppLocalized( "Copy (session duplicate suffix)", bundle: bundle)'
new='String(localized: String.LocalizationValue("Copy (session duplicate suffix)"), bundle: bundle)'
if old in s:
 assert s.count(old)==1, s.count(old)
 s=s.replace(old,new)
 p.write_text(s)
assert new in p.read_text(), 'localized bundle API adaptation missing'
p=ios/'Views/Settings/OffloadPermissionSettingsView.swift';s=p.read_text().replace('CompatRoleButton(.destructive) {','Button(role: .destructive) {').replace('CompatAlertAction(','Button(');p.write_text(s)
# The raw merge split two non-adjacent brace insertions in the Pro title hunk.
# Port against complete official block anchors instead of partial diff chunks.
rel='src/ios/Views/Chat/AIChatView/AIChatView+NavigationTitle.swift'
s=subprocess.check_output(['git','-C',str(app),'show',official+':'+rel],text=True)
old='            titleLocked: titleIsVisuallyLocked\n';assert s.count(old)==1
s=s.replace(old,'            titleLocked: titleIsVisuallyLocked,\n            environmentTag: DeviceEnvironmentInfo.current.shortLabel\n')
old='                if let detail = resolved {\n';assert s.count(old)==1
s=s.replace(old,'                HStack(spacing: 4) {\n'+old)
old='                    }\n                }\n            }\n            .padding(.horizontal, 8)';assert s.count(old)==1
s=s.replace(old,'                    }\n                }\n                    ProDeviceEnvironmentTag()\n                        .padding(.bottom, legacyLayout ? 1 : 4)\n                }\n            }\n            .padding(.horizontal, 8)')
(app/rel).write_text(s)
(ios/'iSH/Terminal/ProFeatures/ProDeviceEnvironmentTag.swift').write_text('''import SwiftUI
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
assert not (ios/'Agent/Chat/AIChatViewModel+ToolLoading.swift').exists()
assert (ios/'iSH/Terminal/ProFeatures/AIChatViewModel+ToolLoading.swift').is_file()
remaining=[]
for path in ios.rglob('*.swift'):
 if any(x in path.parts for x in ('MinisTests','MinisUITests','MinisTestHost')):continue
 for n,line in enumerate(path.read_text().splitlines(),1):
  if line.lstrip().startswith(('//','///','*')):continue
  if re.search(r'\bCompat(?:14|Navigation|Alert|Role|Photo|Swipe|Material)\w*|\.compat(?:14|[A-Z])\w*',line):remaining.append({'path':str(path.relative_to(ios)),'line':n,'code':line})
(report/'remaining-native-api-uses.json').write_text(json.dumps(remaining,ensure_ascii=False,indent=2)+'\n')
if remaining:raise SystemExit('Unadapted compatibility API: '+json.dumps(remaining,ensure_ascii=False))
print('PASS: native feature APIs; complete official title structure with live device tag')
