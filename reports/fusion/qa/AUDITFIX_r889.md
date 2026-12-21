# 代码审计修复 · AUDITFIX_r889（P1/P2）

- 修复人：`auditfix-r889`（子 agent；**未 commit**）
- 输入：`reports/fusion/qa/AUDIT_CODE_r883.md`
- 范围：`src/self_evolution.py`、`src/job_runtime_r882.py`、`src/model_dispatcher_r880.py`、`src/stream_ingest_r876.py` 及对应 tests。
- **未改** `app/server.py`、`ui/index.html`、`src/llm.py`（wiring 由其他 agent 负责）。
- 结论：**AUDIT_CODE_r883 的 P1-2、P1-3、P2-1、P2-2、P2-9、P2-11、P2-12 已修**；新增 21 个测试用例，相关套件全过。

## 1. 已修条目

| 审计编号 | 级别 | 根因 | 修复 | 测试 |
|---|---|---|---|---|
| **P1-2** | P1 | `promote_strategy` 只在 `accepted is False` 时拦；缺 `dev_metrics`/None 直接放行 | 核心闸门改成 **`accepted is True` 才放行**；缺 `dev_metrics`、`accepted=None`、非 bool 真值（`"true"`/`1`）一律拒绝；`force=True` 才豁免并在 `change_log.gate_override` 留痕（含「无开发集闸门结论」）；`v0.9-rules-fast` 仅通过 `rollback_strategy(... allow_ungated_baseline=True)` 的独立白名单放行，直接 `promote_strategy` 仍拒。CLI `main.py cmd_promote` 走同一核心函数，已验证。 | `tests/test_evolution_gate.py` 新增 9 项：缺 metrics、accepted=None/"true"/1/{}、accepted=True 通过、force 留痕、基线白名单只限回滚、CLI 路径 |
| **P1-3** | P1 | `_feed` 在取下一帧**之前**按 `submitted >= max_frames` 判截断；成本按 `submitted*单价 >= 上限` 判，导致多花一帧且恰好花完预算误报超限 | 改为先 `next(iterator)`，拿到下一帧后再判：帧数恰好等于 `max_frames` 且无后续帧 → `truncated=False, completed=True`；成本按 `(submitted+1)*单价 > max_cost + 1e-9` 判，恰好等于预算放行、下一帧超预算则拒；`$0.05 / $0.02` 现在只提交 2 帧（$0.04） | `tests/test_job_runtime_r882.py` 新增 3 项：`==max_frames` 不截断、预算恰好用完不超限、下一帧超预算不多花 |
| **P2-1** | P2 | `AdaptivePolicy.observe` 在 `workers >= cap` 时先 return，永远走不到 idle 降并发 | 调整顺序：先累计/处理 idle，再走 cap 拦截；满 cap 空闲按 `idle_rounds` 逐级减到 `min_workers`（≥1）；满 cap 且真在忙仍 `hold cap` | `test_policy_decreases_when_idle_at_cap`（4→1 往返 + 满 cap 忙时 hold） |
| **P2-2** | P2 | `FrameJob.from_any` 异常静默 `continue`；`jobs_from_frames` 缺序号的 dict 全落 `frame_no=0` 互相当重复丢掉 | `_feed` 记录 `invalid_jobs` 计数 + 前 3 条原因，写入 `summary` 与 `progress`；`jobs_from_frames` 无显式序号时用 `position` 兜底（偏移仍加在 `frame_no` 上，`t_seconds` 保持相对位置） | `test_job_runtime_records_invalid_frames_in_summary`、`test_jobs_from_frames_uses_position_when_index_missing` |
| **P2-9** | P2 | `_with_deadline` 超时后守护线程继续跑，迟到的 `VideoCapture` 无路径 release | `_with_deadline` 接收 `cancel_event`/`on_timeout`：超时后置取消位、调用清理回调、给 worker 0.2s 收尾窗口；`probe` 的 `read_one` 与 `grab_frames` 的 open 都登记 capture，超时回调 release 叫醒阻塞 read；open 在超时后才返回时，worker 见 cancel 就地 release；`finally` 仍兜底 release | `tests/test_stream_ingest_r876.py` 新增 4 项：daemon/cancel/on_timeout、probe read 超时释放、probe open 迟到释放、grab open 迟到释放；断言 `stream-ingest-io` 线程退出 |
| **P2-11** | P2 | `append_ledger` 的「读尾 hash → 写新行」无锁；并发 worker 同父断链 | 模块级 `threading.Lock` 包住整段读改写+追加，追加后 `flush` + `fsync`（失败吞掉不影响返回）；8 线程×25 条并发 append 后 `verify_ledger` 整链通过、无丢行 | `tests/test_dispatcher_r880.py::test_ledger_concurrent_appends_keep_hash_chain` |
| **P2-12** | P2 | 自进化 cases/versions 读改写无锁，非原子写；并发反馈/提案会丢 case、撞版本号 | 公开写入口（record_feedback / record_review_case / withdraw_* / propose_strategy_version / promote_strategy / record_gate_decision / rollback_strategy）统一 `_EVOLUTION_LOCK`（`RLock`，rollback→promote 可重入）；所有写盘走同目录唯一 tmp + `os.replace`（`_atomic_write_text`），覆盖 cases / strategy / rules / gate 决策 / 撤回 / 规则库 | `tests/test_selfevo_concurrency_r889.py`：24 线程并发反馈不丢 case；10 线程并发提案版本号唯一；无 `.tmp` 残留 |

