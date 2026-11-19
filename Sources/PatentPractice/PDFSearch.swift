import Foundation

struct PDFSearchHit: Identifiable, Sendable {
    let documentID: String
    let page: Int
    let snippet: String
    let marker: String?
    let matchLabel: String?
    let score: Int

    var id: String { "\(documentID):\(page)" }
}

struct PDFSearchResponse: Sendable {
    let hits: [PDFSearchHit]
    let total: Int
}

struct PDFSearchReference: Sendable {
    let documentID: String
    let page: Int
    let title: String
    let locator: String
    let excerpt: String
    let reading: String
    let isDocumentMetadata: Bool

    init(documentID: String, page: Int, title: String, locator: String, excerpt: String,
         reading: String, isDocumentMetadata: Bool = false) {
        self.documentID = documentID
        self.page = page
        self.title = title
        self.locator = locator
        self.excerpt = excerpt
        self.reading = reading
        self.isDocumentMetadata = isDocumentMetadata
    }
}

actor PDFSearchIndex {
    private let indexURL: URL?
    private var pages: [String: [String]]?
    private var searchablePages: [String: [NSString]] = [:]

    init(indexURL: URL? = nil) {
        self.indexURL = indexURL
    }

    func search(_ query: String, documentIDs: Set<String>, references: [PDFSearchReference],
                limit: Int, excludingHitIDs: Set<String> = [],
                exactPhrases: [String]? = nil) throws -> PDFSearchResponse {
        let query = SearchQuery(query, exactPhrases: exactPhrases)
        guard !query.phrase.text.isEmpty, !documentIDs.isEmpty else {
            return PDFSearchResponse(hits: [], total: 0)
        }

        if pages == nil {
            guard let url = indexURL ?? Bundle.main.url(forResource: "Search", withExtension: "json",
                                                       subdirectory: "Originals") else {
                throw CocoaError(.fileNoSuchFile)
            }
            pages = try JSONDecoder().decode([String: [String]].self, from: Data(contentsOf: url))
        }
        guard let pages else { throw CocoaError(.fileReadCorruptFile) }

        var matches: [PageLocation: PageMatch] = [:]
        for documentID in documentIDs.sorted() {
            try Task.checkCancellation()
            guard let rawPages = pages[documentID] else { continue }
            if searchablePages[documentID] == nil {
                searchablePages[documentID] = try rawPages.enumerated().map { number, text in
                    if number.isMultiple(of: 32) { try Task.checkCancellation() }
                    return SearchText.normalized(text) as NSString
                }
            }
            for (index, text) in (searchablePages[documentID] ?? []).enumerated() {
                if index.isMultiple(of: 32) { try Task.checkCancellation() }
                let location = PageLocation(documentID: documentID, page: index + 1)
                if !excludingHitIDs.contains(location.id), let match = query.match(text) {
                    matches[location] = match
                }
            }
        }

        for reference in references where documentIDs.contains(reference.documentID) {
            try Task.checkCancellation()
            let location = PageLocation(documentID: reference.documentID, page: reference.page)
            guard !excludingHitIDs.contains(location.id), reference.page > 0,
                  reference.page <= (pages[reference.documentID]?.count ?? 0),
                  let match = query.match(reference), match.score > (matches[location]?.score ?? 0) else { continue }
            matches[location] = match
        }

        let ranked = Dictionary(grouping: matches, by: { $0.key.documentID }).values.flatMap { documentMatches in
            documentMatches.sorted { left, right in
                if left.value.score != right.value.score { return left.value.score > right.value.score }
                return left.key.page < right.key.page
            }.enumerated().map { (order: $0.offset, location: $0.element.key, match: $0.element.value) }
        }.sorted { left, right in
            if left.match.score != right.match.score { return left.match.score > right.match.score }
            if left.order != right.order { return left.order < right.order }
            return left.location.documentID < right.location.documentID
        }
        let hits = try ranked.prefix(max(limit, 0)).map { _, location, match in
            try Task.checkCancellation()
            let page = pages[location.documentID]?[location.page - 1] ?? ""
            let context = match.excerpt.map { (snippet: $0, marker: Optional($0)) }
                ?? SearchText.context(page, around: match.term)
            return PDFSearchHit(documentID: location.documentID, page: location.page,
                                snippet: context.snippet, marker: context.marker,
                                matchLabel: match.label, score: match.score)
        }
        return PDFSearchResponse(hits: hits, total: ranked.count)
    }
}

