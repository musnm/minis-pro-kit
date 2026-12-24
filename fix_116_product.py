#!/usr/bin/env python3
"""Restore 1.16 catalog integrity and repair the settings runtime merge."""
from pathlib import Path
import copy
import json
import re
import subprocess
import sys

app = Path(sys.argv[1] if len(sys.argv) > 1 else 'app').resolve()
root = app / 'src/ios'
upstream = '91901db77349579890c2449d607a19e93caf5274'
changed = set()

if len(sys.argv) > 2 and sys.argv[2] == '--verify-archive':
    reference = json.loads((Path(sys.argv[3]) / 'src/ios/Localizable.xcstrings').read_text())['strings']
    for language in ['en', 'zh-Hans']:
        table_path = app / (language + '.lproj') / 'Localizable.strings'
        assert table_path.is_file(), table_path
        table = json.loads(subprocess.check_output(['plutil', '-convert', 'json', '-o', '-', str(table_path)], text=True))
        for key in ['Welcome to Minis', 'Your first On-Device Agent is almost ready.', '%lld', 'Agent Tools', 'Send', 'Sign in with your OpenRouter account', 'Extensions']:
            expected = reference[key].get('localizations', {}).get(language, {}).get('stringUnit', {}).get('value', key)
            assert table.get(key, key) == expected, (language, key, table.get(key), expected)
            print('BUNDLE', language, key, '=', table.get(key, key), flush=True)
    print('ARCHIVE LOCALIZATION CHECK PASSED', flush=True)
    sys.exit(0)

def save(relative, text):
    path = root / relative
    if path.read_text() != text:
        path.write_text(text)
        changed.add(path)

def once(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new, 1)

# Restore all shared keys from the exact 1.16 source, preserving patch additions.
def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, 'duplicate catalog key: ' + key
        result[key] = value
    return result

catalog_path = root / 'Localizable.xcstrings'
original = json.loads(subprocess.check_output(
    ['git', '-C', str(app), 'show', upstream + ':src/ios/Localizable.xcstrings'],
    text=True), object_pairs_hook=unique_object)
merged = json.loads(catalog_path.read_text())
repaired = copy.deepcopy(original)
extras = {key: value for key, value in merged['strings'].items()
          if key not in original['strings']}
repaired['strings'].update(extras)
translations = {
    'Extensions': '扩展功能', 'Connections': '连接', 'Conversation': '对话',
    'Analysis Tools': '分析工具', 'Context Window': '上下文窗口', 'Personas': '人设',
    'Browser Privacy': '浏览器隐私', 'Reduce Fingerprinting': '减少浏览器指纹',
    'Applies to new browser tabs.': '对新建的浏览器标签页生效。',
    'HTTP Proxy': 'HTTP 代理', 'Relay Accounts': '中转站账号', 'GitHub': 'GitHub',
    'App Environment': '应用环境', 'Device Environment': '设备环境', 'Hybrid': '混合环境',
    'Linux Acceleration': 'Linux 加速', 'Source Default': '原版引擎',
    'JIT Kernel': 'JIT 引擎', 'Optimized': '优化引擎', 'Code Region': '代码缓存',
    'Debugger': '调试器', 'Attached': '已连接', 'Not Attached': '未连接',
    'Set Up JIT…': '设置 JIT…', 'Runtime Environment': '运行环境',
    'Uses the original Linux engine.': '使用原版 Linux 引擎。',
    'Uses the optimized Linux engine.': '使用优化的 Linux 引擎。',
    'JIT requires setup and an app restart.': 'JIT 需要先完成设置，然后重新启动应用。',
}
for key, zh in translations.items():
    entry = repaired['strings'].setdefault(key, {'extractionState': 'manual'})
    localizations = entry.setdefault('localizations', {})
    for language, value in [('en', key), ('zh-Hans', zh)]:
        if language not in original['strings'].get(key, {}).get('localizations', {}):
            localizations[language] = {'stringUnit': {'state': 'translated', 'value': value}}
