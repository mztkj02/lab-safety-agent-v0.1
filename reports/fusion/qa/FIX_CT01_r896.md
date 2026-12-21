# FIX_CT01_r896 — 单次花费预算门真正生效

> **2026-12-22 后续：** tracker 层原子 `reserve_call/settle_reservation/release_reservation` 与未知价 preflight 已补（先红 6 failed → 7 passed；回归 237 passed / 2 skipped），见 **`FIX_CT01_FINAL_r896.md`**。server 仍未调用新 API（本轮禁止改 server），下方 §残余 1/2 的端到端窗口仍在；video/stream/pilot 未接线，详见 FINAL §3–4。

- 日期：2026-12-22（Asia/Shanghai）；r896 CT-01 修复
- 来源：`reports/fusion/qa/code_audit_r896_bench.md` 的 **CT-01（P1，MISSING）**：`max_cost_usd_per_execution` 没有消费者，`check_budget()` 只在 `/api/cost/summary` 里被读一次，analyze / 两种 benchmark 都不拦。
- 改法：**先写 9 条失败回归，再最小修**；新增 per-execution 预算门，接 `GET /api/analyze` 与 `POST /api/benchmark/run`（bbox56 / risk71），并把 UI 花费胶囊接 `data.budget`。
- 修改文件（仅这些产品源）：`src/cost_tracker_r885.py`、`src/model_benchmark_r878.py`、`src/risk_benchmark_r887.py`、`app/server.py`、`ui/index.html`；新增 `tests/test_fix_ct01_budget_r896.py`。未 commit / 未重启服务 / 未删数据 / 未联网 / 未打印 key。
- 结果：新回归 **修前 9 failed → 修后 9 passed**；相关 13 个测试文件 **297 passed, 2 skipped in 26.41s**；`py_compile` 通过；内联 JS `node --check` exit 0。原始输出：`reports/fusion/qa/fix_ct01_r896_pytest.txt`。

## 改法总览

### 1) CostTracker：可执行的判定，不再让调用方猜三态

`src/cost_tracker_r885.py`：

- 新增 `BudgetExhausted(RuntimeError)`（`__all__` 同步）：表示**请求还没发出去就被预算门拦下**，不是 provider 失败；导出给 server/测试用。
- `CostTracker.check_budget()` 保留原字段（`exceeded` / `at_risk` / `budget_status` / …）并新增：
  - `can_proceed: bool` — 只有 `not exceeded and complete` 才为 True；
  - `blocked_reason: "" | "exceeded" | "unknown_price"`。
- **未知单价 fail-closed**：有 `unknown_cost_calls>0` 时 `exceeded` 仍可能是 False，但 `can_proceed=False`、`blocked_reason="unknown_price"`；message 明确提示“未知单价的调用不允许继续（请先配置价格）”。
- 既有算术/零价模型/price_hints 未动；原有 `test_prefs_cost_r885.py` 的未知价 `exceeded=False, at_risk=True` 语义保留（只新增可执行字段）。

### 2) 两个 runner：每个 worker 取下一张、发请求前过门

`src/model_benchmark_r878.py` / `src/risk_benchmark_r887.py`：

- 新增可选参数 `budget_guard: Optional[Callable[[], Optional[str]]] = None`（放在签名的 `root` 之后，老调用不受影响）。
- `_one()` 在调用 `llm_call` 之前执行 `budget_guard()`（也在选到下一张之后、任何 `llm_call` 之前）：
  - 返回非空原因 → 直接生成 error=`budget_exhausted: <原因>` 的记录，**不调用 llm_call**；
  - guard 自己抛异常 → 同样按 `budget_check_error` 停，不放任继续花钱；
  - 若 wrapper 的 `BudgetExhausted` 从 llm_call 抛出，`_one` 的单张 `except` 也把它收成 error 记录，不炸整轮。
