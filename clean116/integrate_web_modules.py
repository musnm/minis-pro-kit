#!/usr/bin/env python3
"""Connect pinned ModKit web modules without replacing official provider UI."""
from pathlib import Path
import argparse
import json
import re

p = argparse.ArgumentParser()
p.add_argument('--app', type=Path, required=True)
p.add_argument('--kit', type=Path, required=True)
p.add_argument('--report', type=Path, required=True)
a = p.parse_args()
ios = a.app/'src/ios'
dest = ios/'iSH/Terminal/ModKit'
modules = ['06-mitm-proxy', '08-stealth-js', '09-relay-quota']
files = [f for module in modules for f in sorted((a.kit/'features'/module/'src').glob('*.swift'))]
texts = {f: f.read_text() for f in files}
names = set()
for text in texts.values():
    names.update(re.findall(r'(?m)^(?:public |private |internal |final )*(?:struct|class|enum|actor|protocol)\s+(\w+)', text))
pattern = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\b(?:'+'|'.join(sorted(names,key=len,reverse=True))+r')\b')
for f,text in texts.items():
    (dest/('web_'+f.name)).write_text(pattern.sub(lambda m: 'MMK'+m[0] if m[0] in names else m[0],text))


def patch(path,old,new):
    text=path.read_text()
    if text.count(old)!=1:
        raise SystemExit(f'{path}: expected one anchor, found {text.count(old)}: {old[:100]}')
    path.write_text(text.replace(old,new,1))


# Restore the account-bound TLS policy and value-driven editor from the
# previously checked 08/09 integration. Each clean build must apply them.
relay=dest/'web_RelayQuota.swift'
patch(relay,'import CryptoKit','import CryptoKit\nimport Combine\nimport Security')
patch(relay,'''    public func remove(id: UUID) {
        accounts.removeAll { $0.id == id }
''','''    public func remove(id: UUID) {
        if let account=accounts.first(where: { $0.id == id }) {
            MMKRelayTokenStore.delete(account.tokenKey)
        }
        accounts.removeAll { $0.id == id }
''')
patch(relay,'public final class MMKRelayClient: NSObject, URLSessionDelegate {','public final class MMKRelayClient: NSObject {')
patch(relay,'''    private var pinnedHashes: Set<String> = []
    private lazy var session: URLSession = {
        URLSession(configuration: .ephemeral, delegate: self, delegateQueue: nil)
    }()
''','''    private func responseData(for request: URLRequest, account: MMKRelayAccount) async throws -> (Data, URLResponse) {
        let delegate=try ModKitRelayTrust(account:account)
        let configuration=URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForRequest=30
        configuration.timeoutIntervalForResource=60
        let session=URLSession(configuration:configuration,delegate:delegate,delegateQueue:nil)
        defer { session.invalidateAndCancel() }
        return try await session.data(for:request)
    }
''')
patch(relay,'''        if let pinned = account.pinnedCertSHA256 {
            pinnedHashes.insert(pinned)
        }
''','''        _ = try ModKitRelayTrust.normalizedPin(for: account)
''')
text=relay.read_text()
assert text.count('let (data, response) = try await session.data(for: request)')==2
text=text.replace('let (data, response) = try await session.data(for: request)','let (data, response) = try await responseData(for:request,account:account)')
marker='    // MARK: 证书固定\n';assert text.count(marker)==1
relay.write_text(text.split(marker,1)[0]+'}\n')
(dest/'ModKitRelayTrust.swift').write_text('''import Foundation
import Security
import CryptoKit

// A fresh immutable trust policy per account/operation. Pins supplement the
// system chain and hostname checks; they never replace them.
final class ModKitRelayTrust: NSObject, URLSessionTaskDelegate {
    let host: String
    let pin: String?
    static func normalizedPin(for account: MMKRelayAccount) throws -> String? {
        guard account.requiresPinnedCert else { return nil }
        guard let url=URL(string:account.baseURL),url.scheme?.lowercased()=="https",
              let value=account.pinnedCertSHA256?.trimmingCharacters(in:.whitespacesAndNewlines).lowercased(),
              value.utf8.count==64,value.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }) else {
            throw MMKRelayError.pinningFailed
        }
        return value
    }
    init(account: MMKRelayAccount) throws {
        host=try MMKRelayClient.validate(account.baseURL).host!.lowercased()
        pin=try Self.normalizedPin(for:account)
        super.init()
    }
    func urlSession(_ session: URLSession,task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,newRequest request: URLRequest,
                    completionHandler: @escaping(URLRequest?)->Void) {
        let origin=task.originalRequest?.url
        let sameOrigin=request.url?.scheme==origin?.scheme
            && request.url?.host?.lowercased()==host && request.url?.port==origin?.port
        completionHandler(sameOrigin ? request:nil)
    }
    func urlSession(_ session: URLSession,task: URLSessionTask,
                    didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping(URLSession.AuthChallengeDisposition,URLCredential?)->Void) {
        guard challenge.protectionSpace.authenticationMethod==NSURLAuthenticationMethodServerTrust,
              let pin else { completionHandler(.performDefaultHandling,nil);return }
        guard challenge.protectionSpace.host.lowercased()==host,
              let trust=challenge.protectionSpace.serverTrust,SecTrustEvaluateWithError(trust,nil),
              let chain=SecTrustCopyCertificateChain(trust) as? [SecCertificate],let leaf=chain.first else {
            completionHandler(.cancelAuthenticationChallenge,nil);return
        }
        let hash=SHA256.hash(data:SecCertificateCopyData(leaf) as Data).map { String(format:"%02x",$0) }.joined()
        if hash==pin { completionHandler(.useCredential,URLCredential(trust:trust)) }
        else { completionHandler(.cancelAuthenticationChallenge,nil) }
    }
}
''')
view=dest/'web_RelaySettingsView.swift'
patch(view,'    @State private var showingAdd = false\n','')
patch(view,'                    for index in offsets { store.remove(id: store.accounts[index].id) }','''                    let ids = offsets.map { store.accounts[$0].id }
                    for id in ids { store.remove(id: id) }''')
