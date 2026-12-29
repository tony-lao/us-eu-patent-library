#!/usr/bin/env python3
"""Fill CN legalBasis from citations that appear in official texts."""

from __future__ import annotations

import json
import re
from pathlib import Path

from fulltext_format import unpack_js


ROOT = Path(__file__).resolve().parents[1]
FULLTEXT = ROOT / "Data" / "fulltext"
MANIFEST = FULLTEXT / "manifest.json"

PATTERNS = (
    r"《?专利法实施细则》?\s*第\s*[零一二三四五六七八九十百0-9]+\s*条(?:\s*第\s*[零一二三四五六七八九十百0-9]+\s*款)?",
    r"《?专利法》?\s*第\s*[零一二三四五六七八九十百0-9]+\s*条(?:\s*第\s*[零一二三四五六七八九十百0-9]+\s*款)?",
    r"《专利审查指南》\s*第?\s*[零一二三四五六七八九十0-9]+\s*部分\s*第?\s*[零一二三四五六七八九十0-9]+\s*章(?:\s*第?\s*[0-9]+(?:\.[0-9]+)*\s*节)?",
)


def citations(text):
    found = []
    for pattern in PATTERNS:
        for match in re.finditer(pattern, text or ""):
            item = re.sub(r"\s+", "", match.group(0))
            if item not in found:
                found.append(item)
    return found[:12]


def fulltext_of(doc_id, docs):
    doc = docs.get(doc_id)
    if not doc:
        return ""
    chunks = []
    for part in doc.get("parts") or []:
        chunks.append(unpack_js((FULLTEXT / part["file"]).read_text(encoding="utf-8")))
    return "\n".join(chunks)


def merge_basis(existing, extra):
    found = list(existing or [])
    for item in extra:
        if item not in found:
            found.append(item)
    return found[:12]


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docs = {item["id"]: item for item in manifest["documents"]}

    cases_path = ROOT / "Data" / "cases" / "cn.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    curated_added = 0
    for case in cases["cases"]:
        text = " ".join([
            case.get("summaryZh") or "",
            case.get("headnoteOrig") or "",
            fulltext_of(case["id"], docs),
        ])
        before = list(case.get("legalBasis") or [])
        case["legalBasis"] = merge_basis(before, citations(text))
        if case["legalBasis"] != before:
            curated_added += 1
    cases_path.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    points_path = ROOT / "Data" / "catalogs" / "cn_decision_points.json"
    points = json.loads(points_path.read_text(encoding="utf-8"))
    point_added = 0
    year_doc = {2023: "cn-decision-points-2023", 2024: "cn-decision-points-2024", 2025: "cn-decision-points-2025"}
    compilation = {year: fulltext_of(doc_id, docs) for year, doc_id in year_doc.items()}
    for item in points["items"]:
        text = item.get("decisionPoint") or ""
        # Use the compilation only to confirm the same decision point is present; cite from the point itself.
        extra = citations(text)
        before = list(item.get("legalBasis") or [])
        item["legalBasis"] = merge_basis(before, extra)
        if item["legalBasis"] != before:
            point_added += 1
    points_path.write_text(json.dumps(points, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    official_path = ROOT / "Data" / "catalogs" / "cn_official_cases.json"
    official = json.loads(official_path.read_text(encoding="utf-8"))
    official_added = 0
    for item in official.get("items") or []:
        text = " ".join([
            item.get("summaryZh") or "",
            item.get("headnoteOrig") or "",
            fulltext_of(item["id"], docs),
        ])
        before = list(item.get("legalBasis") or [])
        item["legalBasis"] = merge_basis(before, citations(text))
        if item["legalBasis"] != before:
            official_added += 1
    official_path.write_text(json.dumps(official, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    pending_path = ROOT / "Data" / "catalogs" / "cn_pending.json"
    pending = json.loads(pending_path.read_text(encoding="utf-8"))
    pending_added = 0
    for item in pending.get("items") or []:
        text = " ".join([
            item.get("titleZh") or "",
            item.get("reasonZh") or "",
            fulltext_of(item["id"], docs),
        ])
        before = list(item.get("legalBasis") or [])
        item["legalBasis"] = merge_basis(before, citations(text))
        if item["legalBasis"] != before:
            pending_added += 1
    pending_path.write_text(json.dumps(pending, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"curated updated {curated_added}, decision points updated {point_added}, official updated {official_added}, pending updated {pending_added}")
    print("compilation chars", {year: len(text) for year, text in compilation.items()})


if __name__ == "__main__":
    main()
