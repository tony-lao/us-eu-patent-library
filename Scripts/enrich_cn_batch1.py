#!/usr/bin/env python3
"""Collect official CNIPA reexamination/invalidation pages and extract full text.

Standard library plus curl, pdftotext, pdftoppm and tesseract.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urljoin


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "cn-batch1"
OUT = ROOT / "Data" / "catalogs" / "cn_official_cases.json"
FULLTEXT = ROOT / "Data" / "fulltext"
MANIFEST = FULLTEXT / "manifest.json"
MAX_PART = 5_000_000

INDEX_2648 = "https://www.cnipa.gov.cn/col/col2648/index.html"
PROXY_2648 = (
    "https://www.cnipa.gov.cn/module/web/jpage/dataproxy.jsp?page={page}"
    "&webid=1&path=https://www.cnipa.gov.cn/&columnid=2648&unitid=16619"
    "&webname=%25E5%259B%25BD%25E5%25AE%25B6%25E7%259F%25A5%25E8%25AF%2586%25E4%25BA%25A7%25E6%259D%2583%25E5%25B1%2580"
    "&permissiontype=0"
)
ANNUAL_PAGES = [
    "https://www.cnipa.gov.cn/art/2020/4/26/art_2648_166696.html",
    "https://www.cnipa.gov.cn/art/2021/4/26/art_2648_166716.html",
    "https://www.cnipa.gov.cn/art/2022/4/26/art_2633_175200.html",
    "https://www.cnipa.gov.cn/art/2023/4/25/art_2661_184661.html",
    "https://www.cnipa.gov.cn/art/2024/4/26/art_2633_192006.html",
    "https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200004.html",
    "https://www.cnipa.gov.cn/art/2026/4/26/art_3668_18.html",
    "https://www.cnipa.gov.cn/art/2026/4/28/art_2633_206214.html",
    "https://www.cnipa.gov.cn/art/2026/12/15/art_3759_209729.html",
]
REGULATIONS = [
    {
        "id": "cn-patent-law-2020",
        "title": "中华人民共和国专利法（2020年修正）",
        "url": "https://www.cnipa.gov.cn/art/2020/11/23/art_524_171347.html",
    },
    {
        "id": "cn-patent-rules-2023",
        "title": "中华人民共和国专利法实施细则（2023年修订）",
        "url": "https://www.cnipa.gov.cn/art/2023/12/21/art_98_189197.html",
    },
    {
        "id": "cn-examination-guidelines-2023",
        "title": "专利审查指南（2023）",
        "url": "https://www.cnipa.gov.cn/art/2023/12/21/art_99_189202.html",
    },
    {
        "id": "cn-examination-guidelines-order-84",
        "title": "国家知识产权局关于修改《专利审查指南》的决定（局令第84号）",
        "url": "https://www.cnipa.gov.cn/art/2025/11/14/art_99_202568.html",
    },
    {
        "id": "cn-five-office-user-manual",
        "title": "《中美欧日韩五局复审无效程序用户手册》",
        "url": "https://www.cnipa.gov.cn/art/2025/9/30/art_2633_201885.html",
    },
    {
        "id": "cn-case-guidance-2026",
        "title": "《以案说法——专利复审、无效典型案例指引》2026年修订汇总稿",
        "url": "https://www.cnipa.gov.cn/art/2026/12/15/art_3759_209729.html",
    },
    {
        "id": "cn-decision-points-2023",
        "title": "2023年度专利复审无效典型案件决定要点汇编",
        "url": "https://www.cnipa.gov.cn/art/2024/8/13/art_2650_194165.html",
    },
    {
        "id": "cn-decision-points-2024",
        "title": "2024年度专利复审无效典型案件决定要点汇编",
        "url": "https://www.cnipa.gov.cn/art/2025/12/22/art_2650_203189.html",
    },
]


def curl(url, dest=None):
    command = [
        "curl", "-fsSL", "--compressed", "--location",
        "--connect-timeout", "20", "--max-time", "180", "--retry", "2",
        "-A", "Mozilla/5.0 us-eu-patent-library",
    ]
    if dest is None:
        command.append(url)
        result = subprocess.run(command, check=True, capture_output=True)
        return result.stdout
    dest.parent.mkdir(parents=True, exist_ok=True)
    command.extend(["-o", str(dest), url])
    subprocess.run(command, check=True, capture_output=True)
    return dest.read_bytes()


def plain_text(raw_html):
    text = re.sub(r"<script[\s\S]*?</script>", " ", raw_html, flags=re.I)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def pdf_links(page_url, raw_html):
    links = []
    for href in re.findall(r"""href=["']([^"']+)""", raw_html, flags=re.I):
        absolute = urljoin(page_url, href)
        if "downfile.jsp" in absolute or absolute.lower().endswith(".pdf"):
            links.append(absolute)
    return links


def collect_case_urls():
    urls = []
    first = curl(INDEX_2648).decode("utf-8", "ignore")
    urls.extend(re.findall(r"https://www\.cnipa\.gov\.cn/art/[^\"']+art_2648_\d+\.html", first))
    for page in (1, 2, 3):
        try:
            blob = curl(PROXY_2648.format(page=page)).decode("utf-8", "ignore")
        except subprocess.CalledProcessError:
            continue
        urls.extend(re.findall(r"https://www\.cnipa\.gov\.cn/art/[^\"']+art_2648_\d+\.html", blob))
    unique = []
    for url in urls:
        if url not in unique:
            unique.append(url)
    return unique


def decision_numbers(text):
    found = []
    for match in re.finditer(r"第\s*(\d+)\s*号(?:无效宣告请求审查决定|复审请求审查决定|决定)?", text):
        found.append(match.group(1))
    for match in re.finditer(r"\b([1456][FW]\d{6})\b", text):
        found.append(match.group(1))
    unique = []
    for item in found:
        if item not in unique:
            unique.append(item)
    return unique


def decision_date(text):
    patterns = [
        r"决定日[期]?[：:\s]*([0-9]{4})\s*年\s*([0-9]{1,2})\s*月\s*([0-9]{1,2})\s*日",
        r"([0-9]{4})\s*年\s*([0-9]{1,2})\s*月\s*([0-9]{1,2})\s*日作出",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            year, month, day = match.groups()
            return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
    return ""


def legal_basis(text):
    found = []
    for match in re.finditer(r"专利法第\s*[0-9]+\s*条(?:第\s*[0-9]+\s*款)?", text):
        item = re.sub(r"\s+", "", match.group(0))
        if item not in found:
            found.append(item)
    for match in re.finditer(r"专利法实施细则第\s*[0-9]+\s*条", text):
        item = re.sub(r"\s+", "", match.group(0))
        if item not in found:
            found.append(item)
    return found


def outcome_of(text):
    if "宣告专利权全部无效" in text or "宣告无效" in text:
        return "all-invalid"
    if "部分无效" in text:
        return "partial-invalid"
    if "维持专利权有效" in text or "维持有效" in text or "驳回无效宣告请求" in text:
        return "maintained"
    if "撤销驳回决定" in text:
        return "revoked-remanded"
    return ""


def procedure_of(title, text):
    blob = title + " " + text
    if "复审请求" in blob:
        return "发明专利申请复审", "reexamination", "reexamination-decision"
    if "无效" in blob:
        return "专利权无效宣告", "invalidation", "invalidation-decision"
    return "", "", ""


def patent_type_of(title):
    if "外观设计" in title:
        return "design"
    if "实用新型" in title:
        return "utility-model"
    if "发明" in title:
        return "invention"
    return ""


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
                    ["pdftoppm", "-png", "-r", "200", "-f", str(page), "-l", str(page), str(pdf_path), str(prefix)],
                    check=True, capture_output=True,
                )
                images = sorted(Path(directory).glob("page*.png"))
                ocr = subprocess.run(
                    ["tesseract", str(images[0]), "stdout", "-l", "chi_sim+eng", "--psm", "6"],
                    capture_output=True,
                )
                text = ocr.stdout.decode("utf-8", "ignore")
                method = "ocr"
        methods.add(method)
        header = f"\n\n----- 第 {page} 页 / page {page} -----\n"
        if method == "ocr":
            header += "OCR识别，以原文为准\n"
        chunks.append(header + text.strip() + "\n")
    body = "".join(chunks).strip() + "\n"
    method = "pdftotext" if methods == {"pdftotext"} else "ocr" if methods == {"ocr"} else "mixed"
    return body, pages, method


def write_fulltext(doc_id, title, source, body, pages, method):
    header = f"# {title}\n\n- id: `{doc_id}`\n- source: {source}\n- pages: {pages}\n- method: {method}\n\n"
    text = header + body
    FULLTEXT.mkdir(parents=True, exist_ok=True)
    encoded = text.encode("utf-8")
    parts = []
    if len(encoded) <= MAX_PART:
        path = FULLTEXT / f"{doc_id}.md"
        path.write_text(text, encoding="utf-8")
        parts.append(path)
    else:
        chunks = re.split(r"(?=\n\n----- 第 \d+ 页)", text)
        current = []
        size = 0
        index = 1
        for chunk in chunks:
            chunk_size = len(chunk.encode("utf-8"))
            if current and size + chunk_size > MAX_PART:
                path = FULLTEXT / f"{doc_id}.part{index:02d}.md"
                path.write_text("".join(current).lstrip() + "\n", encoding="utf-8")
                parts.append(path)
                index += 1
                current = [chunk]
                size = chunk_size
            else:
                current.append(chunk)
                size += chunk_size
        if current:
            path = FULLTEXT / f"{doc_id}.part{index:02d}.md"
            path.write_text("".join(current).lstrip() + "\n", encoding="utf-8")
            parts.append(path)
    written = []
    for path in parts:
        data = path.read_bytes()
        written.append({"file": path.name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    return {
        "id": doc_id,
        "title": title,
        "kind": "cn-official",
        "source": source,
        "pages": pages,
        "method": method,
        "ocrPages": [],
        "parts": written,
        "size": sum(item["size"] for item in written),
    }


def update_manifest(documents):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.is_file() else {"documents": [], "skipped": []}
    by_id = {item["id"]: item for item in manifest.get("documents") or []}
    for document in documents:
        by_id[document["id"]] = document
    manifest["documents"] = list(by_id.values())
    manifest["documentCount"] = len(manifest["documents"])
    manifest["totalSize"] = sum(item.get("size") or 0 for item in manifest["documents"])
    methods = {"pdftotext": 0, "ocr": 0, "mixed": 0}
    for item in manifest["documents"]:
        methods[item.get("method") or "pdftotext"] = methods.get(item.get("method") or "pdftotext", 0) + 1
    manifest["methods"] = methods
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fetch_case(url):
    raw = curl(url).decode("utf-8", "ignore")
    text = plain_text(raw)
    title_match = re.search(r"begin-->(.*?)end-->", raw)
    title = html.unescape(title_match.group(1)).strip() if title_match else text[:80]
    links = pdf_links(url, raw)
    pdf_text = ""
    fulltext_doc = None
    if links:
        pdf_path = CACHE / (re.search(r"art_2648_\d+", url).group(0) + ".pdf")
        try:
            data = curl(links[0], pdf_path)
            if data.startswith(b"%PDF-"):
                pdf_text, pages, method = extract_pdf(pdf_path)
                doc_id = "cn-top10-" + re.search(r"art_2648_(\d+)", url).group(1)
                fulltext_doc = write_fulltext(doc_id, title, links[0], pdf_text, pages, method)
        except (subprocess.CalledProcessError, OSError):
            pdf_text = ""
    if fulltext_doc is None and len(text) > 200:
        doc_id = "cn-top10-" + re.search(r"art_2648_(\d+)", url).group(1)
        fulltext_doc = write_fulltext(doc_id, title, url, text, 1, "html")
    blob = text + "\n" + pdf_text
    numbers = decision_numbers(blob)
    date = decision_date(pdf_text) or decision_date(text)
    procedure, procedure_id, document_type = procedure_of(title, blob)
    summary = ""
    for marker in ("【案情介绍】", "【典型意义】", "审查结论"):
        if marker in text:
            start = text.find(marker)
            summary = text[start:start + 500]
            break
    if not summary:
        summary = text[:500]
    verified = bool(numbers and date)
    return {
        "id": "cn-top10-" + re.search(r"art_2648_(\d+)", url).group(1),
        "titleZh": title,
        "officialUrl": url,
        "pdfUrl": links[0] if links else "",
        "decisionNumbers": numbers,
        "decisionDate": date,
        "procedure": procedure,
        "procedureId": procedure_id,
        "documentType": document_type,
        "patentType": patent_type_of(title),
        "legalBasis": legal_basis(blob),
        "outcome": outcome_of(blob),
        "summaryZh": summary,
        "headnoteOrig": summary,
        "status": "已核对决定号和决定日" if verified else "待核验",
        "collectionMethod": "catalog",
        "fulltextId": fulltext_doc["id"] if fulltext_doc else "",
    }, fulltext_doc


def fetch_regulation(item):
    raw = curl(item["url"]).decode("utf-8", "ignore")
    text = plain_text(raw)
    links = pdf_links(item["url"], raw)
    if links:
        pdf_path = CACHE / f"{item['id']}.pdf"
        data = curl(links[0], pdf_path)
        if data.startswith(b"%PDF-"):
            body, pages, method = extract_pdf(pdf_path)
            return write_fulltext(item["id"], item["title"], links[0], body, pages, method)
    if len(text) > 200:
        return write_fulltext(item["id"], item["title"], item["url"], text, 1, "html")
    return None


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    case_urls = collect_case_urls()
    print(f"case pages: {len(case_urls)}", flush=True)
    records = []
    documents = []
    gaps = []
    for url in case_urls:
        print("case", url, flush=True)
        try:
            record, document = fetch_case(url)
        except (subprocess.CalledProcessError, OSError, AttributeError) as error:
            gaps.append({"url": url, "reason": str(error)})
            continue
        records.append(record)
        if document:
            documents.append(document)
    for item in REGULATIONS:
        print("regulation", item["id"], flush=True)
        try:
            document = fetch_regulation(item)
        except (subprocess.CalledProcessError, OSError) as error:
            gaps.append({"url": item["url"], "reason": str(error)})
            continue
        if document:
            documents.append(document)
        else:
            gaps.append({"url": item["url"], "reason": "官方页面未取得可提取正文或 PDF"})
    payload = {
        "verifiedOn": "2026-12-29",
        "noteZh": "从国家知识产权局复审无效十大案件栏目及官方法规页面采集。决定号和决定日仅在官方文本中读出时填写；否则状态为待核验。摘要摘自官方页面或决定书原文。",
        "sourceIndex": INDEX_2648,
        "annualPages": ANNUAL_PAGES,
        "decisionPoints2025Search": {
            "lookedAt": [
                "https://www.cnipa.gov.cn/col/col2650/index.html",
                "https://www.cnipa.gov.cn/art/2025/12/22/art_2650_203189.html",
                "https://www.cnipa.gov.cn/art/2026/4/26/art_3668_18.html",
                "web search: 2025年度专利复审无效典型案件决定要点汇编",
            ],
            "found": False,
            "noteZh": "截至采集时，复审无效决定评析栏目最新汇编为 2024 年度；未见 2025 年度《专利复审无效典型案件决定要点汇编》发布页。",
        },
        "itemCount": len(records),
        "items": records,
        "gaps": gaps,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    update_manifest(documents)
    print(f"wrote {len(records)} cases, {len(documents)} fulltexts, {len(gaps)} gaps")


if __name__ == "__main__":
    main()
