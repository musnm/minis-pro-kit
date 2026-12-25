//
//  MCPJSONImportSheet.swift
//  MinisApp
//
//  Paste an MCP server config (Claude-Desktop mcpServers JSON or compatible
//  variants), preview the parsed servers, then commit. Mirrors the Skills
//  import UX.
//

import SwiftUI

struct MCPJSONImportSheet: View {
    @Environment(\.presentationMode) private var presentationMode
    @ObservedObject private var store = MCPStore.shared

    @State private var text: String = ""
    @State private var parsed: [MCPServerConfig] = []
    @State private var errorMessage: String?

    var body: some View {
        CompatNavigationStack {
            Form {
                Section(header: Text(LKey("Paste MCP JSON"))) {
                    TextEditor(text: $text)
                        .font(.system(.footnote, design: .monospaced))
                        .frame(minHeight: 220)
                        .settingsTextEditorBox()
                        .autocorrectionDisabled()
                        .compat14TextInputAutocapitalization(.never)
                        .onChange(of: text) { _ in
                            parsed = []
                            errorMessage = nil
                        }
                }

                if let errorMessage {
                    Section {
                        Text(errorMessage)
                            .font(.footnote)
                            .foregroundColor(.red)
                    }
                }

                if !parsed.isEmpty {
                    Section(header: Text(LKey("Preview"))) {
                        Text(String(format: AppLocalized("Found %d server(s)"), parsed.count))
                            .font(.subheadline.weight(.semibold))
                        ForEach(parsed) { server in
                            HStack(spacing: 8) {
                                Image(systemName: server.isSTDIO ? "terminal" : "globe")
                                    .foregroundColor(.secondary)
                                Text(server.id)
                                Spacer()
                                Text(server.isSTDIO ? "STDIO" : "HTTP")
                                    .font(.caption2.weight(.semibold))
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                }
            }
<<<<<<< HEAD
            // Mac: grouped and sized, so the text box reads as a box (iOS: unchanged).
            .settingsSheetForm()
            .navigationTitle(Text("Import JSON"))
=======
            .navigationTitle(Text(AppLocalized("Import JSON")))
>>>>>>> 8cae45d49023a854ac3975111decc1a01605755f
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(AppLocalized("Cancel")) { presentationMode.wrappedValue.dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    if parsed.isEmpty {
                        Button(AppLocalized("Parse")) { parse() }
                            .disabled(text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                    } else {
                        Button(AppLocalized("Import")) { commit() }
                    }
                }
            }
        }
    }

    private func parse() {
        do {
            parsed = try store.parseImport(text)
            errorMessage = nil
        } catch {
            parsed = []
            errorMessage = error.localizedDescription
        }
    }

    private func commit() {
        store.commitImport(parsed)
        presentationMode.wrappedValue.dismiss()
    }
}
