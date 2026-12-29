#!/usr/bin/env python3
"""Apply the owner-approved library cleanup. Standard library only."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from fulltext_format import unpack_js, write_packed


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Data"
FULLTEXT = DATA / "fulltext"
MANIFEST = FULLTEXT / "manifest.json"
DOCS = ROOT / "Web" / "docs"

REMOVE_DOCS = {
    "usc28", "frcp", "frap", "paris", "pct", "patg", "unitary", "mpep-200", "mpep-700",
}
CANONICAL = {
    "frye": "us-ex-parte-frye",
    "alice": "us-alice-v-cls-bank",
    "ksr": "us-ksr-v-teleflex",
    "amgen": "us-amgen-v-sanofi",
    "phillips": "us-phillips-v-awh",
    "upsyngenta": "upc-cfi-201-2024-syngenta",
    "g124": "eu-eba-g-1-24",
    "g314": "eu-eba-g-3-14",
    "epo-g-1-2023": "eu-eba-g-1-23",
    "epo-g-1-2024": "eu-eba-g-1-24",
    "epo-g-2-2021": "eu-eba-g-2-21",
    "epo-g-2-2024": "eu-eba-g-2-24",
    "epo-g-3-2014": "eu-eba-g-3-14",
}
CMS = re.compile(r"<!--.*?-->|begin-->|end-->|<!--<\$\[[^\]]+\]>", re.S)
REPORT = {}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def drop_fulltext(doc_id, docs):
    document = docs.pop(doc_id, None)
    if not document:
        return 0
    size = 0
    for part in document.get("parts") or []:
        path = FULLTEXT / part["file"]
        if path.is_file():
            size += path.stat().st_size
            path.unlink()
    html = DOCS / f"{doc_id}.html"
    if html.is_file():
        html.unlink()
    return size


def rewrite_manifest(docs):
    manifest = load_json(MANIFEST)
    manifest["documents"] = list(docs.values())
    manifest["documentCount"] = len(manifest["documents"])
    manifest["totalSize"] = sum(item.get("size") or 0 for item in manifest["documents"])
    methods = {}
    for item in manifest["documents"]:
        method = item.get("method") or "pdftotext"
        methods[method] = methods.get(method, 0) + 1
    manifest["methods"] = methods
    save_json(MANIFEST, manifest)


def strip_cms(text):
    text = CMS.sub("", text or "")
    text = text.replace("<$[标题]>", "").replace("<$[信息内容]>", "")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + ("\n" if text.strip() else "")


def clean_title(title):
    title = strip_cms(title).replace("\n", " ").strip()
    title = re.sub(r"\s+", " ", title)
    return title


def remove_dwj():
    path = DATA / "catalogs" / "epo_boa_catalog.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    kept = [row for row in rows if row.get("caseCode") not in {"D", "W", "J"}]
    removed = [row for row in rows if row.get("caseCode") in {"D", "W", "J"}]
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in kept), encoding="utf-8")
    enlarged = DATA / "catalogs" / "epo_enlarged_board.json"
    payload = load_json(enlarged)
    before = len(payload.get("decisions") or [])
    payload["decisions"] = [item for item in payload.get("decisions") or [] if item.get("caseCode") not in {"D", "W", "J"}]
    if "decisionCount" in payload:
        payload["decisionCount"] = len(payload["decisions"])
    save_json(enlarged, payload)
    REPORT["dwj"] = {
        "removed": len(removed),
        "D": sum(1 for row in removed if row.get("caseCode") == "D"),
        "W": sum(1 for row in removed if row.get("caseCode") == "W"),
        "J": sum(1 for row in removed if row.get("caseCode") == "J"),
        "enlargedRemoved": before - len(payload["decisions"]),
        "catalogLeft": len(kept),
    }


def filter_lines(path, drop):
    if not path.is_file():
        return 0
    lines = path.read_text(encoding="utf-8").splitlines()
    kept = []
    removed = 0
    for line in lines:
        if not line.strip() or line.startswith("#"):
            kept.append(line)
            continue
        fields = [part.strip() for part in line.split("|")]
        if drop(fields):
            removed += 1
            continue
        kept.append(line)
    path.write_text("\n".join(kept) + "\n", encoding="utf-8")
    return removed


def rename_token(text, mapping):
    for old, new in mapping.items():
        text = text.replace(old, new)
    return text


def remove_regulations_and_dedup():
    docs = {item["id"]: item for item in load_json(MANIFEST)["documents"]}
    removed_bytes = 0
    removed_ids = []
    for doc_id in sorted(REMOVE_DOCS):
        size = drop_fulltext(doc_id, docs)
        if size or doc_id in CANONICAL:
            removed_bytes += size
            removed_ids.append(doc_id)
        originals = ROOT / "Content" / "Originals" / f"{doc_id}.pdf"
        if originals.is_file():
            originals.unlink()

    # Prefer the longer stored text when collapsing a duplicate onto the canonical id.
    for old, new in CANONICAL.items():
        if old not in docs:
            continue
        if new not in docs:
            document = docs.pop(old)
            document["id"] = new
            renamed_parts = []
            for index, part in enumerate(document.get("parts") or [], start=1):
                source = FULLTEXT / part["file"]
                target_name = f"{new}.js" if len(document.get("parts") or []) == 1 else f"{new}.part{index:02d}.js"
                target = FULLTEXT / target_name
                if source.is_file():
                    source.replace(target)
                part = dict(part)
                part["file"] = target_name
                renamed_parts.append(part)
            document["parts"] = renamed_parts
            docs[new] = document
            html = DOCS / f"{old}.html"
            if html.is_file():
                html.unlink()
        else:
            old_text = "".join(unpack_js((FULLTEXT / part["file"]).read_text(encoding="utf-8")) for part in docs[old].get("parts") or [])
            new_text = "".join(unpack_js((FULLTEXT / part["file"]).read_text(encoding="utf-8")) for part in docs[new].get("parts") or [])
            if len(old_text) > len(new_text) + 200:
                # Keep the fuller official text, stored only under the canonical id.
                drop_fulltext(new, docs)
                document = docs.pop(old)
                document["id"] = new
                renamed_parts = []
                for index, part in enumerate(document.get("parts") or [], start=1):
                    source = FULLTEXT / part["file"]
                    target_name = f"{new}.js" if len(document.get("parts") or []) == 1 else f"{new}.part{index:02d}.js"
                    target = FULLTEXT / target_name
                    if source.is_file():
                        source.replace(target)
                    part = dict(part)
                    part["file"] = target_name
                    renamed_parts.append(part)
                document["parts"] = renamed_parts
                docs[new] = document
            else:
                removed_bytes += drop_fulltext(old, docs)
            removed_ids.append(old)

    rewrite_manifest(docs)

    documents = ROOT / "Content" / "Documents.txt"
    kept_lines = []
    for line in documents.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            kept_lines.append(line)
            continue
        doc_id = line.split("|", 1)[0]
        if doc_id in REMOVE_DOCS:
            continue
        if doc_id in CANONICAL:
            line = CANONICAL[doc_id] + line[len(doc_id):]
        kept_lines.append(line)
    documents.write_text("\n".join(kept_lines) + "\n", encoding="utf-8")

    index_path = ROOT / "Content" / "Originals" / "Index.json"
    index = load_json(index_path)
    index["documents"] = [item for item in index["documents"] if item["id"] not in REMOVE_DOCS]
    for item in index["documents"]:
        if item["id"] in CANONICAL:
            old = item["id"]
            item["id"] = CANONICAL[old]
            item["fileName"] = f"{item['id']}.pdf"
            source_pdf = ROOT / "Content" / "Originals" / f"{old}.pdf"
            target_pdf = ROOT / "Content" / "Originals" / item["fileName"]
            if source_pdf.is_file() and not target_pdf.is_file():
                source_pdf.replace(target_pdf)
    anchors = {}
    for key, anchor in (index.get("anchors") or {}).items():
        document_id = anchor.get("documentID")
        if document_id in REMOVE_DOCS:
            continue
        if document_id in CANONICAL:
            anchor = dict(anchor)
            anchor["documentID"] = CANONICAL[document_id]
        anchors[CANONICAL.get(key, key)] = anchor
    index["anchors"] = anchors
    save_json(index_path, index)

    drop_families = {"usc28", "frcp", "frap", "patg"}
    drop_ids = {"paris4", "pct3", "pct22", "m201", "m707"}
    source_removed = 0
    for path in sorted((ROOT / "Content").glob("Sources-*.txt")):
        source_removed += filter_lines(
            path,
            lambda fields: fields[0] in drop_ids or (len(fields) > 1 and fields[1] in drop_families),
        )
    location_removed = filter_lines(
        ROOT / "Content" / "DocumentLocations.txt",
        lambda fields: len(fields) > 1 and (fields[1] in REMOVE_DOCS or fields[1] == "unitary"),
    )
    # Point remaining location rows at canonical document ids.
    locations = ROOT / "Content" / "DocumentLocations.txt"
    rewritten = []
    for line in locations.read_text(encoding="utf-8").splitlines():
        fields = line.split("|")
        if len(fields) > 1 and fields[1] in CANONICAL:
            fields[1] = CANONICAL[fields[1]]
            line = "|".join(fields)
        rewritten.append(line)
    locations.write_text("\n".join(rewritten) + "\n", encoding="utf-8")

    REPORT["regulations"] = {"removedIds": sorted(REMOVE_DOCS), "fulltextBytesRemovedApprox": removed_bytes}
    REPORT["dedup"] = {"collapsed": sorted(set(removed_ids) - REMOVE_DOCS), "sourcesRemoved": source_removed, "locationsRemoved": location_removed}


def clean_cn_titles_and_texts():
    docs = {item["id"]: item for item in load_json(MANIFEST)["documents"]}
    cleaned = 0
    for doc_id, document in list(docs.items()):
        if not doc_id.startswith("cn-top10-"):
            continue
        title = clean_title(document.get("title") or "")
        texts = []
        for part in document.get("parts") or []:
            texts.append(unpack_js((FULLTEXT / part["file"]).read_text(encoding="utf-8")))
        body = strip_cms("\n".join(texts))
        if title != (document.get("title") or "") or body != "\n".join(texts):
            written, size, _normalized = write_packed(FULLTEXT, doc_id, body if body.endswith("\n") else body + "\n")
            document["title"] = title or document.get("title")
            document["parts"] = written
            document["size"] = size
            cleaned += 1
    rewrite_manifest(docs)

    official_path = DATA / "catalogs" / "cn_official_cases.json"
    official = load_json(official_path)
    for item in official.get("items") or []:
        if item.get("titleZh"):
            item["titleZh"] = clean_title(item["titleZh"])
        if item.get("summaryZh"):
            item["summaryZh"] = strip_cms(item["summaryZh"]).replace("\n", " ")
    save_json(official_path, official)
    REPORT["cnTitlesCleaned"] = cleaned


def label_ptab_and_summaries():
    path = DATA / "catalogs" / "us_ptab_catalog.json"
    catalog = load_json(path)
    withdrawn = 0
    placeholders = 0
    manifest_ids = {item["id"] for item in load_json(MANIFEST)["documents"]}
    for record in catalog["records"]:
        designations = record.get("designations") or []
        if record.get("archived") or any(str(item).startswith("former-") for item in designations):
            withdrawn += 1
            kind = "原先例" if "former-precedential" in designations else "原指导性裁决" if "former-informative" in designations else "原指定"
            record["status"] = f"已撤销指定（{kind}）"
            record["effectLevelHint"] = "withdrawn-designation"
        if record["id"] not in manifest_ids:
            title = record.get("titleOrig") or record.get("titleZh") or record["id"]
            record["summaryZh"] = (
                f"暂无官方文本。{title}，案号 {record.get('caseNumber') or '未载明'}，"
                f"决定日 {record.get('decisionDate') or '未载明'}。本库未取得可核对的 USPTO 决定书，摘要不摘录裁决内容。"
            )
            placeholders += 1
    save_json(path, catalog)
    REPORT["ptabWithdrawn"] = withdrawn
    REPORT["placeholderSummaries"] = placeholders


def main():
    remove_dwj()
    remove_regulations_and_dedup()
    clean_cn_titles_and_texts()
    label_ptab_and_summaries()
    print(json.dumps(REPORT, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
