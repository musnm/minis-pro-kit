#!/usr/bin/env python3
"""Parse production Swift with the project's regex mode.

Default: whole production tree. --changed-surface: files/directories directly
modified or newly connected by this clean port; full Xcode archive follows.
"""
from pathlib import Path
import subprocess
import sys

app=Path(sys.argv[1]);ios=app/'src/ios';changed='--changed-surface' in sys.argv[2:]
if changed:
    paths=[]
    for directory in (ios/'iSH/Terminal/ModKit',ios/'iSH/Terminal/ProFeatures'):
        if directory.exists(): paths.extend(directory.rglob('*.swift'))
    paths.extend((ios/'Agent/Chat').glob('AIChatViewModel*.swift'))
    paths.extend([
        ios/'Agent/BrowserUse/BrowserUseManager.swift',
        ios/'Views/Settings/ToolsSettingsView.swift',
        ios/'Views/Settings/SettingsSheet.swift',
        ios/'Views/Settings/MountedFoldersSettingsView.swift',
        ios/'Views/Settings/SoulSettingsView.swift',
        ios/'Views/ContentView/ContentView+SidebarToolbar.swift',
        ios/'Views/Chat/AIChatView/AIChatView+NavigationTitle.swift',
        ios/'Views/Chat/AIChatView/Toolbar/ChatToolbarHost.swift',
        ios/'Views/Chat/AIChatView/Floating/FloatingWindowChrome.swift',
        ios/'Views/Chat/OffloadPermissionDialog.swift',
        ios/'MinisApp.swift',
    ])
else:
    paths=list(ios.rglob('*.swift'))
files=sorted({p for p in paths if p.is_file() and not any(x in p.parts for x in ('MinisTests','MinisUITests','MinisTestHost','.build'))})
failures=[]
for path in files:
    p=subprocess.run(['xcrun','swiftc','-frontend','-enable-bare-slash-regex','-parse',str(path)],capture_output=True,text=True,timeout=30)
    if p.returncode:
        failures.append(str(path));print(p.stdout+p.stderr,flush=True)
print('Production Swift files parsed:',len(files),'; parse failures:',len(failures),'; scope:',('changed-surface' if changed else 'full-tree'),flush=True)
if failures:raise SystemExit(1)
