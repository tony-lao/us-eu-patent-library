# 中美欧专利无效与复审先例索引

本页由 `Scripts/build_case_dataset.py` 根据 `Data/cases/*.json` 生成，便于在 GitHub 上按法域和议题浏览。权威文本以各条官方链接为准。

- 案件数：64
- 核对日期：2026-12-29
- 机器可读导出：[`exports/cases.csv`](exports/cases.csv)、[`exports/cases.jsonl`](exports/cases.jsonl)
- 字段定义：[`schema/case.schema.json`](schema/case.schema.json)
- 议题表：[`schema/topics.json`](schema/topics.json)
- 分类树：[`schema/taxonomy.json`](schema/taxonomy.json)
- 来源目录：[`SOURCES.md`](SOURCES.md)
- 去重报告：[`DEDUP_REPORT.md`](DEDUP_REPORT.md)

## 去重摘要

- 中国案件：38
- 美国案件：15
- 欧洲专利局案件：6
- 统一专利法院案件：5
- 规范化案号重复：0
- 与 PTAB 目录或 Precedents.json 重叠：13
- EPO 扩大委员会目录决定数：145
- 合并主库记录数：3862
- 合并导出：[`exports/all_cases_merged.jsonl`](exports/all_cases_merged.jsonl)。CSV 不入库，需要时运行 `python3 -B Scripts/build_case_dataset.py --csv`。

## 按法域

### 中国（CN）

