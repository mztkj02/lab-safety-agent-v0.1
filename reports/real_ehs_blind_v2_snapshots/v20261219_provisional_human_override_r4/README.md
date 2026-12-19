# blind_v2 内部冻结快照 v20261219_provisional_human_override_r4

- 生成：2026-12-19T17:40:58+08:00；147行；`is_gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`。
- 用途：版本化留存“当前 provisional+人工覆盖”状态；不是最终盲测金标，不得用于最终准确率/验收结论。
- 行数：147；人工覆盖43（hard25 25 + no-label 22，去重43）；provisional-only104；human-status conflicts=0（0097已裁：no_label partial）。
- 人工状态：见 snapshot_manifest.counts；human_detail_missing=0（如>0见human_detail_missing，保留空human字段不冒充；本版若为0表示17条yes/partial均已有human type+evidence）。
- 来源授权：147 pending_permission；用户微信仅授权内部快照，不授权对外/再分发。
- 文件：snapshot_labels.csv, snapshot_manifest.json, AUTHORIZATION_DECISION.md, README.md, SHA256SUMS.txt。
- 不可变：旧版本只增不改；修改请新建版本目录。未运行任何模型。
