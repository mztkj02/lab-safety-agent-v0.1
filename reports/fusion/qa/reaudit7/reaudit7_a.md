# R7 独立复审 · A（streaming / job_runtime / autonomous_risk_orchestrator / chemical_phase）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `12819c5`
- 复审对象：`4f1e39b..HEAD`（修复提交 `27f5231` + closure `12819c5`）中的 4 个文件：
  `src/streaming.py`、`src/job_runtime_r882.py`、`src/autonomous_risk_orchestrator.py`、
  `src/chemical_phase.py`
- 先读：`reports/fusion/qa/reaudit6/R6_CLOSURE_r896.md`
- 方式：逐 hunk 读 + 读调用方/测试；探针放 `%TEMP%\r7probe\`，同时用
  `git show 4f1e39b:...` 的临时旧副本与 HEAD 对拍（确认每条都是本次改动引入/修复不闭合）。
- 只读声明：未改 `src/ app/ ui/ tests/`；只新增本报告。

## 结论

**新增 8 条（P0 0 / P1 0 / P2 4 / P3 4）。**

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R7-A-01** | **P2** | 回归 / 边界 | `src/streaming.py:663-711` | 迭代源 feeder 越过 `max_frames`/`duration` 仍预取 5–6 个源项；越限后生成器异常被报成 `source` 降级；`run()` 后 feeder 仍存活，`close()` 还会再 `next()` 一次 |
| **R7-A-02** | **P3** | 新死锁 | `src/streaming.py:552-566, 584-593` | `close()` 队列满时 drain 把并发 `flush_events()` 的 barrier 一并丢掉 → flush 线程永久等待（sink 释放后也不返回） |
| **R7-A-03** | **P3** | 退出语义 | `src/streaming.py:566, 584-600` | `close()` 2s 超时返回后 event dispatcher 仍存活，并把剩余排队事件继续交给 `event_sink`（实测返回后 3 次回调） |
| **R7-A-04** | **P2** | 回归 / 资源 | `src/job_runtime_r882.py:1446-1510` | Job feeder 越过 `max_frames` 预取 9 个源项；`run_stream_jobs()` 返回后 feeder 永久存活、生成器 `finally` 不执行（没有 stop 句柄） |
| **R7-A-05** | **P2** | 边界 / 回归 | `src/job_runtime_r882.py:1488-1495` | 成本护栏用 0.2s 轮询判“源已耗尽”：恰好花完预算但收尾 >0.2s 的源被误报 `cost_limit_hit=True, completed=False` |
| **R7-A-06** | **P3** | 异常传播 | `src/job_runtime_r882.py:1492-1508` | 恰好花完预算后源抛出的异常被 feeder 捕获后无人再抛 → 干净 `completed=True`，旧版会抛出 |
| **R7-A-07** | **P2** | 修复不闭合 / 内存 | `src/autonomous_risk_orchestrator.py:743-751, 1065` | 取消 64 条逐出后 `_recent_frames` 每帧缓存完整 `human_review_queue` 副本 → 仍 O(n²)：400 帧 84.6MB（修复前 107.0MB），缓存内 80200 条队列项 |
| **R7-A-08** | **P3** | 修复不闭合 / 贪心 | `src/chemical_phase.py:139-156` | 全局贪心不是最大匹配：具体重叠输入仍输出 3 行而不是 2 行（与旧版相同，非退化；原 R2 例子已修好） |

---

## 详情与复现

### R7-A-01 · P2 · feeder 越过 max_frames/duration 预取、越限异常误报 source、线程残留

**位置**：`src/streaming.py:663-711`（feeder `:668-684`，reader `:686-711`）。

**原因**：

- feeder 用 `maxsize=4` 的 `_iter_q`。`for _item in source:` 先取下一项，再在 `_iter_q.put(timeout=0.1)`
  里阻塞；reader 因 `max_frames`（`:706-707`）或 `duration`（`:708-709`）`break` 时**没有通知 feeder 停**
  （feeder 只看 `self._stop`，`run()` 不置位）。于是队列会被填满，feeder 还会再取一项挂在 put 上：
  `max_frames=1` 实际调用源 `next()` **6 次**（`pulled=[0..5]`）。
- 因为读取已经越过限额，源在限额后抛的异常会进入 `_iter_err`；reader `break` 后仍执行
  `if _iter_err: raise _iter_err[0]`（`:710-711`），把本来正常的 run 变成 `source` 降级。
- `run()` 返回时 feeder 仍 alive（`stream-iter-feeder`）；调用 `close()`/`stop()` 时 feeder 从 put 循环
  退出后，`for` 头还会再 `next(source)` 一次（`:670` 在 `:671` 的 stop 检查之前），再丢弃该值。
  旧版 4f1e39b 的 `enumerate(source)` 最多只拉 1 项，run 返回后没有 feeder。

**复现（HEAD 实测；`%TEMP%\r7probe\probe_stream_feeder.py`、`probe_stream_repeat.py`）**：

```python
import time
from streaming import StreamingAnalyzer
pulled = []
def gen():
    for i in range(50):
        pulled.append(i)
        yield f"img-{i}"
