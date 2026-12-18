# P0 裁决链修复：focused 第二意见、R1/R2 默认与统一回写

- 日期：2026-12-19
- 分支：`1218noon`
- 触发：`focused_review_audit.md`（F1–F4）与 `pipeline_role_audit.md`
- 范围：`src/focused_review.py`、`src/evidence_rules.py`、`src/pipeline.py`、`configs/strategy_current.json`、对应测试；不跑 blind_v1、不接新模型 API

## 修复

### F1 focused_review 不得直接 confirmed
- `review_image` 命中仍保留原候选等级（用于人审），但最终只产出 `status="uncertain"`、`severity="uncertain"`、`needs_human_review=True`、`review_verdict="second_opinion"`、`rule_status="second_opinion"`。
- 每条 focused 结果带完整 `arbitration`：`selected_source="focused_second_opinion"`、`review_opinion.verdict="uncertain"`、`independent_verified=False`、明确原因“未经风险规则与统一仲裁，不得直接 confirmed”。
- evidence_chain 记录实际 provider/model/base_url（不记 Key），不再硬编码 `source="commandcode"`。
- 默认 `SAFETY_FOCUSED_DS_REVIEW` 仍为 off；需要第二意见时也必须走该 uncertain+人审通道。

### F2 R1/R2 默认显式开启并统一口径
- `configs/strategy_current.json` 的 `agents.review.evidence_rules` 从 `[]` 改为 `["R1","R2"]`。
- `evidence_rules.DEFAULT_RULES` 统一为 `("R1","R2")`；R3/R4/R5 需显式开启，避免模块默认与流水线默认不一致。
- pipeline fallback 使用 `DEFAULT_RULES`。
- 189 份既有 dev 报告 final findings 对 R1/R2 的只读影子显示：clean 57 confirmed、normal 6、real EHS 29 均无任何条目命中 R1/R2（affected=0），因此此次默认启用不改变这 189 份的既有判定；这是 dev 影子，不是新盲测。

### F3 证据规则降级回写统一仲裁
- `apply_rules` 命中时不再只改顶层：保留 `arbitration.input`，更新 `review_opinion`（verdict=uncertain, source=`evidence_rule:<R>`）、`selected_source="evidence_rule:<R>"`、`reason`，并写入 `post_arbitration.before/after`。
- 同步 `rule_status="uncertain"`（仅原本规则派生）、`confidence=min(原值,0.49)`、`needs_human_review=True`；非规则 finding 不冒充规则派生。
- pipeline 在证据规则降级后同步 `config.rule_findings` 快照的 status/severity/confidence/review_verdict/uncertainty/needs_human_review/rule_status/arbitration，避免“顶层 uncertain 但快照 confirmed”。

## 验证

- 定向：`tests/test_focused_review.py`、`tests/test_evidence_rules.py`、`tests/test_risk_rules_integration.py`、`tests/test_safety_agent.py` → 166 passed。
- 用既有 `focused_review_audit_probe.py` 对修复后代码复跑（输出在临时目录）：
  - 当前配置 `evidence_rules=["R1","R2"]`；`apply_rules` 默认 R1/R2 命中。
  - 原 RR-FLAMMABLE-HEAT-001 降级：status/severity/rule_status=uncertain，confidence=0.49，needs_human_review=True，arbitration.review_opinion.verdict=uncertain，selected_source=evidence_rule:R1。
  - `config.rule_findings` 快照同步 uncertain。
  - 全流程开启 R1/R2 后追加的 focused 条目为 uncertain/second_opinion，needs_human_review=True，arbitration 非空，无 confirmed 旁路。
- 后续全量回归在整合三路并行修复后统一报告。

## 剩余

- `evidence_recheck`、`ppe_zoom`、goggles veto（均默认关闭）的后置改判仍需统一写回审计；本批未动默认关闭路径。
- `PipelinePool` 配置缓存、设置接口 `********` 换端点 Key 守卫、GUI F-01/F-02 正由并行 Agent 修复。
- blind_v1 仍 FAIL；blind_v2 人工标签尚未收到，不能冻结或宣称风险验收达标。
