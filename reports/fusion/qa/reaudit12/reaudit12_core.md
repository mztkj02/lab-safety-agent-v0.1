# R12 闭环复核 · CORE（R11-CORE-01..06）

- 仓库 `D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`
- `git log --oneline -3` 实测：`1ea86af r11 fixes: second full rewrite audit (22) ...` / `15be2ab` / `fe81f93`
  → 复核对象 HEAD=`1ea86af`（R11 修复之后）。
- 只读：未改 `src/`、`app/`、`ui/`、`tests/`；只新增本报告。
- 逐条读了 `git show HEAD -- src/job_runtime_r882.py src/model_roles.py src/dispatcher_llm_r884.py src/autonomous_risk_orchestrator.py`；
  重跑了 `%TEMP%\r11core_probe\*.py` 的全部 core 探针；新探针在 `%TEMP%\r12core_probe\*.py`。
- 相关测试子集（8 个文件，不是全量）：
  `test_job_runtime_r882.py test_runtime_fix_r896.py test_runtime_p2_r896.py test_model_roles.py
  test_p2_audit_model_r896.py test_dispatcher_r880.py test_dispatcher_r896_local_only_fix.py
  test_autonomous_risk_orchestrator.py` → **503 passed in 19.93s**。下面的残余问题都不在这些断言之内。

## 结论

**R11-CORE 六条：闭合 4/6。真：01、02、05、06；假（未完全闭合）：03、04。**

**新发现 R12-CORE-01..04 共 4 条（P2 2 条 / P3 2 条）**，其中 01 是 R11-CORE-04 的同承诺残余，
02 是 R11-CORE-03 的剩余路径，03 是 R11-CORE-03 修法新引入的 thread-local 泄漏，
04 是 R11-CORE-05 修法新引入的边界回归。

| ID | 级别 | 闭合? | 一句话 | 归入 |
|---|---|---|---|---|
| R11-CORE-01 | P2 | **真** | `None` 也走 daemon helper + 轮询 abort；原探针 run 在 0.11s 内结束、cancelled=1 | — |
| R11-CORE-02 | P2 | **真** | `begin_call(estimated_tokens=max_tokens)`；第二次 `budget_denied`，backend 只调 1 次 | — |
| R11-CORE-03 | P2 | **假** | thread-local aid 只对“同线程 + LIFO 顺序”的回执有效；同线程非 LIFO / 跨线程仍串预留，实测仍 1800/1000 | R12-CORE-02 / 03 |
| R11-CORE-04 | P2 | **假** | 原探针（prompt/completion 形状）已记账；但 total-only usage 被第二次 `_norm_usage` 归一成 `{}`，成功/失败都仍漏记 | R12-CORE-01 |
| R11-CORE-05 | P3 | **真** | 未知长度 + max_frames → `completed=False`（原探针闭合）；但 `truncated` 仍 False，且恰好 max_frames 的 generator 被新判未完成 | R12-CORE-04 |
| R11-CORE-06 | P3 | **真** | `+=` / `*=` 都抛 `TypeError("_QueueSnapshot is read-only")`，不再改隐藏基列表 | — |

---

## R11-CORE-01（P2）· 闭合 = 真

**修复 diff**（`src/job_runtime_r882.py:1021-1054`）：删掉 `job_timeout_s is None` 的同步直调分支；现在
`deadline = None if self.job_timeout_s is None else mono + timeout`，循环用 `remaining=0.05` 时
`done.wait(min(remaining,0.05))`，随后检查 `_abort_event` / `done`。`None` 时 deadline 无限但仍是
**50ms 阻塞等待**，不是忙等；`stop()` → `AdaptivePool.close()` → `_abort_event.set()` 能打断等待。

**重跑原探针** `%TEMP%\r11core_probe\probe_stop_none_timeout.py`（输出）：

```text
job_timeout_s=0.3 run_alive_after_stop_2s= False elapsed= 0.11 pool_stats= {'in_flight': 0, 'cancelled': 1, 'closed': True}
job_timeout_s=None run_alive_after_stop_2s= False elapsed= 0.11 pool_stats= {'in_flight': 0, 'cancelled': 1, 'closed': True}
```

