# R8 独立复审 · A（streaming / job_runtime_r882 / autonomous_risk_orchestrator）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `cffb946`
- 复审对象：`12819c5..cffb946` 的 R7-A 修复（唯一改代码的提交 `97040b6`；`cffb946` 只加了全量测试记录）
- 范围：`src/streaming.py`（`_iter_stop` / `_iter_limited` / `_feed_iter`）、
  `src/job_runtime_r882.py`（`_feed` 重写：`_feeder_stop`、成本护栏等待）、
  `src/autonomous_risk_orchestrator.py`（`_recent_frames` 缓存 queue 置空 + duplicate 用当前 queue 补）
- 先读：`reports/fusion/qa/reaudit7/R7_CLOSURE_r896.md`、`reaudit7_a.md`
- 方式：逐 hunk 读 + 读调用方/测试；探针放 `%TEMP%\r8probe\`；用 `%TEMP%\r7probe\old_src`
  （= `12819c5` 副本，已确认无 `_iter_stop`）对拍旧行为。**只读**：未改 `src/ app/ ui/ tests/`，
  本轮只新增本报告。

## 结论

**新增 6 条（P0 0 / P1 1 / P2 3 / P3 2）。**

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R8-A-01** | **P1** | 回归 / 挂死 | `src/job_runtime_r882.py:1485-1502` | 成本护栏改成无上限等待 feeder → 预算耗尽后阻塞 iterator 使 `run()` 永不返回；`run_stream_jobs` 无 runtime 句柄无法 stop（R2-JOB-02 回归） |
| **R8-A-02** | **P2** | 修复不闭合 / 预取 | `src/streaming.py:664-714` | `_iter_stop` 只在 reader 退出后置位且 `for _item in source` 先 next 后检查 → `max_frames=1` 仍拉 6 项（5 项越限）；慢源也至少多拉 1 项 |
| **R8-A-03** | **P2** | 修复不闭合 / 预取 | `src/job_runtime_r882.py:1449-1465` | 同型：`max_frames=1` 仍拉 10 项（8 槽队列 + 手里 1 项 + stop 后再 next 1 项）；线程/生成器 finally 已能收掉 |
| **R8-A-04** | **P2** | 修复不闭合 / 内存 | `src/autonomous_risk_orchestrator.py:1068, 1282` | 内部 `_recent_frames` 已不存 queue（4.1MB），但 `process_frames()` 返回值仍每帧全量 queue → 400 帧 86.3MB、800 帧 333.9MB，仍 O(n²) |
| **R8-A-05** | **P3** | 修复不闭合 / 资源 | `src/streaming.py:714-723` | `_iter_stop.set()` 不在 finally：reader 抛异常时 `run()` 返回后 feeder 仍活，继续拉源直到队列满并永久阻塞 |
| **R8-A-06** | **P3** | 行为变化 / 幂等 | `src/autonomous_risk_orchestrator.py:1212-1221` | duplicate 的 `human_review_queue` 从“原帧快照”变成“当前全队列”：ledger_index=0 的 replay 带 ledger_index=1 的队列项，同输入两次输出不同 |

> 汇总：**R7-A-01 / R7-A-04 的“线程残留 / 越限异常误报”已修，但“越限预取”没闭合**（R8-A-02/03）；
> **R7-A-05 的慢收尾误报已修，但等待改成无上限 → 挂死**（R8-A-01）；
> **R7-A-07 的内部缓存已修，返回值仍 O(n²) 且 duplicate 语义变了**（R8-A-04/06）。
> R7-A-06（P3，恰好花完预算后源异常被吞）实测仍在，属已记录未修，不重报。

---

## R8-A-01 · P1 · 成本护栏无上限等待 feeder → 阻塞 iterator 挂死（R2-JOB-02 回归）

**位置**：`src/job_runtime_r882.py:1485-1502`（护栏 `while not self._stop_event.is_set()` 等待）、
`:1457-1465`（feeder 可能在 `next(iterator)` 里无限阻塞）、`:1907-1970`（`run_stream_jobs` 不保留 runtime 句柄）。

**原因**：护栏触发（下一帧会超预算）后，新代码用

```python
_hit = False
while not self._stop_event.is_set():
    if not _q.empty():
        _hit = True
        break
    if _done.is_set():
        break
    time.sleep(0.01)
if _hit:
    self._cost_limit_hit = True
