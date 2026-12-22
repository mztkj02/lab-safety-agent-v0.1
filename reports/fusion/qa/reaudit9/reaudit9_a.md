# R9 独立复审 · A（streaming / autonomous_risk_orchestrator / chemical_phase / focused_review / knowledge_base）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `ed95ed5`
- 复审对象：`9e188e4..HEAD` 的 diff。真正改代码的是 `09f3167`；`ed95ed5` 只新增
  `reports/fusion/qa/full_pytest_r8_all_fixed.txt`，`408a67c` 只加 R8 报告/回顾。
- 范围：`src/streaming.py`（R7-A-02/03、R8-A-05）、`src/autonomous_risk_orchestrator.py`
  （R8-A-04 快照缓存、R8-A-06）、`src/chemical_phase.py`（R7-A-08 Kuhn）、
  `src/focused_review.py`（R7-B-03）、`src/knowledge_base.py`（R6-A-03/04）。
- 先读：`reports/fusion/qa/reaudit7/R7_CLOSURE_r896.md`、`reaudit8/R8_CLOSURE_r896.md`。
- 方式：逐 hunk 读 + 读调用方/测试 + 探针；探针都在 `%TEMP%\r9probe\`。
  **只读**：未改 `src/ app/ ui/ tests/`，本轮只新增本报告。

## 结论

**新增 6 条（P0 0 / P1 0 / P2 2 / P3 4）。**

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R9-A-01** | **P2** | 修复不闭合 / 内存 | `src/autonomous_risk_orchestrator.py:1074,1087` | R8-A-04 仍未闭合：`_emit_frame` 末尾的 `_json_safe(result)` 仍把整条 `human_review_queue` 逐帧深拷贝，400 帧 87.1MB，仍 O(n²) |
| **R9-A-02** | **P2** | 新回归 / 快照共享 | `src/autonomous_risk_orchestrator.py:1222-1233` | R8-A-06 修好后 duplicate 的 `human_review_queue` 直接引用内部 `_queue_snapshot_cache` 的 dict；调用方改一下返回值，后续所有帧结果跟着变 |
| **R9-A-03** | **P3** | 修复不闭合 / 置信度 | `src/focused_review.py:328-348` | storage 置信度取所有布尔匹配行的 max，不要求 evidence、也不要求 ≥0.7；无证据的 0.95 行把有效的 0.70 行抬成 0.95 |
| **R9-A-04** | **P3** | 修复不闭合 / 锁 | `src/knowledge_base.py:45-49` | 锁路径从 TEMP 改成 `Path.home()` 后仍随 HOME/USERPROFILE 变：跨用户/服务同 root 仍锁不同文件，3/3 轮 7/8 成功、1 个 PermissionError |
| **R9-A-05** | **P3** | 新回归 / 锁 | `src/knowledge_base.py:49,66` | home 缺失或只读时 `os.open` 抛 FileNotFoundError/PermissionError，KB 首次构建直接失败（旧版在 tempdir 可用） |
| **R9-A-06** | **P3** | 新回归 / 匹配质量 | `src/chemical_phase.py:139-157` | Kuhn 只最大化匹配数、不最大化分数：具体输入上新版总 IoU 0.333 < 旧贪心 0.413，高置信度被挂到重叠更弱的容器行 |

> 汇总：**R7-A-02 / R7-A-03 / R8-A-05 / R8-A-06 / R6-A-04 闭合**；
> **R7-A-08 的最大基数目标闭合，但同基数下的分数退化**（R9-A-06）；
> **R7-B-03 的 0.70→0.70 主例闭合，但置信度推导仍可虚高**（R9-A-03）；
> **R8-A-04 本批改法不闭合**（R9-A-01），并且新缓存共享 dict 引入 R9-A-02；
> **R6-A-03 换路径后仍不闭合**（R9-A-04），并新增 home 不可写的失败面（R9-A-05）。

---

## R9-A-01 · P2 · R8-A-04 修复不闭合：`process_frames()` 返回值仍 O(n²)

**位置**：`src/autonomous_risk_orchestrator.py:1074`（`"human_review_queue": list(self._queue_snapshot_cache)`）、
`:1087`（`return _json_safe(result)`）、`:145-191`（`_json_safe`）、`:1290-1294`（`process_frames` 返回整份 list）。

**原因**：本批确实加了一个共享缓存 `_queue_snapshot_cache`，并在 `_emit_frame` 里用
`list(self._queue_snapshot_cache)` 做浅拷贝列表头。但函数最后一行 `return _json_safe(result)` 会递归重建
每个 list/dict：

```python
# :184-192
if isinstance(value, (list, tuple)):
    ...
    return [_json_safe(v, _depth + 1, _stack) for v in value]
