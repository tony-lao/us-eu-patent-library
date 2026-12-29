#!/usr/bin/env python3
"""Normalize the repository PTAB catalog into Data/catalogs/us_ptab_catalog.json.

Reads Content/PTAB Links/decisions.json and Sources/PatentPractice/Resources/Precedents.json
without modifying those source files.

    python3 -B Scripts/import_ptab_catalog.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PTAB_PATH = ROOT / "Data" / "catalogs" / "us_ptab_catalog.json"
PRECEDENTS_PATH = ROOT / "Sources" / "PatentPractice" / "Resources" / "Precedents.json"
OUTPUT = ROOT / "Data" / "catalogs" / "us_ptab_catalog.json"
FALLBACK_URL = "https://www.uspto.gov/patents/ptab/precedential-informative-decisions"


def slug(value):
    text = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return text or "record"


def official_url(decision):
    for link in decision.get("links") or []:
        url = (link or {}).get("url") or ""
        if url.startswith("http"):
            return url
    for url in decision.get("sourceUrls") or []:
        if str(url).startswith("http"):
            return url
    return FALLBACK_URL


def topics_for(decision):
    blob = " ".join(decision.get("topics") or []).lower()
    topics = []
    if "101" in blob or "eligibility" in blob or "abstract" in blob:
        topics.append("patentable-subject-matter")
    if "103" in blob or "obvious" in blob:
        topics.append("inventive-step")
    if "112" in blob or "written description" in blob or "enablement" in blob:
        topics.append("sufficient-disclosure")
    if "claim construction" in blob:
        topics.append("claim-construction")
    if "ex parte" in blob:
        topics.append("ex-parte-appeal")
    if "institution" in blob or "314" in blob or "325" in blob:
        topics.append("discretionary-institution")
    if "real part" in blob or "312" in blob:
        topics.append("petitioner-standing")
    if not topics:
        numbers = " ".join(decision.get("caseNumbers") or [])
        topics.append("ex-parte-appeal" if re.search(r"\d{4}-\d{6}", numbers) else "discretionary-institution")
    return topics


def case_number(decision):
    numbers = ", ".join(decision.get("caseNumbers") or [])
    paper = decision.get("paper")
    if paper:
        return f"{numbers}, Paper {paper}" if numbers else f"Paper {paper}"
    return numbers or decision.get("title") or decision["id"]


def status_for(decision):
    designations = decision.get("designations") or []
    label = ", ".join(designations) if designations else "undesignated"
    if decision.get("archived"):
        label += " · archived"
    return label


def normalize_decision(decision):
    title = decision.get("title") or decision["id"]
    number = case_number(decision)
    designations = decision.get("designations") or []
    return {
        "id": "us-" + slug(decision["id"]),
        "jurisdiction": "US",
        "authority": "USPTO Patent Trial and Appeal Board",
        "procedure": "PTAB decision imported from the repository catalog",
        "caseNumber": number,
        "titleZh": title,
        "titleOrig": title,
        "decisionDate": decision.get("decisionDate") or "1900",
        "status": status_for(decision),
        "topics": topics_for(decision),
        "legalBasis": ["See official PTAB decision"],
        "summaryZh": "本条由仓库既有 PTAB 目录导入，保留案名、案号、Paper 号、决定日和指定状态。中文说明只作检索辅助，裁决内容以 USPTO 官方文本为准。",
        "headnoteOrig": f"{title}. Designation: {', '.join(designations) or 'none'}.",
        "officialUrl": official_url(decision),
        "verifiedOn": "2026-12-29",
        "relatedIds": [],
        "sourceCatalog": "Content/PTAB Links/decisions.json",
        "sourceId": decision["id"],
        "designations": designations,
        "archived": bool(decision.get("archived")),
        "paper": decision.get("paper"),
    }


def main():
    ptab = json.loads(PTAB_PATH.read_text(encoding="utf-8"))
    precedents = json.loads(PRECEDENTS_PATH.read_text(encoding="utf-8"))
    records = []
    seen = set()
    for decision in ptab.get("decisions") or []:
        record = normalize_decision(decision)
        key = (re.sub(r"\s+", "", record["caseNumber"].upper()), record["decisionDate"], record["sourceId"])
        if key in seen:
            continue
        seen.add(key)
        records.append(record)
    payload = {
        "verifiedOn": "2026-12-29",
        "sourceRowCount": len(ptab.get("decisions") or []),
        "precedentSourceCount": len(precedents.get("cases") or []),
        "recordCount": len(records),
        "note": "Imported from the existing repository catalogs. Content/ and Sources/ were not modified. Records without a decision PDF use the official USPTO catalog URL.",
        "records": records,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"OK · PTAB source {payload['sourceRowCount']} · catalog {payload['recordCount']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
