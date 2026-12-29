#!/usr/bin/env python3
"""Finish US batch leftovers: guidance fulltext, PTAB outcomes, PDF retries, SPC pages."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urljoin

from enrich_us_batch2 import CACHE, FULLTEXT, MANIFEST, MAX_PART, extract_pdf, legal_basis, write_fulltext


ROOT = Path(__file__).resolve().parents[1]
GUIDANCE = ROOT / "Data" / "catalogs" / "official_guidance.json"
PTAB = ROOT / "Data" / "catalogs" / "us_ptab_catalog.json"
CN_CASES = ROOT / "Data" / "cases" / "cn.json"
DECISIONS = ROOT / "Data" / "catalogs" / "us_ptab_catalog.json"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
LISTING_PAGES = (
    "https://www.uspto.gov/patents/ptab/precedential-informative-decisions",
    "https://www.uspto.gov/patents/ptab/decisions-and-opinions/informative-opinions-0",
)
TRIAL_GUIDE_PDF = "https://www.uspto.gov/sites/default/files/documents/trial_practice_guide_nov2019_oct2025_web.pdf"
OUTCOMES = {"all-invalid", "partial-invalid", "maintained", "revoked-remanded"}


def curl_bytes(url, dest, timeout=120):
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "curl", "-fsSL", "--compressed", "--location", "--connect-timeout", "20",
            "--max-time", str(timeout), "--retry", "2", "-A", UA, "-o", str(dest), url,
        ],
        check=True,
        capture_output=True,
    )
    return dest.read_bytes()


def curl_pdf(url, dest):
    data = curl_bytes(url, dest)
    if not data.startswith(b"%PDF-"):
        raise ValueError("not a pdf")
    return data


def html_text(html):
    text = re.sub(r"(?is)<script[^>]*>.*?</script>", " ", html)
    text = re.sub(r"(?is)<style[^>]*>.*?</style>", " ", text)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&lt;", "<", text)
    text = re.sub(r"&gt;", ">", text)
    text = re.sub(r"&#\d+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def write_html_fulltext(doc_id, title, source, body):
    text = f"# {title}\n\n- id: `{doc_id}`\n- source: {source}\n- pages: 1\n- method: html\n\n{body.strip()}\n"
    FULLTEXT.mkdir(parents=True, exist_ok=True)
    from fulltext_format import write_packed

    written, size, _normalized = write_packed(FULLTEXT, doc_id, text)
    return {
        "id": doc_id,
        "title": title,
        "kind": "spc-page",
        "source": source,
        "pages": 1,
        "method": "html",
        "ocrPages": [],
        "parts": written,
        "size": size,
    }


def read_fulltext(doc):
    chunks = []
    for part in doc.get("parts") or []:
        raw = (FULLTEXT / part["file"]).read_text(encoding="utf-8")
        if part["file"].endswith(".js"):
            from fulltext_format import unpack_js
            chunks.append(unpack_js(raw))
        else:
            chunks.append(raw)
    return "\n".join(chunks)


def stated_outcome(text):
    plain = re.sub(r"\s+", " ", text)
    lower = plain.lower()
    order_at = max(lower.rfind("it is ordered"), lower.rfind("further ordered"), lower.rfind("we conclude"), lower.rfind("decision summary"))
    window = lower[order_at:] if order_at >= 0 else lower[-3500:]
    tail = lower[-2500:]

    denied = bool(re.search(
        r"petitions? (?:are|is) denied|no trials? (?:is|are) instituted|institution (?:is|was) denied|denying institution",
        window + " " + tail,
    ))
    instituted = bool(re.search(
        r"(?:review|trial) (?:is|are) instituted|hereby instituted|institution is granted",
        window,
    )) and not denied
    unpatentable = bool(re.search(
        r"claims?.{0,100}(?:are|is|have been shown(?: by a preponderance of the evidence)? to be) unpatentable|shown,? by a preponderance of the evidence,? that.{0,100}unpatentable",
        lower,
    ))
    not_shown = bool(re.search(
        r"not (?:demonstrated|shown|proved|established).{0,80}unpatentable|failed to (?:demonstrate|prove|show|establish).{0,60}unpatentab|has not (?:shown|demonstrated|proved).{0,50}unpatentable|claims?.{0,60}(?:are|is) not unpatentable",
        lower,
    ))
    remanded = bool(re.search(r"\b(?:reversed|vacated).{0,80}remanded\b|\bremanded\b", window + " " + tail))
    reversed_ = bool(re.search(r"\breversed\b", tail))
    affirmed = bool(re.search(r"\baffirmed\b", tail))
    rejection_reversed = bool(re.search(r"rejection.{0,50}(?:is |are )?reversed|reversed the (?:examiner'?s )?rejection", lower))
    rejection_affirmed = bool(re.search(r"rejection.{0,50}(?:is |are )?affirmed|affirmed the (?:examiner'?s )?rejection", lower))

    if denied and not instituted:
        return "maintained", "institution or petition denied"
    if instituted and not denied and not unpatentable and not not_shown:
        return "", "institution granted"
    if unpatentable and not_shown:
        return "partial-invalid", "some challenged claims unpatentable"
    if unpatentable and not not_shown:
        return "all-invalid", "claims unpatentable"
    if not_shown and not unpatentable:
        return "maintained", "claims not shown unpatentable"
    if remanded and (reversed_ or "vacated" in tail or "vacated" in window):
        return "revoked-remanded", "reversed or vacated and remanded"
    if (rejection_reversed or reversed_) and not (rejection_affirmed or affirmed) and not remanded:
        return "maintained", "rejection reversed"
    if (rejection_affirmed or affirmed) and not (rejection_reversed or reversed_):
        if re.search(r"reexamination|reissue", lower):
            return "all-invalid", "reexamination rejection affirmed"
        return "", "rejection affirmed"
    if affirmed and reversed_:
        return "partial-invalid", "affirmed in part and reversed in part"
    return "", ""


def excerpt(text):
    plain = re.sub(r"\s+", " ", text)
    for marker in ("FINAL WRITTEN DECISION", "DECISION ON APPEAL", "DECISION", "JUDGMENT", "ORDER"):
        idx = plain.upper().find(marker)
        if idx >= 0:
            return plain[idx:idx + 700]
    return plain[:700]


def norm(value):
    return re.sub(r"[^a-z0-9]", "", value.lower())


def case_keys(case_number):
    keys = []
    for num in re.findall(r"(?:IPR|PGR|CBM|DER)\s*\d{4}-\d{5}", case_number, re.I):
        keys.append(norm(num))
    for num in re.findall(r"\b\d{4}-\d{6}\b", case_number):
        keys.append(norm(num))
        keys.append(num.replace("-", ""))
    for num in re.findall(r"Int\.\s*([\d,]+)", case_number, re.I):
        keys.append(norm(num))
    return [key for key in keys if key and "xxx" not in key]


def paper_of(case_number, record):
    if record.get("paper"):
        return str(record["paper"])
    match = re.search(r"Paper\s+(\d+)", case_number, re.I)
    return match.group(1) if match else ""


def collect_listing_links():
    links = []
    cache = CACHE / "listings"
    cache.mkdir(parents=True, exist_ok=True)
    for index, url in enumerate(LISTING_PAGES):
        path = cache / f"list-{index}.html"
        try:
            curl_bytes(url, path, timeout=60)
        except subprocess.CalledProcessError:
            continue
        html = path.read_text(encoding="utf-8", errors="ignore")
        for href in re.findall(r'href="([^"]+\.pdf[^"]*)"', html, re.I):
            links.append(urljoin(url, href))
    # unique, preserve order
    seen = set()
    ordered = []
    for link in links:
        if link not in seen:
            seen.add(link)
            ordered.append(link)
    return ordered


def candidate_urls(record, listing_links, decision):
    urls = []
    official = record.get("officialUrl") or ""
    if ".pdf" in official.lower() or "download-documents" in official:
        urls.append(official)
    for link in (decision or {}).get("links") or []:
        url = link.get("url") or ""
        if url and url not in urls:
            urls.append(url)
    keys = case_keys(record.get("caseNumber") or "")
    paper = paper_of(record.get("caseNumber") or "", record)
    for link in listing_links:
        name = norm(link)
        if not keys or not any(key in name for key in keys):
            continue
        if paper and paper not in re.findall(r"\d+", link):
            # keep if the filename has the case number and no other paper marker
            if "paper" in name:
                continue
        if link not in urls:
            urls.append(link)
    return urls


def text_matches(record, text):
    keys = case_keys(record.get("caseNumber") or "")
    blob = norm(text[:4000] + text[-1500:])
    if keys and not any(key in blob for key in keys):
        return False
    paper = paper_of(record.get("caseNumber") or "", record)
    if paper and not re.search(rf"paper\s*(?:no\.?\s*)?{paper}\b", text, re.I):
        # older BPAI decisions may omit a paper label; require the case key only
        if re.search(r"paper", text[:2500], re.I):
            return False
    return True


def refresh_manifest(docs):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["documents"] = list(docs.values())
    manifest["documentCount"] = len(manifest["documents"])
    manifest["totalSize"] = sum(item.get("size") or 0 for item in manifest["documents"])
    methods = {}
    for item in manifest["documents"]:
        method = item.get("method") or "pdftotext"
        methods[method] = methods.get(method, 0) + 1
    manifest["methods"] = methods
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def extract_guidance(docs, gaps):
    catalog = json.loads(GUIDANCE.read_text(encoding="utf-8"))
    updated = 0
    for item in catalog["items"]:
        if item["jurisdiction"] != "US" or item.get("inContentDocuments"):
            continue
        url = item["officialUrl"]
        if item["id"] == "us-trial-practice-guide":
            url = TRIAL_GUIDE_PDF
            item["officialUrl"] = TRIAL_GUIDE_PDF
            item["version"] = "Consolidated Trial Practice Guide, November 2019, web update October 2025"
        pdf_path = CACHE / "guidance" / f"{item['id']}.pdf"
        try:
            if not pdf_path.is_file() or not pdf_path.read_bytes().startswith(b"%PDF-"):
                print("guidance", item["id"], flush=True)
                curl_pdf(url, pdf_path)
            body, pages, method = extract_pdf(pdf_path)
        except (subprocess.CalledProcessError, ValueError, OSError) as error:
            gaps.append({"id": item["id"], "reason": str(error), "url": url})
            continue
        doc = write_fulltext(item["id"], item["titleOrig"], url, body, pages, method)
        doc["kind"] = "guidance"
        docs[item["id"]] = doc
        updated += 1
    GUIDANCE.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return updated


def retry_ptab(docs, gaps):
    catalog = json.loads(PTAB.read_text(encoding="utf-8"))
    decisions = {item["id"]: item for item in json.loads(DECISIONS.read_text(encoding="utf-8"))["decisions"]}
    listing = collect_listing_links()
    recovered = 0
    still = []
    for record in catalog["records"]:
        if record["id"] in docs:
            continue
        decision = decisions.get(record.get("sourceId") or "")
        urls = candidate_urls(record, listing, decision)
        saved = False
        errors = []
        for url in urls:
            pdf_path = CACHE / f"{record['id']}.pdf"
            try:
                print("retry", record["id"], url, flush=True)
                curl_pdf(url, pdf_path)
                body, pages, method = extract_pdf(pdf_path)
                if not text_matches(record, body):
                    errors.append(f"文本未核对到案号或文书号：{url}")
                    continue
            except (subprocess.CalledProcessError, ValueError, OSError) as error:
                errors.append(f"{url}: {error}")
                continue
            docs[record["id"]] = write_fulltext(record["id"], record["titleOrig"], url, body, pages, method)
            record["officialUrl"] = url
            basis = legal_basis(body)
            holding = excerpt(body)
            record["legalBasis"] = basis or []
            record["headnoteOrig"] = holding
            record["summaryZh"] = "机器摘要，以官方原文为准。以下内容摘自已下载的官方决定文本：" + holding[:280]
            recovered += 1
            saved = True
            break
        if not saved:
            still.append({
                "id": record["id"],
                "caseNumber": record.get("caseNumber"),
                "reason": "官方备选链接仍未取得可核对的决定书 PDF",
                "tried": urls,
                "errors": errors[:6],
            })
    PTAB.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    gaps.extend(still)
    return recovered, len(still)


def fill_outcomes():
    catalog = json.loads(PTAB.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docs = {item["id"]: item for item in manifest["documents"]}
    filled = 0
    cleared = 0
    for record in catalog["records"]:
        doc = docs.get(record["id"])
        if not doc:
            record.pop("outcomeHint", None)
            continue
        text = read_fulltext(doc)
        outcome, phrase = stated_outcome(text)
        if outcome in OUTCOMES:
            record["outcomeHint"] = outcome
            record["outcomePhrase"] = phrase
            filled += 1
        else:
            if record.get("outcomeHint"):
                cleared += 1
            record.pop("outcomeHint", None)
            record.pop("outcomePhrase", None)
        if not record.get("legalBasis"):
            record["legalBasis"] = legal_basis(text)
    PTAB.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return filled, cleared


def retry_spc(docs, gaps):
    cases = json.loads(CN_CASES.read_text(encoding="utf-8"))["cases"]
    recovered = 0
    for case in cases:
        if not case["id"].startswith("cn-spc-"):
            continue
        if case["id"] in docs:
            continue
        url = case["officialUrl"]
        path = CACHE / "spc" / f"{case['id']}.html"
        try:
            print("spc", case["id"], flush=True)
            curl_bytes(url, path, timeout=40)
            html = path.read_text(encoding="utf-8", errors="ignore")
            text = html_text(html)
        except (subprocess.CalledProcessError, OSError) as error:
            gaps.append({"id": case["id"], "reason": str(error), "url": url})
            continue
        marker = "发布时间"
        start = text.find(marker)
        body = text[start:] if start >= 0 else text
        if len(body) < 400 or "最高法" not in body:
            gaps.append({"id": case["id"], "reason": "官方页面未给出可用正文", "url": url})
            continue
        docs[case["id"]] = write_html_fulltext(case["id"], case["titleOrig"], url, body)
        recovered += 1
    return recovered


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docs = {item["id"]: item for item in manifest["documents"]}
    gaps = []
    guidance = extract_guidance(docs, gaps)
    refresh_manifest(docs)
    recovered, pending = retry_ptab(docs, gaps)
    refresh_manifest(docs)
    filled, cleared = fill_outcomes()
    spc = retry_spc(docs, gaps)
    manifest = refresh_manifest(docs)
    Path("/tmp/us-batch2-leftover-gaps.json").write_text(json.dumps(gaps, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"guidance {guidance}, ptab recovered {recovered}, ptab pending {pending}, "
        f"outcomes {filled}, cleared {cleared}, spc {spc}, "
        f"fulltext {manifest['documentCount']} size {manifest['totalSize']}"
    )


if __name__ == "__main__":
    main()