a = StreamingAnalyzer(lambda image: [], config={"slow_path": {"tasks": []}})
st = a.run(gen(), max_frames=1)
time.sleep(0.2)
print(st["frames_processed"], len(pulled), pulled)
print([t.name for t in __import__("threading").enumerate() if "feeder" in t.name])
a.close(); time.sleep(0.1)
print(len(pulled))
```

```text
# HEAD
frames_processed=1  len(pulled)=6  pulled=[0,1,2,3,4,5]
['stream-iter-feeder']                       # run() 后仍存活
len(pulled)=7                                # close() 又 next 一次
# 4f1e39b 旧副本
len(pulled)=1  feeders=[]                    # 没有多拉、没有线程
```

`max_frames=1` 重复 4 轮均 6→7；`duration=0.05`（实际只处理 1 帧）3 轮均 8→9。
越限异常：

```python
def bad():
    yield "img-0"
    raise RuntimeError("boom-after-limit")
st = StreamingAnalyzer(lambda image: [], config={"slow_path": {"tasks": []}}).run(bad(), max_frames=1)
# HEAD: st["source_error"] == "RuntimeError: boom-after-limit"（degradations.source 同）
# 4f1e39b: source_error == ""（正常完成）
```

**影响**：对 `max_frames=1` 的迭代源最多多调用 `next()` 5 次（duration 场景 7 次），上游抽帧/计费/
队列消费的副作用会越限发生；越限后的异常会把正常结果误标为 `source` 降级；不 `close()` 时每次
`run()` 残留一个 feeder 线程（daemon，持源引用）。这与 R2-JOB-02 的“多拉一帧”同类，但多拉 5–6 项。

**最小修法**：加一个仅 feeder 用的 `_iter_stop` 事件；reader 因 `max_frames`/`duration` break 时置位，
feeder 在每次 `next()` 前和 put 循环后都检查它（不要复用会关闭队列的 `_stop`）。同时在“因上限 break”
的分支不要 `raise _iter_err[0]`（只在真正耗尽/无上限时抛）。补回归：`max_frames=1` 后
`len(pulled)==1`、无 feeder；`yield 1; raise` 不应降级。

---

### R7-A-02 · P3 · close() 队列满时 drain 丢掉并发 flush_events() 的 barrier → 永久挂起

**位置**：`src/streaming.py:552-565`（`close()` 的 drain）、`:584-593`（`_event_loop`）、`:516-530`（`flush_events`）。

**原因**：`flush_events()` 在 `_event_state_lock` 内 `put((None, barrier))` 后，在锁外
`barrier.wait(timeout)`。当 `close()` 发现队列满时，`while True: get_nowait()` 会无差别清空队列，
**把 `(None, barrier)` 也丢掉**，随后放哨兵；barrier 永远不会 `set()`。旧代码 close 是阻塞 `put`，
sink 放行后 dispatcher 会先处理 `k2`、再处理 barrier、barrier 被置位，flush 正常返回。

**复现（`%TEMP%\r7probe\compare_old_stream_flush.py old|new`）**：

1. `StreamingAnalyzer(..., event_sink=sink, config={"events": {"sink_queue_maxsize": 2}})`；
   sink 第一次调用 `entered.set(); release.wait(20)`。
2. `_emit_event(k1)`（dispatcher 取走并阻塞），等 `entered`；`_emit_event(k2)`（队列深度 1）。
3. 另起线程 `flush_events()`（timeout=None）→ barrier 入队，队列深度 2。
4. 主线程 `close()` → `put_nowait` 抛 Full → drain（把 k2 与 barrier 都丢掉）→ 放哨兵 → join(2.0)。
5. `release.set()` 放行 sink。

```text
old: queue depth after flush put: 2
     close returned before release: False
     close returned after release: True
     flush finished after release: True
     sink calls: 2
