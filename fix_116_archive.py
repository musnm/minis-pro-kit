#!/usr/bin/env python3
"""Repair type-checking conflicts exposed by the first 1.16 archive."""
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
    if text != path.read_text():
        path.write_text(text)
        changed.add(path)

def once(text, old, new, label):
    assert text.count(old) == 1, f'{label}: expected one site, got {text.count(old)}'
    return text.replace(old, new, 1)

def section(relative):
    marker = f'diff --git a/src/ios/{relative} b/src/ios/{relative}\n'
    assert patch.count(marker) == 1, relative
    return patch.split(marker, 1)[1].split('\ndiff --git ', 1)[0]

# Restore the original pro-kit routing enum, without replacing the 1.16 UI.
relative = 'Views/Settings/ToolsSettingsView.swift'
text = read(relative)
assert 'enum AgentRunEnvironment:' not in text
source = section(relative)
start = source.index('+enum AgentRunEnvironment:')
end = source.index('\n struct ToolsSettingsView:', start)
lines = source[start:end].splitlines()
assert all(line.startswith('+') for line in lines)
text += '\n' + '\n'.join(line[1:] for line in lines) + '\n'
save(relative, text)

# The original allowlist and canonicalisation policy was dropped at EOF.
relative = 'Agent/Chat/AIChatViewModel+FileTools.swift'
text = read(relative)
assert 'enum DeviceFilePolicy {' not in text
source = section(relative)
start = source.index('+// MARK: - [T-device-shell] Device filesystem policy')
lines = source[start:].splitlines()
assert all(line.startswith('+') or not line for line in lines)
text += '\n' + '\n'.join(line[1:] for line in lines if line.startswith('+')) + '\n'
save(relative, text)

relative = 'Agent/Chat/AIChatViewModel+Persistence.swift'
text = read(relative)
anchor = '    private func createInitialBinding(for sessionId: String, preserveThinkingLevel: Bool = false) async {\n        let store = ProviderConfigStore.shared\n'
text = once(text, anchor, anchor + '        var resolvedModelID: String?\n        defer { ModelOptimizationSettings.freeze(for: sessionId, modelID: resolvedModelID) }\n        defer { ToolLoadingSettings.freeze(for: sessionId, isHelper: isHelper) }\n', relative)
anchor = '           let entry = store.entry(for: entryId) {\n            var subSource: SessionModelSource? = nil'
text = once(text, anchor, '           let entry = store.entry(for: entryId) {\n            resolvedModelID = entry.model.id\n            var subSource: SessionModelSource? = nil', relative)
save(relative, text)

relative = 'Agent/Chat/AIChatViewModel+SystemPrompt.swift'
text = read(relative)
anchor = '    func buildDynamicPrompt() -> String {\n        var parts: [String] = []\n'
text = once(text, anchor, anchor + '        let dateFormatter = DateFormatter()\n        dateFormatter.locale = Locale(identifier: "en_US_POSIX")\n        dateFormatter.timeZone = .current\n        dateFormatter.dateFormat = ModelOptimizationSettings.isOptimized(for: sessionId) ? "yyyy-MM-dd" : "yyyy-MM-dd HH:00"\n        let approximateTimeString = dateFormatter.string(from: Date())\n', relative)
save(relative, text)

# Keep each sheet's existing presentationMode convention consistent.
for relative in [
    'Agent/BrowserUse/BrowserSheetView.swift',
    'Views/ContentView/Sidebar/FolderPickerSheet.swift',
    'Views/Providers/ProviderInstanceDetailView.swift',
    'Views/Providers/SessionModelPicker.swift',
    'Views/Chat/MinisMediaViews.swift',
    'Views/Chat/Media/VideoPlayer.swift',
    'Views/Chat/Media/ImagePreview.swift',
    'Views/Chat/Media/AudioPreview.swift',
    'Views/Chat/Media/MessageImageGallery.swift',
    'Views/Chat/WebPreviewSheet.swift',
]:
    text = read(relative)
    text = text.replace('@Environment(\\.dismiss) private var dismiss', '@Environment(\\.presentationMode) private var presentationMode')
    assert '@Environment(\\.presentationMode)' in text, relative
    text = re.sub(r'(?<![.\w])dismiss\(\)', 'presentationMode.wrappedValue.dismiss()', text)
    save(relative, text)