### 关键位置（当前工作树）

- `src/self_evolution.py:40` 基线白名单；`:43` 原子写；`:60` `_locked`；`:880-940` 闸门与豁免留痕；`:1095-1101` 回滚传白名单标记。
- `src/job_runtime_r882.py:626-660` 降并发/ cap 顺序；`:1222-1246` 取帧后再判上限；`:1096`/`:1193`/`:1337` invalid 计数；`:1434` frame_no 兜底。
- `src/model_dispatcher_r880.py:637` `_LEDGER_LOCK`；`:647` 锁内读改写+追加。
- `src/stream_ingest_r876.py:758` 新 `_with_deadline`；`:1005`/`:1024` probe 清理；`:1137`/`:1164-1167` grab_frames open 清理。
- 测试：`tests/test_evolution_gate.py`、`tests/test_selfevo_concurrency_r889.py`（新）、`tests/test_job_runtime_r882.py`、`tests/test_dispatcher_r880.py`、`tests/test_stream_ingest_r876.py`。

## 2. 测试结果

运行环境：项目 `.venv\Scripts\python.exe`（pytest 9.2.0），`PYTHONIOENCODING=utf-8`。

```text
pytest -q tests/test_job_runtime_r882.py tests/test_dispatcher_r880.py \
  tests/test_stream_ingest_r876.py tests/test_reviewloop_fix_r841.py \
  tests/test_selfevo_api_r791.py tests/test_cleanroom_r864.py \
  tests/test_ui_click_fixes_r866.py tests/test_evolution_gate.py \
  tests/test_evolution_miss.py tests/test_selfevo_concurrency_r889.py \
  tests/test_evolution_round2.py tests/test_shadow_evidence_store.py \
  tests/test_server_api.py
=> 271 passed, 2 skipped in 94.99s
```

补充：

```text
pytest -q tests/test_gui_controls_r855.py  => 16 passed in 9.44s
pytest -q tests/test_evolution_gate.py tests/test_evolution_miss.py tests/test_selfevo_api_r791.py => 27 passed in 1.52s
pytest -q tests/test_job_runtime_r882.py tests/test_dispatcher_r880.py \
  tests/test_selfevo_concurrency_r889.py tests/test_evolution_gate.py \
  tests/test_evolution_miss.py tests/test_selfevo_api_r791.py
=> 120 passed in 11.07s（完整输出存 reports/fusion/qa/auditfix_r889_pytest.txt，exit=0）
```

