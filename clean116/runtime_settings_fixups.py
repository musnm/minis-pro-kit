#!/usr/bin/env python3
"""Place merged features in native settings and restore existing host grants."""
from pathlib import Path
import sys

def apply(app):
    ios = Path(app) / 'src/ios'
    texts = {}
    def read(rel):
        if rel not in texts:
            texts[rel] = (ios / rel).read_text()
        return texts[rel]
    def patch(rel, old, new):
        text = read(rel)
        if text.count(new) == 1:
            pass
        elif new not in text and text.count(old) == 1:
            texts[rel] = text.replace(old, new, 1)
        else:
            raise RuntimeError(f'{rel}: unexpected anchor {old[:70]!r}')
    def link(destination, title, icon, indent=16):
        p = ' ' * indent
        return (p + 'NavigationLink {\n' + p + '    ' + destination + '\n' + p + '} label: {\n'
                + p + '    Label("' + title + '", systemImage: "' + icon + '")\n' + p + '}\n')

    sheet = 'Views/Settings/SettingsSheet.swift'
    aggregate = '                Section { NavigationLink { ModKitSettingsView() } label: { Label("扩展功能", systemImage: "wrench.and.screwdriver") } }\n'
    text = read(sheet)
    if aggregate in text:
        assert text.count(aggregate) == 1
        texts[sheet] = text.replace(aggregate, '', 1)
    else:
        assert 'ModKitSettingsView()' not in text
    for destination, title, icon, old in [
        ('MMKRelaySettingsView()', '中转站与额度', 'creditcard', '                    NavigationLink {\n                        ModelGroupsView()'),
        ('MMKGitHubSettingsView(service: ModKitRuntime.github)', 'GitHub 连接', 'chevron.left.forwardslash.chevron.right', '                    NavigationLink {\n                        EnvironmentVariablesView()'),
    ]:
        patch(sheet, old, link(destination, title, icon, 20) + old)
    old = '                Section("Network") {\n'
    patch(sheet, old, old + link('MMKProxySettingsView()', '抓包代理', 'network', 20))
    patch(sheet, '    @State private var showFeedbackDialog = false', '    @State private var showFeedbackDialog = false\n    @ObservedObject private var hostWriteApproval = ModKitHostWriteApproval.shared')
    patch(sheet, '        .settingsLayoutDirection()', '''        .alert("宿主文件修改确认", isPresented: Binding(
            get: { hostWriteApproval.pending != nil },
            set: { if !$0 { hostWriteApproval.resolve(false) } }
        )) {
            Button("取消", role: .cancel) { hostWriteApproval.resolve(false) }
            Button("允许本次", role: .destructive) { hostWriteApproval.resolve(true) }
        } message: { Text(hostWriteApproval.pending ?? "") }
        .settingsLayoutDirection()''')

    tools = 'Views/Settings/ToolsSettingsView.swift'
    patch(tools, "Commands run inside the app's own Linux environment. Nothing outside /var/minis is reachable.",
          '命令在应用内的 Linux 环境运行，可访问 Alpine 文件系统、共享目录和已授权的挂载目录；宿主目录仍受当前应用权限限制。')
    patch(tools, 'Text(LKey(AppLocalized("No jailbreak or TrollStore environment was detected.", comment: "Runtime environment row: only the app environment exists")))',
          'Text(DeviceEnvironmentInfo.isDetectionComplete ? "未检测到越狱或 TrollStore 标记；文件访问以实际授权为准。" : "正在检测运行环境…")')
    old = '''            } header: {
                Text(LKey(AppLocalized("Runtime Environment", comment: "Settings section header: where shell commands run")))'''
    new = link('MMKTerminalSettingsView(settings: ModKitRuntime.terminal)', '终端设置', 'terminal')
    new += link('MountedFoldersSettingsView()', 'Mount External Folders', 'externaldrive.badge.plus')
    patch(tools, old, new + old)
    patch(tools, '    @State private var environmentRefresh = 0', '    @State private var environmentRefresh = 0\n    @AppStorage("reverse.stealth.enabled") private var browserPrivacyEnabled = true')
    old = '                toolRow(AppLocalized("Browser Use"), tool: "browser_use", icon: "globe", isOn: $browserEnabled)'
    patch(tools, old, old + '\n                Toggle("浏览器反指纹脚本（新标签页生效）", isOn: $browserPrivacyEnabled)')
    patch(tools, '            userAskSections', '            Section {\n' + link('MMKAnalysisSettingsView(settings: ModKitRuntime.analysis, probe: { try await ModKitRuntime.probeAnalysisTools() })', '逆向分析', 'doc.text.magnifyingglass') + '            }\n            userAskSections')
    patch(tools, '        let selected = AgentRunEnvironment(rawValue: runEnvironment) ?? .app', '        let selected = AgentRunEnvironment.current')
    anchor = '        .navigationTitle(LKey("Model Optimization"))'
    before, after = read(tools).split(anchor, 1)
    block = '            Section {\n' + link('MMKContextLimitSettingsView(settings: ModKitRuntime.context)', '上下文窗口', 'text.alignleft') + '            }\n'
    if block not in before:
        assert before.endswith('        }\n')
        texts[tools] = before[:-10] + block + '        }\n' + anchor + after

    mounts = 'Views/Settings/MountedFoldersSettingsView.swift'
    old = '            if !network.entries.isEmpty {'
    block = '            Section {\n'
    block += link('MMKHostAccessSettingsView(manager: ModKitRuntime.host)', '宿主访问', 'folder.badge.gearshape')
    block += link('MMKTargetAppsView(catalog: ModKitInstalledCatalog(), delivery: ModKitRuntime.analysisDelivery)', '目标 App 管理', 'app.badge')
    patch(mounts, old, block + '            }\n' + old)
    soul = 'Views/Settings/SoulSettingsView.swift'
    old = '            if let saveError {'
    patch(soul, old, '            Section {\n' + link('ModKitPersonaView()', '思维注入', 'sparkles') + '            }\n' + old)

    env = 'Agent/Chat/AIChatViewModel+ISHCommand.swift'
    old = '    /// Start the one-shot probe at launch, off the main thread.'
    patch(env, old, '''    /// A pending probe is not a negative result and never grants access.
    static var isDetectionComplete: Bool {
        cacheLock.lock()
        defer { cacheLock.unlock() }
        return cached != nil
    }

''' + old)
    patch(env, '    var diagnosticText: String {', '    var diagnosticText: String {\n        guard Self.isDetectionComplete else { return "正在检测运行环境…" }')
    patch(env, "No jailbreak or TrollStore markers were found on this device, so commands run inside the app's own Linux environment.",
          '未检测到越狱或 TrollStore 标记，设备终端入口暂不可用。应用内 Linux、共享目录及已授权的外部目录仍可使用；此检测不代表宿主文件的实际读写权限。')

    integration = 'iSH/Terminal/ModKit/ModKitIntegration.swift'
    text = read(integration)
    start = text.find('@MainActor struct ModKitSettingsView: View {')
    if start >= 0:
        end = text.index('@MainActor struct ModKitPersonaView: View {', start)
        texts[integration] = text[:start] + text[end:]
    patch(integration, '    @MainActor private func modKitPrepareHostGuest() async throws {', '    @MainActor func modKitPrepareHostGuest() async throws {\n        _ = ModKitRuntime.host')
    native = 'iSH/Terminal/ModKit/ModKitNativeTerminal.swift'
    old = '        let script="cd "+ModKitRuntime.quoteShell(settings.workingDirectory)'
    patch(native, old, '''        // Apply persisted host grants before a shell command uses their paths.
        if !ModKitRuntime.host.mounted.isEmpty {
            try await modKitPrepareHostGuest()
        }
''' + old)

    # The active production paths must agree after applying the patch.
    assert 'ModKitSettingsView()' not in read(sheet)
    assert 'struct ModKitSettingsView' not in read(integration)
    for rel, token in [
        (sheet, 'MMKGitHubSettingsView(service: ModKitRuntime.github)'),
        (sheet, 'MMKRelaySettingsView()'),
        (sheet, 'MMKProxySettingsView()'),
        (sheet, 'hostWriteApproval.resolve(true)'),
        (tools, 'MMKTerminalSettingsView(settings: ModKitRuntime.terminal)'),
        (tools, 'MMKAnalysisSettingsView(settings: ModKitRuntime.analysis'),
        (tools, 'MMKContextLimitSettingsView(settings: ModKitRuntime.context)'),
        (mounts, 'MMKHostAccessSettingsView(manager: ModKitRuntime.host)'),
        (mounts, 'MMKTargetAppsView(catalog: ModKitInstalledCatalog()'),
        (soul, 'ModKitPersonaView()'),
        (env, 'static var isDetectionComplete: Bool'),
        (native, 'try await modKitPrepareHostGuest()'),
    ]:
        assert read(rel).count(token) == 1, (rel, token)
    assert 'Nothing outside /var/minis is reachable.' not in read(tools)
    prepare = read(integration).split('func modKitPrepareHostGuest() async throws {', 1)[1]
    assert prepare.index('_ = ModKitRuntime.host') < prepare.index('runAppEnvironmentCommand')
    assert read(native).index('modKitPrepareHostGuest()') < read(native).index('let script=')

    # Resolve every expected anchor before writing any file.
    changed = []
    for rel, text in texts.items():
        path = ios / rel
        if path.read_text() != text:
            path.write_text(text)
            changed.append(rel)
    return changed

if __name__ == '__main__':
    changed = apply(Path(sys.argv[1]))
    print('PASS: native feature destinations, accurate environment state, restored host grants')
    print('Changed files:', len(changed))
