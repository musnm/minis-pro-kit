import Foundation
struct ModKitInstalledCatalog: MMKInstalledAppCatalog {
    func list(includeSystem: Bool) throws -> [MMKInstalledAppInfo] {
        var error: NSError?
        let rows = ModKitAppCatalog.installedApps(includeSystem, error: &error)
        if let error { throw error }
        return rows.compactMap { row in
            guard let id = row["bundleID"] as? String, let path = row["bundlePath"] as? String else { return nil }
            let bundle = URL(fileURLWithPath:path)
            let info = NSDictionary(contentsOf:bundle.appendingPathComponent("Info.plist")) as? [String:Any] ?? [:]
            let executable = (info["CFBundleExecutable"] as? String).flatMap { name -> URL? in
                guard !name.contains("/"),name != ".",name != ".." else { return nil }; return bundle.appendingPathComponent(name)
            }
            return MMKInstalledAppInfo(bundleID:id,name:row["name"] as? String ?? id,version:row["version"] as? String ?? "",bundleURL:bundle,dataContainerURL:(row["containerPath"] as? String).map { URL(fileURLWithPath:$0) },executableURL:executable)
        }
    }
}
