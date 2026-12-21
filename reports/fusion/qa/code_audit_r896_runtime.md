# 逐行代码审计 · r896 · job_runtime_r882.py + streaming.py（audit-runtime）

- 审计对象（只读快照，2026-12-21 22:13 +08:00）：
  - `src/job_runtime_r882.py`，**1698 行**，sha256 前 16 位 `3c1a10a4219582a2`，mtime 2026-12-21 18:03:28
  - `src/streaming.py`，**1079 行**，sha256 前 16 位 `68c958dc9ff55439`，mtime 2026-12-18 09:47:57
  - 合计 **2777 行**，逐行 100% 通读。
- 方式：用 read 按行号顺序分段：job_runtime `1–300 / 301–600 / 601–900 / 901–1200 / 1201–1500 / 1501–1698`；streaming `1–280 / 281–560 / 561–840 / 841–1079`。可疑处跨文件核对调用方、测试与旧报告，在 `D:\XHHinfo\tmp` 写最小探针复现（未联网、未调模型、未改 app/src/ui/tests、未 commit、未删数据）。
- 用户 21:57 已改向：不追准确率/分数；本报告只写 BUG / DESIGN / MISSING / SECURITY。
- 旧审计已读：`AUDIT_CODE_r883.md`、`AUDIT_SECURITY_r883.md`、`AUDITFIX_r889.md`。r883 已提过且现在仍在的标「r883 仍存在」，已修的（P1-3、P2-1、P2-2）未重复。
- 基线：`PYTHONPATH=src .venv\Scripts\python.exe -m pytest tests/test_job_runtime_r882.py tests/test_streaming.py -q -p no:cacheprovider` → **68 passed in 2.81s**（绿；上述新发现均不在现有测试覆盖内）。
- 接线状态（影响严重度的上下文）：`app/server.py` / `ui/index.html` 当前没有引用 `job_runtime_r882` 或 `streaming.StreamingAnalyzer`（grep 确认；server 只 import `stream_ingest_r876`）。以下全部是**未接线模块的潜在缺陷**；一旦按报告计划接入监控流，就会成为主流程路径。

## 0. 结论摘要

| 级别 | 数量 |
|---|---:|
| P0 | 0 |
| P1 | 4 |
| P2 | 11 |
| 合计 | 15 |

分类：BUG 8、DESIGN 4、MISSING 2、SECURITY 1。其中明确标「r883 仍存在」的 2 条（RT-09、RT-10），另 RT-02 含一个 r883 已提过的子点。

最重 3 条：

1. **R896-RT-02（P1）** `build_dispatcher_analyze_fn` 不校验响应 schema：合法 JSON 对象只要缺少 `predicted_risk_types/risk_types`，就被当成 `ok=True, status="no"` 的「无风险」；`risk_types` 是字符串时还会被 `list()` 拆成单字符（r883 已提过字符拆分）。这是核心结论的 fail-open。
2. **R896-RT-01（P1）** `stale_after_s` 只作用于已在 `_pending` 里的结果，**对「下一帧根本没回来」的缺口不生效**：`tick()` 把 1 号帧标成 stale 后 `next_frame_no` 仍是 0、1 号永远发不出去；要到 pending 超过 `window=64` 或 flush 才推进。1 FPS 下可白等约 64 秒。
3. **R896-RT-04（P2，线程安全）** `AdaptivePool._maybe_scale` 在锁外把 `self._latencies` deque 传给 `_percentile`（内部 `sorted(generator)`），同时 worker 在锁内 append；并发修改会抛 `RuntimeError: deque mutated during iteration`，而 `_worker` 末尾的 `_maybe_scale()` 不在 try 内 → 一个 worker 线程无声死亡，且不一定会补回。

另两条 P1 是「取消/超时」功能缺口（RT-03、ST-01）：作者的报告/架构文档已把「不能强杀在飞调用 / close 会等卡死的 detector」列为局限，但本报告按「该有但没有」计入。

### 总表

| ID | 级别 | 分类 | 标题 | 位置 | 状态 | 信心 |
|---|---|---|---|---|---|---|
| R896-RT-01 | P1 | DESIGN | stale 超时不覆盖「缺失的下一帧」，时间线要等满窗口才推进 | src/job_runtime_r882.py:381-410,439-459 | 新 | 确认（探针） |
| R896-RT-02 | P1 | BUG | dispatcher 适配器不校验 schema：缺字段→ok/no-risk，字符串 risk_types→单字符 | src/job_runtime_r882.py:1495-1518 | 新 + r883 仍存在（字符拆分） | 确认（探针） |
| R896-RT-03 | P1 | MISSING | JobRuntime 无在飞超时/取消：stop() 阻塞，run() 的 drain() 可无限等 | src/job_runtime_r882.py:934-946,966-967,1204-1208 | 新（作者已列局限） | 确认（探针） |
| R896-RT-04 | P2 | BUG | `_latencies` deque 在锁外迭代 → RuntimeError，worker 线程可无声死亡 | src/job_runtime_r882.py:848,858,916,671 | 新 | 确认机制（概率触发，未在真实池稳态复现） |
| R896-RT-05 | P2 | BUG | max_frames 会先多取一帧：实时 iterator 到限后仍阻塞等下一帧 | src/job_runtime_r882.py:1218-1227 | 新（r889 修复引入） | 确认（探针） |
| R896-RT-06 | P2 | BUG | `FrameJob.from_any` 的两元组 `(t, path)` 全部 frame_no=0，后续帧被当重复丢弃 | src/job_runtime_r882.py:141-154 | 新 | 确认（探针） |
| R896-RT-07 | P2 | BUG | `summary.dropped` 只算 buffer，stop 清掉的 queue 丢帧不计入；对账缺 9 帧但仍显示 dropped=0 | src/job_runtime_r882.py:1324-1342 | 新 | 确认（探针） |
| R896-RT-08 | P2 | DESIGN | 同一 JobRuntime 二次 run() 静默返回上一轮 frames，账目混在一起 | src/job_runtime_r882.py:1198-1210 | 新（作者已声明单次使用） | 确认（探针） |
| R896-RT-09 | P2 | BUG | 连续流内存无界：`_emitted`、`_result_times`、`_seen` 全量保留 | src/job_runtime_r882.py:330,444,1080-1082,1274,1285 | r883 仍存在（P3-12 一部分） | 确认（AUDITFIX 明确未修） |
| R896-RT-10 | P2 | BUG | on_progress 里调 stop() → close() join 当前线程抛 RuntimeError，被吞掉 | src/job_runtime_r882.py:955-963,1104-1116,1306-1309 | r883 仍存在（P3-12 另一部分） | 确认（AUDITFIX 明确未修） |
| R896-RT-11 | P2 | DESIGN | on_progress 可在多个 worker 线程并发调用，回调无串行化；快照可乱序 | src/job_runtime_r882.py:1282,1299-1309 | 新 | 确认 |
| R896-ST-01 | P1 | MISSING | 慢任务无超时：VLM 挂死永久占着 `_slow_pending` 槽，慢路径可永久停摆且 close() 无限等 | src/streaming.py:849-863,904-908,481-483 | 新（作者已列 close 局限） | 确认（探针） |
| R896-ST-02 | P2 | DESIGN | event_sink 队列 `queue.Queue()` 无上限：sink 慢时内存无界增长，仅有深度统计 | src/streaming.py:401,1021-1023,1067 | 新（文档承认需监控） | 确认 |
| R896-ST-03 | P2 | BUG | 异步慢任务乱序到达时，去重事件的 `last_seen_at` 可倒退 | src/streaming.py:996,1000-1004 | 新 | 确认（探针） |
| R896-ST-04 | P2 | SECURITY | 源 URL 打不开时把含 `user:password@` 的 RTSP URL 原样写入 source_error/degradations，stats() 可读 | src/streaming.py:534-538,601-603,1048-1050,1072 | 新 | 确认（静态；异常文本原样拼接） |

