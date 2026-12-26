#!/usr/bin/env python3
"""Execute the actual launch storage getters with present/missing group URLs."""
from pathlib import Path
import subprocess
import sys
import tempfile

app = Path(sys.argv[1])
ios = app / 'src/ios'
text = (ios / 'Agent/Chat/AIChatViewModel+RequestBudget.swift').read_text()


def getter(name):
    start = text.index('    nonisolated static var ' + name + ': URL {\n')
    end = text.index('\n    }', start) + len('\n    }')
    return text[start:end]


names = ('minisStorageContainerRoot', 'minisAppGroupRoot', 'minisConfigRoot',
         'minisMemoryPersistentDir', 'minisSkillsPersistentDir', 'minisSharedPersistentDir')
getters = '\n'.join(getter(name) for name in names)
main = (ios / 'MinisApp.swift').read_text()
migration = main.split('    private static func migrateSharedDirToAppGroup() {', 1)[1].split('\n    }', 1)[0]
assert 'guard let container = fm.containerURL(forSecurityApplicationGroupIdentifier: "group.com.openminis.app") else { return }' in migration
assert 'AppDirectories.appGroupContainer(SharedContainerStore.appGroupID)!' not in text
source = '''import Foundation

enum SharedContainerStore { static let appGroupID = "group.com.openminis.app" }
enum AppDirectories {
    static var group: URL?
    static let applicationSupport = FileManager.default.temporaryDirectory
        .appendingPathComponent("minis-launch-check-" + UUID().uuidString, isDirectory: true)
    static func appGroupContainer(_ id: String) -> URL? {
        precondition(id == SharedContainerStore.appGroupID)
        return group
    }
}
final class AIChatViewModel {}
extension AIChatViewModel {
''' + getters + '''
}
let fm = FileManager.default
let support = AppDirectories.applicationSupport
let group = support.appendingPathComponent("RealAppGroup", isDirectory: true)
try fm.createDirectory(at: group, withIntermediateDirectories: true)
defer { try? fm.removeItem(at: support) }
for hasGroup in [true, false] {
    AppDirectories.group = hasGroup ? group : nil
    let root = hasGroup ? group : support
    precondition(AIChatViewModel.minisStorageContainerRoot == root)
    let provider = root.appendingPathComponent("MinisFileProvider", isDirectory: true)
    precondition(AIChatViewModel.minisAppGroupRoot == provider)
    let config = root.appendingPathComponent("MinisConfig", isDirectory: true)
    precondition(AIChatViewModel.minisConfigRoot == config)
    precondition(fm.fileExists(atPath: config.path))
    precondition(AIChatViewModel.minisMemoryPersistentDir == provider.appendingPathComponent("memory", isDirectory: true))
    precondition(AIChatViewModel.minisSkillsPersistentDir == provider.appendingPathComponent("skills", isDirectory: true))
    precondition(AIChatViewModel.minisSharedPersistentDir == provider.appendingPathComponent("shared", isDirectory: true))
    // The exact launch-time SOUL URL construction now tolerates nil.
    let soul = AIChatViewModel.minisMemoryPersistentDir.appendingPathComponent("SOUL.md")
    precondition(soul.path.hasPrefix(root.path + "/"))
}
print("PASS: actual launch getters keep a granted group and safely resolve private storage when it is nil; migration guarded")
'''
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'LaunchStorageCheck.swift'
    path.write_text(source)
    subprocess.run(['xcrun', 'swift', str(path)], check=True, timeout=60)
print('This is a targeted storage regression check, not proof of device launch or of the reported crash cause.')
