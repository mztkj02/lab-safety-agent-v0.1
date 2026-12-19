# blind_v2 AI二轮复核内部候选快照 r7（`v20261220_kimi_ai_secondpass_candidate_r7`）

- 生成：2026-12-20 01:18 +08:00；父快照 r6（`v20261220_kimi_ai_review_candidate_r6`），依据 `reports/fusion/kimi_blindv2_secondpass_combined_r752.json` + `kimi_blindv2_partial_secondpass_r752.json`。**AI二轮复核内部候选快照：不是人工金标、不是gold、不是协议冻结、不是验收、不是新授权**；不替代r6/r5，不改默认。
- 内容：**147行 × 62列**。r6 全部44列、147行**逐值保留**（43 human行原human字段不动；104行保留原provisional与首轮AI列）；仅在右侧追加18列 r7新列（Kimi最终AI字段、冲突/变更标记、`merged_*_v7`）。
- 覆盖：104/104 provisional-only 的 Kimi最终AI标签 **yes 17 / partial 9 / no 78**；首轮r750 yes12/partial43/no49，对43条首轮partial用二轮r752复核：**5→yes、29→no、9仍partial**。`kimi_ai_resolution`：first_pass_decided 61 / second_pass 34 / still_partial 9；`kimi_ai_second_pass_used` True43/False61；`kimi_ai_source_pass` first_pass_r750 61 / second_pass_r752 43。human 43不变（no26/partial8/yes9）。
- merged_v7（human43+AI104）：**yes 26 / partial 17 / no 104**；origin：human_wechat 43 / kimi_ai_visual_review_r750_r752 104。
- 冲突：最终AI vs provisional 状态冲突 **84/104**（一致20）；r6原 `kimi_ai_provisional_status_conflict`（首轮口径85/104）保留不动；冲突未人工仲裁；9条仍partial。
- **所有 is_gold/evaluation_eligible/freeze_eligible/blind_metric_eligible 仍=False；source authorization 147/147 pending；public_release_allowed=false；protocol_frozen_labels=false；model_run_count=0；104/147 human_reviewed=False。**
- 用途：内部工程测试、人审优先队列（9仍partial + 84冲突）、AI二轮证据审计；**禁止**用于盲测指标/验收/称人工gold；人工复核仍必须补齐（104人审/双标/仲裁/来源授权/冻结gold）。Kimi与provisional同属模型信号，非独立人工ground truth。
- 文件全LF；`SHA256SUMS.txt`覆盖除自身外6个文件；r6/r5/r4及其他快照未改。

r7 追加列：`kimi_ai_final_status`, `kimi_ai_final_risk_types`, `kimi_ai_final_active_heat`, `kimi_ai_resolution`, `kimi_ai_final_confidence`, `kimi_ai_final_evidence`, `kimi_ai_second_pass_used`, `kimi_ai_source_pass`, `kimi_ai_final_vs_provisional_status_conflict`, `kimi_ai_final_vs_provisional_risk_type_conflict`, `kimi_ai_final_vs_first_pass_status_changed`, `kimi_ai_final_vs_first_pass_risk_types_changed`, `merged_visual_status_v7`, `merged_status_origin_v7`, `merged_risk_type_v7`, `merged_risk_type_origin_v7`, `merged_evidence_v7`, `merged_evidence_origin_v7`。human行仅填 `merged_*_v7`（沿用human原值），Kimi最终/冲突列留空（AI未复核human行）。**命名说明**：r6原已存在首轮列 `kimi_ai_confidence`/`kimi_ai_evidence`（保持原值不动）；最终AI的置信度/证据追加为 `kimi_ai_final_confidence`/`kimi_ai_final_evidence`，避免重复列名，语义与 `kimi_ai_final_*` 一致。

详细说明见 `ERRATA.md`、`AUTHORIZATION_DECISION.md` 与 `reports/fusion/blind_v2_kimi_ai_secondpass_snapshot_candidate_r7.md`。