---

## 1. 详情

### R896-RT-01 ｜ P1 ｜ DESIGN ｜ stale 超时不覆盖「缺失的下一帧」，时间线要等满窗口才推进

- **位置**：`src/job_runtime_r882.py:381-410`（`ReorderBuffer.tick`）、`:439-459`（`_drain`）、`:1266-1282`（`JobRuntime._on_result` 只在该处 tick）
- **证据原文**：
  ```python
  # tick(): 只遍历已有 pending 的结果
  for frame_no in list(self._pending.keys()):
      ...
      if now - added_at < self.stale_after_s:
          continue
      self._pending[frame_no] = (FrameResult(..., skipped=True,
          skip_reason="stale_timeout", ...), added_at)
  ...
  return self._drain()

  # _drain(): 只发射「下一个号已在 pending 里」的连续前缀
  while self.next_frame_no in self._pending:
      ...
  if len(self._pending) > self.window:
      target = min(self._pending)
      ...
      self.next_frame_no = target
  ```
- **触发条件**：`next_frame_no` 本身的结果**从未到达**（上游漏号、那一帧的 worker 死亡/被丢、任务被取消），但后续帧的结果持续到达。此时 `_pending` 中没有 `next_frame_no` 条目，`tick()` 只能把 1、2… 这些后续结果标成 `skipped`，不能为缺失的 0 造占位；`_drain` 仍卡在 `next_frame_no=0`。只有 pending 数超过 `window`（默认 64）被强制跳到 `min(pending)`，或流结束 `flush()` 才推进。
- **复现**（`D:\XHHinfo\tmp\audit_runtime_repro.py` 的 B 段）：
  - `buf=ReorderBuffer(0, window=64, stale_after_s=5, clock)`；`push(result(1))` → `clock=100`，`tick()` → `emitted=[]，next=0，pending=1，stale_skips=1`。
  - 再 push 2..63 → `next_frame_no=0，pending=63`（仍然一帧都不发射）。
- **影响**：文档承诺「5 秒超时、单帧不堵时间线」不成立；1 FPS 监控流遇到一个永久缺口，界面会停更约 64 秒（`window` 帧）才恢复，期间 `lag_seconds` 飙升。若这恰是唯一未回的帧且没有更多结果，就等到 flush。安全监控场景这是核心时效性缺陷。（作者在 `JOB_RUNTIME_r882.md:455` 只声明了「没有独立定时器、无新结果时不 tick」，没有覆盖「已有新结果但缺口不是 pending 条目」这条。）
- **修法**：给 `next_frame_no` 也建立「首次等待时间」；`tick(now)` 时若 `now-first_wait >= stale_after_s` 且 `next_frame_no not in _pending`，为 `next_frame_no`（可连续到 `min(_pending)` 上限）生成 `skipped=True, skip_reason="stale_timeout"/"gap_timeout"` 的占位再 `_drain`。或在 `JobRuntime` 加独立定时器定期调用 `tick`，并且 tick 必须能补不存在的号。`flush()` 也应保留 `t_seconds=None` 不编造。
- **测试建议**：`push(result(1)); tick(now+stale+ε)` → 应发射 frame 0 的 skip 占位且 next=2；连续 `push 2..63` 后应立刻能发射；`stale_after_s=None` 保持旧行为；加一个真实 JobRuntime 用例：分析帧 0 永不返回、1..N 正常，验证 5s 时限内拿到时间线推进。
- **信心**：确认（探针 + 代码路径）。

### R896-RT-02 ｜ P1 ｜ BUG ｜ dispatcher 适配器不校验 schema：缺字段→ok/no-risk，字符串 risk_types→单字符

- **位置**：`src/job_runtime_r882.py:1495-1518`（`build_dispatcher_analyze_fn.analyze`）
- **证据原文**：
  ```python
  payload = raw.get("data")
  if not isinstance(payload, Mapping):
      text = raw.get("text") or ""
      try:
          payload = json.loads(text) if str(text).strip() else {}
      except (TypeError, ValueError):
          payload = {}
  risk_types = list(payload.get("predicted_risk_types") or payload.get("risk_types") or [])
  status = str(payload.get("status") or ("yes" if risk_types else "no"))
  ...
  return FrameResult(..., ok=True, risk_types=tuple(risk_types), status=status, ...)
  ```
- **触发条件**：`dispatcher.dispatch_vision(..., expect_json=True)` 返回 `ok=True` 且 `data` 是**任意 Mapping**（`model_dispatcher_r880.py:429-433` 只保证 JSON 可解析，不校验字段）。模型给出合法 JSON 但不是约定 schema：`{}`、`{"foo":1}`、`{"answer":"..."}` → 适配器直接给出 `ok=True, status="no", risk_types=()`（即「无风险」）。若 `risk_types` 是字符串 `"spill_or_obstruction"`，`list()` 会拆成 `('s','p','i','l',...)`，污染 `risk_type_counts`（r883 已提过此子点，仍是原样）。
- **复现**（`audit_runtime_repro.py` D 段）：FakeDispatcher 返回 `ok=True, data={"foo":1}` → `ok=True status=no ()`；`data={}` → 同样；`data={"risk_types":"spill_or_obstruction"}` → `('s','p','i','l','_','o','r','b','t','u','c','n')`。
- **影响**：核心安全结论 fail-open——模型跑偏、返回一个空对象/别的字段，就被当成「确认无风险」计数；`with_risk`/`risk_type_counts` 也会错。r883 只把字符串拆分当 P3，这次把「缺 schema 校验」作为主问题。
- **修法**：在适配器里校验 payload：至少有一个可识别判定字段（`predicted_risk_types`/`risk_types`/`status`/`confidence`）。无 → 返回 `FrameResult(ok=False, status="invalid_response", error="dispatcher payload missing schema")`（失败/未知，不得当 no）。`risk_types` 必须是 list/tuple（或单个 str 归一成 `[str]`，不能 `list(str)`），并做 `_normalize_risk_types`；`status` 与 `risk_types` 冲突时以 invalid 失败或显式标记。最好在 dispatcher 层也校验 `data` 是 Mapping。
- **测试建议**：data 为空、无关键字段、`risk_types` 为字符串/数字/嵌套 dict、`status="yes"` 但无 risk、`ok=False`；断言缺 schema → `ok=False`，字符串 → 单元素 tuple，不是拆字符。
- **信心**：确认（探针）。

