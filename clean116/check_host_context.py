#!/usr/bin/env python3
"""Execute production host-access and context behavior using temporary data."""
from pathlib import Path
import subprocess
import sys
import tempfile

modkit = Path(sys.argv[1]) / 'src/ios/iSH/Terminal/ModKit'
sources = [next(modkit.glob(pattern)).read_text() for pattern in ('*_HostAccessManager.swift','*_HostFileAccess.swift','*_ContextWindow.swift')]
checks = r'''
@main struct HostContextCheck {
    @MainActor static func main() throws {
        let fm = FileManager.default
        let base = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try fm.createDirectory(at: base, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: base) }
        let domain = "minis.host-context.test." + UUID().uuidString
        let defaults = UserDefaults(suiteName: domain)!
        defer { defaults.removePersistentDomain(forName: domain) }
        let manager = MMKHostAccessManager(defaults: defaults)
        let location = try manager.addCustomLocation(path: base.path)
        let file = base.appendingPathComponent("note.txt").path
        let api = MMKHostFileAccess(manager: manager, deliveryDirectory: base.appendingPathComponent("delivery"))
        func expectError(_ expected: MMKHostAccessError, _ operation: () throws -> Void) {
            do { try operation(); preconditionFailure("Expected access error") }
            catch let error as MMKHostAccessError { precondition(String(describing: error) == String(describing: expected)) }
            catch { preconditionFailure("Unexpected error: \(error)") }
        }
        expectError(.denied) { try api.write(file, content: "before grant", confirmed: true) }
        precondition(!manager.requestAccess(location, requester: "test", wantsWrite: true))
        precondition(manager.pendingRequest?.wantsWrite == true)
        try manager.resolvePending(allow: true)
        precondition(manager.pendingRequest == nil && manager.permission(for: file) == .readWrite)
        expectError(.confirmationRequired) { try api.write(file, content: "unconfirmed") }
        try api.write(file, content: "saved", confirmed: true)
        guard case .text(let text) = try api.read(file) else { preconditionFailure("Expected text") }
        precondition(text == "saved")
        let entries = try api.list(base.path)
        precondition(entries.contains { $0.name == "note.txt" })
        let delivered = try api.deliver(file)
        let copiedText = try String(contentsOf: delivered, encoding: .utf8)
        precondition(copiedText == "saved")
        let restored = MMKHostAccessManager(defaults: defaults)
        precondition(restored.permission(for: file) == .readWrite)
        try manager.grant(location, permission: .readOnly)
        expectError(.readOnly) { try api.write(file, content: "blocked", confirmed: true) }
        try manager.grant(location, permission: .readWrite)
        try api.remove(file, confirmed: true)
        precondition(!fm.fileExists(atPath: file))
        try manager.revoke(location)
        expectError(.denied) { _ = try api.list(base.path) }
        precondition(!MMKHostAccessManager.contains(base.path + "-sibling", under: base.path))
        print("PASS: host request approval, explicit write confirmation, read/list/deliver, saved grants, read-only protection, removal and revocation")

        let context = MMKContextWindowSettings(defaults: defaults)
        var value = context.resolve(modelWindow: 128000)
        precondition(value.window == 128000 && value.autoCompactEnabled && !value.isUserCap)
        context.globalMode = .custom
        context.globalTokens = 32000
        value = context.resolve(modelWindow: 128000)
        precondition(value.window == 32000 && value.isUserCap)
        context.set(.custom, tokens: 64000, for: "session")
        value = context.resolve(modelWindow: 128000, session: "session")
        precondition(value.window == 64000)
        value = context.resolve(modelWindow: 16000, session: "session")
        precondition(value.window == 16000)
        context.set(.unlimited, for: "session")
        value = context.resolve(modelWindow: 128000, session: "session")
        precondition(value.window == 128000 && !value.autoCompactEnabled)
        context.set(.inherit, for: "session")
        precondition(context.resolve(modelWindow: 128000, session: "session").window == 32000)
        context.globalMode = .inherit
        precondition(context.resolve(modelWindow: 128000, groupWindow: 48000).window == 48000)
        let reloadedContext = MMKContextWindowSettings(defaults: defaults)
        precondition(reloadedContext.globalMode == .inherit && reloadedContext.globalTokens == 32000)
        print("PASS: context native window, global cap, session precedence, model bound, disabled compaction, group inheritance and persistence")
    }
}
'''
with tempfile.TemporaryDirectory(prefix='minis-host-context-') as folder:
    root = Path(folder)
    source = root / 'HostContextCheck.swift'
    source.write_text('\n'.join(sources) + checks)
    binary = root / 'host-context-check'
    subprocess.run(['xcrun','swiftc','-swift-version','5','-parse-as-library',str(source),'-o',str(binary)],check=True,timeout=60)
    subprocess.run([str(binary)],check=True,timeout=15)
