#!/usr/bin/env python3
"""Compile citation records into the bundled search resource."""

import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "Content"
OUTPUT = ROOT / "Sources/PatentPractice/Resources/References.json"
REFERENCE_CHECK = "2026-11-19"
REGIONS = {"US": "美国", "EP": "欧洲", "INT": "国际"}

FAMILIES = {
    "usc35": ("35 U.S.C.", "US", "法律",
              "https://uscode.house.gov/us/usc/t35/s{}/"),
    "usc28": ("28 U.S.C.", "US", "法律",
              "https://uscode.house.gov/us/usc/t28/s{}/"),
    "cfr": ("37 C.F.R.", "US", "实施规则",
            "https://www.ecfr.gov/current/title-37/chapter-I/{}"),
    "mpep": ("USPTO MPEP", "US", "审查手册",
             "https://www.uspto.gov/web/offices/pac/mpep/{}.html"),
    "epca": ("欧洲专利公约 · EPC", "EP", "公约",
             "https://www.epo.org/en/legal/epc/2020/a{}.html"),
    "epcr": ("EPC 实施细则", "EP", "实施规则",
             "https://www.epo.org/en/legal/epc/2020/r{}.html"),
    "epgl": ("EPO 审查指南 · 2026", "EP", "审查手册",
             "https://www.epo.org/en/legal/guidelines-epc/2026/{}.html"),
    "rpba": ("EPO 上诉委员会程序规则 · RPBA", "EP", "法院及上诉规则",
             "https://www.epo.org/en/legal/epc/2020/rpba.html"),
    "upca": ("统一专利法院协定 · UPCA", "EP", "公约",
             "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A42013A0620%2801%29"),
    "uprop": ("UPC Rules of Procedure", "EP", "法院及上诉规则",
              "https://www.unifiedpatentcourt.org/en/court/legal-documents"),
    "frcp": ("Federal Rules of Civil Procedure", "US", "法院及上诉规则",
             "https://www.uscourts.gov/forms-rules/current-rules-practice-procedure/federal-rules-civil-procedure"),
    "frap": ("Federal Rules of Appellate Procedure", "US", "法院及上诉规则",
             "https://www.uscourts.gov/forms-rules/current-rules-practice-procedure/federal-rules-appellate-procedure"),
    "cand": ("N.D. California Patent Local Rules", "US", "法院及上诉规则",
             "https://cand.uscourts.gov/sites/default/files/local-rules/Patent_Local_Rules_08-11-2026.pdf"),
    "patg": ("德国专利法 · PatG（官方发布英译）", "EP", "法律",
             "https://www.gesetze-im-internet.de/englisch_patg/"),
    "unipat": ("Regulation (EU) No 1257/2012", "EP", "法律",
               "https://eur-lex.europa.eu/eli/reg/2012/1257/oj/eng"),
}


def records(path):
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if line and not line.startswith("#"):
            yield f"{path.name}:{number}", [value.strip() for value in line.split("|")]


def read_sources():
    sources = {}
    for path in sorted(CONTENT.glob("Sources-*.txt")):
        for location, fields in records(path):
            try:
                identifier, family, locator, target, excerpt, reading = fields[:6]
                if family == "custom":
                    title, region, kind = fields[6:]
                    url = target
                else:
                    if len(fields) != 6:
                        raise ValueError("需要六栏")
                    title, region, kind, template = FAMILIES[family]
                    url = template.format(target)
                region_name = REGIONS[region]
                if identifier in sources or not excerpt or not reading or not url.startswith("https://"):
                    raise ValueError("来源 ID 重复或缺少原文、阅读提示、官方链接")
            except (KeyError, ValueError) as error:
                raise ValueError(f"{location} · {error}") from error
            sources[identifier] = {
                "id": identifier, "title": title, "locator": locator, "url": url,
                "excerpt": excerpt, "reading": reading, "region": region_name, "kind": kind,
            }
    return sources


def main():
    references = list(read_sources().values())
    if not references:
        raise ValueError("没有可用的出处记录")
    data = {"referenceCheck": REFERENCE_CHECK, "references": references}
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"检索资源：{len(references)} 条出处记录")


if __name__ == "__main__":
    try:
        main()
    except ValueError as exception:
        sys.exit(str(exception))
