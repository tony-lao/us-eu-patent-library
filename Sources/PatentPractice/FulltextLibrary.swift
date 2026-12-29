import Foundation

struct FulltextPart: Decodable, Hashable {
    let file: String
    let size: Int
    let sha256: String
}

struct FulltextDocument: Decodable, Identifiable, Hashable {
    let id: String
    let title: String
    let kind: String
    let source: String
    let pages: Int
    let method: String
    let parts: [FulltextPart]
}

struct FulltextManifest: Decodable {
    let documents: [FulltextDocument]
}

enum FulltextLibrary {
    static func load() -> [FulltextDocument] {
        guard let url = Bundle.main.url(forResource: "manifest", withExtension: "json", subdirectory: "Fulltext"),
              let data = try? Data(contentsOf: url),
              let manifest = try? JSONDecoder().decode(FulltextManifest.self, from: data) else {
            return []
        }
        return manifest.documents
    }

    static func text(for document: FulltextDocument) -> String {
        document.parts.compactMap { part in
            let name = (part.file as NSString).deletingPathExtension
            let ext = (part.file as NSString).pathExtension
            guard let url = Bundle.main.url(forResource: name, withExtension: ext, subdirectory: "Fulltext"),
                  let text = try? String(contentsOf: url, encoding: .utf8) else {
                return nil
            }
            return text
        }
        .joined(separator: "\n\n")
    }
}
