#!/usr/bin/env python3
"""Validate the cross-jurisdiction case dataset and write portable exports.

Uses only the Python 3.8+ standard library. Run from the repository root:

    python3 -B Scripts/build_case_dataset.py
    python3 -B Scripts/build_case_dataset.py --check
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from taxonomy_lib import (
    TAXONOMY_FIELDS,
    TaxonomyError,
    classify_catalog,
    coverage_stats,
    load_taxonomy,
    validate_taxonomy_fields,
)


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Data"
SCHEMA_PATH = DATA / "schema" / "case.schema.json"
TOPICS_PATH = DATA / "schema" / "topics.json"
TAXONOMY_PATH = DATA / "schema" / "taxonomy.json"
CASES_DIR = DATA / "cases"
CATALOGS_DIR = DATA / "catalogs"
EXPORT_DIR = DATA / "exports"
INDEX_PATH = DATA / "INDEX.md"
DEDUP_PATH = DATA / "DEDUP_REPORT.md"
CSV_PATH = EXPORT_DIR / "cases.csv"
JSONL_PATH = EXPORT_DIR / "cases.jsonl"
MERGED_CSV_PATH = EXPORT_DIR / "all_cases_merged.csv"
MERGED_JSONL_PATH = EXPORT_DIR / "all_cases_merged.jsonl"
PTAB_CATALOG_PATH = CATALOGS_DIR / "us_ptab_catalog.json"
EPO_FULL_PATH = CATALOGS_DIR / "epo_boa_catalog.jsonl"
PTAB_PATH = CATALOGS_DIR / "us_ptab_catalog.json"
PRECEDENTS_PATH = ROOT / "Sources" / "PatentPractice" / "Resources" / "Precedents.json"
DOCUMENTS_PATH = ROOT / "Content" / "Documents.txt"
GUIDANCE_PATH = CATALOGS_DIR / "official_guidance.json"
DATASETS_PATH = CATALOGS_DIR / "open_datasets.json"
EPO_CATALOG_PATH = CATALOGS_DIR / "epo_enlarged_board.json"
CN_DECISION_POINTS_PATH = CATALOGS_DIR / "cn_decision_points.json"
CN_PENDING_PATH = CATALOGS_DIR / "cn_pending.json"
CN_OFFICIAL_PATH = CATALOGS_DIR / "cn_official_cases.json"
UPC_CATALOG_PATH = CATALOGS_DIR / "upc_revocation_catalog.json"
BATCH_BASELINE = {
    "CN": 25,
    "US": 15,
    "EU": 6,
    "UPC": 3,
    "curated": 49,
    "merged": 3469,
}

REQUIRED_FIELDS = (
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
) + TAXONOMY_FIELDS
JURISDICTIONS = ("CN", "US", "EU", "UPC")
JURISDICTION_ORDER = {name: index for index, name in enumerate(JURISDICTIONS)}
JURISDICTION_LABELS = {
    "CN": "中国",
    "US": "美国",
    "EU": "欧洲专利局",
    "UPC": "统一专利法院",
}
ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_PATTERN = re.compile(r"^(\d{4})(?:-(\d{2})-(\d{2}))?$")
CASE_FILES = ("cn.json", "us.json", "eu.json")


class DatasetError(Exception):
    """Raised when source JSON fails validation."""


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise DatasetError(f"缺少文件：{path.relative_to(ROOT)}") from error
    except json.JSONDecodeError as error:
        raise DatasetError(f"{path.relative_to(ROOT)} 不是合法 JSON：{error}") from error


def require_iso_date(value, location, allow_year_only):
    if not isinstance(value, str) or not DATE_PATTERN.fullmatch(value):
        expected = "YYYY-MM-DD 或 YYYY" if allow_year_only else "YYYY-MM-DD"
        raise DatasetError(f"{location} 日期格式应为 {expected}，实际为 {value!r}")
    year, month, day = DATE_PATTERN.fullmatch(value).groups()
    if month is None:
        if not allow_year_only:
            raise DatasetError(f"{location} 日期格式应为 YYYY-MM-DD，实际为 {value!r}")
        return
    try:
        date(int(year), int(month), int(day))
    except ValueError as error:
        raise DatasetError(f"{location} 不是有效日期：{value}") from error


def require_url(value, location):
    if not isinstance(value, str):
        raise DatasetError(f"{location} 必须是字符串 URL")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise DatasetError(f"{location} 必须是 http:// 或 https:// URL，实际为 {value!r}")


def require_nonempty_string(value, location):
    if not isinstance(value, str) or not value.strip():
        raise DatasetError(f"{location} 必须是非空字符串")


def require_string_list(value, location, allow_empty):
    if not isinstance(value, list):
        raise DatasetError(f"{location} 必须是数组")
    if not allow_empty and not value:
        raise DatasetError(f"{location} 不能为空数组")
    seen = set()
    for index, item in enumerate(value):
        require_nonempty_string(item, f"{location}[{index}]")
        if item in seen:
            raise DatasetError(f"{location} 含重复项：{item}")
        seen.add(item)


def load_topics():
    payload = load_json(TOPICS_PATH)
    topics = payload.get("topics")
    if not isinstance(topics, list) or not topics:
        raise DatasetError("Data/schema/topics.json 缺少 topics 数组")
    by_id = {}
    for index, topic in enumerate(topics):
        location = f"topics[{index}]"
        if not isinstance(topic, dict):
            raise DatasetError(f"{location} 必须是对象")
        topic_id = topic.get("id")
        require_nonempty_string(topic_id, f"{location}.id")
        if not ID_PATTERN.fullmatch(topic_id):
            raise DatasetError(f"{location}.id 格式无效：{topic_id}")
        if topic_id in by_id:
            raise DatasetError(f"议题 ID 重复：{topic_id}")
        require_nonempty_string(topic.get("titleZh"), f"{location}.titleZh")
        require_nonempty_string(topic.get("titleEn"), f"{location}.titleEn")
        by_id[topic_id] = topic
    return by_id


def iter_case_records(path):
    payload = load_json(path)
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict) and isinstance(payload.get("cases"), list):
        records = payload["cases"]
    else:
        raise DatasetError(f"{path.relative_to(ROOT)} 应为案件数组，或包含 cases 数组的对象")
    for index, record in enumerate(records):
        yield index, record


def validate_record(record, location, topic_ids, taxonomy=None, curated=True):
    if not isinstance(record, dict):
        raise DatasetError(f"{location} 必须是对象")
    extra = sorted(set(record) - set(REQUIRED_FIELDS))
    if extra:
        raise DatasetError(f"{location} 含未定义字段：{', '.join(extra)}")
    missing = [field for field in REQUIRED_FIELDS if field not in record]
    if missing:
        raise DatasetError(f"{location} 缺少字段：{', '.join(missing)}")

    case_id = record["id"]
    require_nonempty_string(case_id, f"{location}.id")
    if not ID_PATTERN.fullmatch(case_id):
        raise DatasetError(f"{location}.id 格式无效：{case_id}")

    jurisdiction = record["jurisdiction"]
    if jurisdiction not in JURISDICTIONS:
        raise DatasetError(
            f"{location}.jurisdiction 必须是 {', '.join(JURISDICTIONS)} 之一，实际为 {jurisdiction!r}"
        )

    for field in (
        "authority",
        "procedure",
        "caseNumber",
        "titleZh",
        "titleOrig",
        "status",
        "summaryZh",
        "headnoteOrig",
    ):
        require_nonempty_string(record[field], f"{location}.{field}")

    if record["decisionDate"]:
        require_iso_date(record["decisionDate"], f"{location}.decisionDate", True)
    elif curated:
        raise DatasetError(f"{location}.decisionDate 精选案件不能为空")
    require_iso_date(record["verifiedOn"], f"{location}.verifiedOn", False)
    require_url(record["officialUrl"], f"{location}.officialUrl")
    require_string_list(record["topics"], f"{location}.topics", not curated)
    require_string_list(record["legalBasis"], f"{location}.legalBasis", not curated)
    require_string_list(record["relatedIds"], f"{location}.relatedIds", True)

    unknown_topics = [topic for topic in record["topics"] if topic not in topic_ids]
    if unknown_topics:
        raise DatasetError(f"{location}.topics 含未知议题：{', '.join(unknown_topics)}")
    if case_id in record["relatedIds"]:
        raise DatasetError(f"{location}.relatedIds 不能引用自身")
    if taxonomy is not None:
        try:
            validate_taxonomy_fields(record, location, taxonomy, curated)
        except TaxonomyError as error:
            raise DatasetError(str(error)) from error


def normalize_url(value):
    parsed = urlparse(value.strip())
    path = parsed.path.rstrip("/")
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{path}"


def normalize_case_key(jurisdiction, case_number):
    text = case_number.upper().replace("（", "(").replace("）", ")")
    compact = re.sub(r"\s+", "", text)
    patterns = (
        r"第(\d+)号",
        r"\((\d{4})\)最高法知行终(\d+)号",
        r"(IPR|PGR)\d{4}-\d{5}",
        r"APPEAL(\d{4}-\d{6})",
        r"NO\.(\d{2}-\d+)",
        r"\b([GR])(\d+)/(\d{2})\b",
        r"UPC_CFI_\d+/\d{4}",
        r"\b(\d[A-Z]\d{6})\b",
    )
    keys = []
    cn_decision = re.search(r"第(\d+)号", case_number)
    if cn_decision:
        keys.append(f"CN-DEC-{cn_decision.group(1)}")
    spc = re.search(r"[（(](\d{4})[）)]最高法知行终(\d+)号", case_number)
    if spc:
        keys.append(f"CN-SPC-{spc.group(1)}-{spc.group(2)}")
    for match in re.finditer(r"(IPR|PGR)\d{4}-\d{5}", compact):
        keys.append(match.group(0))
    appeal = re.search(r"APPEAL\s*(\d{4}-\d{6})", text)
    if appeal:
        keys.append(f"APPEAL-{appeal.group(1)}")
    for match in re.finditer(r"\b(\d{4}-\d{6})\b", text):
        keys.append(f"APPEAL-{match.group(1)}")
    docket = re.search(r"NO\.\s*(\d{2}-\d+)", text)
    if docket:
        keys.append(f"SCOTUS-{docket.group(1)}")
    eba = re.search(r"\b([GRTJDW])\s*0*(\d+)\s*/\s*(\d{2})\b", text)
    if eba:
        keys.append(f"{eba.group(1)}{int(eba.group(2))}/{eba.group(3)}")
    compact_eba = re.search(r"\b([GRTJDW])0*(\d{1,4})/(\d{2})\b", compact)
    if compact_eba:
        keys.append(f"{compact_eba.group(1)}{int(compact_eba.group(2))}/{compact_eba.group(3)}")
    for match in re.finditer(r"UPC[-_]?CFI[-_]?0*(\d+)[-_/](\d{4})", compact):
        keys.append(f"UPC_CFI_{int(match.group(1))}/{match.group(2)}")
    upc = re.search(r"UPC_CFI_\d+/\d{4}", compact)
    if upc:
        keys.append(upc.group(0))
    cn_file = re.search(r"\b(\d[A-Z]\d{6})\b", compact)
    if cn_file and not keys:
        keys.append(cn_file.group(1))
    if not keys:
        keys.append(compact)
    unique = []
    for key in keys:
        item = f"{jurisdiction}|{key}"
        if item not in unique:
            unique.append(item)
    return unique


def enforce_case_dedup(cases):
    seen_keys = {}
    seen_urls = {}
    warnings = []
    for record in cases:
        location = record["id"]
        for key in normalize_case_key(record["jurisdiction"], record["caseNumber"]):
            if key in seen_keys:
                raise DatasetError(
                    f"规范化案号重复：{key}（{seen_keys[key]} 与 {location}）"
                )
            seen_keys[key] = location
        url_key = normalize_url(record["officialUrl"])
        if url_key in seen_urls:
            warnings.append(
                f"官方链接重复：{record['officialUrl']}（{seen_urls[url_key]} 与 {location}）"
            )
        else:
            seen_urls[url_key] = location
    if warnings:
        raise DatasetError("；".join(warnings))
    return seen_keys


def load_catalog_items(path, required):
    payload = load_json(path)
    items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(items, list) or not items:
        raise DatasetError(f"{path.relative_to(ROOT)} 缺少非空 items 数组")
    seen = set()
    for index, item in enumerate(items):
        location = f"{path.relative_to(ROOT)}.items[{index}]"
        if not isinstance(item, dict):
            raise DatasetError(f"{location} 必须是对象")
        for field in required:
            if field not in item:
                raise DatasetError(f"{location} 缺少字段：{field}")
        require_nonempty_string(item["id"], f"{location}.id")
        if item["id"] in seen:
            raise DatasetError(f"{path.relative_to(ROOT)} 条目 ID 重复：{item['id']}")
        seen.add(item["id"])
        require_url(item["officialUrl"], f"{location}.officialUrl")
    return payload


def load_epo_catalog():
    payload = load_json(EPO_CATALOG_PATH)
    decisions = payload.get("decisions")
    if not isinstance(decisions, list) or not decisions:
        raise DatasetError("Data/catalogs/epo_enlarged_board.json 缺少 decisions")
    seen = set()
    for index, item in enumerate(decisions):
        location = f"epo_enlarged_board.decisions[{index}]"
        require_nonempty_string(item.get("decisionNumber"), f"{location}.decisionNumber")
        if item["decisionNumber"] in seen:
            raise DatasetError(f"扩大委员会决定号重复：{item['decisionNumber']}")
        seen.add(item["decisionNumber"])
        require_url(item.get("officialUrl"), f"{location}.officialUrl")
    if payload.get("decisionCount") != len(decisions):
        raise DatasetError("epo_enlarged_board.json 的 decisionCount 与 decisions 数量不一致")
    return payload


def document_urls():
    urls = set()
    if not DOCUMENTS_PATH.is_file():
        return urls
    for line in DOCUMENTS_PATH.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("|")
        if len(parts) >= 5:
            for url in parts[4].split("~"):
                if url.startswith("http"):
                    urls.add(normalize_url(url))
    return urls


def cross_catalog_overlap(cases):
    ptab = load_json(PTAB_PATH)
    precedents = load_json(PRECEDENTS_PATH)
    ptab_numbers = set()
    for decision in ptab.get("records", []):
        number = decision.get("caseNumber") or ""
        if number:
            ptab_numbers.add(re.sub(r"\s+", "", str(number).split(",")[0].upper()))
    precedent_text = []
    for item in precedents.get("cases", []):
        precedent_text.append(
            " ".join(
                str(item.get(field, ""))
                for field in ("citationEN", "caseNameEN", "officialURL", "id")
            ).upper()
        )
    overlap = []
    fresh = []
    for record in cases:
        haystacks = [record["caseNumber"].upper(), record["titleOrig"].upper(), record["officialUrl"].upper()]
        matched = []
        for number in ptab_numbers:
            if number and number in re.sub(r"\s+", "", record["caseNumber"].upper()):
                matched.append(f"PTAB:{number}")
        for blob in precedent_text:
            token = record["caseNumber"].split(";")[0].strip().upper()
            if token and token in blob:
                matched.append("Precedents.json")
                break
            if record["titleOrig"].upper() in blob:
                matched.append("Precedents.json")
                break
        if matched:
            overlap.append((record["id"], sorted(set(matched))))
        else:
            fresh.append(record["id"])
    return {
        "ptabCount": len(ptab.get("records", [])),
        "precedentCount": len(precedents.get("cases", [])),
        "overlap": overlap,
        "fresh": fresh,
    }


def load_cases(topic_ids, taxonomy):
    cases = []
    seen_ids = {}
    for filename in CASE_FILES:
        path = CASES_DIR / filename
        for index, record in iter_case_records(path):
            location = f"{path.relative_to(ROOT)}[{index}]"
            validate_record(record, location, topic_ids, taxonomy, curated=True)
            case_id = record["id"]
            if case_id in seen_ids:
                raise DatasetError(f"案件 ID 重复：{case_id}（{seen_ids[case_id]} 与 {location}）")
            seen_ids[case_id] = location
            cases.append(record)

    known_ids = set(seen_ids)
    for record in cases:
        missing = [related for related in record["relatedIds"] if related not in known_ids]
        if missing:
            raise DatasetError(f"{record['id']} 的 relatedIds 无法解析：{', '.join(missing)}")
    enforce_case_dedup(cases)
    return cases


def sorted_cases(cases):
    return sorted(
        cases,
        key=lambda item: (
            JURISDICTION_ORDER[item["jurisdiction"]],
            item["decisionDate"],
            item["id"],
        ),
    )


def csv_text(cases):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(REQUIRED_FIELDS), lineterminator="\n")
    writer.writeheader()
    for record in sorted_cases(cases):
        row = {}
        for field in REQUIRED_FIELDS:
            value = record[field]
            row[field] = "|".join(value) if isinstance(value, list) else value
        writer.writerow(row)
    return buffer.getvalue()


def jsonl_text(cases):
    lines = [
        json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        for record in sorted_cases(cases)
    ]
    return "\n".join(lines) + ("\n" if lines else "")


def markdown_escape(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def dedup_report_text(cases, catalogs, overlap, stats, pending, decision_points):
    counts = {name: 0 for name in JURISDICTIONS}
    for record in cases:
        counts[record["jurisdiction"]] += 1
    lines = [
        "# 去重与目录核对报告",
        "",
        "本页由 `Scripts/build_case_dataset.py` 生成。`Data/cases/*.json` 按规范化法域与案号去重；官方链接重复视为错误。",
        "",
        "## 案件库",
        "",
        f"- 案件总数：{len(cases)}",
        f"- 中国：{counts['CN']}",
        f"- 美国：{counts['US']}",
        f"- 欧洲专利局：{counts['EU']}",
        f"- 统一专利法院：{counts['UPC']}",
        "- 规范化案号重复：0",
        "- 官方链接重复：0",
        "",
        "## 目录",
        "",
        f"- 官方指引条目：{len(catalogs['guidance']['items'])}",
        f"- 其中已列入 Content/Documents.txt：{sum(1 for item in catalogs['guidance']['items'] if item.get('inContentDocuments'))}",
        f"- 开源数据集条目：{len(catalogs['datasets']['items'])}",
        f"- EPO 扩大委员会去重决定：{catalogs['epo']['decisionCount']}",
        f"- EPO 全委员会去重决定：{stats['epoCatalog']}",
        f"- PTAB 目录记录：{stats['ptabCatalog']}",
        f"- 中国决定要点：{decision_points['itemCount']}",
        f"- 中国待核验：{pending['itemCount']}",
        f"- UPC 撤销目录：{stats['upcCatalog']}",
        "- PTAB ODP 全量导入：预留，尚未启用，本批未写入任何 ODP 记录",
        "",
        "## 本批前后对照",
        "",
        "| 法域 | 本批前精选 | 本批后精选 |",
        "| --- | --- | --- |",
        f"| 中国 | {BATCH_BASELINE['CN']} | {counts['CN']} |",
        f"| 美国 | {BATCH_BASELINE['US']} | {counts['US']} |",
        f"| 欧洲专利局 | {BATCH_BASELINE['EU']} | {counts['EU']} |",
        f"| 统一专利法院 | {BATCH_BASELINE['UPC']} | {counts['UPC']} |",
        f"| 精选合计 | {BATCH_BASELINE['curated']} | {len(cases)} |",
        f"| 合并主库 | {BATCH_BASELINE['merged']} | {stats['final']} |",
        "",
        "## 合并流水线",
        "",
        f"- 精选案件：{stats['curated']}",
        f"- PTAB 源记录：{stats['ptabRaw']} → 目录保留 {stats['ptabCatalog']} → 合并时因案号与决定日重复而跳过 {stats['ptabOverlap']} → 并入 {stats['ptabMerged']}",
        f"- EPO 目录决定：{stats['epoCatalog']} → 合并时因案号与决定日重复而跳过 {stats['epoOverlap']} → 并入 {stats['epoMerged']}",
        f"- UPC 撤销目录：{stats['upcCatalog']} → 合并时因案号重复而跳过 {stats['upcOverlap']} → 并入 {stats['upcMerged']}",
        f"- 合并后唯一记录：{stats['final']}",
        f"- Zenodo 源 CSV 行数：{catalogs['epo']['sourceRowCount']}",
        f"- 仓库 PTAB 目录：{overlap['ptabCount']}",
        f"- 仓库 Precedents.json 判例：{overlap['precedentCount']}",
        "",
        "## 与既有仓库目录的重叠",
        "",
        "下列案件已能在 `Data/catalogs/us_ptab_catalog.json` 或 `Sources/PatentPractice/Resources/Precedents.json` 中对上案号或标题。重叠表示仓库已跟踪该决定，不表示 `Data/cases` 内部重复。",
        "",
    ]
    if overlap["overlap"]:
        lines.append("| 案件 ID | 既有目录 |")
        lines.append("| --- | --- |")
        for case_id, sources in overlap["overlap"]:
            lines.append(f"| `{case_id}` | {', '.join(sources)} |")
        lines.append("")
    else:
        lines.append("当前没有与既有目录重叠的案件。")
        lines.append("")
    lines.extend(
        [
            "## 本次案件库中未在上述两份目录出现的记录",
            "",
        ]
    )
    for case_id in overlap["fresh"]:
        lines.append(f"- `{case_id}`")
    lines.append("")
    lines.extend(
        [
            "## 待核验（未进入精选库）",
            "",
            pending.get("noteZh") or "待核验记录不进入精选库。",
            "",
        ]
    )
    for item in pending.get("items") or []:
        numbers = "、".join(item.get("decisionNumbers") or []) or "决定号未确认"
        lines.append(f"- {item['titleZh']}（{numbers}）：{item['reasonZh']} [来源]({item['officialUrl']})")
    lines.append("")
    return "\n".join(lines)


def index_text(cases, topics, catalogs, overlap, stats):
    lines = [
        "# 中美欧专利无效与复审先例索引",
        "",
        "本页由 `Scripts/build_case_dataset.py` 根据 `Data/cases/*.json` 生成，便于在 GitHub 上按法域和议题浏览。权威文本以各条官方链接为准。",
        "",
        f"- 案件数：{len(cases)}",
        f"- 核对日期：{max(record['verifiedOn'] for record in cases)}",
        "- 机器可读导出：[`exports/cases.csv`](exports/cases.csv)、[`exports/cases.jsonl`](exports/cases.jsonl)",
        "- 字段定义：[`schema/case.schema.json`](schema/case.schema.json)",
        "- 议题表：[`schema/topics.json`](schema/topics.json)",
        "- 分类树：[`schema/taxonomy.json`](schema/taxonomy.json)",
        "- 来源目录：[`SOURCES.md`](SOURCES.md)",
        "- 去重报告：[`DEDUP_REPORT.md`](DEDUP_REPORT.md)",
        "",
        "## 去重摘要",
        "",
        f"- 中国案件：{sum(1 for record in cases if record['jurisdiction']=='CN')}",
        f"- 美国案件：{sum(1 for record in cases if record['jurisdiction']=='US')}",
        f"- 欧洲专利局案件：{sum(1 for record in cases if record['jurisdiction']=='EU')}",
        f"- 统一专利法院案件：{sum(1 for record in cases if record['jurisdiction']=='UPC')}",
        "- 规范化案号重复：0",
        f"- 与 PTAB 目录或 Precedents.json 重叠：{len(overlap['overlap'])}",
        f"- EPO 扩大委员会目录决定数：{catalogs['epo']['decisionCount']}",
        f"- 合并主库记录数：{stats['final']}",
        "- 合并主库在构建时生成，不提交 `Data/exports/all_cases_merged.jsonl`。需要时运行 `python3 -B Scripts/build_case_dataset.py`。CSV 不入库，需要时加 `--csv`。",
        "",
        "## 按法域",
        "",
    ]

    grouped = {name: [] for name in JURISDICTIONS}
    for record in sorted_cases(cases):
        grouped[record["jurisdiction"]].append(record)

    for jurisdiction in JURISDICTIONS:
        records = grouped[jurisdiction]
        if not records:
            continue
        lines.append(f"### {JURISDICTION_LABELS[jurisdiction]}（{jurisdiction}）")
        lines.append("")
        lines.append("| 决定日 | 案号 | 标题 | 程序 | 议题 | 官方来源 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for record in records:
            topic_labels = "、".join(topics[topic_id]["titleZh"] for topic_id in record["topics"])
            lines.append(
                "| {date} | {number} | {title} | {procedure} | {topics} | [原文]({url}) |".format(
                    date=markdown_escape(record["decisionDate"]),
                    number=markdown_escape(record["caseNumber"]),
                    title=markdown_escape(record["titleZh"]),
                    procedure=markdown_escape(record["procedure"]),
                    topics=markdown_escape(topic_labels),
                    url=record["officialUrl"],
                )
            )
        lines.append("")

    lines.extend(["## 按跨法域议题", ""])
    topic_order = list(topics)
    for topic_id in topic_order:
        matched = [record for record in sorted_cases(cases) if topic_id in record["topics"]]
        if not matched:
            continue
        topic = topics[topic_id]
        lines.append(f"### {topic['titleZh']} · {topic['titleEn']}")
        lines.append("")
        lines.append("| 法域 | 决定日 | 标题 | 官方来源 |")
        lines.append("| --- | --- | --- | --- |")
        for record in matched:
            lines.append(
                "| {jurisdiction} | {date} | {title} | [原文]({url}) |".format(
                    jurisdiction=record["jurisdiction"],
                    date=markdown_escape(record["decisionDate"]),
                    title=markdown_escape(record["titleZh"]),
                    url=record["officialUrl"],
                )
            )
        lines.append("")

    lines.extend(["## 交叉对照", ""])
    related_rows = []
    seen_pairs = set()
    by_id = {record["id"]: record for record in cases}
    for record in sorted_cases(cases):
        for related_id in record["relatedIds"]:
            pair = tuple(sorted((record["id"], related_id)))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            other = by_id[related_id]
            related_rows.append((record, other))
    if related_rows:
        lines.append("| 案件 | 对照案件 | 说明 |")
        lines.append("| --- | --- | --- |")
        for left, right in related_rows:
            note = "跨法域对照" if left["jurisdiction"] != right["jurisdiction"] else "同法域相关"
            lines.append(
                "| {left}（{lj}） | {right}（{rj}） | {note} |".format(
                    left=markdown_escape(left["titleZh"]),
                    lj=left["jurisdiction"],
                    right=markdown_escape(right["titleZh"]),
                    rj=right["jurisdiction"],
                    note=note,
                )
            )
        lines.append("")
    else:
        lines.append("当前没有交叉引用。")
        lines.append("")

    lines.extend(
        [
            "## 维护",
            "",
            "更新 `Data/cases/` 或议题表后，在仓库根目录运行：",
            "",
            "```bash",
            "python3 -B Scripts/build_case_dataset.py",
            "python3 -B Scripts/build_case_dataset.py --check",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def write_if_changed(path, text, encoding):
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = text.encode(encoding)
    if path.exists() and path.read_bytes() == encoded:
        return False
    path.write_bytes(encoded)
    return True


def catalog_case(record, jurisdiction, authority, procedure):
    headnote = record.get("headnote") or record.get("headnoteOrig") or record.get("titleOrig") or record["id"]
    classified = classify_catalog(
        {
            "id": record["id"],
            "jurisdiction": jurisdiction,
            "authority": authority,
            "procedure": procedure,
            "caseNumber": record.get("caseNumber") or record.get("decisionNumber"),
            "titleZh": record.get("titleZh") or record.get("decisionNumber") or record["id"],
            "titleOrig": record.get("titleOrig") or record.get("decisionNumber") or record["id"],
            "decisionDate": record.get("decisionDate") or record.get("caseYear"),
            "status": record.get("status") or "Catalog record",
            "topics": record.get("topics") or ["ex-parte-appeal"],
            "legalBasis": record["legalBasis"] if "legalBasis" in record else [],
            "summaryZh": record.get("summaryZh") or "本条由批量目录导入。决定日如仅有年份，表示来源未提供完整决定日。权威文本以官方原文为准。",
            "headnoteOrig": headnote if str(headnote).strip() else "Headnote not included in the source extract.",
            "officialUrl": record["officialUrl"],
            "verifiedOn": record.get("verifiedOn") or "2026-12-29",
            "relatedIds": [],
            "outcomeHint": record.get("outcomeHint") or "",
            "appealKind": record.get("appealKind") or "",
            "procedureIdHint": record.get("procedureIdHint") or "",
            "documentTypeHint": record.get("documentTypeHint") or "",
        }
    )
    classified.pop("outcomeHint", None)
    classified.pop("appealKind", None)
    classified.pop("procedureIdHint", None)
    classified.pop("documentTypeHint", None)
    classified.pop("effectLevelHint", None)
    return classified


def load_bulk_catalogs():
    ptab = load_json(PTAB_CATALOG_PATH)
    if ptab.get("recordCount") != len(ptab.get("records") or []):
        raise DatasetError("us_ptab_catalog.json 的 recordCount 与 records 数量不一致")
    epo_rows = []
    for line in EPO_FULL_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            epo_rows.append(json.loads(line))
    if not epo_rows:
        raise DatasetError("epo_boa_catalog.jsonl 为空")
    seen = set()
    for item in epo_rows:
        if item["decisionNumber"] in seen:
            raise DatasetError(f"EPO 目录决定号重复：{item['decisionNumber']}")
        seen.add(item["decisionNumber"])
    upc = load_json(UPC_CATALOG_PATH)
    if upc.get("recordCount") != len(upc.get("records") or []):
        raise DatasetError("upc_revocation_catalog.json 的 recordCount 与 records 数量不一致")
    for item in upc["records"]:
        require_url(item.get("officialUrl"), f"{item.get('id')}.officialUrl")
        require_iso_date(item.get("decisionDate"), f"{item.get('id')}.decisionDate", False)
    decision_points = load_json(CN_DECISION_POINTS_PATH)
    if decision_points.get("itemCount") != len(decision_points.get("items") or []):
        raise DatasetError("cn_decision_points.json 的 itemCount 与 items 数量不一致")
    pending = load_json(CN_PENDING_PATH)
    if pending.get("itemCount") != len(pending.get("items") or []):
        raise DatasetError("cn_pending.json 的 itemCount 与 items 数量不一致")
    return ptab, epo_rows, upc, decision_points, pending


def cn_catalog_record(item_id, title, case_number, official_url, summary, headnote, procedure, status, decision_date, legal_basis, topics, related_ids):
    record = {
        "id": item_id,
        "jurisdiction": "CN",
        "authority": "国家知识产权局专利局复审和无效审理部",
        "procedure": procedure or "复审或无效",
        "caseNumber": case_number or item_id,
        "titleZh": title,
        "titleOrig": title,
        "decisionDate": decision_date or "",
        "status": status,
        "topics": topics or [],
        "legalBasis": legal_basis or [],
        "summaryZh": summary,
        "headnoteOrig": headnote or summary,
        "officialUrl": official_url,
        "verifiedOn": "2026-12-29",
        "relatedIds": related_ids or [],
    }
    return classify_catalog(record)


def merge_master(curated, ptab, epo_rows, upc, decision_points, pending, official_cases):
    merged = []
    occupied = {}
    stats = {
        "curated": len(curated),
        "ptabRaw": ptab["sourceRowCount"],
        "ptabCatalog": ptab["recordCount"],
        "epoRaw": None,
        "epoCatalog": len(epo_rows),
        "ptabMerged": 0,
        "epoMerged": 0,
        "ptabOverlap": 0,
        "epoOverlap": 0,
        "upcCatalog": len(upc.get("records") or []),
        "upcMerged": 0,
        "upcOverlap": 0,
        "cnDecisionPoints": len(decision_points.get("items") or []),
        "cnPending": len(pending.get("items") or []),
        "cnOfficial": len(official_cases.get("items") or []),
        "cnMerged": 0,
        "cnOverlap": 0,
    }

    def keys_for(record):
        return normalize_case_key(record["jurisdiction"], record["caseNumber"])

    def dated_keys(record):
        return [f"{key}|{record['decisionDate']}" for key in keys_for(record)]

    curated_keys = set()
    for record in curated:
        merged.append(record)
        for key in keys_for(record):
            curated_keys.add(key)
            occupied.setdefault(key, record["id"])
        for key in dated_keys(record):
            occupied.setdefault(key, record["id"])

    def absorb(record, overlap_name, merged_name):
        if any(key in curated_keys for key in keys_for(record)):
            stats[overlap_name] += 1
            return
        keys = dated_keys(record)
        if any(key in occupied for key in keys):
            stats[overlap_name] += 1
            return
        merged.append(record)
        stats[merged_name] += 1
        for key in keys:
            occupied[key] = record["id"]

    for record in ptab["records"]:
        catalog_record = catalog_case(record, "US", record["authority"], record["procedure"])
        absorb(catalog_record, "ptabOverlap", "ptabMerged")
    for item in epo_rows:
        record = catalog_case(
            {
                "id": item["id"],
                "decisionNumber": item["decisionNumber"],
                "caseYear": item["caseYear"],
                "headnote": item.get("headnoteOrig") or item.get("headnote") or item.get("catchword"),
                "headnoteOrig": item.get("headnoteOrig") or item.get("headnote") or item.get("catchword"),
                "summaryZh": item.get("summaryZh"),
                "legalBasis": item.get("legalBasis") if "legalBasis" in item else [],
                "outcomeHint": item.get("outcomeHint") or "",
                "officialUrl": item["officialUrl"],
                "topics": item.get("topics") or (["ex-parte-appeal"] if item["caseCode"] == "T" else ["amendment-limits"]),
                "appealKind": item.get("appealKind") or "",
            },
            "EU",
            "EPO Boards of Appeal",
            f"EPO {item['caseCode']} decision headnote catalog",
        )
        absorb(record, "epoOverlap", "epoMerged")
    for item in upc.get("records") or []:
        aliases = "；".join(item.get("aliases") or [])
        case_number = item["caseNumber"] if not aliases else f"{item['caseNumber']}；{aliases}"
        record = catalog_case(
            {
                "id": item["id"],
                "caseNumber": case_number,
                "decisionDate": item["decisionDate"],
                "titleZh": item.get("parties") or item["caseNumber"],
                "titleOrig": item.get("parties") or item["caseNumber"],
                "headnote": item.get("headnoteOrig") or item.get("outcome") or item.get("procedure"),
                "headnoteOrig": item.get("headnoteOrig") or item.get("outcome") or item.get("procedure"),
                "officialUrl": item.get("documentUrl") or item["officialUrl"],
                "topics": item.get("topics") or ["claim-construction"],
                "status": item.get("outcome") or "UPC revocation catalog record",
                "summaryZh": item.get("summaryZh") or "本条由统一专利法院撤销目录导入。权威文本以官方决定为准。",
                "legalBasis": item.get("legalBasis") if "legalBasis" in item else [],
                "outcomeHint": item.get("outcomeHint") or "",
            },
            "UPC",
            item.get("court") or "Unified Patent Court",
            item.get("procedure") or "Revocation",
        )
        absorb(record, "upcOverlap", "upcMerged")

    curated_by_number = {}
    for record in curated:
        if record["jurisdiction"] != "CN":
            continue
        for key in keys_for(record):
            curated_by_number[key] = record["id"]
        for token in re.findall(r"[1456][FW]\d{6}|\d{4,}", record["caseNumber"]):
            curated_by_number[token] = record["id"]

    def related_for(tokens):
        related = []
        for token in tokens:
            match = curated_by_number.get(token)
            if match and match not in related:
                related.append(match)
        return related

    for item in decision_points.get("items") or []:
        file_number = item.get("caseFileNumber") or ""
        wording = " ".join(
            part for part in (item.get("titleZh"), item.get("caseTitle"), item.get("decisionPoint"), item.get("topicHeading")) if part
        )
        if "复审" in wording and "无效" not in wording:
            procedure = "外观设计专利申请复审" if file_number.startswith("3F") else "发明专利申请复审"
        elif "无效" in wording:
            procedure = "专利权无效宣告"
        elif file_number.startswith("3F"):
            procedure = "外观设计专利申请复审"
        elif file_number.startswith("1F"):
            procedure = "发明专利申请复审"
        else:
            procedure = "专利权无效宣告"
        related = related_for([file_number] + ([item["curatedCaseId"]] if item.get("curatedCaseId") else []))
        if item.get("curatedCaseId") and item["curatedCaseId"] not in related:
            related.append(item["curatedCaseId"])
        if related:
            stats["cnOverlap"] += 1
        record = cn_catalog_record(
            item["id"],
            item.get("titleZh") or item.get("caseTitle") or item["id"],
            file_number or item["id"],
            item["officialUrl"],
            item.get("decisionPoint") or item.get("titleZh"),
            item.get("decisionPoint") or item.get("titleZh"),
            procedure,
            "待核验",
            "",
            item.get("legalBasis") or [],
            item.get("topics") or [],
            related,
        )
        if record["id"] not in {existing["id"] for existing in merged}:
            merged.append(record)
            stats["cnMerged"] += 1

    for item in pending.get("items") or []:
        numbers = item.get("decisionNumbers") or []
        related = related_for(numbers)
        title = item.get("titleZh") or item["id"]
        procedure = "发明专利申请复审" if "复审" in title else "专利权无效宣告" if "无效" in title else "复审或无效"
        record = cn_catalog_record(
            item["id"],
            title,
            "；".join(numbers) if numbers else item["id"],
            item["officialUrl"],
            item.get("reasonZh") or title,
            item.get("reasonZh") or title,
            procedure,
            "待核验",
            "",
            item.get("legalBasis") or [],
            [],
            related,
        )
        absorb(record, "cnOverlap", "cnMerged")

    for item in official_cases.get("items") or []:
        numbers = item.get("decisionNumbers") or []
        related = related_for(numbers)
        if related and item.get("decisionDate"):
            stats["cnOverlap"] += 1
            continue
        record = cn_catalog_record(
            item["id"],
            item.get("titleZh") or item["id"],
            "；".join(numbers) if numbers else item["id"],
            item["officialUrl"],
            item.get("summaryZh") or item.get("titleZh"),
            item.get("headnoteOrig") or item.get("summaryZh") or item.get("titleZh"),
            item.get("procedure") or "复审或无效",
            item.get("status") or "待核验",
            item.get("decisionDate") or "",
            item.get("legalBasis") or [],
            [],
            related,
        )
        absorb(record, "cnOverlap", "cnMerged")

    stats["final"] = len(merged)
    return merged, stats


def merged_csv_text(cases):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(REQUIRED_FIELDS), lineterminator="\n")
    writer.writeheader()
    for record in sorted_cases(cases):
        row = {}
        for field in REQUIRED_FIELDS:
            value = record[field]
            row[field] = "|".join(value) if isinstance(value, list) else value
        writer.writerow(row)
    return buffer.getvalue()


def merged_jsonl_text(cases):
    lines = [json.dumps(record, ensure_ascii=False, separators=(",", ":")) for record in sorted_cases(cases)]
    return "\n".join(lines) + ("\n" if lines else "")


def generated_artifacts(cases, topics, catalogs, overlap, merged, stats, pending, decision_points):
    return {
        CSV_PATH: (csv_text(cases), "utf-8-sig"),
        JSONL_PATH: (jsonl_text(cases), "utf-8"),
        MERGED_JSONL_PATH: (merged_jsonl_text(merged), "utf-8"),
        INDEX_PATH: (index_text(cases, topics, catalogs, overlap, stats), "utf-8"),
        DEDUP_PATH: (dedup_report_text(cases, catalogs, overlap, stats, pending, decision_points), "utf-8"),
    }


def check_artifacts(artifacts):
    mismatches = []
    for path, (text, encoding) in artifacts.items():
        relative = path.relative_to(ROOT)
        if not path.exists():
            mismatches.append(f"缺少生成文件：{relative}")
            continue
        if path.read_bytes() != text.encode(encoding):
            mismatches.append(f"生成文件与当前 JSON 不一致：{relative}")
    return mismatches


def print_coverage(stats, total):
    print("taxonomy coverage:")
    for field, counts in stats.items():
        print(f"  {field}: {counts['filled']}/{total} filled, {counts['empty']} empty")


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Validate and export the CN/US/EU case dataset.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate sources and confirm generated files match; do not rewrite outputs.",
    )
    parser.add_argument(
        "--csv",
        action="store_true",
        help="Also write Data/exports/all_cases_merged.csv. The CSV is not kept in the repository.",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if not SCHEMA_PATH.is_file():
        raise DatasetError("缺少 Data/schema/case.schema.json")
    load_json(SCHEMA_PATH)
    topics = load_topics()
    taxonomy = load_taxonomy()
    cases = load_cases(set(topics), taxonomy)
    catalogs = {
        "guidance": load_catalog_items(
            GUIDANCE_PATH,
            ("id", "jurisdiction", "kind", "titleZh", "titleOrig", "version", "officialUrl", "inContentDocuments"),
        ),
        "datasets": load_catalog_items(
            DATASETS_PATH,
            ("id", "name", "jurisdiction", "officialUrl", "license", "format", "coverage", "cadence", "dedupNotes"),
        ),
        "epo": load_epo_catalog(),
    }
    ptab_catalog, epo_rows, upc_catalog, decision_points, pending = load_bulk_catalogs()
    official_cases = load_json(CN_OFFICIAL_PATH) if CN_OFFICIAL_PATH.is_file() else {"items": []}
    merged, stats = merge_master(cases, ptab_catalog, epo_rows, upc_catalog, decision_points, pending, official_cases)
    stats["epoRaw"] = catalogs["epo"]["sourceRowCount"]
    known_document_urls = document_urls()
    for item in catalogs["guidance"]["items"]:
        flagged = normalize_url(item["officialUrl"]) in known_document_urls
        if bool(item["inContentDocuments"]) != flagged and item["officialUrl"].endswith(".pdf"):
            raise DatasetError(
                f"{item['id']} 的 inContentDocuments 与 Content/Documents.txt 不一致"
            )
    overlap = cross_catalog_overlap(cases)
    for record in merged:
        validate_record(record, record["id"], set(topics), taxonomy, curated=record.get("collectionMethod") == "curated")
    artifacts = generated_artifacts(cases, topics, catalogs, overlap, merged, stats, pending, decision_points)
    merged_coverage = coverage_stats(merged)

    if args.check:
        checked = {path: value for path, value in artifacts.items() if path != MERGED_JSONL_PATH}
        mismatches = check_artifacts(checked)
        if mismatches:
            raise DatasetError("；".join(mismatches))
        print(f"OK · {len(cases)} curated cases · {len(merged)} merged cases · generated files match sources")
        print_coverage(merged_coverage, len(merged))
        return 0

    changed = []
    for path, (text, encoding) in artifacts.items():
        if write_if_changed(path, text, encoding):
            changed.append(str(path.relative_to(ROOT)))
    print(f"OK · {len(cases)} curated cases · {len(merged)} merged cases")
    print_coverage(merged_coverage, len(merged))
    if args.csv:
        if write_if_changed(MERGED_CSV_PATH, merged_csv_text(merged), "utf-8-sig"):
            changed.append(str(MERGED_CSV_PATH.relative_to(ROOT)))
    if changed:
        print("updated: " + ", ".join(changed))
    else:
        print("generated files already current")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except DatasetError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)