save('Localizable.xcstrings', json.dumps(repaired, ensure_ascii=False, indent=2) + '\n')
roundtrip = json.loads(catalog_path.read_text(), object_pairs_hook=unique_object)
for key, entry in original['strings'].items():
    for field, value in entry.items():
        if field == 'localizations':
            for language, localized in value.items():
                assert roundtrip['strings'][key][field][language] == localized, (key, language)
        else:
            assert roundtrip['strings'][key][field] == value, key
for key in ['Welcome to Minis', 'Your first On-Device Agent is almost ready.',
            '%lld', 'Agent Tools', 'Send', 'Sign in with your OpenRouter account']:
    print('CATALOG', key, json.dumps(roundtrip['strings'][key].get('localizations', {}).get('zh-Hans'), ensure_ascii=False), flush=True)
print('Restored upstream catalog entries:', len(original['strings']), 'preserved additions:', len(extras), flush=True)

# A header declaration does not implement a selector. Restore the lost category.
relative = 'iSH/ISHKernel.m'
text = (root / relative).read_text()
if '#include <sys/sysctl.h>' not in text:
    text = once(text, '#include <sys/ucontext.h>', '#include <sys/ucontext.h>\n#include <sys/sysctl.h>')
status_method = '''+ (BOOL)jitDebuggerAttached {
#if TARGET_OS_SIMULATOR
    return NO;
#else
    struct kinfo_proc processInfo;
    memset(&processInfo, 0, sizeof(processInfo));
    size_t size = sizeof(processInfo);
    int mib[4] = { CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid() };
    if (sysctl(mib, 4, &processInfo, &size, NULL, 0) != 0 || size == 0) return NO;
    return (processInfo.kp_proc.p_flag & P_TRACED) != 0;
#endif
}
'''
if '+ (BOOL)jitDebuggerAttached {' not in text:
    assert '@implementation ISHKernel (JITSubstrate)' not in text
    text += '\n@implementation ISHKernel (JITSubstrate)\n\n' + status_method + '''
+ (BOOL)installJITRegionIfEnabled {
    NSString *mode = [[NSUserDefaults standardUserDefaults] stringForKey:@"agent.linux.acceleration.mode"];
    if (![mode isEqualToString:@"jit"]) return NO;
    NSInteger mb = [[NSUserDefaults standardUserDefaults] integerForKey:@"agent.jit.regionMB"];
    if (mb < 16 || mb > 96) mb = 32;
    NSString *reason = nil;
    BOOL ok = ish_ios_install_jit_region((size_t)mb << 20, &reason);
    if (!ok) NSLog(@"[JIT] region not installed: %@", reason);
    return ok;
}

@end
'''
else:
    text, count = re.subn(r'\+ \(BOOL\)jitDebuggerAttached \{.*?\n\}', lambda _: status_method.rstrip(), text, count=1, flags=re.S)
    assert count == 1
text = once(text, '    if (ish_jit_probe_serviced() == 0) {', '''    if (![ISHKernel jitDebuggerAttached]) {
        if (reason) *reason = @"no debugger is attached";
        return NO;
    }
    if (ish_jit_probe_serviced() == 0) {''')
assert text.count('+ (BOOL)jitDebuggerAttached {') == 1
assert text.count('+ (BOOL)installJITRegionIfEnabled {') == 1
assert 'ish_jit_probe_serviced' not in status_method
save(relative, text)
relative = 'iSH/ISHKernel.h'
text = (root / relative).read_text()
text = once(text, '''/// YES when a debugger (StikDebug / the built-in StikJIT helper) is attached
/// and servicing the breakpoint JIT protocol. Safe to call when none is: the
/// unserviced trap is stepped over and reported as NO.''', '''/// Whether this process has an attached debugger. A read-only process query;
/// never emits a breakpoint or changes signal handlers. Does not certify
/// support for the JIT protocol; the explicit JIT boot path validates that.''')
save(relative, text)

relative = 'Views/Settings/ToolsSettingsView.swift'
text = (root / relative).read_text()
text = once(text, '''            // Probe once per appearance: the probe is a real `brk` and has no
            // business running on every redraw.''', '''            // Read process status only; opening settings must not emit brk.''')
