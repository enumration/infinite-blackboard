import AppKit
import Foundation
import SwiftUI
import UniformTypeIdentifiers

// 権限を保存しない設計：選択したプロジェクトフォルダだけに一時アクセスする。
// シェル・AppleScript・ネットワークAPIは使用しない。
@main
struct InfiniteBlackboardApp: App {
    @StateObject private var model = ConverterModel()

    var body: some Scene {
        WindowGroup("Infinite Blackboard Converter") {
            ConverterView(model: model)
                .frame(minWidth: 690, minHeight: 560)
        }
        .defaultSize(width: 840, height: 660)
    }
}

struct ConverterView: View {
    @ObservedObject var model: ConverterModel

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(alignment: .top, spacing: 14) {
                if let iconURL = Bundle.main.url(forResource: "BlackboardIcon", withExtension: "png"),
                   let icon = NSImage(contentsOf: iconURL) {
                    Image(nsImage: icon)
                        .resizable()
                        .aspectRatio(contentMode: .fit)
                        .frame(width: 48, height: 48)
                        .clipShape(RoundedRectangle(cornerRadius: 11))
                } else {
                    Image(systemName: "text.book.closed.fill")
                        .font(.system(size: 34))
                        .foregroundColor(.accentColor)
                }
                VStack(alignment: .leading, spacing: 3) {
                    Text("Infinite Blackboard Converter")
                        .font(.title2.weight(.semibold))
                    Text("LaTeX → 縦長スクロール型HTML")
                        .foregroundStyle(.secondary)
                }
                Spacer()
            }

            GroupBox("1. プロジェクトを選択") {
                VStack(alignment: .leading, spacing: 9) {
                    HStack {
                        Text(model.projectURL?.path ?? "フォルダが選択されていません")
                            .font(.callout)
                            .lineLimit(2)
                            .textSelection(.enabled)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        Button("フォルダを選択…") { model.chooseProjectFolder() }
                            .disabled(model.running)
                    }
                    Text("\\inputで参照するTeXや画像も含め、講演のファイル一式を置いたフォルダを選んでください。")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
                .padding(5)
            }

            GroupBox("2. 原稿・変換設定") {
                VStack(alignment: .leading, spacing: 12) {
                    if model.texFiles.isEmpty {
                        Text("先にプロジェクトフォルダを選択してください。")
                            .foregroundStyle(.secondary)
                    } else {
                        Picker("LaTeX原稿", selection: $model.selectedTex) {
                            ForEach(model.texFiles, id: \.self) { path in
                                Text(path).tag(path)
                            }
                        }
                        .disabled(model.running)
                    }
                    HStack(spacing: 18) {
                        Picker("TikZ画像形式", selection: $model.tikzFormat) {
                            Text("PNG（画像形式）").tag("png")
                            Text("SVG（利用可時・失敗時は高精細PNG）").tag("svg")
                        }
                        .pickerStyle(.segmented)
                        .frame(width: 300)
                        .disabled(model.running)
                        Spacer()
                        Text("TikZはLuaLaTeXで描画／shell-escape無効")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    HStack(spacing: 8) {
                        Text(model.texLiveURL?.path ?? "TeX Live本体: 未選択（TikZで必要な場合）")
                            .font(.caption)
                            .lineLimit(1)
                            .truncationMode(.middle)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        Button("TeX Liveフォルダを選択…") { model.chooseTeXLiveFolder() }
                            .disabled(model.running)
                    }
                }
                .padding(5)
            }

            HStack(spacing: 12) {
                Button {
                    model.convertSelectedFile()
                } label: {
                    Label("HTMLに変換", systemImage: "arrow.triangle.2.circlepath")
                        .frame(minWidth: 130)
                }
                .buttonStyle(.borderedProminent)
                .disabled(model.running || model.selectedTex.isEmpty)

                Button("生成HTMLを開く") { model.openGeneratedHTML() }
                    .disabled(model.running || model.generatedURL == nil)

                if model.running {
                    ProgressView().controlSize(.small)
                    Text("変換中…")
                        .foregroundStyle(.secondary)
                } else {
                    Text(model.statusText)
                        .font(.callout)
                        .foregroundStyle(model.isError ? Color.red : Color.secondary)
                }
                Spacer()
            }

            VStack(alignment: .leading, spacing: 7) {
                Text("変換ログ")
                    .font(.headline)
                ScrollView {
                    Text(model.logText)
                        .font(.system(size: 12, design: .monospaced))
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .textSelection(.enabled)
                        .padding(10)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(Color(nsColor: .textBackgroundColor))
                .clipShape(RoundedRectangle(cornerRadius: 8))
                .overlay(RoundedRectangle(cornerRadius: 8).stroke(Color.secondary.opacity(0.2)))
            }

            HStack {
                Image(systemName: "lock.shield")
                Text("選択フォルダ以外へのアクセス権・ネットワーク権限・管理者権限は要求しません。")
                Spacer()
            }
            .font(.caption)
            .foregroundStyle(.secondary)
        }
        .padding(22)
    }
}

final class ConverterModel: ObservableObject {
    @Published var projectURL: URL?
    @Published var texLiveURL: URL?
    @Published var texFiles: [String] = []
    @Published var selectedTex: String = ""
    @Published var tikzFormat: String = "svg"
    @Published var running = false
    @Published var generatedURL: URL?
    @Published var statusText: String = "準備完了"
    @Published var isError = false
    @Published var logText: String = "フォルダを選択してください。\n\n必要な外部ツール：Python 3.9以上、Pandoc。\nTikZを利用する場合：LuaLaTeX。SVGはdvisvgm・pdf2svg・pdftocairo・Inkscapeのいずれかで生成し、利用できないときはPNGに自動切替します。"

