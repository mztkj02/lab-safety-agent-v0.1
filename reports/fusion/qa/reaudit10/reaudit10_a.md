# R10 独立复审 · A（autonomous_risk_orchestrator / focused_review / knowledge_base / active_evidence）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `d8f29b2`
- 复审对象：`ed95ed5..d8f29b2` 的 R9 修复 diff 中本组 4 个文件（其余 5 个文件由其他复审员负责）
- 先读：`reports/fusion/qa/reaudit9/R9_CLOSURE_r896.md`
- 方式：逐 hunk 读 + 调用方/测试；探针在 `%TEMP%\r10probe\`；**只读**，未改 `src/ app/ ui/ tests/`，只新增本报告。
- 相关 pytest（`.venv\Scripts\python.exe`；工作区 `src` 与 HEAD 一致，仅有一个未跟踪的他人测试文件）：
  `tests/test_autonomous_risk_orchestrator.py tests/test_p2_review_fixes_r896.py tests/test_review_fix_r896.py tests/test_orchestrator_cacheguard_r895.py tests/test_focused_review.py tests/test_p2_audit_w3_lab_r896.py tests/test_lab_memory.py tests/test_lab_items.py`
  → **190 passed in 4.33s**

## 结论

**新增 3 条（P0 0 / P1 0 / P2 1 / P3 2）。**

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R10-A-01** | **P2** | 修复不闭合 / 内存 | `src/autonomous_risk_orchestrator.py:1141,1282,1284` | `_QueueSnapshot(list(self._queue_snapshot_cache))` 每帧仍 O(n) 拷 list 头，`process_frames()` 累计 O(n²)（3200 帧 90.6MB，其中 41.2MB 是纯指针列表） |
| **R10-A-02** | **P3** | list 子类语义不完整 | `src/autonomous_risk_orchestrator.py:539-585` | 继承的 C 层 list 方法读空基列表：`reversed()`/`count`/`index`/`*`/`[]+queue`/`pop` 等结果错；`append` 只改隐藏基列表 |
| **R10-A-03** | **P3** | 新失败面（部署相关） | `src/knowledge_base.py:45-48,65-67,345` | 锁移入 `root/knowledge` 后，root 只读（即使 KB 已构建且最新）时 `ensure_built()` 也 PermissionError |

汇总：R9-A-02（duplicate 隔离）、R9-A-03（focused 置信度门）、R9-A-04/05（跨 HOME 锁）**闭合**；
R9-A-01 **只降了常数、未闭合**（→ R10-A-01）。`active_evidence.py` 仅改注释，与代码一致，无新缺陷。

---

## R10-A-01 · P2 · R9-A-01 修复不闭合：每帧仍 `list(self._queue_snapshot_cache)` → O(n)/帧，累计 O(n²)

**位置**：`src/autonomous_risk_orchestrator.py:1141`（`safe["human_review_queue"] = _QueueSnapshot(list(self._queue_snapshot_cache))`）、
`:1282,1284`（duplicate 的 `self._queue_snapshot_cache[:_qlen]` 同样切出一份前缀 list）、`:539-549`（`_QueueSnapshot.__init__` 本身确实 O(1)）。

**原因**：`_QueueSnapshot.__init__` 只存引用，确实是 O(1)；但实参 `list(self._queue_snapshot_cache)`
在进入 `__init__` 之前就把整个队列头复制成了一份新的指针数组（O(n) 时间 + O(n) 内存）。
`_emit_frame()` 的每个返回值都保留这份当时的 `_src`；`process_frames()` 又返回全部帧结果，
n 个人审帧累计 `n(n+1)/2` 个指针（外加每帧一个 56B 的 list 头）→ 仍是 **O(n²) 内存**，
不是 R9_CLOSURE 写的「构造 O(1)」。R9 的逐帧 dict 深拷贝确实去掉了（常数大降），但二次项还在。
duplicate 重放路径的 `self._queue_snapshot_cache[:_qlen]` 也是 O(qlen) 的新 list（重放少，量级次要）。

**复现**（`%TEMP%\r10probe\probe_mem2.py`；与 R9-A-01 同一 human 帧构造）：

```python
o = ShadowRiskOrchestrator(debounce_frames=2)
rs = o.process_frames([human(i) for i in range(n)])   # unknown_type_xyz → human_review
print(sum(sys.getsizeof(r["human_review_queue"]._src) for r in rs))
```

```text
n      tracemalloc cur   sum(getsizeof(_src))   per-frame
400    6.8 MB            0.67 MB                16.7 KB
800    15.0 MB           2.61 MB                18.3 KB
1600   35.1 MB           10.34 MB               21.4 KB
3200   90.6 MB           41.16 MB               27.7 KB
```

n 每翻倍，`_src` 头 4×（0.67→2.61→10.34→41.16MB，纯二次）；**3200 帧总量 90.6MB 已经回到 R9 报告 400 帧 87MB 的量级**。
对照复跑 R9 探针（`%TEMP%\r9probe\probe_orch.py`）：400 帧 87.1MB → 6.9MB，常数改善明显，但 O(n²) 未闭合。

**修法提示**：让视图存「共享 cache 引用 + 长度」，按长度截断读取（如 `_QueueSnapshot(self._queue_snapshot_cache, n)`），
不要每帧复制 list 头；duplicate 同法用 `_qlen`。这样「当时状态」语义仍在，构造才是真 O(1)。

---

## R10-A-02 · P3 · `_QueueSnapshot` 只覆写了部分 list 协议：继承方法看到的是空基列表

**位置**：`src/autonomous_risk_orchestrator.py:539-585`。

**原因**：`_QueueSnapshot(list)` 在 `super().__init__()` 之后**基列表一直是空的**（`list.__len__(s) == 0`），
只覆写了 `__len__/__getitem__/__iter__/__eq__/__ne__/__repr__/__bool__/__contains__/__add__/copy`。
其余从 list 继承的 C 方法/运算符直接读基列表，因此对非空快照也像空列表。

**复现**（`%TEMP%\r10probe\probe_sem.py` / `probe_sem2.py`；`s = r["human_review_queue"]`，1 条人审后 `len(s) == 1`）：

| 表达式 | 实际 | 期望 |
|---|---|---|
| `list(reversed(s))` | `[]` | `[entry]` |
| `s.count(s[0])` | `0` | `1` |
| `s.index(s[0])` | `ValueError: ... is not in list` | `0` |
| `s * 2` | `[]` | 2 条 |
| `[] + s` | `[]` | 1 条 |
| `s.pop()` | `IndexError: pop from empty list` | 返回 entry |
| `s.append(x); len(s)` | 不变（只改隐藏基列表）；但 `json.dumps(s)` 会多出 x | 追加或明确不支持 |
| `list.__len__(copy.deepcopy(s))` | 1（deepcopy 把 `_src` 与基列表各深拷贝一份，两份互相独立） | 单份 |

**已实测正常**（Python 3.12.14）：`len`、`bool`、下标、切片（返回新 plain list）、迭代、`in`、`repr`、
`list(s)`、`json.dumps(s)` / `json.dumps(result, sort_keys=True)`、`canonical_json(s)`、`copy.deepcopy(s)`、
`==`/`!=`（`s == [entry]` 与 `[entry] == s` 都 True）、`pickle` 往返。
**影响**：当前 `shadow_evidence_store.append_frame_result` 只做 `for x in qlist`，现有测试也只做 len/索引/迭代，所以用例全绿；
但任何把 `human_review_queue` 当普通 list 用（`.index/.count/reversed()/*/+`、就地修改）的调用方会静默拿到错误结果。**P3**。
**修法提示**：别继承 `list`（实现只读 `Sequence` 或返回普通 list 的明确边界），或在文档里写明不是 list；
若必须 `isinstance(..., list)`，需补齐/禁用这些方法，并处理 deepcopy 的双份拷贝。

---

## R10-A-03 · P3 · 锁移入 `<root>/knowledge/` 后，只读 root 下 `ensure_built()` 也失败（新失败面，部署相关）

**位置**：`src/knowledge_base.py:45-48`（`_kb_lock_path` → `<root>/knowledge/.lab_kb.lock`）、
`:65-67`（`mkdir` + `os.open(..., O_CREAT | O_RDWR)`）、`:345`（`ensure_built()` 每次先拿锁）。

**原因**：R9-A-04/05 把锁从 `Path.home()` 移到 root 内，**跨 HOME 的互斥已闭合**（见下）。
但 `ensure_built()` 在判断 KB 是否已最新之前就先拿锁；`os.open(O_CREAT | O_RDWR)` 需要写权限。
于是 root/knowledge 只读时（只读挂载、Program Files 类只读安装、共享只读数据集），即使 `lab_kb.json`/`lab_kb.sqlite`
已存在且最新，`KnowledgeBase(root).ensure_built()` 也会抛 PermissionError；旧实现锁在 HOME，这一步不写 root，可以正常读。
`toolkit._search_kb` 捕获后返回「知识库查询失败：…」，search_kb 不可用。

**复现**（`%TEMP%\r10probe\probe_kb_ro.py`，Windows）：

1. 临时空 root 上 `build(root)` 生成 KB（源文件缺失也照样可 build）；`KnowledgeBase(root).ensure_built()` 正常。
2. `icacls <root>\knowledge /deny "*S-1-1-0:(OI)(CI)(W)"` 模拟只读。
3. 新 `KnowledgeBase(root).ensure_built()` → `PermissionError [Errno 13] ...\knowledge\.lab_kb.lock`。
4. `icacls ... /remove:d "*S-1-1-0"` 恢复后再次 `ensure_built()` OK。

```text
before deny: ensure_built OK; lock exists: True
after deny: FAILED PermissionError [Errno 13] Permission denied: '...\\knowledge\\.lab_kb.lock'
after restore: OK
```

**边界**：依赖「root 只读」这一部署前提；本机默认 checkout 可写，不受影响。**P3**。
**修法提示**：为只读部署提供回退（锁目录不可写时选用户/机器可写目录，但会失去跨 HOME 互斥），
或给 `ensure_built()` 的「KB 已最新、无需重建」路径一个不写磁盘的分支（注意并发重建时仍需读一致性保护）。

---

## 已核验闭合（本组）

| 项 | 结论 | 证据 |
|---|---|---|
| R9-A-02 duplicate 快照共享 | **闭合** | `r9probe\probe_orch.py` 复跑：`dup entry is internal cache obj: False`；改 duplicate 的 status/reasons 后，后续结果、`_queue_snapshot_cache`、`o.human_review_queue` 仍为 `pending_human_review`；普通结果也隔离 |
| R9-A-03 focused storage 置信度门 | **闭合** | `r9probe\probe_focused_conf.py`：单行 0.70+evidence → 0.7；0.70 + 0.95 无 evidence → **0.7**（修复前 0.95）。0.70 + 0.99 且 evidence 非空 → 0.99，与 `_flammable_storage_hit` 是同一门（≥0.7 且 evidence 非空），非新缺陷 |
| R9-A-04/05 锁路径（原场景） | **闭合** | `r9probe\probe_kb_home_race.py` 3 轮：8/8 进程 ok，8 个进程 `_kb_lock_path` 全是同一个 `<root>\knowledge\.lab_kb.lock`（不再随 HOME 变）；锁路径不含 HOME，HOME 不存在/只读不再影响锁。新只读 root 失败面见 R10-A-03 |
| R9-A-01 内存 | **只降常数，未闭合** | 400 帧 87.1MB → 6.9MB（`probe_orch.py`），仍 O(n²) → R10-A-01 |
| 快照「当时」状态 | **正常** | `r10probe\probe_time.py`：r0/r1/r2 队列长 1/2/3；h2 之后重放 h0 → 长 1、ids `hrq-0001`；`rollback_to(0)` 后新帧长 2；旧 r1/r2 快照仍 2/3（冻结） |
| 快照隔离 | **正常** | 改 `r0["human_review_queue"][0]` 的 status/reasons → r1/r2/`_queue_snapshot_cache` 不变；`copy.deepcopy(r1)` 后改副本 → 原 r1 不变 |
| `active_evidence.py` | **仅注释，无新缺陷** | 代码：`reported > 0` 走 `attempt_t0 + reported`（权威 total）；`reported <= 0` 走 `max(reported, prompt_tokens)` = prompt_tokens（不退预扣）。注释与两分支一致 |

## 未重报

- 按要求不重报已记录未修：`R9-A-06`、`R9-B-02..06`、`R6-B-02`、`R2F-01`。
- 其余 5 个文件（`app/server.py`、`src/cost_tracker_r885.py`、`src/experience_eval.py`、`src/risk_forecast.py`、`.gitignore`）不在本组，未审。

## 测试与探针

- 相关 pytest：见文首，**190 passed**（`tests/test_autonomous_risk_orchestrator.py` 等 8 个文件，`.venv`）。
- 本轮探针（均不在仓库内）：
  - `%TEMP%\r10probe\probe_sem.py`、`probe_sem2.py`（`_QueueSnapshot` 语义矩阵）
  - `%TEMP%\r10probe\probe_time.py`（当时状态 / 隔离 / rollback）
  - `%TEMP%\r10probe\probe_mem.py`、`probe_mem2.py`（内存缩放）
  - `%TEMP%\r10probe\probe_kb_ro.py`（只读 root 下 `ensure_built`）
  - 复跑 R9 探针：`%TEMP%\r9probe\probe_orch.py`、`probe_focused_conf.py`、`probe_kb_home_race.py`
