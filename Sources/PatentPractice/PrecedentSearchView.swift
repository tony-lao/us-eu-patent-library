import SwiftUI

struct OfficialResourceLink: Decodable, Identifiable {
    let titleZH: String
    let titleEN: String
    let url: URL

    var id: String { url.absoluteString }
}

struct ManualSource: Decodable, Identifiable {
    let id: String
    let region: String
    let titleZH: String
    let titleEN: String
    let editionZH: String
    let editionEN: String
    let noteZH: String
    let noteEN: String
    let links: [OfficialResourceLink]
}

struct OfficialCasePortal: Decodable, Identifiable {
    let id: String
    let region: String
    let titleZH: String
    let titleEN: String
    let url: URL
}

struct Precedent: Decodable, Identifiable {
    let id: String
    let region: String
    let date: String
    let caseNameZH: String
    let caseNameEN: String
    let citationEN: String
    let statusZH: String
    let statusEN: String
    let lawGroupZH: String
    let lawGroupEN: String
    let legalBasisZH: String
    let legalBasisEN: String
    let procedureGroupZH: String
    let procedureGroupEN: String
    let summaryZH: String
    let summaryEN: String
    let officialURL: URL
}

struct PrecedentCatalog: Decodable {
    let verifiedOn: String
    let manuals: [ManualSource]
    let portals: [OfficialCasePortal]
    let cases: [Precedent]
    let noteZH: String
    let noteEN: String

    static func load() throws -> Self {
        guard let url = Bundle.main.url(forResource: "Precedents", withExtension: "json") else {
            throw CocoaError(.fileNoSuchFile)
        }
        return try JSONDecoder().decode(Self.self, from: Data(contentsOf: url))
    }
}

private enum PrecedentGrouping: String, CaseIterable, Identifiable {
    case law
    case procedure

    var id: Self { self }
    var titleZH: String { self == .law ? "法条" : "程序" }
    var titleEN: String { self == .law ? "Statute" : "Procedure" }
}

private struct PrecedentSection: Identifiable {
    let titleZH: String
    let titleEN: String
    let cases: [Precedent]

    var id: String { titleZH }
}

struct PrecedentSearchView: View {
    let catalog: PrecedentCatalog
    let pdfSearch: PDFSearchLibrary
    let openOriginal: (OriginalDocument, OriginalAnchor?) -> Void

    @State private var search = ""
    @State private var showingPDFResults = true
    @State private var region = ""
    @State private var grouping: PrecedentGrouping = .law
    @State private var category = ""
    @State private var showingManuals = true

    private var query: String { search.trimmingCharacters(in: .whitespacesAndNewlines) }

    var body: some View {
        PageScroll {
            HeaderText(
                title: "判例查询",
                subtitle: "检索本地 PDF 原文，或按法条和程序查阅精选美欧判例。",
                eyebrow: "官方资料核对至 \(catalog.verifiedOn)"
            )

            searchControls

            if query.isEmpty {
                portalGrid
                manualsDisclosure
                caseResults
                VStack(alignment: .leading, spacing: 5) {
                    Text(catalog.noteZH)
                    Text(catalog.noteEN)
                }
                .font(.system(size: 11))
                .foregroundStyle(StudyColor.subdued)
                .padding(.top, 4)
            } else if showingPDFResults {
                PDFSearchResults(library: pdfSearch, query: query,
                                 region: pdfRegion, open: openOriginal)
            } else {
                caseResults
            }
        }
        .onChange(of: grouping) { _, _ in category = "" }
        .onChange(of: region) { _, _ in category = "" }
        .onChange(of: query.isEmpty) { _, isEmpty in
            if isEmpty { showingPDFResults = true }
        }
    }

