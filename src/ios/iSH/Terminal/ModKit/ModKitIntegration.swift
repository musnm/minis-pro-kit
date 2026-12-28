import Foundation
import SwiftUI

@MainActor enum ModKitRuntime {
    static let host: MMKHostAccessManager = {
        let manager = MMKHostAccessManager.shared
        MMKHostGuestMounts.shared.configure(manager)
        return manager
    }()
    static let terminal: MMKTerminalSettings = {
        if UserDefaults.standard.object(forKey:"terminal.privilege") == nil {
            UserDefaults.standard.set(MMKTerminalPrivilege.ishRoot.rawValue,forKey:"terminal.privilege")
        }
        return MMKTerminalSettings()
    }()
    static let analysis = MMKAnalysisSettings()
    static let context = MMKContextWindowSettings()
    static let github = MMKGitHubService(keychainService: (Bundle.main.bundleIdentifier ?? "OpenMinis") + ".github")
    static var persona: MMKPersonaStore? = {
        let url = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("ModKit/Personas.json")
        return MMKPersonaStore(file: url)
    }()
    static func inject(_ system: String, model: String) -> String {
        persona?.inject(system:system,model:model,target:nil,tail:MMKPersonaEngine.defaultTail) ?? system
    }
    static func toolDefinitions() -> [AgentToolDefinition] {
        let string = { (description: String) in AgentToolParam(type: .string, description: description) }
        let title = string("简短的操作说明")
        var result = [AgentToolDefinition(name: "github", description: "Operate GitHub using the PAT configured in Settings. Actions: whoami,list_repos,get_repo,list_files,read_file,write_file,delete_file,list_commits,create_branch,list_issues,create_issue,comment_issue,search,api.", parameters: ["tool_title": title,"action": string("Action"),"repo": string("owner/name"),"path": string("File or API path"),"content": string("UTF8 contents"),"branch": string("Branch"),"ref": string("Ref"),"from": string("Source branch"),"message": string("Commit message"),"owner": string("Owner"),"query": string("Search"),"kind": string("Search category"),"method": string("HTTP method"),"body": string("Issue text or JSON body"),"title": string("Issue title"),"state": string("Issue state"),"number": AgentToolParam(type: .integer, description: "Issue number"),"limit": AgentToolParam(type: .integer, description: "Limit")], required: ["tool_title","action"])]
        result.append(AgentToolDefinition(name: "host_access", description: "List host locations or request access. Requests may require the user to resolve pending access in Settings.", parameters: ["tool_title":title,"action":string("list or request"),"location":string("apps,containers,shared,media,jb,root"),"path":string("Custom host path")], required:["tool_title","action"]))
        result.append(AgentToolDefinition(name: "host_file", description: "Access explicitly granted host paths. Actions: list_apps,container,ls,read,deliver,search,write,rm. Sensitive writes require user confirmation in the app.", parameters:["tool_title":title,"action":string("Action"),"path":string("Absolute host path"),"content":string("UTF8 content"),"bundle_id":string("Bundle identifier for container"),"keyword":string("Filename search"),"limit":AgentToolParam(type:.integer,description:"Maximum results")],required:["tool_title","action"]))
        if analysis.deepAnalysis { result.append(AgentToolDefinition(name:"r2_execute",description:"Execute installed r2 on a guest-visible binary; tool must exist in the Alpine environment.",parameters:["tool_title":title,"commands":string("r2 command string"),"file":string("Guest file path")],required:["tool_title","commands"])) }
        if analysis.binutils { result.append(AgentToolDefinition(name:"binutils_query",description:"Query binary structure using installed tools.",parameters:["tool_title":title,"tool":string("nm, nm -u, objdump -h, objdump -t, readelf -h, readelf -d, readelf -s, strings -a"),"file":string("Guest file path")],required:["tool_title","tool","file"])) }
        if analysis.fileTools { result.append(AgentToolDefinition(name:"file_query",description:"Identify a guest file or query SQLite readonly.",parameters:["tool_title":title,"file":string("Guest path"),"sql":string("Optional SQL")],required:["tool_title","file"])) }
        if analysis.capstone {
            result.append(AgentToolDefinition(name:"capstone_disasm",description:"Run a Python script with the bundled Capstone module. Print analysis results.",parameters:["tool_title":title,"code":string("Complete Python code using capstone")],required:["tool_title","code"]))
        }
        return result
    }
}
@MainActor struct ModKitPersonaView: View {
    var body: some View {
        if let store = ModKitRuntime.persona {
            MMKPersonaSettingsView(store:store)
        } else {
            Text("思维配置文件无法读取，请导出原文件后检查权限。")
        }
    }
}
// Host grants are queued on the main actor; kernel work runs on the coordinator.
// No semaphore or synchronous shell wait may be used from applyGrants.
@MainActor private final class MMKHostGuestMounts {
    static let shared = MMKHostGuestMounts()
    private var desired: [ISHExecutionCoordinator.ExternalMountSpec] = []
    private var active: [ISHExecutionCoordinator.ExternalMountSpec] = []
    private var pending: Task<Void, Error>?