break
```

无上限等待“队列里有下一项”或“feeder 已 done”。但 `_q.empty()` 且 `_done` 未置位时，feeder 完全可能正阻塞在
`next(iterator)`（实时流暂无下一帧 / 上游门控未放行）——两者都不会发生。`12819c5` 的 0.2s 轮询至少有上限；
`4f1e39b` 的护栏在 `next()` 之后（R2-JOB-02 的原始问题）。本次为修 R7-A-05 把等待又变成了无限。
`stop()` 仍能打断（见下，0.02s 返回），所以**不是 stop 失效**；问题是预算到点后 `run()` 线程一直挂着，
而默认的 `run_stream_jobs(...)` 不返回 runtime，调用方没有句柄可 stop。

**复现**（`%TEMP%\r8probe\probe_cost_guard_r8.py` part A/B）：

```python
import threading, time
import job_runtime_r882 as jr

gate = threading.Event()
def reader():
    for i in range(2):
        yield jr.FrameJob(job_id=str(i), camera_id="c", frame_no=i, t_seconds=float(i))
    gate.wait(30)                      # 预算已满后 next() 阻塞（实时流等下一帧）
    yield jr.FrameJob(job_id="2", camera_id="c", frame_no=2, t_seconds=2.0)

rt = jr.JobRuntime(lambda j: jr.FrameResult(frame_no=j.frame_no), workers=1, cap=2,
                   max_cost_usd=2.0, cost_per_frame_usd=1.0)
th = threading.Thread(target=lambda: rt.run(reader()), daemon=True); th.start()
time.sleep(0.8)
print(th.is_alive(), rt._cost_limit_hit, rt._submitted)   # True False 2
```

```text
=== A: JobRuntime budget exhausted + blocking iterator ===
after budget reached: run thread alive = True cost_limit_hit = False submitted = 2 yielded = [0, 1]
stop() while guard waiting: run ended = True elapsed = 0.02s cost_limit_hit = False
=== B: run_stream_jobs (no runtime handle) + budget + blocking iterator ===
1.2s after budget reached: run_stream_jobs thread alive = True yielded = [0, 1] has result = False
after releasing iterator: finished = True cost_limit_hit = True submitted = 2
```

`reports/fusion/qa/reaudit2/probes/repro_r2job_stop_reader.py` 第二段也复现：
`after submitting 2 frames (budget=2): thread alive= True cost_limit_hit= False submitted= 2 yielded= [0, 1]`
（`12819c5` 该处是 `alive=False, cost_limit_hit=True, yielded=[0,1]`，见 R7 报告“R2-JOB-02 原复现 闭合”）。

**影响**：预算耗尽后，阻塞的实时 iterator 会让 `run()` / `run_stream_jobs()` 永久不返回
（不释放调用线程；`on_progress` 也停住）；只有 `JobRuntime` 调用方能从别的线程 `stop()` 打断，
`run_stream_jobs` 默认路径无句柄。这是 R2-JOB-02 的直接回归，且比原来更糟（原来最多等 0.2s 就误报 hit）。
定 **P1**。

**最小修法**：不要把“是否还有下一帧”变成无限等待。护栏触发时立即 `break`：

- 若 `not _q.empty()`（非阻塞看一眼）→ `_cost_limit_hit = True`；
- 若 `_done.is_set()` 且队列空 → 恰好花完预算，hit=False；
- 两者都不是（feeder 还在 `next()` 里）→ 预算已尽但未知是否还有帧：hit=False，可另设 `budget_exhausted=True`，
  绝不 sleep 等 feeder。

若要精确区分 EOF，可让 feeder 在 EOF 时投哨兵，护栏只做一次非阻塞判断（不要用挂钟超时）。补回归：
`budget=2 + 阻塞 iterator` 的 `run` 在 1s 内返回、不要求 gate 放行；`stop()` 仍 <1s 返回。

---

## R8-A-02 · P2 · R7-A-01 不闭合：streaming feeder 仍越限预取 6 项（慢源也至少多 1 项）

**位置**：`src/streaming.py:664-686`（4 槽队列 + `_feed_iter`）、`:708-716`（限额 break 后才 `_iter_stop.set()`）。

**原因**：

- `_feed_iter` 仍是 `for _item in source:`，`if self._stop.is_set() or _iter_stop.is_set(): break`
  在 **yield 之后**（`:672-674`）→ 只要它还在循环里，`for` 头一定先 `next(source)` 再查 stop；
- `_iter_stop.set()` 在 reader 退出循环**之后**（`:714`）。reader 读到第 `max_frames` 帧并 offer 后才 break，
  这段时间 feeder 早已把 4 槽队列填满、手里再拿 1 项挂在 `_q.put` 上；stop 置位后它从 put 循环退出，
  `for` 头再 `next()` 一次才看到 stop → 第 6 项。

**复现**（`%TEMP%\r8probe\probe_stream_r8.py` part A/B）：

```python
pulled = []
def gen():
    for i in range(50):
        pulled.append(i); yield f"img-{i}"

