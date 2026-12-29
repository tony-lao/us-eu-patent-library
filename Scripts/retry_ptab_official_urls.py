#!/usr/bin/env python3
"""Retry missing PTAB catalog PDFs against additional official USPTO URL patterns."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote

from enrich_us_batch2 import CACHE, extract_pdf, legal_basis, write_fulltext
from enrich_us_batch2_leftovers import (
    MANIFEST,
    PTAB,
    curl_pdf,
    excerpt,
    fill_outcomes,
    paper_of,
    refresh_manifest,
    text_matches,
)


ROOT = Path(__file__).resolve().parents[1]


def constructed(record):
    case = record.get("caseNumber") or ""
    paper = paper_of(case, record)
    urls = []
    proceedings = re.findall(r"(?:IPR|PGR|CBM)\d{4}-\d{5}", case, re.I)
    for proceeding in proceedings[:1]:
        compact = proceeding.replace("-", "")
        names = []
        if paper:
            names.extend([
                f"{proceeding}Paper{paper}.pdf",
                f"{compact}Paper{paper}.pdf",
                f"{proceeding} Paper {paper}.pdf",
                f"{proceeding}_Paper_{paper}.pdf",
                f"{proceeding.lower()}-paper{paper}.pdf",
                f"{proceeding}Paper{paper}Decision.pdf",
                f"{proceeding} POP Decision - Paper {paper}.pdf",
                f"{proceeding} Decision under POP Review.pdf",
            ])
        names.append(f"{proceeding}.pdf")
        for name in names:
            urls.append("https://www.uspto.gov/sites/default/files/documents/" + quote(name))
    appeals = re.findall(r"\b(\d{4}-\d{6})\b", case)
    for appeal in appeals[:1]:
        compact = appeal.replace("-", "")
        for name in (
            f"fd{appeal}.pdf",
            f"fd{compact}.pdf",
            f"fd{compact}_1.pdf",
            f"{appeal}.pdf",
        ):
            urls.append("https://www.uspto.gov/sites/default/files/ip/boards/bpai/decisions/inform/" + name)
            urls.append("https://www.uspto.gov/sites/default/files/ip/boards/bpai/decisions/prec/" + name)
            urls.append("https://www.uspto.gov/sites/default/files/documents/" + name)
    interferences = re.findall(r"Int\.\s*([\d,]+)", case, re.I)
    for number in interferences[:1]:
        compact = number.replace(",", "")
        if paper:
            for name in (f"{compact}-{paper}.pdf", f"{compact}_{paper}.pdf", f"{compact}.pdf"):
                urls.append("https://www.uspto.gov/sites/default/files/ip/boards/bpai/decisions/inform/" + name)
                urls.append("http://www.uspto.gov/ip/boards/bpai/decisions/inform/" + name)
    # unique
    seen = set()
    ordered = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            ordered.append(url)
    return ordered


def main():
    catalog = json.loads(PTAB.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docs = {item["id"]: item for item in manifest["documents"]}
    recovered = 0
    pending = []
    for record in catalog["records"]:
        if record["id"] in docs:
            continue
        urls = constructed(record)
        saved = False
        errors = []
        for url in urls:
            pdf_path = CACHE / f"{record['id']}-retry.pdf"
            try:
                curl_pdf(url, pdf_path)
                body, pages, method = extract_pdf(pdf_path)
                if not text_matches(record, body):
                    errors.append("mismatch " + url)
                    continue
            except Exception as error:
                errors.append(str(error)[:80])
                continue
            print("recovered", record["caseNumber"], url, flush=True)
            docs[record["id"]] = write_fulltext(record["id"], record["titleOrig"], url, body, pages, method)
            record["officialUrl"] = url
            holding = excerpt(body)
            record["legalBasis"] = legal_basis(body)
            record["headnoteOrig"] = holding
            record["summaryZh"] = "机器摘要，以官方原文为准。以下内容摘自已下载的官方决定文本：" + holding[:280]
            recovered += 1
            saved = True
            break
        if not saved:
            pending.append({"id": record["id"], "caseNumber": record.get("caseNumber"), "tried": len(urls)})
    PTAB.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    refresh_manifest(docs)
    filled, cleared = fill_outcomes()
    Path("/tmp/ptab-retry2.json").write_text(json.dumps(pending, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"recovered {recovered}, pending {len(pending)}, outcomes {filled}, cleared {cleared}")


if __name__ == "__main__":
    main()
