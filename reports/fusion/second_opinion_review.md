# 独立第二意见 shadow 引擎（task-26）

- 日期：2026-12-19
- 分支：`1218noon`，实现基线 `0a92a32`
- 范围：`src/second_opinion_review.py`、`tests/test_second_opinion_review.py`、本报告；**shadow-only、默认 off，不接默认 pipeline，不调模型/网络，不改原 finding 对象，不跑 blind_v1**

## 实现摘要

- `SECOND_OPINION_MODE = "shadow_only"`；纯函数、deepcopy：返回新的 `RiskFinding` 副本列表 + 每条 `evaluations`，不改输入。
- `should_trigger(finding, cfg)` 默认关闭；只有 `enabled` 显式为真才评估：
  - `trigger_on_uncertain` 默认 True（仅 uncertain 触发）；
  - 可选 `trigger_on_conflict`、`trigger_on_evidence_boundary`、`low_confidence_threshold`。
- `evaluate_second_opinion(findings, answers_by_id, *, independence, facts_evaluator=None, timeout=False, budget_exhausted=False)`：
  - 答案 `{verdict: confirm|downgrade|reject|uncertain, reason, facts?}`；也接受别名 confirmed/downgraded/rejected。
  - **只能弱化**：downgrade→`uncertain`/severity `uncertain`/confidence cap 0.49；reject→`rejected`/severity `uncertain`/confidence cap 0.20；confirm 仅维持原本 confirmed 的确定性结论；reject/downgrade 均可由同源/非独立第二意见给出，但**同源/未声明独立/非独立 confirm 一律 upgrade_blocked**，uncertain/rejected confirm 也 blocked。
  - `upgrade_blocked`：保持原状态/等级/confidence/audit 不变，只设 `review_verdict="upgrade_blocked"`、`needs_human_review=True`、写 `arbitration.upgrade_blocked` + `second_opinion.blocked_reasons`。
  - `facts-only`：不直接造 finding；必须 `facts_evaluator(finding_copy, facts)` 回调重入（返回候选 `{status,severity,confidence,evidence,rule_id}`）；候选升级（uncertain→confirmed、severity/confidence 提高）一律拦截；无回调/返回 None/空候选不采纳；回调异常走 fallback。
  - `timeout` / `budget_exhausted` / 缺答案 / 非法答案 / 回调异常：回退原状态、不改状态与等级，写 fallback 审计 `second_opinion:fallback` 并计 `fallback` / `failure_counts`；不调用回调。
  - 有效改动通过 `post_arbitration_audit.downgrade_with_audit` 或同构写回：保留 `arbitration.input`，写 `review_opinion`、`selected_source`（`second_opinion:independent` / `:non_independent` / `:facts_reentry` / `:fallback`）、`reason`、`post_arbitration.before/after`、`second_opinion`、`second_opinion_history`，并置 `needs_human_review`。
- `summarize_second_opinion(result)` 统计 `triggered / applied / upgrade_blocked / facts_reentered / fallback`。

## 测试

- `tests/test_second_opinion_review.py`：**17 passed in 0.24s**（Lead 在子 Agent 上下文耗尽后按实际模块接口补齐并验证）。
- 覆盖：默认 off；uncertain/conflict/evidence boundary/low-confidence 触发；downgrade/reject 写回与 confidence cap；同源 confirm 被拦；独立但 uncertain→confirm 仍被拦；原本 confirmed 的 confirm 维持状态；facts-only 回调重入采纳（降级）与升级拦截；无回调/None 候选不采纳；timeout/budget/缺答案/非法 verdict 回退；序列答案；不修改 inputs；summarize 计数。
- 原模块未改动（只写测试/报告）。

## 边界与未完成

- **未接 pipeline**：不会自动调用第二模型；需后续由执行器/`model_roles` 路由把触发结果交给 `evaluate_second_opinion`，并由 Lead 用 dev shadow 验证。
- 独立性的密码学/凭据证明不在本模块职责；`independence` 由调用方/roles 注册表提供。
- 尚未真实双模型 A/B；不宣称增量召回或 ΔFPR。
- blind_v1 仍 FAIL；blind_v2 人工标签/授权仍待；shelf HOLD 不变。

## 后续可接活清单

1. 把 `model_roles` 的 roles/预算/熔断与 `second_opinion_review` 接到 shadow 执行器（默认 off，仅 evals，不改变主报告状态）。
2. 在 189 dev 报告上运行触发率影子（见 task-27 产物）并选择少量 uncertain 做真实第二意见 A/B（仅 dev，不碰 blind_v1）。
3. 人工审阅第二意见审计样例，确认同源/非独立拦截符合安全边界。
4. 增加 facts_evaluator 适配真实 `risk_rules.evaluate_risk` 的桥接层单测（独立文件/任务）。
