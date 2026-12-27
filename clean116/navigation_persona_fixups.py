#!/usr/bin/env python3
from pathlib import Path
import re
import sys

def apply(app):
    ios = Path(app) / 'src/ios'
    changes = {}
    nl, q = chr(10), chr(34)
    def read(rel):
        if rel not in changes: changes[rel] = (ios / rel).read_text()
        return changes[rel]
    sheet = 'Views/Settings/SettingsSheet.swift'
    targets = {
        'ProviderInstancesView()':'providers', 'MMKRelaySettingsView()':'relay',
        'ModelGroupsView()':'modelGroups', 'UsageStatsView()':'usage',
        'AppearanceSettingsView()':'appearance', 'ToolsSettingsView()':'tools',
        'HelperSettingsView()':'helpers', 'SkillsManagementView()':'skills',
        'SoulSettingsView()':'soul', 'MemoryManagementView()':'memory',
        'MCPIntegrationsView()':'mcpIntegrations',
        'MMKGitHubSettingsView(service: ModKitRuntime.github)':'github',
        'EnvironmentVariablesView()':'environments', 'StorageManagementView()':'storage',
        'SharedFoldersSettingsView()':'sharedFolders', 'MountedFoldersSettingsView()':'mountedFolders',
        'CloudSyncSettingsV2View()':'cloudSync', 'BackupAndRestoreView()':'backup',
        'MMKProxySettingsView()':'captureProxy', 'OffloadPermissionSettingsView()':'permissions',
        'FaceIDProtectionSettingsView()':'biometric', 'LogManagementView()':'logs', 'AboutView()':'about',
    }
    integration = 'iSH/Terminal/ModKit/ModKitIntegration.swift'
    old_help = '设置 → 扩展功能 → 宿主访问'
    new_help = '设置 → 挂载外部目录 → 宿主访问'
    contents = read(integration)
    assert contents.count(old_help) + contents.count(new_help) == 1
    changes[integration] = contents.replace(old_help, new_help)
    tools = 'Views/Settings/ToolsSettingsView.swift'
    old_analysis = 'MMKAnalysisSettingsView(settings: ModKitRuntime.analysis, probe: { try await ModKitRuntime.probeAnalysisTools() })'
    new_analysis = 'MMKAnalysisSettingsView(settings: ModKitRuntime.analysis, probe: { try await ModKitRuntime.probeAnalysisTools() }, targets: { AnyView(MMKTargetAppsView(catalog: ModKitInstalledCatalog(), delivery: ModKitRuntime.analysisDelivery)) })'
    contents = read(tools)
    assert contents.count(old_analysis) + contents.count(new_analysis) == 1
    changes[tools] = contents.replace(old_analysis, new_analysis)
    def write_changes():
        changed = []
        for rel, text in changes.items():
            path = ios / rel
            if path.read_text() != text:
                path.write_text(text)
                changed.append(rel)
        return changed
    text = read(sheet)
    if '    @State private var navPath: [SettingsDestination] = []' in text:
        assert 'NavigationLink {' not in text.split('            .navigationDestination(',1)[0]
        engine = next((ios/'iSH/Terminal/ModKit').glob('*_PersonaEngine.swift')).read_text()
        assert 'public static let builtinTemplates: [MMKPersona] = []' in engine
        assert 'public static let defaultTail = '+q+q in engine
        assert text.count('.accessibilityIdentifier('+q+'settings.row.') == 27
        return write_changes()
    pattern = re.compile(r'NavigationLink [{](?P<body>.*?)[}] label: [{]', re.S)
    def route(match):
        hits = [(dest, case) for dest, case in targets.items() if dest in match['body']]
        assert len(hits) == 1, match[0][:200]
        assert 'NavigationLink' not in match['body']
        return 'NavigationLink(value: SettingsDestination.' + hits[0][1] + ') {'
    text, count = pattern.subn(route, text)
    assert count == len(targets), (count,len(targets))
    cases = ['helpers','relay','github','cloudSync','backup','captureProxy','biometric']
    anchor = '    case providerDetail(instanceId: String)'
    assert text.count(anchor) == 1
    text = text.replace(anchor, ''.join('    case '+c+nl for c in cases)+anchor, 1)
    extra = ['                case .helpers:', '                    HelperSettingsView()',
             '                case .relay:', '                    MMKRelaySettingsView()',
             '                case .github:', '                    MMKGitHubSettingsView(service: ModKitRuntime.github)',
             '                case .cloudSync:', '                    if #available(iOS 17.0, *) { CloudSyncSettingsV2View() }',
             '                case .backup:', '                    BackupAndRestoreView()',
             '                case .captureProxy:', '                    MMKProxySettingsView()',
             '                case .biometric:', '                    FaceIDProtectionSettingsView()']
    anchor = nl + '                switch dest {' + nl
    assert text.count(anchor) == 1
    text = text.replace(anchor, anchor+nl.join(extra)+nl, 1)
    anchor = '            .navigationTitle('+q+'Settings'+q+')'
    assert text.count(anchor) == 1
    text = text.replace(anchor, '            .accessibilityIdentifier('+q+'settings.root'+q+')'+nl+anchor, 1)
    text = text.replace('    @State private var navPath = NavigationPath()', '    @State private var navPath: [SettingsDestination] = []')
    text = text.replace('        navPath = NavigationPath()', '        navPath = []')
    # Give each root row a stable identity for navigation regression checks.
    row_pattern = re.compile(r'NavigationLink[(]value: SettingsDestination[.](?P<case>\w+)[)] [{]')
    matches = list(row_pattern.finditer(text))
    assert len(matches) == 27
    for match in reversed(matches):
        opening = text.index('{', match.start())
        depth, close = 0, None
        for i in range(opening,len(text)):
            if text[i] == '{': depth += 1
            elif text[i] == '}':
                depth -= 1
                if depth == 0: close=i+1;break
        assert close is not None
        indent = ' ' * (len(text[:match.start()].split(nl)[-1]))
        modifiers = nl+indent+'.accessibilityIdentifier('+q+'settings.row.'+match['case']+q+')'
        text = text[:close]+modifiers+text[close:]
    changes[sheet] = text
    engine = next((ios/'iSH/Terminal/ModKit').glob('*_PersonaEngine.swift'))
    rel = str(engine.relative_to(ios)); text = read(rel)
    text, count = re.subn(r'^    public static let defaultTail=.*$', '    public static let defaultTail = '+q+q, text, flags=re.M)
    assert count == 1
    start = text.index('    /// Literal constants recovered from the donor; defaults are all disabled.')
    end = text.index('    @Published public private(set) var personas:',start)
    text = text[:start] + '    /// User configurations only. No shipped prompt presets.'+nl+'    public static let builtinTemplates: [MMKPersona] = []'+nl+text[end:]
    start = text.index('                var next=loaded')
    end = text.index(nl+'            } catch { loadError=',start)
    migration = ['                // Remove shipped presets, preserve every custom entry.',
                 '                let custom = loaded.filter { !$0.builtin }',
                 '                personas = Self.singleSelection(custom)',
                 '                if custom.count != loaded.count { try persist(personas) }']
    text = text[:start]+nl.join(migration)+text[end:]
    text = text.replace('请先导入正确 JSON 或明确恢复模板，原文件尚未改写。','请先导入正确 JSON 或明确清理内置配置，原文件尚未改写。')
    changes[rel] = text
    view = next((ios/'iSH/Terminal/ModKit').glob('*_PersonaViews.swift'))
    rel = str(view.relative_to(ios)); text = read(rel)
    start = text.index('            Section('+q+'主导权回收尾注（固定在 system 末尾）'+q+') {')
    end = text.index('            Section {',start+1)
    text = text[:start]+text[end:]
    anchor = '                ForEach(store.personas) { item in'
    empty = ['                if store.personas.isEmpty {',
             '                    Text('+q+'暂无思维，请自行添加。'+q+')',
             '                        .foregroundColor(.secondary)',
             '                        .accessibilityIdentifier('+q+'persona.empty'+q+')', '                }']
    assert text.count(anchor) == 1
    text = text.replace(anchor,nl.join(empty)+nl+anchor,1)
    text = text.replace('MMKPersonaEngine.build(system: '+q+'（当前会话 system）'+q+', personas: store.personas, target: nil, model: nil)', 'store.inject(system: '+q+q+', model: nil, target: nil)')
    changes[rel] = text
    root = changes[sheet].split('            .navigationDestination(',1)[0]
    assert 'NavigationLink {' not in root
    assert root.count('NavigationLink(value: SettingsDestination.') == 27
    assert 'id:'+q+'builtin.' not in changes[str(engine.relative_to(ios))]
    return write_changes()

if __name__=='__main__':
    print('Applied navigation and empty persona defaults:',apply(Path(sys.argv[1])))
