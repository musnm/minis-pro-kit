import Foundation

public struct MMKInstalledAppInfo: Identifiable {
    public let bundleID: String
    public let name: String
    public let version: String
    public let bundleURL: URL
    public let dataContainerURL: URL?
    public let executableURL: URL?
    public var id: String { bundleID }
    public init(bundleID: String, name: String, version: String, bundleURL: URL, dataContainerURL: URL?, executableURL: URL?) {
        self.bundleID = bundleID; self.name = name; self.version = version; self.bundleURL = bundleURL; self.dataContainerURL = dataContainerURL; self.executableURL = executableURL
    }
}
public protocol MMKInstalledAppCatalog {
    func list(includeSystem: Bool) throws -> [MMKInstalledAppInfo]
}
// Public Foundation fallback. Original uses LSApplicationWorkspace; this scanner
// works only with readable directories provided by the integrating application.
public struct MMKDirectoryAppCatalog: MMKInstalledAppCatalog {
    public let roots: [URL]
    public init(roots: [URL]) { self.roots = roots }
    public func list(includeSystem: Bool = false) throws -> [MMKInstalledAppInfo] {
        var found: [String: MMKInstalledAppInfo] = [:]
        for root in roots {
            guard let enumerator = FileManager.default.enumerator(at: root, includingPropertiesForKeys: [.isDirectoryKey], options: [.skipsHiddenFiles]) else { continue }
            for case let url as URL in enumerator {
                guard url.pathExtension == "app" else { if enumerator.level > 3 { enumerator.skipDescendants() }; continue }
                enumerator.skipDescendants()
                if !includeSystem && url.path.hasPrefix("/Applications/") { continue }
                let plist = url.appendingPathComponent("Info.plist")
                guard let data = try? Data(contentsOf: plist), let info = (try? PropertyListSerialization.propertyList(from: data, format: nil)) as? [String: Any], let id = info["CFBundleIdentifier"] as? String else { continue }
                let executable = (info["CFBundleExecutable"] as? String).flatMap { value -> URL? in
                    guard !value.contains("/"), value != ".", value != ".." else { return nil }
                    return url.appendingPathComponent(value)
                }
                found[id] = MMKInstalledAppInfo(bundleID: id, name: info["CFBundleDisplayName"] as? String ?? info["CFBundleName"] as? String ?? id, version: info["CFBundleShortVersionString"] as? String ?? "", bundleURL: url, dataContainerURL: nil, executableURL: executable)
            }
        }
        return found.values.sorted { $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending }
    }
}
public struct MMKBinaryDelivery {
    public let workspace: URL
    private let onCopy: (URL) -> Void
    private let displayPath: (URL) -> String
    public init(workspace: URL, onCopy: @escaping (URL) -> Void = { _ in }, displayPath: @escaping (URL) -> String = { $0.path }) {
        self.workspace = workspace; self.onCopy = onCopy; self.displayPath = displayPath
    }
    public func visiblePath(_ url: URL) -> String { displayPath(url) }
    public func copy(_ source: URL) throws -> URL {
        guard source.isFileURL else { throw MMKReverseAnalysisError.invalidArgument }
        try FileManager.default.createDirectory(at: workspace, withIntermediateDirectories: true)
        let destination = workspace.appendingPathComponent(UUID().uuidString + "_" + source.lastPathComponent)
        try FileManager.default.copyItem(at: source, to: destination)
        onCopy(destination)
        return destination
    }
}
