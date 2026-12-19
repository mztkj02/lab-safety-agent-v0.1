# blind_v2 AI二轮复核内部快照候选 r7（human43 + Kimi AI 104最终；非gold）

- 生成：2026-12-20T01:18:20+08:00；任务 task-124；基于 r6（`reports/real_ehs_blind_v2_snapshots/v20261220_kimi_ai_review_candidate_r6`）+ `reports/fusion/kimi_blindv2_secondpass_combined_r752.json`（104最终AI）+ `reports/fusion/kimi_blindv2_partial_secondpass_r752.json`（43条二轮）。
- 新快照目录：`reports/real_ehs_blind_v2_snapshots/v20261220_kimi_ai_secondpass_candidate_r7`；**r6/r5/r4未改**；未git commit/push。
- **AI二轮复核内部候选快照：非人工金标/非gold/非验收/非新授权/非blind metric；104条仍human_reviewed=False；source authorization 147/147 pending。**

## 1. 构成与列

- **147行 × 62列**：r6全部44列逐值保留（147×44=6468格核对一致；43 human行原human字段不动、104 provisional-only行保留provisional与首轮AI列），仅在右侧追加18列。
- 追加列：`kimi_ai_final_status`, `kimi_ai_final_risk_types`, `kimi_ai_final_active_heat`, `kimi_ai_resolution`, `kimi_ai_final_confidence`, `kimi_ai_final_evidence`, `kimi_ai_second_pass_used`, `kimi_ai_source_pass`, `kimi_ai_final_vs_provisional_status_conflict`, `kimi_ai_final_vs_provisional_risk_type_conflict`, `kimi_ai_final_vs_first_pass_status_changed`, `kimi_ai_final_vs_first_pass_risk_types_changed`, `merged_visual_status_v7`, `merged_status_origin_v7`, `merged_risk_type_v7`, `merged_risk_type_origin_v7`, `merged_evidence_v7`, `merged_evidence_origin_v7`。
- **命名说明**：r6原已存在首轮列 `kimi_ai_confidence`/`kimi_ai_evidence`（保留原值不动）；最终AI置信度/证据追加为 `kimi_ai_final_confidence`/`kimi_ai_final_evidence` 以避免重复列名；二者语义对应最终AI标签（如bv2_0013首轮low→最终high；bv2_0142首轮med→最终high）。
- 43 human行：r6 human原值不动，`human_reviewed=True`，`merged_*_v7`沿用human原值（origin `human_wechat`），Kimi最终/冲突列留空（AI未复核human行）。
- 104 provisional-only行：r6列保留，`human_reviewed=False`；`kimi_ai_final_*`/`merged_*_v7`来自Kimi二轮合并最终标签；`merged_status_origin_v7='kimi_ai_visual_review_r750_r752'`。
- 语义提醒：r6的`kimi_ai_visual_status`等与`merged_*_v6`是**首轮r750**历史值，保留作审计；r7的`kimi_ai_final_*`与`merged_*_v7`才是二轮最终候选值。

## 2. 最终AI标签计数（104行）

| 项目 | 计数 |
|---|---|
| 最终AI状态 | **yes 17 / partial 9 / no 78** |
| 首轮r750状态（r6保留） | yes 12 / partial 43 / no 49 |
| 二轮r752复核43条partial结果 | yes 5 / partial 9 / no 29（解决34，仍partial 9） |
| `kimi_ai_resolution` | first_pass_decided 61 / second_pass 34 / still_partial 9 |
| 解析构成 | first_pass_decided: yes12+no49；second_pass: yes5+no29；still_partial: partial9 |
| `kimi_ai_second_pass_used` | True 43 / False 61 |
| `kimi_ai_source_pass` | first_pass_r750 61 / second_pass_r752 43 |
| 最终AI confidence | high 59 / med 42 / low 3 |
| 最终AI active heat | no 100 / yes 1（bv2_0016） / unclear 3（bv2_0018, bv2_0040, bv2_0142） |