a = StreamingAnalyzer(lambda image: [], config={"slow_path": {"tasks": []}})
st = a.run(gen(), max_frames=1)
time.sleep(0.2)
print(st["frames_processed"], pulled,
      [t.name for t in threading.enumerate() if t.name == "stream-iter-feeder"])
```

```text
=== A: fast source max_frames=1 still over-pulls (HEAD) ===
frames_processed = 1 pulled = [0, 1, 2, 3, 4, 5] feeders alive = []
=== B: slow source: one extra pull after limit (stop set before next yield) ===
# 生成器每项 yield 前 sleep(0.08)
frames_processed = 1 pulled = [0, 1] feeders alive = []
```

`duration=0.05`（实际只处理 1 帧）同样 `pulled=[0,1,2,3,4,5]`。
`4f1e39b` 旧版是 `len(pulled)==1`（R7 报告实测）。

**已修的部分**（同一次探针）：`run()` 返回时/后 `stream-iter-feeder` 已退出（0 个）；`close()` 不再新增拉取
（before/after 均 6）；`yield img-0; raise` 不再被误报成 `source_error`（见下“已核验”）。但
**“max_frames=1 后 len(pulled)==1”的修复目标没有达成**：上游抽帧/计费/队列消费仍会被多调用 5 次 `next()`。

**最小修法**：在 `next()` **之前**查 stop，并把 `max_frames` 作为 feeder 侧的拉取额度
（feeder 计数达到 `max_frames` 就不再拉；或改成 reader 驱动、按需一次一取）；
`duration` 只能按时间戳判，但至少要保证 stop 后不再进入 `next()`，并把“允许的预取上限”写进契约和测试。
补回归：`max_frames=1` → `len(pulled)==1` 且 0 feeder；`duration` 限额 → 不拉超过 1 帧。

---

## R8-A-03 · P2 · R7-A-04 不闭合：job feeder 仍越限预取 10 项

**位置**：`src/job_runtime_r882.py:1449-1465`（8 槽 `_q` + `_pump` 的 `for _item in iterator:`）、`:1533-1534`（finally 置 `_feeder_stop`）。

**原因**：与 R8-A-02 同型。`_pump` 在 `for` 体内（`:1457-1459`）才查 `_stop_event/_feeder_stop`；
`_feeder_stop` 在 reader 退出 `_feed` 的 finally 才置位。快速源会先把 8 槽队列填满、手里再挂 1 项，
stop 后从 put 退出、`for` 头再拉 1 项 → 最多 **10** 项（`max_frames` 为 1 或 3 都是 10）。

**复现**（`%TEMP%\r8probe\probe_feeder_liveness_r8.py` / R7 探针 `probe_job_feeder.py part_a`）：

```python
pulled, closed = [], []
def gen():
    try:
        for i in range(50):
            pulled.append(i); yield job(i)
    finally:
        closed.append(True)

res = jr.run_stream_jobs(gen(), analyze, workers=1, cap=1, max_frames=1, scale_interval_s=10)
time.sleep(0.3)
print(res["summary"]["submitted"], len(pulled), closed,
      [t.name for t in threading.enumerate() if t.name == "job-runtime-feeder"])