### R896-RT-03 ｜ P1 ｜ MISSING ｜ JobRuntime 无在飞超时/取消：stop() 阻塞，run() 的 drain() 可无限等

- **位置**：`src/job_runtime_r882.py:934-946`（`AdaptivePool.drain(timeout=None)`）、`:966-967`（`stop`→`close(timeout=10)`）、`:1204-1208`（`run` 里 `_pool.drain()` 不带超时）、`:1110-1116`（`JobRuntime.stop`）
- **证据原文**：
  ```python
  # drain()
  deadline = None if timeout is None else self._clock() + float(timeout)
  with self._cond:
      while self._queue or self._in_flight:
          if deadline is None:
              self._cond.wait(0.05)      # 永久等
  # close(): for thread in list(self._threads.values()): thread.join(...) 直到 deadline
  # run():
  self._feed(reader)
  self._pool.drain()                     # 无 timeout
  ```
- **触发条件**：`analyze_fn` 的一次调用卡住（没有客户端超时/HTTP 挂起/本地模型死锁）。`stop()` 会先清空队列，再逐个 `join` 在飞 worker：实测一个 sleep 1.2s 的 analyze，`stop()` 调用本身阻塞 1.2s（之后 run 才结束）。若 analyze 永不返回：`stop()` 的 10s join 到期后返回，但 `run()` 线程仍卡在 `drain()` 的 while 里，永远不产出最终 result；若外部只保留 run 线程而没有超时监管，用户看到「停止」按钮按了但任务永远不结束。无单任务超时，也无强制取消在飞调用的机制。
- **复现**（`audit_runtime_repro.py` E 段）：analyze `sleep(1.2)`；`stop()` 实测 elapsed 1.20s；run 线程随 analyze 结束才退出。作者 `JOB_RUNTIME_r882.md:454` 自认「stop() 不能强杀在飞调用，等 model 60s 就等 60s」。`window`/`stale_after_s` 是重排层的占位机制，**不会**让 `in_flight` 归零/释放 worker。
- **影响**：监控流用户按停止后 UI 线程或请求线程被占最多 10s+；模型调用挂死时，整个 runtime 永远无法结束，也不能开始新任务。再叠加 `on_progress` 里调 `stop()`（RT-10）会出现 join 当前线程。
- **修法**：给每帧 analyze 设 deadline（`Future.result(timeout=...)`/带取消的 worker 包装；超时把该帧记为 `ok=False, error="timeout"` 并释放 worker 槽；Python 线程不能硬杀，需在 analyze 边界处用可中断的客户端超时，至少让调度层不再等）。`run()` 的 `_pool.drain()` 至少在停止后带有限 timeout，超时则令 `completed=False, stop_reason="drain_timeout"`、在 summary 记录 aborted/in_flight，不应无限等待未知的 in-flight；`stop()` 不应在调用方线程长时间 join（异步收尾）。
- **测试建议**：一个 `Event.wait()` 永不 set 的 analyze；`stop()` 在 1s 内返回且 `run()` 在 ≤ 超时上限内返回 `stopped=True/completed=False`；一个 sleep 长于超时的任务应产 `failed` 并释放 in_flight；断言 `progress()["in_flight"]` 归零。
- **信心**：确认（探针；部分为作者已声明局限）。

### R896-RT-04 ｜ P2 ｜ BUG（线程安全）｜ `_latencies` deque 在锁外迭代 → RuntimeError，worker 线程可无声死亡

- **位置**：`src/job_runtime_r882.py:916`（`_maybe_scale` 无锁读）、`:671-678`（`_percentile` 用 generator 迭代 deque）、`:848`（锁内 append）、`:858`（worker 末尾调用 `_maybe_scale()` 不在 try 内）、`:917-930`（`AdaptivePolicy.observe` 也无串行化）
- **证据原文**：
  ```python
  latency = _percentile(self._latencies, 0.5) if self._latencies else None   # 916, 不在 _cond 内
  ...
  ordered = sorted(float(v) for v in values)                                # 671, 迭代 deque
  ...
  with self._cond:
      ...
      self._latencies.append(latency)                                      # 848, 锁内
  ...
  self._maybe_scale()                                                       # 858, 不在 try/except 内
  ```
- **触发条件**：一个 worker 在锁内 `append`，同时另一个线程（另一 worker 完成、`submit()` 后、或 watcher）执行 `_maybe_scale` → `_percentile` 的 generator 正在遍历同一 deque。CPython 3.12 对「迭代中 deque 被改」会抛 `RuntimeError: deque mutated during iteration`。`_worker` 末行 `self._maybe_scale()` 外层没有捕获（只有 `_on_result` 在 try 内）→ 异常冲出 `_worker`，进入 `finally: self._threads.pop(idx)`，worker 线程结束但 `_target` 未改、不会自动补线程。
- **复现**：`audit_deque_percentile.py`（直接按 `_percentile` 同一写法）200000 次里第 802 次抛 `RuntimeError('deque mutated during iteration')`；`audit_deque_gen.py` 也复现。真实 `AdaptivePool` 20k 任务压力探针未命中（概率竞态），所以信心标「确认机制、概率触发」。
- **影响**：高并发下偶发 worker 丢失 → 实际并发 < `workers`/`workers_peak` 显示的目标值；进一步加剧滞后/积压，且没有日志或降级记录。`observe()` 无锁还会让两个线程同一轮都按旧 workers 决策（重复 increase/decrease；同值 set_workers 幂等，但 decisions/统计会重复），`_proxy_lag()` 的 `list(self._latencies)` 也锁外。
- **修法**：所有读 `_latencies` 的快照在 `with self._cond:` 里做 `list(...)`/percentile；把 `observe+决策+set_workers` 串行化（新增 `_scale_lock` 或都在 `_cond` 下完成）；`_worker` 调 `_maybe_scale` 的位置加 `try/except Exception`，异常时至少 `_degrade`/记数，并考虑补回线程。
- **测试建议**：多线程对 `AdaptivePool` 高频 submit/完成同时高频 `stats()`（或将 `_latencies` 扩大到很大以放大窗口），断言无 RuntimeError 且 `running_workers == workers`；mock `_percentile` 抛错一次，断言 worker 不退出；统计 decisions 无重复同量。
- **信心**：确认机制（静态 + 小探针）；真实池稳态未复现，属概率触发。

### R896-RT-05 ｜ P2 ｜ BUG ｜ max_frames 会先多取一帧：实时 iterator 到限后仍阻塞等下一帧

- **位置**：`src/job_runtime_r882.py:1218-1227`（`_feed` 循环）
- **证据原文**：
  ```python
  try:
      item = next(iterator)                  # 先取
  except StopIteration:
      break
  ...
  if self._max_frames is not None and self._submitted >= self._max_frames:
      self._truncated = True                 # 取到第 N+1 个后才判上限
      break
  ```