new: queue depth after flush put: 2
     close returned before release: False
     close returned after release: True
     flush finished after release: False   # 永远 False
     sink calls: 1
```

**影响**：并发 `flush_events()` 的线程永久挂死（`barrier.wait(None)`），即使 sink 已放行、dispatcher 已退出
也不恢复。`flush_events` 是公开 API（当前生产只有测试调用，故定 P3；若有服务端调用应升 P2）。
另外 drain 掉的普通事件没有计入 `counters.events_dropped`，与 `_emit_event` 满队丢新事件的口径不一致。

**最小修法**：drain 时识别 `(None, barrier)` 并把 `barrier.set()`（或不要清队列：设置
`_event_closed` 后让 `_event_loop` 在队列空时退出，靠已有的 2s join 上限兜底）；同时把丢弃的
普通事件计入 `events_dropped`。补“flush_events + close 并发”的回归。

---

### R7-A-03 · P3 · close() 超时返回后仍会调用 event_sink

**位置**：`src/streaming.py:566`（`join(timeout=2.0)`）、`:584-600`（`_event_loop` 只在队列空且
`_event_closed` 时 break）。

**原因**：`join(timeout=2.0)` 返回时 dispatcher 可能仍在 `event_sink(row)` 里。等 sink 放行后，
循环会继续把队列中剩余的事件（排在哨兵之前）逐条交给 `event_sink`，之后才看到哨兵退出。
`close()` 返回时事件队列可能并未清空，`_closed=True` 也不阻止后续 sink 调用。旧代码 join 无超时，
close 要等 dispatcher 退出才返回。

**复现（`probe_stream_feeder.py` 的 part_c）**：sink 第一次调用阻塞；`_emit_event(k1)` 等
`entered`；`_emit_event(k2)`（默认 maxsize 10000，不触发 drain）；`close()` 在 2.00s 后返回
（此时 `calls=1`）；`release.set()` 后 0.5s 内 `calls` 变为 4（多出 `end k1`、`start k2`、`end k2`），
随后 event 线程才退出。

```text
close returned after 2.00s; calls so far=1; closed=True
calls after close returned: 3 total: 4
alive event thread: False
```

**影响**：调用方（`finally: a.close()`）会认为 close 返回后 sink 不再被调用，可能已关闭 sink 依赖的
文件/连接，迟到的回调就会打到已关闭资源上；这也是 2s 上限带来的新语义，但当前无文档/测试说明。

**最小修法**：`join` 超时后设置一个“放弃投递”标志，`_event_loop` 在调用 `event_sink` 前检查它并直接
丢弃剩余事件退出；或者至少在 `close()` docstring/测试中明确“超时后可能仍回调”。补“阻塞 sink +
close 返回后不再回调”的回归。

---

### R7-A-04 · P2 · Job feeder 越过 max_frames 预取 9 项；run_stream_jobs 后 feeder 永久存活

**位置**：`src/job_runtime_r882.py:1446-1510`（feeder `:1454-1470`、`_feed` 循环 `:1471-1525`）；
`run_stream_jobs` `:1898-1961`（内部新建 runtime 后直接 `runtime.run(reader)`，不保留 stop 句柄）。

**原因**：与 A-01 同型：`maxsize=8` 的 `_q`，feeder `for _item in iterator` 先取再 put。
`_feed` 因 `max_frames`（`:1478-1481`）或成本护栏（`:1482-1495`）`break` 后，`run()` 不会置
`_stop_event`；feeder 会继续把 8 槽队列填满，再取一项挂在 put 上。`run_stream_jobs` 丢弃了
runtime 引用，调用方没有 `stop()` 可调 → 该 daemon 线程永久存活，`iterator`/队列（8 项）/
生成器栈帧全部被持有，生成器的 `finally` 不会执行。

**复现（`%TEMP%\r7probe\probe_job_feeder.py` part_a）**：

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
print(res["summary"]["submitted"], len(pulled), closed)
print([t.name for t in threading.enumerate() if t.name == "job-runtime-feeder"])
```

