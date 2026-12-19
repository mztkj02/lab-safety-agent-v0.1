# blind_v2 AI视觉复核内部候选快照 r6（`v20261220_kimi_ai_review_candidate_r6`）

- 生成：2026-12-20 00:55 +08:00；基于 canonical r5（147行，LF）；**AI复核内部候选，不是人工gold、不是协议冻结gold、不是验收、不是新授权**；不替代r5。
- 内容：原r5的28列与147行**全部保留**（43 human行原字段不动，104 provisional原字段保留）；追加 `human_reviewed`、`kimi_ai_*`、`merged_*_v6` 列。
- 覆盖：104/104 provisional-only 由 Kimi K3.1 Pro AI视觉复核（r750 combined）：**yes 12 / partial 43 / no 49**；human 43不变（no26/partial8/yes9）。
- merged_v6：yes 21 / partial 51 / no 75；origin: {'human_wechat': 43, 'kimi_ai_visual_review': 104}。
- provisional vs Kimi AI 状态冲突：**85/104**（一致19）；原provisional列保留，冲突未人工仲裁。
- **所有 is_gold/evaluation_eligible/freeze_eligible/blind_metric_eligible 仍=False；source authorization 147/147 pending；public_release_allowed=false；protocol_frozen_labels=false；model_run_count=0。**
- 用途：内部工程测试、人审优先队列（partial43/冲突85）、AI证据审计；**禁止**用于盲测指标/验收/称人工gold；人工复核仍必须补齐（104人审/双标/仲裁/来源授权/冻结gold）。
- 文件全LF；`SHA256SUMS.txt`覆盖除自身外6个文件；旧r4/r5及其他快照未改。

详细说明见 `ERRATA.md`、`AUTHORIZATION_DECISION.md` 与 `reports/fusion/blind_v2_kimi_ai_snapshot_candidate_r6.md`。