patch(view,'                    showingAdd = true\n','')
patch(view,'''        .sheet(isPresented: $showingAdd) {
            if let account = editing {
                MMKRelayAccountEditor(account: account) { saved in
                    store.upsert(saved)
                    showingAdd = false
                }
            }
        }''','''        .sheet(item: $editing) { account in
            MMKRelayAccountEditor(account: account) { saved in
                store.upsert(saved)
                editing = nil
            }
        }''')
patch(view,'                    Button("保存") { onSave(account) }','''                    Button("保存") {
                        do {
                            _ = try MMKRelayClient.validate(account.baseURL)
                            _ = try ModKitRelayTrust.normalizedPin(for: account)
                            onSave(account)
                        } catch { self.error=error.localizedDescription }
                    }''')

browser=ios/'Agent/BrowserUse/BrowserUseManager.swift'
text=browser.read_text()
if 'source: MMKStealthJS.makeScript()' not in text:
    patch(browser,'        config.userContentController.addUserScript(printBridgeScript())','''        config.userContentController.addUserScript(printBridgeScript())
        if MMKStealthJS.isEnabled {
            config.userContentController.addUserScript(WKUserScript(
                source: MMKStealthJS.makeScript(), injectionTime: .atDocumentStart, forMainFrameOnly: false))
        }''')

# Preserve the pinned proxy implementation for typechecking, but do not
# advertise its unimplemented CA identity/TLS-termination code as usable.
# A certificate without a private key/leaf issuer only supports a CONNECT tunnel.
proxy=dest/'web_ProxySettingsView.swift'
patch(proxy,'import Network\n','import Network\nimport UniformTypeIdentifiers\nimport Security\n')
patch(proxy,'    @StateObject private var model = MMKProxyViewModel()\n','''    @StateObject private var model = MMKProxyViewModel()
    @State private var showingCAImporter=false
''')
patch(proxy,'''                Toggle("HTTPS 抓包（需要 CA）", isOn: $model.interceptionEnabled)
                    .onChange(of: model.interceptionEnabled) { _, _ in model.applyOptions() }''','''                Text("HTTPS 仅转发 CONNECT 隧道；上游未实现叶证书签发，不能解密内容。")
                    .font(.footnote).foregroundStyle(.secondary)''')
patch(proxy,'                                Text("把这张证书装到系统里并信任，HTTPS 才能解密。")','                                Text("仅查看与导出证书；当前实现没有叶证书签发能力，不进行 HTTPS 解密。")')
patch(proxy,'                Button("导入 CA（.der / .pem）") { model.importCA() }','                Button("导入 CA（.der / .pem）") { showingCAImporter=true }')
patch(proxy,'                Button("导出 CA 到文件") { model.exportCA() }','''                Button("导出 CA 到文件") { model.exportCA() }
                if let url=model.exportedCAURL { ShareLink("分享 CA 文件",item:url) }''')
patch(proxy,'''        .navigationTitle("抓包代理")
        .navigationBarTitleDisplayMode(.inline)
    }''','''        .navigationTitle("抓包代理")
        .navigationBarTitleDisplayMode(.inline)
        .fileImporter(isPresented:$showingCAImporter,allowedContentTypes:[.data,.item]) { result in
            model.importCA(result)
        }
    }''')
