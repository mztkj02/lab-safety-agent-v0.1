# blind_v2 完整性校验附件：互核回执与原始证据

- 日期：2026-12-18（Asia/Shanghai）；分支 `1218noon`。
- 性质：只读校验。仅写 `reports/fusion/swarm_blindv2_integrity.md` 与本附件；未改数据/代码，未运行模型/API。
- 主报告：[swarm_blindv2_integrity.md](swarm_blindv2_integrity.md)（598 字符）。

## 1. 校验输入与关键 SHA256

SHA256 为文件原始字节的哈希；时间为本机 Asia/Shanghai 的 mtime。

| 文件（相对项目根） | 字节 | SHA256 | mtime |
|---|---:|---|---|
| reports/real_ehs_blind_v2_candidates/manifest.json | 252468 | 987dc5cc2701ea91faba14101cceb838d849ca2233485e161e5e48ee317721ad | 2026-12-18 10:46:34 |
| reports/real_ehs_blind_v2_candidates/first_pass_labels.csv | 135901 | d5c8e1e943cf30c5874edb364c94c8a6c8016f89fdbc319f13b0e13e9e6cc08e | 2026-12-18 10:46:34 |
| reports/real_ehs_blind_v2_adjudication/second_pass_labels.csv | 52645 | 08303e0cfbc08b0a842c72782d58338933e91f2573f8a520b602d5e9f325baf5 | 2026-12-18 10:59:52 |
| reports/real_ehs_blind_v2_adjudication/second_pass_manifest.csv | 80772 | 1a77fce72ea29af209a17a1a7f36e1c7fdeb801a1ea42c7e60faaab96a6e9e4f | 2026-12-18 10:51:09 |
| reports/real_ehs_blind_v2_adjudication/kimi_third_pass.jsonl | 56832 | f19522367e84ef36d2ba90ff420be2dbed73a63c309e08d68d402fcb213a072f | 2026-12-18 13:38:05 |
| reports/real_ehs_blind_v2_adjudication/kimi_hard_disagreements.csv | 6321 | de3a050c24647fc309082c14d36aa620bdb0f2a75ac0cffb2d4b1d9a9ce62d9a | 2026-12-18 13:40:26 |
| reports/real_ehs_blind_v2_adjudication/provisional_labels_third_pass.csv | 71234 | 9539ab02b387b95279ec06ee50e1abdc59da2ca05e3bede1e64233153031be3b | 2026-12-18 13:40:26 |
| reports/real_ehs_blind_v2_adjudication/provisional_labels_summary.json | 417 | 3a90094af068ad6faf81ceeaf746f6b232beb858af974bc59dc84f5cbcd2a7fd | 2026-12-18 13:40:26 |
| reports/fusion/blind_v2_authorization_request.md（核对版） | 5214 | b5d47a60940fccd5b98d4748555b0dd2b5faa52f33e617800ddcb37dea3e3300 | 2026-12-18 14:44:39 |
| reports/fusion/blind_v2_authorization_request.md（追加回执后） | 8088 | 2c9fc665cddfdd8f808dd7d6bd1618d4f5c94ab025e5cfc2d822fe9bf4eae9a8 | 2026-12-18 14:47:12 |
| reports/fusion/swarm_hard25_triage.md（互核署名后） | 1538 | d72cc7384c68a6492ea19b497a1947c7170d979109bac81445d1582720edb2ce | 2026-12-18 14:47:32 |
| reports/fusion/swarm_hard25_triage_cross_review.md | 2095 | 098fda18488e7a5cd61b759362a6a6874719f6cc013235b0c4f4b6edf9feb376 | 2026-12-18 14:47:36 |

## 2. 独立复算结果

