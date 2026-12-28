//
//  ProxySettingsView.swift
//  features/06-mitm-proxy
//
//  代理设置页。文案按二进制里的中文原句：
//    "HTTP/HTTPS 中间人代理" / "启动代理" / "HTTPS 抓包" /
//    "可查看流量并改写请求/响应" / "规则对经过代理的流量即时生效" /
//    "查看 CA 证书" / "清空抓包记录"
//
//  GPL-3.0
//

import SwiftUI
import Network
import UniformTypeIdentifiers
import Security

public struct MMKProxySettingsView: View {

    @StateObject private var model = MMKProxyViewModel()
    @State private var showingCAImporter=false

    public init() {}

    public var body: some View {
        Form {
            statusSection
            caSection
            rulesSection
            captureSection
        }
        .navigationTitle("抓包代理")
        .navigationBarTitleDisplayMode(.inline)
        .fileImporter(isPresented:$showingCAImporter,allowedContentTypes:[.data,.item]) { result in
            model.importCA(result)
        }
    }

    // MARK: 状态

    private var statusSection: some View {
        Section {
            HStack {
                Circle()
                    .fill(model.isRunning ? .green : .secondary)
                    .frame(width: 8, height: 8)
                Text(model.stateText)
                Spacer()
                Button(model.isRunning ? "停止" : "启动代理") {
                    model.toggle()
                }
                .buttonStyle(.bordered)
                .tint(model.isRunning ? .red : .accentColor)
            }
            if model.isRunning {
                HStack {
                    Text("代理地址")
                    Spacer()
                    Text(model.address)
                        .font(.system(.footnote, design: .monospaced))
                        .textSelection(.enabled)
                }
                Text("HTTPS 仅转发 CONNECT 隧道；上游未实现叶证书签发，不能解密内容。")
                    .font(.footnote).foregroundStyle(.secondary)
            }
        } header: {
            Text("HTTP/HTTPS 中间人代理")
        } footer: {
            Text("可查看流量并改写请求/响应。规则对经过代理的流量即时生效。")
        }
    }

    // MARK: CA

    private var caSection: some View {
        Section {
            if model.hasCA {
                Button("查看 CA 证书") { model.showingCA = true }
                    .sheet(isPresented: $model.showingCA) {
                        NavigationStack {
                            VStack(alignment: .leading, spacing: 12) {
                                Text("仅查看与导出证书；当前实现没有叶证书签发能力，不进行 HTTPS 解密。")
                                    .font(.footnote).foregroundStyle(.secondary)
                                Text(model.caSummary)
                                    .font(.system(.caption, design: .monospaced))
                                    .textSelection(.enabled)
                                Spacer()
                            }
                            .padding()
                            .navigationTitle("CA 证书")
                            .navigationBarTitleDisplayMode(.inline)
                        }
                    }
                Button("导出 CA 到文件") { model.exportCA() }
                if let url=model.exportedCAURL { ShareLink("分享 CA 文件",item:url) }
            } else {
                Text("尚未配置 CA 证书，HTTPS 只会记录 CONNECT 目标，不解密内容。")
                    .font(.footnote).foregroundStyle(.secondary)
                Button("导入 CA（.der / .pem）") { showingCAImporter=true }
            }
        } header: {
            Text("证书")
        }
    }

    // MARK: 规则

    private var rulesSection: some View {
        Section {
            ForEach(model.rules) { rule in
                VStack(alignment: .leading, spacing: 4) {
                    Text(rule.pattern)
                        .font(.system(.footnote, design: .monospaced))
                    Text("\(rule.action.rawValue)\(rule.key.map { " · \($0)" } ?? "")\(rule.value.map { " = \($0)" } ?? "")")
                        .font(.caption2).foregroundStyle(.secondary)
                }
            }
            .onDelete { model.deleteRules(at: $0) }

            HStack {
                TextField("host/path 正则，如 api\\.example\\.com/v1", text: $model.draftPattern)
                    .font(.system(.footnote, design: .monospaced))
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
            }
            Picker("动作", selection: $model.draftAction) {
                ForEach([MMKProxyRule.Action.setHeader, .block, .mock, .rewriteBody], id: \.self) {
                    Text($0.rawValue).tag($0)
                }
            }
            if model.draftAction == .setHeader {
                TextField("Header 名", text: $model.draftKey)
                TextField("Header 值", text: $model.draftValue)
            } else if model.draftAction == .mock {
                TextField("返回的 body", text: $model.draftValue)
            } else if model.draftAction == .rewriteBody {
                TextField("查找", text: $model.draftSearch)
                TextField("替换为", text: $model.draftReplacement)
            }
            Button("添加规则") { model.addRule() }
                .disabled(model.draftPattern.isEmpty)
        } header: {
            Text("改写规则")
        } footer: {
            Text("规则对经过代理的流量即时生效。左滑删除。")
        }
    }

    // MARK: 抓包

    private var captureSection: some View {
        Section {
            NavigationLink("查看抓包记录（\(model.captureCount)）") {
                MMKCaptureListView()
            }
            Button("清空抓包记录", role: .destructive) { model.clearCaptures() }
        } header: {
            Text("流量")
        }
    }
}