    @ViewBuilder private var caseResults: some View {
        let sections = groupedCases
        if sections.isEmpty {
            ContentUnavailableView(
                "没有匹配的判例",
                systemImage: "magnifyingglass",
                description: Text("试试案名、法条、案号或程序关键词。")
            )
            .frame(maxWidth: .infinity)
            .padding(.vertical, 28)
            .studyCard()
        } else {
            ForEach(sections) { section in
                VStack(alignment: .leading, spacing: 10) {
                    Text(section.titleZH)
                        .font(.system(size: 20, weight: .semibold, design: .serif))
                        .foregroundStyle(StudyColor.ink)
                        .accessibilityAddTraits(.isHeader)
                    Text(section.titleEN)
                        .font(.system(size: 12, weight: .medium))
                        .foregroundStyle(StudyColor.subdued)
                    ForEach(section.cases) { precedent in
                        caseCard(precedent)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private var pdfRegion: String? {
        switch region {
        case "EPO": "欧洲"
        case "USPTO": "美国"
        default: nil
        }
    }

    private var portalGrid: some View {
        LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 9) {
            ForEach(catalog.portals) { portal in
                Link(destination: portal.url) {
                    HStack(spacing: 10) {
                        Image(systemName: portal.region == "EPO" ? "building.columns" : "doc.text.magnifyingglass")
                            .font(.system(size: 16, weight: .medium))
                            .foregroundStyle(StudyColor.accent)
                            .frame(width: 22)
                            .accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 3) {
                            Text(portal.titleZH)
                                .font(.system(size: 12, weight: .semibold))
                                .foregroundStyle(StudyColor.ink)
                                .lineLimit(2)
                            Text(portal.titleEN)
                                .font(.system(size: 10))
                                .foregroundStyle(StudyColor.subdued)
                                .lineLimit(2)
                        }
                        Spacer(minLength: 0)
                        Image(systemName: "arrow.up.right")
                            .font(.system(size: 10, weight: .semibold))
                            .foregroundStyle(StudyColor.accent)
                            .accessibilityHidden(true)
                    }
                    .padding(.horizontal, 11)
                    .padding(.vertical, 9)
                    .frame(maxWidth: .infinity, minHeight: 55, alignment: .leading)
                    .studyCard(radius: 10)
                }
                .buttonStyle(.plain)
            }
        }
    }

    private var searchControls: some View {
        VStack(alignment: .leading, spacing: 11) {
            SearchBox(title: "搜 PDF 正文、案名或法条（中英文）", text: $search)

            HStack(spacing: 9) {
                Text("法域")
                    .font(.system(size: 13))
                    .fixedSize()
                    .accessibilityHidden(true)
                Picker("法域", selection: $region) {
                    Text("全部").tag("")
                    Text("EPO · 欧洲").tag("EPO")
                    Text("USPTO · 美国").tag("USPTO")
                }
                .pickerStyle(.segmented)
                .labelsHidden()
                .frame(maxWidth: 245)
                .accessibilityLabel("按法域筛选")

                Spacer(minLength: 8)
                if query.isEmpty {
                    Text("\(filteredCases.count) 条判例")
                        .font(.system(size: 12, weight: .medium, design: .monospaced))
                        .foregroundStyle(StudyColor.subdued)
                        .monospacedDigit()
                } else {
                    Picker("搜索结果类型", selection: $showingPDFResults) {
                        Text("原文 PDF").tag(true)
                        Text("判例索引").tag(false)
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .frame(width: 165)
                }
            }

            if query.isEmpty || !showingPDFResults {
                HStack(spacing: 9) {
                    Text("分组")
                        .font(.system(size: 13))
                        .fixedSize()
                        .accessibilityHidden(true)
                    Picker("判例分组方式", selection: $grouping) {
                        Text("法条 / Statute").tag(PrecedentGrouping.law)
                        Text("程序 / Procedure").tag(PrecedentGrouping.procedure)
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .frame(maxWidth: 245)

                    Spacer(minLength: 2)

                    FilterMenu(
                        title: "分类",
                        items: categoryOptions,
                        selection: $category
                    )
                }
            }
        }
        .padding(14)
        .studyCard(radius: 12)
    }

    private var manualsDisclosure: some View {
        VStack(alignment: .leading, spacing: 10) {
            DisclosureGroup(isExpanded: $showingManuals) {
                VStack(spacing: 9) {
                    ForEach(catalog.manuals) { manual in
                        manualCard(manual)
                    }
                }
                .padding(.top, 10)
            } label: {
                HStack(spacing: 10) {
                    Image(systemName: "books.vertical")
                        .foregroundStyle(StudyColor.accent)
                        .accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 3) {
                        Text("现行手册与判例书")
                            .font(.system(size: 14, weight: .semibold))
                            .foregroundStyle(StudyColor.ink)
                        Text("Current manuals and case-law book")
                            .font(.system(size: 11))
                            .foregroundStyle(StudyColor.subdued)
                    }
                    Spacer()
                    Text("\(catalog.manuals.count) 项")
                        .font(.system(size: 11, design: .monospaced))
                        .foregroundStyle(StudyColor.subdued)
                }
            }
            .tint(StudyColor.accent)
        }
        .padding(13)
        .studyCard(radius: 12)
    }

    private func manualCard(_ manual: ManualSource) -> some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(manual.titleZH)
                    .font(.system(size: 14, weight: .semibold))
                    .foregroundStyle(StudyColor.ink)
                Spacer(minLength: 4)
                Pill(text: manual.region)
            }
            Text(manual.titleEN)
                .font(.system(size: 11, weight: .medium))
                .foregroundStyle(StudyColor.subdued)
            Text(manual.editionZH)
                .font(.system(size: 12, weight: .medium))
                .foregroundStyle(StudyColor.accent)
            Text(manual.editionEN)
                .font(.system(size: 11))
                .foregroundStyle(StudyColor.subdued)
            Text(manual.noteZH)
                .font(.system(size: 12))
                .foregroundStyle(StudyColor.ink)
                .fixedSize(horizontal: false, vertical: true)
            Text(manual.noteEN)
                .font(.system(size: 11))
                .foregroundStyle(StudyColor.subdued)
                .fixedSize(horizontal: false, vertical: true)
            VStack(alignment: .leading, spacing: 5) {
                ForEach(manual.links) { link in
                    Link(destination: link.url) {
                        HStack(spacing: 5) {
                            Text(link.titleZH)
                            Text("· \(link.titleEN)")
                                .foregroundStyle(StudyColor.subdued)
                            Image(systemName: "arrow.up.right")
                                .font(.system(size: 9, weight: .semibold))
                                .accessibilityHidden(true)
                        }
                        .font(.system(size: 11, weight: .medium))
                    }
                    .buttonStyle(.borderless)
                }
            }
            .padding(.top, 2)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .studyCard(radius: 10)
    }

    private func caseCard(_ precedent: Precedent) -> some View {
        VStack(alignment: .leading, spacing: 9) {
            HStack(spacing: 8) {
                Pill(text: precedent.statusZH)
                Spacer(minLength: 4)
                Text("\(precedent.region) · \(precedent.date)")
                    .font(.system(size: 11, weight: .medium, design: .monospaced))
                    .foregroundStyle(StudyColor.subdued)
                    .monospacedDigit()
            }

            Text(precedent.caseNameZH)
                .font(.system(size: 17, weight: .semibold, design: .serif))
                .foregroundStyle(StudyColor.ink)
                .accessibilityAddTraits(.isHeader)

            Text(precedent.caseNameEN)
                .font(.system(size: 13, weight: .semibold))
                .foregroundStyle(StudyColor.accent)
                .textSelection(.enabled)

            Text(precedent.citationEN)
                .font(.system(size: 11, weight: .medium))
                .foregroundStyle(StudyColor.subdued)
                .textSelection(.enabled)

            Divider()

            Text("法条 / Legal basis")
                .font(.system(size: 11, weight: .semibold))
                .foregroundStyle(StudyColor.accent)
            Text(precedent.legalBasisZH)
                .font(.system(size: 12, weight: .medium))
                .foregroundStyle(StudyColor.ink)
                .fixedSize(horizontal: false, vertical: true)
            Text(precedent.legalBasisEN)
                .font(.system(size: 11))
                .foregroundStyle(StudyColor.subdued)
                .fixedSize(horizontal: false, vertical: true)

            Text("中文要旨")
                .font(.system(size: 11, weight: .semibold))
                .foregroundStyle(StudyColor.accent)
            Text(precedent.summaryZH)
                .font(.system(size: 13))
                .foregroundStyle(StudyColor.ink)
                .fixedSize(horizontal: false, vertical: true)

            Text("English summary")
                .font(.system(size: 11, weight: .semibold))
                .foregroundStyle(StudyColor.accent)
            Text(precedent.summaryEN)
                .font(.system(size: 12))
                .foregroundStyle(StudyColor.subdued)
                .fixedSize(horizontal: false, vertical: true)

            Link(destination: precedent.officialURL) {
                Label("官方判决 / 案件页 · Official decision", systemImage: "arrow.up.right.square")
                    .font(.system(size: 12, weight: .semibold))
            }
            .buttonStyle(.borderless)
            .padding(.top, 2)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(15)
        .studyCard(radius: 12)
    }

    private var regionCases: [Precedent] {
        catalog.cases.filter { region.isEmpty || $0.region == region }
    }

    private var categoryOptions: [String] {
        Set(regionCases.map(categoryName(for:))).sorted()
    }

    private var filteredCases: [Precedent] {
        let needle = query
        return regionCases
            .filter { category.isEmpty || categoryName(for: $0) == category }
            .filter { precedent in
                guard !needle.isEmpty else { return true }
                let terms = [
                    precedent.caseNameZH, precedent.caseNameEN, precedent.citationEN,
                    precedent.statusZH, precedent.statusEN,
                    precedent.lawGroupZH, precedent.lawGroupEN,
                    precedent.legalBasisZH, precedent.legalBasisEN,
                    precedent.procedureGroupZH, precedent.procedureGroupEN,
                    precedent.summaryZH, precedent.summaryEN
                ]
                return terms.contains { $0.localizedCaseInsensitiveContains(needle) }
            }
            .sorted { $0.date > $1.date }
    }

    private var groupedCases: [PrecedentSection] {
        let buckets = Dictionary(grouping: filteredCases, by: categoryName(for:))
        return buckets.keys.sorted().compactMap { key in
            guard let cases = buckets[key], let first = cases.first else { return nil }
            return PrecedentSection(
                titleZH: grouping == .law ? first.lawGroupZH : first.procedureGroupZH,
                titleEN: grouping == .law ? first.lawGroupEN : first.procedureGroupEN,
                cases: cases.sorted { $0.date > $1.date }
            )
        }
    }

    private func categoryName(for precedent: Precedent) -> String {
        grouping == .law ? precedent.lawGroupZH : precedent.procedureGroupZH
    }
}
