#!/usr/bin/env python3
"""Build a self-contained offline HTML reader for the patent library.

Uses only the Python 3.8+ standard library. Run from the repository root:

    python3 -B Scripts/build_html_reader.py
    python3 -B Scripts/build_html_reader.py --check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Data"
OUTPUT = ROOT / "Web" / "index.html"
MERGED_JSONL = DATA / "exports" / "all_cases_merged.jsonl"
TOPICS_PATH = DATA / "schema" / "topics.json"
TAXONOMY_PATH = DATA / "schema" / "taxonomy.json"
FULLTEXT_MANIFEST = DATA / "fulltext" / "manifest.json"
DOCS_DIR = ROOT / "Web" / "docs"
CASE_FILES = (DATA / "cases" / "cn.json", DATA / "cases" / "us.json", DATA / "cases" / "eu.json")
DOCUMENTS_PATH = ROOT / "Content" / "Documents.txt"
INDEX_PATH = ROOT / "Content" / "Originals" / "Index.json"
PTAB_PATH = ROOT / "Content" / "PTAB Links" / "decisions.json"
PTAB_PAGE = "Content/PTAB Links/index.html"
SIZE_LIMIT = 8 * 1024 * 1024
JURISDICTION_LABELS = {
    "CN": "中国",
    "US": "美国",
    "EU": "欧洲专利局",
    "UPC": "统一专利法院",
}
RECORD_FIELDS = (
    "id",
    "jurisdiction",
    "authority",
    "procedure",
    "caseNumber",
    "titleZh",
    "titleOrig",
    "decisionDate",
    "status",
    "topics",
    "legalBasis",
    "summaryZh",
    "headnoteOrig",
    "officialUrl",
    "verifiedOn",
    "relatedIds",
    "authorityKind",
    "authorityId",
    "procedureId",
    "documentType",
    "taxonomyPath",
    "effectLevel",
    "outcome",
    "patentType",
    "collectionMethod",
    "year",
    "ipcField",
)


class ReaderError(Exception):
    """Raised when source files cannot produce a reader."""


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ReaderError(f"缺少文件：{path.relative_to(ROOT)}") from error
    except json.JSONDecodeError as error:
        raise ReaderError(f"{path.relative_to(ROOT)} 不是合法 JSON：{error}") from error


def load_jsonl(path):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError as error:
        raise ReaderError(f"缺少文件：{path.relative_to(ROOT)}") from error
    records = []
    for index, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as error:
            raise ReaderError(f"{path.relative_to(ROOT)} 第 {index} 行不是合法 JSON：{error}") from error
    return records


def load_curated_ids():
    ids = []
    seen = set()
    for path in CASE_FILES:
        payload = load_json(path)
        cases = payload.get("cases") if isinstance(payload, dict) else payload
        if not isinstance(cases, list):
            raise ReaderError(f"{path.relative_to(ROOT)} 缺少 cases 数组")
        for record in cases:
            case_id = record.get("id")
            if not isinstance(case_id, str) or not case_id:
                raise ReaderError(f"{path.relative_to(ROOT)} 含无效案件 ID")
            if case_id in seen:
                raise ReaderError(f"精选案件 ID 重复：{case_id}")
            seen.add(case_id)
            ids.append(case_id)
    return seen


def load_documents():
    documents = []
    for line in DOCUMENTS_PATH.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("|")
        if len(parts) != 5:
            raise ReaderError(f"Documents.txt 行格式无效：{line}")
        doc_id, title, issuer, edition, urls = parts
        official_urls = [item.strip() for item in urls.split("~") if item.strip()]
        documents.append(
            {
                "id": doc_id,
                "title": title,
                "issuer": issuer,
                "edition": edition,
                "officialUrls": official_urls,
                "pageCount": None,
                "githubUrl": None,
            }
        )

    index = load_json(INDEX_PATH)
    by_id = {item["id"]: item for item in index.get("documents", [])}
    for document in documents:
        indexed = by_id.get(document["id"])
        if not indexed:
            continue
        document["pageCount"] = indexed.get("pageCount")
        publisher_urls = indexed.get("publisherURLs") or []
        for url in publisher_urls:
            if url not in document["officialUrls"]:
                document["officialUrls"].append(url)
            if "github.com" in url and document["githubUrl"] is None:
                document["githubUrl"] = url
        for url in document["officialUrls"]:
            if "github.com" in url and document["githubUrl"] is None:
                document["githubUrl"] = url
    if len(documents) != 34:
        raise ReaderError(f"Documents.txt 应列出 34 份 PDF，实际为 {len(documents)}")
    guidance_path = DATA / "catalogs" / "official_guidance.json"
    if guidance_path.is_file():
        guidance = load_json(guidance_path)
        known = {item["id"] for item in documents}
        issuers = {"US": "USPTO", "EU": "EPO", "UPC": "Unified Patent Court", "CN": "CNIPA"}
        for item in guidance.get("items") or []:
            if item["id"] in known or item.get("inContentDocuments"):
                continue
            documents.append(
                {
                    "id": item["id"],
                    "title": item.get("titleZh") or item.get("titleOrig") or item["id"],
                    "issuer": issuers.get(item.get("jurisdiction"), item.get("jurisdiction") or ""),
                    "edition": item.get("version") or "",
                    "officialUrls": [item["officialUrl"]] if item.get("officialUrl") else [],
                    "pageCount": None,
                    "githubUrl": None,
                }
            )
    points_path = DATA / "catalogs" / "cn_decision_points.json"
    if points_path.is_file():
        points = load_json(points_path)
        known = {item["id"] for item in documents}
        for source in points.get("sources") or []:
            doc_id = f"cn-decision-points-{source['year']}"
            if doc_id in known:
                continue
            official = source.get("officialUrl") or ""
            documents.append(
                {
                    "id": doc_id,
                    "title": f"{source['year']}年度专利复审无效典型案件决定要点汇编",
                    "issuer": "CNIPA",
                    "edition": source.get("source") or source.get("publishedOn") or "",
                    "officialUrls": [official] if official.startswith("http") else [],
                    "pageCount": None,
                    "githubUrl": None,
                }
            )
    return documents


def load_ptab():
    payload = load_json(PTAB_PATH)
    decisions = payload.get("decisions")
    if not isinstance(decisions, list):
        raise ReaderError("Content/PTAB Links/decisions.json 缺少 decisions 数组")
    sources = []
    for item in payload.get("sources") or []:
        url = item.get("url")
        label = item.get("label")
        if isinstance(url, str) and isinstance(label, str):
            sources.append({"url": url, "label": label})
    archived = sum(1 for item in decisions if item.get("archived"))
    return {
        "snapshotDate": payload.get("snapshotDate"),
        "recordCount": len(decisions),
        "archivedCount": archived,
        "localPath": "../" + PTAB_PAGE.replace(" ", "%20"),
        "sources": sources,
    }


def compact_record(record, curated_ids):
    missing = [field for field in RECORD_FIELDS if field not in record]
    if missing:
        raise ReaderError(f"{record.get('id', '<unknown>')} 缺少字段：{', '.join(missing)}")
    compacted = {field: record[field] for field in RECORD_FIELDS}
    compacted["sourceType"] = "curated" if record["id"] in curated_ids else "catalog"
    compacted["jurisdictionZh"] = JURISDICTION_LABELS.get(record["jurisdiction"], record["jurisdiction"])
    return compacted


def collect_payload():
    curated_ids = load_curated_ids()
    topics_file = load_json(TOPICS_PATH)
    topics = topics_file.get("topics")
    if not isinstance(topics, list) or not topics:
        raise ReaderError("Data/schema/topics.json 缺少 topics 数组")
    merged = load_jsonl(MERGED_JSONL)
    records = [compact_record(record, curated_ids) for record in merged]
    ids = [record["id"] for record in records]
    if len(ids) != len(set(ids)):
        raise ReaderError("合并主库含重复 ID")
    missing_curated = sorted(curated_ids - set(ids))
    if missing_curated:
        raise ReaderError("精选案件未进入合并主库：" + ", ".join(missing_curated[:8]))

    counts = {
        "records": len(records),
        "curated": sum(1 for record in records if record["sourceType"] == "curated"),
        "catalog": sum(1 for record in records if record["sourceType"] == "catalog"),
        "CN": sum(1 for record in records if record["jurisdiction"] == "CN"),
        "US": sum(1 for record in records if record["jurisdiction"] == "US"),
        "EU": sum(1 for record in records if record["jurisdiction"] == "EU"),
        "UPC": sum(1 for record in records if record["jurisdiction"] == "UPC"),
        "documents": 34,
    }
    verified = sorted({record["verifiedOn"] for record in records})
    return {
        "title": "美欧专利法规与判例库 · 离线阅读",
        "verifiedOn": verified[-1] if verified else "",
        "counts": counts,
        "topics": [
            {
                "id": topic["id"],
                "titleZh": topic["titleZh"],
                "titleEn": topic["titleEn"],
                "aliasesZh": topic.get("aliasesZh") or [],
            }
            for topic in topics
        ],
        "records": records,
        "documents": load_documents(),
        "ptab": load_ptab(),
        "jurisdictionLabels": JURISDICTION_LABELS,
        "taxonomy": load_json(TAXONOMY_PATH),
        "fulltext": load_fulltext_index(),
    }


def load_fulltext_index():
    if not FULLTEXT_MANIFEST.is_file():
        return {"documents": []}
    manifest = load_json(FULLTEXT_MANIFEST)
    documents = []
    for item in manifest.get("documents") or []:
        documents.append(
            {
                "id": item["id"],
                "title": item.get("title") or item["id"],
                "kind": item.get("kind"),
                "method": item.get("method"),
                "pages": item.get("pages"),
                "href": f"docs/{item['id']}.html",
            }
        )
    return {"documents": documents}


def embed_json(payload):
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        text.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_html(payload):
    data = embed_json(payload)
    counts = payload["counts"]
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>{payload["title"]}</title>
<style>
  :root {{
    color-scheme: light;
    --page: #f3f0e8;
    --card: #fffef9;
    --paper: #f5f2e9;
    --ink: #202c27;
    --muted: #536259;
    --line: #daddd0;
    --accent: #285943;
    --soft: #e7efe3;
    --header: #172b24;
    --gold: #dfc990;
    font: 16px/1.55 system-ui, -apple-system, "PingFang SC", "Noto Sans SC", sans-serif;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--page); color: var(--ink); }}
  button, input, select {{ font: inherit; }}
  a {{ color: var(--accent); text-underline-offset: .16em; }}
  :focus-visible {{ outline: 3px solid #3d7a5c; outline-offset: 2px; }}
  .masthead {{ background: var(--header); color: #f7f4ea; }}
  .wrap {{ width: min(1180px, calc(100% - 32px)); margin: 0 auto; }}
  .masthead .wrap {{ padding: 28px 0 24px; }}
  h1, h2, h3, p {{ margin: 0; }}
  h1 {{ font-size: clamp(26px, 4vw, 40px); line-height: 1.2; }}
  .eyebrow {{ color: var(--gold); font-size: 13px; margin-bottom: 8px; }}
  .intro {{ margin-top: 10px; color: #d5ddd6; max-width: 46em; }}
  .stats {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }}
  .stats span {{ background: #234036; border-radius: 999px; padding: 4px 10px; font-size: 12px; }}
  .panel {{ background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 16px; margin-top: -18px; }}
  .filters {{ display: grid; grid-template-columns: minmax(0, 1.6fr) repeat(4, minmax(120px, .7fr)); gap: 10px; }}
  label {{ display: flex; flex-direction: column; gap: 6px; font-size: 13px; font-weight: 650; }}
  input, select {{
    width: 100%; min-height: 42px; border: 1px solid #b7c0b4; border-radius: 8px;
    padding: 8px 10px; background: #fff; color: var(--ink);
  }}
  .layout {{ display: grid; grid-template-columns: minmax(220px, 280px) minmax(0, 340px) minmax(0, 1fr); gap: 16px; margin: 18px 0 28px; }}
  .tree {{ background: var(--card); border: 1px solid var(--line); border-radius: 14px; min-width: 0; padding: 12px; max-height: 78vh; overflow: auto; }}
  .tree h2 {{ font-size: 15px; margin: 0 0 8px; }}
  .tree details {{ margin: 2px 0 2px 8px; }}
  .tree button {{ border: 0; background: transparent; color: inherit; cursor: pointer; text-align: left; padding: 2px 0; }}
  .tree button[aria-current="true"] {{ color: var(--accent); font-weight: 700; }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }}
  .chips button {{ border: 1px solid var(--line); background: var(--paper); border-radius: 999px; padding: 4px 10px; cursor: pointer; }}
  .chips button[aria-pressed="true"] {{ background: var(--soft); border-color: var(--accent); }}
  .list, .detail, .section {{ background: var(--card); border: 1px solid var(--line); border-radius: 14px; min-width: 0; }}
  .list-head, .section h2 {{ padding: 14px 16px; border-bottom: 1px solid var(--line); font-size: 16px; }}
  .results {{ list-style: none; margin: 0; padding: 8px; max-height: 72vh; overflow: auto; }}
  .results button {{
    width: 100%; text-align: left; border: 0; background: transparent; border-radius: 10px;
    padding: 10px; cursor: pointer; color: inherit;
  }}
  .results button[aria-current="true"] {{ background: var(--soft); }}
  .meta {{ color: var(--muted); font-size: 12px; display: flex; flex-wrap: wrap; gap: 6px 10px; overflow-wrap: anywhere; }}
  .results h3 {{ font-size: 14px; margin: 4px 0; overflow-wrap: anywhere; }}
  .detail {{ padding: 18px 20px 24px; min-height: 420px; }}
  .detail h2 {{ font-size: 24px; line-height: 1.3; overflow-wrap: anywhere; }}
  .detail a, .doc a, .source a {{ overflow-wrap: anywhere; }}
  .orig {{ color: var(--accent); margin-top: 6px; }}
  .grid {{ display: grid; grid-template-columns: 88px minmax(0, 1fr); gap: 6px 10px; margin: 16px 0; }}
  .grid dt {{ color: var(--muted); font-size: 13px; }}
  .grid dd {{ margin: 0; }}
  .block {{ margin-top: 14px; }}
  .block h3 {{ font-size: 13px; color: var(--accent); margin-bottom: 6px; }}
  .empty {{ padding: 28px 16px; color: var(--muted); }}
  .section {{ margin-bottom: 18px; }}
  .section .body {{ padding: 8px 16px 16px; }}
  .doc, .source {{ display: flex; justify-content: space-between; gap: 12px; padding: 10px 0; border-top: 1px solid var(--line); min-width: 0; }}
  .doc > div, .source > span {{ min-width: 0; overflow-wrap: anywhere; }}
  .doc:first-child, .source:first-child {{ border-top: 0; }}
  .note {{ color: var(--muted); font-size: 13px; margin-top: 8px; }}
  footer {{ color: var(--muted); font-size: 12px; padding: 0 0 28px; }}
  @media (max-width: 900px) {{
    .filters, .layout {{ grid-template-columns: minmax(0, 1fr); }}
    .tree {{ max-height: 36vh; }}
    .results {{ max-height: 46vh; }}
    .doc, .source {{ flex-direction: column; }}
  }}
</style>
</head>
<body>
<header class="masthead">
  <div class="wrap">
    <p class="eyebrow">离线 HTML 阅读 · 数据核对至 {payload["verifiedOn"]}</p>
    <h1>美欧专利法规与判例库</h1>
    <p class="intro">本页把仓库中的精选无效与复审案件、合并主库、34 份法规与指南 PDF 入口，以及既有 PTAB 目录集中到一个可双击打开的文件。中文摘要只作检索辅助，案件内容以官方原文为准。打开官方链接需要联网。</p>
    <div class="stats">
      <span>合并记录 {counts["records"]} 条</span>
      <span>精选 {counts["curated"]} 条</span>
      <span>目录 {counts["catalog"]} 条</span>
      <span>中国 {counts["CN"]}</span>
      <span>美国 {counts["US"]}</span>
      <span>欧洲专利局 {counts["EU"]}</span>
      <span>统一专利法院 {counts["UPC"]}</span>
    </div>
  </div>
</header>
<main class="wrap">
  <section class="panel" aria-label="检索与筛选">
    <div class="filters">
      <label>关键词、案号或议题
        <input id="query" type="search" placeholder="例如：充分公开、G 1/24、第581892号" autocomplete="off">
      </label>
      <label>法域
        <select id="jurisdiction">
          <option value="">全部</option>
          <option value="CN">中国</option>
          <option value="US">美国</option>
          <option value="EU">欧洲专利局</option>
          <option value="UPC">统一专利法院</option>
        </select>
      </label>
      <label>来源类型
        <select id="sourceType">
          <option value="">全部</option>
          <option value="curated">精选案件</option>
          <option value="catalog">目录记录</option>
        </select>
      </label>
      <label>议题
        <select id="topic"><option value="">全部议题</option></select>
      </label>
      <label>排序
        <select id="sort">
          <option value="date-desc">决定日从新到旧</option>
          <option value="date-asc">决定日从旧到新</option>
        </select>
      </label>
    </div>
    <p class="note" id="count">正在载入内嵌数据…</p>
  </section>

  <div class="chips" id="tag-chips" aria-label="标签筛选"></div>

  <div class="layout">
    <aside class="tree" aria-label="分类树">
      <h2>案件分类</h2>
      <div id="case-tree"></div>
      <h2>法规与指南</h2>
      <div id="regulation-tree"></div>
    </aside>
    <section class="list" aria-label="案件列表">
      <h2 class="list-head">检索结果</h2>
      <ul class="results" id="results"></ul>
    </section>
    <article class="detail" id="detail">
      <p class="empty">选择左侧一条记录查看全部字段和官方链接。</p>
    </article>
  </div>

  <section class="section" id="documents">
    <h2>法规、指南与判例 PDF</h2>
    <div class="body">
      <p class="note">下列 34 份文件来自仓库 Content/Documents.txt 与 Content/Originals/Index.json。链接指向发布机构原件；本页不内嵌 PDF。</p>
      <div id="document-list"></div>
    </div>
  </section>

  <section class="section" id="ptab">
    <h2>PTAB 裁决目录</h2>
    <div class="body" id="ptab-body"></div>
  </section>

  <footer>
    本文件由 Scripts/build_html_reader.py 根据仓库现有数据生成，可离线打开，也可作为 GitHub Pages 的静态首页。仓库目前未启用 Pages。
  </footer>
</main>
<script id="dataset" type="application/json">{data}</script>
<script>
(function () {{
  const data = JSON.parse(document.getElementById("dataset").textContent);
  const topicsById = Object.fromEntries(data.topics.map((topic) => [topic.id, topic]));
  const recordsById = Object.fromEntries(data.records.map((record) => [record.id, record]));
  const queryEl = document.getElementById("query");
  const jurisdictionEl = document.getElementById("jurisdiction");
  const sourceEl = document.getElementById("sourceType");
  const topicEl = document.getElementById("topic");
  const sortEl = document.getElementById("sort");
  const resultsEl = document.getElementById("results");
  const detailEl = document.getElementById("detail");
  const countEl = document.getElementById("count");
  let selectedId = null;
  let pathPrefix = [];
  let tagFilters = {{ effectLevel: "", outcome: "", patentType: "", year: "", collectionMethod: "" }};
  const fulltextById = Object.fromEntries((data.fulltext.documents || []).map((item) => [item.id, item]));

  data.topics.forEach((topic) => {{
    const option = document.createElement("option");
    option.value = topic.id;
    option.textContent = topic.titleZh;
    topicEl.appendChild(option);
  }});

  function topicTitle(id) {{
    return (topicsById[id] && topicsById[id].titleZh) || id;
  }}

  function haystack(record) {{
    const topicBits = record.topics.flatMap((id) => {{
      const topic = topicsById[id];
      return topic ? [id, topic.titleZh, topic.titleEn].concat(topic.aliasesZh || []) : [id];
    }});
    return [
      record.id, record.jurisdiction, record.jurisdictionZh, record.authority, record.procedure,
      record.caseNumber, record.titleZh, record.titleOrig, record.decisionDate, record.status,
      record.summaryZh, record.headnoteOrig, record.officialUrl, record.verifiedOn
    ].concat(topicBits, record.legalBasis, record.relatedIds).join("\\n").toLowerCase();
  }}

  const indexed = data.records.map((record) => ({{ record, text: haystack(record) }}));

  function filtered() {{
    const needle = queryEl.value.trim().toLowerCase();
    const jurisdiction = jurisdictionEl.value;
    const sourceType = sourceEl.value;
    const topic = topicEl.value;
    const rows = indexed.filter((item) => {{
      const record = item.record;
      if (jurisdiction && record.jurisdiction !== jurisdiction) return false;
      if (sourceType && record.sourceType !== sourceType) return false;
      if (topic && record.topics.indexOf(topic) === -1) return false;
      if (tagFilters.effectLevel && record.effectLevel !== tagFilters.effectLevel) return false;
      if (tagFilters.outcome && record.outcome !== tagFilters.outcome) return false;
      if (tagFilters.patentType && record.patentType !== tagFilters.patentType) return false;
      if (tagFilters.year && record.year !== tagFilters.year) return false;
      if (tagFilters.collectionMethod && record.collectionMethod !== tagFilters.collectionMethod) return false;
      if (pathPrefix.length) {{
        const path = record.taxonomyPath || [];
        if (path.length < pathPrefix.length) return false;
        for (let i = 0; i < pathPrefix.length; i += 1) {{
          if (path[i] !== pathPrefix[i]) return false;
        }}
      }}
      return !needle || item.text.indexOf(needle) !== -1;
    }}).map((item) => item.record);
    rows.sort((left, right) => {{
      if (left.decisionDate === right.decisionDate) return left.id.localeCompare(right.id);
      return sortEl.value === "date-asc"
        ? left.decisionDate.localeCompare(right.decisionDate)
        : right.decisionDate.localeCompare(left.decisionDate);
    }});
    return rows;
  }}

  function el(tag, attrs, children) {{
    const node = document.createElement(tag);
    Object.entries(attrs || {{}}).forEach(([key, value]) => {{
      if (key === "text") node.textContent = value;
      else if (key === "html") node.innerHTML = value;
      else node.setAttribute(key, value);
    }});
    (children || []).forEach((child) => node.appendChild(child));
    return node;
  }}

  function renderList(rows) {{
    resultsEl.replaceChildren();
    if (!rows.length) {{
      resultsEl.appendChild(el("li", {{ class: "empty", text: "没有匹配结果。试试其他法域、来源或更短的关键词。" }}));
      return;
    }}
    rows.forEach((record) => {{
      const button = el("button", {{ type: "button" }});
      if (record.id === selectedId) button.setAttribute("aria-current", "true");
      button.appendChild(el("div", {{ class: "meta" }}, [
        el("span", {{ text: record.jurisdictionZh }}),
        el("span", {{ text: record.sourceType === "curated" ? "精选案件" : "目录记录" }}),
        el("span", {{ text: record.decisionDate }})
      ]));
      button.appendChild(el("h3", {{ text: record.titleZh }}));
      button.appendChild(el("div", {{ class: "meta", text: record.caseNumber }}));
      button.addEventListener("click", () => {{
        selectedId = record.id;
        render();
      }});
      resultsEl.appendChild(el("li", {{}}, [button]));
    }});
  }}

  function addLink(parent, url, label) {{
    if (!url || !/^https?:\\/\\//i.test(url)) return;
    const link = el("a", {{ href: url, target: "_blank", rel: "noopener noreferrer", text: label || url }});
    parent.appendChild(link);
  }}

  function renderDetail(record) {{
    detailEl.replaceChildren();
    if (!record) {{
      detailEl.appendChild(el("p", {{ class: "empty", text: "选择左侧一条记录查看全部字段和官方链接。" }}));
      return;
    }}
    detailEl.appendChild(el("h2", {{ text: record.titleZh }}));
    if (record.titleOrig && record.titleOrig !== record.titleZh) {{
      detailEl.appendChild(el("p", {{ class: "orig", text: record.titleOrig }}));
    }}
    const grid = el("dl", {{ class: "grid" }});
    [
      ["记录 ID", record.id],
      ["法域", record.jurisdictionZh + "（" + record.jurisdiction + "）"],
      ["来源类型", record.sourceType === "curated" ? "精选案件" : "目录记录"],
      ["机构", record.authority],
      ["程序", record.procedure],
      ["案号", record.caseNumber],
      ["决定日", record.decisionDate],
      ["状态", record.status],
      ["议题", record.topics.map(topicTitle).join(" · ")],
      ["核对日期", record.verifiedOn],
      ["分类路径", (record.taxonomyPath || []).join(" / ")],
      ["效力层级", record.effectLevel || ""],
      ["结果", record.outcome || ""],
      ["专利类型", record.patentType || ""],
      ["年份", record.year || ""]
    ].forEach(([label, value]) => {{
      grid.appendChild(el("dt", {{ text: label }}));
      grid.appendChild(el("dd", {{ text: value }}));
    }});
    detailEl.appendChild(grid);

    const basis = el("div", {{ class: "block" }});
    basis.appendChild(el("h3", {{ text: "法律依据" }}));
    record.legalBasis.forEach((item) => basis.appendChild(el("p", {{ text: item }})));
    detailEl.appendChild(basis);

    const summary = el("div", {{ class: "block" }});
    summary.appendChild(el("h3", {{ text: "中文摘要" }}));
    summary.appendChild(el("p", {{ text: record.summaryZh }}));
    detailEl.appendChild(summary);

    const headnote = el("div", {{ class: "block" }});
    headnote.appendChild(el("h3", {{ text: "原文要旨" }}));
    headnote.appendChild(el("p", {{ text: record.headnoteOrig }}));
    detailEl.appendChild(headnote);

    const official = el("div", {{ class: "block" }});
    official.appendChild(el("h3", {{ text: "官方来源" }}));
    addLink(official, record.officialUrl, record.officialUrl);
    const fulltext = fulltextById[record.id];
    if (fulltext) {{
      official.appendChild(document.createTextNode(" · "));
      official.appendChild(el("a", {{ href: fulltext.href, text: "阅读全文" }}));
    }}
    detailEl.appendChild(official);

    if (record.relatedIds.length) {{
      const related = el("div", {{ class: "block" }});
      related.appendChild(el("h3", {{ text: "相关案件" }}));
      record.relatedIds.forEach((id) => {{
        const target = recordsById[id];
        if (!target) {{
          related.appendChild(el("p", {{ text: id }}));
          return;
        }}
        const button = el("button", {{ type: "button", text: target.caseNumber + " · " + target.titleZh }});
        button.addEventListener("click", () => {{
          selectedId = target.id;
          queryEl.value = "";
          jurisdictionEl.value = "";
          sourceEl.value = "";
          topicEl.value = "";
          render();
        }});
        related.appendChild(button);
        related.appendChild(document.createElement("br"));
      }});
      detailEl.appendChild(related);
    }}
  }}

  function render() {{
    const rows = filtered();
    countEl.textContent = "当前结果 " + rows.length + " 条，合并主库共 " + data.counts.records + " 条。";
    if (!rows.some((record) => record.id === selectedId)) {{
      selectedId = rows.length ? rows[0].id : null;
    }}
    renderList(rows);
    renderDetail(selectedId ? recordsById[selectedId] : null);
  }}

  function renderDocuments() {{
    const root = document.getElementById("document-list");
    data.documents.forEach((doc) => {{
      const row = el("div", {{ class: "doc" }});
      const info = el("div");
      info.appendChild(el("strong", {{ text: doc.title }}));
      const meta = [doc.issuer, doc.edition];
      if (doc.pageCount) meta.push(doc.pageCount + " 页");
      info.appendChild(el("div", {{ class: "meta", text: meta.join(" · ") }}));
      const links = el("div");
      (doc.officialUrls || []).forEach((url, index) => {{
        if (index) links.appendChild(document.createTextNode(" · "));
        addLink(links, url, index === 0 ? "官方原件" : "备用链接");
      }});
      if (doc.githubUrl) {{
        links.appendChild(document.createTextNode(" · "));
        addLink(links, doc.githubUrl, "GitHub");
      }}
      const fulltext = fulltextById[doc.id];
      if (fulltext) {{
        links.appendChild(document.createTextNode(" · "));
        links.appendChild(el("a", {{ href: fulltext.href, text: "阅读全文" }}));
      }}
      row.appendChild(info);
      row.appendChild(links);
      root.appendChild(row);
    }});
  }}

  function renderPtab() {{
    const root = document.getElementById("ptab-body");
    const ptab = data.ptab;
    root.appendChild(el("p", {{
      text: "仓库既有 PTAB 目录快照日期 " + (ptab.snapshotDate || "未标注") +
        "，共 " + ptab.recordCount + " 条，其中撤销指定 " + ptab.archivedCount + " 条。"
    }}));
    const local = el("p", {{ class: "block" }});
    const localLink = el("a", {{ href: ptab.localPath, text: "打开仓库内的 PTAB 独立查询页" }});
    local.appendChild(localLink);
    root.appendChild(local);
    (ptab.sources || []).forEach((source) => {{
      const row = el("div", {{ class: "source" }});
      row.appendChild(el("span", {{ text: source.label }}));
      const linkWrap = el("span");
      addLink(linkWrap, source.url, "官方入口");
      row.appendChild(linkWrap);
      root.appendChild(row);
    }});
  }}

  ["input", "change"].forEach((eventName) => {{
    [queryEl, jurisdictionEl, sourceEl, topicEl, sortEl].forEach((node) => {{
      node.addEventListener(eventName, render);
    }});
  }});

  function countFor(prefix) {{
    return data.records.filter((record) => {{
      const path = record.taxonomyPath || [];
      if (path.length < prefix.length) return false;
      return prefix.every((part, index) => path[index] === part);
    }}).length;
  }}

  function renderCaseTree(nodes, prefix, root) {{
    (nodes || []).forEach((node) => {{
      const next = prefix.concat([node.id]);
      const count = countFor(next);
      if (!count) return;
      const details = el("details");
      details.open = next.length <= 1;
      const summary = el("summary");
      const button = el("button", {{ type: "button", text: node.titleZh + "（" + count + "）" }});
      if (pathPrefix.join("/") === next.join("/")) button.setAttribute("aria-current", "true");
      button.addEventListener("click", (event) => {{
        event.preventDefault();
        pathPrefix = pathPrefix.join("/") === next.join("/") ? [] : next;
        render();
        renderTrees();
      }});
      summary.appendChild(button);
      details.appendChild(summary);
      if (node.children && node.children.length) renderCaseTree(node.children, next, details);
      root.appendChild(details);
    }});
  }}

  function renderRegulationTree() {{
    const root = document.getElementById("regulation-tree");
    root.replaceChildren();
    const docs = data.documents || [];
    (data.taxonomy.regulationTree || []).forEach((region) => {{
      const details = el("details");
      const summary = el("summary", {{ text: region.titleZh }});
      details.appendChild(summary);
      let regionCount = 0;
      (region.children || []).forEach((kind) => {{
        const matched = docs.filter((doc) => regulationKind(doc) === kind.id && regulationRegion(doc) === region.id);
        if (!matched.length) return;
        regionCount += matched.length;
        const group = el("details");
        group.appendChild(el("summary", {{ text: kind.titleZh + "（" + matched.length + "）" }}));
        matched.forEach((doc) => {{
          const fulltext = fulltextById[doc.id];
          const link = el("a", {{ href: fulltext ? fulltext.href : (doc.officialUrls[0] || "#"), text: doc.title }});
          group.appendChild(link);
          group.appendChild(document.createElement("br"));
        }});
        details.appendChild(group);
      }});
      if (regionCount) root.appendChild(details);
    }});
  }}

  function regulationRegion(doc) {{
    const issuer = (doc.issuer || "").toUpperCase();
    if (issuer.indexOf("CNIPA") !== -1 || issuer.indexOf("国家知识产权局") !== -1) return "CN";
    if (issuer.indexOf("USPTO") !== -1 || issuer.indexOf("U.S.") !== -1 || issuer.indexOf("UNITED STATES") !== -1 || issuer.indexOf("COURT") !== -1) return "US";
    if (issuer.indexOf("EPO") !== -1) return doc.id === "unitary" || doc.id === "upr" ? "UPC" : "EU";
    if (issuer.indexOf("WIPO") !== -1) return "INT";
    if (issuer.indexOf("GERMAN") !== -1 || issuer.indexOf("BUNDESPATENT") !== -1) return "DE";
    return "US";
  }}

  function regulationKind(doc) {{
    const id = doc.id;
    if (["usc35", "usc28", "epc", "paris", "pct", "patg", "frcp", "frap"].indexOf(id) !== -1) return "statute";
    if (["cfr", "epc-rules", "upr"].indexOf(id) !== -1) return "implementing-rules";
    if (id === "epo-guidelines") return "examination-guidelines";
    if (id.indexOf("mpep") !== -1 || id === "epo-case-law" || id === "wiposcope" || id === "depath") return "manual";
    return "guidance";
  }}

  function renderTagChips() {{
    const root = document.getElementById("tag-chips");
    root.replaceChildren();
    const groups = [
      ["effectLevel", data.taxonomy.tags.effectLevel],
      ["outcome", data.taxonomy.tags.outcome],
      ["patentType", data.taxonomy.tags.patentType],
      ["collectionMethod", data.taxonomy.tags.collectionMethod]
    ];
    groups.forEach(([key, items]) => {{
      (items || []).forEach((item) => {{
        const button = el("button", {{ type: "button", text: item.titleZh }});
        button.setAttribute("aria-pressed", tagFilters[key] === item.id ? "true" : "false");
        button.addEventListener("click", () => {{
          tagFilters[key] = tagFilters[key] === item.id ? "" : item.id;
          render();
          renderTagChips();
        }});
        root.appendChild(button);
      }});
    }});
  }}

  function renderTrees() {{
    const root = document.getElementById("case-tree");
    root.replaceChildren();
    renderCaseTree(data.taxonomy.caseTree, [], root);
    renderRegulationTree();
  }}

  renderDocuments();
  renderPtab();
  renderTagChips();
  renderTrees();
  render();
}})();
</script>
</body>
</html>
"""


