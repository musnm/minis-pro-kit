#!/usr/bin/env python3
"""Repair pro-kit code displaced by the upstream 1.16 merge."""
from pathlib import Path
import re
import subprocess
import sys

root = Path(sys.argv[1] if len(sys.argv) > 1 else 'app') / 'src/ios'
patch = (Path(__file__).resolve().parent / 'ios-only.patch').read_text()
changed = set()

def read(relative):
    return (root / relative).read_text()

def save(relative, text):
    path = root / relative
    if path.read_text() != text:
        path.write_text(text)
        changed.add(path)

def once(text, old, new, label):
    assert text.count(old) == 1, f'{label}: expected one repair site, got {text.count(old)}'
    return text.replace(old, new, 1)

def added_tail(relative, marker):
    section = patch.split(f'diff --git a/src/ios/{relative} b/src/ios/{relative}\n', 1)
    assert len(section) == 2, relative
    section = section[1].split('\ndiff --git ', 1)[0]
    offset = section.index('+' + marker)
    lines = section[offset:].splitlines()
    assert all(line.startswith('+') or not line for line in lines), relative
    return '\n'.join(line[1:] for line in lines if line.startswith('+')) + '\n'

relative = 'Views/Settings/ToolsSettingsView.swift'
text = read(relative)
assert 'enum ModelOptimizationSettings {' not in text
text += '\n' + added_tail(relative, '// MARK: - Acceleration modes')
save(relative, text)
relative = 'Views/Settings/OffloadPermissionSettingsView.swift'
text = read(relative)
assert 'private struct CategoryPermissionRow: View {' not in text
text += '\n' + added_tail(relative, '/// One action category with a Menu on the right (spec §5.5 Section 2).')
save(relative, text)

# New 1.16 runtime localization keys must use the same iOS compatibility
# value type as AppLocalized, preserving the chosen in-app language.
for path in sorted(root.rglob('*.swift')):
    if any(part in ('MinisTests', 'MinisUITests', 'SharedWidgets') for part in path.relative_to(root).parts):
        continue
    text = path.read_text()
    updated = text.replace('String.LocalizationValue(', 'Compat14LocalizationValue(')
    if updated != text:
        path.write_text(updated)
        changed.add(path)

for relative in ['Views/Providers/OnboardingModelSelectionView.swift',
                 'Views/Settings/SettingsSheet.swift']:
    text = read(relative)
    assert '@Environment(\\.presentationMode) private var presentationMode' in text
    text, count = re.subn(r'(?<![.\w])dismiss\(\)', 'presentationMode.wrappedValue.dismiss()', text)
    assert count > 0, relative
    save(relative, text)
relative = 'Views/Skills/SkillsManagementView.swift'
text = read(relative)
start = text.index('private struct ImportSkillSheet: View {')
end = text.index('\nprivate struct ', start + 1)
segment = text[start:end]
segment, count = re.subn(r'(?<![.\w])dismiss\(\)', 'presentationMode.wrappedValue.dismiss()', segment)
assert count == 2, count
save(relative, text[:start] + segment + text[end:])

relative = 'Views/Settings/SoulSettingsView.swift'
text = once(read(relative), 'item.loadTransferable(type: Data.self)', 'item.loadData()', relative)
save(relative, text)
relative = 'Views/Settings/EnvironmentVariablesView.swift'
text = once(read(relative), '@FocusState private var focusedField: Field?', '@State private var focusedField: Field?', relative)
text = once(text, '.focused($focusedField, equals: .value)', '.compat14Focused(Compat14FocusBinding.isFocused($focusedField, equals: .value))', relative)
text = text.replace('.textInputAutocapitalization(.never)', '.compat14TextInputAutocapitalization(.never)')
text = text.replace('.submitLabel(.next)', '.compat14SubmitLabel(.next)')
text = text.replace('.onSubmit { focusedField = .note }', '.compat14OnSubmit { focusedField = .note }')
save(relative, text)

