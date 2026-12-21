# FIX_CT01_FINAL_r896 — 原子预算预留 API 与未知价前向安全（tracker 层）

- 日期：2026-12-22（Asia/Shanghai）；线：**audit-bench**
- 起因：`FIX_CT01_r896.md` §残余 1（并发 overshoot ≤workers−1）、2（未知价首请求后才 fail-closed）、3（video/stream/pilot 不在范围）。
- 本轮允许写：`src/cost_tracker_r885.py` + tests；**未改** `app/server.py`、`ui/index.html`、其它 src/scripts，未 commit、未联网、未删数据。
- **结论先行**：tracker 层的原子预留与未知价 preflight 已完成并有先红→绿测试；但 **server 端尚未调用新 API（本轮明确禁止碰 server）**，因此线上 `/api/analyze`、`/api/benchmark/run` 仍走旧的「check→发请求→record」窗口，**端到端 overshoot 与未知价首请求残余仍在**。要真正清零需 server owner 按下面「server 接线」把 gate 换成 reserve→settle/release（不能靠 tracker 自动隐式做，理由见下）。video/stream/pilot 同样未接线，属 server/runner handoff。

## 1. 新增 tracker API（全部在 `src/cost_tracker_r885.py`）

### 1.1 `CostTracker.reserve_call(prefs, model, *, max_prompt_tokens, max_completion_tokens, max_cost_usd, price_hints)` → dict

- 在**同一把 RLock** 内读 `check_budget` 的快照、检查是否可预留、登记 `_reservations[rid]`；不会有 check-then-act 窗口。
- 预留上界 `bound = max(token_limits 估价, max_cost_usd)`：
  - token 上界用与 `record` 同一张 `configs/model_prices_r885.json` + `price_hints` 的 `_compute_cost(max_prompt_tokens,max_completion_tokens,price)`；
  - 模型**单价未知**且没有正的 `max_cost_usd` → `allowed=False, reason="unknown_price"`，**不产生预留、调用方不得发请求**；
  - 未知价但调用方显式给 `max_cost_usd > 0` → 允许预留这个保守上界（调用方自己承诺最坏单次价格；仍可能估低，见 §3）；
  - 未知价给 `max_cost_usd=0` → 拒绝（零上界不能把未知价变成免费）；
  - 已知价但没给任何 token 上界或金额 → `reason="missing_bound"`，拒绝而不是猜。
- 预算判断含在途预留：`available = budget − spent − reserved`，`bound > available + 1e-12` → `allowed=False, reason="exceeded"`；已有未知价实际 usage（`cost_complete=False`）→ 一律 `reason="unknown_price"`。
- 成功返回 `allowed=True, reservation_id, reserved_usd, bound_kind(token_limits|max_cost_usd), budget(含预留后的快照)`。
- 若 call 的真实 usage 高于预留上界，`settle_reservation` 的 `over_reserved_usd` 会显式 >0（不会悄悄吞；实际 `record` 照常记账）。

### 1.2 `settle_reservation(reservation_id, usage, *, model=None, price_hints=None)`

- 响应回来时调用：原子释放预约并走原 `record(usage, model)` 入账（同一条 ledger/summary 路径，没有第二套账）。
- 返回包含原 record 字段 + `settled=True, reservation_id, reserved_usd, over_reserved_usd`。
- `usage=None` → 表示请求取消/未产生 usage：只释放预约、不写 ledger 行，`settled=False, released=True`。
- usage 非法导致 `record` 抛错时预约会放回（调用方仍可 `release_reservation`），不丢失余额占用。

### 1.3 `release_reservation(reservation_id)`

- 请求失败/取消时只释放，不记假账；未知 id 返回 `released=False, reason="unknown_reservation"`，不能二次扣减。

### 1.4 `check_budget` 与 `start_execution`（兼容旧字段）