struct PDFSearchKeywords {
    private let query: SearchQuery

    init(_ text: String, exactPhrases: [String]? = nil) {
        query = SearchQuery(text, exactPhrases: exactPhrases)
    }

    static func normalize(_ text: String) -> String { SearchText.normalized(text) }

    func score(in normalizedText: String) -> Int? {
        query.match(normalizedText as NSString)?.score
    }
}

private struct PageLocation: Hashable {
    let documentID: String
    let page: Int

    var id: String { "\(documentID):\(page)" }
}

private struct PageMatch {
    let score: Int
    let term: SearchTerm?
    var excerpt: String? = nil
    var label: String? = nil
}

private struct SearchTerm {
    let text: String
    let pattern: String

    init(_ text: String) {
        self.text = text.trimmingCharacters(in: .whitespaces)
        let leading = self.text.unicodeScalars.first.map(SearchText.isHan) == true ? "" : " "
        let trailing = self.text.unicodeScalars.last.map(SearchText.isHan) == true ? "" : " "
        pattern = leading + self.text + trailing
    }

    func appears(in source: NSString) -> Bool {
        !text.isEmpty && source.range(of: pattern, options: .literal).location != NSNotFound
    }
}

private struct SearchQuery {
    struct Clause {
        let literal: SearchTerm
        let equivalents: [SearchTerm]

        func match(in text: NSString) -> SearchTerm? {
            if literal.appears(in: text) { return literal }
            return equivalents.first { $0.appears(in: text) }
        }
    }

    let phrase: SearchTerm
    let clauses: [Clause]
    let words: [SearchTerm]
    let hasChinese: Bool
    let exactPhrases: [SearchTerm]?

    init(_ query: String, exactPhrases: [String]? = nil) {
        phrase = SearchTerm(SearchText.normalized(query))
        self.exactPhrases = exactPhrases?.map { SearchTerm(SearchText.normalized($0)) }
        let pieces = SearchText.runs(phrase.text)
        clauses = pieces.map { piece in
            let translations = PatentTerms.english[piece] ?? []
            return Clause(literal: SearchTerm(piece), equivalents: translations.map {
                SearchTerm(SearchText.normalized($0))
            })
        }
        hasChinese = phrase.text.unicodeScalars.contains(where: SearchText.isHan)
        words = hasChinese ? [] : phrase.text.split(separator: " ").map { SearchTerm(String($0)) }
    }

    func match(_ text: NSString) -> PageMatch? {
        if phrase.appears(in: text) { return PageMatch(score: 100, term: phrase) }
        if let exactPhrases {
            return exactPhrases.first { $0.appears(in: text) }.map { PageMatch(score: 100, term: $0) }
        }

        if hasChinese, !clauses.isEmpty {
            let found = clauses.compactMap { $0.match(in: text) }
            if found.count == clauses.count {
                let aligned = zip(clauses, found).first { $0.literal.text != $1.text }
                let term = aligned?.1 ?? found.max { $0.text.count < $1.text.count }
                let priority = aligned?.0.equivalents.firstIndex { $0.text == aligned?.1.text } ?? 0
                return PageMatch(score: 84 - min(priority * 2, 10), term: term,
                                 label: aligned.map { "中文术语对应 · \($0.1.text)" })
            }
        }

        if words.count > 1, words.allSatisfy({ $0.appears(in: text) }) {
            return PageMatch(score: 45, term: words.max { $0.text.count < $1.text.count })
        }
        return nil
    }

