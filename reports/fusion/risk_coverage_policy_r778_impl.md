# 覆盖缺口降级策略实现 r778（coverage-gap abstain→human review）

- 用户说没有七类图、回“继续加油”→按已说明的诚实降级执行。
- config：`config/risk_coverage_policy_r778.json`
  - covered：reagent_management；covered_weak：flammable_near_heat、spill_or_obstruction、packaging_damage（auto_positive_allowed=true）
  - policy_waived：ppe_missing（由r773高危开关控制；存在时auto allowed）
  - **coverage_gap：food_or_drink、container_bulging → auto_positive_allowed=false, action=human_review_abstain**
  - unmapped类型→human_review；synthetic allowed_as_real_gold=false。
- 模块：`src/risk_coverage_policy.py`（纯函数，不改输入）；server `/api/analyze`在PPE豁免后调用：
  - findngs加 `coverage_status`/`auto_decision_allowed`/`coverage_gap`/`coverage_action`/`needs_human_review=true`/`abstain_reason`
  - payload加 `risk_coverage_policy`、`coverage_gap_findings`、`coverage_gap_count`、`coverage_gap_flagged`、`auto_decision_allowed_count`；summary同步`needs_human_review`/`coverage_gap_count`/`auto_decision_allowed_count`。
  - **不删除finding**；不自动把gap类当真/告警；只有用户人工复核可推进。
- 测试：`tests/test_risk_coverage_policy.py` 5 passed（unit+server集成）；全量 **2405 passed / 2 skipped / 2 xfailed**。
- 边界：这是覆盖缺口降级（不宣称自动检测food/bulging）；不是验收；合成图仍只可demo/training augmentation，不能当真实金标/验收。待更多真实授权数据后可解除gap并重新预注册评估。
