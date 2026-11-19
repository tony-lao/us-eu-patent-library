import SwiftUI

@main
struct PatentPracticeApp: App {
    private let launchData = Result { try loadLibrary() }

    var body: some Scene {
        Window("美欧专利法规与判例库", id: "study") {
            switch launchData {
            case .success(let library):
                LegalWorkspace(library: library)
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
