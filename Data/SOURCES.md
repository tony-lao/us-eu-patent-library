# 官方数据来源目录

本目录列出扩充中美欧专利无效与复审先例库时可核对的公开入口。新增批次前，先从发布机构页面确认案号、决定日、程序状态和原文链接，再写入 `Data/cases/`。中文摘要只作检索辅助，权威文本以官方原文为准。

核对日期：2026-12-29。

## 中国

| 来源 | 用途 | 入口 |
| --- | --- | --- |
| CNIPA《以案说法——专利复审、无效典型案例指引》2026 年修订汇总稿 | 复审无效典型案例与审查标准修订 | [修订说明及汇总稿](https://www.cnipa.gov.cn/art/2026/12/15/art_3759_209729.html) |
| CNIPA 2025 年度专利复审无效典型案例 | 年度十大案件发布通报 | [2025 年度典型案例发布](https://www.cnipa.gov.cn/art/2026/4/28/art_2633_206214.html) |
| CNIPA 复审无效十大案件个案页 | 2025 年度典型案例公开评析与决定书入口 | [案例一](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207021.html) · [案例二](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207020.html) · [案例三](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207019.html) · [案例四](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207018.html) · [案例五](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207017.html) · [案例六](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207016.html) · [案例七](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207015.html) · [案例八](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207014.html) · [案例九](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207013.html) · [案例十](https://www.cnipa.gov.cn/art/2026/7/1/art_2648_207010.html) |
| 中国官方法规与审查指南 | 专利法、实施细则与审查指南 | [专利法（2020年修正）](https://www.cnipa.gov.cn/art/2020/11/23/art_524_171347.html) · [实施细则（2023年修订）](https://www.cnipa.gov.cn/art/2023/12/21/art_98_189197.html) · [审查指南（2023）](https://www.cnipa.gov.cn/art/2023/12/21/art_99_189202.html) |
| 《中美欧日韩五局复审无效程序用户手册》 | 五局复审与授权后程序对照 | [手册发布通报](https://www.cnipa.gov.cn/art/2025/9/30/art_2633_201885.html) |
| 最高人民法院知识产权法庭裁判要旨 | 无效司法审查裁判要点 | [裁判要旨目录](https://ipc.court.gov.cn/zh-cn/news/more-20-32.html) · [（2025）最高法知行终 794 号评析](https://ipc.court.gov.cn/zh-cn/news/view-6187.html) · [判决全文](https://ipc.court.gov.cn/zh-cn/news/view-6014.html) |
| 人民法院案例库 | 入库案例与裁判文书检索 | [使用帮助](https://rmfyalk.court.gov.cn/dist/helper.html) |
| 中国及多国专利审查信息查询 | 复审、无效审查过程文件 | 现行入口：[https://cpquery.cponline.cnipa.gov.cn/](https://cpquery.cponline.cnipa.gov.cn/)。历史入口 `http://cpquery.cnipa.gov.cn/` 已停止作为现行查询系统。 |

## 美国

| 来源 | 用途 | 入口 |
| --- | --- | --- |
| USPTO PTAB Precedential & Informative Decisions | 先例性、指导性决定及撤销指定 | [官方目录](https://www.uspto.gov/patents/ptab/precedential-informative-decisions) |
| USPTO Director Review | 局长复审程序与决定 | [Director Review process](https://www.uspto.gov/patents/ptab/decisions/director-review-process) |
| PTAB Resources、SOP 与备忘录 | 审理实务与程序指引 | [PTAB resources](https://www.uspto.gov/patents/ptab/resources) |
| MPEP | 审查与上诉手册 | [第 1200 章](https://www.uspto.gov/web/offices/pac/mpep/mpep-1200.pdf) · [第 2200 章](https://www.uspto.gov/web/offices/pac/mpep/mpep-2200.pdf) · [第 2600 章](https://www.uspto.gov/web/offices/pac/mpep/mpep-2600.pdf) · [第 2800 章](https://www.uspto.gov/web/offices/pac/mpep/mpep-2800.pdf) |
| USPTO Open Data Portal 与 PTAB API | 公开裁决与案件数据。ODP API v3 需要免费密钥，请求头为 `x-api-key`。本批只预留接口，尚未启用，不调用线上 API，也不写入 ODP 数据。脚本：`Scripts/import_ptab_odp.py`，环境变量：`USPTO_ODP_API_KEY`。手动工作流：`.github/workflows/import-ptab-odp.yml`，当前在发出请求前停止。 | [USPTO Data](https://www.uspto.gov/Data) · [PTAB trials decisions](https://data.uspto.gov/ptab/trials/decisions) · [Search decisions](https://data.uspto.gov/apis/ptab-trials/search-decisions) · [API key](https://data.uspto.gov/apikey) |
| CourtListener Bulk Data | 美国法院裁判批量数据 | [Bulk data](https://www.courtlistener.com/help/api/bulk-data/) |
| Hugging Face PILOT-Bench | 公开研究数据集，仅作对照，不替代官方原文 | [Yehoon/pilot-bench](https://huggingface.co/datasets/Yehoon/pilot-bench) · [Yehoon/ptab_patents](https://huggingface.co/datasets/Yehoon/ptab_patents) |
| USPTO PTLITIG | 地区法院专利诉讼卷宗数据，覆盖 1963–2020 | [Patent Litigation Docket Reports Data](https://www.uspto.gov/ip-policy/economic-research/research-datasets/patent-litigation-docket-reports-data) |

本库首批美国法院与 PTAB 原文链接与仓库既有清单一致，包括 *Amgen Inc. v. Sanofi*、*KSR International Co. v. Teleflex Inc.*、*Phillips v. AWH Corp.*、*Ex parte Frye*、*Alice Corp. v. CLS Bank International*，以及 2026 年指定为先例的 *Tianma Microelectronics Co., Ltd. v. LG Display Co., Ltd.* 与 *PacifiCorp v. Birchtech Corp.*。

## 欧洲与统一专利法院

| 来源 | 用途 | 入口 |
| --- | --- | --- |
| EPO BDDS Product 14.6 | 上诉委员会决定 XML 批量数据 | [Boards of Appeal decisions bulk data](https://www.epo.org/en/searching-for-patents/data/bulk-data-sets/boards-of-appeal-decisions) |
| Zenodo EPO BoA Headnotes & Catchwords | 2026-03 CSV 摘要与关键词 | [Zenodo record 19129523](https://zenodo.org/records/19129523) |
| EPO 上诉委员会 2025 年年度报告 | G 1/24、G 1/23 等扩大委员会决定的官方年度记载 | [Annual report of the BoA 2025](https://link.epo.org/web/case-law-appeals/annual-reports/en-Annual-report-of-the-BoA-2025.pdf) |
| EPO 决定全文 | G 1/24、G 3/14、G 1/23、G 2/21、G 2/24 原文 | [G 1/24 PDF](https://www.epo.org/boards-of-appeal/decisions/pdf/g240001ex1.pdf) · [G 3/14 PDF](https://www.epo.org/boards-of-appeal/decisions/pdf/g140003ex1.pdf) · [G 1/23 PDF](https://www.epo.org/boards-of-appeal/decisions/pdf/g230001ex1.pdf) · [G 2/21 PDF](https://www.epo.org/boards-of-appeal/decisions/pdf/g210002ep1.pdf) · [G 2/24 PDF](https://www.epo.org/boards-of-appeal/decisions/pdf/g240002ex1.pdf) |
| 机器可读目录 | 官方法规指引、开源数据集、PTAB 目录和上诉委员会要旨 | [`catalogs/official_guidance.json`](catalogs/official_guidance.json) · [`catalogs/open_datasets.json`](catalogs/open_datasets.json) · [`catalogs/us_ptab_catalog.json`](catalogs/us_ptab_catalog.json) · [`catalogs/epo_enlarged_board.json`](catalogs/epo_enlarged_board.json) · [`catalogs/epo_boa_catalog.jsonl`](catalogs/epo_boa_catalog.jsonl) |
| UPC Decisions & Orders | 统一专利法院决定与命令 | [UPC decisions and orders](https://www.unifiedpatentcourt.org/en/decisions-and-orders) |
| UPC Litigation Watch · Revocation | 撤销相关公开观察，仅作线索，入库前须回到 UPC 原文 | [Revocation topic](https://www.dhenne-avocats.fr/en/upc-litigation-watch/topic/revocation/) |

## 原始数据发布包

手动工作流 [`.github/workflows/release-raw-data.yml`](../.github/workflows/release-raw-data.yml) 用于准备 `data-YYYY-MM` 发布包。默认 `publish` 为 false，只生成压缩包和校验和。

| 资产 | 内容 | 来源 | 许可或使用条件 | 复现方式 |
| --- | --- | --- | --- | --- |
| `ep_appeal_decisions.csv` | EPO 上诉委员会要旨与关键词 CSV | [Zenodo 19129523](https://zenodo.org/records/19129523) | CC BY 4.0 | 工作流下载；目录由 `Scripts/import_epo_headnotes.py` 生成 |
| `epo-bdds-product-21.json` | BDDS Product 14.6 公开产品元数据 | [BDDS product 21](https://publication-bdds.apps.epo.org/raw-data/products/public/product/21) | EPO raw data terms | `Scripts/import_epo_bdds.py --probe` |
| EPO BDDS XML | 上诉委员会决定全文 XML | 同上，2026 年 9 月交付约 304.1 MB | EPO raw data terms | 取得交付文件后运行 `Scripts/import_epo_bdds.py --zip`。公开文件下载在未认证会话中未成功，因此当前仓库目录仍以 Zenodo 要旨为主 |
| `all_cases_merged.jsonl` | 合并主库 | 本仓库生成 | 摘要为检索辅助，原文权利归原发布机构 | 构建时由 `Scripts/build_case_dataset.py` 生成，不提交；CSV 同样不入库 |
| `cases.csv` / `.jsonl` | 精选案件 | 本仓库生成 | 同上 | 同上 |
| `SHA256SUMS` | 上述资产的 SHA-256 | 工作流生成 | 无 | 打包步骤 |
| PTAB ODP 全量 | 预留，本批不下载 | [ODP PTAB API](https://data.uspto.gov/apis/ptab-trials/search-decisions) | USPTO terms；需要 API key | 接口启用前不要运行 `import_ptab_odp.py --execute` |

CourtListener、PILOT-Bench 和 PTLITIG 仍只列在 `catalogs/open_datasets.json`，不进入合并主库。

## 新增批次时的最低核对项

1. 案号、决定日、作出机构和程序状态与官方页面一致。
2. `officialUrl` 指向发布机构页面或官方 PDF，使用 `https://` 或 `http://`。
3. `topics` 只使用 [`schema/topics.json`](schema/topics.json) 中的 id。
4. `relatedIds` 只引用本库已有案件 id，跨法域对照需双方都能在官方文本中找到对应争点。
5. 运行 `python3 -B Scripts/build_case_dataset.py` 重新生成导出文件，再运行 `--check`。
