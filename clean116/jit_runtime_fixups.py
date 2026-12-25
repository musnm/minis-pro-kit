#!/usr/bin/env python3
"""Add the signature-permitted JIT route to the already-ported iSH substrate."""
from pathlib import Path
import re
import sys

app = Path(sys.argv[1])
ios = app / "src/ios"
dest = ios / "iSH/Terminal/ProFeatures"
dest.mkdir(parents=True, exist_ok=True)

(dest / "ProJITRegion.h").write_text("""#import <Foundation/Foundation.h>
#import <stddef.h>

BOOL ProJITCreateRegion(size_t bytes, void **rxOut, void **rwOut);
BOOL ProJITCanExecute(void);
""")

(dest / "ProJITRegion.m").write_text(r'''#import "ProJITRegion.h"
#import <mach/mach.h>
#import <sys/mman.h>
#import <libkern/OSCacheControl.h>
#import <signal.h>
#import <setjmp.h>
#import <pthread.h>
#import <stdint.h>
#import <string.h>

// Only use permissions already granted by the executable's signature.
// No csops mutation, trust-cache changes, exploit, or signature-check bypass.
#define PRO_JIT_MIN_REGION (1u << 20)
#define PRO_JIT_MAX_REGION (120u << 20)

static pthread_mutex_t testLock = PTHREAD_MUTEX_INITIALIZER;
static __thread sigjmp_buf testJump;
static __thread volatile sig_atomic_t testing;
static struct sigaction previousBus, previousSegv;

static void directTestSignal(int sig, siginfo_t *info, void *context) {
    if (testing) {
        testing = 0;
        siglongjmp(testJump, 1);
    }
    struct sigaction *old = sig == SIGBUS ? &previousBus : &previousSegv;
    if (old->sa_flags & SA_SIGINFO) {
        if (old->sa_sigaction) {
            old->sa_sigaction(sig, info, context);
            return;
        }
    } else {
        if (old->sa_handler == SIG_IGN) return;
        if (old->sa_handler != SIG_DFL && old->sa_handler) {
            old->sa_handler(sig);
            return;
        }
    }
    sigaction(sig, old, NULL);
    raise(sig);
}

BOOL ProJITCreateRegion(size_t bytes, void **rxOut, void **rwOut) {
#if !defined(__aarch64__)
    return NO;
#else
    // ish_jit_install_region rejects anything below 1 MiB and the upstream
    // emitter's region is capped at 120 MiB. Keep this helper inside that
    // contract so a successful self-test is a usable translator region.
    if (!rxOut || !rwOut || bytes < PRO_JIT_MIN_REGION || bytes > PRO_JIT_MAX_REGION)
        return NO;
    *rxOut = NULL;
    *rwOut = NULL;

    void *rw = mmap(NULL, bytes, PROT_READ | PROT_WRITE,
                    MAP_PRIVATE | MAP_ANON, -1, 0);
    if (rw == MAP_FAILED) return NO;

    vm_address_t rx = 0;
    vm_prot_t current = VM_PROT_NONE, maximum = VM_PROT_NONE;
    kern_return_t kr = vm_remap(mach_task_self(), &rx, bytes, 0, VM_FLAGS_ANYWHERE,
                                mach_task_self(), (vm_address_t)rw, FALSE,
                                &current, &maximum, VM_INHERIT_NONE);
    if (kr != KERN_SUCCESS) {
        munmap(rw, bytes);
        return NO;
    }
    if (mprotect((void *)rx, bytes, PROT_READ | PROT_EXEC) != 0) {
        munmap((void *)rx, bytes);
        munmap(rw, bytes);
        return NO;
    }

    // Prove that code written through the writable alias executes through RX.
    pthread_mutex_lock(&testLock);
    struct sigaction action = {0};
    action.sa_flags = SA_SIGINFO;
    action.sa_sigaction = directTestSignal;
    sigemptyset(&action.sa_mask);
    sigaction(SIGBUS, &action, &previousBus);
    sigaction(SIGSEGV, &action, &previousSegv);

    int answer = -1;
    if (sigsetjmp(testJump, 1) == 0) {
        testing = 1;
        uint32_t code[] = {0x52800540u, 0xD65F03C0u}; // mov w0,#42; ret
        memcpy(rw, code, sizeof(code));
        sys_icache_invalidate((void *)rx, sizeof(code));
        answer = ((int (*)(void))rx)();
        testing = 0;
    }
    testing = 0;
    sigaction(SIGBUS, &previousBus, NULL);
    sigaction(SIGSEGV, &previousSegv, NULL);
    pthread_mutex_unlock(&testLock);

    if (answer != 42) {
        munmap((void *)rx, bytes);
        munmap(rw, bytes);
        return NO;
    }
    *rxOut = (void *)rx;
    *rwOut = rw;
    return YES;
#endif
}

BOOL ProJITCanExecute(void) {
    void *rx = NULL;
    void *rw = NULL;
    // vm_page_size (16 KiB on current arm64 iOS) is only a page size; it is
    // below ish_jit_install_region's 1 MiB minimum and cannot be installed.
    size_t bytes = 16u << 20;
    if (!ProJITCreateRegion(bytes, &rx, &rw)) return NO;
    munmap(rx, bytes);
    munmap(rw, bytes);
    return YES;
}
''')

