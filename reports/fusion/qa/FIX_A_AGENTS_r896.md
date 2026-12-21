# FIX_A_AGENTS_r896 — 修复 A-01 / A-02 / A-03 / A-04

- 日期：2026-12-21（Asia/Shanghai）
- 执行：audit-agents（按 lead 的 `[接活·修复]` 指令）
- 范围：**只改** `src/agents.py`，新增 `tests/test_agents_r896_fixes.py`。**未动** `src/risk_policy_gate.py`、`src/risk_policy_profile.py`、`src/risk_rules.py`（A-05/A-06 归 audit-rules）；未 commit、未重启、未删数据、未打印 key、未联网调模型。
- 过程：先写 14 个离线回归测试并在未改代码前运行，**13 failed in 0.26s**（第 14 个是修复过程中补充的合并去重单测）；修改后 `tests\test_agents_r896_fixes.py` **14 passed in 0.24s**。
- 相关回归汇总：**821 passed in 15.77s**（13 个测试文件，含新增回归）。原始输出：`reports\fusion\qa\fix_a_agents_r896_pytest.txt`。

## 改动文件

| 文件 | 改动 |
|---|---|
| `src/agents.py` | 四组最小修复；净增 148 行、删 15 行（git diff --stat：163 行变更） |
| `tests/test_agents_r896_fixes.py` | 新增 14 个回归（A-01×2、A-02×1、A-03×2、A-04×9） |
| `reports\fusion\qa\fix_a_agents_r896_pytest.txt` | 最终 pytest 原始输出 |
| `reports\fusion\qa\FIX_A_AGENTS_r896.md` | 本报告 |

## A-01（P0）crop 工具复检清空既有 facts

**修法**
- `PerceptionAgent` 新增 `_fact_row_key` / `_merge_fact_rows` / `_merge_facts_after_tool`（`src/agents.py:956-1046`）。crop 第二轮返回 `followed` 后，不再 `facts = self._facts_from_result(followed, ...)` 覆盖，而是先 `followed_facts = ...`，再 `facts = self._merge_facts_after_tool(facts, followed_facts)`（`src/agents.py:1179-1185`），然后重算规则。
- 合并规则：`items` 按 id、`relations` 按 left→right、`ppe_checks` 按 person_id/id、`reagent_checks` 按 item_id+check_type、spills/obstructions 按 id；新结果同身份的非空字段覆盖旧字段，新结果缺失的字段保留；不同身份追加；没有身份的行用规范化 JSON 兜底，避免整份重答产生重复 finding 行。`zones` 取并集；`scene_description` 旧+“局部复核：”+新；`inventory` 保留已有；`reagent_rechecked` 仅 OR 保留旧的可信值。
- 新增 conflict 提示“局部复核结果已合并进既有结构化事实”，不再静默覆盖。

**测试**
- `test_a01_crop_followup_keeps_prior_confirmed_risk_and_facts`：首轮 confirmed 0.8 的 `ppe_missing` + crop_region 请求；第二轮只返回不含 ppe 的最小 JSON。修复前最终没有 ppe finding（facts 中 ppe_checks=0）；修复后仍为 confirmed 0.8，且 ppe_checks 只有 1 行、tool_calls=1。
- `test_a01_merge_after_tool_dedupes_by_identity_and_keeps_old_fields`：验证同身份去重、新值覆盖、旧字段保留、zones 合并、描述保留。

## A-02（P1）规则已 rejected 被复核当新冲突

**修法**
- `EvidenceReviewAgent.run` 在 reject 分支前记录 `already_rejected = item.status == "rejected"`（`src/agents.py:2008`）。若复核也判 rejected：保留 `status=rejected` 和 `review_verdict`，但**不写** `disagreement`、`uncertainty` 的“复核判定为误报”、**不置** `needs_human_review`、**不** `disagreements += 1`、**不** append `[冲突]`。只有“原本非 rejected、复核首次驳回”才走原人工确认分支。
- `_finalize_rule_arbitration`（`src/agents.py:1857-1862`）对 `before.status == "rejected"` 的 verdict=rejected 写“复核维持确定性规则已驳回的结论，无新分歧”，不再写“调度采纳复核驳回”。
- 原有“复核把 confirmed/uncertain 首次驳回”的测试（`test_optional_vision_review_really_runs_and_can_reject`，断言“调度采纳复核驳回”）保持通过。

