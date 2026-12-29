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


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Data"
SCHEMA_PATH = DATA / "schema" / "case.schema.json"
TOPICS_PATH = DATA / "schema" / "topics.json"
CASES_DIR = DATA / "cases"
EXPORT_DIR = DATA / "exports"
INDEX_PATH = DATA / "INDEX.md"
CSV_PATH = EXPORT_DIR / "cases.csv"
JSONL_PATH = EXPORT_DIR / "cases.jsonl"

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
)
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


def validate_record(record, location, topic_ids):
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

    require_iso_date(record["decisionDate"], f"{location}.decisionDate", True)
    require_iso_date(record["verifiedOn"], f"{location}.verifiedOn", False)
    require_url(record["officialUrl"], f"{location}.officialUrl")
    require_string_list(record["topics"], f"{location}.topics", False)
    require_string_list(record["legalBasis"], f"{location}.legalBasis", False)
    require_string_list(record["relatedIds"], f"{location}.relatedIds", True)

    unknown_topics = [topic for topic in record["topics"] if topic not in topic_ids]
    if unknown_topics:
        raise DatasetError(f"{location}.topics 含未知议题：{', '.join(unknown_topics)}")
    if case_id in record["relatedIds"]:
        raise DatasetError(f"{location}.relatedIds 不能引用自身")


def load_cases(topic_ids):
    cases = []
    seen_ids = {}
    for filename in CASE_FILES:
        path = CASES_DIR / filename
        for index, record in iter_case_records(path):
            location = f"{path.relative_to(ROOT)}[{index}]"
            validate_record(record, location, topic_ids)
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


def index_text(cases, topics):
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
        "- 来源目录：[`SOURCES.md`](SOURCES.md)",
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


def generated_artifacts(cases, topics):
    return {
        CSV_PATH: (csv_text(cases), "utf-8-sig"),
        JSONL_PATH: (jsonl_text(cases), "utf-8"),
        INDEX_PATH: (index_text(cases, topics), "utf-8"),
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


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Validate and export the CN/US/EU case dataset.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate sources and confirm generated files match; do not rewrite outputs.",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if not SCHEMA_PATH.is_file():
        raise DatasetError("缺少 Data/schema/case.schema.json")
    load_json(SCHEMA_PATH)
    topics = load_topics()
    cases = load_cases(set(topics))
    artifacts = generated_artifacts(cases, topics)

    if args.check:
        mismatches = check_artifacts(artifacts)
        if mismatches:
            raise DatasetError("；".join(mismatches))
        print(f"OK · {len(cases)} cases · generated files match sources")
        return 0

    changed = []
    for path, (text, encoding) in artifacts.items():
        if write_if_changed(path, text, encoding):
            changed.append(str(path.relative_to(ROOT)))
    print(f"OK · {len(cases)} cases")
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
