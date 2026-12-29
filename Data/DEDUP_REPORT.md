# 去重与目录核对报告

本页由 `Scripts/build_case_dataset.py` 生成。`Data/cases/*.json` 按规范化法域与案号去重；官方链接重复视为错误。

## 案件库

- 案件总数：49
- 中国：25
- 美国：15
- 欧洲专利局：6
- 统一专利法院：3
- 规范化案号重复：0
- 官方链接重复：0

## 目录

- 官方指引条目：26
- 其中已列入 Content/Documents.txt：2
- 开源数据集条目：10
- EPO 扩大委员会去重决定：145
- EPO 全委员会去重决定：3087
- PTAB 目录记录：346

## 合并流水线

- 精选案件：49
- PTAB 源记录：346 → 目录保留 346 → 合并时因案号与决定日重复而跳过 8 → 并入 338
- EPO 目录决定：3087 → 合并时因案号与决定日重复而跳过 5 → 并入 3082
- 合并后唯一记录：3469
- Zenodo 源 CSV 行数：5773
- 仓库 PTAB 目录：346
- 仓库 Precedents.json 判例：14

## 与既有仓库目录的重叠

下列案件已能在 `Content/PTAB Links/decisions.json` 或 `Sources/PatentPractice/Resources/Precedents.json` 中对上案号或标题。重叠表示仓库已跟踪该决定，不表示 `Data/cases` 内部重复。

| 案件 ID | 既有目录 |
| --- | --- |
| `us-ex-parte-frye` | PTAB:2009-006013 |
| `us-tianma-v-lg-display` | PTAB:IPR2025-01579, Precedents.json |
| `us-pacificorp-v-birchtech` | PTAB:IPR2025-00687, PTAB:IPR2025-00688, PTAB:IPR2025-00717, PTAB:IPR2025-00718, Precedents.json |
| `us-light-wonder-v-evolution-malta` | PTAB:IPR2025-01072, PTAB:IPR2025-01073, PTAB:IPR2025-01078, Precedents.json |
| `us-magnolia-v-kurin` | PTAB:IPR2026-00097, Precedents.json |
| `us-lifevac-v-dcstar` | PTAB:IPR2025-00454 |
| `us-multicolor-v-brook-whittle` | PTAB:PGR2025-00025 |
| `us-realtek-v-parkervision` | PTAB:IPR2025-00324 |
| `eu-eba-g-1-24` | Precedents.json |
| `eu-eba-g-1-23` | Precedents.json |
| `eu-eba-g-2-21` | Precedents.json |
| `eu-eba-g-2-24` | Precedents.json |
| `eu-eba-g-1-25` | Precedents.json |

## 本次案件库中未在上述两份目录出现的记录

- `cn-invalidation-581892-cmet-polymorph`
- `cn-reexamination-1927206-wzr-metallography`
- `cn-spc-2025-zhixingzhong-794-good-faith`
- `cn-reexamination-1942962-scallop`
- `cn-invalidation-588094-edaravone-composition`
- `cn-invalidation-588818-sofosbuvir`
- `cn-invalidation-580897-bottle-design`
- `cn-invalidation-565224-hevc-offset`
- `cn-invalidation-584244-digital-human`
- `cn-invalidation-4w120605-good-faith-abuse`
- `cn-invalidation-581571-optical-imaging`
- `cn-spc-2025-zhixingzhong-177-hindsight`
- `cn-spc-2025-zhixingzhong-959-repeated-invalidation`
- `cn-spc-2022-zhixingzhong-557-ecommerce-prior-design`
- `cn-invalidation-580173-ruxolitinib`
- `cn-invalidation-568709-degarelix`
- `cn-invalidation-568592-user-interface`
- `cn-invalidation-566944-rear-derailleur`
- `cn-invalidation-566877-carrier-aggregation`
- `cn-invalidation-581990-fruquintinib`
- `cn-invalidation-567442-bubble-car`
- `cn-reexamination-1694596-image-processing`
- `cn-spc-2020-zhixingzhong-279-combination`
- `cn-spc-2023-zhixingzhong-801-adaptation`
- `cn-spc-2021-zhixingzhong-1226-motivation`
- `us-amgen-v-sanofi`
- `us-ksr-v-teleflex`
- `us-phillips-v-awh`
- `us-alice-v-cls-bank`
- `us-sas-institute-v-iancu`
- `us-united-states-v-arthrex`
- `us-lkq-v-gm`
- `eu-eba-g-3-14`
- `upc-cfi-201-2024-syngenta`
- `upc-cfi-433-2024-microsoft-suinno`
- `upc-cfi-319-2024-ericsson-asustek`
