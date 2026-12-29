#!/usr/bin/env python3
"""Taxonomy helpers for case classification. Standard library only."""

from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TAXONOMY_PATH = ROOT / "Data" / "schema" / "taxonomy.json"

TAXONOMY_FIELDS = (
    "authorityKind",
    "authorityId",
    "procedureId",
    "documentType",
    "taxonomyPath",
    "effectLevel",
    "outcome",
    "patentType",
    "collectionMethod",
    "year",
    "ipcField",
)

EMPTY_OK = {
    "authorityKind",
    "authorityId",
    "procedureId",
    "documentType",
    "effectLevel",
    "outcome",
    "patentType",
    "ipcField",
}


class TaxonomyError(Exception):
    """Raised when taxonomy data is invalid."""


def load_taxonomy():
    payload = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    if not isinstance(payload.get("caseTree"), list) or not payload.get("tags"):
        raise TaxonomyError("Data/schema/taxonomy.json 缺少 caseTree 或 tags")
    return payload


def tag_ids(taxonomy, name):
    return {item["id"] for item in taxonomy["tags"][name]}


def walk_paths(nodes, prefix=None):
    prefix = prefix or []
    paths = set()
    for node in nodes:
        path = prefix + [node["id"]]
        children = node.get("children") or []
        if children:
            paths.update(walk_paths(children, path))
        else:
            paths.add(tuple(path))
        paths.add(tuple(path))
    return paths


def allowed_paths(taxonomy):
    return walk_paths(taxonomy["caseTree"])


def year_of(decision_date):
    return decision_date[:4] if isinstance(decision_date, str) and len(decision_date) >= 4 else ""


def patent_type_from_text(*parts):
    text = " ".join(part for part in parts if part)
    if "外观设计" in text:
        return "design"
    if "实用新型" in text:
        return "utility-model"
    if "发明" in text:
        return "invention"
    return ""


def outcome_from_text(*parts):
    text = " ".join(part for part in parts if part)
    if re.search(r"全部无效|revoked in its entirety|宣告专利权全部无效", text, re.I):
        return "all-invalid"
    if re.search(r"部分无效|revoked in part|Claim \d+ revoked", text, re.I):
        return "partial-invalid"
    if re.search(r"维持专利权有效|驳回无效宣告请求|Revocation action dismissed|维持有效", text, re.I):
        return "maintained"
    if re.search(r"撤销驳回决定|判令重作|发回", text):
        return "revoked-remanded"
    return ""


def effect_from_text(*parts):
    text = " ".join(part for part in parts if part)
    if re.search(r"典型案例|十大案件", text):
        return "typical-top-case"
    if re.search(r"former-precedential|former-informative|已撤销指定", text, re.I):
        return "withdrawn-designation"
    if re.search(r"precedential|informative|Precedential|指导性|先例", text, re.I):
        return "precedential-informative"
    if text.strip():
        return "ordinary"
    return ""


def path_for(jurisdiction, authority_kind, authority_id, procedure_id, document_type):
    return [item for item in (jurisdiction, authority_kind, authority_id, procedure_id, document_type) if item]