text = text.replace('AppLocalized("App 环境",', 'AppLocalized("App Environment",')
text = text.replace('AppLocalized("设备环境",', 'AppLocalized("Device Environment",')
text = text.replace('AppLocalized("混合",', 'AppLocalized("Hybrid",')
start = text.index('    private var accelFooter: String {')
end = text.index('    // MARK: - [T-user-ask]', start)
text = text[:start] + '''    private var accelFooter: String {
        switch accelMode {
        case LinuxAcceleration.jit:
            return AppLocalized("JIT requires setup and an app restart.")
        case LinuxAcceleration.optimized:
            return AppLocalized("Uses the optimized Linux engine.")
        default:
            return AppLocalized("Uses the original Linux engine.")
        }
    }

''' + text[end:]
save(relative, text)
relative = 'Views/ContentView/ContentView+EmptyState.swift'
text = (root / relative).read_text()
text = once(text, 'Text("\\(number)")', 'Text(verbatim: String(number))')
save(relative, text)

relative = 'iSH/Terminal/ModKit/ModKitIntegration.swift'
text = (root / relative).read_text()
start = text.index('@MainActor struct ModKitSettingsView: View {')
end = text.index('\nextension AIChatViewModel {', start)
view = '''@MainActor struct ModKitSettingsView: View {
    @State private var stealth = ModKitRuntime.stealthEnabled

    var body: some View {
        List {
            Section {
                NavigationLink {
                    MMKGitHubSettingsView(service: ModKitRuntime.github)
                } label: {
                    extensionLabel(AppLocalized("GitHub"), icon: "chevron.left.forwardslash.chevron.right", color: .gray)
                }
                NavigationLink {
                    MMKRelaySettingsView(store: ModKitRuntime.relay)
                } label: {
                    extensionLabel(AppLocalized("Relay Accounts"), icon: "server.rack", color: .green)
                }
                NavigationLink {
                    MMKProxySettingsView(model: ModKitRuntime.proxy)
                } label: {
                    extensionLabel(AppLocalized("HTTP Proxy"), icon: "network", color: .blue)
                }
            } header: {
                Text(AppLocalized("Connections"))
            }
            Section {
                NavigationLink {
                    MMKContextLimitSettingsView(settings: ModKitRuntime.context)
                } label: {
                    extensionLabel(AppLocalized("Context Window"), icon: "text.alignleft", color: .indigo)
                }
                NavigationLink {
                    MMKPersonaSettingsView(store: ModKitRuntime.persona)
                } label: {
                    extensionLabel(AppLocalized("Personas"), icon: "person.crop.circle", color: .pink)
                }
            } header: {
                Text(AppLocalized("Conversation"))
            }
            Section {
                NavigationLink {
                    MMKAnalysisSettingsView(settings: ModKitRuntime.analysis, probe: { try await ModKitRuntime.probeAnalysisTools() })
                } label: {
                    extensionLabel(AppLocalized("Analysis Tools"), icon: "cpu", color: .purple)
                }
            }
            Section {
                Toggle(isOn: $stealth) {
                    extensionLabel(AppLocalized("Reduce Fingerprinting"), icon: "hand.raised.fill", color: .teal)
                }
                .onChange(of: stealth) { value in ModKitRuntime.stealthEnabled = value }
            } header: {
                Text(AppLocalized("Browser Privacy"))
            } footer: {
                Text(AppLocalized("Applies to new browser tabs."))
            }
        }
        .listStyle(.insetGrouped)
        .navigationTitle(AppLocalized("Extensions"))
        .navigationBarTitleDisplayMode(.inline)
    }

    private func extensionLabel(_ title: String, icon: String, color: Color) -> some View {
        Label {
            Text(title)
        } icon: {
            Image(systemName: icon)
                .font(.system(size: 9))
                .foregroundColor(.white)
                .frame(width: 21, height: 21)
                .background(color, in: Circle())
        }
    }
}
'''
save(relative, text[:start] + view + text[end:])
relative = 'Views/Settings/SettingsSheet.swift'
text = (root / relative).read_text()
text = once(text, 'Text("扩展功能")', 'Text(AppLocalized("Extensions"))')
save(relative, text)

