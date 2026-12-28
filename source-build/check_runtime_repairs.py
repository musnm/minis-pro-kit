#!/usr/bin/env python3
from pathlib import Path
import ast,sys
app=Path(sys.argv[1]);kit=Path(sys.argv[2]);ios=app/'src/ios';dest=ios/'iSH/Terminal/ModKit'
for f in (kit/'build').glob('*.py'): ast.parse(f.read_text(),filename=str(f))
for f in (app/'source-build').glob('*.py'): ast.parse(f.read_text(),filename=str(f))
settings=(ios/'Views/Settings/SettingsSheet.swift').read_text()
assert settings.count('Section("扩展功能")')==1
assert settings.count('ModKitPersonaView()')==1
assert settings.count('MMKHostAccessSettingsView(')==1
assert settings.count('MMKTargetAppsView(')==1
for name in ['MountedFoldersSettingsView.swift','ToolsSettingsView.swift','SoulSettingsView.swift']:
 text=(ios/'Views/Settings'/name).read_text()
 assert 'MMKHostAccessSettingsView(' not in text and 'MMKTargetAppsView(' not in text
assert 'ModKitPersonaView()' not in (ios/'Views/Settings/SoulSettingsView.swift').read_text()
for folder in [ios,kit/'features',kit/'build']:
 for f in folder.rglob('*.swift'):
  assert 'MMKProxySettingsView' not in f.read_text() and 'MITMProxy' not in f.read_text(),f
assert 'captureProxy' not in settings
for f in [dest/'0_HostAccessManager.swift',kit/'features/03-host-access/reconstruction/Sources/HostAccessKit/HostAccessManager.swift']:
 text=f.read_text();assert 'detectedJailbreakRoot' in text and 'setJailbreakRoot' in text and '/var/containers/Bundle/Application' in text
for f in [dest/'3_AnalysisViews.swift',kit/'features/05-reverse-toolchain/reconstruction/Sources/ReverseAnalysisKit/AnalysisViews.swift']:
 text=f.read_text();assert 'Task.detached' in text and '枚举失败' in text and 'ProgressView()' in text
for f in [dest/'8_PersonaViews.swift',kit/'features/07-persona-injection/reconstruction/PersonaViews.swift']:
 text=f.read_text();assert 'editing = nil' in text and 'self.id = value.id' in text
assert (dest/'ModKitAppCatalog.m').read_bytes()==(kit/'build/ModKitAppCatalog.m').read_bytes()
assert 'g_jit_region_installed' in (ios/'iSH/ISHKernel.m').read_text()
assert 'jitRegionInstalled()' in (ios/'Views/Settings/ToolsSettingsView.swift').read_text()
for f in [dest/'ModKitAnalysisRuntime.swift',kit/'build/install_analysis_runtime.py',kit/'features/05-reverse-toolchain/src/ReverseTools.swift',kit/'toolchain/setup_rootfs.sh']:
 text=f.read_text();assert 'pdg;q' in text and 'r2 -L' not in text and "r2 -qc 'Lc'" not in text
print('PASS: source contracts, removed proxy, catalog, persona, host roots, JIT state and Python syntax')