| 决定日 | 案号 | 标题 | 程序 | 议题 | 官方来源 |
| --- | --- | --- | --- | --- | --- |
| 2020-12-28 | （2020）最高法知行终279号 | 区别技术特征应结合发明构思整体认定 | 发明专利权无效行政纠纷二审 | 创造性/非显而易见性 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-1255.html) |
| 2021-02-10 | 第48183号无效宣告请求审查决定；专利号 ZL01820481.3 | “新颖的磺酰胺类化合物及其作为内皮素受体拮抗剂的应用”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 充分公开、创造性/非显而易见性、现有技术公开性 | [原文](https://www.cnipa.gov.cn/art/2022/5/27/art_2648_175770.html) |
| 2022-02-25 | 第54441号无效宣告请求审查决定；专利号 ZL200880008630.6 | “用于提供有效不连续通信的方法和设备”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 现有技术公开性 | [原文](https://www.cnipa.gov.cn/art/2023/7/25/art_2648_186539.html) |
| 2022-05-28 | 第56283号无效宣告请求审查决定；专利号 ZL200780048958.6 | “用于高速下行链路分组接入的附加调制信息信令”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 现有技术公开性 | [原文](https://www.cnipa.gov.cn/art/2024/8/13/art_2648_194167.html) |
| 2022-11-15 | （2022）最高法知行终370号 | 专利创造性审查中改进动机的判断 | 发明专利权无效行政纠纷二审 | 创造性/非显而易见性 | [原文](https://ipc.court.gov.cn/upload/file/2026/10/12/11/07/20261012110712_95755.pdf) |
| 2022-12-15 | （2021）最高法知行终994号 | 用参数表征的已知化学产品创造性的判断 | 发明专利权无效行政纠纷二审 | 创造性/非显而易见性、权利要求解释 | [原文](https://ipc.court.gov.cn/upload/file/2026/04/22/09/05/20260422090506_70292.pdf) |
| 2023-05-06 | 第560904号无效宣告请求审查决定；专利号 ZL200680046261.0 | “聚(亚芳基醚)共聚物”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 创造性/非显而易见性、权利要求解释 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193637.html) |
| 2023-08-28 | 第563521号无效宣告请求审查决定；专利号 ZL201920768950.7 | “一种复合装饰板”实用新型专利权无效宣告请求案 | 实用新型专利权无效宣告 | 现有技术公开性 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193636.html) |
| 2023-09-27 | 第563221号无效宣告请求审查决定；专利号 ZL200610072849.5 | “一种安全锂离子电池单元及安全锂离子电池组”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 充分公开 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193625.html) |
| 2023-10-16 | 第563732号无效宣告请求审查决定；专利号 ZL201380070567.X | “用于序列操纵的系统、方法和优化的指导组合物的工程化”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 现有技术公开性 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193631.html) |
| 2023-11-17 | 第563861号无效宣告请求审查决定；专利号 ZL201930327108.5 | “运动鞋”外观设计专利权无效宣告请求案 | 外观设计专利权无效宣告 | 外观设计明显区别 | [原文](https://www.cnipa.gov.cn/art/2024/8/13/art_2648_194169.html) |
| 2023-12-11 | （2021）最高法知行终1226号 | 区别技术特征与其他技术特征的协调配合关系对改进动机判断的影响 | 实用新型专利权无效行政纠纷二审 | 创造性/非显而易见性 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-3943.html) |
| 2023-12-20 | 第564483号无效宣告请求审查决定；专利号 ZL201410448504.X | “聚氨酯抛光垫”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 创造性/非显而易见性、权利要求解释 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193627.html) |
| 2024-01-26 | 第565224号无效宣告请求审查决定；专利号 ZL201611014962.8；案件编号 4W116431 | “偏移解码装置、偏移编码装置、图像滤波装置”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 权利要求解释、创造性/非显而易见性 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207016.html) |
| 2024-02-27 | 第566877号无效宣告请求审查决定；专利号 ZL201210137097.1；案件编号 4W116433 | “载波聚合反馈方法、装置及系统”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 创造性/非显而易见性 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200008.html) |
| 2024-03-27 | （2022）最高法知行终367号 | 创造性评价中结合启示的判断标准 | 发明专利权无效行政纠纷二审 | 创造性/非显而易见性 | [原文](https://ipc.court.gov.cn/upload/file/2026/09/23/16/17/20260923161736_72595.pdf) |
| 2024-04-01 | 第567442号无效宣告请求审查决定；专利号 ZL202230164195.9；案件编号 6W126786 | “玩具（泡泡战车）”外观设计专利权无效宣告请求案 | 外观设计专利权无效宣告 | 外观设计明显区别 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200006.html) |
| 2024-04-30 | 第566944号无效宣告请求审查决定；专利号 ZL201410571813.6；案件编号 4W116583 | “机电式后拨链器”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 创造性/非显而易见性 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200009.html) |
| 2024-05-06 | 第568592号无效宣告请求审查决定；专利号 ZL201280055598.3；案件编号 4W117583 | “用于操纵用户界面元件的装置、方法和计算机可读存储介质”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 权利要求解释 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200010.html) |
| 2024-07-03 | 第568709号无效宣告请求审查决定；专利号 ZL200980104713.X；案件编号 4W117065 | “地加瑞克在制备治疗转移期前列腺癌的药物中的应用”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 权利要求解释、创造性/非显而易见性 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200011.html) |
| 2024-07-22 | 第580897号无效宣告请求审查决定；专利号 ZL201930691222.6；案件编号 6W128254 | “瓶子”外观设计专利权无效宣告请求案 | 外观设计专利权无效宣告 | 外观设计明显区别 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207017.html) |
| 2024-07-23 | 第1694596号复审请求审查决定；申请号 201810734681.2；案件编号 1F397311 | “用于处理图像的方法和装置”发明专利申请复审请求案 | 发明专利申请复审 | 创造性/非显而易见性、单方复审上诉程序 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200004.html) |
| 2024-08-30 | 第580173号无效宣告请求审查决定；专利号 ZL200880102903.3；案件编号 4W117594 | “磷酸芦可替尼”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 充分公开、创造性/非显而易见性 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200012.html) |
| 2024-10-31 | 第581990号无效宣告请求审查决定；专利号 ZL201580047368.6；案件编号 4W117821 | “呋喹替尼晶型”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 补交实验数据、创造性/非显而易见性 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200007.html) |
| 2024-11-29 | （2022）最高法知行终557号 | 电商平台产品页面能否构成现有设计的认定 | 外观设计专利权无效行政纠纷二审 | 现有技术公开性、外观设计明显区别 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-6070.html) |
| 2024-12-24 | （2023）最高法知行终801号 | 创造性评价中对位置限定和功能适配关系的整体考虑 | 发明专利权无效行政纠纷二审 | 创造性/非显而易见性 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-5731.html) |
| 2025-01-23 | 第581571号无效宣告请求审查决定；专利号 ZL201610090398.1；案件编号 4W117759 | “光学成像系统”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 现有技术公开性 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207013.html) |
| 2025-03-17 | 第1927206号复审请求审查决定；申请号 202010182089.3；案件编号 1F490428 | “一种钨锆合金的金相制备方法”发明专利申请复审请求案 | 发明专利申请复审 | 创造性/非显而易见性、单方复审上诉程序 | [原文](https://www.cnipa.gov.cn/art/2026/7/1/art_2648_207010.html) |
| 2025-03-27 | 第1942962号复审请求审查决定；申请号 202211416516.5；案件编号 1F598613 | “一种制备异源三倍体扇贝的方法”发明专利申请复审请求案 | 发明专利申请复审 | 创造性/非显而易见性、单方复审上诉程序 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207021.html) |
| 2025-04-26 | 第584244号无效宣告请求审查决定；专利号 ZL202410022841.6；案件编号 4W118569 | “基于音频生成动态图像的方法、装置、设备及存储介质”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 创造性/非显而易见性 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207015.html) |
| 2025-06-10 | 第581892号无效宣告请求审查决定；专利号 ZL200680045883.1；案件编号 4W118141 | “C-MET/HGFR抑制剂的多晶型物”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 补交实验数据、创造性/非显而易见性、充分公开 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207018.html) |
| 2025-07-25 | 第588094号无效宣告请求审查决定；专利号 ZL200980100527.9；案件编号 4W119517 | “一种药物组合物及其在制备治疗脑血管病药物中的应用”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 充分公开、创造性/非显而易见性、补交实验数据 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207020.html) |
| 2025-09-15 | 第588818号无效宣告请求审查决定；专利号 ZL200880018024.2；案件编号 4W118971 | “核苷氨基磷酸酯前药”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 权利要求解释、创造性/非显而易见性、现有技术公开性 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207019.html) |
| 2025-12-02 | 第4W120605号无效宣告案件结案通知书；专利号 ZL201410409378.7 | “无线网络调整方法及装置”发明专利权无效宣告请求案 | 发明专利权无效宣告 | 诚实信用 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207014.html) |
| 2025-12-08 | （2025）最高法知行终794号 | 作为专利权无效宣告理由的“违反诚信原则”之理解 | 实用新型专利权无效行政纠纷二审 | 诚实信用 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-6187.html) |
| 2025-12-19 | （2024）最高法知行终513号 | 创造性判断中多个组分含量能否作为一个技术特征整体考量 | 发明专利权无效行政纠纷二审 | 创造性/非显而易见性、权利要求解释 | [原文](https://ipc.court.gov.cn/upload/file/2026/10/20/14/34/20261020143459_80926.pdf) |
| 2026-02-24 | （2025）最高法知行终959号 | 不宜仅凭原理相同即简单推定专利技术方案显而易见 | 发明专利权无效行政纠纷二审 | 创造性/非显而易见性 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-5492.html) |
| 2026-05-29 | （2025）最高法知行终177号 | 实用新型专利创造性评价中尤应注意克服“后见之明” | 实用新型专利权无效行政纠纷二审 | 创造性/非显而易见性 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-5930.html) |