**新回归排查**：`deadline is None` 时每次 `done.wait(0.05)` 后检查 abort，不存在空转；`done` 已置位时
`wait` 立即返回 True；helper 线程异常/正常值都经 `done.set()` 发布（Event 提供 happens-before），
走回 `("error", exc)` / `("ok", value)` 与旧同步路径一致。没有发现可复现的新问题。
（`None` 时改为每 attempt 一个 daemon 线程属于该修复的预期代价；原超时路径已如此。）

## R11-CORE-02（P2）· 闭合 = 真

**修复 diff**（`src/dispatcher_llm_r884.py:1259`）：

```python
decision = self.budget.begin_call(sample_id, estimated_tokens=int(self.role_config.max_tokens))
```

**重跑原探针** `%TEMP%\r11core_probe\probe_secondary_budget.py`：

```text
0 call_ok True outcome True ok tokens_used 90 budget 100 skipped None
1 call_ok None outcome None None tokens_used 90 budget 100 skipped budget_denied
backend calls: 1
```

90 实耗 + 下次 100 上界 > 100 → 准入阶段即拒；第二次不再真实计费。逻辑闭合。

## R11-CORE-03（P2）· 闭合 = 假（只对 LIFO 同线程有效）

**修复 diff**（`src/model_roles.py:1322-1325, 1534-1548, 1578-1584`）：`_pending_aids` 保存每次准入的
自增 aid，`begin_call` 把 aid 压入本线程的 `threading.local().stack`；`_take_admission` 从
`aids` **末尾往前**找第一个“在本线程 stack 里”的 aid，找到就弹它的 estimate；找不到 `idx=0`
（旧的 per-sample FIFO 队首）。这不是调用方拿到的 reservation id，只是“同线程最近一次没回执的 aid”。

### 残余 A：同线程、非 LIFO 的乱序回执仍串预留（原 R11-CORE-03 的同类缺陷）

`%TEMP%\r12core_probe\probe_cb_nonlifo.py`（预算 1000，A est=0、B est=900，同线程先回执 A、再回执 B）：

```text
begin A True reserved 0
begin B True reserved 900
record A (first) True reserved 0
begin C True allowed used 0 reserved 900
record B True ok used 900
record C False token_budget_exhausted used 1800 budget 1000
FINAL tokens_used 1800 budget 1000 calls_allowed 3 successful 2
```

原因：A 先回执时，`_take_admission` 从 `aids` 末尾找到 B 的 aid（2 在本线程 stack 中）→ 弹走了
B 的 900 estimate → C 被错误放行。**原探针只覆盖了“B 先完成”的 LIFO 顺序**，换一个同样合法的
完成顺序就复现 1800 > 1000。并发/异步回调里（尤其 asyncio 所有协程同一线程）这个顺序很自然。

### 残余 B：跨线程 begin→record 时 stack 为空，退回 FIFO 队首

`%TEMP%\r12core_probe\probe_cb_crossthread.py`（主线程 begin，工作线程 record）：

```text
begin A(900): True
begin B(0): True
after B record (other thread) reserved = 0
begin C(900): True
FINAL tokens_used 1800 budget 1000 successful 2 budget_exceeded_count 1
```

回执线程 never called `begin_call`，它的 `threading.local.stack` 为空 → `idx=0` → 弹 A 的 900。
与修复前 `pop(0)` 完全一样。`CallBudget` 本身有 `RLock`/`_in_flight` 明示支持跨线程，calling
thread ≠ receipt thread 是合法用法（线程池执行 provider 调用很常见）。

### 新回归 C：未清理的 thread-local aid 泄漏 → R12-CORE-03

见下。