relative = 'iSH/Terminal/ModKit/MMKImported_02_AnalysisViews.swift'
text = (root / relative).read_text()
text = text.replace('函数识别、交叉引用、字符串提取（AI 可调用 r2_execute）', '函数、交叉引用与字符串')
text = text.replace('开启后 AI 获得 r2_execute 工具。首次使用会通过现有 pro-kit iSH 环境安装 radare2；安装失败将返回实际错误。', '首次使用时下载所需工具。')
text = text.replace('工具在 pro-kit 的同一个 iSH 环境内执行。首次使用需要联网安装相应 Alpine 软件包；宿主文件请沿用原有文件入口。', '在应用的 Linux 环境中运行。首次使用需要联网。')
text = text.replace('file 类型识别、sqlite3 读目标 App 数据库', '识别文件类型，查看 SQLite 数据库')
text = text.replace('}.navigationTitle("逆向分析")', '}.navigationTitle("分析工具").navigationBarTitleDisplayMode(.inline)')
save(relative, text)
relative = 'iSH/Terminal/ModKit/MMKImported_13_RelaySettingsView.swift'
text = (root / relative).read_text().replace('约定 GET {base}/me/quota 返回 {balance,currency,used,limit}。自建后端按此实现即可。', '余额与用量需要中转站支持查询。')
save(relative, text)
relative = 'iSH/Terminal/ModKit/MMKImported_10_PersonaViews.swift'
text = (root / relative).read_text().replace('开启后，每次请求会在 system 侧注入生效思维', '为对话设置默认的角色与回复风格')
text = text.replace('思维正文以 ops-notes 包裹注入；历史注入块会被自动剥离，重采样不会叠加。', '同一时间仅启用一个人设。')
text = text.replace('思维清单（同时只生效一份）', '人设列表')
text = once(text, '        .navigationTitle("人设管理")', '        .navigationTitle("人设管理")\n        .navigationBarTitleDisplayMode(.inline)')
save(relative, text)
relative = 'iSH/Terminal/ModKit/MMKImported_15_GitHubSettingsView.swift'
text = (root / relative).read_text()
start = text.index('            Section(header: Text("AI 可用能力")) {')
end = text.index('            if busy', start)
text = text[:start] + text[end:]
text = text.replace('服务器未返回权限列表（fine-grained token 可能不提供此头）', '未提供权限列表')
text = text.replace('GitHub personal access token', 'GitHub 个人访问令牌')
text = text.replace('}.navigationTitle("GitHub 连接")', '}.navigationTitle("GitHub").navigationBarTitleDisplayMode(.inline)')
save(relative, text)
relative = 'iSH/Terminal/ModKit/MMKImported_17_ContextLimitSettingsView.swift'
text = (root / relative).read_text().replace('}.navigationTitle("上下文窗口").onAppear {', '}.navigationTitle("上下文窗口").navigationBarTitleDisplayMode(.inline).onAppear {')
save(relative, text)

kernel = (root / 'iSH/ISHKernel.m').read_text()
status = kernel.split('+ (BOOL)jitDebuggerAttached {', 1)[1].split('\n}', 1)[0]
assert 'sysctl(' in status and 'ish_jit_probe_serviced' not in status
assert 'brk' not in status and 'sigaction' not in status
assert kernel.count('+ (BOOL)installJITRegionIfEnabled {') == 1
assert 'Text(verbatim: String(number))' in (root / 'Views/ContentView/ContentView+EmptyState.swift').read_text()
assert 'pro-kit' not in view and '终端 / Shell' not in view
swift = sorted(str(path) for path in changed if path.suffix == '.swift')
subprocess.run(['xcrun', 'swiftc', '-frontend', '-parse', *swift], check=True, timeout=180)
print('PRODUCT CHECK PASSED: original catalog, literal step digits, implemented JIT selectors, no-trap status query, native settings rows', flush=True)
print('Product repair files:', len(changed), flush=True)