### 美国（US）

| 决定日 | 案号 | 标题 | 程序 | 议题 | 官方来源 |
| --- | --- | --- | --- | --- | --- |
| 2005-07-12 | Nos. 03-1269, 03-1286; 415 F.3d 1303 (Fed. Cir. 2005) (en banc) | 菲利普斯诉AWH公司案 | En banc claim construction appeal | 权利要求解释 | [原文](https://www.cafc.uscourts.gov/opinions-orders/03-1269.pdf) |
| 2007-04-30 | No. 04-1350; 550 U.S. 398 (2007) | KSR国际公司诉泰利福公司案 | Patent infringement appeal · obviousness | 创造性/非显而易见性 | [原文](https://www.govinfo.gov/content/pkg/USREPORTS-550/pdf/USREPORTS-550-398.pdf) |
| 2010-02-26 | Appeal 2009-006013 | Frye单方上诉案 | Ex parte appeal | 单方复审上诉程序、创造性/非显而易见性 | [原文](https://www.uspto.gov/sites/default/files/ip/boards/bpai/decisions/prec/fd09006013.pdf) |
| 2014-06-19 | No. 13-298; 573 U.S. 208 (2014) | 爱丽丝公司诉CLS银行国际案 | Patent infringement appeal · subject-matter eligibility | 可专利客体 | [原文](https://www.govinfo.gov/content/pkg/USREPORTS-573/pdf/USREPORTS-573-208.pdf) |
| 2018-04-24 | No. 16-969; 584 U.S. 357 (2018) | SAS研究所诉Iancu案 | Inter partes review appeal | 裁量性驳回立案 | [原文](https://www.govinfo.gov/content/pkg/USREPORTS-584/pdf/USREPORTS-584-357.pdf) |
| 2021-06-21 | No. 19-1434; 594 U.S. 1 (2021) | 美国诉Arthrex案 | Inter partes review appeal · Appointments Clause | 裁量性驳回立案 | [原文](https://www.supremecourt.gov/opinions/20pdf/19-1434_new_j4el.pdf) |
| 2023-05-18 | No. 21-757; 598 U.S. 594 (2023) | 安进公司诉赛诺菲公司案 | Patent infringement appeal · enablement | 充分公开 | [原文](https://www.supremecourt.gov/opinions/22pdf/21-757_k5g1.pdf) |
| 2024-05-21 | No. 21-2348; IPR2020-00534 | LKQ诉通用汽车全球技术运营案 | En banc appeal from PTAB inter partes review | 创造性/非显而易见性、外观设计明显区别 | [原文](https://www.cafc.uscourts.gov/opinions-orders/21-2348.OPINION.5-21-2024_2321050.pdf) |
| 2025-06-25 | IPR2025-00324, IPR2025-00325, Paper 11 | Realtek诉ParkerVision案 | Inter partes review · discretionary institution | 裁量性驳回立案、请求人资格与实际利益方 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2025_00324_paper_11.pdf) |
| 2025-07-11 | IPR2025-00454, Paper 11 | LifeVac诉DCSTAR案 | Inter partes review · discretionary institution | 裁量性驳回立案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2025_00454_paper_11.pdf) |
| 2025-07-16 | PGR2025-00025, Paper 10 | Multi-Color诉Brook & Whittle案 | Post-grant review · discretionary institution | 裁量性驳回立案 | [原文](https://www.uspto.gov/sites/default/files/documents/PGR2025_00025_paper_10.pdf) |
| 2026-01-12 | IPR2025-00687, IPR2025-00688, IPR2025-00717, IPR2025-00718, Paper 40 | PacifiCorp诉Birchtech案 | Inter partes review · Director Review | 裁量性驳回立案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2025_00687_paper40.pdf) |
| 2026-03-18 | IPR2025-01579, Paper 12 | 天马微电子诉乐金显示案 | Inter partes review · Director Review | 请求人资格与实际利益方、裁量性驳回立案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2025-01579Paper12.pdf) |
| 2026-05-14 | IPR2026-00097, Paper 17 | Magnolia Medical诉Kurin案 | Inter partes review · Director Review | 裁量性驳回立案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2026-00097_Director_Discretionary_Decision.pdf) |
| 2026-06-22 | IPR2025-01072, IPR2025-01073, IPR2025-01078, Paper 30 | Light & Wonder诉Evolution Malta案 | Inter partes review · Director Review | 裁量性驳回立案 | [原文](https://www.uspto.gov/sites/default/files/documents/ipr2025-01072-dr-paper_30.pdf) |

### 欧洲专利局（EU）

| 决定日 | 案号 | 标题 | 程序 | 议题 | 官方来源 |
| --- | --- | --- | --- | --- | --- |
| 2015-03-24 | G 3/14 | 异议程序中修改后权利要求的清楚性审查案 | Referral under Article 112 EPC | 异议与无效程序修改限制 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g140003ex1.pdf) |
| 2023-03-23 | G 2/21 | 创造性判断中技术效果与后补证据案 | Referral under Article 112 EPC | 补交实验数据、创造性/非显而易见性 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g210002ep1.pdf) |
| 2025-06-18 | G 1/24 | “加热气溶胶”权利要求解释案 | Referral under Article 112 EPC | 权利要求解释 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g240001ex1.pdf) |
| 2025-07-02 | G 1/23 | “太阳能电池”现有技术公开性案 | Referral under Article 112 EPC | 现有技术公开性 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g230001ex1.pdf) |
| 2025-09-25 | G 2/24 | “皮肤清洁剂”异议上诉介入案 | Referral under Article 112 EPC | 异议与无效程序修改限制 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g240002ex1.pdf) |
| 2026-09-03 | G 1/25 | “水培”权利要求修改后说明书适应性案 | Referral under Article 112 EPC | 异议与无效程序修改限制、权利要求解释 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g250001ex1.pdf) |

