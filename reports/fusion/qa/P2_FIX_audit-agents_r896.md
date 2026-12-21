# P2_FIX_audit-agents_r896 — A-08 / A-10 / A-11 + A-07、A-09（二轮 handoff）逐条处置

- 日期：2026-12-22（Asia/Shanghai）
- 执行：audit-agents（`[接活] p2-audit-agents`）
- 写范围：`src/agents.py`、`src/risk_policy_gate.py`、新增 `tests/test_p2_agents_r896.py`；未 commit、未重启、未删数据、未打印 key；pytest 未设置 `PYTHONIOENCODING`。
- 原 3 条全部有处置：**fixed 2（A-08、A-10）+ already_fixed 1（A-11）**。另 **audit-w3-bridge 于 2026-12-22 交来 A-07 跨文件 handoff**，已按同一规则先红后修并关闭（fixed）；**随后 audit-pipeline 的 A-09 二轮 handoff 也转回本轮**，同样先红后修并关闭（fixed）。p2_status.json 已追加 A-07、A-09 两条；无 `wontfix`、无未决 handoff。

## 总表

| ID | 状态 | 处置 | 关键位置 | 测试 |
|---|---|---|---|---|
| A-08 | fixed | 障碍物不确定占位同步写入 result；后续有真实 obstruction 时移除占位 | `src/agents.py:920-940, 963-971, 1042-1047` | `tests/test_p2_agents_r896.py`（2 条） + 既有 |
| A-10 | fixed | `--show-policy-hash` 真打印有效 hash 并退出，不再强制 `--candidate-json` | `src/risk_policy_gate.py:438-447` | `tests/test_p2_agents_r896.py`（2 条） |
| A-11 | already_fixed | 前序 fix-ux05-agents-r896 已区分 skipped_not_enabled 与真实失败；本轮复测确认 | `src/agents.py:1540-1610, 1706-1717, 1791-1802, 1863-1927` | `tests/test_ux05_agents_llm_status.py`（13 条） |
| A-07 | fixed | **handoff 自 audit-w3-bridge**：`_rule_cache` 由 `risk_type` 改为 `(risk_type, evidence_key)`，同类不同 evidence 不再复用规则 | `src/agents.py:1657, 1667-1673` | `tests/test_p2_agents_r896.py::test_a07_rule_cache_key_distinguishes_evidence` |
| A-09 | fixed | **二轮 handoff 自 audit-pipeline**：legacy `_ppe_check` 不再被 `registry is not None` 挡住；`plan_tools=True` 且开关开就执行，registry 缺失退化到独立 PPE 预检 | `src/agents.py:1343-1366` | `tests/test_p2_agents_r896.py`（A-09 3 条） |

## A-07（fixed，handoff 自 audit-w3-bridge）规则缓存键只按 risk_type

**来路**：原 `code_audit_r896_agents` 的 A-07（P2）；P2_TRIAGE 主表把 A-07 放在 `## audit-w3-bridge` 的交接项里，lead 于 2026-12-22 明确转回本轮（agents.py 为 audit-agents 唯一写范围），按 handoff 处理而非丢单。

**根因**：`RiskAnalysisAgent._collect_context` 的 `_rule_cache` 只用 `risk_type` 做键，而 `rule_retriever.retrieve_for_finding(risk_type, evidence)` 在规则直配不足时会把 evidence 拼进检索文本（`src/tools.py:92`）。同帧同 risk_type 的第二条候选会复用第一条的补充规则、`default_severity/recommendation` 与 `rule_ids`。

**修法（`src/agents.py:1657, 1667-1673`）**

```python
self._rule_cache: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
...
evidence_key = evidence if isinstance(evidence, str) else json.dumps(
    evidence, ensure_ascii=False, sort_keys=True, default=str,
)
cache_key = (risk_type, evidence_key)
```