- 最终yes风险类型：{flammable_near_heat: 1, food_or_drink: 2, reagent_management: 12, spill_or_obstruction: 2}。
- yes+partial风险类型：{flammable_near_heat: 2, food_or_drink: 3, reagent_management: 18, spill_or_obstruction: 3}；no行风险类型为空（78）。
- 最终yes IDs（17）：bv2_0002, bv2_0013, bv2_0016, bv2_0022, bv2_0024, bv2_0047, bv2_0049, bv2_0054, bv2_0055, bv2_0060, bv2_0090, bv2_0091, bv2_0095, bv2_0109, bv2_0111, bv2_0139, bv2_0142
- 仍partial IDs（9）：bv2_0018, bv2_0037, bv2_0038, bv2_0050, bv2_0068, bv2_0100, bv2_0101, bv2_0115, bv2_0123
- 最终no IDs（78）：bv2_0004, bv2_0007, bv2_0008, bv2_0009, bv2_0010, bv2_0015, bv2_0017, bv2_0020, bv2_0021, bv2_0023, bv2_0026, bv2_0028, bv2_0034, bv2_0035, bv2_0036, bv2_0039, bv2_0040, bv2_0042, bv2_0043, bv2_0046, bv2_0048, bv2_0051, bv2_0052, bv2_0053, bv2_0056, bv2_0057, bv2_0058, bv2_0059, bv2_0061, bv2_0062, bv2_0063, bv2_0064, bv2_0065, bv2_0066, bv2_0067, bv2_0069, bv2_0070, bv2_0073, bv2_0074, bv2_0075, bv2_0076, bv2_0077, bv2_0079, bv2_0080, bv2_0081, bv2_0082, bv2_0083, bv2_0085, bv2_0086, bv2_0087, bv2_0093, bv2_0096, bv2_0098, bv2_0103, bv2_0104, bv2_0108, bv2_0110, bv2_0113, bv2_0116, bv2_0119, bv2_0120, bv2_0121, bv2_0122, bv2_0124, bv2_0125, bv2_0127, bv2_0128, bv2_0129, bv2_0130, bv2_0131, bv2_0135, bv2_0136, bv2_0140, bv2_0141, bv2_0143, bv2_0145, bv2_0146, bv2_0147

## 3. merged_v7（human43 + AI104 = 147）

| 项目 | 计数 |
|---|---|
| merged_visual_status_v7 | **yes 26 / partial 17 / no 104** |
| merged_status_origin_v7 | human_wechat 43 / kimi_ai_visual_review_r750_r752 104 |
| human origin（43）状态 | yes 9 / partial 8 / no 26（与r6 human原值一致） |
| AI origin（104）状态 | yes 17 / partial 9 / no 78 |
| merged_risk_type_v7（非空） | {flammable_near_heat: 3, food_or_drink: 3, other: 9, reagent_management: 22, spill_or_obstruction: 6}；空/no或无风险类型 104 |
| merged_risk_type_origin_v7 | {human_wechat: 17, kimi_ai_visual_review_r750_r752: 26, missing: 104} |
| merged_evidence_origin_v7 | {human_wechat: 36, kimi_ai_visual_review_r750_r752: 104, missing: 7} |

- 合并推导：yes 26 = human yes 9 + AI yes 17；partial 17 = human partial 8 + AI partial 9；no 104 = human no 26 + AI no 78。

## 4. 与provisional/首轮的冲突和变更

- **最终AI vs provisional状态冲突 84/104**（一致20）；provisional原列保留、冲突未人工仲裁。
- 交叉表（provisional→最终AI）：

| provisional → final_ai | 行数 |
|---|---:|
| partial->no | 12 |
| partial->partial | 4 |
| partial->yes | 1 |
| yes->no | 66 |
| yes->partial | 5 |
| yes->yes | 16 |

