import Foundation
extension AIChatViewModel {
    @MainActor var modKitAutoContextEnabled: Bool {
        ModKitRuntime.context.resolve(modelWindow:0,session:sessionId).autoCompactEnabled
    }
}