- **触发条件**：`max_frames=N` 且 reader 是实时监控流生成器（或任何 `next()` 会阻塞的 iterator）。提交完第 N 帧后，循环还要 `next()` 等第 N+1 帧才能发现超限并退出。若源下一帧迟迟不到/停流，`run()` 永不返回；有第 N+1 帧时它会被拉取并丢弃（对带副作用/计费的 reader 多抽一帧）。`truncated` 也要拿到第 N+1 个才为 True。这个顺序来自 r889 对 P1-3「正好 == 上限不应 truncated」的修复（见注释 1222-1224）。
- **复现**（`audit_runtime_repro2.py` J 段）：生成器先 yield 3 帧，然后 `Event.wait(2)` 等下一帧；`max_frames=3` → 0.5s 后 run 线程**仍存活**（3 帧已交但等第 4 帧）；放行后 `after=['next']`，elapsed 0.51s，`truncated=True`。无限生成器 `max_frames=3` 探针显示 `pulled=4 [0,1,2,3]`，`submitted=3`。
- **影响**：最大帧数限制本应让任务按预算收尾，却可能把一个已完成的批处理无限挂起；对监控流或慢速摄像头，`max_frames` 变成「等下一帧」的隐性阻塞；上游每拉一帧都可能做抽帧/下载/计数。
- **修法**：先判 `submitted >= max_frames` 再 `next()`；如果要在恰好到限时区分「是否还有更多」，就引入可配置的 lookahead（默认关），或把 `truncated` 改成语义明确的 `limit_reached=True` 而不探测下一帧；也可以在取第 N 帧后立即把上限标为达到，仅当显式要求时才 peek。同步更新 P1-3 的测试断言（`truncated` 口径改为 `limit_reached`）。
- **测试建议**：`max_frames=3` + 4 帧 list（不阻塞）；+ 无限生成器断言 `next` 调用次数为 3；+ 阻塞 iterator 断言 run 在到限后立即返回；+ 正好 3 帧 list 的行为（可与旧测试并存，但需先明确 `truncated` 语义）。
- **信心**：确认（探针）。

### R896-RT-06 ｜ P2 ｜ BUG ｜ `FrameJob.from_any` 的两元组 `(t, path)` 全部 frame_no=0，后续帧被当重复丢弃

- **位置**：`src/job_runtime_r882.py:141-154`（`FrameJob.from_any`）、`:1235-1264`（`_feed` 用 `FrameJob.from_any(item)`）；对照 `jobs_from_frames:1436-1449` 用 `enumerate` 的位置兜底
- **证据原文**：
  ```python
  if isinstance(raw, (tuple, list)):
      if len(raw) == 2:  # (t_seconds, image_path)
          t, path, frame_no = raw[0], raw[1], 0      # 143
      ...
      return cls(job_id=job_id or f"{camera_id}-{frame_no}", ..., frame_no=int(frame_no), ...)
  ```
- **触发条件**：`run_stream_jobs([(0.0,"a.jpg"),(1.0,"b.jpg"),(2.0,"c.jpg")], analyze)`，或任意 reader 直接 yield 二元组。函数 docstring 明说兼容 `list/dict/tuple` 与 r876 的 sample_frames/grab_frames。结果所有 job 的 frame_no 都是 0、job_id 都是 `cam-0-0`；`ReorderBuffer.push` 只收第一条，其余 `duplicates/dropped`。
- **复现**（`audit_runtime_repro.py` C 段）：`analyze` 调用 `[0,0,0]`；最终 `frames=[0]`，`submitted=3, duplicates=2, dropped=2, pending=0`。调用方以为 3 帧做了分析，实际只保留 1 帧。
- **影响**：按文档支持的输入形态会把大部分帧静默丢成 duplicate；`total=3` 但 `frames=1`，主流程结果缺帧。
- **修法**：`from_any` 无法知道位置，删除两元组支持，或要求调用方用 `jobs_from_frames`（enumerate 兜底）；若确实要支持，给 `from_any` 加 `position` 参数或让 `_feed` 在循环里维护 `seen` 序号；同样修 `frame_no=int(frame_no)` 对 bool/float 的宽度问题。
- **测试建议**：`run_stream_jobs([(0.0,"a"),(1.0,"b"),(2.0,"c")], ...)` 断言 frames 为 0,1,2 且没有 duplicate；或若决定不再支持两元组，断言 TypeError（并在 docstring 去掉承诺）。
- **信心**：确认（探针）。

### R896-RT-07 ｜ P2 ｜ BUG ｜ `summary.dropped` 只算 buffer，stop 清掉的 queue 丢帧不计入；对账缺 9 帧却显示 dropped=0

- **位置**：`src/job_runtime_r882.py:1324-1342`（`_finish` 汇总）；`AdaptivePool.close:953-955`（`self._dropped += len(self._queue)`）；`ReorderBuffer` 的 `dropped=duplicates+stale_skips+gap_skips`
- **证据原文**：
  ```python
  buffer_stats = self._buffer.stats() if self._buffer is not None else {}
  summary.update({
      ...
      "duplicates": buffer_stats.get("duplicates", 0),
      "gap_skips": buffer_stats.get("gap_skips", 0),
      "stale_skips": buffer_stats.get("stale_skips", 0),
      "dropped": buffer_stats.get("dropped", 0),      # 不含 pool._dropped
      ...
  })
  ...
  pool_stats = self._pool.stats()                      # pool.dropped 只放在 result["pool"]
  ```
- **复现**（`audit_runtime_repro2.py` H 段）：30 帧、worker=1、analyze 0.08s，0.2s 后 `stop()`：`submitted=12, processed=3, pending=0, frames=3, truncated=False`，`summary.dropped=0`，而 `pool.dropped=9`（`running_workers=0`）。`summary` 层面 12=3+0 对不上。
- **影响**：UI/报表只读 `summary.dropped` 会以为「没有丢帧」，实际 stop 清队列丢了 9 帧；`submitted/processed/pending` 无法解释差额，与任务书要求的「队列与统计一致性」直接冲突。`stop()` 的场景（用户点停止）恰恰是最常看汇总的时候。
- **修法**：给 summary 增加 `pool_dropped` / `buffer_dropped` 两个分项，`dropped` 取总（`buffer.dropped + pool.dropped`），或至少在 summary 中带 `pool_dropped` 与 `abandoned`；明确 `submitted` 是否包含 submit 失败（`_accept` 先 `_submitted += 1` 再调用 `submit`，stop 竞态下也会虚增 1，见 1252-1264）；`completed/stopped` 与对账口径一并写进文档。
- **测试建议**：stop 中途后断言 `submitted == processed + pool_dropped + 仍在飞/待发`；`summary.dropped == pool.dropped + buffer.dropped`；正常完成时 summary.dropped 不变。
- **信心**：确认（探针）。

### R896-RT-08 ｜ P2 ｜ DESIGN ｜ 同一 JobRuntime 二次 run() 静默返回上一轮 frames，账目混在一起

- **位置**：`src/job_runtime_r882.py:1198-1210`（`run`）；`:750-762`（`AdaptivePool.start` 在 `_started` 为 True 时直接 return self，不重置 `_closed`）；`AdaptivePool.submit:764-777`（closed 后返回 False）
- **证据原文**：
  ```python
  def run(self, reader, *, total=None):
      with self._lock:
          self._run_started_at = self._clock()
          self._total = int(total) if total is not None else _guess_total(reader)
      self._pool.start()        # 第一次 close 后 _started 仍 True → 直接 return self，_closed 仍 True
      try:
          self._feed(reader)    # submit 返回 False，不处理
  ```