if isinstance(value, Mapping):
    ...
    out[sk] = _json_safe(v, _depth + 1, _stack)
```

所以**每一帧的返回值仍然各自深拷贝一份当时全量队列**；共享缓存只省掉了原来
`copy.deepcopy(self._human_review_queue)` 的那一次冗余拷贝，没有改变返回 list 的 O(n²) 结构。
R8 报告测的 400 帧 86.3MB 与本次 87.1MB 基本一致。

**复现**（`%TEMP%\r9probe\probe_orch.py`；与 R8-A-04 同一探针）：

```python
o = ShadowRiskOrchestrator(debounce_frames=2)
tracemalloc.start()
rs = o.process_frames([human(float(i), i) for i in range(400)])
cur, peak = tracemalloc.get_traced_memory()
print(cur / 1e6, sum(len(r["human_review_queue"]) for r in rs))
```

`human` 用 `{"risk_type": "unknown_type_xyz", ...}` 的 candidate（→ human_review）。实测：

```text
n=100 current=6.7MB  peak=6.8MB  result_queue=5050
n=200 current=23.4MB peak=23.7MB result_queue=20100
n=400 current=87.1MB peak=87.9MB result_queue=80200
```

R8 时 400 帧 86.3MB；修复后没有下降。**仍为 O(n²)**（累计 `n(n+1)/2` 条队列项）。
本批没有为 R8-A-04 加任何测试。

**影响**：与 R8-A-04 相同；长流用标准 API `process_frames()` 仍按 n² 增长。
**修法提示**：要么真正共享快照条目（返回值不再逐帧深拷贝，或在 `_json_safe` 之前就结束），
要么缩短返回结构（如 `human_review_queue_len` + 单独接口）；仅换一次 deepcopy 不够。

---

## R9-A-02 · P2 · duplicate 的 `human_review_queue` 直接引用内部缓存 dict（新回归）

**位置**：`src/autonomous_risk_orchestrator.py:1222-1233`。

**原因**：R8-A-06 的修法是

```python
duplicate = copy.deepcopy(cached)
_qlen = duplicate.pop("human_review_queue_len", None)
if isinstance(_qlen, int):
    duplicate["human_review_queue"] = list(self._queue_snapshot_cache[:_qlen])
...
return duplicate
```

`list(...)` 只拷了列表头，元素是 `_queue_snapshot_cache` 里的**同一批 dict**；而且 duplicate 的返回
没有走 `_json_safe`（正常结果在 `:1087` 会深拷贝）。所以调用方对返回值的任何嵌套修改都会直接写进
内部快照缓存；之后每一帧正常结果的 `_json_safe` 又把这个被改脏的缓存复制出去。

**复现**（`%TEMP%\r9probe\probe_orch.py`，实测）：

```python
o = ShadowRiskOrchestrator(debounce_frames=2)
r0 = o.process_frame(human(0, 0))
r1 = o.process_frame(human(1, 1))
dup = o.process_frame(human(0, 0))            # 重放 h0
dup["human_review_queue"][0]["status"] = "APPROVED_BY_CALLER"
r2 = o.process_frame(human(2, 2))             # 之后的正常帧
print(r2["human_review_queue"][0]["status"])  # 已被污染
```

```text
dup entry is internal cache obj: True
after mutating dup, later result entry status: APPROVED_BY_CALLER
after mutating dup, internal queue status: pending_human_review
cache status: APPROVED_BY_CALLER
cache reasons: [..., 'MUTATED']
later duplicate sees mutation: APPROVED_BY_CALLER
normal result isolated: pending_human_review      # 正常帧本身仍隔离
```

对照：R8-A-06 之前 duplicate 是 `copy.deepcopy(self._human_review_queue)`，不会共享；
现有的 `tests/test_autonomous_risk_orchestrator.py:513-520`
（“returned snapshots are copies; external mutation must not touch internal queue”）只改了普通结果
`r_h3`，没有改 duplicate，所以 44 个 orchestrator 测试全过、漏掉这条。

**影响**：明确写进测试的输出隔离契约被破坏；调用方（或后续处理）修改一份重放结果，会静默污染
之后所有帧返回的 `human_review_queue`（状态、reasons 等）。权威 `_human_review_queue` 属性未受影响，
但返回快照已经不可信。**P2**。
**修法提示**：duplicate 里 `copy.deepcopy(self._queue_snapshot_cache[:_qlen])`（重放很少，不构成 O(n²)），
或让 duplicate 也走 `_json_safe`。

---

## R9-A-03 · P3 · storage 回退置信度仍可取到未验证行（R7-B-03 修复不闭合）

**位置**：`src/focused_review.py:328-348`；对照门 `:229-250`（`_flammable_storage_hit`）。

**原因**：本批新增的推导循环只过滤 `is_combustible is True` / `on_or_touching_equipment is True`
和「数值且 finite」，**没有过滤 `evidence` 非空、也没有过滤 `confidence >= MIN_FACT_CONFIDENCE (0.7)`**：

```python
if _row.get("is_combustible") is not True or _row.get("on_or_touching_equipment") is not True:
    continue
