import SwiftUI

struct InvalidationCasesView: View {
    let catalog: InvalidationCaseCatalog

    @Environment(\.openURL) private var openURL
    @State private var query = ""
    @State private var jurisdiction: InvalidationJurisdiction?
    @State private var source: InvalidationSourceKind?
    @State private var topic = ""
    @State private var selectedID: String?
    @State private var pathPrefix: [String] = []
    @State private var effectLevel = ""
    @State private var outcome = ""
    @State private var patentType = ""
    @State private var year = ""

    private var results: [InvalidationCase] {
        catalog.filtered(
            query: query,
            jurisdiction: jurisdiction,
            source: source,
            topic: topic.isEmpty ? nil : topic,
            pathPrefix: pathPrefix,
            effectLevel: effectLevel.isEmpty ? nil : effectLevel,
            outcome: outcome.isEmpty ? nil : outcome,
            patentType: patentType.isEmpty ? nil : patentType,
            year: year.isEmpty ? nil : year
        )
    }

    private var selected: InvalidationCase? {
        selectedID.flatMap { catalog.record(id: $0) } ?? results.first
    }

    var body: some View {
        VStack(spacing: 0) {
            controls
            Divider()
            HSplitView {
                taxonomyPane
                    .frame(minWidth: 220, idealWidth: 250, maxWidth: 320, maxHeight: .infinity)
                resultPane
                    .frame(minWidth: 280, idealWidth: 340, maxWidth: 480, maxHeight: .infinity)
                detailPane
                    .frame(minWidth: 380, maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .background(StudyColor.page)
        .tint(StudyColor.accent)
        .onAppear {
            if selectedID == nil { selectedID = results.first?.id }
        }
        .onChange(of: results.map(\.id)) { _, ids in
            if let selectedID, ids.contains(selectedID) { return }
            self.selectedID = ids.first
        }
    }

    private var controls: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 12) {
                SearchBox(title: "搜索案名、案号、议题或中文摘要", text: $query)
                Text("\(results.count) 条")
                    .font(.system(size: 12, weight: .medium).monospacedDigit())
                    .foregroundStyle(StudyColor.subdued)
                    .fixedSize()
            }

            HStack(spacing: 16) {
                labeledPicker("法域") {
                    Picker("法域", selection: $jurisdiction) {
                        Text("全部").tag(nil as InvalidationJurisdiction?)
                        ForEach(InvalidationJurisdiction.allCases) { item in
                            Text(item.titleZH).tag(Optional(item))
                        }
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .frame(width: 360)
                }

                labeledPicker("来源") {
                    Picker("来源", selection: $source) {
                        Text("全部").tag(nil as InvalidationSourceKind?)
                        ForEach(InvalidationSourceKind.allCases) { item in
                            Text(item.titleZH).tag(Optional(item))
                        }
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .frame(width: 220)
                }

                FilterMenu(
                    title: "议题",
                    items: catalog.topics.map(\.titleZh),
                    selection: topicTitleBinding
                )
                FilterMenu(title: "效力", items: ["先例/指导性", "典型/十大案件", "普通"], selection: effectTitleBinding)
                FilterMenu(title: "结果", items: ["全部无效", "部分无效", "维持有效", "撤销/发回"], selection: outcomeTitleBinding)
                FilterMenu(title: "专利类型", items: ["发明", "实用新型", "外观设计"], selection: patentTitleBinding)

                Spacer(minLength: 0)
            }
            .font(.system(size: 12, weight: .medium))

            Text("精选 \(catalog.curatedCount) 条 · 合并主库 \(catalog.records.count) 条。中文摘要只作检索辅助，案件内容以官方原文为准。")
                .font(.system(size: 11))
                .foregroundStyle(StudyColor.subdued)
        }
        .padding(.horizontal, 21)
        .padding(.vertical, 15)
        .background(StudyColor.page)
    }

    private var taxonomyPane: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 8) {
                Text("案件分类")
                    .font(.system(size: 14, weight: .semibold))
                Button(pathPrefix.isEmpty ? "全部案件（\(catalog.records.count)）" : "清除分类筛选") {
                    pathPrefix = []
                }
                .buttonStyle(.borderless)
                ForEach(InvalidationJurisdiction.allCases) { item in
                    taxonomyNode(title: item.titleZH, path: [item.rawValue])
                }
            }
            .padding(12)
        }
        .background(StudyColor.card)
    }

    private func taxonomyNode(title: String, path: [String]) -> some View {
        let count = catalog.records.filter { record in
            let recordPath = record.taxonomyPath ?? [record.jurisdiction]
            return recordPath.count >= path.count && Array(recordPath.prefix(path.count)) == path
        }.count
        return Button("\(title)（\(count)）") {
            pathPrefix = pathPrefix == path ? [] : path
        }
        .buttonStyle(.borderless)
        .foregroundStyle(pathPrefix == path ? StudyColor.accent : StudyColor.ink)
        .padding(.leading, CGFloat((path.count - 1) * 10))
    }

    private var effectTitleBinding: Binding<String> {
        Binding(
            get: {
                ["precedential-informative": "先例/指导性", "typical-top-case": "典型/十大案件", "withdrawn-designation": "已撤销指定", "ordinary": "普通"][effectLevel] ?? ""
            },
            set: { title in
                effectLevel = ["先例/指导性": "precedential-informative", "典型/十大案件": "typical-top-case", "已撤销指定": "withdrawn-designation", "普通": "ordinary"][title] ?? ""
            }
        )
    }

    private var outcomeTitleBinding: Binding<String> {
        Binding(
            get: {
                ["all-invalid": "全部无效", "partial-invalid": "部分无效", "maintained": "维持有效", "revoked-remanded": "撤销/发回"][outcome] ?? ""
            },
            set: { title in
                outcome = ["全部无效": "all-invalid", "部分无效": "partial-invalid", "维持有效": "maintained", "撤销/发回": "revoked-remanded"][title] ?? ""
            }
        )
    }

    private var patentTitleBinding: Binding<String> {
        Binding(
            get: {
                ["invention": "发明", "utility-model": "实用新型", "design": "外观设计"][patentType] ?? ""
            },
            set: { title in
                patentType = ["发明": "invention", "实用新型": "utility-model", "外观设计": "design"][title] ?? ""
            }
        )
    }

    private var topicTitleBinding: Binding<String> {
        Binding(
            get: {
                catalog.topics.first(where: { $0.id == topic })?.titleZh ?? ""
            },
            set: { title in
                topic = catalog.topics.first(where: { $0.titleZh == title })?.id ?? ""
            }
        )
    }

    private func labeledPicker<Content: View>(_ title: String, @ViewBuilder content: () -> Content) -> some View {
        HStack(spacing: 8) {
            Text(title)
                .foregroundStyle(StudyColor.subdued)
                .accessibilityHidden(true)
            content()
        }
    }

    private var resultPane: some View {
        VStack(spacing: 0) {
            HStack {
                Text(query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? "无效与复审案件" : "搜索结果")
                    .font(.system(size: 14, weight: .semibold))
                    .foregroundStyle(StudyColor.ink)
                    .accessibilityAddTraits(.isHeader)
                Spacer()
                Text("按决定日排列")
                    .font(.system(size: 12))
                    .foregroundStyle(StudyColor.subdued)
            }
            .padding(.horizontal, 17)
            .frame(height: 43)
            Divider()

            if results.isEmpty {
                ContentUnavailableView(
                    "没有匹配结果",
                    systemImage: "magnifyingglass",
                    description: Text("试试其他法域、来源、议题，或更短的案号与关键词。")
                )
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                ScrollView {
                    LazyVStack(spacing: 5) {
                        ForEach(results) { record in
                            resultRow(record)
                        }
                    }
                    .padding(.horizontal, 9)
                    .padding(.bottom, 10)
                }
            }
        }
        .background(StudyColor.card)
    }

    private func resultRow(_ record: InvalidationCase) -> some View {
        let isSelected = selected?.id == record.id
        return Button {
            selectedID = record.id
        } label: {
            VStack(alignment: .leading, spacing: 5) {
                HStack(spacing: 6) {
                    Text(record.jurisdictionLabel)
                        .fontWeight(.semibold)
                        .foregroundStyle(StudyColor.accent)
                    Text(catalog.sourceKind(for: record).titleZH)
                    Text(record.decisionDate)
                }
                .font(.system(size: 11))
                .foregroundStyle(StudyColor.subdued)

                Text(record.titleZh)
                    .font(.system(size: 14, weight: .semibold))
                    .foregroundStyle(StudyColor.ink)
                    .lineLimit(2)

                Text(record.caseNumber)
                    .font(.system(size: 12, weight: .medium))
                    .foregroundStyle(StudyColor.subdued)
                    .lineLimit(2)

                Text(record.topics.map(catalog.topicTitle).joined(separator: " · "))
                    .font(.system(size: 12))
                    .foregroundStyle(StudyColor.subdued)
                    .lineLimit(1)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 9)
            .padding(.vertical, 9)
            .background(isSelected ? StudyColor.soft : Color.clear, in: RoundedRectangle(cornerRadius: 7))
            .contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        .multilineTextAlignment(.leading)
        .accessibilityAddTraits(isSelected ? .isSelected : [])
    }

    @ViewBuilder
    private var detailPane: some View {
        if let selected {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    HStack(alignment: .top, spacing: 10) {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(selected.titleZh)
                                .font(.system(size: 22, weight: .semibold, design: .serif))
                                .foregroundStyle(StudyColor.ink)
                                .accessibilityAddTraits(.isHeader)
                            if selected.titleOrig != selected.titleZh {
                                Text(selected.titleOrig)
                                    .font(.system(size: 13, weight: .medium))
                                    .foregroundStyle(StudyColor.accent)
                                    .textSelection(.enabled)
                            }
                        }
                        Spacer(minLength: 8)
                        Pill(text: catalog.sourceKind(for: selected).titleZH)
                    }

                    metadataGrid(selected)

                    labeledBlock("中文摘要", selected.summaryZh)
                    labeledBlock("原文要旨", selected.headnoteOrig)

                    VStack(alignment: .leading, spacing: 6) {
                        Text("法律依据")
                            .font(.system(size: 11, weight: .semibold))
                            .foregroundStyle(StudyColor.accent)
                        ForEach(selected.legalBasis, id: \.self) { item in
                            Text(item)
                                .font(.system(size: 13))
                                .foregroundStyle(StudyColor.ink)
                                .textSelection(.enabled)
                        }
                    }

                    if !selected.relatedIds.isEmpty {
                        VStack(alignment: .leading, spacing: 6) {
                            Text("相关案件")
                                .font(.system(size: 11, weight: .semibold))
                                .foregroundStyle(StudyColor.accent)
                            ForEach(selected.relatedIds, id: \.self) { relatedID in
                                if let related = catalog.record(id: relatedID) {
                                    Button("\(related.caseNumber) · \(related.titleZh)") {
                                        selectedID = related.id
                                        query = ""
                                        jurisdiction = nil
                                        source = nil
                                        topic = ""
                                    }
                                    .buttonStyle(.borderless)
                                } else {
                                    Text(relatedID)
                                        .font(.system(size: 12))
                                        .foregroundStyle(StudyColor.subdued)
                                }
                            }
                        }
                    }

                    HStack(spacing: 12) {
                        Link(destination: selected.officialUrl) {
                            Label("打开官方来源", systemImage: "arrow.up.right.square")
                                .font(.system(size: 13, weight: .semibold))
                        }
                        Button("在浏览器中打开") {
                            openURL(selected.officialUrl)
                        }
                        .buttonStyle(.borderless)
                    }
                    .padding(.top, 4)

                    Text("核对日期 \(selected.verifiedOn)")
                        .font(.system(size: 11))
                        .foregroundStyle(StudyColor.subdued)
                }
                .padding(22)
                .frame(maxWidth: 760, alignment: .leading)
            }
            .background(StudyColor.paper)
        } else {
            ContentUnavailableView("选择一条案件查看中文摘要", systemImage: "doc.text.magnifyingglass")
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(StudyColor.paper)
        }
    }

    private func metadataGrid(_ record: InvalidationCase) -> some View {
        VStack(alignment: .leading, spacing: 7) {
            metaLine("法域", record.jurisdictionLabel)
            metaLine("机构", record.authority)
            metaLine("程序", record.procedure)
            metaLine("案号", record.caseNumber)
            metaLine("决定日", record.decisionDate)
            metaLine("状态", record.status)
            metaLine("议题", record.topics.map(catalog.topicTitle).joined(separator: " · "))
        }
        .padding(12)
        .studyCard(radius: 10)
    }

    private func metaLine(_ label: String, _ value: String) -> some View {
        HStack(alignment: .top, spacing: 10) {
            Text(label)
                .font(.system(size: 12, weight: .semibold))
                .foregroundStyle(StudyColor.subdued)
                .frame(width: 52, alignment: .leading)
            Text(value)
                .font(.system(size: 13))
                .foregroundStyle(StudyColor.ink)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private func labeledBlock(_ title: String, _ text: String) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.system(size: 11, weight: .semibold))
                .foregroundStyle(StudyColor.accent)
            Text(text)
                .font(.system(size: 13))
                .foregroundStyle(StudyColor.ink)
                .textSelection(.enabled)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}

struct InvalidationCatalogUnavailableView: View {
    let message: String

    var body: some View {
        ContentUnavailableView(
            "无效与复审数据无法读取",
            systemImage: "exclamationmark.triangle",
            description: Text(message)
        )
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(StudyColor.page)
    }
}