- `check_budget` 读 summary+预留总额现在同一把锁；旧字段全部保留，新增：
  - `reserved_usd`, `committed_usd=spent+reserved`, `available_usd`, `active_reservations`,
  - `spent_exceeded`, `reservation_full`；`exceeded` = 实际已到 OR 在途预留把剩余占满（无预留时与旧语义完全一致）；
  - `remaining_usd` 现在等于 `available_usd`（已扣除在途预留；旧无预留测试 `remaining=budget-spent` 不变）；
  - `can_proceed` 也要求在途承诺未满；`blocked_reason` 仍是 `exceeded | unknown_price | ""`。server 现有 `exceeded` 判定会把预留满当作 exceeded（错误文案稍泛），接线后建议直接用 `reserve_call` 的 allowed/reason。
- `start_execution()` 清空旧 `_reservations`（旧 run 的迟到 settle 返回 `settled=False`，不扣新 run 额度）。`summary()` 本身仍只汇总已入账 usage（在途看 `check_budget` 的 reserved 字段）。
- 未在 `check_budget` 里自动预留：它也被 `GET /api/cost/summary` 只读调用；自动预留会让 dashboard 刷新占用预算（错误）。因此必须显式 `reserve_call`。
- 未改 `check_budget` 的旧 `exceeded/at_risk/unknown_cost_calls` 兼容语义；无预留时所有旧测试通过。

## 2. 先红→绿测试（`tests/test_fix_ct01_final_r896.py`，7 条，0 网络）

修前：新文件 6 failed（最初 6 条，0.37s，全部 `AttributeError: CostTracker.reserve_call`；之后加第 7 条）。
修后：**7 passed in 0.08s**，py_compile exit 0。

关键断言：

- **并发到预算边界不超** `test_concurrent_reserve_at_budget_boundary_never_overshoots`：deepseek 价 .2/.8 USD/M，1000 prompt + 500 completion = $0.0006/次，budget $0.0012，8 个线程同 barrier 抢 `reserve_call` → **恰好 2 个 allowed**（其余 6 个 exceeded），各自 settle 相同 usage；`spent_usd == 0.0012`、`summary.est_cost_usd <= budget`、`active_reservations==0`，无一行超过 budget。
- **未知价拒绝不花钱** `test_unknown_price_reserve_denies_before_any_model_call`：未知模型 + token 上界但无显式价 → `allowed=False reason=unknown_price reservation_id=None`，模拟 worker 不调用模型，summary.calls==0/unknown==0。
- **未知价显式上界/前向关闭** `test_unknown_price_explicit_cap_is_required_and_forward_fail_closed`：`max_cost_usd=0` 拒绝；$0.004 上界在 $0.01 预算下可先占 2 笔、第 3 笔 exceeded；settle 后实际 `price_known=False, est_cost_usd=None`，下一笔立即 `unknown_price` fail-closed；剩余预约可安全 release。
- **check_budget 看到预留** `test_reservation_reserves_capacity_in_check_budget_and_release_frees_it`：一笔预留 0.0006 → committed 0.0006/available 0.0006；两笔占满 → exceeded True/can_proceed False/blocked_reason exceeded（即使 spent=0）；release 立刻恢复；重复 release 不二次扣。
- **实际低于/高于上界边界** `test_settle_below_reserved_releases_difference_and_overrun_is_visible`：实际 100 token($0.00002) 结清后释放差额；调用方谎报 $0.0001 上界但实际 $0.0006 时 `over_reserved_usd=0.0005` 明确可见。
- **Usage=None/未知 id/旧 run 清除** 等安全路径（`test_unknown_reservation_id...`, `test_start_execution_clears_stale_reservations_of_old_run`）。