```text
HEAD: submitted=1  len(pulled)=10  pulled=[0..9]  generator finally ran: False
      alive job feeders after run_stream_jobs returned: 1
4f1e39b 旧副本: len(pulled)=1  feeders=[]  （无多拉、无线程）
```

**影响**：每调用一次带 `max_frames` 或成本上限的 `run_stream_jobs` 就泄漏一个线程 + 8 个排队项 +
源生成器（含其文件/相机资源）；长驻服务反复调用会累积。对上游迭代器多调用 9 次 `next()`，
与 R2-JOB-02 要消除的“多拉一帧”契约相违背。

**最小修法**：`_feed` 在因 `max_frames`/成本 break 时置一个局部 `feed_stop` 事件（不要置
`_stop_event`，那会改 `stopped` 语义）；feeder 每次 `next()` 前检查它。`run()` 的 finally 也应
置位，保证正常返回/异常路径都收掉 feeder。补回归：`run_stream_jobs(..., max_frames=1)` 返回后
无 `job-runtime-feeder`，`len(pulled)==1`，生成器 `finally` 已执行。

---

### R7-A-05 · P2 · 0.2s 轮询判源耗尽 → 恰好花完预算的慢收尾源被误报 cost_limit_hit

**位置**：`src/job_runtime_r882.py:1488-1495`（新增的 `_deadline = time.monotonic() + 0.2` 轮询）。

**原因**：护栏触发（下一帧会超预算）时，为满足 r889 P1-3 的“恰好花完预算不算 hit”，代码用
最多 0.2s 的忙等判断 `_done.is_set() and _q.empty()`：若 0.2s 内没等到 feeder 的 EOF 标志，就
`self._cost_limit_hit = True; break`。但“源恰好 N 帧但最后一次 `yield` 之后要 >0.2s 才结束”
（生成器收尾、关闭文件/相机、慢上游）是合法的；此时 `_done` 未置位，被当成“还有下一帧”。
4f1e39b 旧代码在护栏前 `next()`，会等到真正的 `StopIteration` → `cost_limit_hit=False`。

**复现（`probe_job_feeder.py` part_c / `compare_old_job.py`）**：

```python
def gen():
    yield job(0); yield job(1)
    time.sleep(0.6)          # 收尾慢于 0.2s
    return
res = jr.run_stream_jobs(gen(), analyze, workers=1, cap=1,
                         max_cost_usd=2.0, cost_per_frame_usd=1.0, scale_interval_s=10)
# HEAD: submitted=2, cost_limit_hit=True, completed=False
# 4f1e39b: cost_limit_hit=False, completed=True
```

**影响**：违反 r889 P1-3 的 exact-budget 契约；调用方会把“预算刚好、源正常结束”判成超限/未完成
（例如 UI 显示截断、任务重试或报错）。0.2s 的阈值也依赖机器负载，偶发抖动即可触发。

**最小修法**：不要用挂钟超时来推断 EOF。护栏触发且队列为空、`_done` 未置位时，应视为“预算已用尽、
下一帧未知”，不要置 `cost_limit_hit`（可另设 `budget_exhausted`/`limit_reached` 状态，或在读到
下一帧时才算 hit）；若必须区分，可让 feeder 在 EOF 时投 EOF 哨兵，护栏仅根据哨兵/已缓冲的下一项
判定。补“最后 yield 后 sleep 0.3–0.6s 再结束”的回归。