    func match(_ reference: PDFSearchReference) -> PageMatch? {
        let citation = SearchText.normalized("\(reference.title) \(reference.locator)")
        let reading = SearchText.normalized(reference.reading)
        let bilingualContext = citation + reading.dropFirst()
        let exactPhrase = " \(phrase.text) "
        if reference.isDocumentMetadata {
            if SearchText.normalized(reference.title) == exactPhrase {
                return PageMatch(score: 110, term: nil, label: "文档信息")
            }
            guard match(bilingualContext as NSString) != nil else { return nil }
            return PageMatch(score: 50, term: nil, label: "文档信息")
        }

        let excerpt = reference.excerpt.isEmpty ? nil : reference.excerpt
        if citation == exactPhrase || SearchText.normalized(reference.locator) == exactPhrase {
            return PageMatch(score: 125, term: nil, excerpt: excerpt, label: "出处引证")
        }
        if hasChinese, clauses.allSatisfy({ $0.literal.appears(in: bilingualContext as NSString) }) {
            return PageMatch(score: 107, term: nil, excerpt: excerpt, label: "中文出处")
        }

        let combined = (bilingualContext + SearchText.normalized(reference.excerpt).dropFirst()) as NSString
        guard let related = match(combined) else { return nil }
        return PageMatch(score: related.score == 100 ? 92 : min(related.score, 60), term: nil,
                         excerpt: excerpt, label: "题目出处")
    }
}

private enum SearchText {
    private static let lineHyphen = try! NSRegularExpression(pattern: "(?<=\\p{L})[-\\u00AD]\\h*\\R\\s*(?=\\p{Ll})")
    private static let nonWords = try! NSRegularExpression(pattern: "[^\\p{L}\\p{N}\\p{M}]+")
    private static let spaces = try! NSRegularExpression(pattern: "\\s+")
    private static let hanRuns = try! NSRegularExpression(pattern: "\\p{Han}+|[^\\p{Han}]+")
    private static let cfr = try! NSRegularExpression(pattern: "\\bc\\s*\\.\\s*f\\s*\\.\\s*r\\b\\.?", options: .caseInsensitive)
    private static let usc = try! NSRegularExpression(pattern: "\\bu\\s*\\.\\s*s\\s*\\.\\s*c\\b\\.?", options: .caseInsensitive)

    static func isHan(_ scalar: Unicode.Scalar) -> Bool {
        switch scalar.value {
        case 0x3400...0x4DBF, 0x4E00...0x9FFF, 0xF900...0xFAFF, 0x20000...0x323AF: true
        default: false
        }
    }

    static func normalized(_ text: String) -> String {
        var text = replaced(lineHyphen, in: text, with: "")
        text = text.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: nil)
            .precomposedStringWithCompatibilityMapping
        text = replaced(cfr, in: text, with: "cfr")
        text = replaced(usc, in: text, with: "usc")
        text = replaced(nonWords, in: text, with: " ")
        return " " + text.trimmingCharacters(in: .whitespaces) + " "
    }

    static func runs(_ text: String) -> [String] {
        let source = text as NSString
        return hanRuns.matches(in: text, range: NSRange(location: 0, length: source.length)).compactMap {
            let run = source.substring(with: $0.range).trimmingCharacters(in: .whitespaces)
            return run.isEmpty ? nil : run
        }
    }

    static func context(_ text: String, around term: SearchTerm?) -> (snippet: String, marker: String?) {
        let plain = replaced(spaces, in: replaced(lineHyphen, in: text, with: ""), with: " ")
            .trimmingCharacters(in: .whitespacesAndNewlines)
        guard let term, let range = displayRange(of: term, in: plain) else {
            return (String(plain.prefix(220)) + (plain.count > 220 ? "…" : ""), nil)
        }

        let start = plain.index(range.lowerBound, offsetBy: -70, limitedBy: plain.startIndex) ?? plain.startIndex
        let end = plain.index(range.upperBound, offsetBy: 130, limitedBy: plain.endIndex) ?? plain.endIndex
        let marker = String(plain[range])
        return ((start == plain.startIndex ? "" : "…") + plain[start..<end] + (end == plain.endIndex ? "" : "…"),
                marker.count <= 150 ? marker : nil)
    }

    private static func displayRange(of term: SearchTerm, in text: String) -> Range<String.Index>? {
        let options: String.CompareOptions = [.caseInsensitive, .diacriticInsensitive, .widthInsensitive]
        let parts = term.text.split(separator: " ").map { part in
            switch part {
            case "cfr": "c[\\s.]*f[\\s.]*r"
            case "usc": "u[\\s.]*s[\\s.]*c"
            default: NSRegularExpression.escapedPattern(for: String(part))
            }
        }
        let pattern = (term.pattern.hasPrefix(" ") ? "(?<![\\p{L}\\p{N}])" : "")
            + parts.joined(separator: "[^\\p{L}\\p{N}]+")
            + (term.pattern.hasSuffix(" ") ? "(?![\\p{L}\\p{N}])" : "")
        return text.range(of: pattern, options: [.regularExpression, .caseInsensitive])
            ?? text.range(of: term.text, options: options)
    }

    private static func replaced(_ regex: NSRegularExpression, in text: String, with replacement: String) -> String {
        regex.stringByReplacingMatches(in: text, range: NSRange(text.startIndex..., in: text), withTemplate: replacement)
    }
}

