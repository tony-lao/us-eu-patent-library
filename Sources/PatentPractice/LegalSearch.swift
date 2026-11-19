import Foundation

enum LegalRegion: String, CaseIterable, Identifiable {
    case unitedStates = "美国"
    case europe = "欧洲"
    case international = "国际"

    var id: Self { self }
}

enum LegalMaterialKind: String, CaseIterable, Identifiable {
    case law = "法规"
    case caseDecision = "案例"
    case guidance = "指南"

    var id: Self { self }

    fileprivate init(reference: Reference) {
        switch reference.kind {
        case "公开裁判", "公开案卷": self = .caseDecision
        case "审查手册", "官方指南": self = .guidance
        default: self = .law
        }
    }
}

struct LegalSearchResult: Identifiable {
    let id: String
    let kind: LegalMaterialKind
    let region: LegalRegion
    let title: String
    let subtitle: String
    let citation: String
    let snippet: String
    let summary: String?
    let officialURL: URL?
    let document: OriginalDocument?
    let anchor: OriginalAnchor?
    fileprivate(set) var relations: [LegalSearchRelation]
    var onlineLinks: [PTABDecisionLink] = []
    var opensCatalogueOnly = false

    var onlineActionTitle: String {
        opensCatalogueOnly ? "在浏览器中查看官方目录" : "在浏览器中打开官方原文"
    }

    fileprivate var pageID: String? {
        anchor.map { "\($0.documentID):\($0.page)" }
    }
}

struct LegalSearchRelation: Identifiable {
    let resultID: String
    let title: String
    let label: String

    var id: String { resultID }
}

struct LegalSearchResponse {
    let results: [LegalSearchResult]
    let total: Int
}

struct LegalSearchLibrary {
    private let index: PDFSearchIndex
    private let entries: [LegalSearchEntry]
    private let byID: [String: LegalSearchResult]
    private let documents: [String: LegalSearchResult]
    private let casesByDocument: [String: LegalSearchResult]

