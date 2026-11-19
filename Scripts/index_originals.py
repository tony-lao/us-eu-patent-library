#!/usr/bin/env python3
"""Build the offline PDF catalogue and resolve citations to pages of the original files."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import logging
import re
import unicodedata

from pypdf import PdfReader

logging.getLogger("pypdf").setLevel(logging.ERROR)

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "Content"
FOLDER = CONTENT / "Originals"
CACHE = ROOT / ".build" / "original-text"
FAMILIES = {
    "usc35": "usc35", "usc28": "usc28", "cfr": "cfr", "epca": "epc",
    "epcr": "epc-rules", "epgl": "epo-guidelines", "rpba": "rpba", "upca": "unitary",
    "unipat": "unitary", "frcp": "frcp", "frap": "frap", "cand": "cand", "patg": "patg",
}
DOCUMENT_FOR = {
    "mintro": "mpep-intro", "m201": "mpep-200", "m707": "mpep-700", "m2131": "mpep-2100",
    "pct3": "pct", "pct22": "pct", "paris4": "paris", "upr6": "upr",
}


def rows(path):
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                yield [field.strip() for field in line.split("|")]


def normalize(text):
    text = re.sub(r"(?<=[a-z])[-\u00ad]\s*\n\s*(?=[a-z])", "", text)
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(re.findall(r"[a-z0-9]+", text))


def document(entry, indexed):
    identifier, title, issuer, edition, urls = entry
    path = FOLDER / f"{identifier}.pdf"
    if not path.is_file():
        return identifier, None, []
    key = sha256(path.read_bytes()).hexdigest()
    if identifier not in indexed:
        reader = PdfReader(path, strict=False)
        count = len(reader.pages)
        return identifier, {
            "id": identifier, "fileName": path.name, "title": title, "issuer": issuer,
            "edition": edition, "pageCount": count, "sha256": key, "publisherURLs": urls.split("~"),
        }, []
    cache = CACHE / f"{identifier}-{key[:16]}.json"
    if cache.is_file():
        pages = json.loads(cache.read_text(encoding="utf-8"))
    else:
        reader = PdfReader(path, strict=False)
        pages = [page.extract_text() or "" for page in reader.pages]
        if not pages:
            raise ValueError(f"{identifier} has no PDF pages")
        cache.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    return identifier, {
        "id": identifier, "fileName": path.name, "title": title, "issuer": issuer,
        "edition": edition, "pageCount": len(pages), "sha256": key, "publisherURLs": urls.split("~"),
    }, pages


def contains(text, fragment):
    return f" {fragment} " in f" {text} " or (
        len(fragment) >= 24 and fragment.replace(" ", "") in text.replace(" ", "")
    )


def choose_exact(phrase, normalized_pages, use_last):
    # An ellipsis in the short quotation marks an intentional omission.
    fragments = [fragment.strip() for fragment in re.split(r"…|\.{3}", phrase) if normalize(fragment)]
    patterns = [normalize(fragment) for fragment in fragments]
    if not patterns:
        return None
    hits = [number for number, text in enumerate(normalized_pages, 1)
            if all(contains(text, fragment) for fragment in patterns)]
    if not hits:
        return None
    return (hits[-1] if use_last else hits[0]), max(fragments, key=len), hits


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    overrides = {key: (identifier, int(index), marker) for key, identifier, index, marker
                 in rows(CONTENT / "DocumentLocations.txt")}
    sources = [row for path in sorted(CONTENT.glob("Sources-*.txt")) for row in rows(path)]
    indexed = {DOCUMENT_FOR.get(row[0], FAMILIES.get(row[1], row[0])) for row in sources}
    indexed.update(doc for doc, _, _ in overrides.values())
    with ThreadPoolExecutor(max_workers=5) as executor:
        loaded = list(executor.map(lambda entry: document(entry, indexed), rows(CONTENT / "Documents.txt")))
    docs = {key: meta for key, meta, _ in loaded if meta}
    texts = {key: pages for key, meta, pages in loaded if meta}
    normalized_texts = {key: [normalize(page) for page in pages] for key, pages in texts.items()}
    anchors = {}
    uncertain = []
    fallback = []
    for key, family, locator, _, excerpt, _, *details in sources:
        doc = DOCUMENT_FOR.get(key, FAMILIES.get(family, key))
        if key in overrides:
            doc, page, marker = overrides[key]
            if doc not in docs or not 1 <= page <= docs[doc]["pageCount"]:
                raise ValueError(f"Invalid PDF anchor for {key}: {doc}, page {page}")
            if not contains(normalized_texts[doc][page - 1], normalize(marker)):
                raise ValueError(f"Marker not found on the indexed page for {key}: {doc}, p. {page}")
        elif doc not in docs:
            fallback.append((key, doc, locator))
            continue
        else:
            decision = bool(details and details[-1] == "公开裁判")
            match = choose_exact(excerpt, normalized_texts[doc], decision)
            if not match:
                uncertain.append((key, doc, locator, excerpt))
                continue
            page, marker, matches = match
            if len(matches) > 1:
                print(f"Multiple matches: {key} {doc} {matches} → {page}")
        anchors[key] = {"documentID": doc, "page": page, "marker": marker}
    for row in uncertain:
        print("Needs locator:", " | ".join(row))
    for row in fallback:
        print("Web fallback:", " | ".join(row))
    index = {"documents": list(docs.values()), "anchors": anchors}
    if uncertain:
        print(f"Resolved {len(anchors)}; {len(uncertain)} require a locator.")
        return 1
    (FOLDER / "Index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PDF library: {len(docs)} original files, {len(anchors)} anchored references, {len(fallback)} web links.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
