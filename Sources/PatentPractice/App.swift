import SwiftUI

@main
struct PatentPracticeApp: App {
    private let launchData = Result { try loadLibrary() }
    private let invalidationCatalog = Result { try InvalidationCaseCatalog.load() }
    private let fulltextDocuments = FulltextLibrary.load()

    var body: some Scene {
        Window("美欧专利法规与判例库", id: "study") {
            switch launchData {
            case .success(let library):
                LibraryRootView(
                    library: library,
                    invalidationCatalog: invalidationCatalog,
                    fulltextDocuments: fulltextDocuments
                )
                    .frame(minWidth: 880, minHeight: 600)
            case .failure(let error):
                ContentUnavailableView(
                    "资料库无法读取", systemImage: "exclamationmark.triangle",
                    description: Text(error.localizedDescription)
                )
                .frame(minWidth: 600, minHeight: 400)
            }
        }
        .defaultSize(width: 1190, height: 810)
        .windowResizability(.contentMinSize)
    }
}

private struct ReferenceCollection: Decodable {
    let references: [Reference]
}

private func loadLibrary() throws -> LegalSearchLibrary {
    guard let url = Bundle.main.url(forResource: "References", withExtension: "json") else {
        throw CocoaError(.fileNoSuchFile)
    }
    let references = try JSONDecoder().decode(ReferenceCollection.self, from: Data(contentsOf: url)).references
    let originals = OriginalCatalogue.load()
    guard !originals.documents.isEmpty else { throw CocoaError(.fileReadCorruptFile) }
    let precedents = try PrecedentCatalog.load()
    let ptab = try PTABDecisionCatalog.load()
    return LegalSearchLibrary(catalogue: originals, references: references, precedents: precedents,
                              ptabDecisions: ptab.decisions)
}

private enum LibrarySection: String, CaseIterable, Identifiable {
    case regulations = "法规与判例"
    case invalidation = "无效与复审"
    case fulltext = "全文阅读"

    var id: Self { self }
}

private struct LibraryRootView: View {
    let library: LegalSearchLibrary
    let invalidationCatalog: Result<InvalidationCaseCatalog, Error>
    let fulltextDocuments: [FulltextDocument]
    @State private var section: LibrarySection = .regulations

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 12) {
                Text("资料库")
                    .font(.system(size: 12, weight: .medium))
                    .foregroundStyle(StudyColor.subdued)
                Picker("资料库分区", selection: $section) {
                    ForEach(LibrarySection.allCases) { item in
                        Text(item.rawValue).tag(item)
                    }
                }
                .pickerStyle(.segmented)
                .labelsHidden()
                .frame(width: 360)
                Spacer()
            }
            .padding(.horizontal, 21)
            .padding(.vertical, 10)
            .background(StudyColor.page)

            Divider()

            switch section {
            case .regulations:
                LegalWorkspace(library: library)
            case .invalidation:
                switch invalidationCatalog {
                case .success(let catalog):
                    InvalidationCasesView(catalog: catalog)
                case .failure(let error):
                    InvalidationCatalogUnavailableView(message: error.localizedDescription)
                }
            case .fulltext:
                FulltextReadingView(documents: fulltextDocuments)
            }
        }
        .background(StudyColor.page)
        .tint(StudyColor.accent)
    }
}