**修法方向**（供修复参考）：不要用线程身份猜调用身份。让 `begin_call` 在 `CallDecision` 返回
不可猜的 `reservation_id`（或 token），`record_success/record_failure` 增加可选 `reservation_id=`，
按 id 精确 pop；拿不到 id 的旧调用方退化为 FIFO 并显式记审计。至少不应把“本线程最近准入”当回执身份。

## R11-CORE-04（P2）· 闭合 = 假（total-only 形状仍漏）

**修复 diff**（`src/dispatcher_llm_r884.py:751, 780-787`）：`usage_sink` 提到 try 外，except 分支
增加

```python
_u = _norm_usage(usage_sink.get("usage"))
if _u:
    log["usage"] = dict(_u)
    self._record_usage(task, model, _u)
```

**原探针**（prompt=1000/completion=500）重跑：`usage_log` 记到 1500，`calls=0`，OK。

**但 total-only 形状仍漏记**：`_capture_client_usage._wrapped`（:422-452）已经把 usage 归一化后写进
sink；对 `{"total_tokens":1500}`，`_norm_usage` 会写成
`{"prompt_tokens":0,"completion_tokens":0,"total_tokens":1500}`。随后 :758 的成功路径 / :782 的
新 except 路径再调一次 `_norm_usage(...)`：此时 `prompt_tokens=0`、`completion_tokens=0` 都不是
None，走到 `if p == 0 and c == 0: return {}` → **整条 usage 丢失**。

`%TEMP%\r12core_probe\probe_multi_totalonly.py`（多图 fake client 的 `_post` 只返回
`usage: {"total_tokens": 1500}`；分别用非法 JSON / 合法 JSON）：

```text
fail=True raised LLMCallError
  usage_log: []
  usage_totals: {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
fail=False success return
  usage_log: []
  usage_totals: {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
```

即：R11-CORE-04 的承诺“拿到 usage 就记账”在 total-only 网关下仍不成立，失败与成功两条路都漏；
成功路径的双重 `_norm_usage` 是旧问题，新加的 except 分支原样继承了它（所以这同时是闭合缺口
R11-CORE-04 和新发现 R12-CORE-01）。R3-LLM-06/R9-B-01 已登记的是 server 消费端，这里是
`_capture_client_usage`→`_direct_multi_image` 的第二次归一化，不是同一处。

**修法方向**：`_capture_client_usage` 存 raw 或存归一化结果时同时保留 total-only；调用端不要
再 `_norm_usage` 一次（或让 `_norm_usage` 在 `p==c==0 and total>0` 时回退成 total-only）。
建议 tests 同时覆盖 fail/success × prompt-completion/total-only 四格。

## R11-CORE-05（P3）· 闭合 = 真（completed 口径），边界回归 → R12-CORE-04

**修复 diff**（`src/job_runtime_r882.py:1681-1685`）：`completed` 增加
`and not (self._limit_reached and self._total is None)`。`_feed` 到 max_frames 时（:1483-1486）
仍只置 `_limit_reached=True`，`_truncated` 条件没变。

**重跑原探针** `%TEMP%\r11core_probe\probe_completed_gen.py`：

```text
{'completed': False, 'truncated': False, 'limit_reached': True, 'stop_reason': None} submitted 5 total None
```

原报告的“completed=True 把截断读成完整完成”已不再成立，按该报告建议的 completed 口径算闭合。

**但有两处需要记账**（详见 R12-CORE-04）：
1. R11_CLOSURE 结算表写“未知长度到帧数上限置 `_truncated=True`（fail-closed）”，**代码没有置**
   `_truncated`：`res["truncated"]`、`res["summary"]["truncated"]`、`progress["truncated"]` 仍是 False
   （n=6、max_frames=5）。按 `truncated` 字段消费的调用方依然会读到“未截断”。
2. 新条件对**恰好** `max_frames` 帧的未知长度 iterator 也判 `completed=False`（n=5、max_frames=5），
   而它的源已正常耗尽，属于新引入的 false negative。已知长度的 list 恰好 5 帧仍是 True（有测试保护）。

## R11-CORE-06（P3）· 闭合 = 真

