# shelf 快通道审计字段实现（task-11）

- 日期：2026-12-18
- 分支：`1218noon`；实现基线：`af36f39`（Kimi 子 Agent 429 后由 lead 接管完成）
- 实现范围（lead 扩展写范围，已同步共享任务板）：`src/risk_rules.py`、`src/models.py`、`src/agents.py`、`tests/test_risk_rules.py`、`tests/test_risk_rules_integration.py`、本报告、`scripts/shelf_audit_shadow.py`、`reports/fusion/shelf_audit_implementation_shadow.json`

## 实现内容

1. **只在真实命中 shelf 可见区域例外且规范化 checked=false 时加审计字段**（`src/risk_rules.py::_reagent_rule`）：
   - `fastpath="shelf_visible_region"`
   - `label_check_complete=false`（JSON boolean）
   - `needs_human_review=true`
   - `human_review_reason="shelf_fastpath_incomplete_label_check"`
   - 固定 `human_review_prompt`（明确“此人审标记不改变本次 confirmed”）
   - `evidence_caveat="visible_region_only_not_full_label_or_storage_mechanism_proof"`
   - `status=confirmed / severity=medium / confidence=原值 / evidence 原文 / rule_id=RR-REAGENT-LABEL-001 / recommendation` 全部不变。
   - 审计只在最终输出的 `primary` 候选就是那次 shelf-confirmed label candidate 时附加；若它因“未确认试剂”身份门降为 uncertain、或有更高优先级 confirmed 候选，不附加。
   - `label_check_complete=true`（或 `all_sides_checked=true`）的常规 shelf confirmed 不加审计字段（按设计 A0）。
   - 若后续 `evaluate_risk` 因易燃近热合并把该 confirmed 降为 uncertain，会移除本次新增的审计顶层字段与审计 chain，并恢复 `needs_human_review=false`（保持与旧实现一致，避免 clean/normal 出现非预期审计 diff）。
2. **新增第三段 evidence_chain**（`fact="shelf 快通道审计"`，`source="deterministic_rules"`）：
   `fastpath / label_check_complete=false / placement=shelf / label_region_visible=true / ghs_visible=false / label_confidence / linkage / precheck_item_id / linked_item_id / review_required=true / decision_effect="audit_only"`。
   - attached item：`linkage="attached_item"`，`precheck_item_id` 与 `linked_item_id` 均为该 item id。
   - 孤立预检升格的伪容器：`linkage="orphan_adopted"`，`precheck_item_id` 为原预检行 **item_id**（`ehs_023` 为 `"1"`），`linked_item_id=null`；`instance_id` 保留伪容器 id。
   - 原“容器”“逐容器标签预检查”两段 chain 原样保留。
3. **溯源标记**：`_link_reagent_checks` 在挂接 label checks 时记录 `_label_precheck_item_id`；`_adopt_orphan_reagent_checks` 给伪容器打 `_orphan_adopted=true` 并记录原预检 id。仅为审计溯源，不参与规则判定，不进 finding 顶层输出。
4. **传播**（为了不让审计字段只活在中间结果）：
   - `src/models.py::RiskFinding` 新增可选字段：`fastpath`、`label_check_complete`、`human_review_reason`、`human_review_prompt`、`evidence_caveat`（均带默认值，不影响旧 finding 构造与序列化 round-trip）。
   - `src/agents.py::_run_rule_candidates` 把上述字段从规则候选复制到 `RiskFinding`；`needs_human_review` 仅对 shelf 快通道行保留 True（其它行保持原来的默认 False，不改变既有语义）。
   - `_rule_arbitration_input` 快照追加这五个字段与 `needs_human_review`，让 `finding.arbitration["input"]` 也能审计；
   - `_clone_finding` 走 `to_dict()/from_dict`，新字段自动随复核克隆保留；`arbitrate_findings` 用 deepcopy 保留顶层审计字段与链。

## 测试

- 新增 `tests/test_risk_rules.py` 23 项（attached 正例、OCR 三态非门、checked=true/all_sides_checked=true 对照、8 类负例、orphan 正例、5 类 orphan 负例、仲裁保留、易燃降级剥离、RiskFinding round-trip）。
- 新增 `tests/test_risk_rules_integration.py::test_shelf_fastpath_audit_fields_survive_risk_agent_and_review`：`RiskAnalysisAgent` → `EvidenceReviewAgent` 后 `status=confirmed` 且审计字段、`arbitration.input.fastpath`、审计 chain 均保留。
- 全量：**898 passed, 2 skipped, 2 xfailed, 3 warnings**（skip 仍为 task-7 文件 symlink 权限项）。
- `git diff --check` 通过。

## 189 份既有 dev 影子（脚本 `scripts/shelf_audit_shadow.py`）

对 `af36f39:src/risk_rules.py` 与新实现逐样本 `evaluate_risk` 对比：`decision_changed` 口径 = `risk_type/rule_id/matched_rule_ids/status/severity/confidence/evidence/location/uncertainty/recommendation/source_image/instance_id` 投影；`audit_changed` = 审计顶层字段/审计 chain/needs_human_review。

| 组 | 报告数 | decision_changed | audit_changed | confirmed 数 |
|---|---:|---:|---:|---|
| clean 140 | 140 | **0** | **0** | 35 → 35 |
| normal30 | 30 | **0** | **0** | 6 → 6 |
| real EHS final2 | 19 | **0** | **1**（仅 ehs_023） | 14 → 14 |
| 合计 | 189 | **0** | **1** | 不变 |

因此 real EHS sample-level 保持 TP=19/FN=0、reagent TP=4/FN=0。`ehs_023` 输出仍 `RR-REAGENT-LABEL-001 confirmed medium 1.0`，新增 `fastpath=shelf_visible_region`、`label_check_complete=false`、`needs_human_review=true`；审计链 `orphan_adopted / precheck_item_id="1" / linked_item_id=null`。这是既有 dev 的离线重放，不是新盲测结果。

## 回滚

本次只加审计字段/传播字段，没有删除 shelf 快通道、没有加 `checked/ocr_complete` 硬门、没有扩 placement 或降 0.9 阈值、未跑/未调 `blind_v1`。若需回滚，仅回滚本实现提交（恢复上述文件的改动即可）；`af36f39` 的规则行为在无审计模式下等价于新代码 `decision_changed=0`。

## 后续可接活清单

1. 把 shelf 审计字段接入人审队列展示（UI 是否显示 fastpath 原因码，属于独立任务；不改变 confirmed）。
2. 继续 task-12 storage sidecar 设计与后续 additive shadow（本轮 lead 已补设计）。
3. task-7 有权限环境复验 file symlink 边界。
4. 仍不可直接退役 shelf：需要 storage 实现 + additive shadow + atomic-cutover 全门通过。
