#!/usr/bin/env python3
"""Re-fetch CNIPA top-10 article bodies and replace page-shell fulltext."""

from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

from enrich_cn_batch1 import article_body, clean_title
from enrich_us_batch2 import write_fulltext
from fulltext_format import unpack_js


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "Data" / "fulltext" / "manifest.json"
FULLTEXT = ROOT / "Data" / "fulltext"
OFFICIAL = ROOT / "Data" / "catalogs" / "cn_official_cases.json"


def curl(url):
    result = subprocess.run(
        ["curl", "-fsSL", "--compressed", "--location", "--max-time", "40", "-A", "Mozilla/5.0", url],
        check=True, capture_output=True,
    )
    return result.stdout


def substantive(text):
    compact = re.sub(r"\s+", "", text or "")
    return len(compact) >= 80 and ("案情" in text or "决定" in text or "典型意义" in text or len(compact) >= 200)


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docs = {item["id"]: item for item in manifest["documents"]}
    official = json.loads(OFFICIAL.read_text(encoding="utf-8"))
    by_id = {item["id"]: item for item in official.get("items") or []}
    refreshed = 0
    removed = 0
    failed = []
    targets = []
    for item in official.get("items") or []:
        if str(item.get("id") or "").startswith("cn-top10-"):
            targets.append((item["id"], docs.get(item["id"]) or {"title": item.get("titleZh"), "source": item.get("officialUrl")}))
    for doc_id, document in targets:
        url = (by_id.get(doc_id) or {}).get("officialUrl") or document.get("source")
        if not url:
            failed.append(doc_id)
            continue
        try:
            time.sleep(0.3)
            raw = curl(url)
        except subprocess.CalledProcessError:
            failed.append(doc_id)
            continue
        if raw.startswith(b"%PDF"):
            pdf_path = ROOT / ".cache" / f"{doc_id}.pdf"
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(raw)
            extracted = subprocess.run(["pdftotext", str(pdf_path), "-"], capture_output=True)
            body = extracted.stdout.decode("utf-8", "ignore")
            title = clean_title((by_id.get(doc_id) or {}).get("titleZh") or document.get("title") or doc_id)
            method = "pdftotext"
        else:
            html = raw.decode("utf-8", "ignore")
            title_match = re.search(r'<meta name="ArticleTitle" content="([^"]+)"', html)
            title = clean_title(title_match.group(1) if title_match else document.get("title") or doc_id)
            body = article_body(html)
            method = "html"
            if not substantive(body):
                link = re.search(r'href="([^"]*downfile\.jsp[^"]+)"', html)
                if link:
                    pdf_url = link.group(1)
                    if pdf_url.startswith("/"):
                        pdf_url = "https://www.cnipa.gov.cn" + pdf_url
                    pdf_bytes = curl(pdf_url)
                    if pdf_bytes.startswith(b"%PDF"):
                        pdf_path = ROOT / ".cache" / f"{doc_id}.pdf"
                        pdf_path.parent.mkdir(parents=True, exist_ok=True)
                        pdf_path.write_bytes(pdf_bytes)
                        extracted = subprocess.run(["pdftotext", str(pdf_path), "-"], capture_output=True)
                        body = extracted.stdout.decode("utf-8", "ignore")
                        method = "pdftotext"
                        url = pdf_url
        if not substantive(body):
            for part in document.get("parts") or []:
                path = FULLTEXT / part["file"]
                if path.is_file():
                    path.unlink()
            docs.pop(doc_id, None)
            item = by_id.get(doc_id)
            if item:
                item["fulltextStatus"] = "暂无官方文本"
            removed += 1
            continue
        docs[doc_id] = write_fulltext(doc_id, title, url, body, 1, method)
        docs[doc_id]["kind"] = "cn-top10"
        item = by_id.get(doc_id)
        if item:
            item["titleZh"] = title
            if item.get("summaryZh") and len(body) > 80:
                item["summaryZh"] = body[:500]
        refreshed += 1
    manifest["documents"] = list(docs.values())
    manifest["documentCount"] = len(manifest["documents"])
    manifest["totalSize"] = sum(item.get("size") or 0 for item in manifest["documents"])
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OFFICIAL.write_text(json.dumps(official, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"refreshed": refreshed, "removed": removed, "failed": failed}, ensure_ascii=False))


if __name__ == "__main__":
    main()
