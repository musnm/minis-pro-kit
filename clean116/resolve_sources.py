#!/usr/bin/env python3
"""Explicit 1.16 resolutions, based on reports/51726417236 (no merge preference)."""
from pathlib import Path
import json
import re
import subprocess
import sys

app, donor, official, reports = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
log = []


def git(*args):
    return subprocess.check_output(['git', '-C', str(app), *args])


def upstream(rel):
    return git('show', official + ':' + rel).decode()


def write(rel, value, reason):
    (app / rel).write_text(value)
    subprocess.run(['git', '-C', str(app), 'add', '--', rel], check=True)
    log.append({'path': rel, 'resolution': reason})


def replace(value, old, new, count=1):
    assert value.count(old) == count, (old[:100], value.count(old), count)
    return value.replace(old, new)


conflict = re.compile(r'^<<<<<<<[^\n]*\n(.*?)^\|\|\|\|\|\|\|[^\n]*\n(.*?)^=======\n(.*?)^>>>>>>>[^\n]*\n', re.M | re.S)


def resolve(rel, callbacks, reason):
    s = (app / rel).read_text()
    matches = list(conflict.finditer(s))
    assert len(matches) == len(callbacks), (rel, len(matches), len(callbacks))
    for match, callback in reversed(list(zip(matches, callbacks))):
        a, base, b = match.groups()
        s = s[:match.start()] + callback(a, base, b) + s[match.end():]
    assert '<<<<<<<' not in s, rel
    write(rel, s, reason)
    return s


# Source files whose ONLY donor changes were compatibility wrappers.
for rel in ('src/ios/Shared/ShareCoordinator.swift', 'src/ios/Shared/Config/Confirm/ConfigConfirmSheet.swift'):
    write(rel, upstream(rel), 'Official declarations moved to dedicated files; do not reintroduce old compatibility copies')

rel = 'src/ios/Views/Settings/ToolsSettingsView.swift'
resolve(rel, [lambda a, o, b: b, lambda a, o, b: b], 'Keep new environment, JIT, optimization settings; AgentToolSwitch already lives in official 1.16')
rel = 'src/ios/Views/Settings/OffloadPermissionSettingsView.swift'
resolve(rel, [lambda a, o, b: a + '\n' + b], 'Preserve official PermissionsList and add the category row implementation')
rel = 'src/ios/Views/Chat/OffloadPermissionDialog.swift'
s = resolve(rel, [lambda a, o, b: b], 'Use Pro risk details and approval buttons, retain official description localization below')
s = s.replace('Text(request.description)', 'Text(AppLocalized(String.LocalizationValue(request.description)))')
write(rel, s, 'Localized the retained description using the official resolver')
rel = 'src/ios/MinisApp.swift'
resolve(rel, [lambda a, o, b: a + b], 'Keep 1.16 keyboard/scheduler startup and add nonblocking device probe')
rel = 'src/ios/Agent/Jobs/HelperRunner.swift'
resolve(rel, [lambda a, o, b: a], 'Keep official runningAgentText; optimization freeze already merged separately')
rel = 'src/ios/Agent/Chat/AIChatViewModel+Persistence.swift'
resolve(rel, [lambda a, o, b: b + replace(a, '            var subSource:', '            resolvedModelID = entry.model.id\n            var subSource:')], 'Freeze settings on every creation tier, including the official draft-model selection tier')
rel = 'src/ios/Agent/Chat/AIChatViewModel+ConcurrentTools.swift'
s = resolve(rel, [
    lambda a, o, b: replace(a, 'executeCommand(command, timeout: timeout) {', 'executeCommand(command, timeout: timeout, lineCallback: {'),
    lambda a, o, b: replace(a, 'networkImageError ?? Self.readImageFailureText', 'networkImageError ?? DeviceFilePolicy.imageReadFailureMessage(path: pathArg) ?? Self.readImageFailureText'),
], 'Retain 1.16 URL owner/network handling and Pro streamed progress/device diagnostics')
s = s.replace('blockIdx < messages[blockIdx].blocks.count', 'blockIdx < messages[msgIdx].blocks.count')
write(rel, s, 'Fix original docs-tool bounds check to index the message, not the block as a message')
rel = 'src/ios/Agent/ISH/ISHExecutionCoordinator.swift'
s = resolve(rel, [lambda a, o, b: a], 'Spawn moved to spawnQueue in 1.16: do not resurrect the old synchronous spawn block')
s = s.replace('lineCallback: @escaping (String) -> Void,\n', 'lineCallback: @escaping (String) -> Void,\n        partialCallback: @escaping (String) -> Void = { _ in },\n') if 'partialCallback: @escaping' not in s else s
# Auto-merge added the signatures and forwarding; the relocated spawn needs this callback.
needle = '                    lineCallback(line)\n                }, completion:'
s = replace(s, needle, '                    lineCallback(line)\n                }, partialCallback: { partial, _ in\n                    partialCallback(partial)\n                }, completion:')
s = s.replace('partialCallback: @escaping (String) -> Void,', 'partialCallback: @escaping (String) -> Void = { _ in },')
write(rel, s, 'Wire progress to the actual 1.16 spawn; default callback preserves existing coordinator callers')
rel = 'src/ios/iSH/ISHShellExecutor.m'
s = resolve(rel, [lambda a, o, b: b + a], 'Place official spawn-pending accounting in the new partial-callback implementation')
rel = 'src/ios/iSH/ISHKernel.m'


