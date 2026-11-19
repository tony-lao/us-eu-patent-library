import SwiftUI

struct LegalWorkspace: View {
    let library: LegalSearchLibrary

    @Environment(\.openURL) private var openURL
    @FocusState private var searchFocused: Bool
    @State private var query = ""
    @State private var region: LegalRegion?
    @State private var kind: LegalMaterialKind?
    @State private var snapshot: SearchSnapshot?
    @State private var nextPage: SearchJob?
    @State private var failedJob: SearchJob?
    @State private var retry = 0
    @State private var pendingOpen: SearchRequest?
    @State private var selected: LegalSearchResult?
    @State private var navigationRevision = 0

    private let pageSize = 40
    private let starterTopics = ["充分公开", "创造性", "权利要求解释"]

    private struct SearchRequest: Hashable {
        let query: String
        let region: LegalRegion?
        let kind: LegalMaterialKind?
    }

    private struct SearchJob: Hashable {
        let request: SearchRequest
        let limit: Int
        let retry: Int
    }

    private struct SearchSnapshot {
        let request: SearchRequest
        let response: LegalSearchResponse
    }

    private var request: SearchRequest {
        SearchRequest(query: query.trimmingCharacters(in: .whitespacesAndNewlines), region: region, kind: kind)
    }

    private var job: SearchJob {
        let limit = nextPage.flatMap { $0.request == request ? $0.limit : nil } ?? pageSize
        return SearchJob(request: request, limit: limit, retry: retry)
    }

    private var response: LegalSearchResponse? {
        snapshot.flatMap { $0.request == request ? $0.response : nil }
    }