---

### R7-A-06 · P3 · 恰好花完预算后源抛出的异常被吞掉

**位置**：`src/job_runtime_r882.py:1492-1495`（成本护栏 break 分支）与 `:1505-1508`（正常 EOF
路径才 `raise _err[0]`）。

**原因**：feeder 捕获源异常存入 `_err` 并 `_done.set()`；reader 正常路径在队列空、`_done` 置位后
取哨兵，并在 `:1506-1507` 抛 `_err[0]`。但成本护栏分支在 `_done.is_set() and _q.empty()` 时直接
`break`，**不检查 `_err`**。于是恰好用满预算时，源在其后抛出的异常被静默丢弃。

**复现（`probe_job_feeder.py` part_b）**：

```python
def gen():
    yield job(0); yield job(1)
    raise RuntimeError("source-died-after-budget")
jr.run_stream_jobs(gen(), analyze, workers=1, cap=1,
                   max_cost_usd=2.0, cost_per_frame_usd=1.0, scale_interval_s=10)
# HEAD: 不抛异常；submitted=2, cost_limit_hit=False, completed=True
# 4f1e39b: 抛 RuntimeError: source-died-after-budget
```

**影响**：源在预算边界处的真实故障（网络断、读取错）被报告为正常完成，调用方无任何错误可观测，
属于异常传播缺口。仅在成本上限恰好用满时出现，故 P3。

**最小修法**：在护栏的 `if _done.is_set() and _q.empty():` 分支里先 `if _err: raise _err[0]`（与
哨兵路径一致），或把两条“队列空且 done”的处理合并为一个 helper。

---

### R7-A-07 · P2 · AUX-02 取消逐出后 `_recent_frames` 仍保存完整 queue 快照 → O(n²) 未闭合

**位置**：`src/autonomous_risk_orchestrator.py:743-751`（`_remember_frame_result` 不再逐出）、
`:1065`（每帧 result 里 `human_review_queue: copy.deepcopy(self._human_review_queue)`）、
`:674-698`（checkpoint 已只存长度）、`:700-724`（按长度恢复）。

**原因**：R2-AUX-03 把 `_runtime_checkpoints` 的完整队列深拷贝改成只存长度（`:697`），这一部分确实
O(n) 了；但 R2-AUX-02 同时删掉了 `_recent_frames` 的 64 条 FIFO 逐出。`_remember_frame_result`
现在对每一帧都 `copy.deepcopy(result)` 永久缓存，而 `result` 里有第 `:1065` 行的
**完整 `human_review_queue` 深拷贝**。n 帧 human_review 时，缓存里累计 n(n+1)/2 条队列项，仍是
O(n²) 内存。`process_frames()` 返回的 list 同样每帧带全量队列快照，调用方保留结果时再叠一份。

**实测（`%TEMP%\r7probe\probe_aux_checkpoint_mem.py` / `compare_old_aux.py`，400 帧未知
risk_type → human_review）**：

```text
4f1e39b: current=107.0MB peak=107.9MB checkpoint_queue_entries=80200
          recent_cache_entries=64   recent_cache_queue_entries=23584
HEAD:    current= 84.6MB peak= 85.2MB checkpoint_queue_entries=0
          recent_cache_entries=400  recent_cache_queue_entries=80200
HEAD keep_results=True: current=167.1MB peak=167.3MB kept_result_queue_entries=80200
```

复现：

```python
o = ShadowRiskOrchestrator(debounce_frames=2)
tracemalloc.start()
for i in range(400):
    o.process_frame({"timestamp_s": float(i), "frame_id": f"h{i}", "camera_id": "c",
                     "track_id": "t", "candidates": [{"risk_type": "unknown_type_xyz"}]})
cur, peak = tracemalloc.get_traced_memory()
print(cur / 1e6, sum(len(r.get("human_review_queue", []))
      for b in o._recent_frames.values() for r in b.values()))
# 84.6 MB / 80200
```