    private let fixedSearchPath = [
        "/opt/homebrew/bin", "/usr/local/bin", "/opt/local/bin", "/Library/TeX/texbin",
        "/Library/Frameworks/Python.framework/Versions/Current/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"
    ]

    // TeX Live is a distinct read-only input. Grant access only by explicit
    // selection, without widening the app's filesystem entitlements.
    func chooseTeXLiveFolder() {
        let panel = NSOpenPanel()
        panel.title = "TeX Liveのインストールフォルダを選択"
        panel.message = "通常は /usr/local/texlive/2026 です。TeXパッケージを読み込むための一時的なアクセスだけに使用します。"
        panel.prompt = "このフォルダを使用"
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.canCreateDirectories = false
        panel.allowsMultipleSelection = false
        panel.directoryURL = URL(fileURLWithPath: "/usr/local/texlive", isDirectory: true)
        guard panel.runModal() == .OK, let folder = panel.url else { return }
        let scoped = folder.startAccessingSecurityScopedResource()
        defer { if scoped { folder.stopAccessingSecurityScopedResource() } }
        // No shell, file writes, or recursive enumeration of the TeX tree.
        guard FileManager.default.fileExists(atPath:
                folder.appendingPathComponent("texmf-dist/web2c/texmf.cnf").path) else {
            isError = true
            statusText = "TeX Liveフォルダの場所を確認してください"
            logText += "\nTeX Liveのルートフォルダ（例: /usr/local/texlive/2026）を選択してください。\n"
            return
        }
        texLiveURL = folder
        isError = false
        statusText = "TeX Liveフォルダを選択しました"
        logText += "\nTeX Live: " + folder.path + "\n"
    }

    func chooseProjectFolder() {
        let panel = NSOpenPanel()
        panel.title = "講演原稿のプロジェクトフォルダを選択"
        panel.message = "このフォルダのTeX、図、分割原稿を読み、HTMLを同じフォルダ内へ保存します。"
        panel.prompt = "このフォルダを使用"
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.allowsMultipleSelection = false
        panel.canCreateDirectories = false
        if panel.runModal() != .OK { return }
        guard let folder = panel.url else { return }

        // フォルダを選んだ時だけ temporary security-scope を取得する。
        let scoped = folder.startAccessingSecurityScopedResource()
        defer { if scoped { folder.stopAccessingSecurityScopedResource() } }

        let files = scanTexFiles(in: folder)
        projectURL = folder
        texFiles = files
        selectedTex = files.first(where: { $0 == "talk.tex" || $0 == "main.tex" }) ?? files.first ?? ""
        generatedURL = nil
        isError = false
        statusText = files.isEmpty ? "TeXファイルが見つかりません" : "準備完了"
        logText = "選択: \(folder.path)\n検出したTeXファイル: \(files.count)件\n"
    }

