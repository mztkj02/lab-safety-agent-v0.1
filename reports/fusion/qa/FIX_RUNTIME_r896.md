# FIX_RUNTIME_r896 — RT-01 / RT-02 / RT-03 / ST-01 修复记录

- 轮次：r896 修复任务（lead 指派 audit-runtime）
- 范围：`src/job_runtime_r882.py`、`src/streaming.py`、`tests/test_job_runtime_r882.py`（仅同步 2 条受语义变化影响的旧测）、新增 `tests/test_runtime_fix_r896.py`
- 未改：app / ui / configs / model_dispatcher；未 commit、未重启、未删数据、未打印 key；未联网、未调模型
- 原始测试输出：`reports/fusion/qa/fix_runtime_r896_pytest.txt`
- 快照：改后 `src/job_runtime_r882.py` 1918 行（sha256 前16 `f185efeb4ec13b86`），`src/streaming.py` 1155 行（`1ca4d82536a45039`）

## 0. 结果一览

| ID | 级别 | 改法（一行） | 新增/相关测试 |
|---|---|---|---|
| RT-01 | P1 | `ReorderBuffer.tick()` 对「下一号缺席」补 `stale_timeout` skip 占位；从更晚结果首次出现起计时 | `test_r896_rt01_*` ×2 + 旧 2 条改为新语义 |
| RT-02 | P1 | dispatcher 适配器校验 payload schema；缺字段/错类型/状态冲突 → `ok=False,status="invalid_response"`；字符串 risk_types 归一为单元素 | `test_r896_rt02_*` ×5 用例 |
| RT-03 | P1 | `job_timeout_s`（默认 120s）超时释放 worker；`stop()` 立即把在飞等待放弃为 `status="cancelled"`（daemon 辅助线程） | `test_r896_rt03_*` ×2 |
| ST-01 | P1 | 慢任务 `task_timeout_seconds`（默认 120s）超时归还 `_slow_pending` 槽并记降级；`close()` 放弃在飞慢任务不再无限等 | `test_r896_st01_*` ×2 |

**测试：修前新回归 11 failed in 1.64s → 修后 84 passed in 3.06s**（含新回归 11、原 job_runtime/streaming 68 改后通过、benchmark_streaming 5）。最终命令与原文见 §5。

## 1. RT-01 — 缺口超时现在能推进前缀

- 位置：`src/job_runtime_r882.py:347,396-510`（`_gap_wait_since`、`tick`、`_sync_gap_wait`、`_drain`）
- 改法：
  1. `_pending` 中 `next_frame_no` 迟到/永不返回时，旧 `tick()` 只看已有 pending 的结果，永远不会为「不存在的下一号」造占位，只能等 window 溢出（64 帧）或 flush。
  2. 新增 `_gap_wait_since`：仅当**有更晚的 pending 结果在等**时开始计时（结果首次乱序到达时），不是从 buffer 创建时计时，避免「模型整体慢 10s 但都正常」被默认 5s 误杀。
  3. `tick(now)` 在 `now - _gap_wait_since >= stale_after_s` 时，对 `next_frame_no .. min(pending)-1` 的每个缺口号写 `FrameResult(ok=False, skipped=True, skip_reason="stale_timeout", t_seconds=None)`，计入 `stale_skips` 与 `dropped`，随后 `_drain` 正常发前缀；迟到真值变 duplicate，不覆盖占位。
  4. `_drain` 有推进时清 `_gap_wait_since`；每次 push/skip/tick 用 `_sync_gap_wait` 维护等待起点；`window` 溢出、flush、stale_after_s=None 的旧行为保留（window 仍记 `gap_skips`）。
- 旧语义测试同步：`test_reorder_stale_timeout_fills_missing_next_and_marks_pending_skip`、`test_job_runtime_stale_timeout_marks_pending_as_skip` 按新语义改断言（0 号也变 skip，`stale_skips=3`、`ok=1`、迟到 0 记 duplicate）。
- 新回归（`tests/test_runtime_fix_r896.py`）：
  - `test_r896_rt01_missing_next_frame_times_out_and_advances_with_placeholder`：FakeClock 0→4.9s tick=[]，→5.1s tick 发射 [1,2] 两个 skip、next=3、stale_skips=2；迟到 1 被丢。
  - `test_r896_rt01_gap_timeout_does_not_wait_for_window_or_flush`：window=64 时 5.1s 即发 [0,1]，不依赖 window/flush。
- 需求边界：`stale_after_s=None` 时仍只靠 window/flush；超时只在有结果到达触发 tick（没有独立定时器，未改原设计）。

## 2. RT-02 — dispatcher payload 缺 schema fail-closed