### 统一专利法院（UPC）

| 决定日 | 案号 | 标题 | 程序 | 议题 | 官方来源 |
| --- | --- | --- | --- | --- | --- |
| 2024-08-27 | UPC_CFI_201/2024; ORD_47657/2024 | 先正达诉Sumi Agro临时措施案 | Application for provisional measures | 临时措施中的有效性审查、权利要求解释 | [原文](https://www.unified-patent-court.org/sites/default/files/files/api_order/D2C8356021A081BF59CD6DA6D87C4C61_en.pdf) |
| 2026-01-07 | UPC_CFI_433/2024 | 微软诉Suinno撤销反诉案 | Counterclaim for revocation | 异议与无效程序修改限制、充分公开 | [原文](https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/CD%20Paris%20433-2024%20-%20Counterclaim%20for%20Rev%20-%2007.01.2026.pdf) |
| 2026-05-04 | UPC_CFI_552/2025 | 吉利德诉中国人民解放军军事科学院撤销案 | Revocation action | 创造性/非显而易见性、充分公开 | [原文](https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/GDPR_checked_552_2025_final%20decision.pdf) |
| 2026-11-06 | UPC_CFI_319/2024; UPC_CFI_728/2024 | 爱立信诉华硕撤销反诉案 | Infringement action and counterclaim for revocation | 异议与无效程序修改限制、权利要求解释、现有技术公开性 | [原文](https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/32d531a9-a503-4e18-b439-6927b421041a.pdf) |
| 2026-11-10 | UPC_CFI_1509/2025; UPC_CFI_1511/2025 | 葛兰素史克诉辉瑞、BioNTech撤销反诉案 | Counterclaim for revocation | 权利要求解释、充分公开、现有技术公开性 | [原文](https://www.unifiedpatentcourt.org/en/node/184697) |

## 按跨法域议题

### 充分公开 · Sufficiency of disclosure / enablement

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| CN | 2021-02-10 | “新颖的磺酰胺类化合物及其作为内皮素受体拮抗剂的应用”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2022/5/27/art_2648_175770.html) |
| CN | 2023-09-27 | “一种安全锂离子电池单元及安全锂离子电池组”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193625.html) |
| CN | 2024-08-30 | “磷酸芦可替尼”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200012.html) |
| CN | 2025-06-10 | “C-MET/HGFR抑制剂的多晶型物”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207018.html) |
| CN | 2025-07-25 | “一种药物组合物及其在制备治疗脑血管病药物中的应用”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207020.html) |
| US | 2023-05-18 | 安进公司诉赛诺菲公司案 | [原文](https://www.supremecourt.gov/opinions/22pdf/21-757_k5g1.pdf) |
| UPC | 2026-01-07 | 微软诉Suinno撤销反诉案 | [原文](https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/CD%20Paris%20433-2024%20-%20Counterclaim%20for%20Rev%20-%2007.01.2026.pdf) |
| UPC | 2026-05-04 | 吉利德诉中国人民解放军军事科学院撤销案 | [原文](https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/GDPR_checked_552_2025_final%20decision.pdf) |
| UPC | 2026-11-10 | 葛兰素史克诉辉瑞、BioNTech撤销反诉案 | [原文](https://www.unifiedpatentcourt.org/en/node/184697) |

### 创造性/非显而易见性 · Inventive step / obviousness

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| CN | 2020-12-28 | 区别技术特征应结合发明构思整体认定 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-1255.html) |
| CN | 2021-02-10 | “新颖的磺酰胺类化合物及其作为内皮素受体拮抗剂的应用”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2022/5/27/art_2648_175770.html) |
| CN | 2022-11-15 | 专利创造性审查中改进动机的判断 | [原文](https://ipc.court.gov.cn/upload/file/2026/10/12/11/07/20261012110712_95755.pdf) |
| CN | 2022-12-15 | 用参数表征的已知化学产品创造性的判断 | [原文](https://ipc.court.gov.cn/upload/file/2026/04/22/09/05/20260422090506_70292.pdf) |
| CN | 2023-05-06 | “聚(亚芳基醚)共聚物”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193637.html) |
| CN | 2023-12-11 | 区别技术特征与其他技术特征的协调配合关系对改进动机判断的影响 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-3943.html) |
| CN | 2023-12-20 | “聚氨酯抛光垫”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193627.html) |
| CN | 2024-01-26 | “偏移解码装置、偏移编码装置、图像滤波装置”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207016.html) |
| CN | 2024-02-27 | “载波聚合反馈方法、装置及系统”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200008.html) |
| CN | 2024-03-27 | 创造性评价中结合启示的判断标准 | [原文](https://ipc.court.gov.cn/upload/file/2026/09/23/16/17/20260923161736_72595.pdf) |
| CN | 2024-04-30 | “机电式后拨链器”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200009.html) |
| CN | 2024-07-03 | “地加瑞克在制备治疗转移期前列腺癌的药物中的应用”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200011.html) |
| CN | 2024-07-23 | “用于处理图像的方法和装置”发明专利申请复审请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200004.html) |
| CN | 2024-08-30 | “磷酸芦可替尼”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200012.html) |
| CN | 2024-10-31 | “呋喹替尼晶型”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200007.html) |
| CN | 2024-12-24 | 创造性评价中对位置限定和功能适配关系的整体考虑 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-5731.html) |
| CN | 2025-03-17 | “一种钨锆合金的金相制备方法”发明专利申请复审请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/1/art_2648_207010.html) |
| CN | 2025-03-27 | “一种制备异源三倍体扇贝的方法”发明专利申请复审请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207021.html) |
| CN | 2025-04-26 | “基于音频生成动态图像的方法、装置、设备及存储介质”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207015.html) |
| CN | 2025-06-10 | “C-MET/HGFR抑制剂的多晶型物”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207018.html) |
| CN | 2025-07-25 | “一种药物组合物及其在制备治疗脑血管病药物中的应用”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207020.html) |
| CN | 2025-09-15 | “核苷氨基磷酸酯前药”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207019.html) |
| CN | 2025-12-19 | 创造性判断中多个组分含量能否作为一个技术特征整体考量 | [原文](https://ipc.court.gov.cn/upload/file/2026/10/20/14/34/20261020143459_80926.pdf) |
| CN | 2026-02-24 | 不宜仅凭原理相同即简单推定专利技术方案显而易见 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-5492.html) |
| CN | 2026-05-29 | 实用新型专利创造性评价中尤应注意克服“后见之明” | [原文](https://ipc.court.gov.cn/zh-cn/news/view-5930.html) |
| US | 2007-04-30 | KSR国际公司诉泰利福公司案 | [原文](https://www.govinfo.gov/content/pkg/USREPORTS-550/pdf/USREPORTS-550-398.pdf) |
| US | 2010-02-26 | Frye单方上诉案 | [原文](https://www.uspto.gov/sites/default/files/ip/boards/bpai/decisions/prec/fd09006013.pdf) |
| US | 2024-05-21 | LKQ诉通用汽车全球技术运营案 | [原文](https://www.cafc.uscourts.gov/opinions-orders/21-2348.OPINION.5-21-2024_2321050.pdf) |
| EU | 2023-03-23 | 创造性判断中技术效果与后补证据案 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g210002ep1.pdf) |
| UPC | 2026-05-04 | 吉利德诉中国人民解放军军事科学院撤销案 | [原文](https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/GDPR_checked_552_2025_final%20decision.pdf) |

### 权利要求解释 · Claim construction / claim interpretation

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| CN | 2022-12-15 | 用参数表征的已知化学产品创造性的判断 | [原文](https://ipc.court.gov.cn/upload/file/2026/04/22/09/05/20260422090506_70292.pdf) |
| CN | 2023-05-06 | “聚(亚芳基醚)共聚物”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193637.html) |
| CN | 2023-12-20 | “聚氨酯抛光垫”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193627.html) |
| CN | 2024-01-26 | “偏移解码装置、偏移编码装置、图像滤波装置”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207016.html) |
| CN | 2024-05-06 | “用于操纵用户界面元件的装置、方法和计算机可读存储介质”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200010.html) |
| CN | 2024-07-03 | “地加瑞克在制备治疗转移期前列腺癌的药物中的应用”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200011.html) |
| CN | 2025-09-15 | “核苷氨基磷酸酯前药”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207019.html) |
| CN | 2025-12-19 | 创造性判断中多个组分含量能否作为一个技术特征整体考量 | [原文](https://ipc.court.gov.cn/upload/file/2026/10/20/14/34/20261020143459_80926.pdf) |
| US | 2005-07-12 | 菲利普斯诉AWH公司案 | [原文](https://www.cafc.uscourts.gov/opinions-orders/03-1269.pdf) |
| EU | 2025-06-18 | “加热气溶胶”权利要求解释案 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g240001ex1.pdf) |
| EU | 2026-09-03 | “水培”权利要求修改后说明书适应性案 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g250001ex1.pdf) |
| UPC | 2024-08-27 | 先正达诉Sumi Agro临时措施案 | [原文](https://www.unified-patent-court.org/sites/default/files/files/api_order/D2C8356021A081BF59CD6DA6D87C4C61_en.pdf) |
| UPC | 2026-11-06 | 爱立信诉华硕撤销反诉案 | [原文](https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/32d531a9-a503-4e18-b439-6927b421041a.pdf) |
| UPC | 2026-11-10 | 葛兰素史克诉辉瑞、BioNTech撤销反诉案 | [原文](https://www.unifiedpatentcourt.org/en/node/184697) |

### 补交实验数据 · Post-filing experimental data

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| CN | 2024-10-31 | “呋喹替尼晶型”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200007.html) |
| CN | 2025-06-10 | “C-MET/HGFR抑制剂的多晶型物”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207018.html) |
| CN | 2025-07-25 | “一种药物组合物及其在制备治疗脑血管病药物中的应用”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207020.html) |
| EU | 2023-03-23 | 创造性判断中技术效果与后补证据案 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g210002ep1.pdf) |

