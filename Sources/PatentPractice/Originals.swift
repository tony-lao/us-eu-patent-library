import AppKit
import PDFKit
import SwiftUI

struct OriginalAnchor: Decodable, Equatable {
    let documentID: String
    let page: Int
    let marker: String?
}

struct OriginalDocument: Decodable, Identifiable {
    let id: String
    let fileName: String
    let title: String
    let issuer: String
    let edition: String
    let pageCount: Int
    let publisherURLs: [URL]

    var localURL: URL? {
        Bundle.main.url(forResource: fileName, withExtension: nil, subdirectory: "Originals")
    }
}

struct OriginalCatalogue: Decodable {
    let documents: [OriginalDocument]
    let anchors: [String: OriginalAnchor]

    static func load() -> Self {
        guard let url = Bundle.main.url(forResource: "Index", withExtension: "json", subdirectory: "Originals"),
              let data = try? Data(contentsOf: url),
              let index = try? JSONDecoder().decode(Self.self, from: data) else {
            return Self(documents: [], anchors: [:])
        }
        return index
    }

    func document(for reference: Reference) -> OriginalDocument? {
        guard let anchor = anchors[reference.id] else { return nil }
        return documents.first { $0.id == anchor.documentID }
    }
}

struct OriginalReadingView: View {
    let document: OriginalDocument
    let anchor: OriginalAnchor?
    var reference: Reference? = nil
    var navigationRevision = 0

    var body: some View {
        OriginalPDFReader(document: document, anchor: anchor, reference: reference, navigationRevision: navigationRevision)
            .id(document.id)
    }
}

private struct OriginalPDFReader: View {
    let document: OriginalDocument
    let anchor: OriginalAnchor?
    let reference: Reference?
    let navigationRevision: Int
    @State private var page: Int
    @State private var failed = false
    @State private var command: PDFCommand?

    init(document: OriginalDocument, anchor: OriginalAnchor?, reference: Reference?, navigationRevision: Int) {
        self.document = document
        self.anchor = anchor
        self.reference = reference
        self.navigationRevision = navigationRevision
        _page = State(initialValue: anchor?.page ?? 1)
    }

    var body: some View {
        if let url = document.localURL, !failed {
            VStack(spacing: 0) {
                tools(url: url)
                Divider()
                BundledPDFView(url: url, anchor: anchor, navigationRevision: navigationRevision,
                               command: command) { updatedPage in
                    page = updatedPage
                } onFailure: {
                    failed = true
                }
                .accessibilityLabel("原文 PDF，\(document.title)")
                if let reference {
                    Divider()
                    HStack(alignment: .firstTextBaseline, spacing: 10) {
                        Text("阅读提示").font(.system(size: 12, weight: .semibold))
                            .foregroundStyle(StudyColor.accent).fixedSize()
                        Text(reference.reading).font(.system(size: 13))
                            .foregroundStyle(StudyColor.ink).textSelection(.enabled)
                        Spacer(minLength: 0)
                    }
                    .padding(.horizontal, 19)
                    .padding(.vertical, 12)
                    .background(StudyColor.card)
                }
            }
        } else {
            VStack(spacing: 16) {
                ContentUnavailableView("本地原文档无法打开", systemImage: "doc.text.magnifyingglass")
                if let url = reference?.url ?? document.publisherURLs.first {
                    Link("打开对应官方来源", destination: url)
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private func tools(url: URL) -> some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 12) {
                source
                Spacer(minLength: 12)
                navigation(url: url)
            }
            VStack(alignment: .leading, spacing: 9) {
                source
                navigation(url: url)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 18)
        .padding(.vertical, 11)
        .background(StudyColor.card)
    }

    private var source: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(reference?.locator ?? document.issuer)
                .font(.system(size: 13, weight: .semibold))
                .foregroundStyle(StudyColor.ink)
            Text(document.edition)
                .font(.system(size: 11))
                .foregroundStyle(StudyColor.subdued)
        }
        .lineLimit(1)
        .help("\(document.issuer) · \(document.edition)")
    }

    private func navigation(url: URL) -> some View {
        HStack(spacing: 10) {
            Button { command = PDFCommand(.previous) } label: { Image(systemName: "chevron.left") }
                .disabled(page <= 1)
                .accessibilityLabel("上一页").help("上一页")
            Text("\(page) / \(document.pageCount)").monospacedDigit()
                .accessibilityLabel("第 \(page) 页，共 \(document.pageCount) 页")
            Button { command = PDFCommand(.next) } label: { Image(systemName: "chevron.right") }
                .disabled(page >= document.pageCount)
                .accessibilityLabel("下一页").help("下一页")
            Divider().frame(height: 18)
            Button { command = PDFCommand(.zoomOut) } label: { Image(systemName: "minus.magnifyingglass") }
                .accessibilityLabel("缩小").help("缩小")
            Button { command = PDFCommand(.zoomIn) } label: { Image(systemName: "plus.magnifyingglass") }
                .accessibilityLabel("放大").help("放大")
            if anchor != nil {
                Button { command = PDFCommand(.anchor) } label: { Image(systemName: "scope") }
                    .accessibilityLabel("回到命中位置").help("回到命中位置")
            }
            Button { NSWorkspace.shared.open(url) } label: { Image(systemName: "arrow.up.right.square") }
                .accessibilityLabel("在预览中打开")
                .help("用 macOS「预览」打开这份本地原文档")
        }
        .buttonStyle(.borderless)
        .font(.system(size: 12))
        .foregroundStyle(StudyColor.accent)
        .fixedSize()
    }
}

