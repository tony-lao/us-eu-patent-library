#!/usr/bin/env python3
"""Import the owner-supplied 2025 decision-points compilation."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PDF_SRC = Path("/cursor/stores/bot/inputs/cn-decision-points-2025.pdf")
PDF_DEST = ROOT / "Data" / "sources" / "cn-decision-points-2025.pdf"
CATALOG = ROOT / "Data" / "catalogs" / "cn_decision_points.json"
CASES = ROOT / "Data" / "cases" / "cn.json"
FULLTEXT = ROOT / "Data" / "fulltext"
MANIFEST = FULLTEXT / "manifest.json"
SOURCE_NOTE = "所有者提供的官方汇编 PDF"
COLUMN_URL = "https://www.cnipa.gov.cn/col/col2650/index.html"

TOPIC_RULES = (
    ("good-faith", r"诚实信用|抄袭"),
    ("patentable-subject-matter", r"保护客体|不授予专利权|植物品种|疾病诊断"),
    ("prior-art-availability", r"现有技术|现有设计|使用公开|互联网公开|公开状态"),
    ("novelty", r"新颖性|抵触申请"),
    ("inventive-step", r"创造性|技术启示|公知常识"),
    ("sufficient-disclosure", r"充分公开|说明书"),
    ("claim-construction", r"权利要求|保护范围"),
    ("post-filing-data", r"补交实验数据|实验数据"),
    ("amendment-limits", r"修改"),
    ("design-distinctiveness", r"外观设计|整体观察|组合"),
    ("petitioner-standing", r"主体资格|请求人"),
    ("ex-parte-appeal", r"复审"),
)


def pdf_pages(pdf_path):
    info = subprocess.run(["pdfinfo", str(pdf_path)], capture_output=True, text=True, check=True)
    pages = 0
    for line in info.stdout.splitlines():
        if line.startswith("Pages:"):
            pages = int(line.split(":", 1)[1])
    chunks = []
    for page in range(1, pages + 1):
        result = subprocess.run(
            ["pdftotext", "-f", str(page), "-l", str(page), str(pdf_path), "-"],
            capture_output=True,
            check=True,
        )
        text = result.stdout.decode("utf-8", "ignore")
        chunks.append(f"\n\n----- 第 {page} 页 / page {page} -----\n{text.strip()}\n")
    return "".join(chunks).strip() + "\n", pages


def clean_line(line):
    line = line.replace("\u3000", " ").strip()
    if re.fullmatch(r"\d+", line):
        return ""
    if line in {"·", ""}:
        return ""
    return line


def body_text(raw):
    lines = []
    started = False
    for line in raw.splitlines():
        cleaned = clean_line(line)
        if not started:
            if cleaned.startswith("编者按"):
                started = True
            else:
                continue
        if cleaned:
            lines.append(cleaned)
    return "\n".join(lines)


def join_wrapped(text):
    return re.sub(r"\s+", "", text)


def parse_items(raw):
    text = body_text(raw)
    heading = ""
    items = []
    current = None
    mode = ""
    for line in text.splitlines():
        if re.match(r"^[一二三四五六七八九十]+、", line):
            heading = line
            continue
        if re.match(r"^（[一二三四五六七八九十]+）", line):
            continue
        match = re.match(r"^(\d+)\.(.+)$", line)
        if match and "【" not in line:
            if current:
                items.append(current)
            current = {
                "sequence": int(match.group(1)),
                "topicHeading": heading,
                "titleZh": match.group(2).strip(),
                "caseFileNumber": "",
                "caseTitle": "",
                "decisionPoint": "",
            }
            mode = "title"
            continue
        if current is None:
            continue
        if line.startswith("【案号】"):
            rest = line[len("【案号】"):].strip()
            number = re.match(r"([0-9][A-Z]\d+)", rest)
            current["caseFileNumber"] = number.group(1) if number else ""
            current["caseTitle"] = rest[len(current["caseFileNumber"]):].strip()
            mode = "case"
            continue
        if line.startswith("【决定要点】"):
            current["decisionPoint"] = line[len("【决定要点】"):].strip()
            mode = "point"
            continue
        if mode == "title":
            current["titleZh"] += line
        elif mode == "case":
            current["caseTitle"] += line
        elif mode == "point":
            current["decisionPoint"] += line
    if current:
        items.append(current)
    for item in items:
        item["titleZh"] = join_wrapped(item["titleZh"])
        item["caseTitle"] = join_wrapped(item["caseTitle"])
        item["decisionPoint"] = join_wrapped(item["decisionPoint"])
    return items


def topics_for(item):
    blob = f"{item['topicHeading']} {item['titleZh']} {item['decisionPoint']}"
    found = []
    for topic, pattern in TOPIC_RULES:
        if re.search(pattern, blob) and topic not in found:
            found.append(topic)
    return found[:4]


def curated_index():
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    index = {}
    for case in cases:
        for token in re.findall(r"[1356][FW]\d{6}", case.get("caseNumber") or ""):
            index[token] = case["id"]
    return index


def write_fulltext(body, pages):
    title = "2025年度专利复审无效典型案件决定要点汇编"
    text = (
        f"# {title}\n\n- id: `cn-decision-points-2025`\n"
        f"- source: {SOURCE_NOTE}\n- pages: {pages}\n- method: pdftotext\n\n{body}"
    )
    from fulltext_format import write_packed

    parts, size, _normalized = write_packed(FULLTEXT, "cn-decision-points-2025", text)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docs = [item for item in manifest["documents"] if item["id"] != "cn-decision-points-2025"]
    docs.append({
        "id": "cn-decision-points-2025",
        "title": title,
        "kind": "cn-official",
        "source": SOURCE_NOTE,
        "pages": pages,
        "method": "pdftotext",
        "ocrPages": [],
        "parts": parts,
        "size": size,
    })
    manifest["documents"] = docs
    manifest["documentCount"] = len(docs)
    manifest["totalSize"] = sum(item.get("size") or 0 for item in docs)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    if not PDF_SRC.is_file():
        raise SystemExit(f"missing {PDF_SRC}")
    PDF_DEST.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PDF_SRC, PDF_DEST)
    raw = subprocess.run(["pdftotext", str(PDF_DEST), "-"], capture_output=True, check=True).stdout.decode("utf-8")
    parsed = parse_items(raw)
    sequences = [item["sequence"] for item in parsed]
    if sequences != list(range(1, len(parsed) + 1)):
        raise SystemExit(f"sequence gap: {sequences}")
    missing = [item["sequence"] for item in parsed if not item["caseFileNumber"] or not item["decisionPoint"] or not item["caseTitle"]]
    if missing:
        raise SystemExit(f"incomplete items: {missing}")
    curated = curated_index()
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    catalog["items"] = [item for item in catalog["items"] if item.get("year") != 2025]
    catalog["sources"] = [source for source in catalog["sources"] if source.get("year") != 2025]
    catalog["sources"].append({
        "year": 2025,
        "officialUrl": COLUMN_URL,
        "pdfUrl": "",
        "publishedOn": "",
        "source": SOURCE_NOTE,
        "localPdf": "Data/sources/cn-decision-points-2025.pdf",
        "noteZh": "已查国家知识产权局复审无效决定评析栏目，截至 2026-12-29 未见 2025 年度汇编发布页。PDF 由所有者提供，文本载明复审和无效审理部、2026 年 8 月。",
    })
    for item in parsed:
        catalog["items"].append({
            "id": f"cn-dp-2025-{item['sequence']:02d}",
            "year": 2025,
            "sequence": item["sequence"],
            "topicHeading": item["topicHeading"],
            "titleZh": item["titleZh"],
            "caseFileNumber": item["caseFileNumber"],
            "caseTitle": item["caseTitle"],
            "decisionPoint": item["decisionPoint"],
            "officialUrl": COLUMN_URL,
            "pdfUrl": "",
            "source": SOURCE_NOTE,
            "curatedCaseId": curated.get(item["caseFileNumber"]),
            "topics": topics_for(item),
        })
    catalog["itemCount"] = len(catalog["items"])
    catalog["noteZh"] = (
        "《专利复审无效典型案件决定要点汇编》目录。caseFileNumber 为汇编所载案件编号，不是无效决定号。"
        "汇编未载决定日，本目录不推断决定日。2025 年度汇编 PDF 由所有者提供；核对时国家知识产权局栏目仍只列出 2023、2024 年度汇编。"
    )
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    body, pages = pdf_pages(PDF_DEST)
    write_fulltext(body, pages)
    matched = sum(1 for item in catalog["items"] if item.get("year") == 2025 and item.get("curatedCaseId"))
    print(f"imported {len(parsed)} items, curated matches {matched}, pages {pages}, catalog {catalog['itemCount']}")


if __name__ == "__main__":
    main()
