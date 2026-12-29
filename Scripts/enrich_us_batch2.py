#!/usr/bin/env python3
"""Download PTAB catalog decision PDFs and extract text, citations, and outcomes."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "Data" / "catalogs" / "us_ptab_catalog.json"
FULLTEXT = ROOT / "Data" / "fulltext"
MANIFEST = FULLTEXT / "manifest.json"
CACHE = ROOT / ".cache" / "us-batch2"
MAX_PART = 5_000_000


def curl_pdf(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["curl", "-fsSL", "--compressed", "--location", "--connect-timeout", "20", "--max-time", "120",
         "--retry", "2", "-A", "Mozilla/5.0", "-o", str(dest), url],
        check=True, capture_output=True,
    )
    data = dest.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise ValueError("not a pdf")
    return data


def extract_pdf(pdf_path):
    info = subprocess.run(["pdfinfo", str(pdf_path)], capture_output=True, text=True)
    pages = 0
    for line in info.stdout.splitlines():
        if line.startswith("Pages:"):
            pages = int(line.split(":", 1)[1])
    chunks = []
    methods = set()
    for page in range(1, pages + 1):
        result = subprocess.run(
            ["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(pdf_path), "-"],
            capture_output=True,
        )
        text = result.stdout.decode("utf-8", "ignore")
        method = "pdftotext"
        if len(re.sub(r"\s+", "", text)) < 40:
            with tempfile.TemporaryDirectory() as directory:
                prefix = Path(directory) / "page"
                subprocess.run(
                    ["pdftoppm", "-png", "-r", "150", "-f", str(page), "-l", str(page), str(pdf_path), str(prefix)],
                    check=True, capture_output=True,
                )
                images = sorted(Path(directory).glob("page*.png"))
                ocr = subprocess.run(["tesseract", str(images[0]), "stdout", "-l", "eng", "--psm", "6"], capture_output=True)
                text = ocr.stdout.decode("utf-8", "ignore")
                method = "ocr"
        methods.add(method)
        header = f"\n\n----- 第 {page} 页 / page {page} -----\n"
        if method == "ocr":
            header += "OCR识别，以原文为准\n"
        chunks.append(header + text.strip() + "\n")
    method = "pdftotext" if methods == {"pdftotext"} else "ocr" if methods == {"ocr"} else "mixed"
    return "".join(chunks).strip() + "\n", pages, method


def legal_basis(text):
    found = []
    for match in re.finditer(r"35\s*U\.?\s*S\.?\s*C\.?\s*§*\s*\d+[A-Za-z0-9().]*", text):
        item = re.sub(r"\s+", " ", match.group(0)).strip()
        if item not in found:
            found.append(item)
    for match in re.finditer(r"37\s*C\.?\s*F\.?\s*R\.?\s*§*\s*\d+\.\d+", text):
        item = re.sub(r"\s+", " ", match.group(0)).strip()
        if item not in found:
            found.append(item)
    return found[:12]


def outcome_of(text):
    lower = text.lower()
    if "institution is denied" in lower or "deny institution" in lower or "denying institution" in lower:
        return "maintained"
    if "claims" in lower and ("unpatentable" in lower or "cancelled" in lower):
        if "all challenged claims" in lower or "claims 1" in lower:
            return "all-invalid"
        return "partial-invalid"
    if "patent owner" in lower and "reversed" in lower:
        return "revoked-remanded"
    return ""


def classify_document(case_number, text):
    upper = case_number.upper()
    lower = text.lower()
    if "director review" in lower:
        return "director-review", "director-review-decision"
    if "institution" in lower and ("denied" in lower or "granted" in lower or "decision on institution" in lower):
        if "PGR" in upper:
            return "pgr", "institution-decision"
        return "ipr", "institution-decision"
    if "PGR" in upper and "final written decision" in lower:
        return "pgr", "pgr-final-written-decision"
    if "IPR" in upper and "final written decision" in lower:
        return "ipr", "ipr-final-written-decision"
    if "ex parte" in lower or re.search(r"\d{4}-\d{6}", case_number):
        return "ex-parte-appeal", "ex-parte-appeal-decision"
    if "IPR" in upper:
        return "ipr", ""
    if "PGR" in upper:
        return "pgr", ""
    return "", ""


def excerpt(text):
    plain = re.sub(r"\s+", " ", text)
    for marker in ("FINAL WRITTEN DECISION", "DECISION", "JUDGMENT", "ORDER"):
        idx = plain.upper().find(marker)
        if idx >= 0:
            return plain[idx:idx + 700]
    return plain[:700]


def write_fulltext(doc_id, title, source, body, pages, method):
    text = f"# {title}\n\n- id: `{doc_id}`\n- source: {source}\n- pages: {pages}\n- method: {method}\n\n{body}"
    FULLTEXT.mkdir(parents=True, exist_ok=True)
    path = FULLTEXT / f"{doc_id}.md"
    if len(text.encode("utf-8")) <= MAX_PART:
        path.write_text(text, encoding="utf-8")
        parts = [path]
    else:
        parts = []
        chunks = re.split(r"(?=\n\n----- 第 \d+ 页)", text)
        current, size, index = [], 0, 1
        for chunk in chunks:
            chunk_size = len(chunk.encode("utf-8"))
            if current and size + chunk_size > MAX_PART:
                part = FULLTEXT / f"{doc_id}.part{index:02d}.md"
                part.write_text("".join(current).lstrip() + "\n", encoding="utf-8")
                parts.append(part)
                index += 1
                current, size = [chunk], chunk_size
            else:
                current.append(chunk)
                size += chunk_size
        if current:
            part = FULLTEXT / f"{doc_id}.part{index:02d}.md"
            part.write_text("".join(current).lstrip() + "\n", encoding="utf-8")
            parts.append(part)
        if path.exists() and path not in parts:
            path.unlink()
    written = []
    for part in parts:
        data = part.read_bytes()
        written.append({"file": part.name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    return {"id": doc_id, "title": title, "kind": "ptab-catalog", "source": source, "pages": pages,
            "method": method, "ocrPages": [], "parts": written, "size": sum(i["size"] for i in written)}


def main():
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docs = {item["id"]: item for item in manifest["documents"]}
    gaps = []
    updated = 0
    for record in catalog["records"]:
        url = record.get("officialUrl") or ""
        if ".pdf" not in url.lower() and "download-documents" not in url:
            gaps.append({"id": record["id"], "reason": "目录未提供决定书 PDF", "url": url})
            continue
        pdf_path = CACHE / f"{record['id']}.pdf"
        try:
            if not pdf_path.is_file():
                print("download", record["id"], flush=True)
                curl_pdf(url, pdf_path)
            body, pages, method = extract_pdf(pdf_path)
        except (subprocess.CalledProcessError, ValueError, OSError) as error:
            gaps.append({"id": record["id"], "reason": str(error), "url": url})
            continue
        docs[record["id"]] = write_fulltext(record["id"], record["titleOrig"], url, body, pages, method)
        basis = legal_basis(body)
        outcome = outcome_of(body)
        procedure_id, document_type = classify_document(record["caseNumber"], body)
        holding = excerpt(body)
        record["legalBasis"] = basis or []
        record["headnoteOrig"] = holding
        record["summaryZh"] = (
            "机器摘要，以官方原文为准。以下内容摘自已下载的官方决定文本："
            + holding[:280]
        )
        if outcome:
            record["outcomeHint"] = outcome
        if procedure_id:
            record["procedureIdHint"] = procedure_id
        if document_type:
            record["documentTypeHint"] = document_type
        updated += 1
    catalog["note"] = "PTAB 目录记录的摘要、法律依据和结果仅在成功下载官方决定文本后更新。未能下载的记录保持待核验。"
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest["documents"] = list(docs.values())
    manifest["documentCount"] = len(manifest["documents"])
    manifest["totalSize"] = sum(item.get("size") or 0 for item in manifest["documents"])
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    Path("/tmp/us-batch2-gaps.json").write_text(json.dumps(gaps, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"updated {updated} ptab records, gaps {len(gaps)}, fulltext {manifest['documentCount']} size {manifest['totalSize']}")


if __name__ == "__main__":
    main()
