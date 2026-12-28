import Foundation

@MainActor public final class MMKHostFileAccess {
    public struct MMKEntry: Codable {
        public let name: String
        public let path: String
        public let directory: Bool
        public let size: Int64
    }
    public enum MMKReadResult { case text(String), delivered(URL, size: Int64) }
    private let manager: MMKHostAccessManager
    private let deliveryDirectory: URL
    public init(manager: MMKHostAccessManager, deliveryDirectory: URL) {
        self.manager = manager; self.deliveryDirectory = deliveryDirectory
    }
    private func checked(_ path: String, write: Bool = false, confirmed: Bool = false) throws -> URL {
        guard path.hasPrefix("/"), !path.contains("\0") else { throw MMKHostAccessError.invalidPath }
        let url = URL(fileURLWithPath: path).standardizedFileURL.resolvingSymlinksInPath()
        guard let permission = manager.permission(for: url.path) else { throw MMKHostAccessError.denied }
        if write {
            guard permission == .readWrite else { throw MMKHostAccessError.readOnly }
            guard !Self.isSystemCritical(url.path) else { throw MMKHostAccessError.readOnly }
            if manager.needsWriteConfirmation(for: url.path) && !confirmed { throw MMKHostAccessError.confirmationRequired }
        }
        return url
    }
    // Conservative reconstruction; original complete predicate has not been recovered.
    public static func isSystemCritical(_ path: String) -> Bool {
        ["/", "/System", "/bin", "/sbin", "/usr", "/var/containers/Bundle/Application", "/private/var/containers/Bundle/Application"].contains {
            $0 == "/" ? path == "/" : MMKHostAccessManager.contains(path, under: $0)
        }
    }
    public func list(_ path: String, limit: Int = 200) throws -> [MMKEntry] {
        let url = try checked(path)
        return try FileManager.default.contentsOfDirectory(at: url, includingPropertiesForKeys: [.isDirectoryKey, .fileSizeKey])
            .sorted { $0.lastPathComponent < $1.lastPathComponent }.prefix(max(0, limit)).map {
                let values = try $0.resourceValues(forKeys: [.isDirectoryKey, .fileSizeKey])
                return MMKEntry(name: $0.lastPathComponent, path: $0.path, directory: values.isDirectory ?? false, size: Int64(values.fileSize ?? 0))
            }
    }
    public func read(_ path: String, inlineLimit: Int = 65536) throws -> MMKReadResult {
        let url = try checked(path)
        let size = (try FileManager.default.attributesOfItem(atPath: url.path)[.size] as? NSNumber)?.int64Value ?? 0
        if size <= Int64(max(0, inlineLimit)) {
            let data = try Data(contentsOf: url)
            if !data.contains(0), let text = String(data: data, encoding: .utf8) { return .text(text) }
        }
        return .delivered(try deliver(path), size: size)
    }
    public func deliver(_ path: String) throws -> URL {
        let source = try checked(path)
        try FileManager.default.createDirectory(at: deliveryDirectory, withIntermediateDirectories: true)
        let destination = deliveryDirectory.appendingPathComponent(UUID().uuidString + "_" + source.lastPathComponent)
        try FileManager.default.copyItem(at: source, to: destination)
        return destination
    }
    public func write(_ path: String, content: String, confirmed: Bool = false) throws {
        let url = try checked(path, write: true, confirmed: confirmed)
        try Data(content.utf8).write(to: url, options: .atomic)
    }
    public func remove(_ path: String, confirmed: Bool = false) throws {
        try FileManager.default.removeItem(at: checked(path, write: true, confirmed: confirmed))
    }
}

// Call native iSH methods on the execution queue required by the host project.
@MainActor public final class MMKHostMountAdapter {
    public typealias Mount = (_ guestPath: String, _ hostPath: String, _ readOnly: Bool) throws -> Void
    public typealias Unmount = (_ guestPath: String) throws -> Void
    private let mount: Mount
    private let unmount: Unmount
    private var active: [String: (String, MMKHostMountPermission)] = [:]
    public init(mount: @escaping Mount, unmount: @escaping Unmount) { self.mount = mount; self.unmount = unmount }
    public func apply(locations: [MMKHostLocation], grants: [String: MMKHostMountPermission], resolve: (MMKHostLocation) -> String) throws {
        let old = active
        var next: [String: (String, MMKHostMountPermission)] = [:]
        for location in locations {
            if let permission = grants[location.key] { next[location.key] = (resolve(location), permission) }
        }
        func install(_ target: [String: (String, MMKHostMountPermission)]) throws {
            for key in Array(active.keys) where target[key] == nil || target[key]?.0 != active[key]?.0 || target[key]?.1 != active[key]?.1 {
                try unmount("/var/minis/host/" + key); active.removeValue(forKey: key)
            }
            for (key, value) in target where active[key] == nil {
                try mount("/var/minis/host/" + key, value.0, value.1 == .readOnly); active[key] = value
            }
        }
        do { try install(next) } catch {
            let failure = error
            do { try install(old) } catch { throw NSError(domain: "HostMountAdapter", code: 2, userInfo: [NSLocalizedDescriptionKey: "Mount failed: \(failure); rollback failed: \(error)"]) }
            throw failure
        }
    }
}
