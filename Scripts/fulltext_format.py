#!/usr/bin/env python3
"""Normalize extracted full text and store one script-loadable copy."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path


MAX_PART = 5_000_000
PAGE_MARK = re.compile(r"----- 第 (\d+) 页 / page \d+ -----")
COMPACT_MARK = re.compile(r"〔p\.(\d+)〕")


def normalize_text(text):
    text = text.replace("\r\n", "\n").replace("\f", "\n")
    text = PAGE_MARK.sub(lambda match: f"〔p.{match.group(1)}〕", text)
    pages = split_pages(text)
    pages = drop_running_lines(pages)
    cleaned_pages = []
    for number, body in pages:
        lines = []
        blank = 0
        for raw in body.split("\n"):
            line = raw.replace("\t", " ").rstrip()
            line = re.sub(r" {3,}", "  ", line)
            if not line.strip():
                blank += 1
                if blank == 1 and lines:
                    lines.append("")
                continue
            blank = 0
            lines.append(line)
        while lines and not lines[-1]:
            lines.pop()
        cleaned_pages.append((number, "\n".join(lines)))
    chunks = []
    for number, body in cleaned_pages:
        if number is None:
            if body:
                chunks.append(body)
            continue
        chunks.append(f"〔p.{number}〕")
        if body:
            chunks.append(body)
    return "\n".join(chunks).strip() + "\n"


def split_pages(text):
    pages = []
    current_no = None
    current = []
    for line in text.split("\n"):
        match = COMPACT_MARK.fullmatch(line.strip())
        if match:
            pages.append((current_no, "\n".join(current)))
            current_no = int(match.group(1))
            current = []
            continue
        current.append(line)
    pages.append((current_no, "\n".join(current)))
    return pages


def drop_running_lines(pages):
    numbered = [(number, body) for number, body in pages if number is not None]
    if len(numbered) < 3:
        return pages
    counts = Counter()
    for _, body in numbered:
        seen = set()
        lines = [line.strip() for line in body.split("\n") if line.strip()]
        edge = lines[:2] + lines[-2:]
        for line in edge:
            if 2 <= len(line) <= 80:
                seen.add(line)
        counts.update(seen)
    threshold = max(3, int(len(numbered) * 0.4))
    running = {line for line, count in counts.items() if count >= threshold}
    if not running:
        return pages
    cleaned = []
    for number, body in pages:
        if number is None:
            cleaned.append((number, body))
            continue
        kept = [line for line in body.split("\n") if line.strip() not in running]
        cleaned.append((number, "\n".join(kept)))
    return cleaned


def pack_js(text):
    payload = json.dumps(text, ensure_ascii=False)
    return (
        "(window.__PATENT_FULLTEXT_PARTS__||(window.__PATENT_FULLTEXT_PARTS__=[])).push("
        + payload
        + ");\n"
    )


def unpack_js(raw):
    start = raw.find("(")
    end = raw.rfind(")")
    if start < 0 or end < 0:
        raise ValueError("fulltext script is not a packed part")
    # payload is the JSON string argument of push(...)
    marker = ".push("
    at = raw.find(marker)
    if at < 0:
        raise ValueError("fulltext script is missing push")
    return json.loads(raw[at + len(marker): raw.rfind(")")])


def write_packed(fulltext_dir, doc_id, text):
    fulltext_dir.mkdir(parents=True, exist_ok=True)
    normalized = normalize_text(text)
    packed = pack_js(normalized)
    encoded = packed.encode("utf-8")
    for old in list(fulltext_dir.glob(f"{doc_id}.md")) + list(fulltext_dir.glob(f"{doc_id}.part*.md")) + list(fulltext_dir.glob(f"{doc_id}.js")) + list(fulltext_dir.glob(f"{doc_id}.part*.js")):
        old.unlink()
    if len(encoded) <= MAX_PART:
        path = fulltext_dir / f"{doc_id}.js"
        path.write_bytes(encoded)
        parts = [path]
    else:
        parts = []
        chunks = re.split(r"(?=〔p\.\d+〕)", normalized)
        current, size, index = [], 0, 1
        for chunk in chunks:
            piece = pack_js(chunk)
            piece_size = len(piece.encode("utf-8"))
            if current and size + piece_size > MAX_PART:
                part = fulltext_dir / f"{doc_id}.part{index:02d}.js"
                part.write_text(pack_js("".join(current)), encoding="utf-8")
                parts.append(part)
                index += 1
                current, size = [chunk], piece_size
            else:
                current.append(chunk)
                size += piece_size
        if current:
            part = fulltext_dir / f"{doc_id}.part{index:02d}.js"
            part.write_text(pack_js("".join(current)), encoding="utf-8")
            parts.append(part)
    written = []
    for part in parts:
        data = part.read_bytes()
        if len(data) > MAX_PART:
            raise ValueError(f"{part.name} exceeds {MAX_PART} bytes")
        written.append({"file": part.name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    return written, sum(item["size"] for item in written), normalized
