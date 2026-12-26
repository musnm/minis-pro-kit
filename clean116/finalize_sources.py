#!/usr/bin/env python3
"""Register feature sources on the official project and enforce preserved UI."""
from pathlib import Path
import json
import plistlib
import re
import shutil
import subprocess
import sys

app, donor, report = map(Path, sys.argv[1:4])
official = '91901db77349579890c2449d607a19e93caf5274'

ios = app / 'src/ios'

dest = ios / 'iSH/Terminal/ProFeatures'
dest.mkdir(parents=True, exist_ok=True)


def original(rel):
    return subprocess.check_output(['git', '-C', str(app), 'show', official + ':' + rel])


# Only these existing files carry a functional Pro change (the remainder of
# the original patch is an iOS14 API/UI backport). Keep official code elsewhere.
feature_files = {
    'Agent/Chat/AIChatViewModel+AgentLoop.swift', 'Agent/Chat/AIChatViewModel+ConcurrentTools.swift',
    'Agent/Chat/AIChatViewModel+Fallback.swift', 'Agent/Chat/AIChatViewModel+FileTools.swift',
    'Agent/Chat/AIChatViewModel+ISHCommand.swift', 'Agent/Chat/AIChatViewModel+Offloading.swift',
    'Agent/Chat/AIChatViewModel+Persistence.swift', 'Agent/Chat/AIChatViewModel+ProviderFactory.swift',
    'Agent/Chat/AIChatViewModel+SystemPrompt.swift', 'Agent/Chat/AIChatViewModel+ToolDefinitions.swift',
    'Agent/Chat/AIChatViewModel.swift', 'Agent/Chat/ChatModels.swift',
    'Agent/ISH/ISHExecutionCoordinator.swift', 'Agent/Jobs/HelperRunner.swift',
    'Agent/Offload/OffloadPermissionManager.swift', 'Agent/Session/SessionForkManager.swift',
    'Providers/AgentProvider.swift', 'Providers/Anthropic/AnthropicAgentProvider.swift',
    'Providers/Anthropic/AnthropicProvider.swift', 'Providers/Anthropic/OAuthHTTPClient.swift',
    'Providers/OpenAI/OpenAIAgentProvider.swift', 'Providers/LLMTypes.swift',
    'Shared/Config/ConfigRegistry+Builtins.swift', 'Shared/DeepLinkCoordinator.swift',
    'Shared/DeepLinkRouter.swift', 'Shared/EnvVarStore.swift',
    'Views/Chat/AIChatView/AIChatView+NavigationTitle.swift',
    'Views/Chat/AIChatView/Toolbar/ChatToolbarHost.swift', 'Views/Chat/AssistantBlockView.swift',
    'Views/Chat/OffloadPermissionDialog.swift', 'Views/Providers/UnifiedModelPicker.swift',
    'Views/Settings/EnvironmentVariablesView.swift', 'Views/Settings/OffloadPermissionSettingsView.swift',
    'Views/Settings/SettingsSheet.swift', 'Views/Settings/ToolsSettingsView.swift',
    'iSH/ISHKernel.h', 'iSH/ISHKernel.m', 'iSH/ISHShellExecutor.h', 'iSH/ISHShellExecutor.m',
    'MinisApp.swift',
}
restored = []
for rel in subprocess.check_output(['git', '-C', str(app), 'diff', '--name-only', official], text=True).splitlines():
    if not rel.startswith('src/ios/') or not rel.endswith(('.swift', '.h', '.m')):
        continue
    short = rel.removeprefix('src/ios/')
    if short in feature_files:
        continue
    p = subprocess.run(['git', '-C', str(app), 'show', official + ':' + rel], capture_output=True)
    if p.returncode == 0:
        (app / rel).write_bytes(p.stdout)
        restored.append(rel)

# Add the only new standalone production source through the synchronized group.
src = ios / 'Agent/Chat/AIChatViewModel+ToolLoading.swift'
shutil.move(str(src), dest / src.name)
# Compatibility definitions are NOT registered or used by this 1.16 port.
for folder in (ios / 'Shared/Compat', ios / 'Shared/Compat14'):
    if folder.exists():
        shutil.rmtree(folder)