**测试**
- `test_a02_already_rejected_rule_finding_is_agreement_not_new_conflict`：规则派生 rejected + 默认 `review.use_llm=False` → `status=rejected`、`needs_human_review=False`、`disagreement=""`、trace 无 `[冲突]`。修复前 none 成立。

## A-03（P1）reagent_rechecked 被任意 truthy followup 置真

**修法**
- `_inspect_once` 返回模型 JSON 时复制后剥离 `reagent_rechecked`（`src/agents.py:402-407`），模型不能再自己声明“已复核”。
- 补漏分支（`src/agents.py:1145-1153`）：仅当 `followup` 经 `_facts_from_result` 解析后至少有一条通过 `_usable_precheck(row, {"label","reagent"})` 的 `reagent_checks` 行，才设置 `result["reagent_rechecked"] = True`；没有有效试剂复核行的 truthy 响应（如只有 scene_description）不再放行。
- 异常恢复分支（`src/agents.py:1200-1207`）：`dict(retry)` 后 pop 掉模型携带的 `reagent_rechecked`；先 `_facts_from_result`，确认 facts 中有可用 reagent_checks 才同时置 `result/facts["reagent_rechecked"]=True`。无有效行时保持 False。

**测试**
- `test_a03_truthy_followup_without_reagent_checks_does_not_set_rechecked`：两个试剂瓶、一个 label_region_visible=False 的标签缺失触发 reagent 任务，补漏只返回 `{"scene_description":"补充完成"}` → 仍 uncertain、flag 不为 True。修复前被置 True 且 confirmed。
- `test_a03_model_supplied_reagent_rechecked_is_not_trusted`：初始模型 JSON 自带 `reagent_rechecked: true`，无有效补漏 → 仍 uncertain、flag 不为 True。修复前 confirmed。

## A-04（P1）LLM severity 无白名单

**修法**
- 新增 `_VALID_SEVERITIES = {"low","medium","high","uncertain"}` 与 `_valid_severity(value)`（只接受这四个 str，`src/agents.py:1882-1887`）；`_severity_rank` 对非 str 返回 3，不再因 list/dict 的 `dict.get` 抛 TypeError。
- 复核分支（`src/agents.py:2029-2035`）：proposed 必须是合法 str 且 rank 更低才覆盖 severity；非法值忽略并追加一条 conflict，不再把 high 改成 critical。
- legacy 分析分支（`src/agents.py:1643-1650`）：`raw_severity` 只有合法才采用；否则回退到合法默认 severity（default 不合法则 uncertain），并记录“分析 Agent 返回非法 severity，已回退默认等级”。

**测试（9 个）**
- `test_a04_review_invalid_severity_is_ignored` 参数化 `critical` / `严重` / `["high"]` / `{"level":"high"}` / `7`：修复前分别造成非法等级落地或 TypeError，修复后均保持 `high` 且 status=confirmed，不抛异常。
- `test_a04_legacy_analysis_invalid_severity_falls_back_to_default` 参数化同四类非法值：修复前 severity 是原非法对象，修复后回退 `uncertain`。

## 回归命令与结果

```
python -m pytest tests\test_agents_r896_fixes.py \
  tests\test_risk_rules_integration.py tests\test_safety_agent.py \
  tests\test_risk_rules.py tests\test_sensor_fusion_integration.py \
  tests\test_risk_policy_gate.py tests\test_risk_policy_profile.py \
  tests\test_wiring_mainpath_r884.py tests\test_mainpath_orchestrator_r788.py \
  tests\test_evidence_rules.py tests\test_review_loop_r788.py \
  tests\test_focused_review.py tests\test_a4_union_review.py -q --color=no
```

原始输出（`reports\fusion\qa\fix_a_agents_r896_pytest.txt`）末行：**821 passed in 15.77s**，exit=0。

## 边界与未做

- A-05 / A-06（policy gate / profile）按要求未改，仍由 audit-rules 线修。
- 本轮未改 A-07–A-11（P2），也未新增其它模块修改。
- 未运行全仓库 pytest（其它线正在并发改 server/model/profiles 等，避免把无关在途变更算进本次回归）；已跑与 agents / rules / review / sensor / mainpath 直接相关的 13 个测试文件全通过。