- 结果顶层新增：`budget_exhausted`（bool）、`budget_blocked_calls`、`budget_exhausted_message`；逐条记录新增 `budget_blocked`（并进入 `keep_items` 的字段）。
- 所有既有调用/字段/AP50/评分/延迟默认行为不变（原 190 项 + 额外相关回归均过）。

### 3) `/api/analyze`：per-request 预算门 + 每次 LLM 请求后立刻记账

`app/server.py`：

- 真实（`not force_mock`）analyze 在调 `PIPELINE_POOL.analyze` **之前**：
  1. `_r892_new_tracker()` → `tracker.start_execution()`（一次 analyze = 一个 per-execution 桶；不再等分析结束才建）；
  2. `_ct01_gate(tracker)`（读同一份 `configs/ux_preferences.json` → `check_budget`）→ 不允许就 **HTTP 402** `error_code="budget_exhausted"`，此时尚未进入 pipeline，`budget=0` 时一次模型都不调；
  3. `_ct01_run`（tracker / execution_id / records / usage_seen / blocked）只放在本请求线程局部，在 `try … finally` 内清空。
- 在 pool 的 factory 上安装 **LLM 方法 wrapper**（不改 `runtime.py` / `dispatcher_llm_r884.py` / `pipeline.py`）：
  - 包 `analyze_images` / `analyze_image` / `complete_json` 三个入口（覆盖当前 agents / pipeline 的所有调用点）；`depth` 防 `analyze_image → analyze_images` 重复 gate / 重复记账；mock 不拦截（不发模型、不花钱）。
  - 每次**顶层模型请求前** `_ct01_gate(tracker)`；不允许时置 `run["blocked"]` 并抛 `cost_tracker_r885.BudgetExhausted`；
  - 请求返回（或异常）后的 finally 从 `llm.usage_log` 取新增条目，**立刻 `tracker.record` 到本轮 tracker**，这样第 2 次请求前 `check_budget` 已能看到第 1 次的已花金额。`routing_summary()` 之后不再作为唯一记账时点。
- `_r893_attach_online_cost(payload, budget_run)`：
  - 有 `budget_run` 时复用它的 tracker 和 execution_id（**不再 `start_execution` 重置**）；
  - 已由 wrapper 记过的 `records` 不再重复记；只对 `entries[len(records):]` 补记（兼容测试里假 pool 直接回放 `usage_log` 的路径，防双计）；
  - 响应 `cost.records/est_cost_usd/usage` 保持既有形状。
- 端点异常处理：
  - `BudgetExhausted` 直接抛到 handler → **402 `budget_exhausted`**（带 `budget` 字段；不写半截报告）。
  - 真实 pipeline 内部若把异常吞成 `analysis_errors` 并继续返回报告：attach 后检查 `run["blocked"]` → 响应加 `budget_exhausted: true`、`budget_warning`、`budget`（本轮 budget 快照），并置 `analysis_failed=true`（找不到时补 `analysis_errors` 一行 `budget_exhausted: …`）→ UI 不能把它当完整“未发现风险”。
- `_EXTRA_ERROR_HINTS` 增加 `budget_exhausted` 人话（标题/原因/怎么办）；README/错误码保持旧 error 字段兼容。

### 4) `/api/benchmark/run`：事前 plan 拒绝 + 每张请求前 gate + 逐次 usage 入账

`app/server.py`：