...
if math.isfinite(_cf):
    _confs.append(_cf)
...
candidate_confidence = max(0.0, min(1.0, max(_confs)))
```

而 `_flammable_storage_hit` 要求命中行同时满足 `confidence >= 0.7` 且 `evidence` 非空。于是只要队列里
有一条「布尔匹配但无证据」的行，它的高 confidence 就会进入 max，把真正通过门的行抬上去。

**复现**（`%TEMP%\r9probe\probe_focused_conf.py`，fake LLM，沿用 R7-B-03 的调用方式）：

```python
# fake analyze_images 对 focused_flammable_storage 返回：
# {"heating_equipment": True, "combustible_on_equipment": True, "items": [...]}
f = fr.review_image(Path("unused.jpg"), [], [{"name": "加热板"}])[0]
print(f.status, f.confidence, f.arbitration["input"]["confidence"])
```

```text
单行 0.70 + evidence                -> uncertain 0.7  0.7      # 主例已修好
0.70 + evidence  再加 0.95 无 evidence -> uncertain 0.95 0.95    # 无证据行被采信
0.70 + evidence  再加 0.99 低证据行     -> uncertain 0.99 0.99
```

修复前固定 0.85，第二种情况现在反而输出 0.95——仍是对验证后证据强度的虚高。
**影响**：复核队列排序/人工判断被抬高；与 R7-B-03 同根，属该条修复不闭合。**P3**。
**修法提示**：从 `_flammable_storage_hit` 返回命中的 row（或按同一门过滤：≥0.7 且 evidence 非空）
再取该行 confidence；补 0.70 主例 + 0.70/0.95 无证据反例的测试。

---

## R9-A-04 · P3 · 锁路径改 `Path.home()` 后仍随环境变：跨 home 仍不互斥（R6-A-03 不闭合）

**位置**：`src/knowledge_base.py:45-49`（`_kb_lock_path`），`:66`（`os.open`）。

**原因**：R6-A-03 报告的问题是两个进程的临时目录不同 → 锁文件名哈希相同但目录不同。
本批把目录从 `tempfile.gettempdir()` 换成 `Path.home()`，但 `Path.home()` 同样依赖进程环境：
POSIX 走 `os.path.expanduser("~")` → 读 `HOME`；Windows 走 `USERPROFILE`（或 `HOMEDRIVE`+`HOMEPATH`）。
同一 root 的「用户终端 + 服务账号」「sudo/不同用户」「容器不同 HOME」仍会得到两个互不相干的锁文件。
R6-A-03 原文明确写了「跨用户/跨服务运行同一份知识库时，锁不能保证串行」，本修法没有覆盖它。

**复现**（`%TEMP%\r9probe\probe_kb_home_race.py`，Windows，8 个 spawn 进程）：
同一临时 root，先 `build(root)` 再删 `knowledge/lab_kb.sqlite`（fresh 状态）；4 个进程在 import 前
把 `USERPROFILE`/`HOME` 设为 A、4 个设为 B；`Barrier(8)` 后同时 `ensure_built()`。

```text
round 0 ok 7 errs 1
lockpaths [ ...\r9homeA_...\labscope-kb-7b53e07ca351214b01e64767.lock,
            ...\r9homeB_...\labscope-kb-7b53e07ca351214b01e64767.lock ]
  ERR PermissionError: [WinError 32] ... '...\knowledge\lab_kb.sqlite'
