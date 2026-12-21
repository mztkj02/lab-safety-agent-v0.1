# SERVER FINAL2 — r896（A 证据链 / B CT-01 server 接线 / C UI1-02 retention）

- 日期：2026-12-22（Asia/Shanghai）；执行：audit-server-4；**未 commit、未重启、未改 ui/index.html**。
- 本轮改动：`app/server.py` + 必要 tests；报告/测试输出。
- 新增测试：`tests/test_server_final2_r896.py` **5 passed in 1.46s**（3 CT-01 + 2 evidence）。
- 最小回归：
  - 证据/alerts 套件（`test_server_final2_r896.py`、`test_p2_handoff_alerts_ledger_r896.py`、`test_wiring_mainpath_r884.py`、`test_fix_server_r896.py`、`test_p1_pipe01_camera_integration_r896.py`、`test_debounce_r895.py`、evidence_audit 4 个文件）：**103 passed in 16.31s，exit 0**。
  - CT-01 套件（`test_fix_ct01_budget_r896.py`、`test_fix_ct01_final_r896.py`、`test_profiles_wiring_r893.py`、`test_wiring_mainpath_r884.py`、`test_fix_server_r896.py`、`test_server_final2_r896.py`、benchmark 5 文件）：**169 passed in 16.62s，exit 0**。
  - 原始 tail：`reports/fusion/qa/p2_tests_server_final2_r896.txt`（追加 103/169）。

## A. r921 证据链 server 接点 — fixed（`/api/alerts`）

- `api_alerts` 取到 `alerts` 后调用真实 `review_loop.evidence_store.verify_alert_bindings(alerts_path=base/"alerts.jsonl")`（base 尊重 `ALERT_STATE_DIR`）；不新增写入。
- 响应保留全部旧字段（`ok/schema/debounce_frames/cameras/alerts/count/shadow_only/note`），**新增**：
  - 顶层 `evidence_ok`（binding.ok）与安全摘要 `alert_bindings{ok,checked,referenced_alerts,errors}`；errors 只保留 `error` 和 alert id detail，绝不回传路径/绝对路径。
  - 正常行增加 `verified/trusted/evidence_verified=true`，其余状态保持原契约。
  - 不通过行（`alert_missing`/`alert_digest_mismatch` 对应 alert id，或 ledger/alerts 读取失败/ledger corrupt 等全局失败）仍留在列表供诊断，但强制 `confirmed=false, auto_confirm=false, status="invalid_evidence", verified/trusted/evidence_verified=false, not_trusted/invalid=true`，不当作 confirmed。
  - 验证异常 safe-fail：只记 warning，不破坏列表；默认全部视为 untrusted。
- 更新 `reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r900.py::test_alert_record_tamper_is_detected_by_evidence_verify`：旧的 “forged confirmed=true 原样暴露” gap 断言按新契约改为 API `evidence_ok=false`、row `confirmed=false/verified=false/status=invalid_evidence`（不再记录旧 gap）。
- 新测试：`test_r921_healthy_alerts_are_verified_and_keep_original_status`、`test_r921_tampered_alert_row_is_not_confirmed_by_alerts_api`；篡改行 `risk_types/status/confirmed/auto_confirm` → `/api/alerts` 不确认，`/api/evidence/verify` 也 false。
- 另修 test 自身时序 flake：`test_p2_handoff_alerts_ledger_r896.py` 的 `snap2` 会 tick 一次（ack 前仍 escalated 合法多发一次），把 `reminders_before` 基线移到 snap2 之后；ack 后不再增加的行为不变。改后该文件 4 passed。

## B. CT-01 server 接线 — fixed（analyze 主 LLM 调用 + benchmark 可用处）

- `_ct01_install_budget_llm` 的每个顶层 LLM 调用（`analyze_images` / `analyze_image` / `complete_json`；depth 防嵌套重复）从 `check→call→record` 改为 **`reserve_call` → call → `settle_reservation`**：
  - 请求前：`_ct01_reserve_for_llm_call`。普通 LLM 用 `llm.model` + token 上界 reserve；`DispatcherLLM` 时读 `llm.dispatcher.candidates()`，按 `selected[:plan.budget]` 每个候选的最坏 token 成本求和，以显式 `max_cost_usd=该总和` reserve（多候选/多 attempts 不会只按第一个候选漏占）。
  - 拒绝（未知价/超预算/预算检查异常）→ 设 `run["blocked"]`，抛 `BudgetExhausted`，**不调用原 LLM**；analyze 返回既有 402 budget_exhausted，不记假账。
  - 成功：有 1 条新 usage → `settle_reservation(id, usage, model=实际model)`；Dispatcher 多个 usage 条目 → 全程持预留，按各自 model 逐条 `tracker.record`，最后 `release`（避免不同单价串账；不会重复）。异常或无 usage → `release_reservation` 必释放（finally/except 双保险）。`run["records"]` 仍只追加真实结算行，`_r893_attach_online_cost` 的 records 计数对齐，不重复记账。
  - 保守上界（写在 server 的 CT-01 块）：prompt = `1024 + len(prompt/system+user) + images*8192` token；completion = `llm.max_tokens`（>0）否则 `4096`。未知价且无 `max_cost_usd` 不猜价：reserve_call 直接 `unknown_price`，首请求前拒绝。Dispatcher 任一候选价未知 → 同样 preflight 拒绝（保守，可能误伤多候选，边界已记）。
