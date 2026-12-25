#!/usr/bin/env python3
"""1.16-specific adaptations of source locations moved or upgraded upstream."""
from pathlib import Path
import json
import subprocess
import sys

app, pro, official, report = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
base = '1.15'
notes = []


def text(ref, rel):
    return subprocess.check_output(['git', '-C', str(app), 'show', ref + ':' + rel], text=True)


def restore(rel, reason):
    p = pro / rel
    p.write_text(text(base, rel))
    notes.append({'path': rel, 'adaptation': reason})


# Inspected donor deltas in reports/51725085320: these contain only backport
# shims or product-label substitutions, not Pro feature implementations.
for rel in (
    'Agent/Background/BackgroundKeepAliveManager.swift',
    'Agent/BrowserUse/BrowserHistory.swift',
    'Agent/Chat/AIChatViewModel+SlashCommands.swift',
    'Agent/Session/MCPOAuthController.swift',
    'Agent/Session/SoulStore.swift',
    'Agent/MessageList/CollectionViewMessageListV3/Coordinator/MessageListV3Coordinator+CellConfiguration.swift',
    'Providers/Gemini/GeminiProvider.swift',
    'Providers/OpenAI/OpenAIProvider.swift',
    'Views/Chat/AIChatView/AIChatView.swift',
    'Views/Providers/AddProviderView.swift',
):
    restore('src/ios/' + rel, 'Keep official 1.16 implementation: donor delta is exclusively compatibility/identity churn')

# These types moved out of their settings files in 1.16. Remove the old
# definitions from the donor, while retaining its new runtime/JIT settings.
rel = 'src/ios/Views/Settings/ToolsSettingsView.swift'
p = pro / rel
s = p.read_text()
a = s.index('// [T-tools-granular-switches]')
b = s.index('// MARK: - [T-device-shell] Runtime environment')
s = s[:a] + s[b:]
a = s.index('extension AIChatViewModel {')
b = s.index('// MARK: - Acceleration modes', a)
s = s[:a] + s[b:]
p.write_text(s)
notes.append({'path': rel, 'adaptation': 'AgentToolSwitch/toolEnabled use their official 1.16 source location; retain AgentRunEnvironment, LinuxAcceleration, optimization and JIT UI'})

# The AOJIT model/catalog types also moved to dedicated files in 1.16.
# The donor adds no new type here; its large insertion is the old location.
restore('src/ios/Views/Rootfs/AOJITSettingsView.swift', 'AOJIT types live in dedicated official 1.16 files; JITSetupSheet is retained in ToolsSettingsView')

# App language formatting and provider presentation remain official: unlike
# adding JIT, replacing these engines is not part of a feature port.
restore('src/ios/Shared/AppLocalization.swift', 'Use the unmodified official localization engine, including interpolation')

# Native JIT config follows the 1.16 build script, retaining the donor switch.
rel = 'deps/build_ish.sh'
p = pro / rel
s = text(official, rel)
needle = '    # Check if already configured\n'
assert s.count(needle) == 1
s = s.replace(needle, '    ISH_JIT_EMIT="false"\n    if [ "${ISH_JIT:-0}" = "1" ]; then ISH_JIT_EMIT="true"; fi\n\n' + needle)
assert s.count('-Djit_emit=false') >= 2
s = s.replace('-Djit_emit=false\n', '-Djit_emit="$ISH_JIT_EMIT"\n')
p.write_text(s)
notes.append({'path': rel, 'adaptation': 'Preserve official device/simulator/AOT build; opt into original JIT emitter with ISH_JIT=1'})
(report / 'explicit-adaptations.json').write_text(json.dumps(notes, indent=2) + '\n')