### 诚实信用 · Good faith / honesty and credit

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| CN | 2025-12-02 | “无线网络调整方法及装置”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207014.html) |
| CN | 2025-12-08 | 作为专利权无效宣告理由的“违反诚信原则”之理解 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-6187.html) |

### 裁量性驳回立案 · Discretionary denial of institution

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| US | 2018-04-24 | SAS研究所诉Iancu案 | [原文](https://www.govinfo.gov/content/pkg/USREPORTS-584/pdf/USREPORTS-584-357.pdf) |
| US | 2021-06-21 | 美国诉Arthrex案 | [原文](https://www.supremecourt.gov/opinions/20pdf/19-1434_new_j4el.pdf) |
| US | 2025-06-25 | Realtek诉ParkerVision案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2025_00324_paper_11.pdf) |
| US | 2025-07-11 | LifeVac诉DCSTAR案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2025_00454_paper_11.pdf) |
| US | 2025-07-16 | Multi-Color诉Brook & Whittle案 | [原文](https://www.uspto.gov/sites/default/files/documents/PGR2025_00025_paper_10.pdf) |
| US | 2026-01-12 | PacifiCorp诉Birchtech案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2025_00687_paper40.pdf) |
| US | 2026-03-18 | 天马微电子诉乐金显示案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2025-01579Paper12.pdf) |
| US | 2026-05-14 | Magnolia Medical诉Kurin案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2026-00097_Director_Discretionary_Decision.pdf) |
| US | 2026-06-22 | Light & Wonder诉Evolution Malta案 | [原文](https://www.uspto.gov/sites/default/files/documents/ipr2025-01072-dr-paper_30.pdf) |

### 可专利客体 · Patent-eligible / patentable subject matter

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| US | 2014-06-19 | 爱丽丝公司诉CLS银行国际案 | [原文](https://www.govinfo.gov/content/pkg/USREPORTS-573/pdf/USREPORTS-573-208.pdf) |

### 现有技术公开性 · Availability to the public / prior art status

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| CN | 2021-02-10 | “新颖的磺酰胺类化合物及其作为内皮素受体拮抗剂的应用”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2022/5/27/art_2648_175770.html) |
| CN | 2022-02-25 | “用于提供有效不连续通信的方法和设备”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2023/7/25/art_2648_186539.html) |
| CN | 2022-05-28 | “用于高速下行链路分组接入的附加调制信息信令”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2024/8/13/art_2648_194167.html) |
| CN | 2023-08-28 | “一种复合装饰板”实用新型专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193636.html) |
| CN | 2023-10-16 | “用于序列操纵的系统、方法和优化的指导组合物的工程化”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2024/7/8/art_2648_193631.html) |
| CN | 2024-11-29 | 电商平台产品页面能否构成现有设计的认定 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-6070.html) |
| CN | 2025-01-23 | “光学成像系统”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207013.html) |
| CN | 2025-09-15 | “核苷氨基磷酸酯前药”发明专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207019.html) |
| EU | 2025-07-02 | “太阳能电池”现有技术公开性案 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g230001ex1.pdf) |
| UPC | 2026-11-06 | 爱立信诉华硕撤销反诉案 | [原文](https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/32d531a9-a503-4e18-b439-6927b421041a.pdf) |
| UPC | 2026-11-10 | 葛兰素史克诉辉瑞、BioNTech撤销反诉案 | [原文](https://www.unifiedpatentcourt.org/en/node/184697) |

### 单方复审上诉程序 · Ex parte reexamination and appeal procedure

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| CN | 2024-07-23 | “用于处理图像的方法和装置”发明专利申请复审请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200004.html) |
| CN | 2025-03-17 | “一种钨锆合金的金相制备方法”发明专利申请复审请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/1/art_2648_207010.html) |
| CN | 2025-03-27 | “一种制备异源三倍体扇贝的方法”发明专利申请复审请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207021.html) |
| US | 2010-02-26 | Frye单方上诉案 | [原文](https://www.uspto.gov/sites/default/files/ip/boards/bpai/decisions/prec/fd09006013.pdf) |

### 异议与无效程序修改限制 · Amendment limits in opposition and invalidation

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| EU | 2015-03-24 | 异议程序中修改后权利要求的清楚性审查案 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g140003ex1.pdf) |
| EU | 2025-09-25 | “皮肤清洁剂”异议上诉介入案 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g240002ex1.pdf) |
| EU | 2026-09-03 | “水培”权利要求修改后说明书适应性案 | [原文](https://www.epo.org/boards-of-appeal/decisions/pdf/g250001ex1.pdf) |
| UPC | 2026-01-07 | 微软诉Suinno撤销反诉案 | [原文](https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/CD%20Paris%20433-2024%20-%20Counterclaim%20for%20Rev%20-%2007.01.2026.pdf) |
| UPC | 2026-11-06 | 爱立信诉华硕撤销反诉案 | [原文](https://www.unifiedpatentcourt.org/sites/default/files/files/api_order/32d531a9-a503-4e18-b439-6927b421041a.pdf) |

### 请求人资格与实际利益方 · Petitioner eligibility and real parties in interest

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| US | 2025-06-25 | Realtek诉ParkerVision案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2025_00324_paper_11.pdf) |
| US | 2026-03-18 | 天马微电子诉乐金显示案 | [原文](https://www.uspto.gov/sites/default/files/documents/IPR2025-01579Paper12.pdf) |

### 外观设计明显区别 · Design distinctiveness

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| CN | 2023-11-17 | “运动鞋”外观设计专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2024/8/13/art_2648_194169.html) |
| CN | 2024-04-01 | “玩具（泡泡战车）”外观设计专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2025/6/6/art_2648_200006.html) |
| CN | 2024-07-22 | “瓶子”外观设计专利权无效宣告请求案 | [原文](https://www.cnipa.gov.cn/art/2026/7/2/art_2648_207017.html) |
| CN | 2024-11-29 | 电商平台产品页面能否构成现有设计的认定 | [原文](https://ipc.court.gov.cn/zh-cn/news/view-6070.html) |
| US | 2024-05-21 | LKQ诉通用汽车全球技术运营案 | [原文](https://www.cafc.uscourts.gov/opinions-orders/21-2348.OPINION.5-21-2024_2321050.pdf) |

### 临时措施中的有效性审查 · Validity assessment in provisional measures

| 法域 | 决定日 | 标题 | 官方来源 |
| --- | --- | --- | --- |
| UPC | 2024-08-27 | 先正达诉Sumi Agro临时措施案 | [原文](https://www.unified-patent-court.org/sites/default/files/files/api_order/D2C8356021A081BF59CD6DA6D87C4C61_en.pdf) |

## 交叉对照

| 案件 | 对照案件 | 说明 |
| --- | --- | --- |
| “新颖的磺酰胺类化合物及其作为内皮素受体拮抗剂的应用”发明专利权无效宣告请求案（CN） | “核苷氨基磷酸酯前药”发明专利权无效宣告请求案（CN） | 同法域相关 |
| “新颖的磺酰胺类化合物及其作为内皮素受体拮抗剂的应用”发明专利权无效宣告请求案（CN） | 安进公司诉赛诺菲公司案（US） | 跨法域对照 |
| “用于提供有效不连续通信的方法和设备”发明专利权无效宣告请求案（CN） | “用于高速下行链路分组接入的附加调制信息信令”发明专利权无效宣告请求案（CN） | 同法域相关 |
| “用于提供有效不连续通信的方法和设备”发明专利权无效宣告请求案（CN） | “用于序列操纵的系统、方法和优化的指导组合物的工程化”发明专利权无效宣告请求案（CN） | 同法域相关 |
| 专利创造性审查中改进动机的判断（CN） | 区别技术特征与其他技术特征的协调配合关系对改进动机判断的影响（CN） | 同法域相关 |
| 专利创造性审查中改进动机的判断（CN） | KSR国际公司诉泰利福公司案（US） | 跨法域对照 |
| 用参数表征的已知化学产品创造性的判断（CN） | “聚(亚芳基醚)共聚物”发明专利权无效宣告请求案（CN） | 同法域相关 |
| “聚(亚芳基醚)共聚物”发明专利权无效宣告请求案（CN） | “聚氨酯抛光垫”发明专利权无效宣告请求案（CN） | 同法域相关 |
| “一种安全锂离子电池单元及安全锂离子电池组”发明专利权无效宣告请求案（CN） | “光学成像系统”发明专利权无效宣告请求案（CN） | 同法域相关 |
| “一种安全锂离子电池单元及安全锂离子电池组”发明专利权无效宣告请求案（CN） | 创造性判断中技术效果与后补证据案（EU） | 跨法域对照 |
| “聚氨酯抛光垫”发明专利权无效宣告请求案（CN） | 创造性判断中多个组分含量能否作为一个技术特征整体考量（CN） | 同法域相关 |
| “聚氨酯抛光垫”发明专利权无效宣告请求案（CN） | KSR国际公司诉泰利福公司案（US） | 跨法域对照 |
| “偏移解码装置、偏移编码装置、图像滤波装置”发明专利权无效宣告请求案（CN） | “加热气溶胶”权利要求解释案（EU） | 跨法域对照 |
| 创造性评价中结合启示的判断标准（CN） | 区别技术特征应结合发明构思整体认定（CN） | 同法域相关 |
| 创造性评价中结合启示的判断标准（CN） | KSR国际公司诉泰利福公司案（US） | 跨法域对照 |
| 电商平台产品页面能否构成现有设计的认定（CN） | “瓶子”外观设计专利权无效宣告请求案（CN） | 同法域相关 |
| “一种钨锆合金的金相制备方法”发明专利申请复审请求案（CN） | KSR国际公司诉泰利福公司案（US） | 跨法域对照 |
| “一种钨锆合金的金相制备方法”发明专利申请复审请求案（CN） | Frye单方上诉案（US） | 跨法域对照 |
| “一种制备异源三倍体扇贝的方法”发明专利申请复审请求案（CN） | “一种钨锆合金的金相制备方法”发明专利申请复审请求案（CN） | 同法域相关 |
| “基于音频生成动态图像的方法、装置、设备及存储介质”发明专利权无效宣告请求案（CN） | “一种钨锆合金的金相制备方法”发明专利申请复审请求案（CN） | 同法域相关 |
| “C-MET/HGFR抑制剂的多晶型物”发明专利权无效宣告请求案（CN） | 安进公司诉赛诺菲公司案（US） | 跨法域对照 |
| “C-MET/HGFR抑制剂的多晶型物”发明专利权无效宣告请求案（CN） | 创造性判断中技术效果与后补证据案（EU） | 跨法域对照 |
| “一种药物组合物及其在制备治疗脑血管病药物中的应用”发明专利权无效宣告请求案（CN） | “C-MET/HGFR抑制剂的多晶型物”发明专利权无效宣告请求案（CN） | 同法域相关 |
| “核苷氨基磷酸酯前药”发明专利权无效宣告请求案（CN） | 菲利普斯诉AWH公司案（US） | 跨法域对照 |
| “无线网络调整方法及装置”发明专利权无效宣告请求案（CN） | 作为专利权无效宣告理由的“违反诚信原则”之理解（CN） | 同法域相关 |
| 创造性判断中多个组分含量能否作为一个技术特征整体考量（CN） | 创造性评价中对位置限定和功能适配关系的整体考虑（CN） | 同法域相关 |
| 不宜仅凭原理相同即简单推定专利技术方案显而易见（CN） | 实用新型专利创造性评价中尤应注意克服“后见之明”（CN） | 同法域相关 |
| 实用新型专利创造性评价中尤应注意克服“后见之明”（CN） | KSR国际公司诉泰利福公司案（US） | 跨法域对照 |
| 菲利普斯诉AWH公司案（US） | “加热气溶胶”权利要求解释案（EU） | 跨法域对照 |
| 美国诉Arthrex案（US） | SAS研究所诉Iancu案（US） | 同法域相关 |
| 安进公司诉赛诺菲公司案（US） | 创造性判断中技术效果与后补证据案（EU） | 跨法域对照 |
| LKQ诉通用汽车全球技术运营案（US） | KSR国际公司诉泰利福公司案（US） | 同法域相关 |
| Realtek诉ParkerVision案（US） | Magnolia Medical诉Kurin案（US） | 同法域相关 |
| Realtek诉ParkerVision案（US） | 天马微电子诉乐金显示案（US） | 同法域相关 |
| LifeVac诉DCSTAR案（US） | Multi-Color诉Brook & Whittle案（US） | 同法域相关 |
| PacifiCorp诉Birchtech案（US） | 天马微电子诉乐金显示案（US） | 同法域相关 |
| PacifiCorp诉Birchtech案（US） | Light & Wonder诉Evolution Malta案（US） | 同法域相关 |
| Magnolia Medical诉Kurin案（US） | Light & Wonder诉Evolution Malta案（US） | 同法域相关 |
| 异议程序中修改后权利要求的清楚性审查案（EU） | “皮肤清洁剂”异议上诉介入案（EU） | 同法域相关 |
| 异议程序中修改后权利要求的清楚性审查案（EU） | 微软诉Suinno撤销反诉案（UPC） | 跨法域对照 |
| “加热气溶胶”权利要求解释案（EU） | 先正达诉Sumi Agro临时措施案（UPC） | 跨法域对照 |
| “水培”权利要求修改后说明书适应性案（EU） | “加热气溶胶”权利要求解释案（EU） | 同法域相关 |
| “水培”权利要求修改后说明书适应性案（EU） | 异议程序中修改后权利要求的清楚性审查案（EU） | 同法域相关 |
| 先正达诉Sumi Agro临时措施案（UPC） | 微软诉Suinno撤销反诉案（UPC） | 同法域相关 |
| 吉利德诉中国人民解放军军事科学院撤销案（UPC） | 创造性判断中技术效果与后补证据案（EU） | 跨法域对照 |
| 吉利德诉中国人民解放军军事科学院撤销案（UPC） | KSR国际公司诉泰利福公司案（US） | 跨法域对照 |
| 爱立信诉华硕撤销反诉案（UPC） | 异议程序中修改后权利要求的清楚性审查案（EU） | 跨法域对照 |
| 爱立信诉华硕撤销反诉案（UPC） | 微软诉Suinno撤销反诉案（UPC） | 同法域相关 |
| 葛兰素史克诉辉瑞、BioNTech撤销反诉案（UPC） | “加热气溶胶”权利要求解释案（EU） | 跨法域对照 |
| 葛兰素史克诉辉瑞、BioNTech撤销反诉案（UPC） | 先正达诉Sumi Agro临时措施案（UPC） | 同法域相关 |

## 维护

更新 `Data/cases/` 或议题表后，在仓库根目录运行：

```bash
python3 -B Scripts/build_case_dataset.py
python3 -B Scripts/build_case_dataset.py --check
```