    func configure(_ manager: MMKHostAccessManager) {
        manager.applyGrants = { [weak self, weak manager] locations, grants in
            guard let self, let manager else { return }
            self.enqueue(locations: locations, grants: grants, manager: manager)
        }
        enqueue(locations: manager.locations, grants: manager.mounted, manager: manager)
    }

    private func enqueue(locations: [MMKHostLocation], grants: [String: MMKHostMountPermission], manager: MMKHostAccessManager) {
        desired = locations.compactMap { location in
            guard let permission = grants[location.key] else { return nil }
            return ISHExecutionCoordinator.ExternalMountSpec(
                linuxDir: "/var/minis/host/" + location.key,
                hostPath: manager.resolvedPath(location), readOnly: permission == .readOnly)
        }
        let previous = pending
        pending = Task {
            _ = try? await previous?.value
            // Settings can grant access before the first shell boots iSH.
            while !ISHKernel.shared.isBooted {
                try Task.checkCancellation()
                if desired.isEmpty && active.isEmpty { return }
                try await Task.sleep(nanoseconds: 250_000_000)
            }
            // Read the latest desired state, not a pre-boot grant snapshot.
            let target = desired
            for old in active where !target.contains(where: {
                $0.linuxDir == old.linuxDir && $0.hostPath == old.hostPath && $0.readOnly == old.readOnly
            }) {
                try await ISHExecutionCoordinator.shared.modKitUnmountHost(old.linuxDir)
                active.removeAll { $0.linuxDir == old.linuxDir }
            }
            for entry in target where !active.contains(where: { $0.linuxDir == entry.linuxDir }) {
                try await ISHExecutionCoordinator.shared.modKitMountHost(entry)
                active.append(entry)
            }
        }
    }

    func synchronize() async throws { try await pending?.value }
}

extension ISHExecutionCoordinator {
    fileprivate func modKitMountHost(_ entry: ExternalMountSpec) throws {
        guard ISHKernel.shared.isBooted else { throw ISHCoordinatorError.kernelNotBooted }
        // mkdir on the host alone misses fakefs meta.db. Register only the
        // empty parent directories, never recursively scan a granted host root.
        let empty = FileManager.default.temporaryDirectory.appendingPathComponent("ModKitHostMetadata", isDirectory: true)
        try FileManager.default.createDirectory(at: empty, withIntermediateDirectories: true)
        for parent in ["/var", "/var/minis", "/var/minis/host"] {
            let data = RootfsManager.shared.dataPath.appendingPathComponent(String(parent.dropFirst()), isDirectory: true)
            try FileManager.default.createDirectory(at: data, withIntermediateDirectories: true)
            registerFakefsMetadataRecursively(for: empty, linuxPrefix: parent)
        }
        let result = ISHKernel.shared.bindMountPath(entry.linuxDir, toHostPath: entry.hostPath, readOnly: entry.readOnly)
        guard result == 0 else {
            throw NSError(domain: "ModKitHostMount", code: Int(result), userInfo: [NSLocalizedDescriptionKey: "bind \(entry.linuxDir) -> \(entry.hostPath) failed: \(result)"])
        }
    }

    fileprivate func modKitUnmountHost(_ path: String) throws {
        let result = ISHKernel.shared.bindUnmountPath(path)
        guard result == 0 else {
            throw NSError(domain: "ModKitHostMount", code: Int(result), userInfo: [NSLocalizedDescriptionKey: "unmount \(path) failed: \(result)"])
        }
    }
}

extension AIChatViewModel {
    @MainActor func modKitPrepareHostGuest() async throws {
        _ = ModKitRuntime.host
        // Boots iSH and establishes existing shared mounts without blocking MainActor.
        let result = try await runAppEnvironmentCommand(":", timeout:30, lineCallback:{_ in}, partialCallback:{_ in})
        guard result.exitCode == 0 else {
            throw NSError(domain:"ModKitHostMount", code:result.exitCode, userInfo:[NSLocalizedDescriptionKey:result.output])
        }
        try await MMKHostGuestMounts.shared.synchronize()
    }

