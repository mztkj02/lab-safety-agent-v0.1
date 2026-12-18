# blind_v2 Kimi Code 第三方仲裁汇总

- 输入：blinded candidate v2，147 张；首标/二标逐行一致 42 张，争议 105 张。
- 第三方：Kimi Code `kimi-for-coding`，只看原图，按固定 prompt 判 `yes/partial/no`，未读取首标/二标理由。
- 完成度：**105/105 争议已返回结构化结果**。
- 结果分布（105 条争议）：yes 50 / partial 33 / no 22。
- 与首标一致：55/105；与二标一致：25/105（exact 3-class）。说明争议不是简单“第一标对”或“第二标对”。
- 临时合并状态（147 张，非 gold）：首二标一致的 42 张 + Kimi 对 105 条的第三方结果 → yes 89 / partial 36 / no 22。
- Kimi 输出字段：visual_status / risk_type / evidence_visual / location / confidence。

## 证据边界（必须保留）

1. Kimi 是第三方模型仲裁，不是人类金标；不能直接把 provisional 标签冻结成 gold。
2. 原始首标/二标盲态存在局限（二标在锁定前收到过聚合统计，见 pre_annotation_audit.json）。
3. 所有来源目前 authorization_status = pending_permission、freeze_eligible = false；**不能冻结，也不能拿 provisional labels 当盲测结果**。
4. 下一步：人工复核 Kimi 与首/二标三方分歧最大的样本、补授权，再决定是否能冻结为 blind_v2 gold。
