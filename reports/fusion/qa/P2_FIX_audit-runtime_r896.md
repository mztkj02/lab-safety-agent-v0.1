# P2_FIX_audit-runtime_r896 — P2_TRIAGE `## audit-runtime` 11 条处置

- 任务：处理 `reports/fusion/qa/P2_TRIAGE_r896.md` 的 `## audit-runtime — 11 条`（R896-RT-04..11、R896-ST-02..04）
- 唯一写者：`src/job_runtime_r882.py`、`src/streaming.py`；新增 `tests/test_runtime_p2_r896.py`（12 个测试）
- 结论：**11 / 11 fixed**（先写失败回归再修；0 already_fixed / 0 wontfix / 0 handoff）
- 未 commit、未重启、未删数据、未联网、未调模型；没有改 app/server/ui/configs
- 原始输出：`reports/fusion/qa/p2_tests_audit-runtime.txt`；状态 JSON：`reports/fusion/qa/p2_status_audit-runtime.json`

## 1. 结果与验证

- 先红：`tests/test_runtime_p2_r896.py` → **12 failed in 1.82s**（`D:\XHHinfo\tmp\fix_runtime_p2_prefix_fail.txt`）。
- 修后：`tests/test_runtime_p2_r896.py` → **12 passed**；连同前序回归（`test_runtime_fix_r896.py` 11、`test_job_runtime_r882.py`、`test_streaming.py`、`test_benchmark_streaming.py`）**
  96 passed in 4.14s**（exit 0，`p2_tests_audit-runtime.txt`）。
- 前序 `fix-runtime-r896` 的 4 条 P1（RT-01/02/03、ST-01）仍未回退；96 passed 覆盖了本 P2 轮所有修改。
- 复现/回归测试全部 fake、零网络；`python -m py_compile src\job_runtime_r882.py src\streaming.py` 通过。

## 2. 逐条

| ID | 状态 | 改法（要点） | 回归测试 |
|---|---|---|---|
| R896-RT-04 | fixed | `_scale_lock` 串行 `_maybe_scale`；`_latencies` 在 `_cond` 内用 `list()` 快照后再算 p50；`_proxy_lag`/`latency_stats` 同锁快照；worker 末行 `_maybe_scale` 加 try/except | `test_rt04_maybe_scale_reads_latency_snapshot_not_live_deque` |
| R896-RT-05 | fixed | max_frames 判定移到 `next(iterator)` 之前；用 `_total` 判断 truncated，未知 iterator 标 `limit_reached=True`；成本检查仍在 next 后保持原 exact-budget 语义 | `test_rt05_max_frames_does_not_pull_blocking_next_item` |
| R896-RT-06 | fixed | `FrameJob.from_any(..., position=)`；`_feed` 按读取顺序传 0-based position；`AdaptivePool.submit` 两元组也用 `_submitted` 位置补号 | `test_rt06_two_tuple_jobs_use_sequence_positions_not_all_zero` |
| R896-RT-07 | fixed | `summary.dropped = buffer_dropped + pool_dropped`，新增两个分项；`progress.dropped` 同样合计 | `test_rt07_summary_and_progress_dropped_include_pool_queue_drops` |
| R896-RT-08 | fixed | `JobRuntime.run()` 第二次调用抛 `RuntimeError("JobRuntime 单次使用…")`，不再静默返回上一轮 frames | `test_rt08_second_run_raises_instead_of_returning_stale_frames` |
| R896-RT-09 | fixed | `DEFAULT_RETAIN_FRAMES=10000`；`_emitted` 为 `deque(maxlen=retain_frames)`，增量全量 summary；`_emitted_total`；删 `_result_times`、`_seen`；新增 `retain_frames`/`frames_retained` | `test_rt09_retention_bounds_frames_but_summary_and_progress_count_all`、`test_rt09_unused_result_times_and_redundant_seen_are_not_kept` |
| R896-RT-10 | fixed | `close()` join 跳过当前线程；worker 内调用 close 时不再 join 其他 worker（避免其他 worker 卡在 `_progress_lock` 与 join 的环）；返回看非当前线程存活 | `test_rt10_close_from_worker_does_not_join_current_thread` |
| R896-RT-11 | fixed | 新增 `_progress_lock`，`_emit_progress` 的间隔判断/快照/回调全部串行化 | `test_rt11_on_progress_callbacks_are_serialized_and_monotonic` |
| R896-ST-02 | fixed | `events.sink_queue_maxsize`（默认 10000，0=无界）；有界 queue + `put_nowait`；满则丢新事件、`events_dropped`/`event_sink_queue_full`、`_degrade("event_sink")`；`flush_events` 的 put 尊重 timeout；stats 加 `event_sink_queue_maxsize` | `test_st02_event_sink_queue_is_bounded_and_drops_are_counted` |
| R896-ST-03 | fixed | 新增 `_later_timestamp`；`last_seen_at` 与升级分支的 `timestamp` 都只增不减 | `test_st03_out_of_order_dedup_does_not_move_last_seen_at_backwards` |
| R896-ST-04 | fixed | 新增 `_redact_url_credentials`；`cannot open`/`video not found` 错误、`_source_error` 写入前脱敏；stats 的 `source_error`/`degradations` 再脱敏一层 | `test_st04_source_errors_redact_rtsp_credentials` |

