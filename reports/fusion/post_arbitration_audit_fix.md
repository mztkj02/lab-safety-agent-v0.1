# 后置裁决统一审计写回（task-22 候选 / round651）

- 日期：2026-12-19
- 分支：`1218noon`
- 触发：`pipeline_role_audit.md` 指出仲裁后 evidence_recheck、ppe_zoom、goggles veto、跨帧时间融合可改判而不回写 `arbitration`。
- 新增：`src/post_arbitration_audit.py`、`tests/test_post_arbitration_audit.py`；修改：`src/agents.py`、`src/pipeline.py`、`tests/test_risk_rules_integration.py`

## 实现

新增三个最小助手（只写审计与状态一致性，不改变业务判定条件）：

1. `downgrade_with_audit(finding, source, reason, review_verdict, confidence_cap, append_uncertainty)`
   - 统一把 finding 降为 uncertain，写 `needs_human_review=True`、`confidence` 上限、`rule_status`（若原本为规则派生）、`review_verdict`、uncertainty 说明；
   - 保留已有 `arbitration.input`（缺失时从改判前 finding 快照生成，并从 rule_ids 补 rule_id）；
   - 更新 `review_opinion={verdict:uncertain, reason, source}`、`selected_source=source`、`reason`，写 `post_arbitration.before/after`。
2. `ensure_post_arbitration_audit(finding, source, action, reason)`
   - 为仲裁后新增 finding 补 `arbitration`；已有完整 review opinion / selected_source / reason 时不覆盖原结论，只补 `post_arbitration` 记录。
3. `annotate_post_arbitration(finding, source, action, reason, before)`
   - 对不改状态的调整（持续出现置信度加成）只追加审计，不改变 status/severity/confidence。

## 接入点（均为既有行为，仅补写回）

- `evidence_recheck`（默认 off）：降级改走 `downgrade_with_audit(source="evidence_recheck", review_verdict="recheck_rejected")`，保留原 confidence。
- `pipeline` 的 `ppe_zoom` 重入规则：新增/替换的规则 finding 经 `ensure_post_arbitration_audit(source="ppe_zoom:rule_reentry")`。
- `pipeline` 的 `ppe_zoom` 无规则事实时的第二意见：补 `arbitration`，`source="ppe_zoom:second_opinion"`，状态仍为 uncertain，并 `needs_human_review=True`。
- `pipeline` 的 `goggles_detected_veto`：降级走 `downgrade_with_audit(source="goggles_detected_veto", review_verdict="goggles_detected_veto", confidence_cap=0.49)`。
- `_temporal_fuse`：单帧瞬时 `confirmed→uncertain` 走 `downgrade_with_audit(source="temporal_fusion:transient")` 并写 before（原状态/原 confidence）；持续出现 `persistence>=0.5` 的 `+0.05` 置信度加成走 `annotate_post_arbitration(source="temporal_fusion:persistent")`，不改状态。

## 测试

- 新增 `tests/test_post_arbitration_audit.py` 6 项：助手直接测试、evidence_recheck 降级写回、瞬时降级写回、持续加成审计、已有 review 不被覆盖。
- 新增 `tests/test_risk_rules_integration.py` 2 项真实 pipeline 路径：goggles veto 降级写回；ppe_zoom 重入规则带审计。
- 定向 8 项新测试通过；全量 **1044 passed / 2 skipped / 2 xfailed / 3 warnings**。
- 未跑 blind_v1、未调用真实模型 API。

## 边界

- 仅覆盖上述后置路径；sensor fusion、forecast、temporal 重复画面说明文本不属于风险改判，未强行写入 arbitration。
- `evidence_recheck`、`ppe_zoom`、goggles veto 默认仍关闭，判定与默认路径不变；视频跨帧融合默认开启，但 189 份单帧 dev 报告不触发。
- blind_v1 仍 FAIL、整体风险验收 NO-GO、blind_v2 仍需人工标签/授权。

## 后续可接活清单

1. 复核后置审计 helper 与其余 optional post-processing 的覆盖完整性（sensor fusion / forecast 只读审计）。
2. 结题材料制作：PDF 结题报告、PPT、真实演示截图。
3. task-7 有文件 symlink 权限环境复验。
4. blind_v2 人工判决回填与冻结（需用户/授权）。