- `_ct01_wrap_benchmark_call`：每个模型请求前 `reserve_call`（benchmark 已知 `model` + token 上界），返回 usage 后 `settle_reservation`；异常/无 usage/settle 失败都 release；state.recorded 只在真正 settle 后 +1（仍不会与末尾 fallback 双记）。`_ct01_make_benchmark_guard` 一旦 state.blocked 即返回该 message，并继续在无 blocked 时做 check_budget 预检。
- 旧测试按新合同最小更新（不是放宽行为）：
  - `tests/test_profiles_wiring_r893.py::test_benchmark_nonmock_profile_uses_profile_endpoint_model_key`：假模型 `fake-vl-r893` 加入测试项目 price 表（测试价 0.2/0.8 USD/1M），让本机假端点请求路径继续被测试；未知价会先拒的合同由新测试覆盖。
  - `tests/test_wiring_mainpath_r884.py::test_server_real_dispatch_unreachable_endpoint_fails_closed`：给假模型 `fake-model` 配测试价（并补 price 文件），继续测“不可达端点 dispatch → failed_calls/analysis_failed”；若未配价应为未知价 preflight，不再先发。
- 新测试：
  - `test_ct01_analyze_unknown_price_is_rejected_before_first_model_call`：未定价 `mystery/no-price-model-final2` → 402 budget_exhausted、fake LLM calls==0/usage_log 空、ledger 空（首请求前拒绝，不再“先花一次再停”）。
  - `test_ct01_analyze_exception_releases_reservation_before_next_call`：异常无 usage 的第一次调用必须 release，预算 $0.006（仅够 1 次预留≈$0.00512）下第二次成功；ledger 1 行、`/api/cost/summary` execution.calls==1、active_reservations==0/reserved_usd==0。
  - `test_ct01_benchmark_concurrent_workers_never_overshoot_reserved_budget`：`workers=4,n=8` fake benchmark，预算 2.5×单次预留，fake call 持 0.18s；仅 2 次真实调用/2 个 allowed reserve、`active.max<=2`、`budget_exhausted true`、summary est≤预算、active_reservations==0。
- 边界/残余：
  - `/api/video/analyze`、`/api/stream/start` 的独立后台 `_runner` 仍无 CostTracker/reserve（FIX_CT01_FINAL §3.3 既定范围；需 per-job tracker + usage 归因），未改。
  - benchmark `run_with_pilot`/CLI 仍无 budget_guard（原 handoff）；未改。
  - Dispatcher 多候选是“按全部 selected[:budget] 最坏和先占”，可能比实际保守（超预算前拒），不会超支；未知候选价一律 preflight 拒。r893 fake 端点测试已显式配价。
  - 未改 `src/cost_tracker_r885.py`（tracker API 已有）；未改 UI。

## C. 原 UI1-02 retention — **未新增自动清理 API（handoff / 已如实文案边界）**

- 读 `code_audit_r896_ui1.md` UI1-02 与 `FIX_UI_ROUND2_r896.md §2`：UI1-02 实为 `retention_days` 无运行时消费者，上一轮已明确选择“如实文案 + 可复制手动清理命令”（UI 不会自动执行 `--apply`）；本轮 ui1 也确认 UI1-02 为手工清理边界，非 clear key。
- 复核 `scripts/cleanup_by_prefs_r885.py` → `cleanup_reports.run(apply)`：是手动 CLI，默认 dry-run；`_report_candidates` 只看目录 mtime 与 git 跟踪、KEEP 名单，不验证 event/review/evidence 引用，也不做 current/in-flight 保护；旧 `reports/<子目录>` 若目录 mtime 超过 retention 会整目录删除（其中可能含被引用的报告/证据）。在未实现引用保护前，把它搬成 server 自动删除 API 会满足不了 lead 的“保护当前/引用中文件”，删数据不可逆 ⇒ **不接**，不硬删。
- 因此 C 状态：**handoff，未做**（server 无新增 retention 删除端点/调度）；保留 UI1-02 的如实说明+手动脚本边界。若要真正自动清理，需要单独任务：以 events/review/evidence 引用为根做安全白名单+dry-run+显式确认+调度（并同步 ui），本轮不做。

## 变更文件

- `app/server.py`：A `/api/alerts` verify；B CT-01 reserve/settle/release（analyze LLM wrapper、benchmark wrapper/guard）。
- tests：新增 `tests/test_server_final2_r896.py`；更新
  `tests/test_profiles_wiring_r893.py`、`tests/test_wiring_mainpath_r884.py`、
  `tests/test_p2_handoff_alerts_ledger_r896.py`（时序 baseline）、
  `reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r900.py`（新 API 契约）。
- 报告：本文件、`reports/fusion/qa/p2_tests_server_final2_r896.txt`。
