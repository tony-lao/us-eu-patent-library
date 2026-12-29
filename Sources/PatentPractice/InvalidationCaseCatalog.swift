import Foundation

enum InvalidationJurisdiction: String, CaseIterable, Identifiable, Hashable {
    case china = "CN"
    case unitedStates = "US"
    case epo = "EU"
    case upc = "UPC"

    var id: Self { self }

    var titleZH: String {
        switch self {
        case .china: "中国"
        case .unitedStates: "美国"
        case .epo: "欧洲专利局"
        case .upc: "统一专利法院"
        }
    }
}

enum InvalidationSourceKind: String, CaseIterable, Identifiable, Hashable {
    case curated
    case catalog

    var id: Self { self }

    var titleZH: String {
        switch self {
        case .curated: "精选案件"
        case .catalog: "目录记录"
        }
    }
}

struct InvalidationTopic: Decodable, Identifiable, Hashable {
    let id: String
    let titleZh: String
    let titleEn: String
    let aliasesZh: [String]
    let descriptionZh: String
}

struct InvalidationCase: Decodable, Identifiable, Hashable {
    let id: String
    let jurisdiction: String
    let authority: String
    let procedure: String
    let caseNumber: String
    let titleZh: String
    let titleOrig: String
    let decisionDate: String
    let status: String
    let topics: [String]
    let legalBasis: [String]
    let summaryZh: String
    let headnoteOrig: String
    let officialUrl: URL
    let verifiedOn: String
    let relatedIds: [String]
    let authorityKind: String?
    let authorityId: String?
    let procedureId: String?
    let documentType: String?
    let taxonomyPath: [String]?
    let effectLevel: String?
    let outcome: String?
    let patentType: String?
    let collectionMethod: String?
    let year: String?
    let ipcField: String?

    var jurisdictionLabel: String {
        InvalidationJurisdiction(rawValue: jurisdiction)?.titleZH ?? jurisdiction
    }
}

private struct TopicFile: Decodable {
    let topics: [InvalidationTopic]
}

private struct CuratedCaseFile: Decodable {
    let cases: [InvalidationCase]
}

struct InvalidationCaseCatalog {
    let topics: [InvalidationTopic]
    let topicsByID: [String: InvalidationTopic]
    let records: [InvalidationCase]
    let curatedIDs: Set<String>
    let searchIndex: [String: String]

    var curatedCount: Int { curatedIDs.count }
    var catalogCount: Int { records.count - curatedIDs.intersection(Set(records.map(\.id))).count }

    static func load() throws -> Self {
        let topics = try loadTopics()
        let curatedIDs = try loadCuratedIDs()
        let records = try loadMergedRecords()
        guard !records.isEmpty else { throw CocoaError(.fileReadCorruptFile) }

        let ids = Set(records.map(\.id))
        guard ids.count == records.count else { throw CocoaError(.fileReadCorruptFile) }
        guard curatedIDs.isSubset(of: ids) else { throw CocoaError(.fileReadCorruptFile) }

        let topicsByID = Dictionary(uniqueKeysWithValues: topics.map { ($0.id, $0) })
        var searchIndex: [String: String] = [:]
        searchIndex.reserveCapacity(records.count)
        for record in records {
            let topicTitles = record.topics.compactMap { topicsByID[$0]?.titleZh }
            let aliases = record.topics.flatMap { topicsByID[$0]?.aliasesZh ?? [] }
            searchIndex[record.id] = ([
                record.id, record.jurisdiction, record.jurisdictionLabel, record.authority,
                record.procedure, record.caseNumber, record.titleZh, record.titleOrig,
                record.decisionDate, record.status, record.summaryZh, record.headnoteOrig,
                record.officialUrl.absoluteString, record.verifiedOn
            ] + record.topics + topicTitles + aliases + record.legalBasis + record.relatedIds)
            .joined(separator: "\n")
            .localizedLowercase
        }

        return Self(
            topics: topics,
            topicsByID: topicsByID,
            records: records,
            curatedIDs: curatedIDs,
            searchIndex: searchIndex
        )
    }