    init(catalogue: OriginalCatalogue, references: [Reference], precedents: PrecedentCatalog,
         ptabDecisions: [PTABDecision] = [], index: PDFSearchIndex = PDFSearchIndex()) {
        self.index = index
        let originals = Dictionary(uniqueKeysWithValues: catalogue.documents.map { ($0.id, $0) })
        let catalogCases = Dictionary(uniqueKeysWithValues: precedents.cases.map { ($0.id, $0) })
        let referenceEntries = references.compactMap { reference -> LegalSearchEntry? in
            guard let region = LegalRegion(rawValue: reference.region) else { return nil }
            let kind = reference.id == "wiposcope" ? .guidance : LegalMaterialKind(reference: reference)
            let supplement = LegalSearchSources.supplements[reference.id]
            let anchor = supplement?.anchor ?? catalogue.anchors[reference.id]
            let document = anchor.flatMap { originals[$0.documentID] }
            let precedent = reference.id == "g124" ? catalogCases["epo-g1-24"] : nil
            let title = supplement?.title ?? (kind == .caseDecision ? document?.title : nil) ?? reference.title
            let citation = kind == .caseDecision ? reference.locator : "\(reference.title) \(reference.locator)"
            let subtitle = [document?.issuer, document?.edition ?? precedent?.date].compactMap { $0 }
            let result = LegalSearchResult(
                id: reference.id, kind: kind, region: region, title: title,
                subtitle: subtitle.isEmpty ? reference.kind : subtitle.joined(separator: " · "),
                citation: citation, snippet: reference.excerpt, summary: precedent?.summaryZH ?? reference.reading,
                officialURL: reference.url, document: document, anchor: anchor, relations: []
            )
            let aliases = LegalSearchSources.aliases(for: reference)
                + (supplement?.aliases ?? []) + [reference.title]
                + [precedent?.caseNameZH, precedent?.caseNameEN, precedent?.citationEN].compactMap { $0 }
            let keys = [reference.locator, reference.title + " " + reference.locator]
                + LegalSearchSources.citationKeys(for: reference) + (supplement?.citationKeys ?? [])
            let content = [reference.reading, reference.excerpt, precedent?.lawGroupEN, precedent?.lawGroupZH,
                           precedent?.legalBasisEN, precedent?.legalBasisZH].compactMap { $0 }
            return LegalSearchEntry(result, keys: keys, aliases: aliases, content: content)
        }

        let caseEntries = precedents.cases.filter { $0.id != "epo-g1-24" }.map { precedent in
            let isEPO = precedent.region == "EPO"
            let url = LegalSearchSources.directDecisionURLs[precedent.id] ?? precedent.officialURL
            let result = LegalSearchResult(
                id: precedent.id, kind: .caseDecision, region: isEPO ? .europe : .unitedStates,
                title: precedent.caseNameEN, subtitle: "\(precedent.statusZH) · \(precedent.date)",
                citation: precedent.citationEN, snippet: precedent.summaryEN, summary: precedent.summaryZH,
                officialURL: url, document: nil, anchor: nil, relations: []
            )
            return LegalSearchEntry(
                result, keys: LegalSearchSources.docketKeys(in: precedent.citationEN)
                    + (LegalSearchSources.supplements[precedent.id]?.citationKeys ?? []),
                aliases: [precedent.caseNameZH] + (LegalSearchSources.supplements[precedent.id]?.aliases ?? []),
                content: [precedent.lawGroupEN, precedent.lawGroupZH, precedent.legalBasisEN,
                          precedent.legalBasisZH, precedent.procedureGroupEN, precedent.procedureGroupZH,
                          precedent.summaryEN, precedent.summaryZH]
            )
        }

        let inferred = Dictionary(grouping: referenceEntries, by: { $0.result.document?.id })
        let sourceEntries = catalogue.documents.map { document in
            let sourceReference = inferred[document.id]?.first?.result
            let supplement = LegalSearchSources.supplements[document.id]
            let result = LegalSearchResult(
                id: "document:\(document.id)",
                kind: sourceReference?.kind ?? LegalSearchSources.defaultKind(document.id),
                region: sourceReference?.region ?? LegalSearchSources.defaultRegion(document),
                title: document.title, subtitle: "\(document.issuer) · \(document.edition)",
                citation: "", snippet: "", summary: nil,
                officialURL: document.publisherURLs.first, document: document,
                anchor: OriginalAnchor(documentID: document.id, page: 1, marker: nil), relations: []
            )
            return LegalSearchEntry(result, keys: [], aliases: supplement?.aliases ?? [],
                                    content: [document.issuer, document.edition])
        }

        // Match the exact published document URL, including page fragments for combined PDFs.
        let decisionsByURL = Dictionary(ptabDecisions.filter { !$0.archived }.flatMap { decision in
            decision.links.map { (decodedURL($0.url), decision) }
        }, uniquingKeysWith: { first, _ in first })
        var matchingDecisionIDs: Set<String> = []
        var onlineDocumentIDs: Set<String> = []
        let contextualEntries = (referenceEntries + caseEntries).map { entry -> LegalSearchEntry in
            guard entry.result.kind == .caseDecision, entry.result.region == .unitedStates,
                  let url = entry.result.officialURL,
                  let decision = decisionsByURL[decodedURL(url)] else { return entry }
            matchingDecisionIDs.insert(decision.id)
            if let documentID = entry.result.document?.id { onlineDocumentIDs.insert(documentID) }
            return LegalSearchEntry(ptab: decision, merging: entry)
        }
        let ptabEntries = ptabDecisions
            .filter { !matchingDecisionIDs.contains($0.id) }
            .map { LegalSearchEntry(ptab: $0) }

        documents = Dictionary(uniqueKeysWithValues: sourceEntries.compactMap { entry in
            guard let document = entry.result.document, !onlineDocumentIDs.contains(document.id) else { return nil }
            return (document.id, entry.result)
        })
        let localCases = referenceEntries.filter { $0.result.kind == .caseDecision }
        let localCaseDocuments = Set(localCases.compactMap { $0.result.document?.id })
        let indexEntries = contextualEntries + ptabEntries + sourceEntries.filter {
            guard let document = $0.result.document else { return true }
            return !localCaseDocuments.contains(document.id)
        }
        let baseByID = Dictionary(uniqueKeysWithValues: indexEntries.map { ($0.result.id, $0.result) })
        let orderedEntries = indexEntries.map { entry in
            var entry = entry
            entry.result.relations = LegalSearchSources.relations(for: entry.result.id, in: baseByID)
            return entry
        }
        byID = Dictionary(uniqueKeysWithValues: orderedEntries.map { ($0.result.id, $0.result) })
        casesByDocument = Dictionary(orderedEntries.compactMap { entry in
            guard entry.result.kind == .caseDecision, let document = entry.result.document else { return nil }
            return (document.id, entry.result)
        }, uniquingKeysWith: { first, _ in first })
        entries = orderedEntries
    }