```

```text
submitted: 1 completed: True truncated: False limit_reached: True
pulled count: 10 pulled: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
alive job feeders after run_stream_jobs returned: 0
generator finally ran: True
# max_frames=3 → submitted 3，pulled 仍是 10
```

**已修的部分**：feeder 线程退出（0 个）、生成器 `finally` 已执行（`closed=[True]`）、run 后 0.3s 不再增长。
**没修的部分**：`max_frames=1` 仍多拉 9 项。注意既有回归 `tests/test_runtime_p2_r896.py::test_rt05_...`
仍通过，只是因为它断言 `pulled==[0,1,2]` 时 feeder 正卡在生成器的 `release.wait(1.5)` 里；
放行 1.5s 后 `pulled` 会变成 `[0,1,2,3]`（多拉第 4 项）。它没有真正覆盖“stop 后不再 next”。

**最小修法**：同 R8-A-02：`next()` 前查 stop + feeder 侧按 `max_frames` 限额度（达到即停）；
或在 `_accept` 之后由 reader 发“还可以再拉几项”的 demand。补回归：`run_stream_jobs(..., max_frames=1)`
返回后 `len(pulled)==1`、无 `job-runtime-feeder`、生成器 finally 已执行（R7 报告原话）。

---

## R8-A-04 · P2 · R7-A-07 部分闭合：内部缓存已 O(n)，但 `process_frames()` 返回值仍 O(n²)

**位置**：`src/autonomous_risk_orchestrator.py:743-752`（缓存 queue 置 []，已修）、
`:1068`（每帧 result 里 `copy.deepcopy(self._human_review_queue)`）、`:1282`（`process_frames` 返回整个 list）。

**原因**：缓存里不再放 queue，内部 `_recent_frames` 已 O(n)；但每帧的 **返回值** 仍带全量
`human_review_queue` 深拷贝，而 `process_frames()` 的正常用法就是返回这个 list（调用方持有它）。
n 帧 human_review 时返回 list 里累计 `n(n+1)/2` 条队列项，仍是 O(n²) 内存。
R7-A-07 报告的影响里已明确写了这一点（“`process_frames()` 返回的 list 同样每帧带全量队列快照”），
本次只改了缓存一侧，`:1068` 未动。

**复现**（`%TEMP%\r8probe\probe_aux_r8.py` part B）：

```python
o = ShadowRiskOrchestrator(debounce_frames=2)
tracemalloc.start()
rs = o.process_frames([human(float(i), i) for i in range(400)])   # human: unknown_type_xyz → human_review
cur, peak = tracemalloc.get_traced_memory()
print(cur/1e6, sum(len(r["human_review_queue"]) for r in rs))
```

```text
n=200: current=23.0MB  result_queue=20100
n=400: current=86.3MB  result_queue=80200
n=800: current=333.9MB result_queue=320400
# 同机 400 帧仅内部缓存（不保留返回值）：4.1MB，recent_cache_queue_entries=0
# 修复前 12819c5：400 帧 84.6MB / cache queue 80200；keep_results=True 167.1MB
```

**影响**：长流用标准 API `process_frames()` 时仍会按 n² 增长（800 帧已 334MB），只是从“缓存+返回各一份”
降为“返回一份”。R7-A-07 的“O(n²) 内存”整体未闭合。定 **P2**。

**最小修法**：让每帧 result 的 `human_review_queue` 变成按需字段（例如只存 `human_review_queue_len`，
或仅 `human_review_enqueued` 时给新增项），保留 `orch.human_review_queue` 取全量；
`process_frames` 不要默认把全量队列复制 n 份。若要兼容既有读取方，可加 `include_queue=False` 默认关闭，
并更新 `tests/test_autonomous_risk_orchestrator.py:510-520` 的断言。补内存回归：n 帧 human_review 后
返回 list 的 queue 条目总数应为 O(n)。

---

## R8-A-05 · P3 · streaming reader 异常路径不置 `_iter_stop` → `run()` 后 feeder 仍活并继续预取

**位置**：`src/streaming.py:714-723`。`_iter_stop.set()` 在 `while` 之后、`try` 的 except 之前，
不在 `finally` 里；reader 循环内一旦抛异常（如 `duration` 比较 `frame.timestamp >= duration` 类型错），
代码直接进 `except` 置 `source_error`、`finally` 关队列，**不会执行 `:714`**。

**复现**（`%TEMP%\r8probe\probe_stream_r8.py` part C）：

```python
from datetime import datetime, timezone
from streaming import StreamFrame
pulled = []
def gen():
    yield StreamFrame(index=0, image="bad", timestamp="oops",
                      observed_at=datetime.now(timezone.utc))   # duration 比较抛 TypeError
    for i in range(50):
        pulled.append(i); yield f"img-{i}"

a = StreamingAnalyzer(lambda image: [], config={"slow_path": {"tasks": []}})
st = a.run(gen(), duration=10)
time.sleep(0.4)
print(st.get("source_error"), len(pulled),
      [t.name for t in threading.enumerate() if "feeder" in t.name])