- 位置：`src/job_runtime_r882.py:1663-1727`（`build_dispatcher_analyze_fn.analyze`）
- 改法：
  - `data` 非 Mapping 时尝试 `json.loads(text)`，失败/空 → 不再 `{}`，而是 `invalid_response`。
  - 必须至少含 `predicted_risk_types` / `risk_types` / `status` 之一，否则 `ok=False,status="invalid_response",error="dispatcher payload missing schema..."`。
  - `risk_types`：list/tuple/set 必须是 str 元素；单个 str 归一为 `[str]`（不再 `list("spill")` 拆字符）；其它类型 invalid。归一化用 `_normalize_risk_types`。
  - `status`：必须是 str；只接受 yes/no（casefold）；缺省按 risk_types 是否非空；`status=no` 但有 risk_types / `status=yes` 但 risk_types 为空 → invalid。
  - 失败结果仍带 `extras`（model_used/fallback_used/latency），`ok=False` 进入 failed 计数，不再计入无风险。
- 新回归：`test_r896_rt02_missing_schema_fails_closed`（{}、{foo:1}、{answer:...} 三个参数化）、`test_r896_rt02_string_risk_types_is_normalized_not_split`、`test_r896_rt02_rejects_bad_types_and_conflicting_verdict`（数字/冲突/最小 `{"status":"no"}`）。
- 兼容性：原有 job_runtime 适配器测试（data 有 predicted_risk_types 或 text JSON 有 risk_types）全部通过。

## 3. RT-03 — 在飞超时 + stop 立即取消等待

- 位置：`src/job_runtime_r882.py:80,762,779,938-1068,1113-1116,1203,1500,1762`；`tests/test_runtime_fix_r896.py`
- 参数：`AdaptivePool` / `JobRuntime` / `run_stream_jobs` 新增 `job_timeout_s: Optional[float] = DEFAULT_JOB_TIMEOUT_S`（**默认 120s**；`None` 关闭超时；有限正数校验）。
- 改法：
  1. `AdaptivePool._run_attempt()` 把单次 `analyze_fn(job)` 放进 daemon 辅助线程，worker 以 50ms 粒度等 `done/abort/deadline`；到期返回 `("timeout", None)`，`_analyze` 产 `FrameResult(ok=False,status="timeout",error="analyze timeout after ...")`，**不重试**，worker 槽立即归还。`attempts`/`retries` 照旧。
  2. `stop()` / `close(drain=False)` 置 `_abort_event`，等待中的 worker 立刻返回 `("cancelled", None)` → `FrameResult(ok=False,status="cancelled",error="cancelled by pool.stop()")`。`close(drain=True,timeout=...)` 的 drain 超时也会置 abort 兜底。`run()` 的 `_pool.drain()` 因此不再被挂死调用卡死。
  3. `stats()` 新增 `timeouts`、`cancelled`；`JobRuntime._finish` 的 `summary` 同步写 `timeouts`、`cancelled`。
  4. `_run_attempt` 捕获 `BaseException`（辅助线程内）并交回 worker 归并，避免 BaseException 让 `_in_flight` 永不回退（r896 次要观察 #2 一并兜住）。
- 新回归：
  - `test_r896_rt03_job_timeout_frees_worker_and_marks_frame_failed`：analyze sleep 0.8s、`job_timeout_s=0.05` → run <0.5s 返回，frame `ok=False,status=timeout`，`summary.failed=1,timeouts=1`，`pool.in_flight=0,pool.timeouts=1`，`completed=True`。
  - `test_r896_rt03_stop_does_not_wait_for_hung_inflight_job`：analyze 阻塞在 Event 30s；`stop()` 在 0.4s 内返回、run 线程 1.5s 内结束、`pool.in_flight=0,cancelled>=1`。
- 局限（写进报告，未夸大）：Python 线程不可硬杀，超时/stop 只释放 **worker 槽**，被放弃的 daemon 辅助线程可能继续跑到它自己返回（可能继续占连接/额度）；真正取消需客户端超时配合。`job_timeout_s=None` 恢复旧行为（stop 也会等在飞调用）。高并发每帧多起 1 个辅助线程，有线程创建开销，测试套件 68→纳新共 84 passed 未发现回归。

## 4. ST-01 — 慢任务超时 + close 不再等挂死慢任务

- 位置：`src/streaming.py:35-43,105-107,380-384,503,940-1004`（`_call_slow_task`、`_slow_abort`、timeout 分支）
- 配置：`slow_path.task_timeout_seconds` 可选，默认 **120s**；`None` 或 `<=0` 关闭超时；`_validate_config` 校验非负。未改 `configs/streaming.json`。
- 改法：
  1. `_run_slow` 不再直接在 executor 线程里调 `task(...)`，改调 `_call_slow_task`：把 callable 放 daemon 辅助线程里执行，executor 的 supervisor 只等 `done/deadline/_slow_abort`（50ms 粒度）。
  2. 超时抛 `_SlowTaskTimeout`：`_run_slow` 记 `slow_timeouts`、`slow_timeouts_{name}`、`slow_errors`、`slow_errors_{name}`，并 `_degrade(name, "timeout: ...")`；**finally 照旧 `_slow_pending -= 1`**，下一个关键帧可重新调度（不再被 slow_rejected 永久拒绝）。
  3. `close()` 在 join fast worker/reader 后置 `_slow_abort`：在飞慢任务的 supervisor 立刻抛 `_SlowTaskCancelled`（记 `slow_cancelled`），排队中的任务进 `_call_slow_task` 开头即取消，`ThreadPoolExecutor.shutdown(wait=True)` 因而快速返回；不把「close 取消」算成 slow_errors。
  4. `stop()` 单独调用仍不 abort 慢任务（保持原行为：stop 只停读帧/fast worker，close 负责关慢池）。