    func result(id: String) -> LegalSearchResult? { byID[id] }

    func browse(region: LegalRegion? = nil, kind: LegalMaterialKind? = nil) -> [LegalSearchResult] {
        let featured = LegalSearchSources.featured.compactMap { byID[$0] }
        let featuredIDs = Set(featured.map(\.id))
        let more = entries.map(\.result).filter { !featuredIDs.contains($0.id) }
        return (featured + more).filter { $0.inScope(region: region, kind: kind) }
    }

    func search(_ query: String, region: LegalRegion? = nil, kind: LegalMaterialKind? = nil,
                limit: Int = 50) async throws -> LegalSearchResponse {
        let query = LegalLookupQuery(query)
        let limit = max(0, limit)
        guard !query.normalized.trimmingCharacters(in: .whitespaces).isEmpty else {
            let results = browse(region: region, kind: kind)
            return LegalSearchResponse(results: Array(results.prefix(limit)), total: results.count)
        }

        let matches = entries.compactMap { entry -> RankedLegalResult? in
            guard entry.result.inScope(region: region, kind: kind), let score = entry.score(for: query) else {
                return nil
            }
            return RankedLegalResult(result: entry.result, score: score)
        }
        let excludedPages = Set(matches.filter { $0.score >= 100 }.compactMap { $0.result.pageID })
        let exactCaseDocs = Set(matches.filter { $0.score >= 220 && $0.result.kind == .caseDecision }
            .compactMap { $0.result.document?.id })
        let documentIDs = Set(documents.compactMap { id, result in
            result.inScope(region: region, kind: kind) && !exactCaseDocs.contains(id) ? id : nil
        })

        let response = try await index.search(
            query.raw, documentIDs: documentIDs, references: [], limit: limit, excludingHitIDs: excludedPages,
            exactPhrases: query.citationPhrases ?? (matches.contains { $0.score >= 247 } ? [] : nil)
        )
        try Task.checkCancellation()
        let fullTextMatches = response.hits.enumerated().compactMap { offset, hit -> RankedLegalResult? in
            guard let base = casesByDocument[hit.documentID] ?? documents[hit.documentID] else { return nil }
            let result = LegalSearchResult(
                id: "page:\(hit.id)", kind: base.kind, region: base.region,
                title: base.title, subtitle: base.subtitle, citation: base.citation,
                snippet: hit.snippet, summary: base.summary, officialURL: base.officialURL,
                document: base.document, anchor: OriginalAnchor(documentID: hit.documentID, page: hit.page,
                                                                marker: hit.marker),
                relations: base.relations
            )
            return RankedLegalResult(result: result, score: hit.score, pageOrder: offset)
        }
        let featuredRank = Dictionary(uniqueKeysWithValues: LegalSearchSources.featured.enumerated().map {
            ($0.element, $0.offset)
        })
        let ranked = (matches + fullTextMatches).sorted { left, right in
            if left.score != right.score { return left.score > right.score }
            let leftRank = featuredRank[left.result.id] ?? Int.max
            let rightRank = featuredRank[right.result.id] ?? Int.max
            if leftRank != rightRank { return leftRank < rightRank }
            if left.pageOrder != right.pageOrder { return left.pageOrder < right.pageOrder }
            return left.result.id.localizedStandardCompare(right.result.id) == .orderedAscending
        }
        return LegalSearchResponse(results: ranked.prefix(limit).map(\.result), total: matches.count + response.total)
    }
}