def classify_curated(record):
    jurisdiction = record["jurisdiction"]
    authority = record["authority"]
    procedure = record["procedure"]
    case_number = record["caseNumber"]
    status = record["status"]
    title = record["titleZh"] + " " + record["titleOrig"]
    authority_kind = ""
    authority_id = ""
    procedure_id = ""
    document_type = ""

    if jurisdiction == "CN":
        if "复审和无效审理部" in authority:
            authority_kind = "administrative"
            authority_id = "cnipa-reexam-invalidation"
            if "复审" in procedure:
                procedure_id = "reexamination"
                document_type = "reexamination-decision"
            elif "结案通知书" in case_number:
                procedure_id = "invalidation"
                document_type = "invalidation-closure-notice"
            elif "无效" in procedure:
                procedure_id = "invalidation"
                document_type = "invalidation-decision"
        elif "最高人民法院知识产权法庭" in authority:
            authority_kind = "judicial"
            authority_id = "spc-ip-tribunal"
            procedure_id = "second-instance-administrative"
            document_type = "second-instance-judgment"
    elif jurisdiction == "US":
        if "Supreme Court" in authority:
            authority_kind = "judicial"
            authority_id = "scotus"
            procedure_id = "appeal"
            document_type = "opinion"
        elif "Federal Circuit" in authority or "Court of Appeals" in authority:
            authority_kind = "judicial"
            authority_id = "cafc"
            procedure_id = "appeal"
            document_type = "opinion"
        elif "Patent Trial and Appeal Board" in authority or "Patent Appeals and Interferences" in authority:
            authority_kind = "administrative"
            authority_id = "uspto-ptab"
            blob = f"{authority} {procedure} {case_number} {status}"
            if "Director Review" in blob:
                procedure_id = "director-review"
                document_type = "director-review-decision"
            elif "discretionary institution" in procedure or "institution" in procedure:
                procedure_id = "pgr" if "PGR" in case_number.upper() else "ipr"
                document_type = "institution-decision"
            elif "Ex parte" in procedure or "ex parte" in procedure:
                procedure_id = "ex-parte-appeal"
                document_type = "ex-parte-appeal-decision"
            elif "PGR" in case_number.upper():
                procedure_id = "pgr"
                document_type = "pgr-final-written-decision"
            elif "IPR" in case_number.upper():
                procedure_id = "ipr"
                document_type = "ipr-final-written-decision"
    elif jurisdiction == "EU":
        authority_kind = "appeal-board"
        authority_id = "epo-boards-of-appeal"
        prefix = case_number.strip()[:1].upper()
        mapping = {
            "G": ("enlarged-board-referral", "g-decision"),
            "T": ("technical-appeal", "t-decision"),
            "R": ("petition-for-review", "r-decision"),
        }
        if prefix in mapping:
            procedure_id, document_type = mapping[prefix]
        if prefix == "T" and record.get("appealKind") in {"examination-appeal", "opposition-appeal"}:
            procedure_id = record["appealKind"]
    elif jurisdiction == "UPC":
        authority_kind = "judicial"
        if "Court of Appeal" in authority:
            authority_id = "upc-court-of-appeal"
            procedure_id = "appeal"
            document_type = "appeal-decision"
        else:
            authority_id = "upc-court-of-first-instance"
            if "provisional measures" in procedure.lower():
                procedure_id = "provisional-measures"
                document_type = "provisional-measures-order"
            elif "Counterclaim" in procedure or "counterclaim" in procedure:
                procedure_id = "counterclaim-revocation"
                document_type = "counterclaim-decision"
            elif "Revocation" in procedure:
                procedure_id = "revocation-action"
                document_type = "revocation-decision"

    classified = dict(record)
    classified.update(
        {
            "authorityKind": authority_kind,
            "authorityId": authority_id,
            "procedureId": procedure_id,
            "documentType": document_type,
            "taxonomyPath": path_for(jurisdiction, authority_kind, authority_id, procedure_id, document_type),
            "effectLevel": effect_from_text(status, title),
            "outcome": outcome_from_text(status, record.get("summaryZh", "")),
            "patentType": patent_type_from_text(procedure, title, case_number),
            "collectionMethod": "curated",
            "year": year_of(record["decisionDate"]),
            "ipcField": "",
        }
    )
    return classified


def classify_catalog(record):
    jurisdiction = record["jurisdiction"]
    case_number = record.get("caseNumber") or ""
    procedure = record.get("procedure") or ""
    status = record.get("status") or ""
    title = f"{record.get('titleZh', '')} {record.get('titleOrig', '')}"
    authority = record.get("authority") or ""
    authority_kind = ""
    authority_id = ""
    procedure_id = ""
    document_type = ""

    if jurisdiction == "EU":
        authority_kind = "appeal-board"
        authority_id = "epo-boards-of-appeal"
        match = re.match(r"\s*([TGRJDW])\b", case_number, re.I)
        prefix = match.group(1).upper() if match else ""
        mapping = {
            "G": ("enlarged-board-referral", "g-decision"),
            "T": ("technical-appeal", "t-decision"),
            "R": ("petition-for-review", "r-decision"),
        }
        if prefix in mapping:
            procedure_id, document_type = mapping[prefix]
        if prefix == "T":
            split = record.get("appealKind") or ""
            if split == "examination-appeal":
                procedure_id = "examination-appeal"
            elif split == "opposition-appeal":
                procedure_id = "opposition-appeal"
    elif jurisdiction == "US":
        authority_kind = "administrative"
        authority_id = "uspto-ptab"
        upper = case_number.upper()
        title_upper = title.upper()
        hint_procedure = record.get("procedureIdHint") or ""
        hint_document = record.get("documentTypeHint") or ""
        if hint_procedure:
            procedure_id = hint_procedure
            document_type = hint_document
            if not document_type:
                blob = f"{record.get('summaryZh') or ''} {record.get('headnoteOrig') or ''}".upper()
                if "INSTITUTION" in blob and hint_procedure in {"ipr", "pgr", "cbm"}:
                    document_type = "institution-decision"
                elif hint_procedure == "ipr" and "FINAL WRITTEN" in blob:
                    document_type = "ipr-final-written-decision"
                elif hint_procedure == "pgr" and "FINAL WRITTEN" in blob:
                    document_type = "pgr-final-written-decision"
                elif hint_procedure == "ex-parte-appeal":
                    document_type = "ex-parte-appeal-decision"
                elif hint_procedure == "director-review":
                    document_type = "director-review-decision"
        elif "DIRECTOR REVIEW" in procedure.upper() or "DIRECTOR REVIEW" in status.upper():
            procedure_id = "director-review"
            document_type = "director-review-decision"
        elif re.search(r"\bPGR\d{4}-", upper) or re.search(r"\bPGR\d{4}-", title_upper):
            procedure_id = "pgr"
            document_type = "pgr-final-written-decision"
        elif re.search(r"\bIPR\d{4}-", upper) or re.search(r"\bIPR\d{4}-", title_upper):
            procedure_id = "ipr"
            document_type = "ipr-final-written-decision"
        elif re.search(r"\bCBM\d{4}-", upper) or re.search(r"\bCBM\d{4}-", title_upper):
            procedure_id = "cbm"
            document_type = "cbm-final-written-decision"
        elif title_upper.startswith("EX PARTE") or re.fullmatch(r"\d{4}-\d{6}", case_number.split(",")[0].strip()):
            procedure_id = "ex-parte-appeal"
            document_type = "ex-parte-appeal-decision"
        elif upper.startswith("INT.") or "INTERFERENCE" in title_upper or " V. " in title_upper:
            procedure_id = "interference"
            document_type = "interference-decision"
    elif jurisdiction == "UPC":
        authority_kind = "judicial"
        if "Appeal" in authority:
            authority_id = "upc-court-of-appeal"
            procedure_id = "appeal"
            document_type = "appeal-decision"
        else:
            authority_id = "upc-court-of-first-instance"
            if "Counterclaim" in procedure or "counterclaim" in procedure:
                procedure_id = "counterclaim-revocation"
                document_type = "counterclaim-decision"
            elif "Revocation" in procedure:
                procedure_id = "revocation-action"
                document_type = "revocation-decision"
    elif jurisdiction == "CN":
        return classify_curated({**record, "collectionMethod": "catalog"}) | {"collectionMethod": "catalog"}

    classified = dict(record)
    classified.update(
        {
            "authorityKind": authority_kind,
            "authorityId": authority_id,
            "procedureId": procedure_id,
            "documentType": document_type,
            "taxonomyPath": path_for(jurisdiction, authority_kind, authority_id, procedure_id, document_type),
            "effectLevel": effect_from_text(status, title),
            "outcome": record.get("outcomeHint") if record.get("outcomeHint") in {"all-invalid", "partial-invalid", "maintained", "revoked-remanded"} else outcome_from_text(status, record.get("headnoteOrig", ""), record.get("summaryZh", "")),
            "patentType": patent_type_from_text(procedure, title, case_number),
            "collectionMethod": "catalog",
            "year": year_of(record.get("decisionDate") or ""),
            "ipcField": "",
        }
    )
    return classified