- evidence 为 str 时键即 `(risk_type, evidence)`；非 str 用排序 JSON 归一，避免 dict/list 不可哈希。相同 evidence 仍命中缓存（同一次分析内不重复检索）。未改 `src/tools.py`。

**先红 → 修后**：新增 `tests/test_p2_agents_r896.py::test_a07_rule_cache_key_distinguishes_evidence`，用 `_EvidenceRetriever` 记录调用并让不同 evidence 返回不同规则；修复前运行该用例 `1 failed`（`len(retriever.calls)` 为 1 而非 2，right 拿到 left 的 `default_severity=high`），修复后通过；同 evidence 复调仍只 1 次调用（总 2 次）。

## A-09（fixed，二轮 handoff 自 audit-pipeline）legacy PPE 预检查被工具注册表开关连带跳过

**来路**：原 `code_audit_r896_agents` 的 A-09（P2）；`audit-pipeline` 的 P2 处置发现该修在 `src/agents.py`（audit-agents 唯一写范围），按 lead 的 `[P2 handoff 第二轮 · A-09]` 转回本轮。A-07 已完成，未重做。

**根因**：`_run_legacy` 的可选 LLM 级联里，独立逐人 PPE 预检查 `_ppe_check(image_path)` 原本位于 `if self.plan_tools and self.registry is not None:` 块内。pipeline 在 `use_agent_tools=false` 时传 `registry=None`，于是即便 `perception.ppe_check=true` 也进入不了该块，PPE 预检查被静默跳过（`last_verified` 为空、无 `task="ppe_check"` 调用）。

**修法**（`src/agents.py:1343-1366`）

```python
if self.plan_tools:
    if self.registry is not None:
        ... 原 _plan_tools / execute_all / prompt 附加逻辑不变 ...
    # PPE 预检查本身不是工具：registry 缺失（use_agent_tools=false）时
    # 仍应受 plan_tools + _ppe_check_enabled 约束，不能随工具一起被静默跳过。
    if not ppe_note and _ppe_check_enabled(self.strategy):
        ppe_note = self._ppe_check(image_path)
    if ppe_note:
        self.last_verified = ppe_note
        prompt = prompt + "\n\n" + ppe_note
```

- `_plan_tools` 的 registry 存在时合并优化（一次拿工具决策 + PPE 事实）保留；`registry is None` 时不再进入 `_plan_tools`（其 assert 仍成立），改为调用独立 `_ppe_check`。
- 仍受两个条件约束：`self.plan_tools` 为 True，且 `_ppe_check_enabled(self.strategy)` 为 True（环境变量 `SAFETY_PPE_CHECK` 覆盖语义不变）。
- 未改 `pipeline.py` / `toolkit.py` / 其它 owner 文件。

**先红 → 修后**

- 新增 `tests/test_p2_agents_r896.py::test_a09_legacy_ppe_check_runs_without_registry`：`combined_precheck=false, ppe_check=true, registry=None, plan_tools=True` → 断言 `"ppe_check" in llm.tasks`、`last_verified` 非空且含“未戴护目镜”、随后 perception prompt 带 PPE 事实。修复前该用例 `1 failed`（tasks 只有 `['perception']`）；修复后通过。
- 负向守卫 `test_a09_ppe_check_false_does_not_call`（ppe_check=false 不调用）与 `test_a09_ppe_check_still_requires_plan_tools`（plan_tools=false 不调用）修复前后均通过，确保没有越过条件。
- `tests/test_p2_agents_r896.py` 修复后 **8 passed**（A-08×2、A-10×2、A-07×1、A-09×3）。

## A-08（fixed）障碍物不确定占位后续合并丢失

**根因（审计）**：`_retain_obstruction_uncertainty(result, facts)` 只往 `facts["obstructions"]` 追加 `validation_error="missing_obstruction_precheck"` 的占位；之后任一 `_inspect_missing` 成功返回（truthy）都会走 `result = _merge_precheck_results(result, followup)` → `facts = _facts_from_result(result, ...)`，从没有占位的 `result` 重建 facts，于是 uncertain 候选被静默删掉。