    @MainActor func modKitExecute(name: String, args: [String: Any]) async throws -> String {
        func need(_ key: String) throws -> String { guard let value=args[key] as? String,!value.isEmpty else { throw MMKReverseAnalysisError.invalidArgument }; return value }
        if name == "github" {
            let value = try await MMKGitHubTool(service:ModKitRuntime.github).execute(action:try need("action"),args:args)
            if let text=value as? String { return text }
            return String(decoding:try JSONSerialization.data(withJSONObject:value,options:[.prettyPrinted,.fragmentsAllowed]),as:UTF8.self)
        }
        if name == "host_access" {
            _ = ModKitRuntime.host
            if args["action"] as? String == "list" {
                try await modKitPrepareHostGuest()
                return ModKitRuntime.host.locations.map {
                    "\($0.key): \($0.path) granted=\(ModKitRuntime.host.isAllowed($0)) guest=/var/minis/host/\($0.key)"
                }.joined(separator:"\n")
            }
            let location: MMKHostLocation
            if let path=args["path"] as? String { location=try ModKitRuntime.host.addCustomLocation(path:path) }
            else { guard let found=ModKitRuntime.host.locations.first(where:{$0.key == args["location"] as? String}) else { throw MMKReverseAnalysisError.invalidArgument }; location=found }
            guard ModKitRuntime.host.requestAccess(location,requester:"AI") else {
                return "访问尚未授权；请在设置 → 挂载外部目录 → 宿主访问处理请求后重试。"
            }
            try await modKitPrepareHostGuest()
            return "已授权并挂载：/var/minis/host/" + location.key
        }
        if name == "host_file" {
            _ = ModKitRuntime.host
            try await modKitPrepareHostGuest()
            let action = try need("action")
            let deliveryName = "ModKitDelivery/" + UUID().uuidString
            let deliveryHost = Self.minisSharedPersistentDir.appendingPathComponent(deliveryName, isDirectory: true)
            let deliveryGuest = Self.minisSharedLinuxDir + "/" + deliveryName
            if action == "read" || action == "deliver" {
                // Create guest parents through the coordinator (including meta.db).
                let result = try await runAppEnvironmentCommand("mkdir -p '" + deliveryGuest + "'", timeout:30, lineCallback:{_ in}, partialCallback:{_ in})
                guard result.exitCode == 0 else {
                    throw NSError(domain:"ModKitHostDelivery", code:result.exitCode, userInfo:[NSLocalizedDescriptionKey:result.output])
                }
            }
            let api=MMKHostFileAccess(manager:ModKitRuntime.host,deliveryDirectory:deliveryHost)
            let path=(args["path"] as? String) ?? ""
            if action != "list_apps" && action != "container" && path.isEmpty {throw MMKReverseAnalysisError.invalidArgument}
            func guestCopy(_ url: URL) async -> String {
                await ISHExecutionCoordinator.shared.registerFakefsMetadataRecursively(for:deliveryHost, linuxPrefix:deliveryGuest)
                return deliveryGuest + "/" + url.lastPathComponent
            }
            switch action {
            case "list_apps":
                let location=MMKHostLocation.builtins.first{$0.key == "apps"}!
                guard ModKitRuntime.host.isAllowed(location) || ModKitRuntime.host.mounted["root"] != nil else {throw MMKHostAccessError.denied}
                let list=try ModKitInstalledCatalog().list(includeSystem:true)
                let rows=list.map { app in ["bundle_id":app.bundleID,"name":app.name,"bundle_path":app.bundleURL.path,"data_container":app.dataContainerURL?.path ?? ""] }
                return String(decoding:try JSONSerialization.data(withJSONObject:rows,options:.prettyPrinted),as:UTF8.self)
            case "container":
                let location=MMKHostLocation.builtins.first{$0.key == "containers"}!
                guard ModKitRuntime.host.isAllowed(location) || ModKitRuntime.host.mounted["root"] != nil else {throw MMKHostAccessError.denied}
                let id=try need("bundle_id")
                guard let app=try ModKitInstalledCatalog().list(includeSystem:true).first(where:{$0.bundleID==id}),let url=app.dataContainerURL else {throw MMKHostAccessError.missingPath}
                return url.path
            case "search":
                let keyword=try need("keyword")
                let limit=min(5000,max(1,(args["limit"] as? Int) ?? 200))
                var pending=[path],found:[String]=[],visited=Set<String>()
                while let directory=pending.popLast(),found.count<limit,visited.count<10000 {
                    let canonical=MMKHostAccessManager.canonicalPath(directory)
                    if !visited.insert(canonical).inserted {continue}
                    for item in try api.list(directory,limit:5000) {
                        if item.name.localizedCaseInsensitiveContains(keyword) {found.append(item.path);if found.count>=limit {break}}
                        if item.directory {pending.append(item.path)}
                    }
                }
                return found.joined(separator:"\n")
            case "ls":return String(decoding:try JSONEncoder().encode(api.list(path)),as:UTF8.self)
            case "read":switch try api.read(path) { case .text(let text):return text; case .delivered(let url,let size):return "Guest copy: \(await guestCopy(url)) (\(size) bytes)" }
            case "deliver":return await guestCopy(try api.deliver(path))
            case "write":
                let content = try need("content")
                if ModKitRuntime.host.needsWriteConfirmation(for:path) {
                    guard await ModKitHostWriteApproval.shared.request("写入 "+path+"\n字符数：\(content.count)\n"+String(content.prefix(1000))) else { throw MMKHostAccessError.denied }
                }
                try api.write(path,content:content,confirmed:true);return "已写入"
            case "rm":
                if ModKitRuntime.host.needsWriteConfirmation(for:path) {
                    guard await ModKitHostWriteApproval.shared.request("删除 "+path) else { throw MMKHostAccessError.denied }
                }
                try api.remove(path,confirmed:true);return "已删除"
            default:throw MMKReverseAnalysisError.invalidArgument
            }
        }
        if name == "capstone_disasm" {
            guard ModKitRuntime.analysis.capstone else { throw MMKReverseAnalysisError.disabled }
            let code=try need("code")
            let encoded=Data(code.utf8).base64EncodedString()
            let script="/tmp/capstone-"+UUID().uuidString+".py"
            let command="printf %s '"+encoded+"' | base64 -d > '"+script+"' && python3 '"+script+"'; rc=$?; rm -f '"+script+"'; exit $rc"
            let result=try await runAppEnvironmentCommand(command,timeout:300,lineCallback:{_ in},partialCallback:{_ in})
            guard result.exitCode == 0 else {throw NSError(domain:"Capstone",code:result.exitCode,userInfo:[NSLocalizedDescriptionKey:result.output])}
            return result.output
        }
        let invocation: MMKToolInvocation
        if name == "r2_execute" {
            guard ModKitRuntime.analysis.deepAnalysis else { throw MMKReverseAnalysisError.disabled }
            var argv=["-q","-e","scr.color=0","-e","bin.relocs.apply=true","-c",try need("commands")]
            if let file=args["file"] as? String { argv.append(file) }
            invocation=MMKToolInvocation(executable:"r2",arguments:argv)
        } else if name == "binutils_query" {
            guard ModKitRuntime.analysis.binutils else { throw MMKReverseAnalysisError.disabled }
            let tool=try need("tool");guard ["nm","nm -u","objdump -h","objdump -t","readelf -h","readelf -d","readelf -s","strings -a"].contains(tool) else { throw MMKReverseAnalysisError.invalidArgument }
            let words=tool.split(separator:" ").map(String.init);invocation=MMKToolInvocation(executable:words[0],arguments:Array(words.dropFirst())+[try need("file")])
        } else {
            guard ModKitRuntime.analysis.fileTools else { throw MMKReverseAnalysisError.disabled }
            if let sql=args["sql"] as? String { invocation=MMKToolInvocation(executable:"sqlite3",arguments:["-readonly",try need("file"),sql]) }
            else { invocation=MMKToolInvocation(executable:"file",arguments:[try need("file")]) }
        }
        let result=try await runAppEnvironmentCommand(invocation.shellCommand,timeout:300,lineCallback:{_ in},partialCallback:{_ in})
        guard result.exitCode == 0 else {throw NSError(domain:"ReverseTool",code:result.exitCode,userInfo:[NSLocalizedDescriptionKey:result.output])}
        return result.output
    }
}

@MainActor final class ModKitHostWriteApproval: ObservableObject {
    static let shared = ModKitHostWriteApproval()
    @Published var pending: String?
    private var waiter: CheckedContinuation<Bool,Never>?
    func request(_ description: String) async -> Bool {
        guard waiter == nil else { return false }
        return await withCheckedContinuation { continuation in
            waiter = continuation; pending = description
            Task { [weak self] in
                try? await Task.sleep(nanoseconds:120_000_000_000)
                if self?.pending == description { self?.resolve(false) }
            }
        }
    }
    func resolve(_ allowed: Bool) {
        let continuation = waiter; waiter = nil; pending = nil
        continuation?.resume(returning:allowed)
    }
}
