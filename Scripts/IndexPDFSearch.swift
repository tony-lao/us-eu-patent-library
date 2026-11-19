import Foundation
import PDFKit

private struct Catalogue: Decodable {
    struct Document: Decodable {
        let id: String
        let fileName: String
        let pageCount: Int
        let sha256: String
    }

    let documents: [Document]
}

private struct IndexError: LocalizedError {
    let message: String

    var errorDescription: String? { message }
}

private func extractPages(_ entry: Catalogue.Document, from originals: URL) throws -> [String] {
    let url = originals.appendingPathComponent(entry.fileName)
    guard let pdf = PDFDocument(url: url), !pdf.isLocked, pdf.pageCount == entry.pageCount else {
        throw IndexError(message: "Could not read all \(entry.pageCount) PDF pages: \(entry.fileName)")
    }
    return try (0..<pdf.pageCount).map { index in
        try autoreleasepool {
            guard let page = pdf.page(at: index) else {
                throw IndexError(message: "Could not read page \(index + 1): \(entry.fileName)")
            }
            return page.string ?? ""
        }
    }
}

private func buildIndex(at originals: URL, cache: URL) throws {
    let decoder = JSONDecoder()
    let encoder = JSONEncoder()
    let catalogue = try decoder.decode(Catalogue.self, from: Data(contentsOf: originals.appendingPathComponent("Index.json")))
    try FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)

    var index: [String: [String]] = [:]
    for document in catalogue.documents {
        let cachedURL = cache.appendingPathComponent(document.sha256 + ".json")
        if let cachedData = try? Data(contentsOf: cachedURL),
           let pages = try? decoder.decode([String].self, from: cachedData),
           pages.count == document.pageCount {
            index[document.id] = pages
        } else {
            let pages = try extractPages(document, from: originals)
            if !pages.contains(where: { !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }) {
                FileHandle.standardError.write(Data("PDF has no searchable text layer: \(document.fileName)\n".utf8))
            }
            try encoder.encode(pages).write(to: cachedURL, options: .atomic)
            index[document.id] = pages
        }
    }

    encoder.outputFormatting = .sortedKeys
    try encoder.encode(index).write(to: originals.appendingPathComponent("Search.json"), options: .atomic)
}

do {
    guard CommandLine.arguments.count == 3 else {
        throw IndexError(message: "Usage: index-pdf-search <bundled Originals directory> <page cache directory>")
    }
    try buildIndex(at: URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true),
                   cache: URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true))
} catch {
    FileHandle.standardError.write(Data("PDF search index: \(error.localizedDescription)\n".utf8))
    exit(EXIT_FAILURE)
}