- 核对后的收集数（7 个核心文件）：**193 tests** = job_runtime 43 + dispatcher 48 + stream 73 + selfevo_concurrency 2 + evolution_gate 18 + evolution_miss 6 + selfevo_api 3。
- 审计给出的 `tests/test_evidence_gap_r831.py` 在当前工作树**不存在**（`Get-ChildItem tests` 无此文件，可能已改名/并入 `test_active_evidence*`），故未列入；其余点名的相关文件均跑。
- 新增测试：**21 个**（evolution_gate 9 + job_runtime 3 + dispatcher 1 + stream 4 + concurrency 2 + job_runtime P2-2 2；按测试项计）。
- 说明：13 文件组合运行终端显示 `exit code 1`，但 pytest 自身汇总为 `271 passed, 2 skipped`、无 failed/error，stderr 仅 OpenCV `WARN ... Stream timeout`（PowerShell 把重定向的 stderr 记为错误流的已知行为）；不含 stream 的 6 文件核心套件单独重跑 exit=0（120 passed，见 `reports/fusion/qa/auditfix_r889_pytest.txt`）。

## 3. 未修 / 边界说明

- **P2-10 / P3-7（stream query-token 打码）**：检查当前工作树时 `redact_url` / `_sanitize_error` / `_mask_text` 已由并行改动实现（含 query/fragment 敏感键与无 `//` userinfo 兜底），且 `test_cli_grab_output_masks_url_query_token` 等用例通过；**不是本次 r889 改的**，我只确认现状，未重复修改。
- **P2-9 残留限制**：Python 无法强杀卡在 C 扩展里的 cv2 调用。当前保证是：worker 为 daemon（不拖住进程退出）、超时置 cancel、已登记 capture 必 release、迟到的 capture 必在 worker 内释放；若 `release()` 仍无法叫醒个别 cv2 版本的阻塞 read，该 daemon 线程可能短暂残留到 C 调用返回，但不会再泄漏已登记句柄，也不会无限累积已返回的 open 结果。未做 `probe` 同 URL in-flight 去重（审计建议项，非必需）。
- **P2-12 跨进程**：`_EVOLUTION_LOCK` 是进程内 `RLock`（Flask threaded 场景已覆盖）；未加文件锁/跨进程锁，多进程 CLI 同时写仍可能后写覆盖。原子 `os.replace` 保证不会读到半截 JSON。
- **不在本任务可改范围、未修**：P2-3/P3-1（`src/llm.py`）、P2-4/5/6/8/14/P1-1/P1-4/P0-1（`app/server.py`、`ui/index.html`、`pipeline.py` 等）、P2-7（`report_pdf_r875.py`）、P2-13（`video_analyzer_r876.py`）；这些留给对应 owner 的 wiring/后续轮次。
- **P3 未动**：P3-12（`_emitted` 无上限、`close()` join 当前线程）等 P3 项未改。

## 4. 验证证据（新增测试清单）

- `tests/test_evolution_gate.py`：`test_promote_refuses_missing_dev_metrics`、`test_promote_refuses_non_true_accepted`（4 参数）、`test_promote_allows_accepted_true`、`test_force_exempts_missing_metrics_and_leaves_override`、`test_baseline_rollback_whitelist_is_rollback_only`、`test_cli_promote_path_refuses_ungated_draft`。
- `tests/test_job_runtime_r882.py`：`test_policy_decreases_when_idle_at_cap`、`test_job_runtime_exact_max_frames_is_not_truncated`、`test_job_runtime_exact_cost_budget_is_not_limit_hit`、`test_job_runtime_records_invalid_frames_in_summary`、`test_jobs_from_frames_uses_position_when_index_missing`。
- `tests/test_dispatcher_r880.py`：`test_ledger_concurrent_appends_keep_hash_chain`。
- `tests/test_stream_ingest_r876.py`：`test_with_deadline_sets_cancel_and_calls_on_timeout`、`test_probe_timeout_releases_capture_and_unblocks_read`、`test_probe_timeout_during_open_releases_late_capture`、`test_grab_frames_timeout_during_open_releases_late_capture`。
- `tests/test_selfevo_concurrency_r889.py`：`test_concurrent_record_feedback_loses_no_cases`、`test_concurrent_propose_allocates_unique_versions`。
