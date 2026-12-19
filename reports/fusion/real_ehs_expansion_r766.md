# 真实EHS数据扩展池 r766（本地已有未用开放许可候选）

- **605 张唯一开放许可候选**（原本地已下载但未用；非重新抓取）：commons_lab_candidates 339 / commons_lab_incident_candidates 118 / commons_lab_risk_candidates 148。
- 与已用池按sha256去重：used overlap **0**、池内重复 **53**、许可不合规拒绝 **3**；全部open license。
- 许可分布：Public domain 205；CC BY-SA 4.0 143；CC BY 2.0 67；CC BY 4.0 53；CC BY-SA 3.0 49；CC0 37；No restrictions 20；CC BY-SA 2.0 18；CC BY 3.0 9；CC BY-SA 2.5 ca 1；CC BY 2.5 1；CC BY-SA 2.5 1；CC BY-SA 3.0 de 1

## 查询主题（Top）
| query | 数量 |
|---|---:|
| biosafety cabinet | 34 |
| chemistry laboratory | 30 |
| fume hood | 30 |
| laboratory equipment | 29 |
| laboratory glassware | 29 |
| gas cylinder laboratory | 29 |
| chemist laboratory | 28 |
| research laboratory | 28 |
| chemical splash | 28 |
| lab coat scientist | 27 |
| gloves laboratory | 27 |
| chromatography laboratory | 26 |
| autoclave laboratory | 25 |
| chemical spill | 25 |
| chemical storage laboratory | 24 |
| bunsen burner laboratory | 24 |
| hazardous waste laboratory | 24 |
| reagent bottle laboratory | 22 |
| chemical containers open | 20 |
| acid spill | 17 |
| incubator laboratory | 16 |
| fire extinguisher laboratory | 15 |
| mercury spill | 15 |
| laboratory fire | 11 |
| fume hood laboratory | 9 |

## 风险相关覆盖线索（关键词，不是标签）
- incident池118：chemical splash/spill、chemical containers open、acid spill、mercury spill、laboratory fire、gas cylinder unsecured。
- risk池202：Bunsen burner、reagent bottle、chemical storage、hazardous waste、gloves/lab coat/safety goggles、sharps container、biosafety cabinet、fume hood。
- lab_general池341：chemistry laboratory、fume hood、gas cylinder laboratory、autoclave、incubator、chromatography、glassware、chemical storage、biosafety cabinet 等。

## 来源/边界
- 元数据来自 `reports/commons_lab_*/metadata.json`（Wikimedia Commons：title/page/license/artist/query）；清单 `data/real_ehs_expansion_r766/manifest.csv|json`；本报告JSON。
- **尚未风险标注/人工复核**；不是gold；不训练/不进默认；**尚未声明独立test holdout**；需先AI筛+模型共识/人工确认后，按来源/主题分组留出独立集，且不得进训练。
- 开放许可不等于可任意再发布：公开前需按page核对署名/相同方式共享等条款；不对外发布原图。
- 本轮未新下载（Wikimedia API限流429/搜索too busy；已有池正好可用）；后续可按metadata的page补充来源/授权核查。
- 旧数据/默认/gold/授权未动；非验收。