private func decodedURL(_ url: URL) -> String {
    let value = url.absoluteString
    return value.removingPercentEncoding ?? value
}

private extension LegalSearchResult {
    func inScope(region: LegalRegion?, kind: LegalMaterialKind?) -> Bool {
        (region == nil || self.region == region) && (kind == nil || self.kind == kind)
    }
}

private struct RankedLegalResult {
    let result: LegalSearchResult
    let score: Int
    var pageOrder = Int.max
}

private struct LegalLookupQuery {
    let raw: String
    let normalized: String
    let compact: String?
    let citationPhrases: [String]?
    let keywords: PDFSearchKeywords

    init(_ raw: String) {
        self.raw = raw
        normalized = PDFSearchKeywords.normalize(raw)
        let words = normalized.split(separator: " ")
        let prefixes: Set<Substring> = ["no", "appeal", "案号"]
        let citation = words.first.map(prefixes.contains) == true ? words.dropFirst() : words[...]
        compact = normalized.contains(where: \.isNumber) ? citation.joined() : nil
        let docket = LegalSearchSources.docketKeys(in: raw)
        citationPhrases = docket.isEmpty ? nil : docket
        keywords = PDFSearchKeywords(raw, exactPhrases: citationPhrases)
    }
}

private struct LegalSearchEntry {
    var result: LegalSearchResult
    let names: [String]
    let keys: [String]
    let compactKeys: Set<String>
    let content: [String]

    init(_ result: LegalSearchResult, keys: [String], aliases: [String], content: [String]) {
        self.result = result
        names = ([result.title] + aliases).map(PDFSearchKeywords.normalize)
        self.keys = keys.map(PDFSearchKeywords.normalize)
        compactKeys = Set(self.keys.map { $0.replacingOccurrences(of: " ", with: "") })
        self.content = content.map(PDFSearchKeywords.normalize)
    }

    init(ptab decision: PTABDecision, merging existing: LegalSearchEntry? = nil) {
        let paper = decision.paper.map { "Paper \($0)" }
        let citation = (decision.caseNumbers + [paper].compactMap { $0 }).joined(separator: " · ")
        let topics = decision.issueTopics
        let metadata = ["PTAB", decision.statusLabel] + [decision.decisionDate].compactMap { $0 }
        let topicLine = topics.joined(separator: " · ")
        let summary = [existing?.result.summary, decision.note].compactMap { $0 }.joined(separator: "\n")
        let result = LegalSearchResult(
            id: existing?.result.id ?? decision.id, kind: .caseDecision, region: .unitedStates,
            title: existing?.result.title ?? decision.title, subtitle: metadata.joined(separator: " · "),
            citation: citation, snippet: topicLine.isEmpty ? existing?.result.snippet ?? "" : topicLine,
            summary: summary.isEmpty ? nil : summary,
            officialURL: decision.links.first?.url ?? decision.sourceUrls.first, document: nil, anchor: nil, relations: [],
            onlineLinks: decision.links, opensCatalogueOnly: decision.links.isEmpty
        )
        let numberedKeys = paper.map { paper in
            decision.caseNumbers.flatMap { ["\($0) \(paper)", "\(paper) \($0)"] }
        } ?? []
        self.init(result, keys: decision.caseNumbers + numberedKeys + (existing?.keys ?? []),
                  aliases: [decision.title] + (existing?.names ?? []),
                  content: ["USPTO PTAB", decision.statusLabel, decision.note ?? "", topicLine]
                      + decision.topics + (existing?.content ?? []))
    }