- 新回归：
  - `test_r896_st01_slow_task_timeout_releases_pending_slot_and_recovers`：vlm block 30s，`task_timeout_seconds=0.05` → 0.8s 内置 `slow_timeouts==1`、`workers.slow_pending==0`、`degradations["vlm"]` 含 timeout；再处理关键帧能再次 `slow_scheduled==["vlm"]`（旧代码永久 slow_rejected）。
  - `test_r896_st01_close_aborts_hung_slow_task_quickly`：vlm block 30s 且 timeout=30s，`close()` 线程 0.6s 内结束（旧代码会等到 30s 任务返回）。
- 局限：被放弃的 daemon 辅助线程仍会继续跑；fast detector 挂死时 `close()` 仍按原文档等待（本次 ST-01 只修慢任务超时/槽泄漏/慢任务 close 无限等）；事件 sink 队列无界等 RT-11 之外的事未改。

## 5. 测试记录与命令

### 5.1 修前失败（先写测试）

`D:\XHHinfo\tmp\fix_runtime_r896_prefix_fail.txt` 摘要：

```
11 failed in 1.64s
FAILED test_r896_rt01_missing_next_frame_times_out_and_advances_with_placeholder
FAILED test_r896_rt01_gap_timeout_does_not_wait_for_window_or_flush
FAILED test_r896_rt02_missing_schema_fails_closed[payload0..2]
FAILED test_r896_rt02_string_risk_types_is_normalized_not_split
FAILED test_r896_rt02_rejects_bad_types_and_conflicting_verdict
FAILED test_r896_rt03_job_timeout_frees_worker_and_marks_frame_failed
FAILED test_r896_rt03_stop_does_not_wait_for_hung_inflight_job
FAILED test_r896_st01_slow_task_timeout_releases_pending_slot_and_recovers
FAILED test_r896_st01_close_aborts_hung_slow_task_quickly
```

（失败原因分别是：旧 tick 不补缺口；旧适配器 `int` 不可迭代/缺 schema 当 no；`run_stream_jobs`/`JobRuntime` 无 `job_timeout_s` 参数；无 `slow_timeouts` 计数；close 被慢任务拖住。）

### 5.2 修后最终回归（原文写入 `reports/fusion/qa/fix_runtime_r896_pytest.txt`）

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m pytest tests\test_job_runtime_r882.py tests\test_streaming.py tests\test_runtime_fix_r896.py tests\test_benchmark_streaming.py -q -p no:cacheprovider --tb=short
```

结果：**84 passed in 3.06s**（exit 0）。其中 `test_runtime_fix_r896.py` **11 passed**；`test_job_runtime_r882.py` + `test_streaming.py` **68 passed**；`test_benchmark_streaming.py` **5 passed**。另单跑两条改语义的 stale 测试 5 轮均为 2 passed（时序用例原就有 sleep，保持 wildcard 容差）。

### 5.3 本次改动的文件

- `src/job_runtime_r882.py`（RT-01/RT-02/RT-03）
- `src/streaming.py`（ST-01）
- `tests/test_job_runtime_r882.py`（仅更新 2 条旧 stale 断言到新语义：`test_reorder_stale_timeout_fills_missing_next_and_marks_pending_skip`、`test_job_runtime_stale_timeout_marks_pending_as_skip`）
- `tests/test_runtime_fix_r896.py`（新增 11 个回归）
- `reports/fusion/qa/FIX_RUNTIME_r896.md`（本文件）
- `reports/fusion/qa/fix_runtime_r896_pytest.txt`（原始 pytest 输出）
- 临时探针仅 `D:\XHHinfo\tmp` 下；未写仓库其它文件。

## 6. 未修 / 后续可接

- RT-04（`_latencies` deque 锁外迭代）未在本次任务范围，未改；RT-05（max_frames 多取一帧）、RT-06、RT-07、RT-08、RT-09、RT-10、RT-11、ST-02/03/04 同前报告，未改。
- r896 审计里 r883 仍存在项未动：RT-09（`_emitted/_result_times/_seen` 无界）、RT-10（on_progress 内 stop join 当前线程）。
- `stale_after_s` 仍无独立定时器（只在结果到达时 tick）。`job_timeout_s` 默认 120s、`task_timeout_seconds` 默认 120s 可在接线配置中覆盖；默认值可能需要 lead 按真实模型延迟确认。
- 新增 `timeouts`/`cancelled` 统计字段、`slow_timeouts`/`slow_cancelled` 计数，接入方若不认识可在展示层忽略；没有改现有字段含义（`failed_processing`、`slow_errors` 还会计入 timeout 失败）。
