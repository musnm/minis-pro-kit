#!/usr/bin/env python3
"""Small executable checks for relay validation/pins and actual browser-hook wiring."""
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
view = (dest/'web_RelaySettingsView.swift').read_text()
assert 'if MMKStealthJS.isEnabled {' in browser
assert 'source: MMKStealthJS.makeScript(), injectionTime: .atDocumentStart, forMainFrameOnly: false' in browser
assert 'NavigationLink("中转站与额度") { MMKRelaySettingsView() }' in integration
assert '.sheet(item: $editing)' in view and 'showingAdd' not in view
assert 'let ids = offsets.map { store.accounts[$0].id }' in view
assert 'ModKitRelayTrust.normalizedPin(for: account)' in view
with tempfile.TemporaryDirectory(prefix='clean116-web-', dir=os.environ.get('RUNNER_TEMP')) as tmp:
    tmp = Path(tmp)
    main = tmp/'Check.swift'
    main.write_text('''import Foundation
@main struct Check {
    static func rejects(_ operation: () throws -> Void) -> Bool {
        do { try operation(); return false } catch { return true }
    }
    static func main() throws {
        assert(try MMKRelayClient.validate("https://relay.example.com").host == "relay.example.com")
        assert(rejects { _ = try MMKRelayClient.validate("file:///tmp/relay") })
        assert(rejects { _ = try MMKRelayClient.validate("https://relay.example.com/v1/messages") })
        var account = MMKRelayAccount(name: "A", baseURL: "https://relay.example.com")
        assert(try ModKitRelayTrust.normalizedPin(for: account) == nil)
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
        print("PASS: relay client typechecks; URL/pin validation and account-isolated policies")
    }
}
''')
    # Throwing expressions cannot occur inside assert's nonthrowing autoclosure.
    text = main.read_text()
    text = text.replace('assert(try MMKRelayClient.validate("https://relay.example.com").host == "relay.example.com")', 'let url = try MMKRelayClient.validate("https://relay.example.com"); assert(url.host == "relay.example.com")')
    text = text.replace('assert(try ModKitRelayTrust.normalizedPin(for: account) == nil)', 'let noPin = try ModKitRelayTrust.normalizedPin(for: account); assert(noPin == nil)')
    main.write_text(text)
    binary = tmp/'check'
    subprocess.run(['xcrun','swiftc','-swift-version','5','-parse-as-library',str(dest/'web_RelayQuota.swift'),str(dest/'ModKitRelayTrust.swift'),str(main),'-o',str(binary)],check=True,timeout=120)
    subprocess.run([str(binary)],check=True,timeout=15)
    source = (dest/'web_StealthJS.swift').read_text()
    js = source.split('private static let payload = #"""',1)[1].split('"""#',1)[0].replace('__SEED__','20260101')
    script = tmp/'stealth.js';script.write_text(js)
    subprocess.run(['node','--check',str(script)],check=True,timeout=15)
print('PASS: relay settings presentation, browser document-start hook and script syntax')
