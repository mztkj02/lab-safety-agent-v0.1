# R13 闭环复核 · CORE（只读）

- 日期：2026-12-22
- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；branch `1221night`
- 复核对象：`89d6b1ac9cc8218ec480907c1e8ab3687e0a06fd`（复核开始时 `git log --oneline -2`：`89d6b1a r12 fixes: ...` / `1ea86af r11 fixes: ...`）。
  复核期间 lead 追加 `f7edaa4 r12 full pytest: 4397 passed / 2 skipped`；`git show f7edaa4 --stat` 只有
  `reports/fusion/qa/full_pytest_r12_after_fixes.txt` 一个文件，**不含代码变更**，本报告结论对 f7edaa4 同样成立。
- 范围：R12-CORE-01..04 + R12-SRV-01；`src/model_roles.py`、`src/dispatcher_llm_r884.py`、`src/job_runtime_r882.py`、`src/events.py`
- 方式：只读复核；`git show HEAD -- <file>` 读修复 + 新写/重跑探针 + 相关 pytest 子集。**未改 src/app/ui/tests，未跑全量 pytest。**
- 按 lead 要求未重报：R9-A-06、R9-B-02..06、R6-B-02、R2F-01。

## 结论

**R12-CORE-01..04 / R12-SRV-01 全部闭合 = 真（5/5）；新增可复现问题 0 条。**

| ID | 级别 | 闭合? | 一句话 |
|---|---|---|---|
| R12-CORE-01 | P2 | **真** | `_norm_usage` 对 total-only 已幂等；多图直连 success/fail × total-only/prompt+completion 四格都各记 1 条 1500 |
| R12-CORE-02 | P2 | **真** | `reservation_id` 精确匹配；同线程非 LIFO / 跨线程回执不再串预留；生产调用点两处都带 id；非法/重复 id 报错且状态不变 |
| R12-CORE-03 | P3 | **真** | thread-local 准入栈已删除；200 次异线程回执后账本零残留、无泄漏结构 |
| R12-CORE-04 | P3 | **真** | 结果顶层与 summary 新增 `truncated_unknown = limit_reached and total is None`；`completed` 保持 fail-closed；已知长度边界仍正确 |
| R12-SRV-01 | P3 | **真** | `_import_lock` 串行化 stat→read→import；阻塞的旧 sync 排在 final import 之前，analyze 返回后 DB 立刻只剩豁免后 1 条；重入/并发/异常路径均无死锁 |

---

## R12-CORE-01（P2）· 闭合 = 真

**修复**（`src/dispatcher_llm_r884.py:407-415`）：`_norm_usage` 在 `p==c==0` 时读 `total_tokens`，`>0` 则返回
`{"prompt_tokens":0,"completion_tokens":0,"total_tokens":t}`，使「已归一 total-only dict」再过一次
`_norm_usage` 不再变 `{}`。

**重跑原探针** `%TEMP%\r12core_probe\probe_multi_totalonly.py`（HEAD=89d6b1a）：

```text
fail=True raised LLMCallError
  usage_log: [{'ts': ..., 'task': 'perception', 'model': 'fake-vision', 'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 1500}]
  usage_totals: {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 1500}
fail=False success return
  usage_log: [{'ts': ..., 'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 1500}]
  usage_totals: {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 1500}
```

→ 原缺陷的 fail 与 success 两条路径都从 `usage_log=[]` 变为各 1 条 1500。

**新探针** `%TEMP%\r13core_probe\probe_core01_usage.py`：
- 幂等：`_norm_usage(_norm_usage(x)) == _norm_usage(x)` 对 9 种形状全部通过（total-only、已归一 total-only、
  prompt/completion、input/output、全 0、空、字符串 `"1500"`、`input/output=0 + total=777` 等）；
- 多图直连四格：`fail∈{True,False} × usage∈{{total_tokens:1500}, {prompt_tokens:1000, completion_tokens:500}}`
  每格都恰好 1 条记录、`usage_log[0]["total_tokens"]==1500`、`_usage_totals["total_tokens"]==1500`。
- 未发现这次幂等改动的新回归：`p==c==0 && total>0` 只可能来自 total-only 归一（其它形状 `total=p+c`）；
  负/非法值仍返回 `{}`（`int` 转换失败/`<=0`）。

## R12-CORE-02（P2）· 闭合 = 真