    func score(for query: LegalLookupQuery) -> Int? {
        if keys.contains(query.normalized) { return 250 }
        if let compact = query.compact, compactKeys.contains(compact) { return 247 }
        if names.first == query.normalized { return 240 }
        if names.dropFirst().contains(query.normalized) { return result.citation.isEmpty ? 225 : 220 }
        if keys.contains(where: { $0.contains(query.normalized) }) { return 190 }
        if let name = names.first, name.contains(query.normalized) { return 180 }
        if names.dropFirst().contains(where: { $0.contains(query.normalized) }) { return 170 }

        if let score = names.compactMap({ query.keywords.score(in: $0) }).max() {
            return score >= 80 ? 150 : 65
        }
        return content.compactMap { query.keywords.score(in: $0) }.max().map { $0 - 10 }
    }
}

private enum LegalSearchSources {
    struct Supplement {
        var title: String? = nil
        var aliases: [String] = []
        var citationKeys: [String] = []
        var anchor: OriginalAnchor? = nil
    }

    static let featured = ["u112a", "amgen", "e83", "u103", "ksr", "e56", "epo-g2-21",
                           "phillips", "g124", "e69", "e84", "glinterp", "markman"]

    static let supplements: [String: Supplement] = [
        "usc35": .init(aliases: ["35 U.S.C.", "美国专利法", "美国法典第35编", "Title 35"]),
        "usc28": .init(aliases: ["28 U.S.C.", "美国法典第28编", "Title 28"]),
        "cfr": .init(aliases: ["37 CFR", "美国专利实施规则"]),
        "epc": .init(aliases: ["EPC", "欧洲专利公约"]),
        "epc-rules": .init(aliases: ["EPC Rules", "EPC 实施细则", "欧洲专利公约实施细则"]),
        "epo-guidelines": .init(aliases: ["EPO Guidelines", "EPO 审查指南", "欧洲专利局审查指南"]),
        "epo-case-law": .init(aliases: ["EPO 判例汇编", "EPO 上诉委员会判例汇编"]),
        "patg": .init(aliases: ["德国专利法", "PatG"]),
        "rpba": .init(aliases: ["RPBA", "EPO 上诉委员会程序规则"]),
        "paris": .init(aliases: ["巴黎公约"]),
        "pct": .init(aliases: ["PCT", "专利合作条约"]),
        "unitary": .init(aliases: ["UPCA", "统一专利法院协定", "单一专利"]),
        "upr": .init(aliases: ["UPR", "单一专利保护规则"]),
        "u112a": .init(title: "充分公开 · Enablement",
                       aliases: ["充分公开", "enablement", "充分披露", "充分揭露", "可实施性", "sufficiency of disclosure"]),
        "e83": .init(title: "发明的公开 · Disclosure of the invention",
                     aliases: ["充分公开", "充分披露", "充分揭露", "enablement", "sufficiency of disclosure"]),
        "amgen": .init(aliases: ["安进诉赛诺菲", "安进", "赛诺菲", "充分公开", "enablement"],
                       citationKeys: ["21-757", "598 U.S. 594"]),
        "u103": .init(title: "非显而易见性 · Nonobviousness",
                      aliases: ["创造性", "进步性", "显而易见性", "non-obviousness", "obviousness", "inventive step"]),
        "e56": .init(title: "创造性 · Inventive step",
                     aliases: ["进步性", "显而易见性", "非显而易见性", "obviousness", "nonobviousness"]),
        "ksr": .init(aliases: ["创造性", "非显而易见性", "显而易见性", "obviousness", "inventive step"],
                     citationKeys: ["04-1350", "550 U.S. 398"],
                     anchor: OriginalAnchor(documentID: "ksr", page: 19,
                                            marker: "according to known methods is likely to be obvious")),
        "e69": .init(title: "保护范围 · Extent of protection",
                     aliases: ["权利要求解释", "解释权利要求", "claim construction", "claim interpretation"]),
        "e84": .init(title: "权利要求 · Claims",
                     aliases: ["权利要求解释", "权利要求清楚性", "claim interpretation", "claim clarity"]),
        "g124": .init(aliases: ["权利要求解释", "权项解释", "claim interpretation", "claim construction"],
                      citationKeys: ["G 1/24", "G 0001/24"]),
        "g314": .init(citationKeys: ["G 3/14", "G 0003/14"]),
        "phillips": .init(aliases: ["权利要求解释", "权项解释", "claim interpretation", "claim construction"],
                          citationKeys: ["03-1269", "03-1286", "415 F.3d 1303"]),
        "markman": .init(aliases: ["权利要求解释", "权项解释", "claim interpretation", "claim construction"],
                         citationKeys: ["95-26", "517 U.S. 370"]),
        "teva": .init(aliases: ["权利要求解释", "claim construction"], citationKeys: ["13-854", "574 U.S. 318"]),
        "alice": .init(aliases: ["爱丽丝案", "专利适格性", "patent eligibility"],
                       citationKeys: ["13-298", "573 U.S. 208"]),
        "ebay": .init(citationKeys: ["05-130", "547 U.S. 388"]),
        "brand": .init(citationKeys: ["2006-1419"]),
        "frye": .init(citationKeys: ["2009-006013"]),
        "upsyngenta": .init(citationKeys: ["UPC_CFI_201/2024"]),
        "glinterp": .init(aliases: ["权利要求解释", "claim interpretation", "claim construction"]),
        "epgl5": .init(aliases: ["创造性", "问题解决法", "inventive step", "problem-solution approach"]),
        "epo-g2-21": .init(aliases: ["创造性", "inventive step", "plausibility"]),
        "uspto-light-wonder": .init(citationKeys: ["IPR2025-01073", "IPR2025-01078"])
    ]

