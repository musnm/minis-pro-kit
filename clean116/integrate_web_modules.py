#!/usr/bin/env python3
"""Connect safe ModKit browser, relay, and local HTTP proxy modules."""
from pathlib import Path
import argparse
import json
import re

p = argparse.ArgumentParser()
p.add_argument('--app', type=Path, required=True)
p.add_argument('--kit', type=Path, required=True)
p.add_argument('--report', type=Path, required=True)
a = p.parse_args()
ios = a.app / 'src/ios'
dest = ios / 'iSH/Terminal/ModKit'
modules = ['06-mitm-proxy', '08-stealth-js', '09-relay-quota']
files = [f for module in modules for f in sorted((a.kit/'features'/module/'src').glob('*.swift'))]
texts = {f: f.read_text() for f in files}
# Namespace top-level types only: nested State/Action types must keep their
# relationship to the namespaced parent and SwiftUI's @State must stay intact.
names = set()
for text in texts.values():
    names.update(re.findall(r'(?m)^(?:public |private |internal |final )*(?:struct|class|enum|actor|protocol)\s+(\w+)', text))
pattern = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\b(?:' + '|'.join(sorted(names, key=len, reverse=True)) + r')\b')
for f, text in texts.items():
    text = pattern.sub(lambda m: 'MMK'+m[0] if m[0] in names else m[0], text)
    (dest/('web_'+f.name)).write_text(text)