    private func scanTexFiles(in folder: URL) -> [String] {
        guard let enumerator = FileManager.default.enumerator(
            at: folder, includingPropertiesForKeys: [.isRegularFileKey, .isSymbolicLinkKey],
            options: [.skipsHiddenFiles, .skipsPackageDescendants]
        ) else { return [] }
        var found: [String] = []
        for case let file as URL in enumerator {
            guard let values = try? file.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey]) else { continue }
            if values.isSymbolicLink == true { enumerator.skipDescendants(); continue }
            guard values.isRegularFile == true, file.pathExtension.lowercased() == "tex" else { continue }
            let relative = String(file.path.dropFirst(folder.path.count)).trimmingCharacters(in: CharacterSet(charactersIn: "/"))
            // UIの動作を重くしないよう、表示件数を制限する。
            found.append(relative)
            if found.count >= 300 { break }
        }
        return found.sorted { $0.localizedStandardCompare($1) == .orderedAscending }
    }

    // Apple's /usr/bin/python3 is an Xcode/Command Line Tools launcher.
    // It may invoke xcrun, which is unavailable inside an App Sandbox.
    // Use only a separately installed Python 3 interpreter. Never relax the sandbox.
    private func findPython() -> URL? {
        let candidates = [
            "/Library/Frameworks/Python.framework/Versions/Current/bin/python3",
            "/opt/homebrew/bin/python3", "/usr/local/bin/python3",
            "/opt/local/bin/python3"
        ]
        for path in candidates where FileManager.default.isExecutableFile(atPath: path) {
            let executable = URL(fileURLWithPath: path).resolvingSymlinksInPath()
            if executable.path != "/usr/bin/python3" {
                return executable
            }
        }
        return nil
    }

    func convertSelectedFile() {
        guard !running, let root = projectURL, !selectedTex.isEmpty else { return }
        guard let python = findPython() else {
            isError = true
            statusText = "Python 3が見つかりません"
            logText = "独立したPython 3が見つかりません。\nApple付属の /usr/bin/python3 はApp Sandbox内ではxcrunエラーになるため使用しません。\nPython公式のmacOS用インストーラからPython 3.9以上を導入してください。\nhttps://www.python.org/downloads/macos/\n確認: /Library/Frameworks/Python.framework/Versions/Current/bin/python3 --version\nアプリは自動インストールやネットワーク通信をしません。"
            return
        }
        guard let resourceRoot = Bundle.main.resourceURL?.appendingPathComponent("converter", isDirectory: true) else {
            isError = true
            statusText = "アプリの変換器が見つかりません"
            return
        }

        let metadataScope = root.startAccessingSecurityScopedResource()
        defer { if metadataScope { root.stopAccessingSecurityScopedResource() } }
        let input = root.appendingPathComponent(selectedTex)
        let output = input.deletingPathExtension().appendingPathExtension("html")
        if FileManager.default.fileExists(atPath: output.path) {
            let alert = NSAlert()
            alert.messageText = "既存のHTMLを上書きしますか？"
            alert.informativeText = output.path
            alert.alertStyle = .warning
            alert.addButton(withTitle: "上書きして変換")
            alert.addButton(withTitle: "キャンセル")
            if alert.runModal() != .alertFirstButtonReturn { return }
        }
        let cache = root.appendingPathComponent(".blackboard-tikz-cache", isDirectory: true)
        let script = resourceRoot.appendingPathComponent("convert.py")
        let vendor = resourceRoot.appendingPathComponent("vendor", isDirectory: true)

        running = true
        isError = false
        generatedURL = nil
        statusText = "変換中"
        logText = "入力: \(input.path)\n出力: \(output.path)\nネットワーク・シェルは使用しません。\n\n"
        let format = tikzFormat
        let selectedTeXLiveURL = texLiveURL
        let helperPath = Bundle.main.executableURL?.deletingLastPathComponent()
            .appendingPathComponent("pandoc").path ?? ""
        guard FileManager.default.isExecutableFile(atPath: helperPath) else {
            running = false
            isError = true
            statusText = "アプリ内のPandocが見つかりません"
            logText += "アプリ内にPandocがありません。更新版の make-app.command で再ビルドしてください。\n"
            return
        }
        logText += "Pandoc: アプリ内蔵版を使用\n"
        logText += "TeX Live: 同梱helperとビルド時に取り込んだtexmf.cnf / lualatex.fmtを優先します。\n"
        if let resources = Bundle.main.resourceURL {
            let formatFile = resources.appendingPathComponent("texlive-formats/lualatex.fmt")
            logText += FileManager.default.fileExists(atPath: formatFile.path)
                ? "TeXフォーマット: アプリ内蔵版を検出\n"
                : "TeXフォーマット: 内蔵版なし（ビルドログを確認）\n"
        }
        if let selected = selectedTeXLiveURL {
            logText += "TeX Liveのアクセス先: " + selected.path + "\n"
        } else {
            logText += "TeXのファイル読込が拒否される場合は『TeX Liveフォルダを選択』を利用してください。\n"
        }
        let searchPath = (Bundle.main.executableURL?.deletingLastPathComponent().path ?? "")
            + ":" + fixedSearchPath.joined(separator: ":")

        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            // セキュリティスコープは変換終了まで維持する。
            let scoped = root.startAccessingSecurityScopedResource()
            defer { if scoped { root.stopAccessingSecurityScopedResource() } }
            // Keep both user-granted file scopes active while child helpers run.
            let texScoped = selectedTeXLiveURL?.startAccessingSecurityScopedResource() ?? false
            defer { if texScoped { selectedTeXLiveURL?.stopAccessingSecurityScopedResource() } }
            do {
                let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
                    .appendingPathComponent("InfiniteBlackboard", isDirectory: true)
                try FileManager.default.createDirectory(at: support, withIntermediateDirectories: true)
                // TeX/font caches and tempfile data remain inside our Sandbox container.
                let temporary = support.appendingPathComponent("tmp", isDirectory: true)
                let fontCache = support.appendingPathComponent("cache", isDirectory: true)
                let texVar = support.appendingPathComponent("texmf-var", isDirectory: true)
                let texConfig = support.appendingPathComponent("texmf-config", isDirectory: true)
                for directory in [temporary, fontCache, texVar, texConfig] {
                    try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
                }
                let helperFolder = Bundle.main.executableURL?.deletingLastPathComponent()
                let latexHelper = helperFolder?.appendingPathComponent("lualatex")
                let pdfHelper = helperFolder?.appendingPathComponent("pdftocairo")
                let dvisvgmHelper = helperFolder?.appendingPathComponent("dvisvgm")
                let quartzPDFHelper = helperFolder?.appendingPathComponent("blackboard-pdf-render")
                let bundledResources = Bundle.main.resourceURL
                let rootFile = bundledResources?.appendingPathComponent("texlive-root.txt")
                let texRoot = (rootFile.flatMap { try? String(contentsOf: $0, encoding: .utf8) } ?? "")
                    .trimmingCharacters(in: .whitespacesAndNewlines)

                let process = Process()
                process.executableURL = python
                process.currentDirectoryURL = input.deletingLastPathComponent()
                process.arguments = [script.path, input.path, "--output", output.path,
                                     "--project-root", root.path,
                                     "--tikz-cache", cache.path,
                                     "--tikz-format", format, "--tikz-engine", "lualatex"]
                var environment: [String: String] = [
                    "PATH": searchPath,
                    "BLACKBOARD_PANDOC": helperPath,
                    "HOME": support.path,
                    "TMPDIR": temporary.path + "/",
                    "XDG_CACHE_HOME": fontCache.path,
                    "TEXMFVAR": texVar.path,
                    "TEXMFCACHE": texVar.path,
                    "TEXMFCONFIG": texConfig.path,
                    "PYTHONPATH": vendor.path,
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONNOUSERSITE": "1",
                    "PYTHONSAFEPATH": "1",
                    "LANG": "C",
                    "LC_ALL": "C",
                    "PYTHONUTF8": "1"
                ]
                if let latexHelper = latexHelper,
                   FileManager.default.isExecutableFile(atPath: latexHelper.path) {
                    environment["BLACKBOARD_LATEX"] = latexHelper.path
                }
                if let pdfHelper = pdfHelper,
                   FileManager.default.isExecutableFile(atPath: pdfHelper.path) {
                    environment["BLACKBOARD_PDFTOCAIRO"] = pdfHelper.path
                }
                if let dvisvgmHelper = dvisvgmHelper,
                   FileManager.default.isExecutableFile(atPath: dvisvgmHelper.path) {
                    environment["BLACKBOARD_DVISVGM"] = dvisvgmHelper.path
                }
                if let quartzPDFHelper = quartzPDFHelper,
                   FileManager.default.isExecutableFile(atPath: quartzPDFHelper.path) {
                    environment["BLACKBOARD_PDF_RENDERER"] = quartzPDFHelper.path
                }
                if !texRoot.isEmpty {
                    environment["TEXMFROOT"] = texRoot
                    // The copied executable no longer has a useful SELFAUTOLOC.
                    // Use copied configuration/format data, NOT guessed external
                    // paths such as TEXMFROOT + "/texmf-dist/web2c".
                    if let resources = bundledResources {
                        let configurations = resources.appendingPathComponent("texlive-cnf")
                        if let entries = try? FileManager.default.contentsOfDirectory(
                            at: configurations, includingPropertiesForKeys: nil) {
                            let dirs = entries.filter {
                                FileManager.default.fileExists(atPath:
                                    $0.appendingPathComponent("texmf.cnf").path)
                            }.sorted { (Int($0.lastPathComponent) ?? 9999) <
                                       (Int($1.lastPathComponent) ?? 9999) }
                            if !dirs.isEmpty {
                                environment["TEXMFCNF"] = dirs.map(\.path).joined(separator: ":")
                            }
                        }
                        let formatFile = resources.appendingPathComponent("texlive-formats/lualatex.fmt")
                        if FileManager.default.fileExists(atPath: formatFile.path) {
                            environment["TEXFORMATS"] = formatFile.deletingLastPathComponent().path
                        }
                        let pathsFile = resources.appendingPathComponent("texlive-paths.env")
                        if let entries = try? String(contentsOf: pathsFile, encoding: .utf8) {
                            for line in entries.split(separator: "\n") {
                                let parts = line.split(separator: "=", maxSplits: 1)
                                if parts.count == 2 {
                                    let key = String(parts[0])
                                    if ["TEXMFDIST", "TEXMFSYSVAR", "TEXMFSYSCONFIG", "TEXMFLOCAL"].contains(key) {
                                        environment[key] = String(parts[1])
                                    }
                                }
                            }
                        }
                    }
                }
                // Child receives the same tightly scoped environment for TeX.
                process.environment = environment
                let pipe = Pipe()
                process.standardOutput = pipe
                process.standardError = pipe
                try process.run()
                // 出力を先に読み切る：大量ログがある場合のpipeの詰まりを防ぐ。
                let data = pipe.fileHandleForReading.readDataToEndOfFile()
                process.waitUntilExit()
                let logs = String(data: data, encoding: .utf8) ?? "（ログがUTF-8ではありません）"
                let success = process.terminationStatus == 0 && FileManager.default.fileExists(atPath: output.path)
                DispatchQueue.main.async {
                    self?.running = false
                    self?.isError = !success
                    self?.statusText = success ? "HTMLを生成しました" : "変換に失敗しました（終了値 \(process.terminationStatus)）"
                    self?.generatedURL = success ? output : nil
                    self?.logText += logs.isEmpty ? "（標準出力なし）\n" : logs
                    if !success {
                        self?.logText += "\nTikZで失敗した場合は、上記のTeX engineと画像変換の実行ログを確認してください。Sandboxは無効にしないでください。\n"
                    }
                }
            } catch {
                DispatchQueue.main.async {
                    self?.running = false
                    self?.isError = true
                    self?.statusText = "変換を開始できませんでした"
                    self?.logText += "\nエラー: \(error.localizedDescription)\n"
                }
            }
        }
    }

    func openGeneratedHTML() {
        guard let url = generatedURL else { return }
        NSWorkspace.shared.open(url)
    }
}