private enum PatentTerms {
    static let english: [String: [String]] = {
        let groups: [([String], [String])] = [
            (["创造性", "創造性", "发明创造性", "进步性", "進步性"], ["inventive step", "nonobviousness", "non-obviousness", "obviousness", "obvious"]),
            (["非显而易见性", "非顯而易見性", "非显而易见", "不显而易见", "非显然性"], ["nonobviousness", "non-obviousness", "not obvious", "inventive step"]),
            (["显而易见性", "顯而易見性", "显而易见", "顯而易見"], ["obviousness", "obvious"]),
            (["新颖性", "新穎性"], ["novelty", "anticipation"]),
            (["现有技术", "現有技術", "在先技术", "先前技术", "先前技術"], ["prior art", "state of the art"]),
            (["最接近的现有技术", "最接近现有技术"], ["closest prior art"]),
            (["问题解决法", "问题解决方法", "问题解决途径", "问题解决", "問題解決法"], ["problem-solution approach"]),
            (["客观技术问题", "客觀技術問題"], ["objective technical problem"]),
            (["反向教导", "反向启示", "反向教示"], ["teaching away", "teaches away"]),
            (["可专利性", "可專利性", "专利性"], ["patentability", "patentable"]),
            (["专利适格性", "可专利客体", "专利适格客体", "专利客体", "专利资格"], ["patent eligibility", "patent eligible subject matter", "patentable subject matter"]),
            (["抽象思想", "抽象概念"], ["abstract idea", "abstract ideas"]),
            (["实用性", "實用性"], ["utility", "industrial applicability"]),
            (["工业适用性", "产业实用性", "产业适用性"], ["industrial applicability", "industrial application"]),
            (["充分公开", "充分揭露", "充分披露", "可实施性", "可实施", "实施可能性"], ["enablement", "sufficiency of disclosure", "sufficient disclosure"]),
            (["本领域技术人员", "所属领域技术人员", "本领域普通技术人员"], ["person skilled in the art", "person of ordinary skill in the art", "one skilled in the art"]),
            (["书面描述", "书面说明", "书面描述要求"], ["written description"]),
            (["权利要求解释", "权利要求的解释", "权项解释", "解释权利要求", "權利要求解釋"], ["claim construction", "interpretation of the claims", "interpret the claims", "interpreting the claims"]),
            (["权利要求", "权项", "權利要求"], ["claims", "claim"]),
            (["说明书", "說明書"], ["specification", "description"]),
            (["附图", "圖式", "附圖"], ["drawings"]),
            (["明确性", "清楚性", "清晰性"], ["clarity", "definiteness"]),
            (["新增事项", "新事项", "新增内容", "增加事项", "超范围修改"], ["added matter", "new matter", "extends beyond the content"]),
            (["金标准", "黄金标准", "黃金標準"], ["gold standard"]),
            (["修改", "修正"], ["amendment", "amendments", "amended"]),
            (["保护范围", "保護範圍"], ["extent of protection", "scope of protection"]),
            (["优先权", "優先權"], ["priority", "right of priority"]),
            (["优先权日", "优先日", "優先權日"], ["priority date"]),
            (["在先申请", "先前申请"], ["earlier application", "prior application", "prior filed application"]),
            (["临时申请", "臨時申請"], ["provisional application"]),
            (["继续申请", "繼續申請"], ["continuation application"]),
            (["部分继续申请"], ["continuation in part"]),
            (["分案申请", "分案申請", "分案"], ["divisional application", "divisional applications"]),
            (["国际申请", "國際申請"], ["international application", "international applications"]),
            (["国家阶段", "國家階段"], ["national phase", "national stage"]),
            (["欧洲阶段", "歐洲階段"], ["European phase"]),
            (["审查意见", "審查意見", "审查通知书"], ["office action", "examiner's action", "communication from the examining division"]),
            (["终局驳回", "最终驳回", "終局駁回"], ["final rejection"]),
            (["继续审查请求"], ["request for continued examination"]),
            (["检索报告", "檢索報告"], ["search report"]),
            (["实质审查", "實質審查"], ["substantive examination"]),
            (["异议", "異議", "异议程序"], ["opposition", "opposition proceedings"]),
            (["上诉", "上訴"], ["appeal", "appeals"]),
            (["上诉理由", "上诉理由书"], ["grounds of appeal", "appeal brief"]),
            (["口头审理", "口头听证", "口頭審理"], ["oral proceedings", "oral hearing"]),
            (["授权后复审", "授权后审查"], ["post-grant review", "pgr"]),
            (["多方复审", "双方复审", "双方当事人复审"], ["inter partes review", "ipr"]),
            (["专利无效", "無效", "无效"], ["invalidity", "revocation", "nullity"]),
            (["侵权", "侵權", "专利侵权"], ["infringement"]),
            (["直接侵权"], ["direct infringement"]),
            (["间接侵权"], ["indirect infringement", "induced infringement", "contributory infringement"]),
            (["等同原则", "等同论"], ["doctrine of equivalents"]),
            (["禁反言", "审查历史禁反言"], ["prosecution history estoppel", "estoppel"]),
            (["永久禁令", "永久禁止令"], ["permanent injunction"]),
            (["临时禁令", "初步禁令"], ["preliminary injunction", "interim injunction"]),
            (["禁令"], ["injunction", "injunctive relief"]),
            (["合理许可费", "合理权利金"], ["reasonable royalty"]),
            (["损害赔偿", "賠償"], ["damages"]),
            (["专利权用尽", "权利用尽", "权利穷竭", "专利用尽"], ["patent exhaustion", "exhaustion of rights"]),
            (["证据开示", "开示", "证据披露"], ["discovery"]),
            (["简易判决", "簡易判決"], ["summary judgment"]),
            (["举证责任", "證明責任"], ["burden of proof", "burden of establishing"]),
            (["单一专利", "單一專利"], ["unitary patent", "patent with unitary effect"]),
            (["单一效力", "單一效力"], ["unitary effect"]),
            (["欧洲专利公约", "歐洲專利公約"], ["European Patent Convention", "epc"]),
            (["欧洲专利局", "歐洲專利局"], ["European Patent Office", "epo"]),
            (["美国专利商标局", "美國專利商標局"], ["United States Patent and Trademark Office", "uspto"]),
            (["统一专利法院", "統一專利法院"], ["Unified Patent Court", "upc"]),
            (["专利合作条约", "專利合作條約"], ["Patent Cooperation Treaty", "pct"]),
            (["巴黎公约", "巴黎公約"], ["Paris Convention"]),
            (["专利审查指南", "欧洲专利审查指南", "欧洲专利局审查指南"], ["Guidelines for Examination"]),
            (["专利审查程序手册", "美国专利审查手册", "美国专利审查指南"], ["Manual of Patent Examining Procedure", "mpep"]),
        ]
        return Dictionary(uniqueKeysWithValues: groups.flatMap { aliases, terms in
            aliases.map { ($0, terms) }
        })
    }()
}