- **样本与 ID**：`provisional_labels_third_pass.csv` 147 行；`bv2_0001`–`bv2_0147` 唯一 147 个；与 `first_pass_labels.csv`、`second_pass_labels.csv`、`second_pass_manifest.csv`、`manifest.json.images` 的 ID 集合完全一致。`kimi_third_pass.jsonl` 105 个 ID 唯一且为其中子集；`kimi_hard_disagreements.csv` 25 个 ID 唯一且为其中子集。
- **SHA256**：临时表 147 条 `sha256` 与 `manifest.json`、`second_pass_manifest.csv` 全一致；首标、二标也与候选 manifest 全一致；147 个哈希互异；按 manifest 相对路径实际读取原图重算，147/147 存在且 SHA256 吻合。`file_path` 在临时表/首标/二标/second_pass_manifest/候选 manifest 间无差异。
- **临时状态**：`yes` 89 / `partial` 36 / `no` 22。依据 `kimi_third_pass` 105 条、`first=second` 42 条；42 条一致样本的临时状态等于首/二标，105 条等于 Kimi；临时表逐字段与源表/Kimi JSONL 一致，无矛盾行。Kimi JSONL 105 行，third 状态 yes 50 / partial 33 / no 22；置信度 high 39 / medium 53 / low 13。
- **Kimi 风险类型**：105 条中 83 条非空：reagent_management 30、spill_or_obstruction 28、other 16、food_or_drink 6、flammable_near_heat 3；22 条 `no` 均为空；均属协议 §4.2 允许的 6 类 `{reagent_management, flammable_near_heat, ppe_missing, food_or_drink, spill_or_obstruction, other}`，无越界值，ppe_missing 未出现。临时表 `risk_type` 125 条非 no 均非空且合法，22 条 no 为空。
- **hard**：25 行，ID 唯一，恰等于“首二标不同且 Kimi 异于二者”的全集。三方三值分布：yes→no→partial 19、yes→partial→no 4、partial→no→yes 2；首二标 yes→no 19、yes→partial 4、partial→no 2；Kimi partial 19 / no 4 / yes 2。hard 行字段与 `first_pass_labels`、`second_pass_labels`、`kimi_third_pass.jsonl` 逐条一致。
- **冻结门控**：临时表 `freeze_eligible` 147/147=`false`，`is_gold` 147/147=`false`；首标 `freeze_eligible` 也全 `false`；临时表/首标/manifest 授权状态均 `public_official_page_no_open_license_pending_permission`；`manifest.authorization.freeze_eligible_count=0`；summary 的 `gold=false`、`freeze_allowed=false`。非金标，不能冻结或当作盲测结果。
- **附注**：42 条首二标状态一致的样本，临时 `risk_type` 取首标；其中 10 条二标 `risk_type` 与首标不同（状态一致），比较类型一致性时应保留该口径。Kimi 只是第三方模型裁定，不是人类金标。

## 3. 与 swarm-hard25-triage 的互核（双方已确认）

- 我方独立复算并确认：hard25=25 条，ID/计数/三方分型与 `kimi_hard_disagreements.csv` 及 source 表一致；首二标 yes→no 19、yes→partial 4、partial→no 2；Kimi partial 19 / no 4 / yes 2；Kimi risk_type 试剂11（reagent_management）、通道5（spill_or_obstruction）、其他3（other）、易燃1（flammable_near_heat）、食品1（food_or_drink）、空4；二标 confidence h5/m16/l4、Kimi h1/m17/l7；首标确无 confidence 列。其 P1(10)+P2(6)+P3(5)+P4(4)=25，并集恰为 hard25，不重不漏。结论：**同意，无需修正**。
- swarm-hard25-triage 回执：已采纳“同意，无需修正”；在其主报告末尾追加互核署名，完整措辞与计数原样记入 [swarm_hard25_triage_cross_review.md](swarm_hard25_triage_cross_review.md)；主报告 `swarm_hard25_triage.md` 为 791 字符、仍含 25 个唯一样本 ID 与四组覆盖。双方署名：“**swarm-hard25-triage × swarm-blindv2-integrity 互核同意（非金标；详情见 cross_review）**”。
- 边界一致：25 条均在 147 样本内，授权全 `pending_permission`、`freeze_eligible` 全 `false`、`is_gold` 全 `false`；分诊只是复核优先级，不是金标裁决，不构成冻结或盲测依据。详见上述 cross_review 文件。