- 非 mock 在起线程前：新建独立 tracker → `start_execution()` → `_r892_mark_latest_tracker(tracker)` → `_ct01_gate`；不允许直接 **402 `budget_exhausted`**（不建 job、不调模型）。
- **plan 阶段明显超预算提前拒**：用 r878 的 `estimate_cost(n_images=n, model=model, workers=workers).cost.usd_mid` 对比本轮 `budget_usd`，`mid > budget` → 402（`detail="budget_plan_precheck"`）。只有能给出现有每图经验估算的模型才走这一步（未知价给 None 不误拒；真实请求前逐次 gate 仍 fail-closed）。
- 非 mock 的 `call` 再包 `_ct01_wrap_benchmark_call(call, tracker, model, state)`：每次请求前 gate，返回后若 usage 非空立刻 `tracker.record`，`state["recorded"]` 才递增。runner 的 `budget_guard=_ct01_make_benchmark_guard(tracker, state)` 负责每个 worker 取下一张前先 gate。
- `_ct01_budget_state.recorded>0` 时跳过旧的一次性汇总 record（避免双计）；只有 0 条逐次记录（例如无 usage 的旧路径/估计回退）才保留旧逻辑。`cost_recorded`、ledger 与 job 历史字段保留。
- 结果与 job 增加：`budget_exhausted`、`budget_exhausted_message`；job 终态仍 `done`（有部分结果可看）但 **UI 警告条**与 `result`/`job` 字段明确“中途预算停/未知价停 = 部分结果不可当完整评测”。若预算耗尽发生在 worker 之间，剩余样本 error 里含 `budget_exhausted`，`budget_blocked_calls` 计数。

### 5) UI：显示而不是只存设置

`ui/index.html`：

- `renderCostPill(data)` 现在读 **`data.budget`**：
  - 正常：` · 剩余预算 $x（上限 $y）`（追加在“本次/累计 est.”后）；
  - `can_proceed === false` + `blocked_reason === "exceeded"`：` · 预算已用尽（$spent / $budget）`，窄屏短文本加 ` · 预算已用尽`；
  - `blocked_reason === "unknown_price"`：` · 预算待确认（未知价 N 次）` / 窄屏 ` · 预算待确认`；
  - pill.title 追加 budget.message 说明原因 + 去哪改。
- `UX_COPY.errors` 增 `budget_exhausted` 人话标签/原因/行动（`error_code` 已返回，`humanErrorHtml` 可读；原 UX 错误条目照旧）。
- `renderBenchResult` 的 `warnings` 增：`result.budget_exhausted || job.budget_exhausted` → 醒目 warnbox“预算已用尽或模型单价未知，评测中途停止……结果是部分结果，不能当完整评测”，并附 `budget_exhausted_message`。
- 内联 JS 语法检查：`node --check` exit 0；`test_ui_wave2_r892.py` 全过。

## 复现/回归

### 先红（未改前）→ 后绿

新增 `tests/test_fix_ct01_budget_r896.py`，覆盖 9 条：

1. `check_budget` 预算 0：`can_proceed=False` / `blocked_reason="exceeded"`；
2. 未知单价调用后：`unknown_cost_calls==1` 且 `can_proceed=False` / `blocked_reason="unknown_price"`；
3. r878 runner `budget_guard`：4 张只调 1 次，其余 3 条记录 error 含 `budget_exhausted`；`budget_exhausted=True` / `budget_blocked_calls==3`；
4. r887 runner 同上；
5. `/api/analyze` 预算 0：**402 `budget_exhausted`**，`_UsagePool` 的 `analyze` 调用数 0；
6. `/api/benchmark/run` 预算 0：402，fake `make_benchmark_llm_call` 的 `fake_call` 调用数 0（不起线程）；
7. benchmark plan 估算超预算：n=8, deepseek, budget $0.0001 → 402 `budget_exhausted` 且 `fake_call` 0 次（`detail=budget_plan_precheck`）；
8. analyze 中途用假 pipeline 两次 `analyze_images`（每次 1M prompt = $0.2, deepseek $0.2/M），budget $0.1 → 第 1 次后已超；**第 2 次被 `BudgetExhausted` 拦下**，返回 402 `budget_exhausted`，`llm.calls == 1`；
9. analyze 预算充足：同一假 pipeline 两次请求 → HTTP 200，`cost["records"]` 正好 2 条、`est_cost_usd≈0.4`，ledger 正好 2 行（wrapper 记 2 + attach 不再记 2），`/api/cost/summary` `execution.calls==2`、`budget.can_proceed==True`。