relative = 'Agent/BrowserUse/BrowserSheetView.swift'
text = once(read(relative), 'var focused: FocusState<Bool>.Binding', 'var focused: Binding<Bool>', relative)
text = once(text, '.focused(focused)', '.compat14Focused(focused)', relative)
save(relative, text)
relative = 'Views/ContentView/Sidebar/FolderPickerSheet.swift'
text = once(read(relative), '@FocusState private var nameFieldFocused: Bool', '@State private var nameFieldFocused: Bool = false', relative)
save(relative, text)
relative = 'Views/ContentView/ContentView+FAB.swift'
text = once(read(relative), '.focused($searchFocused)', '.compat14Focused($searchFocused)', relative)
save(relative, text)

# Native alert builders need native Buttons; data builders use compat APIs.
relative = 'Views/Sync/CloudSyncSettingsV2View.swift'
text = read(relative)
start = text.index('.alert("Device Name",')
segment = text[start:]
segment = once(segment, 'CompatAlertAction(AppLocalized("Cancel"), role: .cancel)', 'Button(AppLocalized("Cancel"), role: .cancel)', relative)
save(relative, text[:start] + segment)
relative = 'Views/Settings/StorageManagementView.swift'
text = read(relative)
start = text.index('.alert("Clean Up Orphaned Session Files?",')
end = text.index('.compatAlert(', start)
segment = once(text[start:end], 'CompatAlertAction("Cancel", role: .cancel)', 'Button("Cancel", role: .cancel)', relative)
text = text[:start] + segment + text[end:]
text = once(text, '.swipeActions(edge: .trailing, allowsFullSwipe: false)', '.compatSwipeActions(edge: .trailing, allowsFullSwipe: false)', relative)
save(relative, text)
relative = 'Views/Settings/MountedFoldersSettingsView.swift'
text = once(read(relative), '.alert(AppLocalized("Error"),', '.compatAlert(AppLocalized("Error"),', relative)
text = once(text, '    var body: some View {\n        List {', '    private var foldersList: some View {\n        List {', relative)
anchor = '        .navigationTitle(LKey("Mount External Folders"))'
text = once(text, anchor, '    }\n\n    var body: some View {\n        foldersList\n' + anchor, relative)
save(relative, text)

relative = 'Agent/MessageList/CollectionViewMessageListV3/Coordinator/MessageListV3Coordinator+CellConfiguration.swift'
text = read(relative)
assert text.count('}.minSize(width: 0, height: 0).margins(.all, 0)') == 2
save(relative, text.replace('}.minSize(width: 0, height: 0).margins(.all, 0)', '}'))
relative = 'Providers/Antigravity/AntigravityProvider.swift'
text = read(relative)
assert text.count('.bytes(for: request)') == 2
save(relative, text.replace('.bytes(for: request)', '.compat14Bytes(for: request)'))
relative = 'MinisApp.swift'
save(relative, once(read(relative), '.dynamicTypeSize(fontSettings.appBaseScale.dynamicTypeSize)', '.compat14DynamicTypeSize(fontSettings.appBaseScale.dynamicTypeSize)', relative))
relative = 'Views/ContentView/Sidebar/SidebarSurfaces.swift'
save(relative, once(read(relative), 'private var shape: AnyShape {', 'private var shape: AnyShapeCompat {', relative))
relative = 'Agent/ISH/AOJITCatalog.swift'
save(relative, once(read(relative), 'let coreRole: LocalizedStringKey?', 'let coreRole: Compat14LocalizationValue?', relative))
relative = 'Views/Rootfs/AOJITSettingsView.swift'
save(relative, once(read(relative), 'let role: String = image.coreRole ?? ""', 'let role: String = image.coreRole?.resolved(in: AppBundle.current) ?? ""', relative))
relative = 'iSH/Terminal/ModKit/MMKImported_08_ProxySettingsView.swift'
save(relative, once(read(relative), 'Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { _ in', 'Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [weak self] _ in', relative))
relative = 'iSH/Terminal/ModKit/MMKImported_13_RelaySettingsView.swift'
text = read(relative)
for value in ['quota.balance', 'quota.used', 'limit']:
    old = '\\(' + value + ', specifier: "%.2f")'
    new = '\\(String(format: "%.2f", ' + value + '))'
    text = once(text, old, new, relative)
