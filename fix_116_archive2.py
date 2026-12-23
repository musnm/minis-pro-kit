#!/usr/bin/env python3
"""Resolve the remaining diagnostics from archive run 51258962248."""
from pathlib import Path
import subprocess
import sys

root = Path(sys.argv[1] if len(sys.argv) > 1 else 'app') / 'src/ios'
changed = set()

def repair(relative, replacements):
    path = root / relative
    text = path.read_text()
    for old, new, expected in replacements:
        assert text.count(old) == expected, f'{relative}: expected {expected} sites for {old!r}, got {text.count(old)}'
        text = text.replace(old, new)
    path.write_text(text)
    changed.add(path)

# The 1.16 streams cancel the native URLSession task through LLMCancelGate.
# Their HTTP error helper must consume that same native byte sequence.
repair('Providers/Antigravity/AntigravityProvider.swift', [
    ('.compat14Bytes(for: request)', '.bytes(for: request)', 2),
    ('bytes: Compat14AsyncBytes', 'bytes: URLSession.AsyncBytes', 1),
    ('return AsyncThrowingStream { continuation in\n            Task { [self] in', 'return AsyncThrowingStream<LLMStreamChunk, Error> { continuation in\n            Task { [self] in', 1),
    ('return AsyncThrowingStream { continuation in\n            Task {\n', 'return AsyncThrowingStream<GeminiStreamEvent, Error> { continuation in\n            Task {\n', 1),
])

# coreRole contains only plain catalog keys, so retain value equality and
# resolve the selected key against the app language when showing the alert.
repair('Agent/ISH/AOJITCatalog.swift', [
    ('let coreRole: Compat14LocalizationValue?', 'let coreRole: String?', 1),
])
repair('Views/Rootfs/AOJITSettingsView.swift', [
    ('let role: String = image.coreRole?.resolved(in: AppBundle.current) ?? ""',
     'let role: String = image.coreRole.map { AppLocalized(Compat14LocalizationValue($0)) } ?? ""', 1),
])
repair('Agent/MessageList/CollectionViewMessageListV3/Coordinator/MessageListV3Coordinator+CellConfiguration.swift', [
    ('.environment(\\.toolCapsuleCap, previewTuck.capsuleCap)', '.environment(\\.toolCapsuleCap, self.previewTuck.capsuleCap)', 2),
])

# Separate the large onAppear procedure from the view's generic expression.
relative = 'Views/Chat/AIChatView/AIChatView.swift'
path = root / relative
text = path.read_text()
start_marker = '        .onAppear {\n            wireComposerActions()'
end_marker = '\n        }\n        .observingQuickActions(modifier: quickActionObserver)'
assert text.count(start_marker) == 1
start = text.index(start_marker)
end = text.index(end_marker, start)
body = text[start + len('        .onAppear {\n'):end]
old = '                    let loadLog = "🔄SESSION AIChatView.onAppear loading session \\(sessionId) isNew=\\(cached.isNew) msgs=\\(vm.messages.count)"'
assert body.count(old) == 1
body = body.replace(old, '                    let loadIsNew: String = String(cached.isNew)\n                    let loadMessageCount: String = String(vm.messages.count)\n                    var loadLog: String = "🔄SESSION AIChatView.onAppear loading session "\n                    loadLog += sessionId\n                    loadLog += " isNew=" + loadIsNew\n                    loadLog += " msgs=" + loadMessageCount')
text = text[:start] + '        .onAppear(perform: chatDidAppear)' + text[end + len('\n        }'):]
method_body = '\n'.join(line[4:] if line.startswith('    ') else line for line in body.splitlines())
assert text.endswith('}\n')
text = text[:-2] + '\n    private func chatDidAppear() {\n' + method_body + '\n    }\n}\n'
path.write_text(text)
changed.add(path)