    static let directDecisionURLs: [String: URL] = [
        "epo-g2-24": URL(string: "https://www.epo.org/en/boards-of-appeal/decisions/g240002ex1")!,
        "epo-g1-23": URL(string: "https://www.epo.org/en/boards-of-appeal/decisions/g230001ex1")!,
        "epo-g2-21": URL(string: "https://www.epo.org/en/boards-of-appeal/decisions/g210002ex1")!
    ]

    private static let relatedPairs: [(String, String, String)] = [
        ("u112a", "amgen", "判决引用"),
        ("e83", "amgen", "同主题"),
        ("u103", "ksr", "判决引用"),
        ("e56", "ksr", "同主题"),
        ("e56", "epo-g2-21", "判决引用"),
        ("e69", "g124", "判决引用"),
        ("e84", "g124", "判决引用"),
        ("e69", "phillips", "同主题"),
        ("phillips", "g124", "同主题"),
        ("glinterp", "g124", "同主题")
    ]

    static func relations(for id: String, in results: [String: LegalSearchResult]) -> [LegalSearchRelation] {
        relatedPairs.compactMap { first, second, label in
            guard first == id || second == id, let related = results[first == id ? second : first] else {
                return nil
            }
            let title = related.citation.isEmpty ? related.title : "\(related.title) · \(related.citation)"
            return LegalSearchRelation(resultID: related.id, title: title, label: label)
        }
    }

    static func defaultRegion(_ document: OriginalDocument) -> LegalRegion {
        if document.issuer == "WIPO" { return .international }
        if document.issuer.hasPrefix("EPO") || ["patg", "depath", "upsyngenta"].contains(document.id) {
            return .europe
        }
        return .unitedStates
    }