回归（原始输出 `reports/fusion/qa/fix_ct01_final_r896_pytest.txt`）：
```
COMMAND: .venv\Scripts\python.exe -m pytest tests/test_fix_ct01_final_r896.py tests/test_fix_ct01_budget_r896.py tests/test_prefs_cost_r885.py tests/test_model_benchmark_r878.py tests/test_risk_benchmark_r887.py tests/test_p2_bench_audit_bench_r896.py tests/test_p2_bench_cli_mb09_r896.py tests/test_ui_wave2_r892.py tests/test_profiles_wiring_r893.py tests/test_server_api.py tests/test_benchmark_streaming.py -q
→ 237 passed, 2 skipped in 18.66s
EXIT CODE: 0
```
（未含 `tests/test_fix_server_r896.py`：其 `test_concurrent_analyze_execution_buckets_do_not_mix` 有早期 CT-01 暴露的独立 server out_dir 同微秒 flake，见 `p2_status_audit-bench.json` new_observations CT01-FLAKE-01；本轮未改 server。`test_fix_ct01_budget_r896.py` 已覆盖 server 预算 0/plan/analyze 中途 402 路径并全过。）未设 PYTHONIOENCODING。

## 3. 为什么还有残余 / 为何不能只改 tracker 端到端清零

### 3.1 并发（原残余 1）— **核心可解，但 server 未接，所以线上仍存在**

- 新 API 已把「检查 + 占额度」做成同一锁内的原子操作；若调用方在每次真正发模型请求前先 `reserve_call` 并只在 allowed 时发，则同时最多 `floor(available/bound)` 个 worker 会出请求，**预算不会因并发超**（§2 8 线程测试即此证明）。
- 但当前 `app/server.py` 的 `_ct01_install_budget_llm`（analyze 的 3 个 llm 方法）与 `_ct01_make_benchmark_guard`/`_ct01_wrap_benchmark_call`（两 benchmark）仍是「`_ct01_gate`→调用→`tracker.record`」；`_ct01_gate` 只调用 `tracker.check_budget`，从不在请求前占额度。**在 server 不改的情况下，check_budget 还是纯读、并发 overshoot ≤workers−1 的窗口依然存在。** 不是说新 API 不行，而是没人调用它。
- 必须 server owner 接的最小形态：
  1. 每次允许的模型请求前：`r = tracker.reserve_call(prefs, model, max_prompt_tokens=..., max_completion_tokens=..., max_cost_usd=<可选未知价上限>)`；`not r["allowed"]` → 抛 `BudgetExhausted(r["message"])`，不发送请求，并把 run["blocked"] 置为同义 reason。
  2. 取得 usage 后：`rec = tracker.settle_reservation(r["reservation_id"], usage, model=model)`（替代现有直接 `tracker.record`；仍是同一 ledger/summary）。
  3. 请求抛异常/没有 usage：`tracker.release_reservation(r["reservation_id"])`；不要记假 usage。
  4. 取消失败路径用 try/finally 保证 release。
- 需要的 server 选择：给 analyzer/benchmark 提供**每次调用的保守 token 上界**（例如 max_prompt_tokens/max_completion_tokens 的配置常量或从已有 `estimate_cost` 取），或未知价打开时用可配置 `max_cost_usd` 上界。当前 server 没有这两个配置，不能由 tracker 擅自猜（猜小会掩盖 overshoot，猜大可能误拒正常调用）。

### 3.2 未知价（原残余 2）— **能前向拒绝；有上限时可按上限先占；没上限只能不发**

- provider 的真实 usage 要到响应后才给出，客户端拿不到权威的“本次实际价”。新 API 的边界就是：**没有配置价格/上限 → 调用前直接拒绝（不会先花一次再停）；若调用方接受一个显式正的 per-call 上界 → 先占该上界，结算若实际 usage 未知，下一笔立即 fail-closed。** 上界估低由 `over_reserved_usd` 显式暴露，不能保证（也没有任何客户端能保证）provider 不超你声明的上界。
- 当前 server 仍旧是「首请求先发、回来 unknown 后下一次停」（`_ct01_gate` 没 reserve_call），所以**端到端首请求未知价残余仍在**。接上 reserve_call 后，没配置价的模型会在发请求前 `allowed=False unknown_price`。`test_profiles_wiring_r893.py` 旧的非 mock fake 模型行为可能依赖“首请求会发”，server 接线时需同步改该测试的 fake/或为其配价；这也是不在本轮擅自改 server 的理由。

