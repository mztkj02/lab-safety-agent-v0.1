# ERRATA: v2.2 (r3) 文档滞后 → 请用 v2.3 (r4)

- 记录：2026-12-19 17:41 +08:00；依据 `reports/fusion/bbox_reply_audit_r741.md`。
- **v2.2 (r3) 数据/哈希正确**（147行；human no26/partial8/yes9；merged yes96/partial25/no26；conflicts0；human_detail_missing0；source auth147 pending；is_gold=false）；但 r3 README/AUTHORIZATION_DECISION/manifest limitations 仍残留旧文案“7条缺detail / 0097 conflict_pending / 需确认0097”，与实际相反。按append-only规则不改r3已哈希文件；**新建 v2.3 (r4) corrected** `v20261219_provisional_human_override_r4/`，其manifest/README/AUTH文按真实状态生成，数据同r3；旧v2.0/v2.1/r2/r3全部保留。
- 另清理/标注历史元数据：a3_bbox_human_first_pass.* 标记历史首轮（见 a3_bbox_human_eval_first8）；confirmations顶层note/#19旧待定字段更新；A3 #19 notes补17:22终局、#34 approx注释变化。
- 结论：数据无变更；使用 v2.3/r4 为最新内部非金标快照；source授权/104 provisional未审/双标仲裁等限制不变。