    static func defaultKind(_ id: String) -> LegalMaterialKind {
        let guidance = ["mpep-intro", "mpep-200", "mpep-700", "mpep-2100", "epo-guidelines",
                        "epo-case-law", "wiposcope", "depath"]
        return guidance.contains(id) ? .guidance : .law
    }

    static func aliases(for reference: Reference) -> [String] {
        guard reference.title.hasPrefix("USPTO MPEP") else { return [] }
        return ["美国专利审查手册", "美国专利审查程序手册"]
    }

    private static let section = try! NSRegularExpression(pattern: "§\\s*(\\d+(?:\\.\\d+)?)(.*)")
    private static let article = try! NSRegularExpression(pattern: #"^Art\.\s*(\d+[a-z]?)(.*)"#)
    private static let rule = try! NSRegularExpression(pattern: #"^Rule\s*(\d+[a-z]?)(.*)"#)
    private static let docket = try! NSRegularExpression(
        pattern: #"\b(?:[GTJRDW]\s*0*\d+/\d{2}|IPR\d{4}-\d{5}|\d{4}-\d{6})\b"#,
        options: .caseInsensitive
    )

    static func docketKeys(in citation: String) -> [String] {
        docket.matches(in: citation, range: NSRange(citation.startIndex..., in: citation)).flatMap { match -> [String] in
            guard let range = Range(match.range, in: citation) else { return [] }
            let docket = String(citation[range])
            let parts = docket.split(separator: "/")
            guard parts.count == 2, let letter = parts[0].first,
                  let number = Int(parts[0].dropFirst().trimmingCharacters(in: .whitespaces)) else {
                return [docket]
            }
            let padded = String(format: "%04d", number)
            return ["\(letter) \(number)/\(parts[1])", "\(letter) \(padded)/\(parts[1])"]
        }
    }

    static func citationKeys(for reference: Reference) -> [String] {
        let locator = reference.locator
        if let (number, rest) = parts(of: locator, using: section) {
            let title = reference.title
            let suffix = number + rest
            if title == "35 U.S.C." {
                return ["35 USC \(suffix)", "35 USC Section \(suffix)", "Section \(suffix)",
                        "第\(number)条", "美国专利法第\(suffix)条", "美国专利法第\(number)条",
                        "美国法典第35编第\(number)条"]
            }
            if title == "28 U.S.C." { return ["28 USC \(suffix)", "28 USC Section \(suffix)"] }
            if title == "37 C.F.R." { return ["37 CFR \(suffix)", "37 CFR Section \(suffix)"] }
            if title.hasPrefix("USPTO MPEP") { return ["MPEP \(number)"] }
        }
        if let (number, rest) = parts(of: locator, using: article) {
            let suffix = number + rest
            var keys = ["Article \(suffix)", "第\(number)条"]
            for (code, chinese) in [("EPC", "欧洲专利公约"), ("UPCA", "统一专利法院协定"),
                                    ("PCT", "专利合作条约"), ("RPBA", "上诉委员会程序规则")] {
                guard reference.title.hasSuffix(code) else { continue }
                keys += ["\(code) \(suffix)", "\(code) Art \(suffix)", "\(code) Article \(suffix)",
                         "Art \(suffix) \(code)", "Article \(suffix) \(code)",
                         "\(code) 第\(suffix)条", "\(code) 第\(number)条", "\(chinese)第\(number)条"]
            }
            return keys
        }
        if let (number, rest) = parts(of: locator, using: rule), reference.title.hasPrefix("EPC") {
            return ["EPC Rule \(number)\(rest)", "Rule \(number)\(rest) EPC", "EPC 实施细则第\(number)条"]
        }
        return []
    }

    private static func parts(of text: String, using regex: NSRegularExpression) -> (String, String)? {
        guard let match = regex.firstMatch(in: text, range: NSRange(text.startIndex..., in: text)),
              let number = Range(match.range(at: 1), in: text),
              let rest = Range(match.range(at: 2), in: text) else { return nil }
        return (String(text[number]), String(text[rest]))
    }
}