- **触发条件**：同一个 `JobRuntime` 对象调用第二次 `run(new_reader)`。`_emitted`、`_buffer`、`_processed`、`_stop_event`、`_result` 等都不重置；pool 已 `_closed=True`，`submit` 返回 False；`_finish` 把 `self._emitted`（上一轮的 frames）重新作为第二轮结果返回，`_submitted` 却继续累加。
- **复现**（`audit_runtime_repro2.py` I 段）：第一轮 3 帧 ok；第二轮 `run` 3 个新 job → `frames=[0,1,2]`（全是第一轮的），`calls=[0,1,2]`（第二轮 analyze 一次没调），`submitted=4, processed=3`。静默错结果，不是异常。
- **影响**：反人性的 API——作者在 `JOB_RUNTIME_r882.md:461` 的局限里写「run() 单次使用」，但代码不抛错；用户/上层把 runtime 复用（例如每段视频）时拿到上一轮的 frames，且不会怀疑。多次 `run` 后内存也继续涨（RT-09）。
- **修法**：在最前面加一次性守卫：`if self._result is not None or self._run_started_at is not None: raise RuntimeError("JobRuntime is single-use; construct a new instance")`；或在 `run()` 里完整重置 buffer/pool/统计并 `AdaptivePool` 支持复用（同时清 `_watch_stop`、`_closed` 等）。推荐前者+文档明确。
- **测试建议**：同一 instance 第二次 run 应抛明确异常（或若选择复用，第二轮帧/计数/停止原因全是新的，不混旧 frames）；重复 run 不增加内存/提交数。
- **信心**：确认（探针）。

### R896-RT-09 ｜ P2 ｜ BUG ｜ 连续流内存无界：`_emitted`、`_result_times`、`_seen` 全量保留（r883 仍存在）

- **位置**：`src/job_runtime_r882.py:330`（`_seen: set`）、`:444`（`_seen.add`）；`:1080-1082`（`_emitted` / `_emit_times` / `_result_times`）；`:1274`（`_result_times.append`）、`:1285`（`_emitted.append`）；`:1321/1349`（`_finish` 生成 `frames` 列表）；`:1081` 的 `_emit_times` 有 60s 裁剪，但其它没有
- **证据原文**：
  ```python
  self._emitted: List[FrameResult] = []            # 只 append，从不清
  self._emit_times: Deque[float] = deque()          # progress() 里按 lag_window 裁剪
  self._result_times: Deque[float] = deque()        # 只 append，从未读取/裁剪
  ...
  self._seen: set = set()                           # ReorderBuffer，只 add，从不清
  ```
- **触发条件**：长时间监控流（`JobRuntime.run(iterator)` 持续数小时）或 `ReorderBuffer` 长时间 push。`_emitted` 保存每个 `FrameResult` 对象（含 extras/risk_types），`_result_times` 无 `maxlen`，`_seen` 每个已发射 frame_no 一个 int 永不清。`JobRuntime` 的 `on_progress` 回调没有单帧结果出口，只能等 `run()` 返回才拿到全量清单（这使「不保存」也需要另设接口）。
- **复现/核对**：只读代码；r883 `AUDIT_CODE_r883 P3-12` 已指出 `_emitted` 无上限，`AUDITFIX_r889.md:66` 明确「P3 未动」。`_result_times`、`_seen` 是新增的两处遗漏；`_seen` 其实冗余：`push()` 已先判 `frame_no < self.next_frame_no`，已发射序号必定小于 next，无需再存集合。
- **影响**：明确以 1 FPS 连续监控为设计目标的 runtime，内存随帧数线性增长（1 FPS 一天 86400 条 FrameResult）；数小时到数天后进程 RSS 无界上涨，无 `retain_frames` 选项，也没有落盘/分页。虽慢但必现，最终 OOM 或拖慢 GC。r883 仍未修。
- **修法**：为 `_emitted` 提供滑窗/计数模式（例如 `retain_frames: Optional[int]`，长流时只保留最近 N 条与聚合计数，或改流式 `on_result` 回传）；`_result_times` 删除或按 `lag_window_s` 裁剪；`_seen` 删除（`frame_no < next_frame_no` 已足够判重）；`_finish` 的 `frames` 列表也按同样口径。文档/ summary 标明是否保留全量。
- **测试建议**：长流 fake（例如 100000 帧）后断言 `len(runtime._emitted)`/`_result_times`/`_buffer._seen` 有界；`retain_frames=None` 旧行为保留；统计（frames/ok/with_risk）仍与全量相同。
- **信心**：确认（r883 仍存在 + 代码）。

### R896-RT-10 ｜ P2 ｜ BUG ｜ on_progress 里调 stop() → close() join 当前线程抛 RuntimeError，被吞掉（r883 仍存在）

- **位置**：`src/job_runtime_r882.py:955-963`（`AdaptivePool.close` 对 `self._threads.values()` 全部 join）、`:1104-1116`（`JobRuntime.stop`→`self._pool.stop()`）；`:853-857`（worker 调 `_on_result`）、`:1306-1309`（`_emit_progress` 的 `except Exception: pass`）；`:962-963`
- **证据原文**：
  ```python
  for thread in list(self._threads.values()):
      thread.join(max(0.0, deadline - self._clock()))
  ...
  def stop(self, reason="stopped"):
      with self._lock: ... self._stop_event.set()
      self._pool.stop()          # 若调用者是 worker，会 join 自己
  ```
- **触发条件**：在 `on_progress(snapshot)` 里调用 `runtime.stop()`（这是使用回调的常见做法；旧审计 P3-12 已指出）。`on_progress` 从 worker 的 `_on_result → _emit_progress` 调用，`stop()` 走到 `AdaptivePool.close`，`thread.join()` 对当前线程抛 `RuntimeError: cannot join current thread`；异常被 `_emit_progress` 的 `except Exception: pass` 吞掉，调用者看不到 stop 抛错。closed/queue 等已部分修改，但本次 close 的其余 join 被跳过，需等 run 线程最终 close 收尾。
- **复现**：`audit_runtime_stop_cb.py`：on_progress 第 2 次调用 stop → 最终 stopped=True、frames=2、submitted=9、pool.dropped=7、running_workers=0（说明表面上能停，异常是静默的）；直接对 `AdaptivePool` 从 worker 里 stop 则 `close()` 抛错。`AUDITFIX_r889.md:66` 明确 P3-12 未修。
- **影响**：r883 仍存在。静默异常破坏 close 的契约（返回 bool 没意义）；若调用者不是 JobRuntime 的 run 主循环（例如独立使用 AdaptivePool / 由回调自己 `pool.stop()`），后续线程可能没被 join 就认为已关闭；调试困难。当前 JobRuntime 路径最终由 run 线程第二次 close 兜底，所以未列 P1。
- **修法**：`close()` join 线程时跳过 `threading.current_thread()`（当前 worker 直接 `return`/继续退出，由外部 join）；`stop()` 自己不要跑在 worker 调用栈里，可把实际 close 交给专门线程/`stop_event`，或在 `adaptive pool.close` 里检测当前线程并避免 RuntimeException；`_emit_progress` 至少记录被吞异常计数，不要无日志全吞。
- **测试建议**：on_progress 内调用 runtime.stop() 不抛错且 `pool._threads` 最终为空；`AdaptivePool.close` 在 worker 内调用不抛 `cannot join current thread`；断言 `close()` 返回 bool 正确。
- **信心**：确认（r883 仍存在；AUDITFIX 明确未修；回调探针可见 stopped 状态）。