a.close(); time.sleep(0.2)
print([t.name for t in threading.enumerate() if "feeder" in t.name])
```

```text
source_error = "TypeError: '>=' not supported between instances of 'str' and 'float'"
pulled after run = 5 [0, 1, 2, 3, 4]
feeders alive after run = 1 ['stream-iter-feeder']
pulled 0.3s later = 5            # 4 槽满 + 手里 1 项，卡在 put
feeders alive after close = 0    # close()->stop() 才释放
```

**影响**：只要 reader 在到限前抛异常，`run()` 返回后仍残留一个 daemon feeder（持源引用、继续拉 5 项到队满后永久阻塞），
直到调用方 `close()`/`stop()`。正常/限额路径的残留已修（见下），但异常路径漏了 `finally`。
**最小修法**：把 `_iter_stop.set()` 放进 `finally`（与 `_queue.close()` 一起）；`_iter_limited` 的判定不动。
补回归：reader 异常后 `run()` 返回时无 `stream-iter-feeder`，`len(pulled)` 不再增长。

---

## R8-A-06 · P3 · duplicate 的 `human_review_queue` 由原帧快照变为当前全队列（replay 不再幂等）

**位置**：`src/autonomous_risk_orchestrator.py:1212-1221`（`:1217` 用 `copy.deepcopy(self._human_review_queue)` 覆盖），
对照 `:743-752` 缓存里已把 queue 置 []。

**原因**：R7 的修法把缓存里的 queue 清空，duplicate 时用 **当前** 队列补。于是“重放返回上一帧的结果”
变成了“旧帧的 ledger/debounce + 现在的队列”：同一 `frame_id` 的第二次调用会返回比第一次更长的
`human_review_queue`，且里面会出现 `ledger_index` 大于该结果自身 `ledger_index` 的队列项。

**复现**（`%TEMP%\r8probe\probe_aux_r8.py` part A）：

```python
o = ShadowRiskOrchestrator(debounce_frames=2)
r0 = o.process_frame(human(0.0, 0))    # human_review，queue=[q0(ledger 0)]
r1 = o.process_frame(human(1.0, 1))    # queue=[q0,q1(ledger 1)]
dup = o.process_frame(human(0.0, 0))   # 重放 h0
print(len(r0["human_review_queue"]), len(dup["human_review_queue"]),
      dup["ledger_index"], [q["ledger_index"] for q in dup["human_review_queue"]])