def kernel_categories(a, old, b):
    # The normalized diff3 conflict contains two COMPLETE category blocks.
    # Neither shares a closing brace/@end with the context after the conflict.
    # Adding a close between them caused archive 51827041547:4114/4116.
    assert a.rstrip().endswith('}\n\n@end'), 'official network categories are not complete'
    assert b.rstrip().endswith('}\n\n@end'), 'donor JIT category is not complete'
    return a + '\n' + b


resolve(rel, [kernel_categories], 'Keep complete official netfs/xnet categories and append complete donor JITSubstrate category without extra closing tokens')
rel = 'src/ios/Agent/Chat/AIChatViewModel+Fallback.swift'
s = resolve(rel, [
    lambda a, o, b: '                currentProvider.applySystemPromptStablePrefix(systemPromptStable)\n' + a,
    lambda a, o, b: '                currentProvider.applySystemPromptStablePrefix(systemPromptStable)\n' + a,
    lambda a, o, b: a,
], 'Keep official trace/retry/empty-response algorithms and pass the stable system-prefix feature into them')
# The third call was rewritten upstream; forward the new prefix there as well.
needle = '                    systemPrompt: currentSystemPrompt,\n                    tools: tools,'
s = replace(s, needle, '                    systemPrompt: currentSystemPrompt,\n                    systemPromptStable: systemPromptStable,\n                    tools: tools,')
write(rel, s, 'Forward stable prefix through the new EmptyResponseGroupLoop request')
rel = 'src/ios/Agent/Chat/AIChatViewModel+SystemPrompt.swift'
s = resolve(rel, [
    lambda a, o, b: b,
    lambda a, o, b: a,
    lambda a, o, b: '            + ToolDocCatalog.manualBeginMarker\n' + a,
    lambda a, o, b: a + '            + ToolDocCatalog.manualEndMarker\n',
], 'Keep official platform/manual/time guidance while retaining the Pro stable/dynamic split and tool-document markers')
# 1.16 removed the old clock fields; the dynamic half is frozen after this call.
a = s.index('    private var approximateTimeString: String {')
b = s.index('    /// [T-ctx-measure-outbound]', a)
s = s[:a] + '''    private var approximateTimeString: String {
        let format = DateFormatter()
        format.dateFormat = ModelOptimizationSettings.isOptimized(for: sessionId) ? "yyyy-MM-dd" : "yyyy-MM-dd HH:00"
        format.timeZone = .current
        return format.string(from: Date())
    }

''' + s[b:]
write(rel, s, 'Adapt frozen date construction to removal of old clock-storage fields')

# Merge network-file reads and device reads without giving either namespace
# the other namespace's buffers, metadata, or fallback behavior.
rel = 'src/ios/Agent/Chat/AIChatViewModel+FileTools.swift'
network_prefix = []


def file_head(a, old, b):
    # Keep network IO preparation. Device resolution below supplies the host URL.
    before, local = a.split('        let hostURL: URL\n', 1)
    network_prefix.append(before)
    return before + b


def file_read(a, old, b):
    # Surround the full Pro hybrid fallback with the official remote-data case.
    end = '            }\n'
    assert b.endswith(end)
    body = b[:-len(end)]
    body = replace(body, '        do {\n', '        if let remoteData {\n            fileData = remoteData\n        } else {\n        do {\n')
    return body + '            }\n        }\n'


s = resolve(rel, [
    file_head,
    lambda a, o, b: replace(b, 'guard FileManager.default.fileExists', 'guard remoteData != nil || FileManager.default.fileExists'),
    file_read,
    lambda a, o, b: '        if !AgentRunEnvironment.isStrictlyDevice {\n' + a + '        }\n',
    lambda a, o, b: a + '\n' + b,
], 'Preserve both official network windows/snapshots and Pro device file allowlist/remap/fallback')
s = replace(s, '        guard let hostURL = resolutionURL else {', '        guard let hostURL = remoteData != nil ? URL(fileURLWithPath: "/dev/null") : resolutionURL else {')
write(rel, s, 'Use a non-reading sentinel only for the official network-data branch')

# String catalogs merge structurally: official entries win; add only new keys.
rel = 'src/ios/Localizable.xcstrings'
base_catalog = json.loads(upstream(rel))
pro_catalog = json.loads((donor / rel).read_text())
new_keys = []
for key, value in pro_catalog['strings'].items():
    if key not in base_catalog['strings']:
        base_catalog['strings'][key] = value
        new_keys.append(key)
write(rel, json.dumps(base_catalog, ensure_ascii=False, indent=2) + '\n', 'All official keys/values unchanged; add only feature-localization keys')
(reports / 'feature-localization-keys.json').write_text(json.dumps(new_keys, ensure_ascii=False, indent=2) + '\n')

# Retain official package references, settings, targets and versions. Extra
# feature sources are added through the already-synchronized Terminal group.
rel = 'src/ios/Minis.xcodeproj/project.pbxproj'
write(rel, upstream(rel), 'Retain official 1.16 project; feature sources/resources are registered separately')
(reports / 'explicit-resolutions.json').write_text(json.dumps(log, indent=2) + '\n')
print('Explicit source resolutions:', len(log))