def validate_taxonomy_fields(record, location, taxonomy, curated):
    tags = taxonomy["tags"]
    paths = allowed_paths(taxonomy)
    for field in TAXONOMY_FIELDS:
        if field not in record:
            raise TaxonomyError(f"{location} 缺少分类字段：{field}")
    if record["collectionMethod"] not in tag_ids(taxonomy, "collectionMethod"):
        raise TaxonomyError(f"{location}.collectionMethod 无效：{record['collectionMethod']}")
    if curated and record["collectionMethod"] != "curated":
        raise TaxonomyError(f"{location}.collectionMethod 应为 curated")
    if record["year"] != year_of(record["decisionDate"]):
        raise TaxonomyError(f"{location}.year 与 decisionDate 不一致")
    if record["ipcField"]:
        raise TaxonomyError(f"{location}.ipcField 目前应留空")
    for field, vocab in (
        ("authorityKind", "authorityKind"),
        ("effectLevel", "effectLevel"),
        ("outcome", "outcome"),
        ("patentType", "patentType"),
    ):
        value = record[field]
        if value and value not in tag_ids(taxonomy, vocab):
            raise TaxonomyError(f"{location}.{field} 不在分类表中：{value}")
        if curated and field != "authorityKind" and field in {"effectLevel"} and not value:
            raise TaxonomyError(f"{location}.{field} 精选案件不能为空")
    if not isinstance(record["taxonomyPath"], list):
        raise TaxonomyError(f"{location}.taxonomyPath 必须是数组")
    if record["taxonomyPath"] and tuple(record["taxonomyPath"]) not in paths:
        # Incomplete catalog paths are allowed when later nodes are empty.
        rebuilt = path_for(
            record["jurisdiction"],
            record["authorityKind"],
            record["authorityId"],
            record["procedureId"],
            record["documentType"],
        )
        if record["taxonomyPath"] != rebuilt:
            raise TaxonomyError(f"{location}.taxonomyPath 与分类字段不一致")
        if tuple(rebuilt) not in paths and rebuilt:
            # Allow prefix paths that stop before an underivable node.
            prefixes = {path[: len(rebuilt)] for path in paths}
            if tuple(rebuilt) not in prefixes and tuple(rebuilt) not in paths:
                raise TaxonomyError(f"{location}.taxonomyPath 不在主分类树中：{record['taxonomyPath']}")
    if curated:
        for field in ("authorityKind", "authorityId", "procedureId", "documentType"):
            if not record[field]:
                raise TaxonomyError(f"{location}.{field} 精选案件不能为空")
        if len(record["taxonomyPath"]) != 5:
            raise TaxonomyError(f"{location}.taxonomyPath 精选案件应有完整五级路径")


def coverage_stats(records):
    stats = {field: {"filled": 0, "empty": 0} for field in TAXONOMY_FIELDS}
    for record in records:
        for field in TAXONOMY_FIELDS:
            value = record.get(field)
            filled = bool(value) if not isinstance(value, list) else bool(value)
            stats[field]["filled" if filled else "empty"] += 1
    return stats