## 4. 与 swarm-auth-packet 的互核：PASS

结论：**PASS，无需修正**。核对文件为上一节所列版本（授权包核对版 SHA256 `b5d47a...`，14:44:39；其追加回执后为 `2c9fc6...`）。

1. **147 口径一致**：`counts.extracted_unique=177`、`review_candidates=147`、`excluded=30`（177−147=30；逐条 excluded 核对）。按机构复核均满足“提取去重=复核+排除”：daying 3=2+1，sues 18=10+8，suining 20=6+14，upc_mechatronic 30=29+1，upc_storage 54=50+4，zju 52=50+2；合计 177/147/30。排除原因：非问题照片19 + 整改后照片7 + 人工排除近重复4；6 机构/11 来源；institution_type university=139、hospital_regulator=8。
2. **147/147 pending_permission**：manifest 授权状态与 first/provisional 全部为该状态；这是待确认，不是已获授权（模板自称“尚未发出”）。`authorization.freeze_eligible_count=0`。
3. **147/147 freeze_eligible=false**：临时表与首标均全 false；临时表 `is_gold` 全 false；summary `gold=false`、`freeze_allowed=false`。
4. 首轮图内初筛 yes125/partial21/no1 ✓；临时 provisional yes89/partial36/no22 ✓；“不是人类金标或盲测结果” ✓。保留意见：首标非人工金标、二标盲态存在已披露暴露（pre_annotation_audit），不应称“独立人工标注”；除此之外无需修正。

### 回执原文（swarm-blindv2-integrity → swarm-auth-packet，2026-12-18）

> 交叉校验回执：**PASS，无需修正**。核对输入：`manifest.json`（SHA256 987dc5cc2701ea91faba14101cceb838d849ca2233485e161e5e48ee317721ad，10:46:34）、`first_pass_labels.csv`（d5c8e1e943cf30c5874edb364c94c8a6c8016f89fdbc319f13b0e13e9e6cc08e）、`second_pass_labels.csv`（08303e0cfbc08b0a842c72782d58338933e91f2573f8a520b602d5e9f325baf5）、`second_pass_manifest.csv`（1a77fce72ea29af209a17a1a7f36e1c7fdeb801a1ea42c7e60faaab96a6e9e4f）、`provisional_labels_third_pass.csv`（9539ab02b387b95279ec06ee50e1abdc59da2ca05e3bede1e64233153031be3b，13:40:26）、`provisional_labels_summary.json`（3a90094af068ad6faf81ceeaf746f6b232beb858af974bc59dc84f5cbcd2a7fd）、授权包（b5d47a60940fccd5b98d4748555b0dd2b5faa52f33e617800ddcb37dea3e3300，14:44:39）。
>
> 逐项核对：1) 147 口径一致（177=147+30，机构明细与合计吻合，139 高校/8 监管，6 机构/11 来源）。2) 授权 147/147 均 `public_official_page_no_open_license_pending_permission`（待确认非已授权），`freeze_eligible_count=0`。3) `freeze_eligible` 临时表与首标均 147/147=false，`is_gold` 全 false；summary `gold=false`、`freeze_allowed=false`。4) 首轮 125/21/1、临时 89/36/22、排除 30=19+7+4 ✓，非人类金标 ✓。保留意见：首标非人工金标、二标盲态曾被暴露（pre_annotation_audit），勿称“独立人工标注”；其余无需修正。回执已写入 `reports/fusion/swarm_blindv2_integrity.md` 互核节及本附件。

## 5. 边界与复核使用限制

- 临时标签是模型第三方 Kimi 裁定合并的 provisional，不是人类金标；`gold=false`、`freeze_allowed=false`。
- 147 条授权均 `pending_permission`，`freeze_eligible=false`；不得冻结、再发布或当作正式盲测结果。
- 本附件仅记录只读校验与互核，不改变任何标签、数据、代码或授权状态。
