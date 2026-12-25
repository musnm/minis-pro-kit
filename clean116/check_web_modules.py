#!/usr/bin/env python3
"""Small executable checks for relay logic and connected web-module wiring."""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

app=Path(sys.argv[1]);ios=app/'src/ios';dest=ios/'iSH/Terminal/ModKit'
browser=(ios/'Agent/BrowserUse/BrowserUseManager.swift').read_text()
integration=(dest/'ModKitIntegration.swift').read_text()
relay_view=(dest/'web_RelaySettingsView.swift').read_text()
proxy_view=(dest/'web_ProxySettingsView.swift').read_text()
proxy_server=(dest/'web_MITMProxyServer.swift').read_text()
assert 'if MMKStealthJS.isEnabled {' in browser
assert 'source: MMKStealthJS.makeScript(), injectionTime: .atDocumentStart, forMainFrameOnly: false' in browser
assert 'NavigationLink("中转站与额度") { MMKRelaySettingsView() }' in integration
assert 'NavigationLink("抓包代理") { MMKProxySettingsView() }' in integration
assert '.sheet(item: $editing)' in relay_view and 'showingAdd' not in relay_view
assert 'let ids = offsets.map { store.accounts[$0].id }' in relay_view
assert 'ModKitRelayTrust.normalizedPin(for: account)' in relay_view
assert 'specifier:' not in relay_view, 'String quota values cannot use SwiftUI-only interpolation'
for label, expression in {
    '余额': 'String(format: "%.2f", quota.balance) + " " + quota.currency',
    '已用': 'String(format: "%.2f", quota.used)',
    '额度': 'String(format: "%.2f", limit)',
}.items():
    assert f'LabeledContent("{label}", value: {expression})' in relay_view, label
assert 'params.acceptLocalOnly = options.loopbackOnly' in proxy_server
assert re.search(r'func importCA\(_ result: Result<URL,\s*Error>\)', proxy_view)
assert 'options.interceptionEnabled = false' in proxy_view
with tempfile.TemporaryDirectory(prefix='clean116-web-',dir=os.environ.get('RUNNER_TEMP')) as tmp:
    tmp=Path(tmp);main=tmp/'Check.swift'
    main.write_text('''import Foundation
@main struct Check {
 static func rejects(_ operation:() throws -> Void)->Bool { do { try operation();return false } catch { return true } }
 static func main() throws {
  let url=try MMKRelayClient.validate("https://relay.example.com");assert(url.host=="relay.example.com")
  assert(rejects { _=try MMKRelayClient.validate("file:///tmp/relay") })
  assert(rejects { _=try MMKRelayClient.validate("https://relay.example.com/v1/messages") })
  var a=MMKRelayAccount(name:"A",baseURL:"https://relay.example.com")
  let noPin=try ModKitRelayTrust.normalizedPin(for:a);assert(noPin==nil)
  a.requiresPinnedCert=true
  assert(rejects { _=try ModKitRelayTrust.normalizedPin(for:a) })
  a.pinnedCertSHA256=String(repeating:"AB",count:32)
  let first=try ModKitRelayTrust(account:a);assert(first.pin==String(repeating:"ab",count:32))
  var b=MMKRelayAccount(name:"B",baseURL:"https://other.example.com");b.pinnedCertSHA256=String(repeating:"cd",count:32)
  let second=try ModKitRelayTrust(account:b);assert(second.host=="other.example.com" && first.pin != second.pin)
  print("PASS: relay URL/pin validation and account-isolated policies")
 }
}
''')
    # Typecheck the actual iOS view as well as the Foundation client: -parse
    # accepts String interpolation specifiers that fail overload resolution.
    sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    subprocess.run(['xcrun','swiftc','-swift-version','5','-typecheck',
                    '-target','arm64-apple-ios16.0','-sdk',sdk,
                    str(dest/'web_RelayQuota.swift'),str(dest/'ModKitRelayTrust.swift'),
                    str(dest/'web_RelaySettingsView.swift')],check=True,timeout=120)
    print('PASS: actual relay settings view typechecks against the iOS SDK',flush=True)
    subprocess.run(['xcrun','swiftc','-swift-version','5','-parse-as-library',str(dest/'web_RelayQuota.swift'),str(dest/'ModKitRelayTrust.swift'),str(main),'-o',str(tmp/'check')],check=True,timeout=60)
    subprocess.run([str(tmp/'check')],check=True,timeout=10)
    source=(dest/'web_StealthJS.swift').read_text()
    js=source.split('private static let payload = #"""',1)[1].split('"""#',1)[0].replace('__SEED__','20260101')
    script=tmp/'stealth.js';script.write_text(js);subprocess.run(['node','--check',str(script)],check=True,timeout=10)
print('PASS: relay behavior, proxy loopback config, browser wiring and JS syntax')
