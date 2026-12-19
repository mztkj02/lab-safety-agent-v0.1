# blind_v2 内部冻结快照 v20261219_provisional_human_override_r2

- 生成：2026-12-19T17:13:54+08:00；147行；`is_gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`。
- 用途：版本化留存“当前 provisional+人工覆盖”状态；不是最终盲测金标，不得用于最终准确率/验收结论。
- 行数：147；人工覆盖43（hard25 25 + no-label 22，去重43）；provisional-only104；0097 conflict_pending。
- 人工状态：见 snapshot_manifest.counts；缺失 human type/evidence 的 7 行见 human_detail_missing（保留空 human 字段，不冒充）。
- 来源授权：147 pending_permission；用户微信仅授权内部快照，不授权对外/再分发。
- 文件：snapshot_labels.csv, snapshot_manifest.json, AUTHORIZATION_DECISION.md, README.md, SHA256SUMS.txt。
- 不可变：旧版本只增不改；修改请新建版本目录。未运行任何模型。
