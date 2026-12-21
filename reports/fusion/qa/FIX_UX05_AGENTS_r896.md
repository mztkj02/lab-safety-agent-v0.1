# FIX_UX05_AGENTS_r896 — 修 UX-05 / UI4-18 在 agents.py 的根因

- 日期：2026-12-21（Asia/Shanghai）
- 执行：audit-agents（按 lead `[接活·继续修]` 指令）
- 范围：**只改** `src/agents.py`，新增 `tests/test_ux05_agents_llm_status.py`；未改 `ui/index.html`；未 commit、未重启、未删数据、未联网、未打印 key。
- 针对问题：`RiskAnalysisAgent._ask_llm` 把「策略未启用 / mock 不调用」和「真实调用失败」都返回 `None`，于是 mock 结果里 `conflicts` 出现「风险分析 Agent 的模型调用失败，已回退为规则默认等级。」，与思考块「未降级 · 尝试 0 次 · 成功调用 0 次」矛盾（UI4-18 = r894 UX-05）。

## 改法

### 1. `_ask_llm` 不再用 None 表示所有未成功

新增 `_AnalysisLLMOutcome(dict)`（`src/agents.py:1547`）：它既是 `index -> result` 的映射（兼容旧调用方），又带字段：

| 字段 | 含义 |
|---|---|
| `status` | `ok` / `skipped_not_enabled` / `skipped_no_candidates` / `failed_exception` / `invalid_json` |
| `failure_source` | 细原因：`policy_disabled` / `mock_mode` / `no_candidates` / `exception:<异常类名>` / `invalid_json:parse_error`、`invalid_json:missing_results`、`invalid_json:empty_results` |
| `attempted` | 是否真的发起了模型调用（mock/未启用为 False；确实调用过为 True） |

`_ask_llm` 与 `_ask_recommendations` 都改为返回这个 outcome（`src/agents.py:1871-1927`），不再有 `Optional[...]` 的 None。

### 2. 三类来源分流

新增 `_analysis_llm_skip_source()`（`src/agents.py:1863`）：

1. `llm.is_simulated`（MockLLM）→ `skipped_not_enabled` / `mock_mode`，**直接不调用** `complete_json`（避免 MockLLM 的 `NotImplementedError` 被误报为失败）；
2. strategy `agents.analysis.use_llm == false` → `skipped_not_enabled` / `policy_disabled`；
3. 否则才真实调用。

调用后的分类（`_analysis_llm_outcome` / `_is_analysis_json_parse_error`，`src/agents.py:1589-1610`）：

- `complete_json` 抛 `json.JSONDecodeError` 或 `extract_json` 的解析类 `ValueError`（「无法从模型返回中解析 JSON」/「模型返回为空」）→ `invalid_json` / `invalid_json:parse_error`；
- 返回不是 dict、`results` 非 list、`results` 为空、或列表里没有有效条目 → `invalid_json` / `invalid_json:missing_results` / `invalid_json:empty_results`；
- 其它异常（网络、超时、认证、Provider 异常等）→ `failed_exception` / `exception:<类名>`；
- 有有效结果 → `ok`。

### 3. conflicts 文案：mock/未启用不再说“失败”

- 新增常量（`src/agents.py:1540-1544`）：
  - 未启用/mock：`演示：未调用真实模型，按规则默认等级。`
  - legacy 真实异常：原句**不变** `风险分析 Agent 的模型调用失败，已回退为规则默认等级。`
  - legacy 无效 JSON：`风险分析 Agent 的模型返回不是有效 JSON，已回退为规则默认等级。`
  - 规则候选路径真实异常：原句**不变** `处置建议模型调用失败，保留确定性规则建议。`
  - 规则候选路径无效 JSON：`处置建议模型返回不是有效 JSON，保留确定性规则建议。`
- `RiskAnalysisAgent.run`（legacy，`src/agents.py:1706-1717`）和 `_run_rule_candidates`（`src/agents.py:1791-1802`）都按 outcome 分类追加对应 conflicts；无候选（`skipped_no_candidates`）不追加文案。
- 这样 `use_llm=false` + 有候选时，legacy 和默认规则路径都只写演示文案，不含“模型调用失败”。

### 4. 结果 JSON 的字段（思考块/报告可直接读）

新增 `_AnalysisAgentTrace(AgentTrace)`（`src/agents.py:1564`），及其 `to_dict()` 覆盖：

```
{
  "agent": "风险分析 Agent",
  ...,
  "llm_status": "skipped_not_enabled",
  "llm_status_source": "policy_disabled",
  "llm_failure_source": "policy_disabled",   // 与 llm_status_source 同值，便于“失败来源”读法
  "llm_attempted": false
}
```

