#!/usr/bin/env python3
"""Execute the patched production persona store on the macOS CI host."""
from pathlib import Path
import subprocess
import sys
import tempfile

ios = Path(sys.argv[1]) / 'src/ios'
source = next((ios/'iSH/Terminal/ModKit').glob('*_PersonaEngine.swift')).read_text()
checks = r'''
@main struct PersonaDefaultsCheck {
    @MainActor static func main() throws {
        let fm = FileManager.default
        let base = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try fm.createDirectory(at: base, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: base) }
        let domain = "minis.persona.test." + UUID().uuidString
        let defaults = UserDefaults(suiteName: domain)!
        defer { defaults.removePersistentDomain(forName: domain) }
        let file = base.appendingPathComponent("Personas.json")
        let store = MMKPersonaStore(file: file, defaults: defaults)
        precondition(store.personas.isEmpty, "Fresh install must have no presets")
        precondition(MMKPersonaEngine.defaultTail.isEmpty)
        try store.setEnabled(true)
        let original = "Original system instructions."
        precondition(store.inject(system: original) == original)
        let custom = MMKPersona(id: "custom", name: "My notes", content: "Use short paragraphs.", enabled: true)
        try store.upsert(custom)
        let output = store.inject(system: original)
        precondition(output.contains(custom.content) && output.contains(original))
        precondition(output == MMKPersonaEngine.wrap(custom.content) + "\n\n" + original)
        let reloaded = MMKPersonaStore(file: file, defaults: defaults)
        precondition(reloaded.personas == [custom], "User content must persist")
        let oldBuiltin = MMKPersona(id: "builtin.general", name: "Old bundled entry", content: "old preset", enabled: false, builtin: true)
        let encoder = JSONEncoder()
        try encoder.encode([oldBuiltin, custom]).write(to: file)
        let migrated = MMKPersonaStore(file: file, defaults: defaults)
        precondition(migrated.loadError == nil)
        precondition(migrated.personas == [custom], "Migration must remove only bundled entries")
        let saved = try JSONDecoder().decode([MMKPersona].self, from: Data(contentsOf: file))
        precondition(saved == [custom], "Removed presets must not reappear on restart")
        try migrated.remove(custom.id)
        let empty = MMKPersonaStore(file: file, defaults: defaults)
        precondition(empty.personas.isEmpty)
        precondition(empty.inject(system: original) == original)
        print("PASS: empty defaults, no fixed tail, custom persistence, old preset removal, deletion survives restart")
    }
}
'''
with tempfile.TemporaryDirectory(prefix='minis-persona-check-') as folder:
    root=Path(folder)
    main=root/'PersonaDefaultsCheck.swift';main.write_text(source+checks)
    binary=root/'persona-check'
    subprocess.run(['xcrun','swiftc','-swift-version','5','-parse-as-library',str(main),'-o',str(binary)],check=True,timeout=60)
    subprocess.run([str(binary)],check=True,timeout=15)