    func sourceKind(for record: InvalidationCase) -> InvalidationSourceKind {
        curatedIDs.contains(record.id) ? .curated : .catalog
    }

    func topicTitle(_ id: String) -> String {
        topicsByID[id]?.titleZh ?? id
    }

    func record(id: String) -> InvalidationCase? {
        records.first { $0.id == id }
    }

    func filtered(
        query: String,
        jurisdiction: InvalidationJurisdiction?,
        source: InvalidationSourceKind?,
        topic: String?,
        pathPrefix: [String] = [],
        effectLevel: String? = nil,
        outcome: String? = nil,
        patentType: String? = nil,
        year: String? = nil
    ) -> [InvalidationCase] {
        let needle = query.trimmingCharacters(in: .whitespacesAndNewlines).localizedLowercase
        return records.filter { record in
            if let jurisdiction, record.jurisdiction != jurisdiction.rawValue { return false }
            if let source, sourceKind(for: record) != source { return false }
            if let topic, !record.topics.contains(topic) { return false }
            if let effectLevel, record.effectLevel != effectLevel { return false }
            if let outcome, record.outcome != outcome { return false }
            if let patentType, record.patentType != patentType { return false }
            if let year, record.year != year { return false }
            if !pathPrefix.isEmpty {
                let path = record.taxonomyPath ?? [record.jurisdiction]
                if path.count < pathPrefix.count || Array(path.prefix(pathPrefix.count)) != pathPrefix {
                    return false
                }
            }
            guard !needle.isEmpty else { return true }
            return searchIndex[record.id]?.contains(needle) == true
        }
        .sorted { left, right in
            if left.decisionDate != right.decisionDate { return left.decisionDate > right.decisionDate }
            return left.id < right.id
        }
    }

    private static func loadTopics() throws -> [InvalidationTopic] {
        let url = try resourceURL(name: "topics", extension: "json")
        return try JSONDecoder().decode(TopicFile.self, from: Data(contentsOf: url)).topics
    }

    private static func loadCuratedIDs() throws -> Set<String> {
        var ids: Set<String> = []
        for name in ["cn", "us", "eu"] {
            let url = try resourceURL(name: name, extension: "json")
            let file = try JSONDecoder().decode(CuratedCaseFile.self, from: Data(contentsOf: url))
            for record in file.cases {
                ids.insert(record.id)
            }
        }
        return ids
    }

    private static func loadMergedRecords() throws -> [InvalidationCase] {
        let url = try resourceURL(name: "all_cases_merged", extension: "jsonl")
        let text = try String(contentsOf: url, encoding: .utf8)
        let decoder = JSONDecoder()
        var records: [InvalidationCase] = []
        records.reserveCapacity(3600)
        for (offset, line) in text.split(whereSeparator: \.isNewline).enumerated() {
            let trimmed = line.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty else { continue }
            do {
                records.append(try decoder.decode(InvalidationCase.self, from: Data(trimmed.utf8)))
            } catch {
                throw NSError(
                    domain: "InvalidationCaseCatalog",
                    code: 1,
                    userInfo: [NSLocalizedDescriptionKey: "合并案件第 \(offset + 1) 行无法解析。"]
                )
            }
        }
        return records
    }

    private static func resourceURL(name: String, extension ext: String) throws -> URL {
        if let url = Bundle.main.url(forResource: name, withExtension: ext, subdirectory: "InvalidationData") {
            return url
        }
        if let url = Bundle.main.url(forResource: name, withExtension: ext, subdirectory: "Fulltext") {
            return url
        }
        if let url = Bundle.main.url(forResource: name, withExtension: ext) {
            return url
        }
        throw CocoaError(.fileNoSuchFile)
    }
}