**修复**（`src/model_roles.py`）：
- `CallDecision.reservation_id: str = ""`（:1164），`to_dict` 带出（:1181）；
- `begin_call` 成功时 `reservation_id=str(self._admission_seq)`（:1601）；拒绝走 `_reject`，id 为 `""`；
- `_take_admission(..., reservation_id)`（:1529-1554）：非空 id 用 `[str(a) for a in aids].index(str(reservation_id))`
  精确 pop 同一个 `idx` 的 estimate+aid；找不到 `raise ValueError("unknown reservation_id ...")`，发生在任何 pop 之前；
- `record_success/record_failure/record_timeout` 都接受并转发 `reservation_id`；**删除** `_thread_admissions`。
- 生产调用：`src/dispatcher_llm_r884.py:1296-1304` 的 `record_success`/`record_failure` 都传
  `reservation_id=decision.reservation_id`；拒绝分支在 :1268-1275 提前 return，不调用 record。
  `git grep begin_call src app` 只找到这一处生产调用点。

**新探针** `%TEMP%\r13core_probe\probe_core02_ids.py`（HEAD=89d6b1a）：

```text
== A. same-thread non-LIFO with ids ==
ids: 1 2 allowed True True
C (while B still reserved): False token_budget_exhausted id= ''
record A by id: True reserved 900 used 0
C again: False token_budget_exhausted
record B by id: True used 900 remaining pending {}
== B. cross-thread record with ids ==
worker recorded B: True reserved now 900
C after worker recorded B: False token_budget_exhausted
main recorded A: True used 900
== C. wrong reservation_id leaves state untouched ==
id '999999' -> ValueError: unknown reservation_id '999999' for sample 's'
id '0' / '-1' / 'abc' / '01' -> 同样 ValueError
state unchanged after wrong ids: calls_allowed=1, calls_recorded=0, tokens_used=0, in_flight=1
== D. duplicate reservation_id ==
duplicate (no pending) -> ValueError: no admitted call for sample 's' before record_success; call begin_call first
duplicate (other pending) -> ValueError: unknown reservation_id '2' for sample 's'
pending after duplicate: {'s': [10]} {'s': [3]}   # 未消耗另一笔
== E. reservation_id from another sample ==
cross-sample id -> ValueError: unknown reservation_id '1' for sample 's2'
== F/G. 不带 id 的 FIFO fallback 仍兼容；无 id 时仍按 aid[0] FIFO，不保证对上真实调用 ==
```

→ 带 id 的同线程非 LIFO（A、B 乱序回执）与跨线程回执都**不再 1800/1000**：B 预留的 900 保持到 B 回执，
C 在 B 回执前被 `token_budget_exhausted` 拒绝，最终 `tokens_used=900`、pending/in_flight/reserved 清空。
传错 id（含跨 sample、`"01"` 之类非精确匹配）与重复 id 都在状态变更前 `ValueError`，账本状态逐字段对比不变。

**关于旧探针与无 id 路径（设计如此，不计缺陷）**：原 `probe_cb_crossthread.py` 不改（不带 id）仍打印
`FINAL tokens_used 1800 budget 1000`——这是 lead 说明的「不带 id 仍是 FIFO fallback（旧测试兼容）」；
`probe_cb_nonlifo.py`（也不带 id）在第三次 record 以 `ValueError: no admitted call ...` 结束。
生产唯一调用点已传 id，因此 R12-CORE-02 的触发路径闭合。

**非计数观察（API footgun，未发现生产可达）**：拒绝的 `CallDecision.reservation_id` 是 `""`，而
`_take_admission` 把 `None` 与 `""` 都当「没给 id → FIFO fallback」。`probe_core02_ids.py` 的 H 段：
`begin_call("s")` 被拒（`sample_call_limit`，id `""`）后若误把该 `""` 传给 `record_success`，会静默消耗另一笔
pending 准入（`pending 10→9`，`used=999`），而不是报错。当前 `DispatcherLLM` 拒绝分支不会 record，
生产不可达；建议以后把「未提供」和「空的拒绝 id」区分（例如 record 对 `""` 也报错，或要求显式传 id）。
另：`CallBudget` 类 docstring（`model_roles.py:1266-1277`）的示例仍是不带 `reservation_id` 的旧写法，
仅文档滞后，无运行时影响；建议同步。

## R12-CORE-03（P3）· 闭合 = 真

**修复**：随 R12-CORE-02 删除 `self._thread_admissions = threading.local()` 及 begin 的 push /
_take_admission 的 remove；`git grep _thread_admissions` 已无任何引用。

**新探针** `%TEMP%\r13core_probe\probe_core03_threadleak.py`：

```text
has _thread_admissions: False
after 200 begin(main)+record(worker): in_flight 0 reserved 0 pending {} aids {} calls_recorded 200 tokens_used 200
threading.local admission attrs left: ['_admission_seq']
ALL CORE-03 ASSERTIONS PASSED
```

