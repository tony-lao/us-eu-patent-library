#!/usr/bin/env python3
"""Fail if fulltext is padded, stored twice, or a duplicate export is committed."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from fulltext_format import unpack_js


ROOT = Path(__file__).resolve().parents[1]
FULLTEXT = ROOT / "Data" / "fulltext"
MANIFEST = FULLTEXT / "manifest.json"
DOCS = ROOT / "Web" / "docs"
MERGED_CSV = ROOT / "Data" / "exports" / "all_cases_merged.csv"
LONG_SPACES = re.compile(r" {3,}")
OLD_MARK = re.compile(r"----- 第 \d+ 页")


class StorageError(Exception):
    """Raised when repository storage rules are broken."""


def tracked_files():
    result = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    return set(result.stdout.splitlines())


def check_storage():
    problems = []
    tracked = tracked_files()
    if "Data/exports/all_cases_merged.csv" in tracked or MERGED_CSV.is_file() and "Data/exports/all_cases_merged.csv" in tracked:
        problems.append("重复导出已提交：Data/exports/all_cases_merged.csv")
    if "Data/exports/all_cases_merged.jsonl" in tracked:
        problems.append("合并主库不应提交：Data/exports/all_cases_merged.jsonl")
    if any(path.endswith(".md") and path.startswith("Data/fulltext/") and (ROOT / path).is_file() for path in tracked):
        problems.append("Data/fulltext 仍提交了 Markdown 全文副本")
    if list(FULLTEXT.glob("*.md")):
        problems.append("Data/fulltext 仍有 Markdown 全文文件")

    if not MANIFEST.is_file():
        raise StorageError("缺少 Data/fulltext/manifest.json")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for document in manifest.get("documents") or []:
        doc_id = document["id"]
        texts = []
        for part in document.get("parts") or []:
            name = part["file"]
            if not name.endswith(".js"):
                problems.append(f"{doc_id} 的全文不是唯一脚本副本：{name}")
                continue
            path = FULLTEXT / name
            if not path.is_file():
                problems.append(f"缺少全文脚本：{name}")
                continue
            try:
                text = unpack_js(path.read_text(encoding="utf-8"))
            except (ValueError, json.JSONDecodeError) as error:
                problems.append(f"{name} 无法还原全文：{error}")
                continue
            texts.append(text)
            if LONG_SPACES.search(text):
                problems.append(f"{name} 含连续空格填充")
            if OLD_MARK.search(text):
                problems.append(f"{name} 仍使用旧页码标记")
            if any(line.endswith(" ") or line.endswith("\t") for line in text.split("\n")):
                problems.append(f"{name} 含行尾空白")
        html = DOCS / f"{doc_id}.html"
        if html.is_file():
            page = html.read_text(encoding="utf-8")
            if "Data/fulltext/" not in page or "<script src=" not in page:
                problems.append(f"Web/docs/{doc_id}.html 未通过脚本加载全文")
            joined = "\n".join(texts)
            sample = next((line.strip() for line in joined.splitlines() if len(line.strip()) >= 40), "")
            if sample and sample in page:
                problems.append(f"Web/docs/{doc_id}.html 重复保存了全文")
            if html.stat().st_size > 8000:
                problems.append(f"Web/docs/{doc_id}.html 过大，可能内嵌了全文")
        elif texts:
            problems.append(f"缺少阅读页：Web/docs/{doc_id}.html")

    sha_seen = {}
    number_seen = {}
    for document in manifest.get("documents") or []:
        digest = document.get("pdfSha256")
        if digest:
            if digest in sha_seen:
                problems.append(f"全文 PDF 哈希重复：{sha_seen[digest]} 与 {document['id']}")
            else:
                sha_seen[digest] = document["id"]
        number = normalized_decision_number(document)
        if number:
            if number in number_seen and number_seen[number] != document["id"]:
                problems.append(f"同一决定号保存了两份全文：{number_seen[number]} 与 {document['id']}")
            else:
                number_seen[number] = document["id"]

    if problems:
        raise StorageError("；".join(problems[:12]))


def normalized_decision_number(document):
    blob = f"{document.get('id') or ''} {document.get('title') or ''}"
    match = re.search(r"\b([GTR])\s*0*(\d+)\s*/\s*(\d{2,4})\b", blob, re.I)
    if match:
        year = match.group(3)
        year = year[-2:]
        return f"{match.group(1).upper()} {int(match.group(2))}/{year}"
    match = re.search(r"\b(IPR|PGR|CBM)\d{4}-\d{5}\b", blob, re.I)
    if match:
        return match.group(0).upper()
    match = re.search(r"UPC_CFI_0*(\d+)/(\d{4})", blob, re.I)
    if match:
        return f"UPC_CFI_{int(match.group(1))}/{match.group(2)}"
    return ""


def main():
    try:
        check_storage()
    except StorageError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print("OK · 全文仅保留一份规范化脚本，未提交重复导出")
    return 0


if __name__ == "__main__":
    sys.exit(main())