# In feature code, native 1.16 APIs replace only equivalent backport wrappers.
for short in sorted(feature_files):
    path = ios / short
    s = path.read_text()
    for old, new in {
        'CompatNavigationStack': 'NavigationStack',
        'Compat14AsyncBytes': 'URLSession.AsyncBytes',
        'Compat14LocalizationValue': 'String.LocalizationValue',
        'IntentResponseText.extract(from: child)': 'Self.runningAgentText(child)',
        'Compat14BorderedProminentButtonStyle()': '.borderedProminent',
        'Compat14BorderedButtonStyle()': '.bordered',
        'Color.compatMint': 'Color.mint', 'Color.compatBrown': 'Color.brown',
        'Color.compatCyan': 'Color.cyan', 'CompatMaterial.bar': 'Material.bar',
        'CompatMaterial.ultraThin': 'Material.ultraThinMaterial',
        '.compatTopBarLeading': '.topBarLeading', '.compatTopBarTrailing': '.topBarTrailing',
        '.compatDetents(': '.presentationDetents(', '.compatDragIndicator(': '.presentationDragIndicator(',
        '.compatTask': '.task', '.compatBackground(': '.background(',
        '.compatTextSelection(': '.textSelection(',
        '.compat14Data(': '.data(', '.compat14Bytes(': '.bytes(',
    }.items():
        s = s.replace(old, new)
    path.write_text(s)
# Add no alternative localization implementation; LKey is solely a SwiftUI key adapter.
(dest / 'FeatureLocalizationKey.swift').write_text('''import SwiftUI
func LKey(_ key: String, comment: StaticString? = nil) -> LocalizedStringKey {
    LocalizedStringKey(key)
}
''')
# The original Pro UI uses a few alert wrappers; retain them locally until
# native API adaptation is complete, without affecting official provider UI.
remaining = []
for short in feature_files:
    for n, line in enumerate((ios / short).read_text().splitlines(), 1):
        if re.search(r'\bCompat\w+|\.compat\w+', line):
            remaining.append({'path': short, 'line': n, 'code': line})
(report / 'remaining-feature-api-adaptations.json').write_text(json.dumps(remaining, indent=2, ensure_ascii=False) + '\n')
# Runtime environment current is intentionally nonblocking; update the view
# when its background probe finishes rather than pinning a false placeholder.
p = ios / 'Views/Settings/ToolsSettingsView.swift'
s = p.read_text()
s = s.replace('    @State private var notificationsDenied = false', '    @State private var notificationsDenied = false\n    @State private var environmentRefresh = 0')
s = s.replace('        Form {\n', '        let _ = environmentRefresh\n        Form {\n', 1)
needle = '        .onChange(of: accelMode)'
assert s.count(needle) == 1
s = s.replace(needle, '        .onReceive(NotificationCenter.default.publisher(for: .deviceEnvironmentDidUpdate)) { _ in\n            environmentRefresh += 1\n        }\n' + needle)
# Do not overwrite the stored environment preference while detection is pending.
a = s.index('            // [T-device-shell] Clamp a stored device/hybrid choice')
b = s.index('\n        }', a)
s = s[:a] + s[b:]
p.write_text(s)
# iOS 15+ on A12+ rejects these entitlements at process launch, including
# TrollStore installs. Retain the existing debugger activation route rather
# than requesting a capability the system prohibits.
# https://github.com/opa334/TrollStore#banned-entitlements
p = ios / 'Minis-TrollStore.entitlements'
ent = plistlib.loads(p.read_bytes())
for key in ('com.apple.private.cs.debugger', 'dynamic-codesigning',
            'com.apple.private.skip-library-validation'):
    ent.pop(key, None)
p.write_bytes(plistlib.dumps(ent))

# Restore identity and document the exact production delta.
(report / 'compatibility-only-paths-not-ported.json').write_text(json.dumps(restored, indent=2) + '\n')
for rel in ('Views/Providers/AddProviderView.swift', 'Views/Providers/ProviderInstancesView.swift', 'Views/ContentView/ContentView.swift', 'Views/ContentView/ContentView+EmptyState.swift', 'Shared/AppLocalization.swift'):
    assert (ios / rel).read_bytes() == original('src/ios/' + rel), rel
baseline = json.loads(original('src/ios/Localizable.xcstrings'))['strings']
actual = json.loads((ios / 'Localizable.xcstrings').read_text())['strings']
assert all(actual[k] == value for k, value in baseline.items())
print('PASS: official provider/navigation/localization source preserved')
print('Feature API adaptations still required:', len(remaining))