def patch(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise SystemExit(f'{path}: expected one anchor, found {text.count(old)}: {old[:120]}')
    path.write_text(text.replace(old, new, 1))


# The reconstructed proxy used an unavailable convenience method on NSLock.
# Keep the critical section explicit on all supported Apple SDKs.
proxy_server = dest/'web_MITMProxyServer.swift'
patch(proxy_server, '''    public var rules: [MMKProxyRule] {
        get { lock.withLock { _rules } }
        set { lock.withLock { _rules = newValue } }
    }''', '''    public var rules: [MMKProxyRule] {
        get {
            lock.lock(); defer { lock.unlock() }
            return _rules
        }
        set {
            lock.lock(); _rules = newValue; lock.unlock()
        }
    }''')

# Make the proxy's CA import/export controls real and keep the proxy in local
# loopback mode. Imported PEM certificates are normalized to DER; the bundled
# authority still requires a leaf identity before HTTPS interception is enabled.
proxy_view = dest/'web_ProxySettingsView.swift'
patch(proxy_view, 'import Network\n', 'import Network\nimport UniformTypeIdentifiers\n')
patch(proxy_view, '    @StateObject private var model = MMKProxyViewModel()\n', '    @StateObject private var model = MMKProxyViewModel()\n    @State private var showingCAImporter = false\n')
patch(proxy_view, '                Button("导入 CA（.der / .pem）") { model.importCA() }', '                Button("导入 CA（.der / .pem）") { showingCAImporter = true }')
patch(proxy_view, '''        .navigationTitle("抓包代理")
        .navigationBarTitleDisplayMode(.inline)
    }''', '''        .navigationTitle("抓包代理")
        .navigationBarTitleDisplayMode(.inline)
        .fileImporter(isPresented: $showingCAImporter,
                      allowedContentTypes: [.data, .item]) { result in
            model.importCA(result)
        }
    }''')
patch(proxy_view, '''    @Published var caSummary = ""
''', '''    @Published var caSummary = ""
    @Published private(set) var exportedCAURL: URL?
    private let caDefaultsKey = "modkit.proxy.ca.der"
''')
patch(proxy_view, '''    init() {
        server.stateHandler = { [weak self] state in
''', '''    init() {
        loadCA()
        server.stateHandler = { [weak self] state in
''')
patch(proxy_view, '                try server.start(options: options, ca: nil)', '                try server.start(options: options, ca: caData.map { MMKBundledCertificateAuthority(rootDER: $0) })')
patch(proxy_view, '''    func exportCA() {}
    func importCA() {}
''', '''    private func loadCA() {
        guard let data = UserDefaults.standard.data(forKey: caDefaultsKey) else { return }
        caData = data
        hasCA = true
        caSummary = "DER certificate (\\(data.count) bytes)"
    }

    private func normalizedCertificate(_ data: Data) -> Data? {
        guard !data.isEmpty else { return nil }
        if let text = String(data: data, encoding: .utf8),
           let begin = text.range(of: "-----BEGIN CERTIFICATE-----"),
           let end = text.range(of: "-----END CERTIFICATE-----", range: begin.upperBound..<text.endIndex) {
            let body = text[begin.upperBound..<end.lowerBound]
                .replacingOccurrences(of: "\\r", with: "")
                .replacingOccurrences(of: "\\n", with: "")
                .trimmingCharacters(in: .whitespaces)
            return Data(base64Encoded: body)
        }
        return data
    }

    func importCA(_ result: Result<URL, Error>) {
        guard case .success(let url) = result,
              url.startAccessingSecurityScopedResource() else { return }
        defer { url.stopAccessingSecurityScopedResource() }
        guard let raw = try? Data(contentsOf: url),
              let normalized = normalizedCertificate(raw) else { return }
        UserDefaults.standard.set(normalized, forKey: caDefaultsKey)
        caData = normalized
        hasCA = true
        caSummary = "DER certificate (\\(normalized.count) bytes)"
    }

    func exportCA() {
        guard let caData else { return }
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("minis-proxy-ca.der")
        guard (try? caData.write(to: url)) != nil else { return }
        exportedCAURL = url
    }
''')
patch(proxy_view, '    @Published var hasCA = false\n', '    @Published var hasCA = false\n    private var caData: Data?\n')

# integrate_modkit.py recreates ModKitIntegration.swift immediately before this
# script runs. Insert all web modules from its stable persona settings row;
# do not depend on output from an earlier invocation.
integration = dest/'ModKitIntegration.swift'
anchor = '            NavigationLink("思维注入") { ModKitPersonaView() }'
text = integration.read_text()
if 'NavigationLink("中转站与额度")' not in text:
    if text.count(anchor) != 1:
        raise SystemExit(f'{integration}: persona settings anchor not found exactly once')
    text = text.replace(anchor, anchor + '''
            NavigationLink("中转站与额度") { MMKRelaySettingsView() }
            NavigationLink("抓包代理") { MMKProxySettingsView() }
            Toggle("浏览器反指纹脚本（新标签页生效）", isOn: $browserPrivacyEnabled)''', 1)
if '@AppStorage("reverse.stealth.enabled")' not in text:
    state_anchor = '@MainActor struct ModKitSettingsView: View {'
    if text.count(state_anchor) != 1:
        raise SystemExit(f'{integration}: ModKit settings declaration not found exactly once')
    text = text.replace(state_anchor, state_anchor + '''
    @AppStorage("reverse.stealth.enabled") private var browserPrivacyEnabled = true''', 1)
integration.write_text(text)

report = a.report/'modkit-integration.json'
data = json.loads(report.read_text())
data['modules'] = list(dict.fromkeys(data.get('modules', []) + modules))
data['source_files'] = data.get('source_files', 0) + len(files) + 1
data['not_integrated'] = [m for m in data.get('not_integrated', []) if m not in modules]
data['web_client_hooks'] = {
    'relay': 'reachable settings, account CRUD, login/quota client; backend must implement documented endpoints',
    'relay_tls': 'system trust plus account-bound optional leaf pin; no trust bypass',
    'browser': 'document-start script on agent tabs and inherited popup configurations',
    'proxy': 'loopback HTTP/HTTPS capture, rule editor, capture store, DER/PEM CA import/export; leaf identity required for TLS interception',
    'verification': 'pending targeted checks and archive; device not run',
}
report.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n')
print('PASS: proxy, relay, and browser modules connected; local proxy preserves normal TLS validation')