### R896-RT-11 ｜ P2 ｜ DESIGN ｜ on_progress 可在多个 worker 线程并发调用，回调无串行化；快照可乱序

- **位置**：`src/job_runtime_r882.py:1282`（`_on_result` 末尾 `self._emit_progress()`）、`:1299-1309`（无锁、`_last_progress_at` 无锁）、`:853-857`（`_on_result` 由每个 worker 直接调用）
- **证据原文**：
  ```python
  # _on_result 在每个 worker 线程里执行；unlock 后：
  self._emit_progress()
  ...
  now = self._clock()
  if self._progress_interval_s > 0 and now - self._last_progress_at < ...:
      return
  self._last_progress_at = now
  ...
  self._on_progress(self.progress())
  ```
- **触发条件**：两个以上 worker 几乎同时完成（默认 4 起步，常见）。worker A 在 `_on_result` 解锁后 → `_emit_progress`；worker B 同样。两个线程都会调用户的 `on_progress(snapshot)`，没有串行锁：回调必须自己线程安全（`list.append()` 在 CPython 原子，但 SSE 写 socket / 写文件 / 更新 UI 结构不是）；`_last_progress_at` 的检查-更新也非原子（`progress_interval_s>0` 时节流可能放过两个或丢一次，实测只会更多）；快照的 processed 顺序不保证单调（A 可能在 B 后到达，`on_progress` 先收到 processed=6 再收到 5）。
- **影响**：接入 SSE/前端进度条时偶发并发写同一连接/乱序进度；用户回调慢（作者也提示会拖慢该 worker）没有隔离。属于反人性设计：`on_progress` 文档没有承诺线程安全/顺序，但调用方容易掉坑。
- **修法**：像 streaming 的事件 sink 那样加单分发线程 + 有界 latest-wins 槽（丢弃中间快照，只发最新）；或者用锁把 `_emit_progress` 串行化并在锁内取快照；文档明确「callback 可能在任意 worker 线程并发调用」。`progress_interval_s` 的 CAS 放同一锁内。
- **测试建议**：多 worker 快速完成后记录 `(processed, 线程 id)`，断言回调不并发（用 `Lock` 包住回调并在 callback 内 sleep 检测）且 processed 单调；`progress_interval_s` 下回调次数不超过预期上限。
- **信心**：确认（静态；线程并发路径明确）。

### R896-ST-01 ｜ P1 ｜ MISSING ｜ 慢任务无超时：VLM 挂死永久占着 `_slow_pending` 槽，慢路径可永久停摆且 close() 无限等

- **位置**：`src/streaming.py:849-863`（`_slow_pending += 1` 后 `executor.submit`）、`:904-908`（只在任务结束 finally 减槽）、`:850-853`（槽满拒绝）、`:472-495`（close：`_worker_thread.join()` 无 timeout、`_executor.shutdown(wait=True)`）、`:803-825`（重复触发时只计 slow_rejected）
- **证据原文**：
  ```python
  with self._slow_lock:
      if self._slow_pending >= max_pending:
          self._count("slow_rejected") ...
          continue
      ...
      self._slow_pending += 1
  try:
      ...
      self._executor.submit(self._run_slow, name, task, frame, task_context)
  ...
  finally:                                       # _run_slow
      with self._lock: self._slow_latencies_ms.append(...)
      with self._slow_lock: self._slow_pending -= 1
  # close()
  self._worker_thread.join()                     # 481 无 timeout
  self._executor.shutdown(wait=True)             # 483
  ```
- **触发条件**：注入的 `vlm`/`ocr`/`chemical_phase` 调用挂住（无 HTTP/模型超时）。`_slow_pending` 在 submit 前已 +1，卡住的 task 永远不执行 finally → 槽位永不归还。`max_pending` 默认 2；两个慢任务各占一个 worker 后，所有后续关键帧走 `slow_rejected`，慢路径实质死亡，而 `degradations` 只记录 `no ... callable`/异常，不会记录「hung」；`status` 仍可能 ok（只有 slow_rejected 计数上升）。`close()` 的 `executor.shutdown(wait=True)` 会一直等这两个任务。实测一个 sleep 5s 的 vlm，`close()` 阻塞 4.9s。
- **复现**（`audit_runtime_repro2.py` K 段）：`StreamingAnalyzer(vlm=lambda ...: time.sleep(5))`，process_frame 后 `workers.slow_pending==1`；`close()` elapsed 4.9s（与任务剩余等待一致）。
- **影响**：慢路径（VLM/OCR/化学相）是安全判断的补充，挂死会永久静默丢失（只剩 slow_rejected，不告警）；用户关程序/切源时 UI 线程可能无限卡死。作者在 `ARCHITECTURE.md:122` 只写了「detector/sink 卡死 close() 会等，生产应给 detector/摄像头/sink 设超时」，没有提到 slow executor 的 pending 槽泄漏与永久拒绝，也没有内置 watchdog。
- **修法**：给慢任务加 deadline（提交 wrapper 记录 started，watchdog 定期把超时 pending 标 failed、`_slow_pending -= 1`、`_degrade(name, "timeout")`；同时给注入 callable 的调用方文档要求客户端 timeout）；`close()` 使用 `shutdown(wait=False, cancel_futures=True)` + 有限 `join`，超时则返回并汇报剩余 in-flight，不要无限阻塞；`slow_rejected`/pending 持续升高时 `status` 标 degraded。
- **测试建议**：vlm 阻塞在 `Event.wait()`；断言超过配置 timeout 后 `slow_pending` 回 0、后续任务能再被调度、`degradations` 含 timeout；`close(timeout=...)` 在有限时间内返回且不丢已排队事件；不传 timeout 旧签名兼容。
- **信心**：确认（探针 + 代码）。

### R896-ST-02 ｜ P2 ｜ DESIGN ｜ event_sink 队列 `queue.Queue()` 无上限：sink 慢时内存无界增长，仅有深度统计

- **位置**：`src/streaming.py:401`（`self._event_queue: queue.Queue = queue.Queue()`）、`:1021-1023`（`_emit_event` 在 `_lock` 内 put）、`:1067`（stats 里 `event_sink_queue_depth`）、`:505-519`（单 dispatcher 线程）
- **证据原文**：
  ```python
  self._event_queue: queue.Queue[...] = queue.Queue()      # 401, 无 maxsize
  ...
  if self.event_sink is not None:
      # Enqueue while holding the event lock so dispatcher order matches update order.
      self._event_queue.put((sink_row, None))             # 1023, 无界
  ```