修复前（仅新文件）：`9 failed in 2.87s`（失败原因：缺 `can_proceed`/`budget_guard` 参数、无 402 门、无 mid-run 拦截/无逐次记录）；修复后：`9 passed in 1.74s`。

### 最终一次原始输出

```
.venv\Scripts\python.exe -m pytest tests/test_fix_ct01_budget_r896.py tests/test_model_benchmark_r878.py tests/test_risk_benchmark_r887.py tests/test_prefs_cost_r885.py tests/test_ui_wave2_r892.py tests/test_profiles_wiring_r893.py tests/test_fix_server_r896.py tests/test_server_api.py tests/test_accuracy_estimator_r890.py tests/test_benchmark_streaming.py tests/test_fix_prefs01_r896.py tests/test_fix_prefs_r896.py tests/test_fix_mr01_r896.py -q
→ 297 passed, 2 skipped in 26.41s (exit 0)
```

原始输出已保存 `reports/fusion/qa/fix_ct01_r896_pytest.txt`；另 `python -m py_compile` 全部通过，ui/index.html 内联脚本 `node --check` exit=0。

## 残余 / 边界（请 lead 知悉）

1. **并发 overshoot**：逐 worker gate 是“取下一张前查”，预算已用到上限后不再有新请求；但多个 worker 在第 N 次花费入账前可能已在途。最坏可多出 `workers-1` 个已放行请求（最大值受 plan precheck 明显超预算提前拒约束）。要做到严格不超，需要按单次保守上界预占（或降并发到 1），本轮未做（会改变 benchmark 并发语义）。建议在 UI/文档把它称“估算预算软门”，不是 provider 硬额。
2. **未知单价**：默认 fail-closed（有 unknown_cost_calls 后下一次请求全停）；但当前未在首个请求前预查 `price_for(model)`，所以未知价模型在 `n=1`/单请求 analyze 仍可能先发 1 次请求再标 unknown（`test_profiles_wiring_r893` 的非 mock fake 模型依赖这一语义，不能误伤）。用户要跑多张请先在 `configs/model_prices_r885.json` 配置该模型单价。未知 usage（provider 不回 usage）的 analyze 旧直连 LLM 路径没有 `usage_log`，逐次桶不会增加；只会 preflight 挡 budget=0，非零预算的逐请求限制在该旧路径无法计数（默认 DispatcherLLM 路径有 usage_log，已覆盖）。
3. **范围**：本轮只接 `/api/analyze` + `/api/benchmark/run`（bbox56/risk71）与它们的 UI。其它视频/监控流/experience/实验等独立模型入口不在此 CT-01 范围；`run_with_pilot` 的 pilot→全量也没有自动预算 gate（它不在 server 的两条 benchmark 路径上）。
4. **记账口径**：budget 仍是 est.（`model_prices_r885.json` 用户可改，不是账单）。未知价被阻断时的报错文案让用户配置价格；若用户不配，默认 budget 0.5 下会保守停，这是有意行为。
5. **未做**：未把预算耗尽写成新的复核事件/finding 补丁（仅 `analysis_failed=true` + analysis_errors 一行 + UI 警示，沿用既有失败通道）；未 commit、未重启服务；未补专门的 UI DOM 测试（只有 JS 语法检查 + 既有 UI wave2 + 新 API 回归）。

## 审计快照（修改后）

| 文件 | SHA256 前 16 位 |
|---|---|
| `app/server.py` | `A15192BAF18B1413` |
| `ui/index.html` | `1EA5D59E16A17D32` |
| `src/cost_tracker_r885.py` | `64C467D7B26E6C33` |
| `src/model_benchmark_r878.py` | `031E3DFA9482458B` |
| `src/risk_benchmark_r887.py` | `4CE68BB21831320C` |
| `tests/test_fix_ct01_budget_r896.py` | `733CC3E429EDF082` |
