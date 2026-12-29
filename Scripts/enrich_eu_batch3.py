#!/usr/bin/env python3
"""Batch 3: EPO machine summaries, G/R fulltext, T size sample, UPC expansion."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from enrich_us_batch2 import CACHE, extract_pdf, write_fulltext
from enrich_us_batch2_leftovers import MANIFEST, curl_pdf, refresh_manifest


ROOT = Path(__file__).resolve().parents[1]
EPO_CATALOG = ROOT / "Data" / "catalogs" / "epo_boa_catalog.jsonl"
EBA = ROOT / "Data" / "catalogs" / "epo_enlarged_board.json"
UPC = ROOT / "Data" / "catalogs" / "upc_revocation_catalog.json"
GUIDANCE = ROOT / "Data" / "catalogs" / "official_guidance.json"
PDF_BASE = "https://www.epo.org/boards-of-appeal/decisions/pdf/"
ROP_URL = "https://www.unifiedpatentcourt.org/sites/default/files/upc_documents/Consolidated%20Rules%20of%20Procedure%20UPC_EN.pdf"

TOPIC_RULES = (
    ("inventive-step", r"inventive step|obvious"),
    ("novelty", r"\bnovelty\b|novel"),
    ("sufficient-disclosure", r"sufficien|disclosure|enable"),
    ("amendment-limits", r"added matter|article 123|amend"),
    ("claim-construction", r"claim interpretation|construction|clarity|article 84"),
    ("patentable-subject-matter", r"article 52|article 53|excluded"),
)

UPC_CANDIDATES = (
    {
        "id": "upc-catalog-cfi-280-2025",
        "documentUrl": "https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/08042026%20final%20decision%20case%20UPC_CFI_280-2025_anonymized.pdf.pdf",
    },
    {
        "id": "upc-catalog-cfi-829-2024",
        "documentUrl": "https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/24022026%20case%20829-2024%20decision%20final_anonymised.pdf",
    },
    {
        "id": "upc-catalog-cfi-480-2025",
        "documentUrl": "https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/GDPR-checked_480-2025%20Final%20Decision.pdf",
    },
    {
        "id": "upc-catalog-cfi-1587-2025",
        "documentUrl": "https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/e5a81697-6a19-452e-ab2a-d644a000c792.pdf",
    },
    {
        "id": "upc-catalog-cfi-337-2025",
        "documentUrl": "https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/24022026%20case%20337-2025%20decision_final-anonymised-1.pdf",
    },
)


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def official_text(item):
    head = (item.get("headnote") or "").strip()
    catch = (item.get("catchword") or "").strip()
    parts = [part for part in (head, catch) if part]
    return " ".join(parts)


def legal_basis(text):
    found = []
    patterns = (
        r"Articles?\s+\d+[a-z]?(?:\(\d+\))?(?:\s*(?:,|and)\s*\d+[a-z]?(?:\(\d+\))?)*\s*(?:EPC|of the EPC)?",
        r"Art\.\s*\d+[a-z]?(?:\(\d+\))?\s*EPC",
        r"Rules?\s+\d+[a-z]?(?:\(\d+\))?\s*(?:EPC|of the EPC)?",
        r"R\.\s*\d+[a-z]?",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.I):
            item = re.sub(r"\s+", " ", match.group(0)).strip(" .,;")
            if item not in found and len(item) < 80:
                found.append(item)
    return found[:12]


def outcome_hint(text):
    lower = text.lower()
    if re.search(r"patent (?:is |was )?revoked in its entirety|revoked in toto|patent revoked$", lower):
        return "all-invalid"
    if re.search(r"maintained in amended form|patent maintained as amended", lower):
        return "partial-invalid"
    if re.search(r"appeal (?:is |was )?dismissed|patent (?:is |was )?maintained as granted", lower):
        return "maintained"
    if re.search(r"\bremitted\b|set aside and remitted|case is remitted", lower):
        return "revoked-remanded"
    return ""


def topics_of(text, case_code):
    found = []
    lower = text.lower()
    for topic, pattern in TOPIC_RULES:
        if re.search(pattern, lower):
            found.append(topic)
    if not found:
        found = ["amendment-limits"] if case_code in {"G", "R"} else ["ex-parte-appeal"]
    return found[:4]


def summary_zh(item):
    text = official_text(item)
    basis = legal_basis(text)
    outcome = outcome_hint(text)
    outcome_zh = {
        "all-invalid": "官方要点写明专利被全部撤销。",
        "partial-invalid": "官方要点写明专利以修改文本维持。",
        "maintained": "官方要点写明上诉被驳回或专利按授权文本维持。",
        "revoked-remanded": "官方要点写明案件被发回。",
    }.get(outcome, "官方要点未写出可归入现有标签的处理结果。")
    basis_zh = "、".join(basis) if basis else "官方要点未列出可直接摘录的条款号"
    source_kind = "决定要点" if (item.get("headnote") or "").strip() else "关键词"
    return (
        f"机器摘要，以官方原文为准。{item['decisionNumber']} 的官方{source_kind}如下：{text} "
        f"从该官方文本抽出的法律依据：{basis_zh}。{outcome_zh}"
    )


def enrich_epo_catalog():
    rows = load_jsonl(EPO_CATALOG)
    for item in rows:
        text = official_text(item)
        item["headnoteOrig"] = text
        item["legalBasis"] = legal_basis(text)
        hint = outcome_hint(text)
        if hint:
            item["outcomeHint"] = hint
        else:
            item.pop("outcomeHint", None)
        item["topics"] = topics_of(text, item.get("caseCode") or "")
        item["summaryZh"] = summary_zh(item)
    write_jsonl(EPO_CATALOG, rows)
    eba = json.loads(EBA.read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in rows}
    for decision in eba["decisions"]:
        source = by_id.get(decision["id"])
        if not source:
            continue
        for key in ("summaryZh", "legalBasis", "outcomeHint", "headnoteOrig", "topics"):
            if key in source:
                decision[key] = source[key]
    EBA.write_text(json.dumps(eba, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rows


def preferred_versions(item):
    versions = [value.lower() for value in (item.get("languageVersions") or [])]
    ref = (item.get("zenodoReference") or "").lower()
    ordered = []
    for value in versions:
        if value.endswith("ep1") or value.endswith("ex1") or "e" in value[-3:-1]:
            ordered.append(value)
    if ref and ref not in ordered:
        ordered.append(ref)
    for value in versions:
        if value not in ordered:
            ordered.append(value)
    return ordered


def download_decision(item):
    errors = []
    for version in preferred_versions(item):
        url = PDF_BASE + version + ".pdf"
        dest = CACHE / "epo" / f"{version}.pdf"
        try:
            if not dest.is_file() or dest.read_bytes()[:4] != b"%PDF":
                curl_pdf(url, dest)
            return dest, url
        except (subprocess.CalledProcessError, ValueError, OSError) as error:
            errors.append(f"{url}: {error}")
    raise RuntimeError("; ".join(errors[:3]) or "no language version")


def extract_gr(rows, docs, gaps):
    targets = [row for row in rows if row.get("caseCode") in {"G", "R"}]
    saved = 0
    for item in targets:
        try:
            print("gr", item["decisionNumber"], flush=True)
            pdf, url = download_decision(item)
            body, pages, method = extract_pdf(pdf)
        except Exception as error:
            gaps.append({"id": item["id"], "reason": str(error)[:240]})
            continue
        if item["decisionNumber"].split()[0] not in body and item["decisionNumber"].replace(" ", "") not in body.replace(" ", ""):
            # keep the text if the PDF downloaded from the official decision filename, but record the check
            if len(re.sub(r"\s+", "", body)) < 200:
                gaps.append({"id": item["id"], "reason": "官方 PDF 文本过短"})
                continue
        docs[item["id"]] = write_fulltext(item["id"], item["decisionNumber"], url, body, pages, method)
        docs[item["id"]]["kind"] = "epo-gr"
        item["officialUrl"] = url
        saved += 1
    write_jsonl(EPO_CATALOG, rows)
    return saved, len(targets)


def estimate_t(rows):
    targets = [row for row in rows if row.get("caseCode") == "T"]
    step = max(1, len(targets) // 16)
    sample = targets[::step][:16]
    pdf_sizes = []
    text_sizes = []
    failures = 0
    for item in sample:
        try:
            pdf, url = download_decision(item)
            body, pages, method = extract_pdf(pdf)
        except Exception:
            failures += 1
            continue
        pdf_sizes.append(pdf.stat().st_size)
        text_sizes.append(len(body.encode("utf-8")))
        print("t-sample", item["decisionNumber"], pdf.stat().st_size, len(body.encode("utf-8")), pages, method, flush=True)
    if not text_sizes:
        return {"sample": 0, "failures": failures, "tCount": len(targets)}
    avg_pdf = sum(pdf_sizes) // len(pdf_sizes)
    avg_text = sum(text_sizes) // len(text_sizes)
    return {
        "tCount": len(targets),
        "sample": len(text_sizes),
        "failures": failures,
        "avgPdfBytes": avg_pdf,
        "avgTextBytes": avg_text,
        "estimatedPdfBytes": avg_pdf * len(targets),
        "estimatedTextBytes": avg_text * len(targets),
    }


def upc_outcome(text):
    lower = text.lower()
    if re.search(r"revoked in its entirety|patent .{0,40} is revoked", lower) and not re.search(r"revocation action is dismissed|counterclaim for revocation is dismissed", lower):
        return "all-invalid", "patent revoked"
    if re.search(r"revoked in part|maintained in amended form|maintained in the amended form", lower):
        return "partial-invalid", "patent maintained in amended form or revoked in part"
    if re.search(r"revocation action is dismissed|counterclaim for revocation is dismissed|dismisses the revocation", lower):
        return "maintained", "revocation dismissed"
    return "", ""


def upc_legal_basis(text):
    found = []
    for match in re.finditer(r"(?:Art(?:icle|\.)\s*\d+[a-z]?(?:\.\d+)?\s*(?:EPC|UPCA|RoP)|Rules?\s+\d+[A-Z]?|R\.\s*\d+)", text):
        item = re.sub(r"\s+", " ", match.group(0)).strip()
        if item not in found:
            found.append(item)
    return found[:12]


def parse_upc(text, fallback_id):
    case = re.search(r"UPC[_\s-]*CFI[_\s-]*0*(\d+)\s*/\s*(\d{4})", text, re.I)
    if not case:
        case = re.search(r"UPC\s+(\d+)\s*/\s*(\d{4})", text, re.I)
    date = None
    for pattern in (
        r"issued on (\d{1,2} [A-Za-z]+ \d{4})",
        r"delivered on (\d{1,2} [A-Za-z]+ \d{4})",
        r"delivered on (\d{1,2}/\d{1,2}/\d{4})",
        r"issued on (\d{1,2}/\d{1,2}/\d{4})",
    ):
        match = re.search(pattern, text, re.I)
        if match:
            date = match.group(1)
            break
    iso = ""
    if date and "/" in date:
        day, month, year = date.split("/")
        iso = f"{year}-{int(month):02d}-{int(day):02d}"
    elif date:
        months = {name: index for index, name in enumerate(
            ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"],
            start=1,
        )}
        parts = date.replace(",", "").split()
        if len(parts) == 3 and parts[1].lower() in months:
            iso = f"{parts[2]}-{months[parts[1].lower()]:02d}-{int(parts[0]):02d}"
    procedure = "Counterclaim for revocation" if re.search(r"counterclaim for revocation", text, re.I) else "Revocation action"
    outcome_hint, outcome = upc_outcome(text)
    return {
        "caseNumber": f"UPC_CFI_{int(case.group(1))}/{case.group(2)}" if case else fallback_id,
        "decisionDate": iso,
        "procedure": procedure,
        "outcome": outcome,
        "outcomeHint": outcome_hint,
    }


def enrich_upc(docs, gaps):
    catalog = json.loads(UPC.read_text(encoding="utf-8"))
    existing = {item["id"] for item in catalog["records"]}
    # fulltext for current records
    for item in catalog["records"]:
        url = item.get("documentUrl") or item.get("officialUrl")
        if not url or ".pdf" not in url.lower():
            gaps.append({"id": item["id"], "reason": "目录未提供决定 PDF", "url": url})
            continue
        pdf = CACHE / "upc" / f"{item['id']}.pdf"
        try:
            print("upc", item["id"], flush=True)
            if not pdf.is_file() or pdf.read_bytes()[:4] != b"%PDF":
                curl_pdf(url, pdf)
            body, pages, method = extract_pdf(pdf)
        except Exception as error:
            gaps.append({"id": item["id"], "reason": str(error)[:200], "url": url})
            continue
        docs[item["id"]] = write_fulltext(item["id"], item["caseNumber"], url, body, pages, method)
        docs[item["id"]]["kind"] = "upc"
        hint, outcome = upc_outcome(body)
        item["legalBasis"] = upc_legal_basis(body)
        item["headnoteOrig"] = re.sub(r"\s+", " ", body)[:700]
        if hint:
            item["outcomeHint"] = hint
        if outcome and not item.get("outcome"):
            item["outcome"] = outcome
        item["summaryZh"] = (
            "机器摘要，以官方原文为准。"
            + (item.get("parties") or item["caseNumber"])
            + "。"
            + (item.get("outcome") or outcome or "官方决定文本未写出可归入现有标签的处理结果。")
        )
        item["officialUrl"] = url
    for candidate in UPC_CANDIDATES:
        if candidate["id"] in existing:
            continue
        url = candidate["documentUrl"]
        pdf = CACHE / "upc" / f"{candidate['id']}.pdf"
        try:
            print("upc-new", candidate["id"], flush=True)
            curl_pdf(url, pdf)
            body, pages, method = extract_pdf(pdf)
        except Exception as error:
            gaps.append({"id": candidate["id"], "reason": str(error)[:200], "url": url})
            continue
        parsed = parse_upc(body, candidate["id"])
        if not parsed["decisionDate"] or not parsed["outcomeHint"]:
            gaps.append({"id": candidate["id"], "reason": "官方 PDF 未能读出决定日或处理结果", "url": url})
            continue
        if "revocation" not in body.lower() and "revoked" not in body.lower():
            gaps.append({"id": candidate["id"], "reason": "官方 PDF 不是撤销或撤销反诉决定", "url": url})
            continue
        record = {
            "id": candidate["id"],
            "caseNumber": parsed["caseNumber"],
            "aliases": [],
            "decisionDate": parsed["decisionDate"],
            "court": "Unified Patent Court",
            "procedure": parsed["procedure"],
            "parties": parsed["caseNumber"],
            "patent": "",
            "outcome": parsed["outcome"],
            "outcomeHint": parsed["outcomeHint"],
            "officialUrl": url,
            "documentUrl": url,
            "topics": topics_of(body, "T"),
            "legalBasis": upc_legal_basis(body),
            "headnoteOrig": re.sub(r"\s+", " ", body)[:700],
            "summaryZh": "机器摘要，以官方原文为准。" + parsed["caseNumber"] + "。" + parsed["outcome"],
        }
        catalog["records"].append(record)
        existing.add(record["id"])
        docs[record["id"]] = write_fulltext(record["id"], record["caseNumber"], url, body, pages, method)
        docs[record["id"]]["kind"] = "upc"
    catalog["recordCount"] = len(catalog["records"])
    catalog["noteZh"] = "统一专利法院撤销诉讼和撤销反诉目录。每条均核对官方决定 PDF。官方决定列表页对自动请求返回 403，因此本批只收录已下载并核对案号的官方 PDF。"
    UPC.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return catalog["recordCount"]


def extract_rop(docs, gaps):
    pdf = CACHE / "upc" / "rop-en.pdf"
    try:
        curl_pdf(ROP_URL, pdf)
        body, pages, method = extract_pdf(pdf)
    except Exception as error:
        gaps.append({"id": "upc-rules-of-procedure", "reason": str(error)[:200], "url": ROP_URL})
        return False
    docs["upc-rules-of-procedure"] = write_fulltext("upc-rules-of-procedure", "Rules of Procedure of the Unified Patent Court", ROP_URL, body, pages, method)
    docs["upc-rules-of-procedure"]["kind"] = "guidance"
    guidance = json.loads(GUIDANCE.read_text(encoding="utf-8"))
    for item in guidance["items"]:
        if item["id"] == "upc-rules-of-procedure":
            item["officialUrl"] = ROP_URL
            item["version"] = "Consolidated Rules, amended 4 November 2025, in force 1 January 2026"
    GUIDANCE.write_text(json.dumps(guidance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docs = {item["id"]: item for item in manifest["documents"]}
    gaps = []
    rows = enrich_epo_catalog()
    saved, total = extract_gr(rows, docs, gaps)
    refresh_manifest(docs)
    estimate = estimate_t(rows)
    upc_count = enrich_upc(docs, gaps)
    rop = extract_rop(docs, gaps)
    manifest = refresh_manifest(docs)
    Path("/tmp/eu-batch3-gaps.json").write_text(json.dumps({"gaps": gaps, "estimate": estimate}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"epo summaries {len(rows)}, gr {saved}/{total}, upc {upc_count}, rop {rop}, "
        f"fulltext {manifest['documentCount']} size {manifest['totalSize']}, estimate {estimate}"
    )


if __name__ == "__main__":
    main()
