#!/usr/bin/env python3
"""Use executable memory granted by the signature before asking an external debugger."""
from pathlib import Path
import sys

app=Path(sys.argv[1]);ios=app/'src/ios';dest=ios/'iSH/Terminal/ProFeatures'
(dest/'ProJITRegion.h').write_text('''#import <Foundation/Foundation.h>
BOOL ProJITCreateRegion(size_t bytes, void **rxOut, void **rwOut);
BOOL ProJITCanExecute(void);
''')
(dest/'ProJITRegion.m').write_text(r'''#import "ProJITRegion.h"
#import <sys/mman.h>
#import <mach/mach.h>
#import <libkern/OSCacheControl.h>
#import <signal.h>
#import <setjmp.h>
#import <pthread.h>

// Only use the permissions already granted by the executable's signature.
// No csops mutation, trust-cache changes, exploit or signature-check bypass.
static pthread_mutex_t testLock = PTHREAD_MUTEX_INITIALIZER;
static __thread sigjmp_buf testJump;
static __thread volatile sig_atomic_t testing;
static struct sigaction previousBus, previousSegv;
static void directTestSignal(int sig, siginfo_t *info, void *context) {
    if (testing) { testing = 0; siglongjmp(testJump, 1); }
    struct sigaction *old = sig == SIGBUS ? &previousBus : &previousSegv;
    if (old->sa_flags & SA_SIGINFO) {
        if (old->sa_sigaction) { old->sa_sigaction(sig, info, context); return; }
    } else {
        if (old->sa_handler == SIG_IGN) return;
        if (old->sa_handler != SIG_DFL && old->sa_handler) { old->sa_handler(sig); return; }
    }
    sigaction(sig, old, NULL);
    raise(sig);
}
BOOL ProJITCreateRegion(size_t bytes, void **rxOut, void **rwOut) {
#if !defined(__aarch64__)
    return NO;
#else
    if (!rxOut || !rwOut || bytes < 4096) return NO;
    *rxOut = NULL; *rwOut = NULL;
    void *rw = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    if (rw == MAP_FAILED) return NO;
    vm_address_t rx = 0;
    vm_prot_t current = VM_PROT_NONE, maximum = VM_PROT_NONE;
    kern_return_t kr = vm_remap(mach_task_self(), &rx, bytes, 0, VM_FLAGS_ANYWHERE,
                               mach_task_self(), (vm_address_t)rw, FALSE,
                               &current, &maximum, VM_INHERIT_NONE);
    if (kr != KERN_SUCCESS) { munmap(rw, bytes); return NO; }
    if (mprotect((void *)rx, bytes, PROT_READ | PROT_EXEC) != 0) {
        munmap((void *)rx, bytes); munmap(rw, bytes); return NO;
    }
    // Prove the region really executes code written through its writable alias.
    pthread_mutex_lock(&testLock);
    struct sigaction action = {0};
    action.sa_flags = SA_SIGINFO; action.sa_sigaction = directTestSignal;
    sigemptyset(&action.sa_mask);
    sigaction(SIGBUS, &action, &previousBus); sigaction(SIGSEGV, &action, &previousSegv);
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
    sigaction(SIGBUS, &previousBus, NULL); sigaction(SIGSEGV, &previousSegv, NULL);
    pthread_mutex_unlock(&testLock);
    if (answer != 42) { munmap((void *)rx, bytes); munmap(rw, bytes); return NO; }
    *rxOut = (void *)rx; *rwOut = rw;
    return YES;
#endif
}
BOOL ProJITCanExecute(void) {
    void *rx = NULL, *rw = NULL;
    size_t bytes = (size_t)vm_page_size;
    if (!ProJITCreateRegion(bytes, &rx, &rw)) return NO;
    munmap(rx, bytes); munmap(rw, bytes);
    return YES;
}
''')
p=ios/'iSH/ISHKernel.m';s=p.read_text();s='#import "Terminal/ProFeatures/ProJITRegion.h"\n'+s
needle='''    if (ish_jit_probe_serviced() == 0) {'''
assert s.count(needle)==1
s=s.replace(needle,'''    void *directRX = NULL, *directRW = NULL;
    if (ProJITCreateRegion(bytes, &directRX, &directRW)) {
        ish_jit_install_region(directRX, directRW, bytes);
        NSLog(@"[JIT] installed %zu MiB signature-permitted region rx=%p rw=%p", bytes >> 20, directRX, directRW);
        return YES;
    }

'''+needle)
p.write_text(s)
p=ios/'MinisApp-Bridging-Header.h';s=p.read_text();s+='\n#import "iSH/Terminal/ProFeatures/ProJITRegion.h"\n';p.write_text(s)
# Preserve debugger status separately; gate setup on a real execution probe.
p=ios/'Views/Settings/ToolsSettingsView.swift';s=p.read_text()
s=s.replace('    @State private var showJITSetup = false','    @State private var showJITSetup = false\n    @State private var directJITAvailable: Bool?')
needle='''                    HStack {
                        Text(AppLocalized("Debugger"))'''
assert s.count(needle)==1
s=s.replace(needle,'''                    HStack {
                        Text(AppLocalized("JIT Acceleration"))
                        Spacer()
                        Text(directJITAvailable == nil ? "—" : directJITAvailable == true ? AppLocalized("Enabled") : AppLocalized("Off"))
                            .foregroundStyle(directJITAvailable == true ? Color.green : Color.secondary)
                    }
'''+needle)
s=s.replace('if mode == LinuxAcceleration.jit, ISHKernel.jitDebuggerAttached() == false {','if mode == LinuxAcceleration.jit, directJITAvailable == false, ISHKernel.jitDebuggerAttached() == false {')
needle='''            toolLoadingMode = ToolLoadingSettings.globalMode'''
assert s.count(needle)==1
s=s.replace(needle,needle+'''
            Task {
                let available = await Task.detached(priority: .utility) { ProJITCanExecute() }.value
                directJITAvailable = available
            }''')
p.write_text(s)
print('Direct JIT uses signature-permitted executable pages and actual generated-code self-test; debugger fallback retained')
