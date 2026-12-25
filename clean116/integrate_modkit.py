#!/usr/bin/env python3
"""Integrate the non-bypass ModKit modules into the real 1.16 agent call sites."""
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
import sys

p = argparse.ArgumentParser()
p.add_argument('--app', type=Path, required=True)
p.add_argument('--kit', type=Path, required=True)
p.add_argument('--report', type=Path, required=True)
a = p.parse_args()
app, kit, report = a.app, a.kit, a.report
ios = app / 'src/ios'
dest = ios / 'iSH/Terminal/ModKit'
dest.mkdir(parents=True, exist_ok=True)
modules = ['03-host-access/reconstruction', '05-reverse-toolchain/reconstruction', '07-persona-injection/reconstruction', '15-github-connection', '16-terminal', '17-context-window']
files = []
for module in modules:
    root = kit / 'features' / module
    files += sorted((root / 'Sources').rglob('*.swift')) if (root / 'Sources').exists() else [root / name for name in ('PersonaEngine.swift', 'PersonaViews.swift')]
texts = {f: f.read_text() for f in files}
names = set()
for value in texts.values():
    names.update(re.findall(r'\b(?:struct|class|enum|protocol)\s+(\w+)', value))
pattern = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\b(?:' + '|'.join(sorted(names, key=len, reverse=True)) + r')\b')
for i, (file, value) in enumerate(texts.items()):
    value = pattern.sub(lambda m: 'MMK' + m[0] if m[0] in names else m[0], value)
    value = value.replace('if size <= max(0, inlineLimit)', 'if size <= Int64(max(0, inlineLimit))')
    value = value.replace('public init(manager: MMKHostAccessManager = .shared)', 'public init(manager: MMKHostAccessManager)')
    (dest / (str(i) + '_' + file.name)).write_text(value)
(dest / 'ModKitIntegration.swift').write_text((kit / 'build/ModKitIntegration.swift').read_text())


def patch(path, old, new):
    s = path.read_text()
    assert s.count(old) == 1, (str(path), old[:120], s.count(old))
    path.write_text(s.replace(old, new))


# Repair a concrete upstream API mismatch recorded by its own verification.
catalog = next(dest.glob('*_AppCatalog.swift'))
patch(catalog, '    public init(workspace: URL) { self.workspace = workspace }', '''    private let onCopy: (URL) -> Void
    private let displayPath: (URL) -> String
    public init(workspace: URL, onCopy: @escaping (URL) -> Void = { _ in }, displayPath: @escaping (URL) -> String = { $0.path }) {
        self.workspace = workspace
        self.onCopy = onCopy
        self.displayPath = displayPath
    }
    public func visiblePath(_ url: URL) -> String { displayPath(url) }''')
patch(catalog, '        return destination', '        onCopy(destination)\n        return destination')
# A settings row is added, but existing settings/providers are not rebuilt.
patch(ios / 'Views/Settings/SettingsSheet.swift', '                Section("Agent Runtime") {', '                Section { NavigationLink { ModKitSettingsView() } label: { Label("扩展功能", systemImage: "wrench.and.screwdriver") } }\n                Section("Agent Runtime") {')
# Register before on-demand slimming so docs describe extension tools too.
patch(ios / 'Agent/Chat/AIChatViewModel+ToolDefinitions.swift', '        // [T-tool-loading-mode] onDemand:', '        tools += ModKitRuntime.toolDefinitions()\n\n        // [T-tool-loading-mode] onDemand:')
patch(ios / 'Agent/Chat/AIChatViewModel+ConcurrentTools.swift', '        switch tu.name {\n        case "shell_execute":', '''        switch tu.name {
        case "github", "host_access", "host_file", "r2_execute", "binutils_query", "file_query":
            do { toolOutput = try await modKitExecute(name: tu.name, args: toolArgs); toolSuccess = true }
            catch { toolOutput = String(describing: error); toolSuccess = false }
        case "shell_execute":
            guard ModKitRuntime.terminal.allowAIShell else { toolOutput = "AI 终端调用已关闭"; toolSuccess = false; break }''')
