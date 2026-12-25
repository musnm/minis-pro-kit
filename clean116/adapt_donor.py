#!/usr/bin/env python3
"""Extract reviewed functional hunks; keep native official APIs for unrelated UI."""
from pathlib import Path
import difflib
import json
import re
import shutil
import subprocess
import sys

app, pro, official, report = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
notes = []


def text(ref, rel):
    return subprocess.check_output(['git', '-C', str(app), 'show', ref + ':' + rel], text=True)


def restore(rel, reason):
    (pro / rel).write_text(text('1.15', rel))
    notes.append({'path': rel, 'adaptation': reason})


def feature_hunks(rel, pattern):
    p = pro / rel
    old = text('1.15', rel).splitlines(keepends=True)
    new = p.read_text().splitlines(keepends=True)
    matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
    edits = []
    dropped = []
    for group in matcher.get_grouped_opcodes(3):
        changed = ''.join(''.join(new[c:d]) + ''.join(old[a:b]) for tag, a, b, c, d in group if tag != 'equal')
        if re.search(pattern, changed):
            for tag, a, b, c, d in group:
                if tag != 'equal':
                    edits.append((a, b, new[c:d]))
        else:
            dropped.append({'base_start': group[0][1] + 1, 'delta': changed})
    for a, b, lines in reversed(edits):
        old[a:b] = lines
    p.write_text(''.join(old))
    notes.append({'path': rel, 'functional_edits': len(edits), 'compatibility_hunks_not_ported': dropped})


# Feature-bearing UI files reviewed against the original delta. Every other
# view delta is compatibility backport churn; it must not replace 1.16 UI.
features = {
    'Views/Chat/AIChatView/AIChatView+NavigationTitle.swift': r'DeviceEnvironmentInfo|environmentTag',
    'Views/Chat/AIChatView/Toolbar/ChatToolbarHost.swift': r'environmentTag',
    'Views/Chat/AssistantBlockView.swift': r'ToolGroupCollapse|[Tt]oolRun|ToolProgress|compactProgress|fullThinkingText|ThinkingExpandButton',
    'Views/Providers/UnifiedModelPicker.swift': r'ModelOptimization|optimizationBadge',
    'Views/Settings/EnvironmentVariablesView.swift': r'EnvVarDisabled|disabledVars',
}
whole = {'Views/Settings/ToolsSettingsView.swift', 'Views/Settings/OffloadPermissionSettingsView.swift', 'Views/Chat/OffloadPermissionDialog.swift'}
changed = subprocess.check_output(['git', '-C', str(pro), 'diff', '--name-only', '1.15'], text=True).splitlines()
for rel in changed:
    if not rel.endswith('.swift'):
        continue
    short = rel.removeprefix('src/ios/')
    if short in features:
        feature_hunks(rel, features[short])
    elif short.startswith('Views/') or short in ('Agent/BrowserUse/BrowserHistory.swift', 'Agent/BrowserUse/BrowserSheetView.swift', 'Agent/BrowserUse/BrowserManagementView.swift'):
        if short not in whole:
            restore(rel, 'Retain official view: no functional Pro delta outside the reviewed feature-bearing views')

for short in (
    'Agent/Background/BackgroundKeepAliveManager.swift',
    'Agent/BrowserUse/BrowserUseManager.swift',
    'Agent/BrowserUse/BrowserUseJavaScript.swift',
    'Agent/Chat/AIChatViewModel+SlashCommands.swift',
    'Agent/Session/MCPOAuthController.swift',
    'Agent/Session/MCPOAuthDiscovery.swift',
    'Agent/Session/SoulStore.swift',
    'Agent/MessageList/CollectionViewMessageListV3/Coordinator/MessageListV3Coordinator+CellConfiguration.swift',
    'Providers/Gemini/GeminiProvider.swift',
    'Providers/OpenAI/OpenAIProvider.swift',
    'Providers/Voice/VoiceProviderResolver.swift',
    'Providers/Voice/VoiceProviderTemplate.swift',
    'Shared/AppLocalization.swift',
):
    restore('src/ios/' + short, 'Reviewed donor delta is compatibility/identity-only; keep official 1.16 implementation')
# Keep new runtime settings, not duplicate types moved out of this file in 1.16.
p = pro / 'src/ios/Views/Settings/ToolsSettingsView.swift'
s = p.read_text()
a = s.index('// [T-tools-granular-switches]')
b = s.index('// MARK: - [T-device-shell] Runtime environment')
s = s[:a] + s[b:]
a = s.index('extension AIChatViewModel {')
b = s.index('// MARK: - Acceleration modes', a)
s = s[:a] + s[b:]
p.write_text(s)
# Preserve official settings/page structure and extend only the optimization deep link.
p = pro / 'src/ios/Views/Settings/SettingsSheet.swift'
s = p.read_text().replace('    case tools\n', '    case tools\n    case modelOptimization\n', 1)
s = s.replace('                case .tools:\n                    ToolsSettingsView()\n', '                case .tools:\n                    ToolsSettingsView()\n                case .modelOptimization:\n                    ModelOptimizationSettingsView()\n', 1)
s = s.replace('        case .tools:\n            navPath.append(SettingsDestination.tools)\n', '        case .tools:\n            navPath.append(SettingsDestination.tools)\n        case .modelOptimization:\n            navPath.append(SettingsDestination.modelOptimization)\n', 1)
p.write_text(s)
# 1.16 build script gains only the original opt-in emitter switch.
rel = 'deps/build_ish.sh'
p = pro / rel
s = text('1.15', rel)
needle = '    # Check if already configured\n'
assert s.count(needle) == 1
s = s.replace(needle, '    ISH_JIT_EMIT="false"\n    if [ "${ISH_JIT:-0}" = "1" ]; then ISH_JIT_EMIT="true"; fi\n\n' + needle)
s = s.replace('-Djit_emit=false\n', '-Djit_emit="$ISH_JIT_EMIT"\n')
p.write_text(s)
# API-equivalent shims must never influence official provider/localization UI.
# Convert the added feature code back to native SwiftUI/URLSession APIs.
for path in (pro / 'src/ios').rglob('*.swift'):
    if '/Compat/' in str(path) or '/Compat14/' in str(path):
        continue
    s = path.read_text()
    s = s.replace('CompatNavigationStack', 'NavigationStack')
    s = s.replace('Compat14AsyncBytes', 'URLSession.AsyncBytes')
    s = s.replace('Compat14LocalizationValue', 'String.LocalizationValue')
    s = s.replace('Task.compat14Sleep(milliseconds: ', 'Task.sleep(for: .milliseconds(')
    # No broad alert conversion: views without feature behavior were restored above.
    path.write_text(s)
(report / 'explicit-adaptations.json').write_text(json.dumps(notes, indent=2) + '\n')