- 两个分析路径的 trace 都改为 `_AnalysisAgentTrace`（`src/agents.py:1759`、`1845`）。
- `AnalysisReport.to_dict()` 使用 `trace.to_dict()`，所以这些字段会进入 `/api/analyze` 的 JSON 与落盘报告 JSON 的 `traces[]`（由新增测试断言）。
- `AgentTrace` 原字段全部保留，`isinstance(trace, AgentTrace)` 为 True。
- 说明：`app/server.py:1035` 为 Markdown 重渲染按 `fields(AgentTrace)` 重建 trace 时只取原字段，不保留这三个扩展字段；但该对象只用于 Markdown 文本（其中已用 conflicts 文案），**响应/落盘 payload 的 traces 字段不受影响**。本轮按范围未改 server。
- UI 侧可用：`data.traces[i].llm_status`、`llm_status_source`、`llm_attempted` 来区分「演示/未启用」与「真实失败」，不必只凭 `routing.attempts_total == 0` 推断。

## 复现 / 回归

**旧版复现（只读）**：`D:\XHHinfo\tmp\repro_ux05_head.py` 把 `git show HEAD:src/agents.py` 载入后，用 `use_llm=false` 的 legacy 路径运行，输出：

```
HEAD conflicts: ['风险分析 Agent 的模型调用失败，已回退为规则默认等级。']
HEAD has llm_status attr: False
HEAD to_dict keys: ['agent', 'conflicts', 'duration_ms', 'error', 'input_summary', 'output_summary', 'tool_calls']
```

即旧版确实同时复现了错误文案与缺失状态字段。

**新增回归**：`tests/test_ux05_agents_llm_status.py`，**13 passed in 0.42s**。覆盖：

- legacy `use_llm=false` → 不含「模型调用失败」、含演示文案、`llm_status/skipped_not_enabled`、`policy_disabled`、`attempted=False`、未调用 LLM；
- legacy mock（`is_simulated=True`，即使 use_llm=true）→ `mock_mode`，不调用 `complete_json`，`attempted=False`；
- legacy 真实异常 → 原失败文案保持不变 + `failed_exception` / `exception:RuntimeError` / `attempted=True`；
- legacy 无效 JSON（空 results、results 非 list、缺 results、返回 list、解析 `ValueError`/`JSONDecodeError`）→ `invalid_json` + 新文案、不含“模型调用失败”；
- 规则候选路径 `use_llm=false` → 演示文案 + `skipped_not_enabled`；真实异常 → 原「处置建议模型调用失败，保留确定性规则建议。」不变；成功结果 → `ok`；
- `trace.to_dict()` 与 `AnalysisReport.to_dict()["traces"]` 均带 `llm_status`/`llm_status_source`/`llm_failure_source`/`llm_attempted`。

**相关回归汇总**：20 个测试文件，**809 passed in 26.53s**（exit 0）。包含 13 个新回归、上一轮 `test_agents_r896_fixes.py`、`test_risk_rules_integration.py`、`test_safety_agent.py`、`test_risk_rules.py`、`test_sensor_fusion_integration.py`、`test_wiring_mainpath_r884.py`、`test_mainpath_orchestrator_r788.py`、`test_evidence_rules.py`、`test_review_loop_r788.py`、`test_focused_review.py`、`test_a4_union_review.py`、`test_lab_items.py`、`test_lab_memory.py`、`test_pipeline_fixes_r896.py`、`test_reproducibility.py`、`test_risk_forecast_integration.py`、`test_runtime.py`、`test_runtime_integration.py`、`test_speed_pipeline.py`。

**原始输出**：`reports\fusion\qa\fix_ux05_agents_r896_pytest.txt`（末行 `809 passed in 26.53s`，exit=0）。

## 未改 / 边界

- 未改 `ui/index.html`（UI 文案由 audit-ui-1 另修）；本轮只提供 `traces[]` 字段与 conflicts 文案。
- 未改其它 agent 的 trace（如 EvidenceReviewAgent）；本轮只覆盖 UX-05 所指的「风险分析 Agent」两个路径。
- 未改变状态/等级的回退结果（仍按规则默认）；只修正“是否真的调用/失败”的口径与可读取字段。
- 没有跑全仓 pytest（其它线在并发改别模块）；已跑与 agents / pipeline / rules / review / runtime 直接相关的 20 个文件全部通过。

---

## 后续 UI4-18 回填 final（2026-12-22）

旧报告/PDF 的尾巴由 audit-agents 以 `FIX_UI418_BACKFILL_FINAL_r896.md` 收口：新增 `src/llm_trace_display_r896.py` 与 `src/report_pdf_r875.py` 的模型调用状态显示（与 UI 同口径），`scripts/backfill_ui418_llm_status_r896.py` 对 8 个旧报告实际回填（6 mock fixed 字段、2 api unknown 不改），PDF 旧 mock 不再显示「模型调用失败」。本文件原 UX-05 修复未回退。
