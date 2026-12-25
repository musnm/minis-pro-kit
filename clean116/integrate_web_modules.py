#!/usr/bin/env python3
"""Connect the remaining standalone relay client and browser script, not bypass tools."""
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
modules = ['08-stealth-js', '09-relay-quota']
files = [f for module in modules for f in sorted((a.kit/'features'/module/'src').glob('*.swift'))]
texts = {f: f.read_text() for f in files}
# Namespace top-level types only: nested State must not rename SwiftUI's @State.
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
        raise SystemExit(f'{path}: expected one anchor, found {text.count(old)}: {old[:100]}')
    path.write_text(text.replace(old, new, 1))


relay = dest/'web_RelayQuota.swift'
patch(relay, 'import CryptoKit', 'import CryptoKit\nimport Combine\nimport Security')
patch(relay, '''    public func remove(id: UUID) {
        accounts.removeAll { $0.id == id }
''', '''    public func remove(id: UUID) {
        if let account = accounts.first(where: { $0.id == id }) {
            MMKRelayTokenStore.delete(account.tokenKey)
        }
        accounts.removeAll { $0.id == id }
''')
patch(relay, 'public final class MMKRelayClient: NSObject, URLSessionDelegate {', 'public final class MMKRelayClient: NSObject {')
patch(relay, '''    private var pinnedHashes: Set<String> = []
    private lazy var session: URLSession = {
        URLSession(configuration: .ephemeral, delegate: self, delegateQueue: nil)
    }()
''', '''    private func responseData(for request: URLRequest, account: MMKRelayAccount) async throws -> (Data, URLResponse) {
        let delegate = try ModKitRelayTrust(account: account)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForRequest = 30
        configuration.timeoutIntervalForResource = 60
        let session = URLSession(configuration: configuration, delegate: delegate, delegateQueue: nil)
        defer { session.invalidateAndCancel() }
        return try await session.data(for: request)
    }
''')
patch(relay, '''        if let pinned = account.pinnedCertSHA256 {
            pinnedHashes.insert(pinned)
        }
''', '''        _ = try ModKitRelayTrust.normalizedPin(for: account)
''')
text = relay.read_text()
assert text.count('try await session.data(for: request)') == 3
# Leave the transport helper's call alone; only the two account operations change.
text = text.replace('let (data, response) = try await session.data(for: request)', 'let (data, response) = try await responseData(for: request, account: account)')
marker = '    // MARK: 证书固定\n'
assert text.count(marker) == 1
text = text.split(marker, 1)[0] + '}\n'
relay.write_text(text)
(dest/'ModKitRelayTrust.swift').write_text('''import Foundation
import Security
import CryptoKit

// One immutable trust policy per operation/account. Never pool certificate
// fingerprints across accounts, and never replace normal chain validation.
final class ModKitRelayTrust: NSObject, URLSessionTaskDelegate {
    let host: String
    let pin: String?

    static func normalizedPin(for account: MMKRelayAccount) throws -> String? {
        guard account.requiresPinnedCert else { return nil }
        guard let url = URL(string: account.baseURL), url.scheme?.lowercased() == "https",
              let value = account.pinnedCertSHA256?.trimmingCharacters(in: .whitespacesAndNewlines).lowercased(),
              value.utf8.count == 64, value.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }) else {
            throw MMKRelayError.pinningFailed
        }
        return value
    }

    init(account: MMKRelayAccount) throws {
        host = try MMKRelayClient.validate(account.baseURL).host!.lowercased()
        pin = try Self.normalizedPin(for: account)
        super.init()
    }

    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse, newRequest request: URLRequest,
                    completionHandler: @escaping (URLRequest?) -> Void) {
        // Do not send an account's login or token to a different origin.
        let origin = task.originalRequest?.url
        let sameOrigin = request.url?.scheme == origin?.scheme
            && request.url?.host?.lowercased() == host && request.url?.port == origin?.port
        completionHandler(sameOrigin ? request : nil)
    }

    func urlSession(_ session: URLSession, task: URLSessionTask,
                    didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        guard challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
              let pin else {
            completionHandler(.performDefaultHandling, nil)
            return
        }
        guard challenge.protectionSpace.host.lowercased() == host,
              let trust = challenge.protectionSpace.serverTrust, SecTrustEvaluateWithError(trust, nil),
              let certificates = SecTrustCopyCertificateChain(trust) as? [SecCertificate],
              let certificate = certificates.first else {
            completionHandler(.cancelAuthenticationChallenge, nil)
            return
        }
        let hash = SHA256.hash(data: SecCertificateCopyData(certificate) as Data)
            .map { String(format: "%02x", $0) }.joined()
        if hash == pin {
            completionHandler(.useCredential, URLCredential(trust: trust))
        } else {
            completionHandler(.cancelAuthenticationChallenge, nil)
        }
    }
}
''')
view = dest/'web_RelaySettingsView.swift'
patch(view, '    @State private var showingAdd = false\n', '')
patch(view, '''                    for index in offsets { store.remove(id: store.accounts[index].id) }''', '''                    let ids = offsets.map { store.accounts[$0].id }
                    for id in ids { store.remove(id: id) }''')
patch(view, '                    showingAdd = true\n', '')
patch(view, '''        .sheet(isPresented: $showingAdd) {
            if let account = editing {
                MMKRelayAccountEditor(account: account) { saved in
                    store.upsert(saved)
                    showingAdd = false
                }
            }
        }''', '''        .sheet(item: $editing) { account in
            MMKRelayAccountEditor(account: account) { saved in
                store.upsert(saved)
                editing = nil
            }
        }''')
patch(view, '                    Button("保存") { onSave(account) }', '''                    Button("保存") {
                        do {
                            _ = try MMKRelayClient.validate(account.baseURL)
                            _ = try ModKitRelayTrust.normalizedPin(for: account)
                            onSave(account)
                        } catch { self.error = error.localizedDescription }
                    }''')

browser = ios/'Agent/BrowserUse/BrowserUseManager.swift'
patch(browser, '        config.userContentController.addUserScript(printBridgeScript())', '''        config.userContentController.addUserScript(printBridgeScript())
        if MMKStealthJS.isEnabled {
            config.userContentController.addUserScript(WKUserScript(
                source: MMKStealthJS.makeScript(), injectionTime: .atDocumentStart, forMainFrameOnly: false))
        }''')
integration = dest/'ModKitIntegration.swift'
patch(integration, '@MainActor struct ModKitSettingsView: View {', '''@MainActor struct ModKitSettingsView: View {
    @AppStorage("reverse.stealth.enabled") private var browserPrivacyEnabled = true''')
patch(integration, '            NavigationLink("思维注入") { ModKitPersonaView() }', '''            NavigationLink("思维注入") { ModKitPersonaView() }
            NavigationLink("中转站与额度") { MMKRelaySettingsView() }
            Toggle("浏览器反指纹脚本（新标签页生效）", isOn: $browserPrivacyEnabled)''')
report = a.report/'modkit-integration.json'
data = json.loads(report.read_text())
data['modules'] += modules
data['source_files'] += len(files) + 1
data['not_integrated'] = [m for m in data['not_integrated'] if m not in modules]
data['web_client_hooks'] = {
    'relay': 'reachable settings, account CRUD, login/quota client; backend must implement documented endpoints',
    'relay_tls': 'system trust plus account-bound optional leaf pin; no trust bypass',
    'browser': 'document-start script on agent tabs and inherited popup configurations',
    'verification': 'pending targeted checks and archive; device not run',
}
report.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n')
print('PASS: relay and browser script hooks installed; TLS validation retained; other omissions remain explicit')
