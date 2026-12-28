import Foundation
extension ModKitRuntime {
    static func quoteShell(_ value:String)->String { "'"+value.replacingOccurrences(of:"'",with:"'\\''")+"'" }
    static func limitTerminalLines(_ output:String)->String {
        let lines=output.split(separator:"\n",omittingEmptySubsequences:false)
        let limit=max(1,terminal.maxOutputLines)
        guard lines.count>limit else{return output}
        return "…（输出已截断）…\n"+lines.suffix(limit).joined(separator:"\n")
    }
    static func nativeWorkingDirectory()->String {
        let path=terminal.workingDirectory
        // Settings default /root belongs to iSH; map that location to the
        // actual rootfs data directory when executing as the app identity.
        if path=="/root" { return RootfsManager.shared.dataPath.appendingPathComponent("root",isDirectory:true).path }
        return path
    }
}
extension AIChatViewModel {
    @MainActor func modKitNativeCommand(_ command:String,timeout:TimeInterval?) async -> (output:String,code:Int) {
        await withCheckedContinuation { continuation in
            ModKitNativeShell.execute(command,directory:ModKitRuntime.nativeWorkingDirectory(),
                root:ModKitRuntime.terminal.privilege == .systemRoot,timeout:timeout ?? 900) { result in
                let output=[result["stdout"] as? String ?? "",result["stderr"] as? String ?? "",result["error"] as? String ?? ""].filter{!$0.isEmpty}.joined(separator:"\n")
                continuation.resume(returning:(output,(result["exitCode"] as? NSNumber)?.intValue ?? -1))
            }
        }
    }
    @MainActor func modKitExecuteShell(_ command:String,timeout:TimeInterval,lineCallback:@escaping(String)->Void,partialCallback:@escaping(String)->Void = {_ in}) async throws -> CommandResult {
        let settings=ModKitRuntime.terminal
        guard settings.allowAIShell else {throw NSError(domain:"ModKitTerminal",code:1,userInfo:[NSLocalizedDescriptionKey:"AI 终端调用已关闭"])}
        guard settings.workingDirectory.hasPrefix("/"),!settings.workingDirectory.contains("\0") else {throw NSError(domain:"ModKitTerminal",code:2,userInfo:[NSLocalizedDescriptionKey:"工作目录不是有效绝对路径"])}
        if settings.privilege != .ishRoot {
            let result=await modKitNativeCommand(command,timeout:timeout)
            let rootUnavailable=settings.privilege == .systemRoot && (result.code == -1 || (result.code == 252 && result.output.contains("MODKIT_ROOT_IDENTITY_UNAVAILABLE")))
            if !rootUnavailable {lineCallback(ModKitRuntime.limitTerminalLines(result.output));return CommandResult(output:ModKitRuntime.limitTerminalLines(result.output),exitCode:result.code)}
            lineCallback("系统 Root 不可用，已回落 iSH Root。")
        }
        // Apply persisted host grants before a shell command uses their paths.
        if !ModKitRuntime.host.mounted.isEmpty {
            try await modKitPrepareHostGuest()
        }
        let script="cd "+ModKitRuntime.quoteShell(settings.workingDirectory)+" || exit 125\n"+command
        let result=try await executeCommand(script,timeout:timeout,lineCallback:lineCallback,partialCallback:partialCallback)
        return CommandResult(output:ModKitRuntime.limitTerminalLines(result.output),exitCode:result.exitCode)
    }
}
