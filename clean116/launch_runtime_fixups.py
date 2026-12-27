#!/usr/bin/env python3
"""Restore official iOS 16 startup APIs accidentally retained from the donor."""
from pathlib import Path
import difflib
import subprocess
import sys

app = Path(sys.argv[1])
path = app / 'src/ios/MinisApp.swift'
text = path.read_text()
old_overlay = '''                    .overlay(Group {
                        BackgroundInterruptionBanner()
                    }, alignment: .top)'''
new_overlay = '''                    .overlay(alignment: .top) {
                        BackgroundInterruptionBanner()
                    }'''
old_domain = '''    /// `NSFileProviderDomain(identifier:displayName:)` is iOS 16; the
    /// `pathRelativeToDocumentStorage:` initialiser is the iOS 11 one and gives
    /// the domain the same per-domain storage container.
    private static let fileProviderDomain = NSFileProviderDomain(
        identifier: NSFileProviderDomainIdentifier("com.openminis.app.files"),
        displayName: "Minis",
        pathRelativeToDocumentStorage: "Minis"
    )

    /// `NSFileProviderManager.remove(_:mode:completionHandler:)` is iOS 16. On 14
    /// only the plain removal exists, so there is no "preserved location" — the
    /// caller's snapshot/restore logic already covers that.
    private static func removeFileProviderDomain(
        _ domain: NSFileProviderDomain,
        completionHandler: @escaping (URL?, Error?) -> Void
    ) {
        if #available(iOS 16.0, *) {
            NSFileProviderManager.remove(domain, mode: .removeAll, completionHandler: completionHandler)
        } else {
            NSFileProviderManager.remove(domain) { error in
                completionHandler(nil, error)
            }
        }
    }
'''
new_domain = '''    private static let fileProviderDomain = NSFileProviderDomain(
        identifier: NSFileProviderDomainIdentifier("com.openminis.app.files"),
        displayName: "Minis"
    )
'''
old_remove = 'Self.removeFileProviderDomain(fileProviderDomain) { preservedLocation, removeErr in'
new_remove = 'NSFileProviderManager.remove(fileProviderDomain, mode: .removeAll) { preservedLocation, removeErr in'
for label, old, new in [('root overlay', old_overlay, new_overlay), ('FileProvider domain', old_domain, new_domain), ('FileProvider removal', old_remove, new_remove)]:
    if text.count(old) == 1:
        text = text.replace(old, new, 1)
    elif old not in text and text.count(new) == 1:
        pass
    else:
        raise SystemExit(f'{label}: unexpected source; refusing partial startup rewrite')
expected = subprocess.check_output(['git', '-C', str(app), 'show', '91901db77349579890c2449d607a19e93caf5274:src/ios/MinisApp.swift'], text=True)
probe = '''        // [T-ios26-settings-hang] Same treatment for the jailbreak/TrollStore
        // probe: it walks the filesystem and queries code-signing, and the
        // settings sheet reads it from a body. Warm it on a background queue
        // so opening Settings never pays for it on the main thread.
        DeviceEnvironmentInfo.prewarm()
'''
migration_guard = '''        let library = fm.urls(for: .libraryDirectory, in: .userDomainMask).first!
        guard let container = fm.containerURL(forSecurityApplicationGroupIdentifier: "group.com.openminis.app") else { return }'''
migration_original = '''        let library = fm.urls(for: .libraryDirectory, in: .userDomainMask).first!
        let container = fm.containerURL(forSecurityApplicationGroupIdentifier: "group.com.openminis.app")!'''
if text.count(migration_guard) != 1:
    raise SystemExit('Expected exactly one guarded App Group migration')
normalized = text.replace(probe, '', 1).replace(migration_guard, migration_original, 1)
if text.count(probe) != 1 or normalized != expected:
    delta = ''.join(difflib.unified_diff(expected.splitlines(True), normalized.splitlines(True)))
    raise SystemExit('Unreviewed startup delta remains; refusing to overwrite it:\n' + delta)
path.write_text(text)
print('PASS: official iOS 16 startup restored; device probe and App Group nil guard retained')
subprocess.run([sys.executable, str(Path(__file__).with_name('runtime_settings_fixups.py')), str(app)], check=True)
subprocess.run([sys.executable, str(Path(__file__).with_name('navigation_persona_fixups.py')), str(app)], check=True)
print('Runtime launch validation is still required.')