# Keep camera construction and its capture log outside the body chain.
text = path.read_text()
start_marker = '            AnyView(\n                CameraPicker { image in'
end_marker = '\n        }\n        .compatPhotoPicker('
assert text.count(start_marker) == 1
start = text.index(start_marker)
end = text.index(end_marker, start)
text = text[:start] + '            cameraSheet' + text[end:]
methods = '''
    private var cameraSheet: AnyView {
        AnyView(
            CameraPicker(onCapture: cameraDidCapture)
                .ignoresSafeArea()
                .onAppear {
                    minisLogger.info("[QuickAction] fullScreenCover(camera) content onAppear — notifying workflow")
                    QuickActionWorkflow.shared.markCoverPresented()
                }
        )
    }

    private func cameraDidCapture(_ image: UIImage) {
        let width = Int(image.size.width)
        let height = Int(image.size.height)
        let dimensions = String(width) + "x" + String(height)
        let captureLog = "[QuickAction] CameraPicker onCapture size=" + dimensions
        minisLogger.info(captureLog)
        vm.addImageAttachment(image)
    }
'''
assert text.endswith('}\n')
text = text[:-2] + methods + '}\n'
path.write_text(text)

# The assembled source confirms the persistent diagnostic at chat line 1668.
# Keep the same message and observer; bound each interpolation separately.
old_share_log = r'            let lifecycleLog2: String = "[Share] AIChatView.onChange(bufferVersion)=\(newVersion) sessionId=\(sessionId ?? "nil") draftId=\(draftId ?? "nil") hasBuffer=\(shareCoordinator.pendingShareBuffer != nil)"'
new_share_log = '''            let shareVersionText: String = String(describing: newVersion)
            let shareSessionText: String = sessionId ?? "nil"
            let shareDraftText: String = draftId ?? "nil"
            let shareBufferPresent: Bool = shareCoordinator.pendingShareBuffer != nil
            var lifecycleLog2: String = "[Share] AIChatView.onChange(bufferVersion)="
            lifecycleLog2 += shareVersionText
            lifecycleLog2 += " sessionId="
            lifecycleLog2 += shareSessionText
            lifecycleLog2 += " draftId="
            lifecycleLog2 += shareDraftText
            lifecycleLog2 += " hasBuffer="
            lifecycleLog2 += String(shareBufferPresent)'''
repair('Views/Chat/AIChatView/AIChatView.swift', [(old_share_log, new_share_log, 1)])

# The archive's next diagnostic points at the interpolated Terminal mount log.
# Keep the same message while giving the Swift type checker concrete strings.
old_terminal_log = r'                            minisLogger.info("🔍MOUNT Terminal onAppear — re-mounting minis for session \(sid)")'
new_terminal_log = '''                            let terminalSessionText: String = sid
                            let terminalMountLog: String = "🔍MOUNT Terminal onAppear — re-mounting minis for session " + terminalSessionText
                            minisLogger.info(terminalMountLog)'''
repair('Views/Chat/AIChatView/AIChatView.swift', [(old_terminal_log, new_terminal_log, 1)])

# The merge left data-only CompatAlertAction values in native ViewBuilders.
# Both native alerts already have their Cancel button; remove only the stale
# duplicate. The file-not-found alert likewise uses the native two builders.
old_duplicate_cancel = '''            CompatAlertAction(AppLocalized("Cancel"), role: .cancel) {

            }
            Button(AppLocalized("Cancel"), role: .cancel) {}'''
new_native_cancel = '            Button(AppLocalized("Cancel"), role: .cancel) {}'
old_file_alert = '''        .compatAlert(
            AppLocalized("File Not Found"),'''
new_file_alert = '''        .alert(
            AppLocalized("File Not Found"),'''
repair('Views/Chat/AIChatView/AIChatView.swift', [
    (old_duplicate_cancel, new_native_cancel, 2),
    (old_file_alert, new_file_alert, 1),
])

