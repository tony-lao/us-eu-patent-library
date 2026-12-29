# 美欧专利法规与判例库

一个 macOS 上的专利资料检索与原文阅读工具。用中文议题查找美欧条文、判例和指南，点开结果直接读英文原文。

## 功能清单

- **统一检索。** 支持中文及英文议题、案名、案号、条文号和本地 PDF 正文检索。可按美国、欧洲、国际以及法规、案例、指南筛选。
- **离线阅读与页码定位。** 完整资料集含 34 份 PDF、7,531 页，涵盖 35 U.S.C.、37 CFR、MPEP 选编、EPC、EPO 审查指南和判例汇编，并收录部分 UPC 和 PCT 资料。命中后在右侧打开对应页，匹配到文本时高亮。条目提供来源链接，原件标注发布机构与版本。
- **相关资料。** 部分条文、判例和指南标有「判决引用」或「同主题」链接，可在检索后继续查阅相关材料。例如从 *Phillips v. AWH* 切到 EPO *G 1/24* 或 EPC 第 69 条。
- **PTAB 裁决目录。** 2026 年 11 月 19 日的项目快照整理了 346 条记录，含 53 条撤销指定记录。支持按案名、案号、议题或 Paper No. 查找，按条目提供 USPTO 文件或官方目录链接。独立网页还支持按指定状态筛选、按裁决日期或案名排序。克隆后可直接在浏览器打开 [`Content/PTAB Links/index.html`](Content/PTAB%20Links/index.html)。访问官网链接时需要联网。
- **无效与复审案件。** App 顶部可切换到「无效与复审」，浏览 `Data/` 中的精选案件和合并主库。左侧按法域、机关类别、机关、程序和文书类型展开分类树，并可用效力层级、结果、专利类型等标签筛选。详情页显示中文摘要和官方来源链接。
- **全文阅读。** 34 份法规与指南 PDF，以及官方链接为 PDF 的精选案件，已提取为 [`Data/fulltext/`](Data/fulltext/) 中的文本。扫描页使用 OCR，并标注「OCR识别，以原文为准」。App 的「全文阅读」分区和 [`Web/docs/`](Web/docs/) 都直接读取这些仓库内文件。
- **离线 HTML 阅读。** 在 Windows、macOS 或 Linux 上可直接双击打开 [`Web/index.html`](Web/index.html)。页面内嵌全部合并记录，左侧有案件分类树和单独的「法规与指南」树，并支持标签筛选、关键词、案号、议题搜索和按日期排序。全文页通过相对链接打开，下载整个文件夹后仍可离线阅读。无需服务器，也不依赖外部 CDN。

可以先搜「充分公开」。结果包括 35 U.S.C. § 112(a)、*Amgen v. Sanofi* 和 EPC 第 83 条。点开 *Amgen* 阅读判决原文，再通过「相关资料」返回条文。

## 从源码构建

需要 macOS 14 或以上、Xcode 或 Xcode Command Line Tools，以及 Python 3.8 或以上。在仓库根目录运行以下命令。

```bash
python3 -B Scripts/fetch_originals.py
bash Scripts/build_app.sh
open './美欧专利法规与判例库.app'
```

下载脚本从 [文档清单](Content/Documents.txt) 所列的发布机构获取 PDF。构建脚本校验已下载的原件版本、生成全文索引，并针对当前 Mac 的处理器架构构建。若发布机构更换了文件，先按 [更新指南](法规与判例更新指南.md) 核对版本、页码定位和索引后再构建。

## 维护资料

App 使用 SwiftUI 和 PDFKit。出处、文档版本、原文页码、精选判例和 PTAB 目录分别由纯文本或 JSON 文件维护。添加或更新资料时，请提供发布机构的链接、条文号或案号，以及适用的文件版本。 [法规与判例更新指南](法规与判例更新指南.md)

## 跨平台无效与复审先例数据

仓库另提供一套不依赖 macOS App 的中美欧专利无效与复审先例数据，便于在 Windows、macOS、Linux 和云端协作维护。按法域浏览见 [`Data/INDEX.md`](Data/INDEX.md)。字段定义见 [`Data/schema/case.schema.json`](Data/schema/case.schema.json)，跨法域议题表见 [`Data/schema/topics.json`](Data/schema/topics.json)，官方公开入口见 [`Data/SOURCES.md`](Data/SOURCES.md)。

源记录按法域放在 `Data/cases/cn.json`、`Data/cases/us.json` 和 `Data/cases/eu.json`。官方法规指引、开源数据集和 EPO 扩大委员会要旨目录放在 `Data/catalogs/`。去重结果见 [`Data/DEDUP_REPORT.md`](Data/DEDUP_REPORT.md)。在仓库根目录运行以下命令，可校验记录并生成 CSV 与 JSONL 导出：

```bash
python3 -B Scripts/build_case_dataset.py
python3 -B Scripts/build_case_dataset.py --check
```

`Data/exports/cases.csv` 和 `cases.jsonl` 只导出精选案件。全量去重合并结果在 `Data/exports/all_cases_merged.jsonl`。合并 CSV 不入库，需要时运行 `python3 -B Scripts/build_case_dataset.py --csv` 生成，CSV 使用 UTF-8 BOM，便于 Excel 显示中文。触及 `Data/`、`Scripts/build_case_dataset.py` 或 `Scripts/import_epo_headnotes.py` 的拉取请求和推送会运行云端校验工作流。中文摘要只作检索辅助，案件内容以官方原文为准。

跨平台阅读请打开 [`Web/index.html`](Web/index.html)。更新 `Data/`、文档清单或 PTAB 目录后，在仓库根目录重新生成并校验该页：

```bash
python3 -B Scripts/extract_fulltext.py
python3 -B Scripts/extract_fulltext.py --check
python3 -B Scripts/build_html_reader.py
python3 -B Scripts/build_html_reader.py --check
```

全文提取需要系统中的 `pdftotext`、`pdftoppm` 和 `tesseract`。生成后的文本全部提交在仓库中，克隆或下载 ZIP 后即可阅读，不依赖 GitHub Release。

该 HTML 可直接作为静态首页，但本仓库未启用 GitHub Pages。macOS App 仍按上文脚本构建；构建时会把 `Data/` 中的议题表、精选案件和合并主库一并打包。

原始批量数据不全部放入仓库。维护者可手动运行 [`.github/workflows/release-raw-data.yml`](.github/workflows/release-raw-data.yml)，按 `data-YYYY-MM` 打包 Zenodo CSV、EPO BDDS 产品元数据、校验和以及合并导出。工作流默认只打包；只有把 `publish` 设为 true 时才创建 GitHub Release。各资产的来源、许可和复现脚本见 [`Data/SOURCES.md`](Data/SOURCES.md)。

USPTO PTAB ODP 全量导入接口已预留，但尚未启用。[`Scripts/import_ptab_odp.py`](Scripts/import_ptab_odp.py) 读取环境变量 `USPTO_ODP_API_KEY`，默认不访问线上 API。[`.github/workflows/import-ptab-odp.yml`](.github/workflows/import-ptab-odp.yml) 只能手动触发，当前会在请求发出前停止。本批没有写入任何 ODP 数据。

## 许可

本项目原创源码和文档采用 [MIT 许可证](LICENSE)。第三方公文、裁决、引文及其他来源材料适用其原有权利和使用条件。仓库提供官方来源清单，PDF 由用户从对应发布机构获取。