- **触发条件**：`event_sink` 做慢 IO / 下游阻塞（文档建议别做慢 IO，但没有硬护栏）；fast worker + 多个 slow worker 持续 `_emit_event`，消费速度跟不上。`queue.Queue()` 无限增长，每个 sink_row 是完整事件 dict（含 evidence/tracks 等），长时间监控可耗盡内存。`event_sink_queue_depth` 只有统计，没有阈值动作。
- **影响**：生产接事件总线做慢重试/同步 HTTP 时会 OOM；且 `flush_events`/`close` 会被 sink 拖死（与 ST-01 同源）。`ARCHITECTURE.md:121` 承认「生产仍应监控 event_sink_queue_depth」，但无内置上限或降级策略，属该有但没有的护栏。
- **修法**：给事件队列 `maxsize`（例如 10000），队满时按策略丢弃最旧/合并同 event_id 或阻塞带超时并计 `events_dropped`、`_degrade("event_sink", "queue full")`；`stats` 暴露 dropped 数；或者可选配置 `drop_oldest`。测试：用小 maxsize + 阻塞 sink 验证内存有界、计数准确、关闭不泄漏。
- **测试建议**：构造阻塞 sink + 小 maxsize，连续 `_emit_event` 多个 → 队列长度不超上限、`events_dropped` 增加、事件顺序与升级不丢；关闭可完成。
- **信心**：确认（代码；文档已提示但未实现护栏）。

### R896-ST-03 ｜ P2 ｜ BUG ｜ 异步慢任务乱序到达时，去重事件的 `last_seen_at` 可倒退

- **位置**：`src/streaming.py:996`（`existing["last_seen_at"] = row.get("timestamp", ...)`）、`:1000-1004`（非升级返回；升级 update(incoming)）、`:877-897`（`_run_slow` 可乱序完成）、`:963-968`（`_finding_to_visual` 的 timestamp 来自被调度的 frame）
- **证据原文**：
  ```python
  existing["last_seen_at"] = row.get("timestamp", existing["last_seen_at"])
  existing["count"] = count
  self._last_event_at[key] = now
  if not upgraded:
      return []
  ...
  existing.update(incoming)      # incoming 带 timestamp，可能是旧帧的
  ```
- **触发条件**：两个异步慢任务（VLM/OCR 两个 worker 或同一任务两次 cooldown 外调用）命中同一 `_dedup_key`（source+risk_type+zone+track_id），时间窗内乱序完成：较新帧的结果先到，较旧帧结果后到；非升级路径无条件把 `last_seen_at` 改成旧 `row["timestamp"]` 并 count+1；升级路径 `existing.update(incoming)` 也会把 `timestamp` 改成旧值（last_seen_at 同步旧值）。`now`（wall clock）仍更新，`_last_event_at[key]` 也更新，所以 dedup 窗口时间没错，但事件自身时间字段倒退。
- **复现**（`audit_streaming_dedup.py`）：同 key 先发 timestamp `06:00:10`、再发 `06:00:00`；判 `stats()["events"][0]` → `timestamp=06:00:10`、`last_seen_at=06:00:00`、`count=2`。last_seen_at 比 timestamp 早 10s（同一事件「最后看到」早于「首次看到」）。
- **影响**：事件时间线/排序/告警延迟计算错误；下游按 last_seen_at 展示或排序会看到一个事件时间倒退，甚至让已升级事件被旧证据覆盖（升级路径的 incoming 也会覆盖 evidence/confidence；这是既有语义，但 timestamp 倒退明显是 bug）。慢任务本来就是异步最容易乱序。
- **修法**：只增不减 `last_seen_at`（`max(parsed(existing), parsed(row))`），不要用旧 timestamp 覆盖已有较新时间；升级路径保留/更新 timestamp 为 max；或者在 slow result 上带 `finished_at` 与 `observed_at` 分开。`first_seen_at` 升级时已保留（1002-1004），同样守 last_seen。
- **测试建议**：先 _emit_event(t=10) 再 _emit_event(t=0) 同 key，断言 last_seen_at==t10、timestamp 不回退、count 累加；乱序慢任务并发两个线程同样断言；升级场景旧 incoming 不覆盖新 evidence 要明确策略。
- **信心**：确认（探针）。

### R896-ST-04 ｜ P2 ｜ SECURITY ｜ 源 URL 打不开时把含 `user:password@` 的 RTSP URL 原样写入 source_error/degradations，stats() 可读

- **位置**：`src/streaming.py:534-538`（`raise RuntimeError(f"cannot open video/camera source: {source}")`；`source` 含 userinfo）、`:601-603`（`_source_error = f"{type(exc).__name__}: {exc}"; self._degrade("source", self._source_error)`）、`:1048-1050`、`:1072`（`stats()` 返回 `source_error`/`degradations`）
- **证据原文**：
  ```python
  capture = cv2.VideoCapture(target)
  if not capture.isOpened():
      raise RuntimeError(f"cannot open video source: {source}")
  ...
  except Exception as exc:  # noqa: BLE001
      self._source_error = f"{type(exc).__name__}: {exc}"
      self._degrade("source", self._source_error)
  ...
  "status": "degraded" if self._degradations or self._source_error else "ok",
  "source_error": self._source_error,
  "degradations": dict(self._degradations),
  ```
- **触发条件**：用户从 UI `streamUrl` 输入带账号密码的 RTSP URL（ui/index.html:1128 placeholder 就示范 `rtsp://user:pass@...`）；源打不开/读取失败时，本行异常文本把完整 URL 拼进去，`_source_error`/`_degradations["source"]` 原样保存，`stats()` 会通过日志/接口/UI 展示。`source` 也可能在其它异常字符串里出现（cv2 的 OpenCV 错误）。本模块目前未接 server，所以是潜在泄漏。
- **影响**：摄像头凭据（RTSP basic auth 常见写进 URL）进入统计/日志/接口响应，任何能读 stats 的人/日志收集端都拿到明文；与全局「凭据一律不打印、不入日志」纪律冲突。P2：需要用户输入带密码 URL 且源失败，且模块当前未接线。
- **修法**：所有把 `source` 拼进错误文本前先脱敏（`urllib.parse.urlsplit` → 重建 netloc 把 userinfo 替换为 `***:***@` 或去掉，保留 host/port/path）；`_source_error`/`_degrade` 前统一过 `_scrub_source`；对 cv2 异常文本同样过滤 URL；不要返回完整 target。测试用假 `VideoCapture` 抛错/不打开，断言 `secret` 不出现在 `stats()` JSON 中。
- **测试建议**：monkeypatch cv2.VideoCapture 返回 `isOpened()==False`；`source="rtsp://user:secret@127.0.0.1:1/live"`；`run`/`start` 后 `json.dumps(stats(), ensure_ascii=False)` 不含 `secret`，degradations/source_error 仍保留 host 并标注 `***`。
- **信心**：确认（静态；凭据在异常文本中确实原样拼接；未实测 cv2 失败文案）。

---

## 2. 已读行号范围 / 未覆盖