**影响**：长流/长视频的 O(n²) 内存只从 `_runtime_checkpoints` 搬到了 `_recent_frames`：400 帧
84.6MB（修复前 107.0MB），1000 帧按 n(n+1)/2 仍会到数百 MB，最终拖慢/OOM。R2-AUX-03 的修复目标
（O(n)）没有达成，R2-AUX-02 的“不逐出”放大了它。

**最小修法**：`_remember_frame_result` 缓存一份“回放用精简结果”——去掉 `human_review_queue`（或
改成 `human_review_queue_len`）；或者把逐出改为“对仍可能重放的 frame_id 用独立 set/ledger 去重 +
有限 LRU”，而不是让缓存持有每帧完整队列。`:1065` 的每帧全量 queue 深拷贝也应改为按需/长度。
补内存回归：n 帧 human_review 后 `sum(len(cached queue))` 应为 O(n) 而非 n(n+1)/2。

---

### R7-A-08 · P3 · 化学相全局贪心不是最大匹配（修复不闭合，非相对旧版退化）

**位置**：`src/chemical_phase.py:139-156`（`candidates.sort` + `used_rows`/`assigned` 贪心）。

**原因**：新算法按分数从高到低遍历所有 (det, row) 边；一旦某 det 已被分配（`det_index in assigned`）
就跳过它余下的边，不会做重新路由。于是存在“最大匹配 2 行、贪心只配 1 对”的经典反例。
原 R2-SRC-LAB-01 的输入已修好（实测 2 行、`frames_seen=[2,2]`），4000 组随机输入中新算法
`new_worse=0`、`new_better=387`（行数不超过旧版），但下面这个具体输入仍复现“重复建实例”。

**复现（`%TEMP%\r7probe\probe_chem_greedy.py`）**：

```python
frames = [
  ("f1", [{"phase":"Homo","confidence":0.8,"bbox_xyxy":[0,0,100,100]},      # R1
          {"phase":"Homo","confidence":0.8,"bbox_xyxy":[60,0,160,100]}]),    # R2
  ("f2", [{"phase":"Homo","confidence":0.7,"bbox_xyxy":[0,0,100,90]},        # A
          {"phase":"Homo","confidence":0.7,"bbox_xyxy":[0,0,60,100]}]),      # B
]
merge_frame_states(frames)
```

IoU：`A-R1=0.900, A-R2=0.234, B-R1=0.600, B-R2=0`。排序后贪心先 `A→R1`，随后 B 的 R1 被占、
A 的 R2 因 det 已分配被跳过 → B 新建行。

```text
rows: 3
[0, 0, 100, 100] frames_seen=2 ['f1','f2']
[60, 0, 160, 100] frames_seen=1 ['f1']
[0, 0, 60, 100]  frames_seen=1 ['f2']
```

最优：`B→R1 (0.6)` + `A→R2 (0.234)` → 2 行、各自 `frames_seen=2`。旧版同样输出 3 行，所以不是
相对 4f1e39b 的退化，而是本次“全局贪心”修复的不闭合（同型重复实例仍在）。

**影响**：两帧两个同相容器被拆成 3 个实例，`frames_seen=2/1/1`，`process_state_count`/感知
prompt 重复、多帧证据链被错误拆分（与原 R2-SRC-LAB-01 同等级别的状态统计错误）。

**最小修法**：对每帧的候选边（检测数很小）做一次最大二分匹配（Kuhn/Hopcroft-Karp）或贪心后
做增广路补配；先满足匹配数最大，再在同匹配数下取分数最高。补上述反例的 2 行断言。

---

## 已核验闭合 / 未发现新缺陷