**修复 diff**（`src/autonomous_risk_orchestrator.py:628-629`）：

```python
append = extend = insert = remove = pop = clear = sort = reverse = _readonly
__iadd__ = __imul__ = _readonly  # R11-CORE-06：`+=`/`*=` 也走只读拦截
```

**重跑原探针** `%TEMP%\r11core_probe\probe_queue_imul.py` / `probe_queue_inplace.py`：`s *= 1` 与
`s += [...]` 都在第一行抛 `TypeError: _QueueSnapshot is read-only`；`__len__`/`__iter__`/`json.dumps`/
切片/`+`/`*` 等正常只读语义未被改，`test_autonomous_risk_orchestrator.py` 的相关用例通过。
没有发现新回归（`q = q + [...]` 返回普通 list 是 R10 既有约定，不算本次改动）。

---

## 新发现（R12-CORE）

### R12-CORE-01（P2）· 多图直连 total-only usage 被双重 `_norm_usage` 归一成 `{}`，成功和失败都漏记

- **位置**：`src/dispatcher_llm_r884.py:422-452`（`_capture_client_usage` 存的是已归一化 dict）、
  `:758`（成功路径再 `_norm_usage`）、`:782`（R11 新增 except 路径再 `_norm_usage`）、
  `src/dispatcher_llm_r884.py:382-409`（`_norm_usage` 在 `prompt_tokens=0, completion_tokens=0` 时
  直接 `return {}`，不看 total）。
- **触发**：OpenAI 兼容 / Anthropic 网关的 usage 只有 `total_tokens`（无 prompt/completion，
  R3-LLM-06/R9-B-01 已确认这类网关真实存在）；多图（`len(paths)>1`）走 `_direct_multi_image`；
  无论正文能否解析成 JSON。
- **复现**：`%TEMP%\r12core_probe\probe_multi_totalonly.py`（见上 R11-CORE-04 节输出）；
  `usage_log=[]`、`usage_totals` 全 0。
- **影响**：这张图的多图调用已计费 1500 token，但 `DispatcherLLM.usage_log` / `_usage_totals` /
  `routing_summary()["usage"]` 全为 0；server 的 `_ct01_settle_llm_usage` 读不到 entry →
  预算/花费护栏看不到这笔钱。既有成功路径与新 except 路径同病。
- **修法**：sink 存 raw `_usage_from_raw` 结果；或别二次 `_norm_usage`；或让 `_norm_usage` 在
  `p==c==0 and total_tokens>0` 时返回 total-only。补 total-only × (success/fail) 测试。

### R12-CORE-02（P2）· R11-CORE-03 未闭合：CallBudget thread-local aid 只认“同线程 LIFO”，其它顺序仍超预算

- **位置**：`src/model_roles.py:1534-1548`（从 `aids` 末尾找本线程 stack 中的 aid）、
  `:1578-1584`（begin 时压入 `threading.local()`）。
- **复现 A（同线程非 LIFO）**：`%TEMP%\r12core_probe\probe_cb_nonlifo.py` → `tokens_used 1800 / budget 1000`。
- **复现 B（跨线程 begin→record）**：`%TEMP%\r12core_probe\probe_cb_crossthread.py` → 同样 1800/1000，
  `budget_exceeded_count=1`。
- **影响**：与 R11-CORE-03 原缺陷同等级——真实 token 消耗可以越过 `max_total_tokens` 且第二次调用
  已实付、回执时才被 `token_budget_exhausted` 判超。原探针之所以过，是因为它的回执顺序恰好是 LIFO
  且在同线程；并发回执顺序、或 begin/record 不在同一线程（线程池）都不满足这个隐含假设。
- **修法**：见 R11-CORE-03 节：返回不可猜的 `reservation_id`，回执按 id 精确 pop，不依赖线程身份。

### R12-CORE-03（P3）· 新增 thread-local aid 不清理：异线程回执后长期线程里线性泄漏

- **位置**：`src/model_roles.py:1322-1325`（`_thread_admissions = threading.local()`）、
  `:1580-1584`（每次 begin push）、`:1543-1544`（只从**回执线程**的 stack remove）。
