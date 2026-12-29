#!/usr/bin/env python3
"""Reserved USPTO PTAB Open Data Portal importer.

This interface is not enabled in the current batch. The script reads
USPTO_ODP_API_KEY, but it does not call the live API unless --execute is
passed. The repository workflow is manual and currently exits before any
request.

    python3 -B Scripts/import_ptab_odp.py
    python3 -B Scripts/import_ptab_odp.py --execute

Do not run --execute until a key is available and the reserved status is lifted.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXISTING = ROOT / "Data" / "catalogs" / "us_ptab_catalog.json"
OUTPUT = ROOT / "Data" / "catalogs" / "us_ptab_odp_catalog.jsonl"
PROCEEDINGS = "https://api.uspto.gov/api/v1/patent/trials/proceedings/search"
DECISIONS = "https://api.uspto.gov/api/v1/patent/trials/decisions/search"
RESERVED_MESSAGE = (
    "PTAB ODP importer is reserved and not enabled. "
    "No request was sent. Set USPTO_ODP_API_KEY and pass --execute only after the interface is enabled."
)


def existing_keys():
    if not EXISTING.is_file():
        return set()
    payload = json.loads(EXISTING.read_text(encoding="utf-8"))
    keys = set()
    for record in payload.get("records") or []:
        number = str(record.get("caseNumber") or record.get("trialNumber") or "")
        if number:
            keys.add(number.replace(" ", "").upper())
    return keys


def fetch_page(url, key, start, rows):
    query = urllib.parse.urlencode({"start": start, "rows": rows})
    request = urllib.request.Request(
        f"{url}?{query}",
        headers={"x-api-key": key, "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def page_records(url, key, bag_name, rows=100):
    start = 0
    while True:
        payload = fetch_page(url, key, start, rows)
        batch = payload.get(bag_name) or payload.get("results") or []
        if not batch:
            break
        for item in batch:
            yield item
        if len(batch) < rows:
            break
        start += rows


def normalize(item, kind):
    number = (
        item.get("trialNumber")
        or item.get("proceedingNumber")
        or item.get("patentTrialProceedingNumber")
        or ""
    )
    return {
        "kind": kind,
        "caseNumber": number,
        "decisionDate": item.get("decisionDate") or item.get("proceedingFilingDate") or "",
        "patentNumber": item.get("patentNumber") or "",
        "officialUrl": "https://data.uspto.gov/ptab/trials/decisions",
        "source": "USPTO ODP PTAB API v3",
    }


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Reserved PTAB ODP importer.")
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Call the live ODP API. Disabled for the current reserved batch.",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if not args.execute:
        print(RESERVED_MESSAGE)
        return 0
    key = os.environ.get("USPTO_ODP_API_KEY", "").strip()
    if not key:
        print("缺少环境变量 USPTO_ODP_API_KEY，未调用 API。", file=sys.stderr)
        return 2
    known = existing_keys()
    written = 0
    skipped = 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8") as handle:
        for kind, url, bag in (
            ("proceeding", PROCEEDINGS, "patentTrialProceedingDataBag"),
            ("decision", DECISIONS, "patentTrialDocumentDataBag"),
        ):
            for item in page_records(url, key, bag):
                record = normalize(item, kind)
                compact = record["caseNumber"].replace(" ", "").upper()
                if compact and compact in known:
                    skipped += 1
                    continue
                handle.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
                written += 1
    print(f"OK · wrote {written} · skipped existing {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
