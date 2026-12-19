# 对象GT v3（AI弱标注版）：53确认框 + 32 AI估计missing框 = 85框/17图（r750）

- **AI弱标签，非人工GT、非bbox验收、非独立test/mAP证据；不覆盖v2/CSV/gold。**
- 来源：`a3_object_gt_v2.json`（17图确认框） + `kimi_missing_bboxes_human12_r749.json`（13） + `kimi_missing_bboxes_kimi5_r749.json`（19）。
- 汇总：**17图；确认53框（human-WeChat 36 + Kimi AI-reviewed确认17）+ AI估计missing 32框 = 85框**；GT对象总数仍85；缺失数一致=True。

## 1. 构成与质量分层

| 来源 | 数量 | 性质 |
|---|---:|---|
| human-WeChat确认 | 36 | 人工确认（#36终局有Kimi AI更新：7→5） |
| Kimi AI-reviewed确认 | 17 | AI复核接受（V2提案；非人工） |
| Kimi AI估计missing-human12路 | 13 | **AI弱框**（8 high/4 med/1 low；3 unclear） |
| Kimi AI估计missing-kimi5路 | 19 | **AI弱框**（5 high/7 med/7 low；7 unclear） |
| **合计** | **85** | 53确认 + 32 AI弱框 |

- 质量层：{'confirmed': 53, 'ai_needs_human_review': 10, 'ai_high_yes': 13, 'ai_med_yes': 9}；**需人工/独立复核的AI框 10个**（low 或 container_certainty=unclear）。
- AI估计置信：{'low': 8, 'high': 13, 'med': 11}；容器确定性：{'unclear': 10, 'yes': 22}；重叠(IoU>0.05)诊断对：35（仅信息，不自动合并/删除）。

## 2. 逐图计数

| 图 | 原图 | 确认框 | AI缺失框 | 合计 | 期望GT | 一致 |
|---|---|---:|---:|---:|---:|---|
| #14 | ehs_014_nefu_20240914_p04_018.jpeg | 3 | 0 | 3 | 3 | True |
| #19 | ehs_019_nefu_20250708_p03_004.jpeg | 1 | 0 | 1 | 1 | True |
| #28 | ehs_028_nefu_20250929_p03_003.jpeg | 2 | 0 | 2 | 2 | True |
| #42 | ehs_042_nefu_20250429_p05_020.jpeg | 4 | 0 | 4 | 4 | True |
| #18 | ehs_018_nefu_20250708_p03_002.jpeg | 2 | 0 | 2 | 2 | True |
| #34 | ehs_034_shu_2023_06_p03_003.jpeg | 3 | 0 | 3 | 3 | True |
| #41 | ehs_041_nefu_20250429_p05_017.jpeg | 3 | 1 | 4 | 4 | True |
| #45 | ehs_045_upc_202510_p02_003.jpeg | 5 | 0 | 5 | 5 | True |
| #25 | ehs_025_nefu_20250708_p04_022.jpeg | 7 | 0 | 7 | 7 | True |
| #37 | ehs_037_upc_mechatronic_2025_p02_008.jpeg | 0 | 4 | 4 | 4 | True |
| #22 | ehs_022_nefu_20250708_p04_015.jpeg | 5 | 4 | 9 | 9 | True |
| #36 | ehs_036_shu_2023_06_p04_006.jpeg | 1 | 4 | 5 | 5 | True |
| #32 | ehs_032_nefu_20250929_p05_019.jpeg | 1 | 1 | 2 | 2 | True |
| #40 | ehs_040_nefu_20250429_p04_009.jpeg | 2 | 2 | 4 | 4 | True |
| #01 | ehs_001_nefu_20240914_p03_000.jpeg | 2 | 6 | 8 | 8 | True |
| #39 | ehs_039_nefu_20250429_p03_001.jpeg | 7 | 5 | 12 | 12 | True |
| #17 | ehs_017_nefu_20250708_p03_001.jpeg | 5 | 5 | 10 | 10 | True |

## 3. 需人工/独立复核的AI框（low 或 uncertain）

| 图 | ID | 置信 | 容器确定性 | 说明 |
|---|---|---|---|---|
| #41 | AI-M1 | low | unclear | Crumpled transparent object; possible crushed clear cup/bottle, but flexible plastic packa |
| #37 | AI-M3 | med | unclear | Tiny upright bottle-like object at the large jug's front-left edge |
| #37 | AI-M4 | med | unclear | Wide shallow transparent bowl/dish with a green rim |
| #40 | AI-M1 | low | unclear | 礼品袋内中后方左侧、部分遮挡的暗红/金色小盒罐状物体 |
| #40 | AI-M2 | low | unclear | 礼品袋内中后方右侧、部分遮挡的深色/金色小盒罐状物体 |
| #01 | AI-M4 | low | unclear | 下层中右侧被遮挡的瓶状容器 |
| #01 | AI-M6 | low | unclear | 下层右前/右后交界透明袋内的另一瓶状容器 |
| #39 | AI-M5 | low | unclear | 中部蓝色杯后方的另一透明玻璃容器 |
| #17 | AI-M1 | low | unclear | 中央袋内已确认1号左侧的窄透明瓶 |
| #17 | AI-M5 | low | unclear | 后方上层架子右侧的透明瓶/罐状物体 |

## 4. 使用边界

- `confirmed_only`：17图/53框（人工36+Kimi确认17）；仍小、非随机、V2提案接受循环，只能dev研究。
- `ai_box_complete`：17图/85框（+32 AI弱框）仅可作**弱预训练/候选生成/补标候选**；**禁止**称人工GT、禁止用于独立test mAP≥90%/漏报<10%验收。
- 32个AI框需人工或独立视觉复核；尤其low/unclear：见上表及 `needs_review_ids`。
- 重叠诊断仅提示可能重复/遮挡，不自动删除；AI估算边界可能不准。
- v2/CSV/GT243未改；本文件不改gold/blind/source auth；非验收。