**修法**

1. `_retain_obstruction_uncertainty`：在 append 到 facts 的同一分支，把同一个占位（深拷贝）同步写入 `result["obstructions"]`；若 result 的 obstructions 不是 list 先归一为 `[]`；按 id 去重避免重复追加（`src/agents.py:920-940`）。
2. `_merge_precheck_results`：如果 `followup` 的 `obstructions` / `obstruction_checks` / `path_obstructions` 任一非空，则从合并结果的对应列表过滤掉 `validation_error == "missing_obstruction_precheck"` 的旧占位，避免“占位 + 真实障碍物”并存（`src/agents.py:963-971`）。
3. `_merge_facts_after_tool`（crop 工具复检合并）：当 `current["obstructions"]` 非空时同样清掉旧占位（`src/agents.py:1042-1047`）。
4. 未改 `risk_rules.py`：`evaluate_risk` 对占位产生 uncertain 候选的逻辑保持原样。

**先红 → 修后**

- 先写并运行 `tests/test_p2_agents_r896.py`：修复前 `test_a08_obstruction_placeholder_survives_later_followup` 失败（最终 `facts["obstructions"] == []`、无 uncertain 候选）；`test_a08_real_obstruction_after_placeholder_replaces_placeholder` 失败（旧实现不知道占位）。修复后两测试均通过。
- 回归场景：首轮 scene "通道被纸箱堵死，地面有液体" + items 纸箱 + `obstructions=[]`；障碍物专项返回空；之后 spill 补漏返回 truthy `{"spills": []}`。修复后最终 facts 有 `obstruction_precheck_unverified`，`rule_findings` 有 `spill_or_obstruction/uncertain`。
- 既有 `tests/test_risk_rules_integration.py::test_empty_obstruction_second_pass_retains_uncertain_candidate` 保持通过。

**残余**：`risk_rules.py` 对多行 obstructions 的具体定级/合并仍属 rules owner；本轮只保证占用不丢且与真实行不并存。

## A-10（fixed）`--show-policy-hash` 未实现且强制 candidate

**根因（审计）**：`main` 的 argparse 中 `--candidate-json` 为 `required=True`，`--show-policy-hash` 被解析后从未使用；单独运行报 `the following arguments are required: --candidate-json`。

**修法**（`src/risk_policy_gate.py:438-447`）

```python
ap.add_argument("--candidate-json", default=None, help="JSON object or list of candidate objects")
ap.add_argument("--show-policy-hash", action="store_true", ...)
...
policy = load_policy(args.policy) if args.policy else load_policy()
if args.show_policy_hash:
    print(effective_policy_hash(policy))
    return 0
if args.candidate_json is None:
    ap.error("--candidate-json is required unless --show-policy-hash is used")
payload = json.loads(args.candidate_json)
```

- `--show-policy-hash`（带或不带 `--policy`）打印 `effective_policy_hash(policy)` 后 `return 0`，无需 candidate；若同时给 candidate，本实现只显示 hash 并返回（flag 优先）。
- 既有无该 flag 且无 candidate 的用法仍由 argparse 以 SystemExit 2 报错，错误信息明确提示例外开关。
- candidate 对象/列表评估路径、`evaluate_candidate(s)`、A-05/A-06 的既有 policy gate 行为均未动。

**先红 → 修后**：修复前 `test_a10_show_policy_hash_runs_without_candidate` 以 SystemExit(2) 失败；修复后返回 0 且 stdout 恰为 `effective_policy_hash(load_policy())`。`test_a10_candidate_evaluation_still_works` 验证普通 candidate 输出 `decision=suppressed` 且 `confirmed_findings=0`（未破坏原评估）。

## A-11（already_fixed）主动关闭 analysis LLM 被报成模型调用失败

**已有修复证据**（来自前序 `fix-ux05-agents-r896`，`FIX_UX05_AGENTS_r896.md`）：