round 1 ok 7 errs 1   (同样两个 home，哈希相同)
round 2 ok 7 errs 1
```

3/3 轮 7/8 成功、1 个 `PermissionError`（sqlite 被并发构建占用）。和 R6-A-03 的 TEMP 复现同型，
只是把变量从 TEMP 换成了 HOME/USERPROFILE。
**影响**：跨用户/服务的并发首次构建仍会撞 sqlite；**P3**（需要两个进程 home 不同）。
**修法提示**：锁路径放到与 root 绑定的稳定位置（如 `root/knowledge/lab_kb.lock`）或机器级固定目录，
不要依赖进程环境。

---

## R9-A-05 · P3 · home 缺失/只读时 KB 构建直接失败（新回归）

**位置**：`src/knowledge_base.py:49`（`Path.home() / "labscope-kb-<hash>.lock"`）、`:66`
（`os.open(..., O_CREAT | O_RDWR, 0o600)`，没有 mkdir/fallback）。

**原因**：旧实现用 `tempfile.gettempdir()`，那个目录几乎总是可写；新实现要求 home 目录存在且可写。
容器/服务账号常见的 `HOME=/nonexistent`、`nobody`/`DynamicUser`、`USERPROFILE` 未设等场景下，
`os.open` 直接抛 `FileNotFoundError` / `PermissionError`，`build()` 与 `ensure_built()` 没有捕获，
整个知识库读取入口（`KnowledgeBase(...).ensure_built()`）都失败——这是本批引入的新失败面。

**复现**（`%TEMP%\r9probe\probe_kb_home.py`）：在子进程把 `USERPROFILE`（Windows）或 `HOME`（POSIX）
设为不存在的目录，再调用 `_kb_lock_path(root)` / `_kb_process_lock(root)`：

```text
after override Path.home() = C:\Users\25486\AppData\Local\Temp\r9_nohome_does_not_exist
lock path = C:\Users\...\r9_nohome_does_not_exist\labscope-kb-4846f967bb39a7507d374e4e.lock
lock acquisition FAILED: FileNotFoundError [Errno 2] No such file or directory:
  '...\r9_nohome_does_not_exist\labscope-kb-0ebadcd94585c4ecaec92d77.lock'