    var body: some View {
        let activeJob = job
        VStack(spacing: 0) {
            controls
            Divider()
            HSplitView {
                resultPane
                    .frame(minWidth: 300, idealWidth: 365, maxWidth: 570, maxHeight: .infinity)
                readingPane
                    .frame(minWidth: 490, maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .background(StudyColor.page)
        .tint(StudyColor.accent)
        .defaultFocus($searchFocused, true)
        .onChange(of: request) { _, updated in
            if nextPage?.request != updated { nextPage = nil }
            if pendingOpen != updated { pendingOpen = nil }
        }
        .task(id: activeJob) { await run(activeJob) }
    }

    private var controls: some View {
        VStack(alignment: .leading, spacing: 13) {
            HStack(spacing: 12) {
                searchField
                usptoDecisionMenu
            }

            HStack(spacing: 18) {
                HStack(spacing: 8) {
                    Text("法域")
                        .foregroundStyle(StudyColor.subdued)
                        .accessibilityHidden(true)
                    Picker("法域", selection: $region) {
                        Text("全部").tag(nil as LegalRegion?)
                        ForEach(LegalRegion.allCases) { item in
                            Text(item.rawValue).tag(Optional(item))
                        }
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .frame(width: 246)
                }
                HStack(spacing: 8) {
                    Text("类型")
                        .foregroundStyle(StudyColor.subdued)
                        .accessibilityHidden(true)
                    Picker("类型", selection: $kind) {
                        Text("全部").tag(nil as LegalMaterialKind?)
                        ForEach(LegalMaterialKind.allCases) { item in
                            Text(item.rawValue).tag(Optional(item))
                        }
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .frame(width: 300)
                }
                Spacer(minLength: 0)
            }
            .font(.system(size: 12, weight: .medium))
        }
        .padding(.horizontal, 21)
        .padding(.vertical, 15)
        .background(StudyColor.page)
    }

    private var searchField: some View {
        HStack(spacing: 12) {
            Image(systemName: "magnifyingglass")
                .font(.system(size: 17, weight: .medium))
                .foregroundStyle(StudyColor.accent)
                .accessibilityHidden(true)
            TextField("搜索案名、案号、议题或条文号", text: $query)
                .textFieldStyle(.plain)
                .font(.system(size: 17))
                .foregroundStyle(StudyColor.ink)
                .focused($searchFocused)
                .accessibilityIdentifier("legal-search")
                .onSubmit(openFirstResult)
            if !query.isEmpty {
                Button {
                    query = ""
                    searchFocused = true
                } label: {
                    Image(systemName: "xmark.circle.fill")
                        .font(.system(size: 15))
                        .foregroundStyle(StudyColor.subdued)
                }
                .buttonStyle(.plain)
                .help("清空搜索")
                .accessibilityLabel("清空搜索")
            }
            Button { searchFocused = true } label: {
                Text("⌘F")
                    .font(.system(size: 11, weight: .medium, design: .monospaced))
                    .foregroundStyle(StudyColor.subdued)
                    .padding(.horizontal, 7)
                    .padding(.vertical, 4)
                    .background(StudyColor.paper, in: RoundedRectangle(cornerRadius: 5))
            }
            .buttonStyle(PressStyle())
            .keyboardShortcut("f", modifiers: .command)
            .help("聚焦搜索框")
            .accessibilityLabel("聚焦搜索框")
        }
        .padding(.horizontal, 13)
        .frame(height: 46)
        .background(StudyColor.card, in: RoundedRectangle(cornerRadius: 9))
        .overlay {
            RoundedRectangle(cornerRadius: 9)
                .strokeBorder(searchFocused ? StudyColor.accent : StudyColor.line, lineWidth: 1)
                .allowsHitTesting(false)
        }
    }

    private var usptoDecisionMenu: some View {
        Menu {
            Section("在浏览器登录 USPTO.gov 后，按案号或关键词查询") {
                usptoDecisionLink("Trials Decisions｜IPR、PGR 等程序的裁决", path: "trials/decisions")
                usptoDecisionLink("Appeals Decisions｜专利申请驳回上诉等裁决", path: "appeals")
                usptoDecisionLink("Interference Decisions｜专利优先权争议裁决", path: "interferences")
            }
        } label: {
            Label("查询 USPTO 公开裁决", systemImage: "arrow.up.right.square")
        }
        .menuStyle(.borderedButton)
        .controlSize(.large)
        .fixedSize()
        .help("用默认浏览器打开 USPTO Open Data Portal")
    }

    private func usptoDecisionLink(_ title: String, path: String) -> some View {
        Button(title) {
            if let url = URL(string: "https://data.uspto.gov/ptab/\(path)") {
                openURL(url)
            }
        }
    }

    private var resultPane: some View {
        VStack(spacing: 0) {
            if request.query.isEmpty {
                let results = library.browse(region: region, kind: kind)
                resultList(results, total: results.count, browsing: true)
            } else if let response {
                resultList(response.results, total: response.total, browsing: false)
            } else if failedJob == job {
                VStack(spacing: 9) {
                    ContentUnavailableView(
                        "无法读取搜索结果", systemImage: "exclamationmark.triangle",
                        description: Text("可清空搜索浏览馆藏，或重试检索。")
                    )
                    Button("重试") { retry += 1 }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                VStack(spacing: 11) {
                    ProgressView().controlSize(.small)
                    Text("正在搜索原文与索引")
                        .font(.system(size: 13))
                        .foregroundStyle(StudyColor.subdued)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .background(StudyColor.card)
    }

    @ViewBuilder
    private func resultList(_ results: [LegalSearchResult], total: Int, browsing: Bool) -> some View {
        HStack {
            Text(browsing ? "已收录资料" : "搜索结果")
                .font(.system(size: 14, weight: .semibold))
                .foregroundStyle(StudyColor.ink)
                .accessibilityAddTraits(.isHeader)
            Spacer()
            Text("\(total) 条")
                .font(.system(size: 12).monospacedDigit())
                .foregroundStyle(StudyColor.subdued)
        }
        .padding(.horizontal, 17)
        .frame(height: 43)
        Divider()
        if results.isEmpty {
            ContentUnavailableView(
                browsing ? "此筛选下暂无资料" : "没有匹配结果",
                systemImage: "magnifyingglass",
                description: Text(browsing ? "试试其他法域或资料类型。" : "试试更短的关键词、英文术语或完整条文号。")
            )
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else {
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(spacing: 5) {
                        Color.clear.frame(height: 0).id("results-top")
                        ForEach(results) { result in
                            resultRow(result)
                        }
                        if !browsing && results.count < total {
                            if failedJob == job {
                                Button("加载更多失败，重试") { retry += 1 }
                                    .padding(.vertical, 8)
                            } else if results.count < job.limit {
                                ProgressView().controlSize(.small).padding(.vertical, 8)
                            } else {
                                Button("显示更多结果") {
                                    nextPage = SearchJob(request: request, limit: job.limit + pageSize, retry: retry)
                                }
                                .padding(.vertical, 8)
                            }
                        }
                    }
                    .padding(.horizontal, 9)
                    .padding(.bottom, 10)
                }
                .onChange(of: request) { _, _ in proxy.scrollTo("results-top", anchor: .top) }
                .onChange(of: selected?.id) { _, id in
                    if let id, results.contains(where: { $0.id == id }) { proxy.scrollTo(id) }
                }
            }
        }
    }

    private func resultRow(_ result: LegalSearchResult) -> some View {
        let isSelected = selected?.id == result.id
        let opensOnline = result.document == nil && result.officialURL != nil
        return Button { select(result) } label: {
            HStack(alignment: .top, spacing: 9) {
                VStack(alignment: .leading, spacing: 5) {
                    HStack(spacing: 6) {
                        Text(result.kind.rawValue)
                            .fontWeight(.semibold)
                            .foregroundStyle(StudyColor.accent)
                        Text(result.region.rawValue)
                        if let anchor = result.anchor {
                            Text("PDF 第 \(anchor.page) 页")
                        } else if opensOnline {
                            Text(result.opensCatalogueOnly ? "官方目录" : "官方在线")
                        }
                    }
                    .font(.system(size: 11))
                    .foregroundStyle(StudyColor.subdued)

                    Text(result.title)
                        .font(.system(size: 14, weight: .semibold))
                        .foregroundStyle(StudyColor.ink)
                        .lineLimit(2)

                    if !result.citation.isEmpty && result.citation != result.title {
                        Text(result.citation)
                            .font(.system(size: 12, weight: .medium))
                            .foregroundStyle(StudyColor.subdued)
                            .lineLimit(2)
                    }
                    if !result.snippet.isEmpty {
                        Text(result.snippet)
                            .font(.system(size: 12))
                            .foregroundStyle(StudyColor.subdued)
                            .lineLimit(2)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)

                Image(systemName: opensOnline ? "arrow.up.right" : "chevron.right")
                    .font(.system(size: 10, weight: .semibold))
                    .foregroundStyle(StudyColor.accent)
                    .padding(.top, 3)
                    .accessibilityHidden(true)
            }
            .padding(.horizontal, 9)
            .padding(.vertical, 9)
            .background(isSelected ? StudyColor.soft : Color.clear, in: RoundedRectangle(cornerRadius: 7))
            .contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        .multilineTextAlignment(.leading)
        .accessibilityAddTraits(isSelected ? .isSelected : [])
        .accessibilityHint(opensOnline ? result.onlineActionTitle : "在右侧打开原文")
    }

    @ViewBuilder
    private var readingPane: some View {
        if let selected {
            VStack(spacing: 0) {
                readingHeader(selected)
                Divider()
                if let document = selected.document {
                    OriginalReadingView(document: document, anchor: selected.anchor,
                                        navigationRevision: navigationRevision)
                } else if let url = selected.officialURL {
                    VStack(spacing: 12) {
                        Image(systemName: "arrow.up.right.square")
                            .font(.system(size: 27))
                            .foregroundStyle(StudyColor.accent)
                        Text(selected.opensCatalogueOnly ? "官方目录提供此裁决的引文" : "此资料的原文由官方站点提供")
                            .font(.system(size: 15, weight: .semibold))
                            .foregroundStyle(StudyColor.ink)
                        if selected.onlineLinks.count > 1 {
                            ForEach(selected.onlineLinks) { link in
                                Link(link.label, destination: link.url)
                            }
                        } else {
                            Link(selected.onlineActionTitle, destination: url)
                        }
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else {
                    ContentUnavailableView("暂无原文", systemImage: "doc.text.magnifyingglass")
                }
            }
            .background(StudyColor.paper)
        } else {
            VStack(spacing: 12) {
                Image(systemName: "doc.text.magnifyingglass")
                    .font(.system(size: 31, weight: .regular))
                    .foregroundStyle(StudyColor.accent)
                    .accessibilityHidden(true)
                Text("选择一条结果查看英文原文")
                    .font(.system(size: 19, weight: .semibold))
                    .foregroundStyle(StudyColor.ink)
                if request.query.isEmpty {
                    HStack(spacing: 9) {
                        ForEach(starterTopics, id: \.self) { topic in
                            Button {
                                region = nil
                                kind = nil
                                query = topic
                                searchFocused = true
                            } label: {
                                Pill(text: topic)
                            }
                            .buttonStyle(PressStyle())
                            .accessibilityLabel("搜索\(topic)")
                        }
                    }
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(StudyColor.paper)
        }
    }

    private func readingHeader(_ result: LegalSearchResult) -> some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack(alignment: .top, spacing: 10) {
                Text(result.title)
                    .font(.system(size: 18, weight: .semibold))
                    .foregroundStyle(StudyColor.ink)
                    .lineLimit(2)
                    .accessibilityAddTraits(.isHeader)
                    .frame(maxWidth: .infinity, alignment: .leading)

                if !result.relations.isEmpty {
                    Menu {
                        ForEach(result.relations) { relation in
                            Button("\(relation.label) · \(relation.title)") {
                                if let target = library.result(id: relation.resultID) { select(target) }
                            }
                        }
                    } label: {
                        Label("相关资料", systemImage: "link")
                    }
                    .fixedSize()
                }
                if result.document != nil, let url = result.officialURL {
                    Link(destination: url) {
                        Image(systemName: "arrow.up.right")
                            .font(.system(size: 12, weight: .semibold))
                            .foregroundStyle(StudyColor.accent)
                            .padding(5)
                    }
                    .help("打开官方来源")
                    .accessibilityLabel("打开官方来源")
                }
            }

            let metadata = [result.citation == result.title ? "" : result.citation,
                            result.document == nil ? result.subtitle : ""]
                .filter { !$0.isEmpty }.joined(separator: "  ·  ")
            if !metadata.isEmpty {
                Text(metadata)
                    .font(.system(size: 12))
                    .foregroundStyle(StudyColor.subdued)
                    .lineLimit(3)
                    .textSelection(.enabled)
            }
            if !result.onlineLinks.isEmpty, !result.snippet.isEmpty {
                Text(result.snippet)
                    .font(.system(size: 12))
                    .foregroundStyle(StudyColor.subdued)
                    .textSelection(.enabled)
            }
            if let summary = result.summary, !summary.isEmpty {
                Text(summary)
                    .font(.system(size: 12))
                    .foregroundStyle(StudyColor.ink)
                    .textSelection(.enabled)
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(StudyColor.card)
    }

    private func select(_ result: LegalSearchResult) {
        pendingOpen = nil
        selected = result
        navigationRevision += 1
        if result.document == nil, let url = result.officialURL { openURL(url) }
    }

    private func openFirstResult() {
        guard !request.query.isEmpty else { return }
        if let first = response?.results.first {
            select(first)
        } else if response == nil && failedJob != job {
            pendingOpen = request
        }
    }

    @MainActor
    private func run(_ activeJob: SearchJob) async {
        guard !Task.isCancelled, activeJob == job else { return }
        let requested = activeJob.request
        guard !requested.query.isEmpty else {
            snapshot = nil
            failedJob = nil
            return
        }
        do {
            if snapshot?.request != requested { try await Task.sleep(for: .milliseconds(150)) }
            let result = try await library.search(requested.query, region: requested.region,
                                                  kind: requested.kind, limit: activeJob.limit)
            try Task.checkCancellation()
            guard activeJob == job else { return }
            snapshot = SearchSnapshot(request: requested, response: result)
            failedJob = nil
            if pendingOpen == requested {
                pendingOpen = nil
                if let first = result.results.first { select(first) }
            }
        } catch is CancellationError {
            return
        } catch {
            guard !Task.isCancelled, activeJob == job else { return }
            failedJob = activeJob
            pendingOpen = nil
        }
    }
}
