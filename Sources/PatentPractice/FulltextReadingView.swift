import SwiftUI

struct FulltextReadingView: View {
    let documents: [FulltextDocument]
    @State private var selectedID: String?
    @State private var query = ""

    private var filtered: [FulltextDocument] {
        let needle = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !needle.isEmpty else { return documents }
        return documents.filter {
            $0.title.localizedCaseInsensitiveContains(needle) || $0.id.localizedCaseInsensitiveContains(needle)
        }
    }

    private var selected: FulltextDocument? {
        filtered.first { $0.id == selectedID } ?? filtered.first
    }

    var body: some View {
        HSplitView {
            VStack(spacing: 0) {
                SearchBox(title: "搜索法规、指南或案件全文", text: $query)
                    .padding(12)
                List(filtered, selection: $selectedID) { document in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(document.title)
                            .font(.system(size: 13, weight: .semibold))
                        Text("\(document.pages) 页 · \(document.method)")
                            .font(.system(size: 11))
                            .foregroundStyle(StudyColor.subdued)
                    }
                    .tag(document.id)
                }
            }
            .frame(minWidth: 260, idealWidth: 320)

            if let selected {
                ScrollView {
                    VStack(alignment: .leading, spacing: 12) {
                        Text(selected.title)
                            .font(.system(size: 22, weight: .semibold, design: .serif))
                        Text(selected.source)
                            .font(.system(size: 12))
                            .foregroundStyle(StudyColor.subdued)
                            .textSelection(.enabled)
                        if selected.method != "pdftotext" {
                            Text("OCR识别，以原文为准")
                                .font(.system(size: 12, weight: .semibold))
                                .foregroundStyle(StudyColor.accent)
                        }
                        Text(FulltextLibrary.text(for: selected))
                            .font(.system(size: 13))
                            .textSelection(.enabled)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .padding(20)
                }
                .background(StudyColor.paper)
            } else {
                ContentUnavailableView("暂无全文", systemImage: "doc.text")
            }
        }
        .background(StudyColor.page)
        .onAppear {
            if selectedID == nil { selectedID = documents.first?.id }
        }
    }
}
