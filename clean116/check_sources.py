#!/usr/bin/env python3
"""Assert final 1.16 feature source contract without rewriting any source."""
from pathlib import Path
import json
import plistlib
import subprocess
import sys

app=Path(sys.argv[1]);ios=app/'src/ios';official='91901db77349579890c2449d607a19e93caf5274'

def require(path,tokens):
 s=(ios/path).read_text()
 for token in tokens:assert token in s,(path,token)
require('iSH/ISHKernel.m',['ish_jit_install_region','vm_remap','installJITRegionIfEnabled'])
require('Views/Settings/ToolsSettingsView.swift',['JITSetupSheet','apple-magnifier://enable-jit?bundle-id=','AgentRunEnvironment','LinuxAcceleration','deviceEnvironmentDidUpdate'])
require('Agent/Chat/AIChatViewModel+ISHCommand.swift',['DeviceEnvironmentInfo','supportsDeviceShell','runDeviceCommand'])
require('Agent/Chat/AIChatViewModel+ConcurrentTools.swift',['modKitExecute(name:','modKitExecuteShell(command','partialCallback:','ToolDocCatalog.toolName'])
# Extension tools execute once in the dispatch switch. Snapshot creation must
# retain every official assignment path and must never re-execute a tool.
rel='src/ios/Agent/Chat/AIChatViewModel+ConcurrentTools.swift'
concurrent=(app/rel).read_text()
baseline_concurrent=subprocess.check_output(['git','-C',str(app),'show',official+':'+rel],text=True)
def snapshot_block(text):
 return text.split('        let snapshot: ToolSnapshot\n',1)[1].split('        let snapshotResolver =',1)[0]
assert snapshot_block(concurrent)==snapshot_block(baseline_concurrent),'official snapshot construction changed'
assert concurrent.count('modKitExecute(name:')==1,'extension tool must execute only once'
assert concurrent.index('switch dispatchName {')<concurrent.index('modKitExecute(name:')<concurrent.index('let snapshot: ToolSnapshot'),'extension tool is not in execution dispatch'
print('PASS: extension tools use execution dispatch exactly once; official snapshot assignment paths unchanged')
require('Agent/Chat/AIChatViewModel+ToolDefinitions.swift',['ModKitRuntime.toolDefinitions()','resolvedToolLoadingMode'])
require('iSH/Terminal/ProFeatures/AIChatViewModel+ToolLoading.swift',['ToolLoadingSettings','ToolDocCatalog'])
ent=plistlib.loads((ios/'Minis-TrollStore.entitlements').read_bytes())
for key in ('platform-application','com.apple.private.security.no-sandbox','com.apple.security.cs.allow-jit','com.apple.security.cs.allow-unsigned-executable-memory','com.apple.security.cs.disable-library-validation','get-task-allow','com.apple.developer.kernel.increased-memory-limit'):
 assert ent.get(key) is True,key
for key in ('com.apple.private.cs.debugger','dynamic-codesigning','com.apple.private.skip-library-validation'):
 assert key not in ent, 'launch-prohibited entitlement: '+key
assert 'group.com.openminis.app' in ent['com.apple.security.application-groups']
# Exact original official provider sheets and home presentation, not relocated.
for rel in ('Views/Providers/AddProviderView.swift','Views/Providers/ProviderInstancesView.swift','Views/ContentView/ContentView.swift','Views/ContentView/ContentView+EmptyState.swift','Shared/AppLocalization.swift'):
 baseline=subprocess.check_output(['git','-C',str(app),'show',official+':src/ios/'+rel])
 assert (ios/rel).read_bytes()==baseline,rel
baseline=json.loads(subprocess.check_output(['git','-C',str(app),'show',official+':src/ios/Localizable.xcstrings']))['strings']
actual=json.loads((ios/'Localizable.xcstrings').read_text())['strings']
assert all(actual[k]==v for k,v in baseline.items()),'official catalog values changed'
print('PASS: original provider/home presentation, official localization, Pro JIT/device/tool features, actual ModKit dispatch hooks, launch-safe entitlements')
print('Source assertions do not prove on-device JIT availability or provider-sheet responsiveness.')