relative = 'Views/Settings/SettingsSheet.swift'
text = read(relative)
start_marker = '            .navigationDestination(for: SettingsDestination.self) { dest in\n'
end_marker = '            .onAppear {\n                if Self.presentStart > 0 {'
start = text.index(start_marker)
end = text.index(end_marker, start)
block = text[start + len(start_marker):end]
assert block.endswith('            }\n')
block = block[:-len('            }\n')]
block = once(block, '                case .tools:\n                    ToolsSettingsView()\n', '                case .tools:\n                    ToolsSettingsView()\n                case .modelOptimization:\n                    ModelOptimizationSettingsView()\n', relative)
text = text[:start] + text[end:]
method = '    @ViewBuilder\n    private func settingsDestination(_ dest: SettingsDestination) -> some View {\n' + '\n'.join(line[8:] if line.startswith('        ') else line for line in block.splitlines()) + '\n    }\n\n'
anchor = '    private func settingsRow('
assert text.count(anchor) == 1
text = text.replace(anchor, method + anchor, 1)
text = once(text, '            }        } destination: { dest in', '            }\n        } destination: { dest in', relative)
save(relative, text)

# Bound the type-checker's expression at the panel's layout and gesture
# stages; the modifier order and callbacks stay unchanged.
relative = 'Views/Chat/Voice/InlineVoiceInputView.swift'
text = once(read(relative), '    var body: some View {\n        Group {\n            if expanded {', '    private var panelLayout: some View {\n        Group {\n            if expanded {', relative)
anchor = '        .coordinateSpace(name: Self.panelSpace)\n'
text = once(text, anchor, '    }\n\n    private var panelGestures: some View {\n        panelLayout\n' + anchor, relative)
anchor = '        .onChange(of: transcriptScroll.pullDownCount) { _ in\n'
text = once(text, anchor, '    }\n\n    var body: some View {\n        panelGestures\n' + anchor, relative)
save(relative, text)

# An unavailable App Group is allowed on some TrollStore/re-signed installs.
# Do not trap on the first SOUL.md lookup: keep FileProvider-backed paths when
# present, and use durable app-private storage otherwise.
relative = 'Agent/Chat/AIChatViewModel+RequestBudget.swift'
text = once(read(relative), '''    /// App Group container root for FileProvider-visible directories.
    /// Everything under this path is exposed to iOS Files via the replicated
    /// FileProvider extension. Keep ONLY user-facing subdirs (shared, skills,
    /// memory) here — anything else leaks into "On My iPhone → Minis".
    nonisolated static var minisAppGroupRoot: URL {
        AppDirectories.appGroupContainer(SharedContainerStore.appGroupID)!
            .appendingPathComponent("MinisFileProvider", isDirectory: true)
    }

    /// App Group subdirectory for private metadata that must NOT be exposed
    /// to iOS Files (mounted-folders.json, FileProvider extension logs, etc).
    /// Sibling of `minisAppGroupRoot` inside the same App Group container.
    nonisolated static var minisConfigRoot: URL {
        let url = AppDirectories.appGroupContainer(SharedContainerStore.appGroupID)!
            .appendingPathComponent("MinisConfig", isDirectory: true)
        try? FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }''', '''    /// App Group container when its entitlement is present. TrollStore or a
    /// re-signing tool can omit that entitlement; keep the main app usable with
    /// durable private storage instead of trapping on a nil container.
    nonisolated static var minisAppGroupContainer: URL {
        if let container = AppDirectories.appGroupContainer(SharedContainerStore.appGroupID) {
            return container
        }
        let fallback = AppDirectories.applicationSupport
            .appendingPathComponent("OpenMinisFallback", isDirectory: true)
        try? FileManager.default.createDirectory(at: fallback, withIntermediateDirectories: true)
        return fallback
    }

    /// FileProvider-visible directories use the shared container when it is
    /// available, and app-private storage otherwise.
    nonisolated static var minisAppGroupRoot: URL {
        minisAppGroupContainer.appendingPathComponent("MinisFileProvider", isDirectory: true)
    }

    /// Private metadata root, outside the FileProvider-visible tree.
    nonisolated static var minisConfigRoot: URL {
        let url = minisAppGroupContainer.appendingPathComponent("MinisConfig", isDirectory: true)
        try? FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }''', relative)
save(relative, text)

print('Repaired Swift files:', len(changed), flush=True)
for path in sorted(changed):
    print(path, flush=True)
subprocess.run(['xcrun', 'swiftc', '-frontend', '-parse', *map(str, sorted(changed))], check=True, timeout=180)