```

只读 home 同理（`PermissionError`）。旧实现同环境下 `tempfile.gettempdir()` 仍可用。
**影响**：这类部署升级后 KB 首次构建全部失败（连 `build()` 直连也一样），**P3**（依赖部署环境）。
**修法提示**：与 R9-A-04 一起改回 root 绑定锁路径，或在 home 不可写时回退到 root/temp 并保证
父目录存在；补「HOME 不存在/只读」的测试。

---

## R9-A-06 · P3 · Kuhn 只最大化匹配数、不最大化分数（同基数下比旧贪心更差）

**位置**：`src/chemical_phase.py:139-157`（邻接表按分数降序 + 标准 Kuhn）。

**原因**：本批用 `_augment` 求最大基数匹配，原 R7-A-08 反例已闭合（2 行、`frames_seen=[2,2]`）。
但 R7-A-08 的最小修法同时要求「先满足匹配数最大，**再在同匹配数下取分数最高**」；
标准 Kuhn 的增广路顺序只保证基数，**不保证最大权**。邻接表按分数降序也不够：
当一条增广路把高分边拆掉时，算法会接受更低总分的同基数匹配。

**复现**（`%TEMP%\r9probe\probe_chem_kuhn.py`，用 `git show 9e188e4:src/chemical_phase.py`
的旧贪心对拍）：

```python
frames = [
  ("f1", [{"phase": "Homo", "confidence": 0.8, "bbox_xyxy": [16.1, 12.1, 48.2, 69.4]},
          {"phase": "Homo", "confidence": 0.8, "bbox_xyxy": [43.4, 49.9, 100.6, 77.1]}]),
  ("f2", [{"phase": "Homo", "confidence": 0.95, "bbox_xyxy": [11.1, 29.2, 73.4, 62.7]},
          {"phase": "Homo", "confidence": 0.75, "bbox_xyxy": [35.5, 4.6, 60.6, 55.6]}]),
]
```

IoU 边：`d0→r0=0.377`、`d1→r0=0.215`、`d0→r1=0.118`、`d1→r1=0.036`。两种匹配都是 2 对：

```text
旧贪心：d0→r0(0.377) + d1→r1(0.036) = 0.413   → r0 置信度 0.95，r1 0.8
新 Kuhn：d0→r1(0.118) + d1→r0(0.215) = 0.333   → r0 置信度 0.8，  r1 0.95
```

实际 `merge_frame_states` 输出确实不同：旧版把 0.95 给 `[16.1,...]`，新版给 `[43.4,...]`
（两次都 2 行、`frames_seen=[2,2]`）。**新算法把高置信度挂到了重叠更弱的容器行**。
**影响**：同相多容器时，跨帧配对的 `confidence`/`source_images` 归属可能被换错；
相对旧贪心是同基数下的分数退化，属本批 Kuhn 修复的遗留。**P3**。
**修法提示**：最大基数后用最大权匹配（min-cost max-flow / 匈牙利），或在当前匹配上做
「总权可提升的交替路」优化；补上面的断言。

---

## 已核验闭合（本轮改动）

| 项 | 结论 | 证据 |
|---|---|---|
| R7-A-02 close drain 丢 barrier | **闭合** | `probe_stream_barrier.py`：`sink_queue_maxsize=2`，sink 卡住、flush 已入队后 close：**flush 在 sink 仍阻塞、close 仍等待时已 True**；release 后 close True、sink calls=1 |
| R7-A-03 close 超时后仍回调 sink | **闭合** | `probe_stream_abandon.py`：close 2.01s 返回，`_event_abandoned=True`；release 后 sink calls 仍 1（k2/k3 未投递），event thread 已退出；close 后 `flush_events` 0.00s 返回 |
| R8-A-05 reader 异常路径 feeder 残留 | **闭合** | 复跑 `%TEMP%\r8probe\probe_stream_r8.py` part C：`source_error="TypeError: '>=' ..."`、`pulled=0`、feeders=0；0.3s 后仍 0 |
| R8-A-06 duplicate 队列不是原帧快照 | **闭合** | 复跑 `probe_aux_r8.py` part A：dup queue len=1（当前队列 2）、`ledger_indexes=[0]`、与 r0 队列相等，只多 `duplicate_ignored/duplicate_of_ledger_index` 两个 flag |
| R7-A-08 最大匹配（基数） | **闭合（仅基数）** | 原反例：2 行，`frames_seen=[2,2]`；分数问题另见 R9-A-06 |
| R7-B-03 0.70→0.70 | **闭合（主例）** | fake LLM：0.70 + evidence → `uncertain 0.7` / audit 0.7；边界另见 R9-A-03 |
| R6-A-04 POSIX flock 无超时 | **闭合（模拟验证）** | fake fcntl + `os.name="posix"`：0.25s 超时 → 0.266s 抛 `RuntimeError: knowledge base is being rebuilt by another process`，14 次 `LOCK_NB` 尝试；本机无 Linux，未真机跑 |
| R7-A-01 / R7-A-04 / R8-A-02 预取 | 仍闭合 | 复跑 r8 probe part A/B：`max_frames=1` → `pulled=[0]`、feeders=0；慢源 `pulled=[0]` |
| R8-A-01 成本护栏 | 不在本组范围 | 未重测（属 job_runtime） |

## 未重报

- 按要求不重报已记录未修：`R6-B-02`（合法 URL 的 @ 过度打码）、`R2F-01`。
- 未重报其它组范围（`job_runtime_r882.py`、UI 等）。

## 测试与探针

- 相关 pytest（`.venv`，HEAD 工作区）：

```text
.venv\Scripts\python.exe -m pytest -q tests/test_streaming.py \
  tests/test_autonomous_risk_orchestrator.py tests/test_p2_audit_w3_lab_r896.py \
  tests/test_focused_review.py tests/test_lab_items.py tests/test_runtime_fix_r896.py \
  tests/test_runtime_p2_r896.py tests/test_p2_review_fixes_r896.py
→ 201 passed in 4.93s
```

- 全量（HEAD 自带记录，未重跑）：`reports/fusion/qa/full_pytest_r8_all_fixed.txt`
  → `4397 passed, 2 skipped, 6 warnings in 242.23s`。**全部现有测试通过，不覆盖本报告 6 条**；
  本批对 `tests/` 只有 `test_focused_review.py` 一处 storage 门期望的改动（0.70 正例），没有新增
  R8-A-04 内存、duplicate 隔离、置信度边界、锁路径、Kuhn 分数用例。
- 本轮探针（均不在仓库内）：
  - `%TEMP%\r9probe\probe_orch.py`（R9-A-01 内存；R9-A-02 duplicate 共享）
  - `%TEMP%\r9probe\probe_focused_conf.py`（R9-A-03）
  - `%TEMP%\r9probe\probe_kb_home.py`、`probe_kb_home_race.py`、`probe_kb_posix_timeout.py`
    （R9-A-04/05 + R6-A-04）
  - `%TEMP%\r9probe\probe_chem_kuhn.py`（R9-A-06；旧版对拍用 `git show 9e188e4:src/chemical_phase.py`）
  - `%TEMP%\r9probe\probe_stream_abandon.py`、`probe_stream_barrier.py`（R7-A-02/03 闭合）
  - 复跑：`%TEMP%\r8probe\probe_stream_r8.py`、`%TEMP%\r8probe\probe_aux_r8.py`