- **复现**：`%TEMP%\r12core_probe\probe_cb_thread_leak.py`：主线程 200 次 `begin_call`，每次由
  工作线程 `record_success`；最后预算账本已 `in_flight=0, reserved=0, pending={}, aids={}`，
  但主线程 `b._thread_admissions.stack` 仍为 **200** 个已失效 aid。
- **影响**：主线程/线程池长驻线程每做一次这种准入就多留一个 int+指针；异常路径/取消路径（已
  begin 未 record）同样只增不减。这是 R11 新增结构带来的无界内存增长（P3，增长慢），且与
  R11-CORE-03 的“跨线程回执”缺口同源。
- **修法**：跨线程无法由 thread-local 清理；改成 reservation_id 后根本不需要 thread-local，
  或至少在 `_take_admission` 无条件清掉对应 aid（它现在只清 stack 中能找到的）。

### R12-CORE-04（P3）· R11-CORE-05 边界：未知长度恰好 max_frames 被新判 `completed=False`，且 `truncated` 仍 False

- **位置**：`src/job_runtime_r882.py:1681-1685`（新 completed 条件）、`:1483-1486`（`_truncated` 未改）。
- **复现**：`%TEMP%\r12core_probe\probe_completed_exact_gen.py`：

```text
generator n=5 max_frames=5:  completed=False truncated=False limit_reached=True stopped=False cost_limit_hit=False submitted=5 total=None
generator n=5 max_frames=10: completed=True  truncated=False limit_reached=False ... submitted=5 total=None
generator n=6 max_frames=5:  completed=False truncated=False limit_reached=True ... submitted=5 total=None
```

- **问题 1（回归）**：n=5 的 generator 只有 5 帧、恰好等于 max_frames，源已正常耗尽，修复前
  `completed=True`，现在为 False（`total is None` 无法区分“恰好耗尽”与“还有更多”）。对
  恰好 max_frames 的 list 仍 True（长度 5 已知），同一语义在 generator 上变成 false negative。
- **问题 2（口径不一致）**：n=6 确实被 max_frames 截断，但 `truncated` 三个输出位置仍 False，
  只是 `limit_reached=True/ completed=False`；R11_CLOSURE 里写的“置 `_truncated=True`”没有实现。
  调用方若按 `truncated` 判断是否截断，仍得到“没截断”。
- **建议**：把“是否因上限停止”与“是否确认有更多”分开命名；如要 fail-closed，`truncated` 也应在
  `limit_reached and total is None` 时保守为 True（或新增字段），不要靠 completed 单字段；同时对
  “generator 恰好耗尽”加一条边界测试/说明。该条只是 P3 语义一致性，无安全后果。

---

## 探针清单（均在 `%TEMP%\r12core_probe\`，不在仓库）

| 文件 | 用途 |
|---|---|
| `probe_cb_nonlifo.py` | R12-CORE-02 残余：同线程非 LIFO 回执 → used 1800/1000 |
| `probe_cb_crossthread.py` | R12-CORE-02 残余：跨线程 begin→record → used 1800/1000 |
| `probe_cb_thread_leak.py` | R12-CORE-03：200 次异线程回执后主线程 stack 仍 200 |
| `probe_multi_totalonly.py` | R12-CORE-01：total-only 多图 fail/success 均 `usage_log=[]` |
| `probe_completed_exact_gen.py` | R12-CORE-04：未知长度恰好 max_frames → completed=False |

重跑的原探针：`probe_stop_none_timeout.py`（01 闭合）、`probe_secondary_budget.py`（02 闭合）、
`probe_cb_reservation.py`（原 LIFO 探针闭合但见 R12-CORE-02）、`probe_multi_usage.py`（04 原形状闭合但见
R12-CORE-01）、`probe_completed_gen.py`（05 闭合）、`probe_queue_imul.py` / `probe_queue_inplace.py`
（06 闭合，抛 TypeError）。
