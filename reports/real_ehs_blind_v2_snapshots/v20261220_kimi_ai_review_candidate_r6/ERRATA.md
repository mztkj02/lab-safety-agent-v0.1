# ERRATA：r6 = r5 + Kimi AI复核候选（非gold；仅追加列）

- 依据：r750 Kimi AI复核104条provisional-only（A/B/C合并，`kimi_blindv2_provisional_review_r750_combined.json`）与用户授权Kimi图像复核。
- 范围：r6目录是**新增候选快照**，不修改r5/r4；r5的147行×28列值全部保留；r6仅在右侧追加列。
- 43 human行：`human_visual_status/human_risk_type/human_evidence_visual/human_reviewer/human_reviewed_at`等原值不动；`human_reviewed=True`仅这43行。
- 104 provisional-only行：`human_reviewed=False`；`kimi_ai_visual_status`等来自Kimi AI视觉复核；`merged_visual_status_v6`=Kimi AI状态；`merged_status_origin_v6='kimi_ai_visual_review'`；**不是人工确认**。
- 状态冲突：provisional_status vs Kimi AI：85/104不一致（19/104一致）；原provisional_status/risk_type保留在原始列；`kimi_ai_provisional_status_conflict`标记True/False；冲突尚未人工仲裁。
- 授权/gold：source_authorization_status 147 pending；snapshot_authorization保持internal_snapshot_only；is_gold=false; evaluation_eligible=false; freeze_eligible=false; blind_metric_eligible=false；未产生frozen_labels/freeze_manifest；不得用于验收/盲测指标。
- Kimi AI复核非人工金标；Kimi与provisional同属模型信号，不是独立人工ground truth。
