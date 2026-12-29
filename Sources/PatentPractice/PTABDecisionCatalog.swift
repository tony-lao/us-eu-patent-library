import Foundation

struct PTABDecisionLink: Decodable, Identifiable {
    let url: URL
    let label: String

    var id: String { url.absoluteString }
}

struct PTABDecision: Identifiable {
    let id: String
    let title: String
    let caseNumbers: [String]
    let paper: Int?
    let decisionDate: String?
    let designations: [String]
    let archived: Bool
    let topics: [String]
    let links: [PTABDecisionLink]
    let sourceUrls: [URL]
    let note: String?

    var issueTopics: [String] {
        let usefulTopics = topics.filter {
            $0 != "Recently designated decisions" && !$0.hasPrefix("Archive (")
        }
        let specificTopics = usefulTopics.filter { !$0.hasPrefix("Issues specific to ") }
        return specificTopics.isEmpty ? usefulTopics : specificTopics
    }

    var statusLabel: String {
        if archived || designations.contains(where: { $0.hasPrefix("former-") }) {
            if designations.contains("former-precedential") { return "已撤销指定（原先例）" }
            if designations.contains("former-informative") { return "已撤销指定（原指导性裁决）" }
            return "已撤销指定"
        }
        if designations.contains("precedential") && designations.contains("informative") {
            return note?.contains("先例范围") == true ? "部分具有先例效力 · 指导性裁决" : "先例与指导性目录均收录"
        }
        if designations.contains("precedential") { return "具有先例效力" }
        if designations.contains("informative") { return "指导性裁决" }
        return "PTAB 裁决"
    }
}

private struct PTABCatalogFile: Decodable {
    let verifiedOn: String?
    let records: [PTABCatalogRecord]
}

private struct PTABCatalogRecord: Decodable {
    let id: String
    let titleZh: String?
    let titleOrig: String?
    let caseNumber: String?
    let paper: Int?
    let decisionDate: String?
    let designations: [String]?
    let archived: Bool?
    let topics: [String]?
    let officialUrl: String?
    let status: String?
}

struct PTABDecisionCatalog {
    let decisions: [PTABDecision]

    static func load() throws -> Self {
        guard let url = Bundle.main.url(forResource: "PTABDecisions", withExtension: "json") else {
            throw CocoaError(.fileNoSuchFile)
        }
        let catalog = try JSONDecoder().decode(PTABCatalogFile.self, from: Data(contentsOf: url))
        let decisions = try catalog.records.map { record -> PTABDecision in
            guard let official = record.officialUrl, let link = URL(string: official), isOfficial(link) else {
                throw CocoaError(.fileReadCorruptFile)
            }
            let title = record.titleOrig ?? record.titleZh ?? record.id
            let numbers = (record.caseNumber ?? "").split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
            return PTABDecision(
                id: record.id,
                title: title,
                caseNumbers: numbers.isEmpty ? [record.id] : numbers,
                paper: record.paper,
                decisionDate: record.decisionDate,
                designations: record.designations ?? [],
                archived: record.archived ?? false,
                topics: record.topics ?? [],
                links: [PTABDecisionLink(url: link, label: "USPTO 官方文本")],
                sourceUrls: [link],
                note: record.status
            )
        }
        let ids = Set(decisions.map(\.id))
        guard ids.count == decisions.count else {
            throw CocoaError(.fileReadCorruptFile)
        }
        return PTABDecisionCatalog(decisions: decisions)
    }

    private static func isOfficial(_ url: URL) -> Bool {
        guard url.scheme?.lowercased() == "https", let host = url.host?.lowercased() else { return false }
        return host == "uspto.gov" || host.hasSuffix(".uspto.gov")
    }
}
