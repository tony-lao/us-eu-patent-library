import SwiftUI

struct PDFSearchLibrary {
    let index = PDFSearchIndex()
    let documents: [OriginalDocument]
    let references: [PDFSearchReference]
    private let regions: [String: Set<String>]

    init(catalogue: OriginalCatalogue, references: [Reference]) {
        documents = catalogue.documents
        var regions: [String: Set<String>] = [:]
        let anchoredReferences = references.compactMap { reference -> PDFSearchReference? in
            guard let anchor = catalogue.anchors[reference.id] else { return nil }
            regions[anchor.documentID, default: []].insert(reference.region)
            return PDFSearchReference(documentID: anchor.documentID, page: anchor.page,
                                      title: reference.title, locator: reference.locator,
                                      excerpt: reference.excerpt, reading: reference.reading)
        }
        self.regions = regions
        self.references = anchoredReferences + documents.map { document in
            PDFSearchReference(documentID: document.id, page: 1, title: document.title,
                               locator: document.fileName, excerpt: "",
                               reading: "\(document.issuer) \(document.edition)", isDocumentMetadata: true)
        }
    }

    func documents(in region: String?) -> [OriginalDocument] {
        guard let region else { return documents }
        return documents.filter { document in
            regions[document.id]?.contains(region) ?? (document.issuer == "EPO" && region == "欧洲")
        }
    }
}

struct PDFSearchResults: View {
    let library: PDFSearchLibrary
    let query: String
    var region: String? = nil
    let open: (OriginalDocument, OriginalAnchor?) -> Void

    var body: some View {
        ResultsList(library: library, query: query, documents: library.documents(in: region), open: open)
            .id(SearchKey(query: query, region: region))
    }

    private struct SearchKey: Hashable {
        let query: String
        let region: String?
    }
}

private struct ResultsList: View {
    let library: PDFSearchLibrary
    let query: String
    let documents: [OriginalDocument]
    let open: (OriginalDocument, OriginalAnchor?) -> Void
    @State private var response: PDFSearchResponse?
    @State private var failed = false
    @State private var limit = 20

    var body: some View {
        Group {
            if failed {
                message("PDF 搜索索引无法读取", icon: "exclamationmark.triangle",
                        suggestion: "仍可从资料库打开原文档。")
            } else if let response {
                if response.hits.isEmpty {
                    message("没有匹配的 PDF 页面", icon: "magnifyingglass",
                            suggestion: "试试更短的关键词、对应的英文术语或法条编号。")
                } else {
                    matches(response)
                }
            } else {
                HStack(spacing: 10) {
                    ProgressView().controlSize(.small)
                    Text("正在搜索 PDF 正文…")
                }
                .font(.system(size: 13))
                .foregroundStyle(StudyColor.subdued)
                .padding(14)
                .frame(maxWidth: .infinity, alignment: .leading)
                .studyCard(radius: 10)
            }
        }
        .task(id: limit) {
            let requestedLimit = limit
            do {
                if response == nil { try await Task.sleep(for: .milliseconds(180)) }
                let matches = try await library.index.search(query, documentIDs: Set(documents.map(\.id)),
                                                             references: library.references, limit: requestedLimit)
                try Task.checkCancellation()
                response = matches
            } catch is CancellationError {
                return
            } catch {
                if !Task.isCancelled { failed = true }
            }
        }
    }

    private func matches(_ response: PDFSearchResponse) -> some View {
        let documentsByID = Dictionary(uniqueKeysWithValues: documents.map { ($0.id, $0) })
        return VStack(alignment: .leading, spacing: 10) {
            Text("\(response.total) 个 PDF 命中页")
                .font(.system(size: 13, weight: .semibold))
                .foregroundStyle(StudyColor.ink)
                .accessibilityAddTraits(.isHeader)
                .monospacedDigit()

            LazyVStack(spacing: 8) {
                ForEach(response.hits) { hit in
                    if let document = documentsByID[hit.documentID] {
                        resultRow(hit, document: document)
                    }
                }
            }

            if response.hits.count < response.total {
                Button {
                    limit += 20
                } label: {
                    Label("显示更多匹配", systemImage: "chevron.down")
                }
                .disabled(limit > response.hits.count)
                .controlSize(.large)
                .padding(.top, 4)
            }
        }
    }

    private func resultRow(_ hit: PDFSearchHit, document: OriginalDocument) -> some View {
        Button {
            open(document, OriginalAnchor(documentID: hit.documentID, page: hit.page, marker: hit.marker))
        } label: {
            HStack(alignment: .top, spacing: 12) {
                Image(systemName: "doc.text.magnifyingglass")
                    .font(.system(size: 16, weight: .medium))
                    .foregroundStyle(StudyColor.accent)
                    .frame(width: 24)
                    .accessibilityHidden(true)

                VStack(alignment: .leading, spacing: 6) {
                    HStack(alignment: .firstTextBaseline, spacing: 9) {
                        Text(document.title)
                            .font(.system(size: 14, weight: .semibold))
                            .foregroundStyle(StudyColor.ink)
                            .lineLimit(2)
                        Spacer(minLength: 0)
                        Pill(text: "PDF 第 \(hit.page) 页")
                    }
                    if let matchLabel = hit.matchLabel {
                        Text(matchLabel)
                            .font(.system(size: 11, weight: .medium))
                            .foregroundStyle(StudyColor.accent)
                            .lineLimit(1)
                    }
                    if !hit.snippet.isEmpty {
                        Text(hit.snippet)
                            .font(.system(size: 12))
                            .foregroundStyle(StudyColor.subdued)
                            .lineLimit(3)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)

                Image(systemName: "chevron.right")
                    .font(.system(size: 10, weight: .semibold))
                    .foregroundStyle(StudyColor.subdued)
                    .padding(.top, 5)
                    .accessibilityHidden(true)
            }
            .multilineTextAlignment(.leading)
            .padding(12)
            .contentShape(Rectangle())
            .studyCard(radius: 10)
        }
        .buttonStyle(PressStyle())
        .accessibilityHint("在阅读器中打开此页")
    }

    private func message(_ title: String, icon: String, suggestion: String) -> some View {
        ContentUnavailableView(title, systemImage: icon, description: Text(suggestion))
            .frame(maxWidth: .infinity)
            .padding(.vertical, 16)
            .studyCard()
    }
}