```

```text
HEAD:     1 2 0 [0, 1]     # dup ledger_index=0，却带 ledger_index=1 的队列项
old_src:  1 1 0 [0]        # 12819c5：返回原帧快照
# 更直观：先 no_candidate 帧 a（queue=[]）→ human 帧 b → 重放 a：
# HEAD: len(dup["human_review_queue"])=1, ledger_indexes=[1]；old: 0
```

其余字段齐全（`set(r0)==set(dup)`，dup 只多 `duplicate_ignored/duplicate_of_ledger_index` 两个标志），
深拷贝隔离正常，`verify_ledger()["ok"] is True`。

**影响**：`_process_frame` 注释写的是 “replay … is idempotent: return the previous result”；现在同一输入两次
调用的 `human_review_queue` 不同（会随时间增长），任何把 result 的 `human_review_queue` 当作
“该帧处理完后的队列快照”的读取方会看到未来帧的条目（ledger_index 与 result 的 ledger_index 不一致）。
仓内未找到直接依赖该快照的消费者（`append_frame_result` 仍能按 record_hash/ledger_index 找到原项），故 **P3**。

**最小修法**：在 result 里存 `human_review_queue_len`（原帧时的长度），duplicate 时取
`self._human_review_queue[:cached_len]` 深拷贝；或把 duplicate 的 queue 留空并在文档/字段里标注按需取。
补回归：重放后 `len(dup["human_review_queue"]) == len(first["human_review_queue"])`。

---

## 已核验闭合 / 未发现新缺陷

| 项 | 结论 | 证据 |
|---|---|---|
| R7-A-01 越限后异常不再误报 `source` | **闭合** | `probe_stream_feeder.py part_b`：`yield img-0; raise`，max_frames=1 → `source_error=""`，`frames_processed=1` |
| R7-A-01 feeder 线程退出 / close 不再多拉 | **闭合（正常/限额路径）** | fast/slow：run 后 `stream-iter-feeder` 0 个；close 前后 pulled 均 6（不再+1）；生成器 finally 已执行 |
| R7-A-04 feeder 线程退出 / 生成器 finally | **闭合** | max_frames=1：`feeders=0`、`closed=[True]`、0.3s 后 pulled 不增（残留见 R8-A-05） |
| R7-A-05 慢收尾 exact-budget | **闭合** | `probe_job_feeder.py part_c`：2 帧后 sleep 0.6 → `submitted=2, cost_limit_hit=False, completed=True` |
| R7-A-05 护栏等待期间 `stop()` | **正常** | stop() while guard waiting → run ended 0.02s（不是 stop 失效，问题是无限等，见 R8-A-01） |
| R7-A-07 内部 `_recent_frames` | **闭合** | 400 帧 `process_frame`：4.1MB（原 84.6MB），`recent_cache_queue_entries=0`，checkpoint queue 0 |
| 缓存结果字段完整性 | **无缺字段** | r0/dup key 集相同（dup 多 2 个 flag）；深拷贝隔离；`verify` ok（队列语义见 R8-A-06） |
| `_iter_limited` 语义 | **符合预期** | 到限后源异常不再报 source_error；未到限异常仍传播（`ValueError: bad-source` 正常抛出） |
| R2-JOB-01 stop 阻塞 reader | **仍通过** | `repro_r2job_stop_reader.py`：stop 0.00s，run thread alive=False，yielded=[0] |
| R7-A-06（P3，已记录未修） | **仍存在，不重报** | `probe_job_feeder.py part_b`：`NO EXCEPTION; submitted=2 cost_limit_hit=False completed=True` |
| R7-A-02 / A-03 / A-08 | 未修（P3），本轮不重报 | 本轮未触碰这些代码路径 |
| R7-B 各条 / 其余文件 | 不在本组范围 | — |

## 测试与探针

- 相关 pytest（`.venv`，HEAD 工作区，source 文件与 HEAD 一致）：

```text
.venv\Scripts\python.exe -m pytest -q \
  tests/test_streaming.py tests/test_job_runtime_r882.py \
  tests/test_runtime_fix_r896.py tests/test_runtime_p2_r896.py \
  tests/test_autonomous_risk_orchestrator.py tests/test_p2_review_fixes_r896.py
→ 143 passed in 19.83s
```

- 另一次含 `tests/test_review_fix_r896.py` 的批次：`122 passed, 1 failed`
  （`test_job_runtime_r882.py::test_integration_r876_sample_frames_with_r880_dispatcher_adapter`，R2/R7 报告已记录的
  `_ScriptedBackend` 并发偶发；单独重跑 1 passed，再单跑又 1 failed，确属不稳定，非本次范围）。
- **修复提交 `97040b6` 没有新增任何测试**；现有测试不覆盖本报告 6 条：
  `test_rt05` 只断言 immediate `pulled`（feeder 还卡在 `release.wait` 里），过 1.5s 后 `pulled` 变 `[0,1,2,3]`。
- 临时探针（均不在仓库内，`%TEMP%\r8probe\`）：
  - `probe_cost_guard_r8.py`（R8-A-01：JobRuntime / run_stream_jobs 阻塞预算 + stop）
  - `probe_stream_r8.py`（R8-A-02/05：max_frames/duration 预取、慢源、异常路径 feeder 残留）
  - `probe_feeder_liveness_r8.py`（R8-A-02/03：run 后即时 feeder 数、生成器 finally）
  - `probe_aux_r8.py`（R8-A-04/06：duplicate 字段/队列、process_frames 内存）
  - 复用的旧探针：`%TEMP%\r7probe\probe_stream_feeder.py`、`probe_job_feeder.py`、
    `reports/fusion/qa/reaudit2/probes/repro_r2job_stop_reader.py`
  - 旧行为对拍：`%TEMP%\r7probe\old_src`（=12819c5）确认 old duplicate 返回 queue 快照 `1`、新版 `2`

## 去重说明

- 未重报已记录未修的 P3：R7-A-06、R7-A-02、R7-A-03、R7-A-08。
- 未重报 R2 已闭合项；**R2-JOB-02 是 12819c5 已闭合、本次 R7-A-05 修复重新引入的回归**，按新条 R8-A-01 记。
- R8-A-02/03/04/06 均为 R7 标“已修”条目的修复不闭合/新行为，不是重报旧未修 P3。
- 本轮未改任何生产代码或测试；只新增本报告。