- `RiskAnalysisAgent._ask_llm` / `_ask_recommendations` 改返回 `_AnalysisLLMOutcome`：`skipped_not_enabled` / `failed_exception` / `invalid_json` / `ok` / `skipped_no_candidates`；`use_llm=false` 或 mock 不再返回 `None`。
- mock/未启用 conflicts 写 `演示：未调用真实模型，按规则默认等级。`；真实异常仍写原句 `风险分析 Agent 的模型调用失败，已回退为规则默认等级。`（legacy）或 `处置建议模型调用失败，保留确定性规则建议。`（规则候选路径）。
- 两条分析 trace 的 `to_dict()` 带 `llm_status` / `llm_status_source` / `llm_failure_source` / `llm_attempted`。
- 本轮未再改此段代码；用 `tests/test_ux05_agents_llm_status.py`（13 passed）复测确认。

## 回归测试

先写 `tests/test_p2_agents_r896.py`（原 4 条：A-08×2、A-10×2）。修复前运行 `python -m pytest tests/test_p2_agents_r896.py -q --color=no`：A-08×2 与 A-10 show-hash 用例失败（A-10 的 candidate 断言初稿把 `evaluate_candidate` 的 payload 误当 `evaluate_candidates` 的 `results`，已改为读 `decision` 后通过）。A-07 handoff 后追加第 5 条并先跑出 `1 failed` 再修；A-09 二轮 handoff 后再追加 3 条（先跑出 `1 failed / 2 passed`）再修；修复后该文件 **8 passed**。三份 agents 相关新测试文件（`test_p2_agents_r896.py` 8 + `test_ux05_agents_llm_status.py` 13 + `test_agents_r896_fixes.py` 14）合跑 **35 passed in 0.15s**。

最终合并回归（25 个测试文件，未设置 `PYTHONIOENCODING`）：

```
python -m pytest tests\test_p2_agents_r896.py tests\test_ux05_agents_llm_status.py \
  tests\test_agents_r896_fixes.py tests\test_risk_rules_integration.py \
  tests\test_safety_agent.py tests\test_risk_rules.py \
  tests\test_sensor_fusion_integration.py tests\test_risk_policy_gate.py \
  tests\test_risk_policy_profile.py tests\test_heat_activity_state.py \
  tests\test_fix_rules_r896.py tests\test_wiring_mainpath_r884.py \
  tests\test_mainpath_orchestrator_r788.py tests\test_evidence_rules.py \
  tests\test_review_loop_r788.py tests\test_focused_review.py \
  tests\test_a4_union_review.py tests\test_lab_items.py tests\test_lab_memory.py \
  tests\test_pipeline_fixes_r896.py tests\test_reproducibility.py \
  tests\test_risk_forecast_integration.py tests\test_runtime.py \
  tests\test_runtime_integration.py tests\test_speed_pipeline.py -q --color=no
```

结果（A-09 修复后重跑）：**1019 passed in 17.27s**，exit=0。原始输出：`reports\fusion\qa\p2_tests_audit-agents.txt`（已覆写为含 A-07 + A-09 的这次运行）。

## 产物

- `reports\fusion\qa\p2_status_audit-agents.json`
- `reports\fusion\qa\P2_FIX_audit-agents_r896.md`（本文件）
- `reports\fusion\qa\p2_tests_audit-agents.txt`
- 代码：`src/agents.py`、`src/risk_policy_gate.py`；新增 `tests/test_p2_agents_r896.py`

## 边界

- 本轮只修改上述两个 src 文件 + 新测试；未动 pipeline/risk_rules/tools 等其它 owner 文件。A-07 的跨文件 handoff 已闭环；无未决 handoff。
- 未 commit、未重启、未删数据、未打印 key；pytest 未设置 PYTHONIOENCODING。
- 未重跑全仓 pytest（其它 owner 正在并行改文件）；上述 25 个与 agents / gate / rules / review / runtime 直接相关的测试文件全绿。
