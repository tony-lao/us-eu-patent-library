import Foundation

struct PTABDecisionLink: Decodable, Identifiable {
    let url: URL
    let label: String

    var id: String { url.absoluteString }
}

struct PTABDecision: Decodable, Identifiable {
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
        if archived {
            if designations.contains("former-precedential") { return "已撤销指定（原先例）" }
            if designations.contains("former-informative") { return "已撤销指定（原指导性裁决）" }
            return "已撤销指定"
        }
        if designations.contains("precedential") && designations.contains("informative") {
            // A dual listing alone does not establish a limited precedential scope.
            return note?.contains("先例范围") == true ? "部分具有先例效力 · 指导性裁决" : "先例与指导性目录均收录"
        }
        if designations.contains("precedential") { return "具有先例效力" }
        if designations.contains("informative") { return "指导性裁决" }
        return "PTAB 裁决"
    }
}

struct PTABDecisionCatalog: Decodable {
    let decisions: [PTABDecision]
    private let sources: [PTABDecisionLink]

    static func load() throws -> Self {
        guard let url = Bundle.main.url(forResource: "PTABDecisions", withExtension: "json") else {
            throw CocoaError(.fileNoSuchFile)
        }
        let catalog = try JSONDecoder().decode(Self.self, from: Data(contentsOf: url))
        let ids = Set(catalog.decisions.map(\.id))
        guard ids.count == catalog.decisions.count,
              catalog.sources.allSatisfy({ isOfficial($0.url) }),
              catalog.decisions.allSatisfy({ decision in
                  (!decision.links.isEmpty || (decision.archived && !decision.sourceUrls.isEmpty))
                  && decision.links.allSatisfy { isOfficial($0.url) }
                  && decision.sourceUrls.allSatisfy(isOfficial)
              }) else {
            throw CocoaError(.fileReadCorruptFile)
        }
        return catalog
    }

    private static func isOfficial(_ url: URL) -> Bool {
        guard url.scheme?.lowercased() == "https", let host = url.host?.lowercased() else { return false }
        return host == "uspto.gov" || host.hasSuffix(".uspto.gov")
    }
}