→ 主线程 200 次 `begin_call`、每次由另一个线程带 id 回执：无 thread-local 结构可泄漏，账本完全清空。
原 `probe_cb_thread_leak.py` 现在在访问 `b._thread_admissions` 处 `AttributeError`（结构已删，属预期）。
`_admission_seq` 是单调 int 计数器（非每线程栈），不随异线程回执增长对象。

## R12-CORE-04（P3）· 闭合 = 真

**修复**（`src/job_runtime_r882.py:1651, 1681`）：`_finish` 的 `summary` 与结果顶层各加
`"truncated_unknown": bool(self._limit_reached and self._total is None)`；`completed` 的
`and not (self._limit_reached and self._total is None)`（:1683-1687）保留 fail-closed；`_truncated` 语义不变
（RT-05 契约：未知长度 iterator 的 `truncated=False`，见 `tests/test_runtime_p2_r896.py:78`）。

**新探针** `%TEMP%\r13core_probe\probe_core04_truncated.py`：

```text
generator n=5 max=5 : completed=False truncated=False limit_reached=True  truncated_unknown=True  total=None submitted=5  summary.truncated_unknown=True
generator n=5 max=10: completed=True  truncated=False limit_reached=False truncated_unknown=False total=None submitted=5  summary.truncated_unknown=False
generator n=6 max=5 : completed=False truncated=False limit_reached=True  truncated_unknown=True  total=None submitted=5  summary.truncated_unknown=True
list      n=5 max=5 : completed=True  truncated=False limit_reached=True  truncated_unknown=False total=5    submitted=5
list      n=6 max=5 : completed=False truncated=True  limit_reached=True  truncated_unknown=False total=6    submitted=5
list      n=5 max=10: completed=True  truncated=False limit_reached=False truncated_unknown=False total=5    submitted=5
```

→ 未知长度恰好 max_frames 与真截断都能通过 `truncated_unknown=True` 与「源已知且足够」的
`truncated_unknown=False`（list n=5/max=5 仍 `completed=True`）区分；`truncated` 仍只表示「已确认有更多」，
`completed` 对未知长度到限保持 fail-closed，口径恢复清晰。

**非计数观察**：`progress()` 快照（`job_runtime_r882.py:1380-1422`）仍只有 `truncated`/`limit_reached`，
没有 `truncated_unknown`（结果顶层的 `result["progress"]` 也如此）；`_finish` 的结果顶层与 `summary` 有。
`git grep truncated_unknown src app` 只有该两处，没有下游把字段截断掉。`progress()` 是运行中观测，
未发现下游按 `truncated` 做完成判定；如需与最终口径对称，可顺手在 `progress()` 也加该字段（无运行时影响）。

## R12-SRV-01（P3）· 闭合 = 真

**修复**（`src/events.py:154, 246, 364`）：`EventStore.__init__` 建 `_import_lock = threading.RLock()`；
`import_report` 整个 `_import_report_impl` 在 `with self._import_lock` 内；`sync_reports` 把
`stat → read → import_report → _synced_mtimes[path] = mtime` 整段包在同一个 `with self._import_lock` 内
（同线程 `sync_reports → import_report` 重入 RLock 合法）。`app/server.py` 只有 `create_app` 里一个
`EventStore` 实例，`/api/events` 的 sync 与 analyze 的 final `event_store.import_report(payload, ...)`
（app/server.py:4473）用的是同一个实例 → 用同一把锁。未发现与其它 Python 锁的嵌套/反序：
`import_report` 内每次 `self._connect()` 是独立 sqlite 连接（非共享连接锁），`with` 的
`__exit__` 在异常路径也会释放。

**重写确定性复现** `%TEMP%\r13core_probe\probe_srv01_race.py`（沿用 R12 的 `RacePool`/`_make_project`，
在 `EventStore.import_report` 入口对含 `ppe_missing` 的旧原始报告阻塞）：

```text
sync blocked after reading raw report; raw_mtime_ns 1797938834650811400 import_calls 1
while sync is still blocked: analyze alive = True GET alive = True
final file written while sync blocked; final_mtime_ns 1797938834663150800 same_as_raw False import_calls 2
analyze status 200 final findings ['reagent_management'] exempted 1
blocked GET status 200 returned count 2 risk_types ['reagent_management', 'ppe_missing']
response order: GET returned BEFORE analyze; get_done-analyze_done = -0.023655
DB immediately after analyze returns (no extra sync): [('reagent_management', 'confirmed', '')]
events AFTER next GET sync: 1 [('reagent_management', 'confirmed')]
ALL SRV-01 ASSERTIONS PASSED
```

