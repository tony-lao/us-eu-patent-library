#!/usr/bin/env python3
"""Classify EPO T decisions as examination appeals or opposition appeals."""

from __future__ import annotations

import json
import re
from pathlib import Path

from fulltext_format import unpack_js


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "Data" / "catalogs" / "epo_boa_catalog.jsonl"
MANIFEST = ROOT / "Data" / "fulltext" / "manifest.json"
FULLTEXT = ROOT / "Data" / "fulltext"

EXAM = re.compile(
    r"decision of the examining division|examining division dated|"
    r"entscheidung der pr[uü]fungsabteilung|pr[uü]fungsabteilung|"
    r"d[eé]cision de la division d.examen|division d.examen|"
    r"refusal of the application|application was refused|application is refused",
    re.I,
)
OPPOSITION = re.compile(
    r"decision of the opposition division|opposition division dated|"
    r"entscheidung der einspruchsabteilung|einspruchsabteilung|"
    r"d[eé]cision de la division d.opposition|division d.opposition|"
    r"\bopponent\b|\bopponents\b|einsprechende|opposant|"
    r"patent proprietor|patentinhaber|titulaire du brevet",
    re.I,
)
APPEALED_EXAM = re.compile(
    r"appeal against the decision of the examining division|"
    r"beschwerde gegen die entscheidung der pr[uü]fungsabteilung|"
    r"recours contre la d[eé]cision de la division d.examen",
    re.I,
)
APPEALED_OPP = re.compile(
    r"appeal against the decision of the opposition division|"
    r"beschwerde gegen die entscheidung der einspruchsabteilung|"
    r"recours contre la d[eé]cision de la division d.opposition",
    re.I,
)


def text_of(document):
    chunks = []
    for part in document.get("parts") or []:
        chunks.append(unpack_js((FULLTEXT / part["file"]).read_text(encoding="utf-8")))
    return "\n".join(chunks)


def classify(text):
    head = text[:6000]
    exam_appeal = bool(APPEALED_EXAM.search(text))
    opp_appeal = bool(APPEALED_OPP.search(text))
    if exam_appeal and not opp_appeal:
        return "examination-appeal"
    if opp_appeal and not exam_appeal:
        return "opposition-appeal"
    exam = bool(EXAM.search(head))
    opp = bool(OPPOSITION.search(head))
    if opp and not exam:
        return "opposition-appeal"
    if exam and not opp:
        return "examination-appeal"
    if opp and exam:
        # Opposition files often recite the earlier examination history.
        if re.search(r"opposition division|einspruchsabteilung|division d.opposition", head, re.I):
            return "opposition-appeal"
        return ""
    return ""


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docs = {item["id"]: item for item in manifest["documents"]}
    rows = [json.loads(line) for line in CATALOG.read_text(encoding="utf-8").splitlines() if line.strip()]
    counts = {"examination-appeal": 0, "opposition-appeal": 0, "unknown": 0}
    for row in rows:
        if row.get("caseCode") != "T":
            row.pop("appealKind", None)
            continue
        document = docs.get(row["id"])
        kind = classify(text_of(document)) if document else ""
        if kind:
            row["appealKind"] = kind
            counts[kind] += 1
        else:
            row.pop("appealKind", None)
            counts["unknown"] += 1
    CATALOG.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == "__main__":
    main()