private struct PDFCommand {
    enum Action { case previous, next, anchor, zoomOut, zoomIn }
    let id = UUID()
    let action: Action

    init(_ action: Action) { self.action = action }
}

private struct BundledPDFView: NSViewRepresentable {
    let url: URL
    let anchor: OriginalAnchor?
    let navigationRevision: Int
    let command: PDFCommand?
    let onPage: (Int) -> Void
    let onFailure: () -> Void

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeNSView(context: Context) -> PDFView {
        let view = PDFView()
        let coordinator = context.coordinator
        view.displayMode = .singlePage
        view.displayDirection = .vertical
        view.autoScales = true
        coordinator.onPage = onPage
        coordinator.anchor = anchor
        coordinator.navigationRevision = navigationRevision
        guard let pdf = PDFDocument(url: url), !pdf.isLocked, pdf.pageCount > 0 else {
            DispatchQueue.main.async { [weak coordinator] in
                if coordinator?.isActive == true { onFailure() }
            }
            return view
        }
        view.document = pdf
        coordinator.observe(view)
        navigate(.anchor, in: view, coordinator: coordinator)
        return view
    }

    func updateNSView(_ view: PDFView, context: Context) {
        let coordinator = context.coordinator
        coordinator.onPage = onPage
        if coordinator.anchor != anchor || coordinator.navigationRevision != navigationRevision {
            coordinator.anchor = anchor
            coordinator.navigationRevision = navigationRevision
            coordinator.lastCommand = command?.id
            navigate(.anchor, in: view, coordinator: coordinator)
            return
        }
        guard let command, command.id != coordinator.lastCommand else { return }
        coordinator.lastCommand = command.id
        navigate(command.action, in: view, coordinator: coordinator)
    }

    private func navigate(_ action: PDFCommand.Action, in view: PDFView, coordinator: Coordinator) {
        DispatchQueue.main.async { [weak view, weak coordinator] in
            guard let view, let coordinator, coordinator.isActive,
                  coordinator.anchor == anchor, coordinator.navigationRevision == navigationRevision else { return }
            switch action {
            case .previous: view.goToPreviousPage(nil)
            case .next: view.goToNextPage(nil)
            case .anchor: jump(in: view)
            case .zoomOut: view.zoomOut(nil)
            case .zoomIn: view.zoomIn(nil)
            }
            coordinator.reportPage(in: view)
        }
    }

    static func dismantleNSView(_ view: PDFView, coordinator: Coordinator) {
        coordinator.isActive = false
        coordinator.stopObserving()
    }

    private func jump(in view: PDFView) {
        guard let document = view.document,
              let page = document.page(at: max(1, min(anchor?.page ?? 1, document.pageCount)) - 1) else { return }
        view.highlightedSelections = nil
        view.clearSelection()
        view.go(to: page)
        if let marker = anchor?.marker, let selection = selection(marker, on: page) {
            selection.color = NSColor.systemYellow.withAlphaComponent(0.38)
            view.highlightedSelections = [selection]
            let bounds = selection.bounds(for: page)
            if !bounds.isEmpty {
                let rect = bounds.insetBy(dx: -12, dy: -24).intersection(page.bounds(for: view.displayBox))
                if !rect.isEmpty { view.go(to: rect, on: page) }
            }
        }
    }

    private func selection(_ marker: String, on page: PDFPage) -> PDFSelection? {
        guard !marker.isEmpty, let text = page.string else { return nil }
        if let range = text.range(of: marker, options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive]),
           let selection = page.selection(for: NSRange(range, in: text)) {
            return selection
        }
        let words = marker.components(separatedBy: CharacterSet.alphanumerics.inverted)
            .filter { !$0.isEmpty }
            .map { NSRegularExpression.escapedPattern(for: $0) }
        guard !words.isEmpty,
              let regex = try? NSRegularExpression(
                pattern: "(?<![\\p{L}\\p{N}])" + words.joined(separator: "[^\\p{L}\\p{N}]*") + "(?![\\p{L}\\p{N}])",
                options: .caseInsensitive
              ),
              let match = regex.firstMatch(in: text, range: NSRange(text.startIndex..., in: text)) else { return nil }
        return page.selection(for: match.range)
    }

    final class Coordinator {
        var anchor: OriginalAnchor?
        var navigationRevision = 0
        var isActive = true
        var lastCommand: UUID?
        var onPage: ((Int) -> Void)?
        private var observer: NSObjectProtocol?

        func observe(_ view: PDFView) {
            observer = NotificationCenter.default.addObserver(forName: .PDFViewPageChanged, object: view, queue: .main) { [weak self, weak view] _ in
                if let view { self?.reportPage(in: view) }
            }
        }

        func stopObserving() {
            if let observer { NotificationCenter.default.removeObserver(observer) }
            observer = nil
        }

        func reportPage(in view: PDFView) {
            guard let page = view.currentPage, let number = view.document?.index(for: page), number != NSNotFound else { return }
            onPage?(number + 1)
        }
    }
}