# Run 21 reached the exit callback: isolate it and its optional session keys.
path = root / 'Views/Chat/AIChatView/AIChatView.swift'
text = path.read_text()
start_marker = '        .onDisappear {\n            isChatViewVisible = false'
end_marker = '\n        }\n        // [T-voice-bg-fg-gap] Structural immunity:'
assert text.count(start_marker) == 1
start = text.index(start_marker)
end = text.index(end_marker, start)
body = text[start + len('        .onDisappear {\n'):end]
old = '''            AlwaysOnController.shared.chatDisappeared(key: vm.sessionId ?? vm.draftId)
            FloatingWindowStore.shared.chatDisappeared(key: isReadOnly ? nil : (vm.sessionId ?? vm.draftId))'''
new = '''            let leavingSessionKey: String? = vm.sessionId ?? vm.draftId
            let leavingFloatingKey: String? = isReadOnly ? nil : leavingSessionKey
            AlwaysOnController.shared.chatDisappeared(key: leavingSessionKey)
            FloatingWindowStore.shared.chatDisappeared(key: leavingFloatingKey)'''
assert body.count(old) == 1
body = body.replace(old, new, 1)
text = text[:start] + '        .onDisappear(perform: chatDidDisappear)' + text[end + len('\n        }'):]
method_body = '\n'.join(line[4:] if line.startswith('    ') else line for line in body.splitlines())
assert text.endswith('}\n')
text = text[:-2] + '\n    private func chatDidDisappear() {\n' + method_body + '\n    }\n}\n'

# Bound the oversized SwiftUI expression at lifecycle and keyboard stages.
# The same modifiers still wrap the same subtree in the same order.
anchor = '    var body: some View {\n'
assert text.count(anchor) == 1
text = text.replace(anchor, '    private var chatPresentation: some View {\n', 1)
anchor = '        .onAppear(perform: chatDidAppear)'
assert text.count(anchor) == 1
text = text.replace(anchor, '    }\n\n    private var chatLifecycle: some View {\n        chatPresentation\n' + anchor, 1)
anchor = '        .ignoresSafeArea(\n            .keyboard,'
assert text.count(anchor) == 1
text = text.replace(anchor, '    }\n\n    var body: some View {\n        chatLifecycle\n' + anchor, 1)
path.write_text(text)

# The merge kept the partial callback state and use, but upstream's spawn
# counter displaced the overload introducing its parameter. Restore only
# that overload; the 1.16 launch body, leak guard and UTF-8 decoder stay intact.
shell_path = root / 'iSH/ISHShellExecutor.m'
shell_text = shell_path.read_text()
shell_header = (root / 'iSH/ISHShellExecutor.h').read_text()
old_shell_signature = '''+ (int)executeExecutable:(NSString *)executable
               arguments:(NSArray<NSString *> *)arguments
             environment:(NSDictionary<NSString *, NSString *> *)environment
               stdinData:(NSData *)stdinData
               fsContext:(uint64_t)fsContext
            lineCallback:(ISHShellLineCallback)lineCallback
              completion:(ISHShellCompletionCallback)completion {'''
partial_shell_signature = old_shell_signature.replace(
    '              completion:',
    '         partialCallback:(ISHShellPartialCallback)partialCallback\n              completion:',
)
assert shell_text.count(old_shell_signature) == 1
assert partial_shell_signature not in shell_text
assert shell_text.count('ctx.partialCallback = partialCallback;') == 1
assert 'partialCallback:(nullable ISHShellPartialCallback)partialCallback' in shell_header
shell_forwarder = '''
    return [self executeExecutable:executable
                         arguments:arguments
                       environment:environment
                         stdinData:stdinData
                         fsContext:fsContext
                      lineCallback:lineCallback
                   partialCallback:nil
                        completion:completion];
}

'''
shell_text = shell_text.replace(
    old_shell_signature,
    old_shell_signature + shell_forwarder + partial_shell_signature,
    1,
)
shell_path.write_text(shell_text)
print('Restored partial-callback overload:', shell_path, flush=True)

print('Remaining archive repairs:', len(changed), flush=True)
for path in sorted(changed):
    print(path, flush=True)
subprocess.run(['xcrun', 'swiftc', '-frontend', '-parse', *map(str, sorted(changed))], check=True, timeout=180)
