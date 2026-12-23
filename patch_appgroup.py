#!/usr/bin/env python3
import pathlib, sys
root = pathlib.Path(sys.argv[1] if len(sys.argv)>1 else "app")
def replace(path, old, new):
    p=root/path
    if not p.exists(): return
    s=p.read_text()
    if old in s:
        p.write_text(s.replace(old,new))
        print("patched", path)
# Main app storage roots: no App Group entitlement is valid on TrollStore.
replace(pathlib.Path("src/ios/Agent/Chat/AIChatViewModel+RequestBudget.swift"),
"""FileManager.default.containerURL(
            forSecurityApplicationGroupIdentifier: SharedContainerStore.appGroupID
        )!""",
"""(FileManager.default.containerURL(
            forSecurityApplicationGroupIdentifier: SharedContainerStore.appGroupID
        ) ?? FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0])""")
replace(pathlib.Path("src/ios/MinisApp.swift"),
'let container = fm.containerURL(forSecurityApplicationGroupIdentifier: "group.com.openminis.app")!',
'guard let container = fm.containerURL(forSecurityApplicationGroupIdentifier: "group.com.openminis.app") else { return }')
# The FileProvider appex can be launched independently by fileproviderd.
replace(pathlib.Path("src/ios/FileProvider/FileProviderExtension.swift"),
"""FileManager.default.containerURL(
            forSecurityApplicationGroupIdentifier: "group.com.openminis.app"
        )!""",
"""(FileManager.default.containerURL(
            forSecurityApplicationGroupIdentifier: "group.com.openminis.app"
        ) ?? FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0])""")
print("app-group fallback patch complete")