| 项 | 结论 | 证据 |
|---|---|---|
| R2-STREAM-01 原复现 | **闭合** | `repro_r2stream_close_block.py`：close 2.02s 返回（<3s），queue_depth=1（哨兵）；但见 A-02/A-03 新副作用 |
| R2-STREAM-03 原复现 | **闭合** | 同探针：blocking iterable 在 `stop()` 后 `reader thread alive=False` |
| R2-JOB-01 原复现 | **闭合** | `repro_r2job_stop_reader.py`：stop 后 run thread `alive=False`，yielded=[0] |
| R2-JOB-02 原复现 | **闭合** | 同探针：budget=2 的阻塞 reader 立即返回，`cost_limit_hit=True`，yielded=[0,1]（无第 3 次拉取） |
| exact-budget（list/快源） | **闭合** | 5 帧/0.10 → hit=False；6 帧 → hit=True 且只提交 5 帧；见 A-05/A-06 的慢源/异常边界 |
| 空迭代器 / 异常迭代器 / StopIteration | 正常 | 空 → submitted=0；无预算的异常迭代器 `ValueError` 正常抛出；生成器内 `raise StopIteration` → `RuntimeError`（与旧版一致，PEP 479） |
| R2-AUX-02 原复现 | **闭合** | `repro_r2aux_orch_cache_evict.py`：64 个 reused 帧后重放 f1 → `duplicate_ignored=True`、streak=1、alert=False（但见 A-07 内存） |
| R2-AUX-03 多次 rollback 语义 | **正确** | 400 步随机 process/rollback 差分：HEAD 的“长度+前缀截断”与旧版“全量 queue 深拷贝”快照（queue/track_states/ledger hash）逐步完全一致，mismatch=0，verify ok |
| R2-AUX-03 checkpoint 内存 | **部分** | `_runtime_checkpoints` 已只存长度（400 帧 0 条 queue），但整体内存未闭合 → A-07 |
| R2-SRC-LAB-01 原例 | **闭合** | 原两帧输入 → 2 行，`frames_seen=[2,2]`；4000 组随机 `new_worse=0, new_better=387`；贪心反例见 A-08 |
| `_recent_frames` 无逐出 | 功能正确 | 同帧重放返回 `duplicate_ignored=True`，不计 debounce；仅内存问题（A-07） |

## 测试与探针

- 相关 pytest（项目 `.venv`，HEAD 工作区）：

```text
.venv\Scripts\python.exe -m pytest -q \
  tests/test_streaming.py tests/test_job_runtime_r882.py \
  tests/test_runtime_fix_r896.py tests/test_runtime_p2_r896.py \
  tests/test_autonomous_risk_orchestrator.py tests/test_review_fix_r896.py \
  tests/test_lab_items.py tests/test_p2_audit_w3_lab_r896.py
→ 178 passed, 1 failed（test_integration_r876_sample_frames_with_r880_dispatcher_adapter，
  R2 报告已记录的 _ScriptedBackend 并发偶发；单跑 1 passed）
```

- 临时探针（均不在仓库内，`%TEMP%\r7probe\`）：
  - `probe_stream_feeder.py`（A-01 多拉/越限异常、A-03 close 后回调；part D 为 A-02）
  - `probe_stream_repeat.py`（max_frames/duration 多轮计数）
  - `compare_old_stream.py` / `compare_old_stream_flush.py`（4f1e39b 旧副本对拍）
  - `probe_job_feeder.py`（A-04/A-05/A-06 + 空/异常迭代器）
  - `compare_old_job.py`（旧副本对拍）
  - `probe_aux_checkpoint_mem.py` / `compare_old_aux.py`（A-07 内存）
  - `probe_aux_multirollback.py`（多次 rollback 差分）
  - `probe_chem_greedy.py` / `probe_chem_orig.py` / `probe_chem_fuzz.py`（A-08）
- 修复提交 `27f5231` 对这 4 个文件**没有新增任何测试**；现有测试未覆盖本报告 8 条中的任何一条
  （A-01/A-04/A-05/A-06 的 feeder/预算边界、A-02/A-03 的 close 并发、A-07 的内存、A-08 的贪心反例）。

## 去重说明

- 未重报 R2-STREAM-01/03、R2-JOB-01/02、R2-AUX-02/03、R2-SRC-LAB-01 的原始复现（均已核验闭合或部分闭合）；
  本报告只列本次修复引入的新回归（A-01、A-03、A-04、A-05、A-06、A-07）或修复未闭合的新反例
  （A-02、A-08）。
- 未重报 R6 已记录未修的 P3（R6-A-03/04/05、R6-B-02），也未重报本组范围外的 R2-UI4-04。
