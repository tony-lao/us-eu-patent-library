#!/usr/bin/env python3
"""Parse EPO BDDS Product 14.6 Boards of Appeal XML into the compact catalog.

Uses only the Python 3.8+ standard library. Full decision text is not written
to the repository. Official BDDS fields replace Zenodo-derived fields when both
describe the same decision.

    python3 -B Scripts/import_epo_bdds.py --zip /path/to/EPDecisions_September2026.zip
    python3 -B Scripts/import_epo_bdds.py --xml-dir /path/to/xml
    python3 -B Scripts/import_epo_bdds.py --probe

The public product metadata is readable without an EPO account. The September
2026 delivery file download returned an error without an authenticated BDDS
session, so this script does not invent decision records when the XML is absent.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "Data" / "catalogs" / "epo_boa_catalog.jsonl"
ENLARGED = ROOT / "Data" / "catalogs" / "epo_enlarged_board.json"
PRODUCT_URL = "https://publication-bdds.apps.epo.org/bdds/bdds-bff-service/prod/api/public/products/21"
DECISION_HOME = "https://www.epo.org/en/case-law-appeals/decisions"
BOARD_CODES = {"G", "R", "T", "J", "D", "W"}
CASE_RE = re.compile(r"\b([GRTJDW])\s*0*(\d{1,4})\s*/\s*(\d{2})\b", re.I)
ARTICLE_RE = re.compile(r"\b(?:Art(?:icle)?\.?\s*)(\d+[a-z]?(?:\(\d+\))?)\s*EPC\b", re.I)


def local(tag):
    return tag.rsplit("}", 1)[-1]


def text_of(element):
    return re.sub(r"\s+", " ", "".join(element.itertext())).strip()


def normalize_decision(value):
    match = CASE_RE.search(value or "")
    if not match:
        return ""
    return f"{match.group(1).upper()} {int(match.group(2))}/{match.group(3)}"


def iso_date(value):
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 8:
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:]}"
    match = re.search(r"(\d{4}-\d{2}-\d{2})", value or "")
    return match.group(1) if match else ""


def official_url(decision_number):
    # The public decision PDF name includes a language suffix that the XML
    # metadata does not always expose. Keep the official decisions index
    # rather than inventing a PDF path.
    return DECISION_HOME


def parse_decision_element(element):
    blob = text_of(element)
    number = ""
    for attr in ("id", "decision", "case-number", "ecli"):
        number = normalize_decision(element.attrib.get(attr, ""))
        if number:
            break
    if not number:
        number = normalize_decision(blob[:400])
    if not number:
        return None
    fields = {}
    for child in element.iter():
        name = local(child.tag).lower()
        value = text_of(child)
        if value and name not in fields:
            fields[name] = value
    date = ""
    for key in ("ep-date-of-decision", "date-of-decision", "decision-date", "date"):
        if key in fields:
            date = iso_date(fields[key])
            if date:
                break
    if not date:
        date = iso_date(blob[:500])
    headnote = ""
    for key in ("ep-headnote", "headnote", "catchword", "ep-catchword"):
        if fields.get(key):
            headnote = fields[key][:1200]
            break
    order = ""
    for key in ("ep-order", "order", "decision-order"):
        if fields.get(key):
            order = fields[key][:500]
            break
    articles = sorted(set(ARTICLE_RE.findall(blob)))
    code = number.split()[0]
    short_year = int(number.split("/")[1])
    case_year = f"{1900 + short_year if short_year >= 78 else 2000 + short_year}"
    return {
        "id": f"epo-{code.lower()}-{int(number.split()[1].split('/')[0])}-{case_year}",
        "decisionNumber": number,
        "caseCode": code,
        "caseYear": case_year,
        "decisionDate": date,
        "procedure": fields.get("procedure") or fields.get("ep-procedure") or "",
        "outcome": order,
        "epcArticles": articles,
        "headnote": headnote,
        "language": element.attrib.get("lang") or element.attrib.get("{http://www.w3.org/XML/1998/namespace}lang") or "",
        "officialUrl": official_url(number),
        "source": "EPO BDDS Product 14.6",
    }


def iter_xml_bytes(raw):
    root = ElementTree.fromstring(raw)
    found = False
    for element in root.iter():
        name = local(element.tag).lower()
        if name in {"ep-decision", "decision", "board-of-appeal-decision"}:
            record = parse_decision_element(element)
            if record:
                found = True
                yield record
    if not found:
        record = parse_decision_element(root)
        if record:
            yield record


def load_xml_source(zip_path, xml_dir):
    records = []
    if zip_path:
        with zipfile.ZipFile(zip_path) as archive:
            for name in archive.namelist():
                if name.lower().endswith(".xml"):
                    records.extend(iter_xml_bytes(archive.read(name)))
    if xml_dir:
        for path in sorted(Path(xml_dir).rglob("*.xml")):
            records.extend(iter_xml_bytes(path.read_bytes()))
    return records


def load_existing():
    rows = []
    if CATALOG.is_file():
        for line in CATALOG.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


def merge(existing, bdds_rows):
    by_number = {}
    for row in existing:
        by_number[row["decisionNumber"]] = dict(row)
    added = 0
    updated = 0
    for row in bdds_rows:
        current = by_number.get(row["decisionNumber"])
        if current is None:
            by_number[row["decisionNumber"]] = row
            added += 1
            continue
        merged = dict(current)
        for key in ("decisionDate", "procedure", "outcome", "epcArticles", "headnote", "language", "officialUrl"):
            value = row.get(key)
            if value:
                merged[key] = value
        merged["source"] = "EPO BDDS Product 14.6"
        if current.get("source") and "Zenodo" in str(current.get("source")):
            merged["zenodoReference"] = current.get("zenodoReference") or current.get("source")
        by_number[row["decisionNumber"]] = merged
        updated += 1
    decisions = sorted(
        by_number.values(),
        key=lambda item: (item.get("caseCode") or "", item.get("caseYear") or "", item["decisionNumber"]),
    )
    return decisions, added, updated


def write_catalog(decisions):
    CATALOG.parent.mkdir(parents=True, exist_ok=True)
    with CATALOG.open("w", encoding="utf-8") as handle:
        for item in decisions:
            slim = {
                "id": item["id"],
                "decisionNumber": item["decisionNumber"],
                "caseCode": item.get("caseCode") or item["decisionNumber"].split()[0],
                "caseYear": item.get("caseYear") or "",
                "language": item.get("language") or "",
                "languages": item.get("languages") or [],
                "headnote": item.get("headnote") or "",
                "catchword": item.get("catchword") or "",
                "zenodoReference": item.get("zenodoReference") or "",
                "languageVersions": item.get("languageVersions") or [],
                "officialUrl": item.get("officialUrl") or DECISION_HOME,
                "source": item.get("source") or "",
            }
            if item.get("decisionDate"):
                slim["decisionDate"] = item["decisionDate"]
            if item.get("outcome"):
                slim["outcome"] = item["outcome"]
            if item.get("epcArticles"):
                slim["epcArticles"] = item["epcArticles"]
            if item.get("procedure"):
                slim["procedure"] = item["procedure"]
            handle.write(json.dumps(slim, ensure_ascii=False, separators=(",", ":")) + "\n")
    enlarged = [item for item in decisions if item.get("caseCode") in {"G", "R"}]
    if ENLARGED.is_file():
        payload = json.loads(ENLARGED.read_text(encoding="utf-8"))
        payload["decisionCount"] = len(enlarged)
        payload["decisions"] = enlarged
        payload.setdefault("source", {})["bddsMerge"] = "Official BDDS fields replace Zenodo fields when import_epo_bdds.py is run on the XML delivery."
        ENLARGED.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def probe():
    import urllib.request

    with urllib.request.urlopen(PRODUCT_URL, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    print(json.dumps({"id": payload.get("id"), "name": payload.get("name"), "deliveries": [
        {
            "deliveryId": item.get("deliveryId"),
            "deliveryName": item.get("deliveryName"),
            "files": [
                {"itemId": file.get("itemId"), "itemName": file.get("itemName"), "fileSize": file.get("fileSize")}
                for file in item.get("items") or []
            ],
        }
        for item in payload.get("deliveries") or []
    ]}, ensure_ascii=False, indent=2))
    return 0


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Import EPO BDDS Boards of Appeal XML.")
    parser.add_argument("--zip", help="Local BDDS zip delivery")
    parser.add_argument("--xml-dir", help="Directory of extracted BDDS XML files")
    parser.add_argument("--probe", action="store_true", help="Print public product metadata and exit")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.probe:
        return probe()
    if not args.zip and not args.xml_dir:
        raise SystemExit("请提供 --zip 或 --xml-dir。未取得 XML 时不要改写目录。")
    bdds_rows = load_xml_source(args.zip, args.xml_dir)
    if not bdds_rows:
        raise SystemExit("XML 中没有解析到上诉委员会决定。")
    # language variants collapse to one decision; later official fields win
    collapsed = {}
    for row in bdds_rows:
        collapsed[row["decisionNumber"]] = row
    decisions, added, updated = merge(load_existing(), list(collapsed.values()))
    write_catalog(decisions)
    size = CATALOG.stat().st_size
    if size > 10 * 1024 * 1024:
        raise SystemExit(f"目录文件超过 10 MB：{size}")
    print(
        f"OK · BDDS decisions {len(collapsed)} · added {added} · updated {updated} · catalog {len(decisions)} · bytes {size}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
