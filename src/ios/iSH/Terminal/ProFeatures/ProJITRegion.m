#import "ProJITRegion.h"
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