save(relative, text)

# Bound logger interpolation separately from the large view lifecycle chain.
relative = 'Views/Chat/AIChatView/AIChatView.swift'
text = read(relative)
count = [0]
def split_log(match):
    indent, expression = match.group(1), match.group(2)
    if len(expression) < 130 or not any(token in expression for token in ('vm.', 'cached.', 'shareCoordinator.')):
        return match.group(0)
    count[0] += 1
    name = f'lifecycleLog{count[0]}'
    return f'{indent}let {name}: String = {expression}\n{indent}minisLogger.info({name})'
text = re.sub(r'(?m)^( +)minisLogger\.info\(("[^\n]+")\)$', split_log, text)
assert count[0] > 0, relative
save(relative, text)

# Availability checks alone cannot hide symbols missing from this SDK.
# Retain the complete iOS 27 implementation for the matching compiler/SDK.
relative = 'Views/ContentView/Support/ToolbarVisibilityPriority.swift'
text = read(relative)
text = once(text, '    @available(iOS 27.0, *)', '    #if compiler(>=6.4)\n    @available(iOS 27.0, *)', relative)
text = once(text, '\n}\n\nextension ToolbarContent', '\n    #endif\n}\n\nextension ToolbarContent', relative)
text = once(text, '        if #available(iOS 27.0, *) {', '        #if compiler(>=6.4)\n        if #available(iOS 27.0, *) {', relative)
text = once(text, '            self\n        }\n    }', '            self\n        }\n        #else\n        self\n        #endif\n    }', relative)
save(relative, text)

def guard_if_blocks(text):
    lines = text.splitlines(keepends=True)
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if re.match(r'\s*if #available\(iOS 27\.[01], \*\)', line):
            indent = line[:len(line) - len(line.lstrip())]
            out.append(indent + '#if compiler(>=6.4)\n')
            depth = 0
            while True:
                item = lines[i]
                out.append(item)
                depth += item.count('{') - item.count('}')
                i += 1
                if depth == 0:
                    break
            out.append(indent + '#endif\n')
        else:
            out.append(line)
            i += 1
    return ''.join(out)

relative = 'Views/Chat/AIChatView/Toolbar/ChatToolbarHost.swift'
text = read(relative)
assert text.count('if #available(iOS 27.') == 4, relative
save(relative, guard_if_blocks(text))
relative = 'Views/ContentView/Support/VerticalBarProbe.swift'
text = guard_if_blocks(read(relative))
anchor = '        guard #available(iOS 27.1, *), let scene = SceneMetrics.activeWindowScene() else { return false }'
text = once(text, anchor, '        #if compiler(>=6.4)\n' + anchor, relative)
anchor = '        return traits.verticalBarEdge != .unspecified'
text = once(text, anchor, anchor + '\n        #else\n        return false\n        #endif', relative)
save(relative, text)
relative = 'Views/ContentView/Support/FoldAvoidance.swift'
text = read(relative)
anchor = '        guard #available(iOS 27.1, *) else { return .zero }'
text = once(text, anchor, '        #if compiler(>=6.4)\n' + anchor, relative)
anchor = '        return clearance(of: own, from: folds, maxShift: maxShift)'
text = once(text, anchor, anchor + '\n        #else\n        return .zero\n        #endif', relative)
save(relative, text)
relative = 'Views/Chat/AIChatView/Floating/FloatingWindowChrome.swift'
text = read(relative)
start = text.index('    private func folds(_ proxy: GeometryProxy) -> [CGRect] {')
end = text.index('\n    private func report(', start)
segment = text[start:end]
segment = once(segment, '        guard #available(iOS 27.1, *) else { return [] }', '        #if compiler(>=6.4)\n        guard #available(iOS 27.1, *) else { return [] }', relative)
assert segment.endswith('    }\n')
segment = segment[:-len('    }\n')] + '        #else\n        return []\n        #endif\n    }\n'
save(relative, text[:start] + segment + text[end:])

print('Archive compatibility repairs:', len(changed), flush=True)
for path in sorted(changed):
    print(path, flush=True)
subprocess.run(['xcrun', 'swiftc', '-frontend', '-parse', *map(str, sorted(changed))], check=True, timeout=180)
