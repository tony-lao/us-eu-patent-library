#!/usr/bin/env python3
"""Download official EPO T-decision PDFs and store one normalized fulltext copy."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from pathlib import Path

from enrich_us_batch2 import CACHE, extract_pdf, write_fulltext
from fulltext_format import unpack_js


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "Data" / "catalogs" / "epo_boa_catalog.jsonl"
MANIFEST = ROOT / "Data" / "fulltext" / "manifest.json"
FULLTEXT = ROOT / "Data" / "fulltext"
FAILURES = ROOT / ".cache" / "epo-t-failures.json"
PDF_BASE = "https://www.epo.org/boards-of-appeal/decisions/pdf/"
PAUSE = 0.4


def load_rows():
    return [json.loads(line) for line in CATALOG.read_text(encoding="utf-8").splitlines() if line.strip()]


def save_rows(rows):
    CATALOG.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def refresh_manifest(docs):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["documents"] = list(docs.values())
    manifest["documentCount"] = len(manifest["documents"])
    manifest["totalSize"] = sum(item.get("size") or 0 for item in manifest["documents"])
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def versions(item):
    ordered = []
    for value in item.get("languageVersions") or []:
        low = value.lower()
        if low not in ordered:
            ordered.append(low)
    ref = (item.get("zenodoReference") or "").lower()
    if ref and ref not in ordered:
        ordered.append(ref)
    stem = re.sub(r"(dp|dx|ep|ex|fp|eu)\d+$", "", ref or (ordered[0] if ordered else ""))
    if stem:
        for suffix in ("eu1", "ex1", "ep1", "dx1", "dp1", "fp1"):
            candidate = stem + suffix
            if candidate not in ordered:
                ordered.append(candidate)
    # Prefer the catalog's own reference, then an English text.
    ordered.sort(key=lambda value: (0 if value == ref else 1, 0 if "e" in value[-3:] else 1, value))
    return ordered


def download(item):
    errors = []
    folder = CACHE / "epo-t"
    folder.mkdir(parents=True, exist_ok=True)
    for version in versions(item):
        url = PDF_BASE + version + ".pdf"
        dest = folder / f"{version}.pdf"
        try:
            if not dest.is_file() or dest.read_bytes()[:4] != b"%PDF":
                time.sleep(PAUSE)
                subprocess.run(
                    ["curl", "-fsSL", "--compressed", "--location", "--connect-timeout", "20", "--max-time", "90",
                     "--retry", "2", "-A", "Mozilla/5.0", "-o", str(dest), url],
                    check=True, capture_output=True,
                )
            if dest.read_bytes()[:4] != b"%PDF":
                raise ValueError("not a pdf")
            return dest, url
        except (subprocess.CalledProcessError, ValueError, OSError) as error:
            errors.append(f"{version}: {error}")
            if dest.exists() and dest.read_bytes()[:4] != b"%PDF":
                dest.unlink()
    raise RuntimeError("; ".join(errors[:4]) or "no official PDF")


def ocr_language(pdf_path):
    name = Path(pdf_path).name.lower()
    if re.search(r"d[a-z]\d+\.pdf$", name):
        return "deu"
    if re.search(r"f[a-z]\d+\.pdf$", name):
        return "fra"
    return "eng"


def ocr_pdf(pdf_path):
    import tempfile

    info = subprocess.run(["pdfinfo", str(pdf_path)], capture_output=True, text=True)
    pages = 0
    for line in info.stdout.splitlines():
        if line.startswith("Pages:"):
            pages = int(line.split(":", 1)[1])
    language = ocr_language(pdf_path)
    chunks = []
    with tempfile.TemporaryDirectory() as directory:
        prefix = Path(directory) / "page"
        subprocess.run(
            ["pdftoppm", "-png", "-r", "130", str(pdf_path), str(prefix)],
            check=True, capture_output=True,
        )
        images = sorted(Path(directory).glob("page*.png"))

        def read_page(item):
            index, image = item
            ocr = subprocess.run(
                ["tesseract", str(image), "stdout", "-l", language, "--psm", "6"],
                capture_output=True,
                env={**__import__("os").environ, "OMP_THREAD_LIMIT": "1"},
            )
            text = ocr.stdout.decode("utf-8", "ignore")
            return index, text

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(read_page, enumerate(images, start=1)))
        for index, text in results:
            chunks.append(f"\n\n----- 第 {index} 页 / page {index} -----\nOCR识别，以原文为准\n{text.strip()}\n")
    return "".join(chunks).strip() + "\n", pages or len(chunks), "ocr"


def extract(pdf_path):
    raw = subprocess.run(["pdftotext", str(pdf_path), "-"], capture_output=True)
    text = raw.stdout.decode("utf-8", "ignore")
    pages = text.split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    compact = re.sub(r"\s+", "", text)
    if len(compact) >= 200 and pages:
        chunks = []
        for index, page in enumerate(pages, start=1):
            chunks.append(f"\n\n----- 第 {index} 页 / page {index} -----\n{page.strip()}\n")
        return "".join(chunks).strip() + "\n", len(pages), "pdftotext"
    return ocr_pdf(pdf_path)


def legal_basis(text):
    found = []
    patterns = (
        r"Articles?\s+\d+[a-z]?(?:\(\d+\))?(?:\s*(?:,|and|/)\s*\d+[a-z]?(?:\(\d+\))?)*\s*EPC",
        r"Art\.\s*\d+[a-z]?(?:\(\d+\))?\s*EPC",
        r"Rules?\s+\d+[a-z]?(?:\(\d+\))?\s*EPC",
        r"R\.\s*\d+[a-z]?(?:\(\d+\))?\s*EPC",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.I):
            item = re.sub(r"\s+", " ", match.group(0)).strip(" .,;")
            if item not in found:
                found.append(item)
    return found[:24]


def outcome_of(text):
    tail = text[-3500:].lower()
    whole = text.lower()
    window = tail if len(tail) > 200 else whole
    if re.search(r"case is remitted|remitted to the department|zurückverwiesen|affaire .* renvoy", window):
        return "revoked-remanded"
    if re.search(r"patent (?:is|be) revoked|patent revoked|widerrufen|brevet est révoqué", window):
        if re.search(r"maintained in amended form|aufrechterhalten", window):
            return "partial-invalid"
        return "all-invalid"
    if re.search(r"maintained in amended form|in amended form", window):
        return "partial-invalid"
    if re.search(r"appeal is dismissed|appeal is rejected|appeal .{0,180} is rejected|beschwerde wird zurückgewiesen|appeal dismissed", window):
        return "maintained"
    if re.search(r"maintained as granted|patent is maintained", window):
        return "maintained"
    return ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="Stop after this many new decisions. 0 means all remaining.")
    args = parser.parse_args()
    rows = load_rows()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docs = {item["id"]: item for item in manifest["documents"]}
    failures = []
    if FAILURES.is_file():
        failures = json.loads(FAILURES.read_text(encoding="utf-8"))
    failed_ids = {item["id"] for item in failures}
    done = 0
    for item in rows:
        if item.get("caseCode") != "T" or item["id"] in docs:
            continue
        if args.limit and done >= args.limit:
            break
        try:
            pdf, url = download(item)
            body, pages, method = extract(pdf)
            if len(re.sub(r"\s+", "", body)) < 200:
                raise RuntimeError("extracted text too short")
        except Exception as error:
            if item["id"] not in failed_ids:
                failures.append({"id": item["id"], "decisionNumber": item["decisionNumber"], "reason": str(error)[:240]})
                failed_ids.add(item["id"])
            print("fail", item["decisionNumber"], error, flush=True)
            continue
        docs[item["id"]] = write_fulltext(item["id"], item["decisionNumber"], url, body, pages, method)
        docs[item["id"]]["kind"] = "epo-t"
        item["officialUrl"] = url
        basis = legal_basis(body)
        if basis:
            item["legalBasis"] = basis
        outcome = outcome_of(body)
        if outcome:
            item["outcomeHint"] = outcome
        done += 1
        if done % 25 == 0:
            save_rows(rows)
            refresh_manifest(docs)
            FAILURES.write_text(json.dumps(failures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print("progress", done, item["decisionNumber"], flush=True)
    save_rows(rows)
    manifest = refresh_manifest(docs)
    FAILURES.parent.mkdir(parents=True, exist_ok=True)
    FAILURES.write_text(json.dumps(failures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    have = sum(1 for row in rows if row.get("caseCode") == "T" and row["id"] in docs)
    print(f"added {done}, T fulltext {have}, failures {len(failures)}, docs {manifest['documentCount']} size {manifest['totalSize']}")


if __name__ == "__main__":
    main()
