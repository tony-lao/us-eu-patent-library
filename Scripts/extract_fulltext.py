#!/usr/bin/env python3
"""Download in-scope PDFs and write readable full text into Data/fulltext.

Uses the Python 3.8+ standard library plus the system tools pdftotext,
pdftoppm and tesseract. Run from the repository root:

    python3 -B Scripts/extract_fulltext.py
    python3 -B Scripts/extract_fulltext.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS_PATH = ROOT / "Content" / "Documents.txt"
ORIGINALS = ROOT / "Content" / "Originals"
FULLTEXT = ROOT / "Data" / "fulltext"
MANIFEST_PATH = FULLTEXT / "manifest.json"
CACHE = ROOT / ".cache" / "pdfs"
CASES = (
    ROOT / "Data" / "cases" / "cn.json",
    ROOT / "Data" / "cases" / "us.json",
    ROOT / "Data" / "cases" / "eu.json",
)
PENDING_PATH = ROOT / "Data" / "catalogs" / "cn_pending.json"
MAX_PART_BYTES = 5_000_000
MIN_PAGE_CHARS = 40
OCR_NOTE = "OCR识别，以原文为准"


class FulltextError(Exception):
    """Raised when a required document cannot be extracted."""


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def run(command, timeout=180):
    return subprocess.run(command, check=True, capture_output=True, timeout=timeout)


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def document_rows():
    rows = []
    for line in DOCUMENTS_PATH.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        doc_id, title, issuer, edition, urls = line.split("|")
        rows.append(
            {
                "id": doc_id,
                "title": title,
                "kind": "regulation",
                "sourceUrl": urls.split("~")[0],
                "urls": [item for item in urls.split("~") if item],
                "languageHint": language_for_regulation(doc_id, issuer),
            }
        )
    return rows


def language_for_regulation(doc_id, issuer):
    if doc_id in {"patg"}:
        return "eng"
    if issuer.startswith("EPO") or doc_id.startswith("ep"):
        return "eng+deu+fra"
    return "eng"


def curated_pdf_jobs():
    jobs = []
    for path in CASES:
        payload = load_json(path)
        for record in payload["cases"]:
            url = record["officialUrl"]
            if looks_like_pdf(url):
                jobs.append(
                    {
                        "id": record["id"],
                        "title": record["titleZh"],
                        "kind": "curated-case",
                        "sourceUrl": url,
                        "urls": [url],
                        "languageHint": language_for_case(record),
                    }
                )
            elif "cnipa.gov.cn" in url:
                jobs.append(
                    {
                        "id": record["id"],
                        "title": record["titleZh"],
                        "kind": "curated-case",
                        "sourceUrl": url,
                        "urls": [url],
                        "languageHint": "chi_sim+eng",
                        "htmlPage": True,
                    }
                )
    pending = load_json(PENDING_PATH)
    for item in pending.get("items") or []:
        if item.get("id") == "cn-pending-2024-case-8" and item.get("decisionPdf"):
            jobs.append(
                {
                    "id": "cn-pending-567474",
                    "title": item["titleZh"],
                    "kind": "pending-case",
                    "sourceUrl": item["decisionPdf"],
                    "urls": [item["decisionPdf"]],
                    "languageHint": "chi_sim+eng",
                }
            )
    return jobs


def language_for_case(record):
    if record["jurisdiction"] == "CN":
        return "chi_sim+eng"
    if record["jurisdiction"] == "EU":
        return "eng+deu+fra"
    return "eng"


def looks_like_pdf(url):
    path = urlsplit(url).path.lower()
    return path.endswith(".pdf") or ".pdf" in path


def download(url, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".download")
    command = [
        "curl", "--location", "--fail", "--silent", "--show-error",
        "--connect-timeout", "20", "--max-time", "180", "--retry", "2",
        "--retry-all-errors", "--user-agent", "us-eu-patent-library-fulltext/1.0",
        "--output", str(temporary), url,
    ]
    try:
        run(command, timeout=200)
        data = temporary.read_bytes()
        if url.lower().endswith(".zip") or data[:2] == b"PK":
            with ZipFile(temporary) as archive:
                members = [item for item in archive.infolist() if item.filename.lower().endswith(".pdf")]
                if len(members) != 1:
                    raise FulltextError(f"{url} 压缩包中的 PDF 数量不是 1")
                data = archive.read(members[0])
        if not data.startswith(b"%PDF-"):
            raise FulltextError(f"{url} 返回的不是 PDF")
        destination.write_bytes(data)
        return destination
    finally:
        temporary.unlink(missing_ok=True)


def find_pdf_on_html(page_url):
    with tempfile.NamedTemporaryFile(suffix=".html", delete=False) as handle:
        html_path = Path(handle.name)
    try:
        run(
            [
                "curl", "--location", "--fail", "--silent", "--show-error",
                "--connect-timeout", "20", "--max-time", "60", "--retry", "1",
                "--user-agent", "us-eu-patent-library-fulltext/1.0",
                "--output", str(html_path), page_url,
            ],
            timeout=80,
        )
        html = html_path.read_text(encoding="utf-8", errors="ignore")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return None
    finally:
        html_path.unlink(missing_ok=True)
    candidates = re.findall(r'href=["\']([^"\']+)["\']', html, flags=re.I)
    for href in candidates:
        absolute = urljoin(page_url, href)
        if looks_like_pdf(absolute) or "downfile.jsp" in absolute:
            return absolute
    return None


def pdf_page_count(pdf_path):
    result = run(["pdfinfo", str(pdf_path)], timeout=60)
    for line in result.stdout.decode("utf-8", "ignore").splitlines():
        if line.startswith("Pages:"):
            return int(line.split(":", 1)[1].strip())
    raise FulltextError(f"无法读取页数：{pdf_path}")


def page_text(pdf_path, page):
    result = subprocess.run(
        ["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(pdf_path), "-"],
        capture_output=True, timeout=60,
    )
    if result.returncode != 0:
        return ""
    return result.stdout.decode("utf-8", "ignore")


def ocr_page(pdf_path, page, language):
    with tempfile.TemporaryDirectory() as directory:
        prefix = Path(directory) / "page"
        run(
            ["pdftoppm", "-png", "-r", "200", "-f", str(page), "-l", str(page), str(pdf_path), str(prefix)],
            timeout=120,
        )
        images = sorted(Path(directory).glob("page*.png"))
        if not images:
            return ""
        result = subprocess.run(
            ["tesseract", str(images[0]), "stdout", "-l", language, "--psm", "6"],
            capture_output=True, timeout=180,
        )
        return result.stdout.decode("utf-8", "ignore")


def extract_pdf(pdf_path, language):
    pages = pdf_page_count(pdf_path)
    chunks = []
    methods = set()
    ocr_pages = []
    for page in range(1, pages + 1):
        text = page_text(pdf_path, page)
        method = "pdftotext"
        if len(re.sub(r"\s+", "", text)) < MIN_PAGE_CHARS:
            text = ocr_page(pdf_path, page, language)
            method = "ocr"
            ocr_pages.append(page)
        methods.add(method)
        header = f"\n\n----- 第 {page} 页 / page {page} -----\n"
        if method == "ocr":
            header += f"{OCR_NOTE}\n"
        chunks.append(header + text.strip() + "\n")
    body = "".join(chunks).strip() + "\n"
    if methods == {"pdftotext"}:
        method = "pdftotext"
    elif methods == {"ocr"}:
        method = "ocr"
    else:
        method = "mixed"
    return body, pages, method, ocr_pages


def split_parts(doc_id, text):
    encoded = text.encode("utf-8")
    if len(encoded) <= MAX_PART_BYTES:
        return [(f"{doc_id}.md", text)]
    pages = re.split(r"(?=\n\n----- 第 \d+ 页)", text)
    parts = []
    current = []
    current_size = 0
    part_index = 1
    for page in pages:
        page_size = len(page.encode("utf-8"))
        if current and current_size + page_size > MAX_PART_BYTES:
            parts.append((f"{doc_id}.part{part_index:02d}.md", "".join(current).lstrip() + "\n"))
            part_index += 1
            current = [page]
            current_size = page_size
        else:
            current.append(page)
            current_size += page_size
    if current:
        parts.append((f"{doc_id}.part{part_index:02d}.md", "".join(current).lstrip() + "\n"))
    for name, content in parts:
        if len(content.encode("utf-8")) > MAX_PART_BYTES:
            raise FulltextError(f"{name} 拆分后仍超过 5 MB")
    return parts


def write_document(job, pdf_path):
    text, pages, method, ocr_pages = extract_pdf(pdf_path, job["languageHint"])
    header = [
        f"# {job['title']}",
        "",
        f"- id: `{job['id']}`",
        f"- source: {job['sourceUrl']}",
        f"- pages: {pages}",
        f"- method: {method}",
    ]
    if ocr_pages:
        header.append(f"- ocrPages: {', '.join(str(page) for page in ocr_pages)}")
        header.append(f"- note: {OCR_NOTE}")
    header.append("")
    full = "\n".join(header) + "\n" + text
    parts = split_parts(job["id"], full)
    written = []
    for name, content in parts:
        path = FULLTEXT / name
        path.write_text(content, encoding="utf-8")
        data = path.read_bytes()
        written.append(
            {
                "file": name,
                "size": len(data),
                "sha256": sha256_bytes(data),
            }
        )
    pdf_bytes = pdf_path.read_bytes()
    return {
        "id": job["id"],
        "title": job["title"],
        "kind": job["kind"],
        "source": job["sourceUrl"],
        "pages": pages,
        "method": method,
        "ocrPages": ocr_pages,
        "pdfSha256": sha256_bytes(pdf_bytes),
        "pdfSize": len(pdf_bytes),
        "parts": written,
        "size": sum(item["size"] for item in written),
    }


def resolve_pdf(job):
    CACHE.mkdir(parents=True, exist_ok=True)
    local = ORIGINALS / f"{job['id']}.pdf"
    cached = CACHE / f"{job['id']}.pdf"
    if job["kind"] == "regulation" and local.is_file():
        return local
    if cached.is_file() and cached.read_bytes()[:5] == b"%PDF-":
        return cached
    urls = list(job["urls"])
    if job.get("htmlPage"):
        found = find_pdf_on_html(job["sourceUrl"])
        if not found:
            return None
        urls = [found]
        job["sourceUrl"] = found
    last_error = None
    for url in urls:
        try:
            return download(url, cached)
        except (FulltextError, subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
            last_error = error
    if last_error:
        raise FulltextError(f"{job['id']} 下载失败：{last_error}")
    return None


def collect_jobs():
    return document_rows() + curated_pdf_jobs()


def build():
    FULLTEXT.mkdir(parents=True, exist_ok=True)
    for path in FULLTEXT.glob("*.md"):
        path.unlink()
    records = []
    skipped = []
    for job in collect_jobs():
        try:
            pdf_path = resolve_pdf(job)
        except FulltextError as error:
            skipped.append({"id": job["id"], "reason": str(error), "source": job["sourceUrl"]})
            continue
        if pdf_path is None:
            skipped.append(
                {
                    "id": job["id"],
                    "reason": "官方页面未给出可下载的决定书 PDF",
                    "source": job["sourceUrl"],
                }
            )
            continue
        print(f"extract {job['id']}", flush=True)
        records.append(write_document(job, pdf_path))
    manifest = {
        "noteZh": "全文均保存在仓库 Data/fulltext/。超过 5 MB 的文档按页拆成多个部分。OCR 文本标注“OCR识别，以原文为准”。",
        "documentCount": len(records),
        "skipped": skipped,
        "totalSize": sum(item["size"] for item in records),
        "methods": {
            "pdftotext": sum(1 for item in records if item["method"] == "pdftotext"),
            "ocr": sum(1 for item in records if item["method"] == "ocr"),
            "mixed": sum(1 for item in records if item["method"] == "mixed"),
        },
        "documents": records,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def check():
    if not MANIFEST_PATH.is_file():
        raise FulltextError("缺少 Data/fulltext/manifest.json")
    manifest = load_json(MANIFEST_PATH)
    missing = []
    oversized = []
    for document in manifest.get("documents") or []:
        for part in document.get("parts") or []:
            path = FULLTEXT / part["file"]
            if not path.is_file():
                missing.append(part["file"])
                continue
            data = path.read_bytes()
            if sha256_bytes(data) != part["sha256"] or len(data) != part["size"]:
                missing.append(part["file"] + " 校验不一致")
            if len(data) > MAX_PART_BYTES:
                oversized.append(part["file"])
    if missing or oversized:
        raise FulltextError("全文文件校验失败：" + "；".join(missing + oversized))
    return manifest


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Extract readable full text from in-scope PDFs.")
    parser.add_argument("--check", action="store_true", help="Validate existing fulltext files and manifest.")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.check:
            manifest = check()
            print(
                f"OK · {manifest['documentCount']} fulltext documents · "
                f"{manifest['totalSize']} bytes"
            )
            return 0
        for tool in ("pdftotext", "pdftoppm", "pdfinfo", "tesseract", "curl"):
            if shutil.which(tool) is None:
                raise FulltextError(f"缺少系统工具：{tool}")
        manifest = build()
        print(
            f"OK · {manifest['documentCount']} documents · "
            f"pdftotext {manifest['methods']['pdftotext']} · "
            f"ocr {manifest['methods']['ocr']} · mixed {manifest['methods']['mixed']} · "
            f"{manifest['totalSize']} bytes · skipped {len(manifest['skipped'])}"
        )
        return 0
    except FulltextError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