### 3.3 video / stream / pilot — **均未经过 cost tracker，不能安全硬包**

实查（未改）：
- `/api/video/analyze` 的 `_runner`（`app/server.py:6293-6330`）在 worker 线程里 `build_vision_llm(...)` 后 `va.analyze_video(..., llm=llm)`；无 CostTracker、无 budget gate。
- `/api/stream/start` 的 `_runner`（`app/server.py:6608-6655`）同线程里 `build_vision_llm` 并调用 `va._analyze_one_frame(llm, ...)`；无 CostTracker、无 budget gate。
- `src/model_benchmark_r878.py` 的 `run_with_pilot` 只有 `before_full`（pilot 后确认）**没有 budget_guard 参数**；CLI 的 `--pilot` 也不构造 tracker/预算。server 的两条 benchmark 路径不走 pilot。要让 pilot 可被预算门包裹，需改 runner signature + CLI/server 接线（本轮不允许 server/UI，未做）。
- 这三者都是线程/后台 job 内的独立 LLM 调用，且 **不共享当前 analyze 的 run["tracker"]**；从 tracker 一个文件无法知道线程何时发请求。硬在 `cost_tracker` 里挂全局钩子或按调用栈猜调用方会有串账/漏账风险，故不做。要给 video/stream 做预算，至少 server job 入口新建 tracker、把 profile/model 传给 reserve_call、在 analyze_image 前 gate 并 settle；video/stream 还得分帧 usage 归因。属 server owner handoff。

## 4. 还剩什么（明确清单）

| 项 | tracker 层 | 端到端（server/CLI） | 后续 owner/动作 |
|---|---|---|---|
| 并发预算不超 | ✅ 原子 reserve/settle/release + 7 tests | ❌ 尚未调用（旧 check→call→record） | server owner 按 §3.1 接 analyze 三方法与两个 benchmark 的 guard；带 per-call token 上界 |
| 未知价首请求 | ✅ 无价无上限 → 调用前拒绝；有显式 cap 才可先占 | ❌ 仍首请求后才知道 | server owner 接 reserve_call；决定未知价 cap 配置/或直接拒绝 |
| video/stream | 不在本轮改 | ❌ 无 CostTracker | server job owner 建 per-job tracker + guard；需设计 usage 归因 |
| pilot | 无 budget_guard（有 before_full） | ❌ CLI --pilot 无 tracker | runner+CLI/server owner 若要，小改 signature 并构造 tracker |
| 实际 usage > 声明上界 | `over_reserved_usd` 可见，不掩盖 | 依赖调用方上界诚实 | 产品/配置给保守上界；不能数学保证 |

**没有在 `cost_tracker_r885.py` 可继续安全收口的端到端残项了**：不是全部理论不可消，而是需要 server/CLI 的接线和 per-call 上界配置（明确不在本轮写权限内）。若只读本报告不改 server，线上应继续把 budget 标注为「est. 软门」，不能宣称严格不超。

## 5. 文件与测试

- 修改：`src/cost_tracker_r885.py`（__init__/start_execution 预留状态；check_budget 加锁+预留字段；新增 reserve_call/settle_reservation/release_reservation）
- 新增：`tests/test_fix_ct01_final_r896.py`（7 条）
- 原始测试输出：`reports/fusion/qa/fix_ct01_final_r896_pytest.txt`（237 passed, 2 skipped in 18.66s, exit0）
- 未改旧 `FIX_CT01_r896.md` 结论；旧报告残数 1/2 的「本轮未做」现在升级为「tracker 已提供 API，server 未接」。旧 `p2_status_audit-bench.json` 的 CT-02 `already_fixed` 计数不变。