patch(proxy,'    @Published var interceptionEnabled = true','    @Published var interceptionEnabled = false')
patch(proxy,'    @Published var caSummary = ""','''    @Published var caSummary = ""
    @Published private(set) var exportedCAURL: URL?
    private var caData: Data?
    private let caDefaultsKey="modkit.proxy.ca.der"''')
patch(proxy,'''    init() {
        server.stateHandler = { [weak self] state in''','''    init() {
        if let data=UserDefaults.standard.data(forKey:caDefaultsKey),SecCertificateCreateWithData(nil,data as CFData) != nil {
            caData=data;hasCA=true;caSummary="DER certificate (\\(data.count) bytes)"
        }
        server.stateHandler = { [weak self] state in''')
patch(proxy,'                options.interceptionEnabled = interceptionEnabled','                options.interceptionEnabled = false')
patch(proxy,'''    func exportCA() {}
    func importCA() {}''',r'''    func importCA(_ result: Result<URL,Error>) {
        do {
            let url=try result.get()
            let scoped=url.startAccessingSecurityScopedResource()
            defer { if scoped { url.stopAccessingSecurityScopedResource() } }
            let raw=try Data(contentsOf:url)
            var data=raw
            if let text=String(data:raw,encoding:.utf8),text.contains("-----BEGIN CERTIFICATE-----") {
                guard let begin=text.range(of:"-----BEGIN CERTIFICATE-----"),
                      let end=text.range(of:"-----END CERTIFICATE-----",range:begin.upperBound..<text.endIndex),
                      let der=Data(base64Encoded:String(text[begin.upperBound..<end.lowerBound]),options:.ignoreUnknownCharacters) else {
                    stateText="无效的 PEM 证书";return
                }
                data=der
            }
            guard SecCertificateCreateWithData(nil,data as CFData) != nil else { stateText="无效的 DER 证书";return }
            UserDefaults.standard.set(data,forKey:caDefaultsKey)
            caData=data;hasCA=true;caSummary="DER certificate (\(data.count) bytes)";exportedCAURL=nil
        } catch { stateText=error.localizedDescription }
    }
    func exportCA() {
        guard let caData else { return }
        do {
            let url=FileManager.default.temporaryDirectory.appendingPathComponent("minis-proxy-ca.der")
            try caData.write(to:url,options:.atomic);exportedCAURL=url
        } catch { stateText=error.localizedDescription }
    }''')
# Two SDK errors surfaced in archive: the timer closure receives a nonoptional
# model and the old String interpolation specifier is not available here.
patch(proxy,'Task { @MainActor in self?.refreshCaptures() }','Task { @MainActor in self.refreshCaptures() }')
relay_view=dest/'web_RelaySettingsView.swift'
patch(relay_view,'import SwiftUI','import Foundation\nimport SwiftUI')
patch(relay_view,'LabeledContent("余额", value: "\\(quota.balance, specifier: "%.2f") \\(quota.currency)")','LabeledContent("余额", value: String(format: "%.2f", quota.balance) + " " + quota.currency)')

integration=dest/'ModKitIntegration.swift'
text=integration.read_text()
anchor='            NavigationLink("思维注入") { ModKitPersonaView() }'
if 'NavigationLink("中转站与额度")' not in text:
    assert text.count(anchor)==1
    text=text.replace(anchor,anchor+'''
            NavigationLink("中转站与额度") { MMKRelaySettingsView() }
            NavigationLink("抓包代理") { MMKProxySettingsView() }
            Toggle("浏览器反指纹脚本（新标签页生效）",isOn:$browserPrivacyEnabled)''',1)
state='@MainActor struct ModKitSettingsView: View {'
if '@AppStorage("reverse.stealth.enabled")' not in text:
    assert text.count(state)==1
    text=text.replace(state,state+'\n    @AppStorage("reverse.stealth.enabled") private var browserPrivacyEnabled=true',1)
integration.write_text(text)

report=a.report/'modkit-integration.json'
data=json.loads(report.read_text())
data['modules']=list(dict.fromkeys(data['modules']+modules))
data['source_files']=len(list(dest.glob('*.swift')))
data['not_integrated']=[m for m in data['not_integrated'] if m not in modules]
data['partial_modules']={'06-mitm-proxy':'settings/CA file handling connected; HTTP forwarding/rules and CONNECT require runtime checks; HTTPS decryption unavailable (upstream issuer is missing)'}
data['web_client_hooks']={'relay':'account editor and documented login/quota client; system trust plus optional per-account pin','browser':'document-start script in agent browser','device_validation':'not-run'}
report.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
print('Web module sources connected; proxy is explicitly partial, not HTTPS decryption complete',flush=True)