p = ios / 'Agent/Chat/AIChatViewModel+AgentLoop.swift'
s = p.read_text()
needle = 'systemPrompt: userSystemPrompt,'
request_count = s.count(needle)
assert request_count > 0
s = s.replace(needle, 'systemPrompt: ModKitRuntime.inject(userSystemPrompt, model: activeModel.id),')
p.write_text(s)
p = ios / 'Agent/Chat/AIChatViewModel+Misc.swift'
s = p.read_text()
start = s.index('    func resolvedContextWindow(for model: LLMModel)')
end = s.index('\n    /// The bound group', start)
s = s[:start] + '''    func resolvedContextWindow(for model: LLMModel) -> (window: Int, isUserCap: Bool) {
        let value = ModKitRuntime.context.resolve(modelWindow: model.contextWindowTokens, session: sessionId, groupWindow: activeGroupContextLimit())
        return (value.window, value.isUserCap)
    }
''' + s[end:]
p.write_text(s)
patch(ios / 'Agent/Chat/AIChatViewModel+Compaction.swift', '    func checkContextBeforeSend(site: String = "pre-send") -> ContextPolicy.CheckResult {', '    func checkContextBeforeSend(site: String = "pre-send") -> ContextPolicy.CheckResult {\n        if !ModKitRuntime.context.resolve(modelWindow: 0, session: sessionId).autoCompactEnabled { return .ok }')
# Use reviewed upstream hooks. Adapt the moved shell invocation, do not replace
# official partial-output/URL-owner behavior.
script = kit / 'build/install_native_terminal.py'
s = script.read_text()
s = s.replace("old='result = try await executeCommand(command, timeout: timeout) { [weak self] line in'", "old='result = try await executeCommand(command, timeout: timeout, lineCallback: { [weak self] line in'")
s = s.replace("new='result = try await modKitExecuteShell(command, timeout: timeout) { [weak self] line in'", "new='result = try await modKitExecuteShell(command, timeout: timeout, lineCallback: { [weak self] line in'")
s = s.replace('lineCallback:@escaping(String)->Void) async throws -> CommandResult', 'lineCallback:@escaping(String)->Void,partialCallback:@escaping(String)->Void = {_ in}) async throws -> CommandResult')
s = s.replace('executeCommand(script,timeout:timeout,lineCallback:lineCallback)', 'executeCommand(script,timeout:timeout,lineCallback:lineCallback,partialCallback:partialCallback)')
script.write_text(s)
subprocess.run([sys.executable, str(kit / 'build/complete_feature_hooks.py'), '--upstream', str(app), '--repo', str(kit)], check=True)
# Use the installed tool probe and delivery object, rather than disabled UI.
p = dest / 'ModKitIntegration.swift'
s = p.read_text().replace('MMKAnalysisSettingsView(settings: ModKitRuntime.analysis)', 'MMKAnalysisSettingsView(settings: ModKitRuntime.analysis, probe: { try await ModKitRuntime.probeAnalysisTools() })')
s = s.replace('MMKBinaryDelivery(workspace: FileManager.default.temporaryDirectory.appendingPathComponent("ModKitDelivery"))', 'ModKitRuntime.analysisDelivery')
# A new preference must not override the Pro App/Device/Hybrid router until
# the user has actually chosen a ModKit terminal privilege.
s = s.replace('static let terminal = MMKTerminalSettings()', '''static let terminal: MMKTerminalSettings = {
        if UserDefaults.standard.object(forKey: "terminal.privilege") == nil {
            UserDefaults.standard.set(MMKTerminalPrivilege.ishRoot.rawValue, forKey: "terminal.privilege")
        }
        return MMKTerminalSettings()
    }()''')
p.write_text(s)
# Permission requests must be reachable from a conversation, not only from
# the settings screen (which may be closed while an AI tool is running).
p = ios / 'Views/Chat/OffloadPermissionDialog.swift'
s = p.read_text()
# Reuse the existing app-level permission manager for the ModKit tools. The
# gate is already before dispatch; explicit host grants remain additional.
# No crypto-bypass/exploit/decryption binaries or modules are copied.
report.mkdir(parents=True, exist_ok=True)
(report / 'modkit-integration.json').write_text(json.dumps({'modules': modules, 'source_files': len(files), 'request_sites': request_count, 'source_hooks': 'installed', 'compile': 'pending', 'device_validation': 'not-run', 'not_integrated': ['01-dynamic-injector', '02-kfd-trustcache', '04-hook-compiler', '06-mitm-proxy', '08-stealth-js', '09-relay-quota', '12-decryptor', '13-sideload-toolkit', '14-branding'], 'official_features_retained': ['10-cloud-backup/rclone', '11-live-activity']}, indent=2) + '\n')
print('ModKit source hooks installed; unintegrated modules explicitly reported')