| 文件 | 已逐行读 | 未覆盖 | 备注 |
|---|---|---|---|
| `src/job_runtime_r882.py` | 1–1698（全） | 无 | 6 段顺序通读；第 1200/1500 段跨段衔接已读 |
| `src/streaming.py` | 1–1079（全） | 无 | 4 段顺序通读 |
| 跨文件只读核对 | `model_dispatcher_r880.py:380-449,833-965`（dispatch_vision 返回契约）、`sensor_fusion.py:232-321,603-625`（visual 时间窗）、`stream_ingest_r876.py:1111-1257`（grab_frames 是 dict 不是 tuple）、`video_analyzer_r876.py` sample_frames（dict）、`tests/test_job_runtime_r882.py` 相关段、`tests/test_streaming.py` 全文件、`configs/streaming.json`、`reports/streaming/ARCHITECTURE.md:20-139`、`reports/fusion/qa/JOB_RUNTIME_r882.md:1-479`、`AUDIT_CODE_r883.md`、`AUDIT_SECURITY_r883.md`、`AUDITFIX_r889.md` | 未做全仓所有调用方 grep（已确认 app/server.py、ui/index.html 无引用；其它 scripts/tests 为测试/基准确认，未逐一通读） | server.py 未通读（由其他审计员负责） |
| 未覆盖 | 未读 `stream_ingest_r876.py` 全文、`model_dispatcher_r880.py` 全文（只读 dispatch_vision 契约段）、`sensor_fusion.py` 全文、`tracking.py`、ui/server；没有实测 cv2/ffmpeg 行为；未接 server 的 API 联调未做 | — | — |

## 3. 验证与探针

- 基线测试：`.venv\Scripts\python.exe -m pytest tests\test_job_runtime_r882.py tests\test_streaming.py -q -p no:cacheprovider` → **68 passed in 2.81s**。
- 临时探针（均在 `D:\XHHinfo\tmp`，只读仓库）：
  - `audit_runtime_repro.py`：A max_frames 多取；B stale 缺口；C 两元组；D adapter schema；E stop 阻塞；F/G deque 迭代。
  - `audit_runtime_repro2.py`：H stop 汇总；I 二次 run；J 阻塞 iterator 的 max_frames；K 慢任务挂死 close。
  - `audit_runtime_stop_cb.py`：on_progress 里 stop。
  - `audit_deque_gen.py` / `audit_deque_percentile.py`：deque 迭代竞态机制。
  - `audit_streaming_dedup.py`：last_seen_at 倒退。
- 未做：未联网、未调模型、未改 app/src/ui/tests、未 commit、未删数据、未跑全量 pytest。

## 4. 旧审计对照（r883 / r889）

- `AUDIT_CODE_r883 P1-3`（max_frames/cost 边界假阳性与多花一帧）：当前 `_feed` 已改成先 `next` 再判上限、成本按 `(submitted+1)*cost > max_cost+1e-9` 判 → 已修，不重复。**但该修复引入 RT-05 的额外拉取阻塞。**
- `AUDIT_CODE_r883 P2-1`（cap 时空闲不降并发）：当前 `observe()` 先处理 idle 分支（629-640）→ 已修，不重复。
- `AUDIT_CODE_r883 P2-2`（invalid 静默、缺序号 dict 全 0）：当前 `_invalid_jobs` 计数/原因与 `jobs_from_frames` 的 position 兜底已实现 → 已修；但 `total` 仍含 invalid 项（见下「次要观察」）。
- `AUDIT_CODE_r883 P3-12`（`_emitted` 无上限 + callback 里 stop join 当前线程）：`AUDITFIX_r889.md:66` 明确「P3 未动」；现在仍在 → **RT-09（r883 仍存在）+ RT-10（r883 仍存在）**。RT-09 另发现 `_result_times`、`_seen` 两处同类增长；RT-10 复现结果见上。
- `AUDIT_CODE_r883` 文字里另提的 `build_dispatcher_analyze_fn` 字符串 risk_types 拆字符 → 仍在，并入 RT-02（r883 仍存在子点）；本次主问题是 schema 缺失时 fail-open。
- `AUDIT_SECURITY_r883.md`：仅对 job_runtime 做过关键字快扫、未逐行；未提到 streaming.py 或 RT-02/ST-04。没有已修但重复的条目。
- `AUDIT_CONSISTENCY_r883.md` 提到 r882 未接 server、`total`/ETA 口径等；本次确认仍未接线。

## 5. 次要观察（不单独计入 15 条，低于证据门槛或已被文档承认）

1. `_total = len(reader)` 包含 invalid job（`_feed` 只 `_invalid_jobs += 1`，不调整 total）；`progress()` 的 `eta = (total - processed)/rate` 永远大于 0，`completed=True` 且 `eta_s>0`。`total` 宜改为「reader 总数 − invalid」或 ETA 用 `total-invalid_jobs`。`_finish` 的 `frames`/`processed` 也不含 invalid。
2. `AdaptivePool._analyze` 只 `except Exception`；若 analyze_fn 抛 `BaseException`（KeyboardInterrupt/SystemExit/第三方 CancelledError），`_in_flight` 在自增后不会回退 → `drain()` 永远等（worker 的 finally 只 pop `_threads` 不修 `_in_flight`）。
3. `AdaptivePool.stats()` 的 `workers` 是 `_target`，不是 `running_workers`；worker 竞态死亡后 progress 仍显示目标并发（伪造“并发够”）。`_latencies` 见 RT-04。
4. `streaming._degrade` 用 `setdefault`：首次 detector/sensor 失败后 `degradations` 和 `status="degraded"` 永远保留；后续恢复后也不会回到 ok，首个原因也不更新（若语义是「本次运行曾降级」则可接受，但 stats 没有 recovered 字段）。
5. `LatestFrameQueue.get()` 先从 `queue.Queue` 取、后拿 `_lock` 调 `_current_frames`；与 `offer()` 的 `_lock` 临界区存在短竞态，`stats()["current"]` 可能短暂 > capacity、`max` 也偏高（只是统计，不影响数据）。
6. `stop()` 打断 realtime pacing 的 `_stop.wait(delay)` 后（570-571/595），仍会 `offer` 当前一帧；随后 reader 循环检查 stop 才会退出（该帧多半在 closed queue 里被 drop）。
7. `streaming._reader_loop` 的 duration 口径：文件路径先判 `source_timestamp >= duration` 再 offer（不含边界帧），可迭代源先 offer 再判（含边界帧）；`max_frames` 对可迭代源看 enumerate 的 index 而不是 `StreamFrame.index`。
8. 作者已承认的局限（不再单独列条）：`JOB_RUNTIME_r882.md §8.3` stop 不能强杀在飞调用；`§8.4` tick 只在有结果到达时调用；`§8.9` frames/_emitted 全量留内存；`§8.10` run() 单次使用、on_progress 在 worker 线程。`ARCHITECTURE.md:121-122` 允许 event sink 队列无界但要求监控、close 会等卡死 detector/sink。这些仍作为 RT-03/RT-09/RT-11/ST-01/ST-02 的背景证据。

## 6. 建议修复顺序（供 lead 排期）

1. RT-02（schema fail-closed）→ RT-01（缺口超时占位）→ ST-01/RT-03（超时/取消，至少让 stop/close 不无限等）。
2. RT-04（锁住 `_latencies`/串行化 scale）→ RT-07（对账）→ RT-05（max_frames 阻塞）→ ST-04（URL 脱敏）。
3. RT-06、ST-03、ST-02、RT-08、RT-09、RT-10、RT-11 与次要观察。