## 3. 详细改法（行号以本轮修后为准）

### R896-RT-04 — deque 无锁迭代
- `src/job_runtime_r882.py`：`_scale_lock` 在 `AdaptivePool.__init__` 建立；`_maybe_scale()` 包 `_scale_lock` → `_maybe_scale_serialized()`；`latency` 与 `_latencies` 的 p50 在 `with self._cond` 内从 `list(self._latencies)` 算；`_proxy_lag`、`latency_stats` 在 `_cond` 内取 `list` 快照。worker 的 `_maybe_scale()` 调用包 try/except，防止次生异常杀 worker。
- 旧行为：`_percentile(self._latencies, 0.5)` 直接把活的 deque 传给 `sorted(generator)`，另一 worker `append` 时 CPython 会抛 `RuntimeError: deque mutated during iteration`；修后 `_percentile` 收 list 快照（回归断言 captured type == "list"）。

### R896-RT-05 — max_frames 多拉一帧
- `_feed` 先 `if submitted >= max_frames` 再 `next()`；到限不再等下一帧；`_limit_reached` 新标志。`truncated = bool(_total is not None and _total > _submitted)`：list 10/max4 → True（原测试过），list 5/max5 → False（原测试过）；未知长度 iterator 到限只 `limit_reached=True,truncated=False,completed=True`。
- 成本检查留在 next 之后，**没有**改变 exact-budget（5 帧×0.02、预算 0.10 → 非 limit hit；6 帧时 hit）的 r889 语义。这一点在初版改动中一度回归，已改回并跑原测试。
- `progress`/`summary`/result 顶层均新增 `limit_reached`。

### R896-RT-06 — 两元组全部 frame_no=0
- `FrameJob.from_any(..., position: Optional[int]=None)`：`len(raw)==2` 时 `frame_no=0 if position is None else int(position)`（直接调 from_any 的旧默认 0 保留）；3 元组不变。
- `JobRuntime._feed` 维护 `position`（每 next 一个 item +1，传 `position-1`）；`AdaptivePool.submit` 对非 FrameJob 的两元组用 `self._submitted` 补位置。两元组 `run_stream_jobs` 3 帧 → calls/frames [0,1,2]，duplicates=0。

### R896-RT-07 — dropped 对账
- `summary` 新增 `buffer_dropped`、`pool_dropped`；`dropped = buffer_dropped + pool_dropped`。`progress` 同步三值。`res['pool']['dropped']` 仍是原有 pool 统计。
- 回归：10 帧、worker=1、0.05s analyze、started 后 stop → `pool.dropped>0` 时 `summary.dropped == buffer+pool` 且 `progress.dropped == summary.dropped`。