# The donor substrate is already present in ISHKernel.m. Match the actual
# statement with whitespace tolerance, not literal regex escape characters.
p = ios / "iSH/ISHKernel.m"
s = p.read_text()
import_line = '#import "Terminal/ProFeatures/ProJITRegion.h"\n'
if import_line not in s:
    s = import_line + s

jit_if = re.compile(
    r'(?m)^(?P<indent>[ \t]*)if[ \t]*\([ \t]*'
    r'ish_jit_probe_serviced[ \t]*\([ \t]*\)[ \t]*==[ \t]*0[ \t]*\)[ \t]*\{'
)
matches = list(jit_if.finditer(s))
if len(matches) != 1:
    raise SystemExit(
        'Expected one iSH JIT fallback anchor in ISHKernel.m; found '
        + str(len(matches))
    )
if 'void *directRX = NULL, *directRW = NULL;' not in s:
    m = matches[0]
    indent = m.group('indent')
    lines = [
        f'{indent}void *directRX = NULL, *directRW = NULL;',
        f'{indent}if (ProJITCreateRegion(bytes, &directRX, &directRW)) {{',
        f'{indent}    ish_jit_install_region(directRX, directRW, bytes);',
        f'{indent}    NSLog(@"[JIT] installed %zu MiB signature-permitted region rx=%p rw=%p", bytes >> 20, directRX, directRW);',
        f'{indent}    return YES;',
        f'{indent}}}',
        '',
    ]
    s = s[:m.start()] + '\n'.join(lines) + s[m.start():]
p.write_text(s)

# Register the Objective-C header inside the actual bridging-header guard.
p = ios / "MinisApp-Bridging-Header.h"
s = p.read_text()
bridge_line = '#import "iSH/Terminal/ProFeatures/ProJITRegion.h"'
if bridge_line not in s:
    guard = '#endif /* MinisApp_Bridging_Header_h */'
    if s.count(guard) != 1:
        raise SystemExit('Bridging-header guard not found exactly once')
    s = s.replace(guard, bridge_line + '\n\n' + guard, 1)
p.write_text(s)

# Both ToolsSettingsView and JITSetupSheet have a Debugger row. Only modify
# the former; the setup sheet and the remaining feature declarations stay intact.
p = ios / "Views/Settings/ToolsSettingsView.swift"
s = p.read_text()
boundary = '// MARK: - Acceleration modes'
if s.count(boundary) != 1:
    raise SystemExit('ToolsSettingsView declaration boundary not found exactly once')
s, tail = s.split(boundary, 1)
state = '    @State private var directJITAvailable: Bool?'
if state not in s:
    marker = '    @State private var showJITSetup = false'
    if s.count(marker) != 1:
        raise SystemExit('ToolsSettingsView JIT state anchor not found exactly once')
    s = s.replace(marker, marker + '\n' + state, 1)

status = '''                    HStack {
                        Text(AppLocalized("JIT Acceleration"))
                        Spacer()
                        Text(directJITAvailable == nil ? "—" : directJITAvailable == true ? AppLocalized("Enabled") : AppLocalized("Off"))
                            .foregroundStyle(directJITAvailable == true ? Color.green : Color.secondary)
                    }
'''
debugger = '''                    HStack {
                        Text(AppLocalized("Debugger"))'''
if 'Text(AppLocalized("JIT Acceleration"))' not in s:
    if s.count(debugger) != 1:
        raise SystemExit('ToolsSettingsView Debugger row anchor not found exactly once')
    s = s.replace(debugger, status + debugger, 1)

old_condition = 'if mode == LinuxAcceleration.jit, ISHKernel.jitDebuggerAttached() == false {'
new_condition = 'if mode == LinuxAcceleration.jit, directJITAvailable == false, ISHKernel.jitDebuggerAttached() == false {'
if old_condition in s:
    s = s.replace(old_condition, new_condition, 1)

loading = '            toolLoadingMode = ToolLoadingSettings.globalMode'
probe = '''            Task {
                let available = await Task.detached(priority: .utility) { ProJITCanExecute() }.value
                directJITAvailable = available
            }'''
if 'let available = await Task.detached(priority: .utility) { ProJITCanExecute() }.value' not in s:
    if s.count(loading) != 1:
        raise SystemExit('ToolsSettingsView loading-mode anchor not found exactly once')
    s = s.replace(loading, loading + '\n' + probe, 1)
p.write_text(s + boundary + tail)

print('PASS: direct JIT region uses the 1 MiB..120 MiB ish contract and scoped 1.16 anchors')