关键变化：
1. 旧 sync 持有 `_import_lock` 阻塞时，analyze 的 final import 也被挡在锁外（`analyze alive=True`），
   所以 **final 之后不可能再有更早读到的旧报告 import**；释放后顺序是「旧 sync import」→「final import」。
2. **analyze 返回后不再需要下一次 GET 自愈**：不触发任何新的 `/api/events` sync，直接查
   `reports/events.sqlite3` 就只有 `reagent_management` 一条，`ppe_missing` 不复存在（旧探针此处会残留）。
3. 被阻塞的那次 `/api/events` 确实仍返回 count 2（`['reagent_management','ppe_missing']`）——但它的响应
   在 analyze 响应 **之前 23.7ms** 返回，是 final 提交前的线性化旧快照，不再是「final 之后写回」的残留；
   其后新的 GET 是一次 sync 后 count 1。

**加做**：
- `%TEMP%\r13core_probe\probe_lock_reentrant.py`：同一线程已持 `_import_lock` 再调 `sync_reports`（内部再
  取 RLock）→ `imported 12 events 12`，无死锁；8 线程 × 3 轮并发 `sync_reports` + `import_report` 全部正常
  退出、无异常、无死锁。
- `%TEMP%\r13core_probe\probe_lock_exception.py`：已复核事件 finding 身份变化时 `sync_reports` 抛出预期
  `ValueError`，之后 `es._import_lock.acquire(timeout=1.0)` 返回 True → 异常路径释放锁。
- 原 R12 探针 `%TEMP%\r12_srv_ppe_reconcile_race_probe.py` 的直接重放会出现 40s `join` 的等待（因为
  analyze 的 import 被锁挡住，正是修复生效），所以用上面的确定性版本；未改 R12 原探针。

---

## 相关 pytest 子集（未跑全量）

- `.venv\Scripts\python.exe -m pytest -q tests\test_model_roles.py tests\test_events.py tests\test_job_runtime_r882.py tests\test_runtime_p2_r896.py`
  → **371 passed in 7.39s**
- `.venv\Scripts\python.exe -m pytest -q tests\test_llm_r896_fixes.py tests\test_p2_llm_r896.py tests\test_p2_audit_model_r896.py tests\test_fix_ct01_budget_r896.py tests\test_dispatcher_r880.py tests\test_dispatcher_r896_local_only_fix.py -k "usage or norm or total or budget or multi or direct or llm or dispatcher"`
  → **135 passed, 21 deselected in 17.73s**
- 未跑全量（lead 负责）；未改 `src/app/ui/tests`。

## 探针清单（均在 `%TEMP%`，不在仓库）

| 文件 | 用途 |
|---|---|
| `%TEMP%\r13core_probe\probe_core01_usage.py` | total-only 归一幂等 + 多图 4 格记账 |
| `%TEMP%\r13core_probe\probe_core02_ids.py` | id 精确匹配、跨线程、错/重复 id、拒绝空 id、FIFO 兼容 |
| `%TEMP%\r13core_probe\probe_core03_threadleak.py` | thread-local 已删、200 次异线程回执无残留 |
| `%TEMP%\r13core_probe\probe_core04_truncated.py` | `truncated_unknown` / `completed` / 已知长度边界 / progress 对照 |
| `%TEMP%\r13core_probe\probe_srv01_race.py` | R12-SRV-01 确定性复现（锁下旧 sync→final；DB 即时断言） |
| `%TEMP%\r13core_probe\probe_lock_reentrant.py` | RLock 重入、8 线程并发 sync/import 无死锁 |
| `%TEMP%\r13core_probe\probe_lock_exception.py` | import 抛错后锁释放 |
| 原 `%TEMP%\r12core_probe\probe_multi_totalonly.py` / `probe_completed_exact_gen.py` | 重跑确认原探针口径 |
| 原 `%TEMP%\r12core_probe\probe_cb_crossthread.py` / `probe_cb_nonlifo.py` / `probe_cb_thread_leak.py` | 不带 id（旧 FIFO）仍按设计复现；带 id 新探针已闭合 |

## 新发现（R13-CORE）

**0 条。** 上述 `progress()` 缺字段、拒绝 decision 的空 id 与 docstring 旧示例均列为非计数观察
（见各节）：前者无下游按 `truncated` 做完成判定，后者当前生产调用路径不可达且是沿用旧 FIFO 语义，
不满足「可复现的新问题/回归」的计数门槛。未重报 lead 列出的已记录未修项。