### R896-RT-08 — run() 单次使用
- `JobRuntime.run` 开始处 `if self._run_started_at is not None: raise RuntimeError("JobRuntime 单次使用…")`；防止第二次 run 继续累加 `_submitted` / 返回上一轮 `_emitted`。
- 第一轮正常；第二轮 `pytest.raises(RuntimeError, match="单次使用")`。

### R896-RT-09 — 连续流内存有界
- `DEFAULT_RETAIN_FRAMES: Optional[int] = 10000`（加入 `__all__`）；`JobRuntime.__init__` 与 `run_stream_jobs` 新增 `retain_frames` 参数（None=全量旧行为；正整数）。
- `_emitted = deque(maxlen=_retain_frames)`；新增 `_emitted_total` 与 10 个累加字段（ok/failed/skipped/with_risk/risk_counts/first-last frame_no/first-last t）；`_record_emitted` 逐条累计；`_finish` 用 `_summary_snapshot()`（全量）而非 `_summarize(frames)`（只保留窗口）。
- 结果：`frames` 只回最近 N 条（`frames_retained`、`retain_frames`）；`progress.emitted` 是全量累计（`emitted_retained` 是当前保留数）。旧 10 条/小测试仍 `len(frames)==progress.emitted`。`retain_frames=None` 则恢复全量语义（仍无界）。
- 删除从未读取的 `_result_times` 与冗余 `_seen`：`ReorderBuffer.push/skip` 已先判 `frame_no < next_frame_no`，已发射号必小于 next，无需永久 set。
- 注意（行为变更）：默认超过 10000 帧时 `res["frames"]` 不再包含全部（此前包含）；summary/progress 仍全量。调用方若要所有 frame dict 可显式 `retain_frames=None`。`_summarize(frames)` 静态方法保留给外部/测试，但 `_finish` 不再用它。

### R896-RT-10 — 回调里 stop/close join 当前线程
- `AdaptivePool.close`：`current = threading.current_thread()`；逐线程 join 时跳过 current；`called_from_worker = any(t is current ...)`，若是 worker 调用则也跳过其他 worker 的 join（否则其他 worker 可能正等当前 worker 持有的 `_progress_lock`，join 会被卡到 timeout）；返回 `not any(t.is_alive() for t in _threads if t is not current)`。
- 直接回归：on_result 回调里调 `pool.close(timeout=1.0)`，旧代码 errors 里出现 `RuntimeError('cannot join current thread')`，修后 errors==[] 且 closed=True。`JobRuntime.stop()` 从 `on_progress` 调用同样不再抛。

### R896-RT-11 — on_progress 并发/乱序
- `JobRuntime.__init__` 新增 `self._progress_lock = threading.Lock()`；`_emit_progress` 在锁内重新取 `now`、做进度间隔判断、更新 `_last_progress_at`、调用 `self._on_progress(self.progress())`（progress 自取 `_lock`，无锁反序）。两个以上 worker 同时完成时回调不再并发；快照 processed 单调不降。
- 测试：4 worker、12 帧、回调 sleep 0.03s 测 active 最大值 == 1（旧实现实测 4），seen 单调，≥12 次。
- 说明：仍可能在慢回调期间阻塞其他 worker 的 `_emit_progress`（因为回调是同步的）；未改成独立分发线程。这是有意的 P2 最小修，不改变调用时序预期。

### R896-ST-02 — event_sink 队列无界
- `src/streaming.py`：新增 `DEFAULT_EVENT_QUEUE_MAXSIZE=10000`；`events.sink_queue_maxsize` 非负 int 校验（0=无界）；`_event_queue` 用 `queue.Queue(maxsize=...)`。
- `_emit_event`：`put_nowait((sink_row,None))`；`queue.Full` → `_count("events_dropped")`/`_count("event_sink_queue_full")`/`_degrade("event_sink", "queue full ...")`，然后照常返回 `[sink_row]`（事件仍在内存 `_events`，只是 sink 收不到）。不让 fast worker 阻塞。
- `flush_events` 的 barrier `put` 改为 `put(..., timeout=timeout)`，满且超时抛 TimeoutError（旧实现会无 timeout 一直卡在 queue 满）；`stats` 增 `event_sink_queue_maxsize`。
- 回归：`sink_queue_maxsize=2`、阻塞 sink 连续 8 个不同 key `_emit_event` → `event_sink_queue_depth<=2`、`events_dropped>=1`、`degradations['event_sink']` 有 queue full；旧实现 depth=7。