// MARK: - ViewModel

@MainActor
final class MMKProxyViewModel: ObservableObject {

    @Published var isRunning = false
    @Published var stateText = "未启动"
    @Published var interceptionEnabled = false
    @Published var rules: [MMKProxyRule] = []
    @Published var captureCount = 0
    @Published var showingCA = false
    @Published var hasCA = false
    @Published var caSummary = ""
    @Published private(set) var exportedCAURL: URL?
    private var caData: Data?
    private let caDefaultsKey="modkit.proxy.ca.der"

    @Published var draftPattern = ""
    @Published var draftAction: MMKProxyRule.Action = .setHeader
    @Published var draftKey = ""
    @Published var draftValue = ""
    @Published var draftSearch = ""
    @Published var draftReplacement = ""

    private let server = MMKMITMProxyServer()
    private var port: UInt16 = 8888
    private var timer: Timer?

    var address: String { "127.0.0.1:\(port)" }

    init() {
        if let data=UserDefaults.standard.data(forKey:caDefaultsKey),SecCertificateCreateWithData(nil,data as CFData) != nil {
            caData=data;hasCA=true;caSummary="DER certificate (\(data.count) bytes)"
        }
        server.stateHandler = { [weak self] state in
            Task { @MainActor in self?.apply(state) }
        }
        refreshCaptures()
        timer = Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { _ in
            Task { @MainActor in self.refreshCaptures() }
        }
    }

    private func apply(_ state: MMKMITMProxyServer.State) {
        switch state {
        case .running(let p):
            isRunning = true; port = p; stateText = "运行中"
        case .starting:
            stateText = "启动中…"
        case .failed(let message):
            isRunning = false; stateText = "失败：\(message)"
        case .stopped:
            isRunning = false; stateText = "未启动"
        }
    }

    func toggle() {
        if isRunning {
            server.stop()
        } else {
            do {
                var options = MMKMITMProxyServer.Options()
                options.port = port
                options.interceptionEnabled = false
                try server.start(options: options, ca: nil)
            } catch {
                stateText = "启动失败：\(error.localizedDescription)"
            }
        }
    }

    func applyOptions() {
        guard isRunning else { return }
        server.stop()
        toggle()
    }

    func addRule() {
        let rule = MMKProxyRule(pattern: draftPattern, action: draftAction,
                             key: draftKey.isEmpty ? nil : draftKey,
                             value: draftValue.isEmpty ? nil : draftValue,
                             search: draftSearch.isEmpty ? nil : draftSearch,
                             replacement: draftReplacement.isEmpty ? nil : draftReplacement)
        rules.append(rule)
        server.rules = rules
        draftPattern = ""; draftKey = ""; draftValue = ""
        draftSearch = ""; draftReplacement = ""
    }

    func deleteRules(at offsets: IndexSet) {
        rules.remove(atOffsets: offsets)
        server.rules = rules
    }

    func refreshCaptures() {
        Task {
            captureCount = await MMKCaptureStore.shared.snapshot().count
        }
    }

    func clearCaptures() {
        Task {
            await MMKCaptureStore.shared.clear()
            await MainActor.run { captureCount = 0 }
        }
    }

    func importCA(_ result: Result<URL,Error>) {
        do {
            let url=try result.get()
            let scoped=url.startAccessingSecurityScopedResource()
            defer { if scoped { url.stopAccessingSecurityScopedResource() } }
            let raw=try Data(contentsOf:url)
            var data=raw
            if let text=String(data:raw,encoding:.utf8),text.contains("-----BEGIN CERTIFICATE-----") {
                guard let begin=text.range(of:"-----BEGIN CERTIFICATE-----"),
                      let end=text.range(of:"-----END CERTIFICATE-----",range:begin.upperBound..<text.endIndex),
                      let der=Data(base64Encoded:String(text[begin.upperBound..<end.lowerBound]),options:.ignoreUnknownCharacters) else {
                    stateText="无效的 PEM 证书";return
                }
                data=der
            }
            guard SecCertificateCreateWithData(nil,data as CFData) != nil else { stateText="无效的 DER 证书";return }
            UserDefaults.standard.set(data,forKey:caDefaultsKey)
            caData=data;hasCA=true;caSummary="DER certificate (\(data.count) bytes)";exportedCAURL=nil
        } catch { stateText=error.localizedDescription }
    }
    func exportCA() {
        guard let caData else { return }
        do {
            let url=FileManager.default.temporaryDirectory.appendingPathComponent("minis-proxy-ca.der")
            try caData.write(to:url,options:.atomic);exportedCAURL=url
        } catch { stateText=error.localizedDescription }
    }
}

// MARK: - 抓包列表

struct MMKCaptureListView: View {
    @State private var items: [MMKCapturedExchange] = []

    var body: some View {
        List(items) { item in
            VStack(alignment: .leading, spacing: 3) {
                Text(item.summary).font(.system(.footnote, design: .monospaced))
                Text(item.timestamp.formatted(date: .omitted, time: .standard))
                    .font(.caption2).foregroundStyle(.secondary)
            }
        }
        .navigationTitle("抓包记录")
        .task {
            items = await MMKCaptureStore.shared.snapshot()
        }
    }
}