- r6原`kimi_ai_provisional_status_conflict`（首轮口径）仍为冲突85/104、一致19/104，保留不动；r7新增`kimi_ai_final_vs_provisional_status_conflict`（最终口径84/104）。
- 最终AI vs provisional风险类型串冲突：87/104（仅审计参考；provisional_risk_type不改）。
- 最终AI vs 首轮AI：状态变更34/104（partial→yes 5、partial→no 29），不变70；风险类型串变更32/104（bv2_0020, bv2_0021, bv2_0053, bv2_0057, bv2_0058, bv2_0059, bv2_0062, bv2_0063, bv2_0064, bv2_0065, bv2_0067, bv2_0069, bv2_0076, bv2_0077, bv2_0080, bv2_0087, bv2_0090, bv2_0093, bv2_0096, bv2_0103, bv2_0108, bv2_0115, bv2_0116, bv2_0120, bv2_0121, bv2_0122, bv2_0125, bv2_0131, bv2_0135, bv2_0140, bv2_0142, bv2_0145）。
- 二轮风险更新示例：bv2_0016 最终yes/flammable_near_heat/active_heat=yes；bv2_0018 仍partial/flammable_near_heat/active_heat=unclear；bv2_0142 partial→yes，风险类型由首轮flammable_near_heat改为reagent_management（active_heat=unclear）；bv2_0090 yes，类型由reagent_management;spill_or_obstruction收窄为reagent_management；bv2_0115 仍partial，类型由spill_or_obstruction;reagent_management改为reagent_management。
- 仍partial 9条：bv2_0018, bv2_0037, bv2_0038, bv2_0050, bv2_0068, bv2_0100, bv2_0101, bv2_0115, bv2_0123；与provisional冲突84条、仍partial 9条均需人工复核/仲裁。

## 5. flags、授权与边界（全部未升级）

- `is_gold=False` 147/147；`evaluation_eligible=False` 147/147；`freeze_eligible=False` 147/147；`blind_metric_eligible=False` 147/147；`public_release_allowed=False`；`protocol_frozen_labels=False`；`model_run_count=0`。
- `human_reviewed`：True 43 / False 104；`source_authorization_status`：147/147 `public_official_page_no_open_license_pending_permission`；`snapshot_authorization`：147/147 `internal_snapshot_only_by_user_wechat_2026-12-19`；未产生frozen_labels/freeze_manifest。
- 104条仍缺人工复核；9仍partial + 84最终AI/provisional状态冲突未人工仲裁；Kimi首轮与二轮同属同一模型家族，与provisional同属模型信号，非独立人工ground truth。
- 静态图无法确认active heat/15秒余热窗等限制沿用r752；本快照只用于内部工程测试、人审优先队列、AI证据审计；**禁止**用于盲测指标/验收/称人工gold/对外再分发。

## 6. 验证与hash

- 独立/构建校验：r6 CSV 147行×44列×147=6468格逐值相同；43 human行原字段未改且追加AI最终列留空；104行最终字段与combined r752逐条一致；merged_v7全部与human/final AI一致；flags/source auth/human_reviewed计数全部核对。
- 输入未改：r6 `snapshot_labels.csv` sha256 `27dff32433644b45a24985a0894a87e4705c89ad3335fb98ca6018dd00cc990e`；r6 `snapshot_manifest.json` sha256 `2af66d1d990f945f3810c5611b76f6fa8c81b45a01739408b743f2e42079747b`；r5 `snapshot_labels.csv` sha256 `9078473ead778e3fc07bfe6ddc38f720faf0d70ee9c780f0ad2a1a970d59b294`（构建前后一致）。
- 输入hash：combined r752 json `00e74ae7f1897438b1ac1ee438d0eeae283a0e1f08920e2f885a65deb0d10326`；partial r752 json `d91da55282a6f0c4f9fc3c8fb8c7e3b2e45069ab8783901caf46804d587fd766`。
- r7 `snapshot_labels.csv` sha256 `287064380cf518b7e426c34b5abc741dd725205e6e1b1bee3cd86bd2ee2e2e55`（185810 bytes）；全目录7文件LF、0 CRLF；`SHA256SUMS.txt` 6/6 校验通过；SHA256SUMS自身sha256 `e429901744a92b39d71c34208b2b8ed551a217ef4d3d94e50090946b47e3cbf1`。

## 7. 文件

- 快照目录 `reports/real_ehs_blind_v2_snapshots/v20261220_kimi_ai_secondpass_candidate_r7`：`.gitattributes`, `README.md`, `ERRATA.md`, `AUTHORIZATION_DECISION.md`, `snapshot_labels.csv`, `snapshot_manifest.json`, `SHA256SUMS.txt`。
- 报告：`reports/fusion/blind_v2_kimi_ai_secondpass_snapshot_candidate_r7.md` 与 `.json`（本文件）。
- 旧r4/r5/r6及其他快照、gold、授权、默认配置未改。