### R896-ST-03 — 事件时间倒退
- 新增 `_later_timestamp(existing, incoming)`（`_parse_timestamp` 比较；失败时 str 比较；空值保留非空）。
- `_emit_event` 的非升级路径：`last_seen_at = _later_timestamp(existing.last_seen_at, row.timestamp)`；升级路径先算 `newest_seen`/`newest_ts`，`existing.update(incoming)` 后把 `last_seen_at`、`timestamp` 再用较新值覆盖，保留 `event_id/first_seen_at/count`。
- 回归：先 06:00:10 后 06:00:00 同 key → timestamp 与 last_seen_at 均 06:00:10，count=2（旧实现两者都被改成 06:00:00）。

### R896-ST-04 — RTSP 凭据泄漏
- 新增 `_URL_USERINFO_RE = re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*://)([^\s/@:]+)(?::[^\s/@]*)?@")` 与 `_redact_url_credentials`（`\1***:***@`）。
- `video not found`、`cannot open video/camera source` 的 f-string 对 source 先脱敏；`_reader_loop` 捕获的 `_source_error` 整体脱敏后再存/`_degrade`；`stats()` 的 `source_error` 和 `degradations` 值再次脱敏（深度防御）。
- 回归：monkeypatch `sys.modules['cv2']` 为 `VideoCapture → _NotOpen`（无网络）；`rtsp://alice:s3cr3t@127.0.0.1:8554/live` → `repr(stats())` 不含 s3cr3t/alice，`source_error` 与 `degradations['source']` 含 `***`。

## 4. 变更文件 / 回归

- `src/job_runtime_r882.py`
- `src/streaming.py`
- 新增 `tests/test_runtime_p2_r896.py`（12 条）
- 未改以前轮次新增的 `tests/test_runtime_fix_r896.py`（仍 11 passed）；未改 configs/streaming.json（`task_timeout_seconds`、`sink_queue_maxsize` 为可选配置，缺省即默认值，无需配置改动）
- Reports：`p2_status_audit-runtime.json`、`P2_FIX_audit-runtime_r896.md`、`p2_tests_audit-runtime.txt`（本轮）

## 5. 残余 / 注意事项

- RT-09 行为变更：默认只回最近 10000 条 `frames` dict（summary/progress 仍是全量累计）。如果调用方需要所有帧的 dict，显式 `retain_frames=None`。
- RT-05：未知长度的 iterator 到限时 `limit_reached=True,truncated=False,completed=True`（无法在不拉下一帧的情况下确认还有没有）；有 `len()` 的 list 仍按总数正确设 `truncated`。成本上限路径仍在 next 后检查（保留 r889 的 exact-budget 语义，所以成本上限时仍会预先拉 1 个未被处理的 item）；这不属于本 P2 的 max_frames 修复，但提醒。
- RT-11：回调同步执行，串行后一个慢 on_progress 会让其它 worker 在回调锁上等；没有改为单独分发线程/丢弃中间快照，不改变原回调语义。
- ST-02：队满时丢的是**新事件**（不是最旧），`events_dropped` 可见且 `_degrade('event_sink')`；`event_sink` 侧仍会看到旧连续前缀。`flush_events` 的屏障不受丢新策略影响。`events.sink_queue_maxsize=0` 为旧的无界行为。
- RT-04 只修了已指出的锁缺失和 worker try/except；其他 r896 报告里登记但不在本 triage 的观察项（如 `_proxy_lag` 语义）未改。`RT-01 .. RT-03`、`ST-01` 是前序 fix 任务的范围，本文件不重复计数。
