#!/usr/bin/env python3
"""Small executable checks for the safe web modules and actual settings wiring."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

app = Path(sys.argv[1])
ios = app/'src/ios'
dest = ios/'iSH/Terminal/ModKit'
browser = (ios/'Agent/BrowserUse/BrowserUseManager.swift').read_text()
integration = (dest/'ModKitIntegration.swift').read_text()
relay_view = (dest/'web_RelaySettingsView.swift').read_text()
proxy_view = (dest/'web_ProxySettingsView.swift').read_text()
proxy_server = (dest/'web_MITMProxyServer.swift').read_text()
assert 'if MMKStealthJS.isEnabled {' in browser
assert 'source: MMKStealthJS.makeScript(), injectionTime: .atDocumentStart, forMainFrameOnly: false' in browser
assert 'NavigationLink("中转站与额度") { MMKRelaySettingsView() }' in integration
assert 'NavigationLink("抓包代理") { MMKProxySettingsView() }' in integration
assert '.sheet(item: $editing)' in relay_view and 'showingAdd' not in relay_view
assert 'let ids = offsets.map { store.accounts[$0].id }' in relay_view
assert 'ModKitRelayTrust.normalizedPin(for: account)' in relay_view
assert 'params.acceptLocalOnly = options.loopbackOnly' in proxy_server
assert 'func importCA(_ result: Result<URL, Error>)' in proxy_view
assert 'caData.map { MMKBundledCertificateAuthority(rootDER: $0) }' in proxy_view
with tempfile.TemporaryDirectory(prefix='clean116-web-', dir=os.environ.get('RUNNER_TEMP')) as tmp:
    tmp = Path(tmp)
    main = tmp/'Check.swift'
    main.write_text('''import Foundation
@main struct Check {
    static func rejects(_ operation: () throws -> Void) -> Bool {
        do { try operation(); return false } catch { return true }
    }
    static func main() throws {
        let url = try MMKRelayClient.validate("https://relay.example.com")
        assert(url.host == "relay.example.com")
        assert(rejects { _ = try MMKRelayClient.validate("file:///tmp/relay") })
        assert(rejects { _ = try MMKRelayClient.validate("https://relay.example.com/v1/messages") })
        var account = MMKRelayAccount(name: "A", baseURL: "https://relay.example.com")
        let noPin = try ModKitRelayTrust.normalizedPin(for: account)
        assert(noPin == nil)
        account.requiresPinnedCert = true
        assert(rejects { _ = try ModKitRelayTrust.normalizedPin(for: account) })
        account.pinnedCertSHA256 = String(repeating: "AB", count: 32)
        let pinned = try ModKitRelayTrust(account: account)
        assert(pinned.pin == String(repeating: "ab", count: 32))
        var other = MMKRelayAccount(name: "B", baseURL: "https://other.example.com")
        other.pinnedCertSHA256 = String(repeating: "cd", count: 32)
        let unpinned = try ModKitRelayTrust(account: other)
        assert(unpinned.pin == nil && unpinned.host == "other.example.com")
        assert(pinned.pin == String(repeating: "ab", count: 32))
        account.baseURL = "http://relay.example.com"
        assert(rejects { _ = try ModKitRelayTrust.normalizedPin(for: account) })
        account.baseURL = "https://relay.example.com"
        account.pinnedCertSHA256 = "not-a-sha256"
        assert(rejects { _ = try ModKitRelayTrust.normalizedPin(for: account) })
        print("PASS: relay URL/pin validation and account-isolated policies")
    }
}
''')
    binary = tmp/'check'
    subprocess.run([
        'xcrun','swiftc','-swift-version','5','-parse-as-library',
        str(dest/'web_RelayQuota.swift'), str(dest/'ModKitRelayTrust.swift'), str(main),
        '-o', str(binary)
    ], check=True, timeout=120)
    subprocess.run([str(binary)], check=True, timeout=15)
    proxy_module = tmp/'proxy.swiftmodule'
    subprocess.run([
        'xcrun','swiftc','-swift-version','5','-parse-as-library',
        str(dest/'web_MITMProxyCore.swift'), str(dest/'web_MITMProxyServer.swift'),
        '-emit-module', '-emit-module-path', str(proxy_module)
    ], check=True, timeout=120)
    source = (dest/'web_StealthJS.swift').read_text()
    js = source.split('private static let payload = #"""',1)[1].split('"""#',1)[0].replace('__SEED__','20260101')
    script = tmp/'stealth.js'
    script.write_text(js)
    subprocess.run(['node','--check',str(script)], check=True, timeout=15)
print('PASS: relay, proxy, browser document-start hook, Swift proxy compile, and script syntax')
