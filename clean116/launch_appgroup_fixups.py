#!/usr/bin/env python3
"""Protect the 1.16 launch path when iOS does not return an App Group URL."""
from pathlib import Path
import sys

app = Path(sys.argv[1])
ios = app / 'src/ios'

# SoulStore.refreshCache runs from MinisApp.init, before the first scene.
# Its SOUL.md URL reaches minisMemoryPersistentDir -> minisAppGroupRoot.
# A signature listing an App Group does not prove iOS provisioned its URL.
# Keep a granted group unchanged; otherwise use only this app's own storage.
budget = ios / 'Agent/Chat/AIChatViewModel+RequestBudget.swift'
text = budget.read_text()
old = 'AppDirectories.appGroupContainer(SharedContainerStore.appGroupID)!'
if text.count(old) != 2:
    raise SystemExit(f'Expected two official 1.16 App Group force unwraps, found {text.count(old)}')
text = text.replace(old, 'minisStorageContainerRoot')
anchor = '    nonisolated static var minisAppGroupRoot: URL {\n'
if text.count(anchor) != 1:
    raise SystemExit('Official minisAppGroupRoot declaration was not found exactly once')
# Insert before the declaration's existing documentation, not inside it.
marker = '    /// App Group container root for FileProvider-visible directories.\n'
if text.count(marker) != 1:
    raise SystemExit('Official App Group documentation anchor changed')
helper = '''    /// Storage root used by the launch-time SOUL/configuration reads.
    /// Keep the real App Group when available. A missing group must not trap
    /// before the first scene; the fallback is private to this app, not a
    /// substitute shared container or a change to the signature entitlements.
    nonisolated static var minisStorageContainerRoot: URL {
        AppDirectories.appGroupContainer(SharedContainerStore.appGroupID)
            ?? AppDirectories.applicationSupport
    }

'''
text = text.replace(marker, helper + marker, 1)
budget.write_text(text)

# The migration has a separate forced group lookup. Do not try to move group
# data into a guessed container when iOS did not provide a group at all.
main = ios / 'MinisApp.swift'
text = main.read_text()
old = '        let container = fm.containerURL(forSecurityApplicationGroupIdentifier: "group.com.openminis.app")!'
new = '        guard let container = fm.containerURL(forSecurityApplicationGroupIdentifier: "group.com.openminis.app") else { return }'
if text.count(old) != 1:
    raise SystemExit(f'Expected one official App Group migration force unwrap, found {text.count(old)}')
main.write_text(text.replace(old, new, 1))

assert 'AppDirectories.appGroupContainer(SharedContainerStore.appGroupID)!' not in budget.read_text()
assert old not in main.read_text()
print('PASS: removed both launch storage force unwraps and guarded the separate App Group migration')
print('Existing group paths and all signing entitlements are unchanged; device crash cause still requires its crash report.')
