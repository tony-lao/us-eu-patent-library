#!/usr/bin/env python3
"""Import and deduplicate EPO Board of Appeal headnotes from the Zenodo CSV.

The March 2026 Zenodo release (record 19129523) republishes official EPO
Boards of Appeal headnotes and catchwords. This script collapses language
versions of the same decision and writes:

- Data/catalogs/epo_enlarged_board.json for G/R decisions
- Data/catalogs/epo_boa_catalog.jsonl for every board type

The full CSV is not stored in git.

    python3 -B Scripts/import_epo_headnotes.py --csv /path/to/ep_appeal_decisions.csv
    python3 -B Scripts/import_epo_headnotes.py --download
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "Data" / "catalogs" / "epo_enlarged_board.json"
FULL_OUTPUT = ROOT / "Data" / "catalogs" / "epo_boa_catalog.jsonl"
ZENODO_CSV = "https://zenodo.org/api/records/19129523/files/ep_appeal_decisions.csv/content"
ZENODO_RECORD = "https://zenodo.org/records/19129523"
EPO_DECISIONS = "https://www.epo.org/en/case-law-appeals/decisions"
BOARD_CODES = {"G", "R", "T", "J", "D", "W"}
csv.field_size_limit(min(sys.maxsize, 8 * 1024 * 1024))


def decode_csv(raw):
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise SystemExit("无法解码 Zenodo CSV")


def load_rows(path):
    text = decode_csv(Path(path).read_bytes())
    return list(csv.DictReader(text.splitlines()))


def download_csv(destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(ZENODO_CSV, timeout=60) as response:
        destination.write_bytes(response.read())
    return destination


def decision_number(case_code, appeal_number, year):
    number = str(int(appeal_number))
    short_year = year[-2:]
    return f"{case_code} {number}/{short_year}"


def prefer_english(rows):
    english = [row for row in rows if row.get("ep-headnote-language") == "EN" and row.get("ep-headnote")]
    if english:
        english.sort(key=lambda row: (0 if row["Reference"].endswith("EX1") else 1, row["Reference"]))
        return english[0]
    nonempty = [row for row in rows if row.get("ep-headnote")]
    return nonempty[0] if nonempty else rows[0]


def clean(value):
    text = (value or "").strip()
    return "" if text == "None" else text


def build_records(rows, codes):
    grouped = defaultdict(list)
    source_rows = 0
    kept_rows = 0
    for row in rows:
        source_rows += 1
        if row.get("Case Code") not in codes:
            continue
        kept_rows += 1
        key = (row["Case Code"], row["Appeal Number"], row["Year"])
        grouped[key].append(row)

    decisions = []
    for (case_code, appeal_number, year), versions in grouped.items():
        chosen = prefer_english(versions)
        languages = sorted(
            {
                row.get("ep-headnote-language")
                for row in versions
                if row.get("ep-headnote-language") and row.get("ep-headnote-language") != "None"
            }
        )
        decisions.append(
            {
                "id": f"epo-{case_code.lower()}-{int(appeal_number)}-{year}",
                "decisionNumber": decision_number(case_code, appeal_number, year),
                "caseCode": case_code,
                "caseYear": year,
                "language": chosen.get("ep-headnote-language") or "",
                "languages": languages,
                "headnote": clean(chosen.get("ep-headnote")),
                "catchword": clean(chosen.get("ep-catchword")),
                "zenodoReference": chosen.get("Reference") or "",
                "languageVersions": sorted({row.get("Reference") or "" for row in versions}),
                "officialUrl": EPO_DECISIONS,
                "source": ZENODO_RECORD,
            }
        )
    decisions.sort(
        key=lambda item: (
            item["caseCode"],
            item["caseYear"],
            int(item["decisionNumber"].split()[1].split("/")[0]),
        )
    )
    return source_rows, kept_rows, decisions


def write_enlarged(source_rows, kept_rows, decisions):
    catalog = {
        "verifiedOn": "2026-12-29",
        "source": {
            "title": "Headnotes and Catchwords of EPO Board of Appeal Decisions",
            "zenodo": ZENODO_RECORD,
            "doi": "10.5281/zenodo.19129523",
            "license": "CC BY 4.0",
            "file": "ep_appeal_decisions.csv",
            "note": "March 2026 release derived from EPO BDDS Product 14.6. This file keeps the G/R subset. The full board catalog is Data/catalogs/epo_boa_catalog.jsonl. Decision dates are not present in the CSV and are not inferred.",
        },
        "sourceRowCount": source_rows,
        "enlargedBoardRowCount": kept_rows,
        "decisionCount": len(decisions),
        "decisions": decisions,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return catalog


def write_full(decisions):
    FULL_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with FULL_OUTPUT.open("w", encoding="utf-8") as handle:
        for item in decisions:
            handle.write(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Build EPO Board of Appeal headnote catalogs.")
    parser.add_argument("--csv", help="Local path to ep_appeal_decisions.csv")
    parser.add_argument("--download", action="store_true", help="Download the Zenodo CSV to a temporary file")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    csv_path = args.csv
    if args.download:
        csv_path = str(download_csv(Path("/tmp/ep_appeal_decisions.csv")))
    if not csv_path:
        raise SystemExit("请提供 --csv 或 --download")
    rows = load_rows(csv_path)
    source_rows, gr_rows, enlarged = build_records(rows, {"G", "R"})
    _, kept_rows, full = build_records(rows, BOARD_CODES)
    write_enlarged(source_rows, gr_rows, enlarged)
    write_full(full)
    print(
        f"OK · source rows {source_rows} · kept rows {kept_rows} · "
        f"deduplicated decisions {len(full)} · G/R decisions {len(enlarged)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