def html_escape(value):
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_doc_page(document):
    scripts = []
    for part in document.get("parts") or []:
        path = DATA / "fulltext" / part["file"]
        if not path.is_file():
            raise ReaderError(f"缺少全文文件：{path.relative_to(ROOT)}")
        scripts.append(f'<script src="../../Data/fulltext/{html_escape(part["file"])}"></script>')
    note = ""
    if document.get("method") in {"ocr", "mixed"}:
        note = "<p>本文含 OCR 识别文本，OCR识别，以原文为准。</p>"
    source = document.get("source") or ""
    source_html = (
        f'<a href="{html_escape(source)}">{html_escape(source)}</a>'
        if source.startswith("http://") or source.startswith("https://")
        else html_escape(source)
    )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>{html_escape(document.get("title") or document["id"])}</title>
<style>
  body {{ margin: 0; background: #f3f0e8; color: #202c27; font: 16px/1.6 system-ui, sans-serif; }}
  main {{ width: min(920px, calc(100% - 32px)); margin: 24px auto 48px; overflow-wrap: anywhere; }}
  a, p, h1 {{ overflow-wrap: anywhere; }}
  a {{ color: #285943; }}
  pre {{ white-space: pre-wrap; overflow-wrap: anywhere; background: #fffef9; border: 1px solid #daddd0; border-radius: 12px; padding: 16px; }}
</style>
</head>
<body>
<main>
<p><a href="../index.html">返回目录</a></p>
<h1>{html_escape(document.get("title") or document["id"])}</h1>
<p>来源：{source_html}</p>
<p>页数：{document.get("pages") or ""} · 提取方式：{html_escape(document.get("method") or "")}</p>
{note}
<pre id="fulltext">正在载入全文…</pre>
</main>
{''.join(scripts)}
<script>
document.getElementById("fulltext").textContent = (window.__PATENT_FULLTEXT_PARTS__ || []).join("\\n\\n");
</script>
</body>
</html>
"""


def write_doc_pages():
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    expected = set()
    if FULLTEXT_MANIFEST.is_file():
        manifest = load_json(FULLTEXT_MANIFEST)
        for document in manifest.get("documents") or []:
            path = DOCS_DIR / f"{document['id']}.html"
            path.write_text(render_doc_page(document), encoding="utf-8", newline="\n")
            expected.add(path.name)
    for path in DOCS_DIR.glob("*.html"):
        if path.name not in expected:
            path.unlink()
    return expected


def check_doc_pages():
    if not FULLTEXT_MANIFEST.is_file():
        return
    manifest = load_json(FULLTEXT_MANIFEST)
    for document in manifest.get("documents") or []:
        path = DOCS_DIR / f"{document['id']}.html"
        if not path.is_file() or path.read_text(encoding="utf-8") != render_doc_page(document):
            raise ReaderError(f"Web/docs/{document['id']}.html 已过期，请重新运行 python3 -B Scripts/build_html_reader.py")


def write_output(html):
    encoded = html.encode("utf-8")
    if len(encoded) > SIZE_LIMIT:
        raise ReaderError(
            f"生成的 HTML 为 {len(encoded)} 字节，超过 {SIZE_LIMIT} 字节上限。请再压缩内嵌字段。"
        )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(html, encoding="utf-8", newline="\n")
    return len(encoded)


def main(argv=None):
    parser = argparse.ArgumentParser(description="生成或校验离线 HTML 阅读页")
    parser.add_argument("--check", action="store_true", help="若 Web/index.html 与当前数据不一致则失败")
    args = parser.parse_args(argv)

    try:
        payload = collect_payload()
        html = render_html(payload)
        encoded = html.encode("utf-8")
        if len(encoded) > SIZE_LIMIT:
            raise ReaderError(
                f"生成的 HTML 为 {len(encoded)} 字节，超过 {SIZE_LIMIT} 字节上限。请再压缩内嵌字段。"
            )
        if args.check:
            if not OUTPUT.is_file():
                raise ReaderError("缺少 Web/index.html，请先运行 python3 -B Scripts/build_html_reader.py")
            current = OUTPUT.read_text(encoding="utf-8")
            if current != html:
                raise ReaderError("Web/index.html 已过期，请重新运行 python3 -B Scripts/build_html_reader.py")
            check_doc_pages()
            print(
                f"HTML 阅读页已是最新：{OUTPUT.relative_to(ROOT)}，"
                f"{payload['counts']['records']} 条记录，{len(encoded)} 字节。"
            )
            return 0
        size = write_output(html)
        write_doc_pages()
        print(
            f"已写入 {OUTPUT.relative_to(ROOT)}："
            f"{payload['counts']['records']} 条记录"
            f"（精选 {payload['counts']['curated']}，目录 {payload['counts']['catalog']}），"
            f"{size} 字节。"
        )
        return 0
    except ReaderError as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
