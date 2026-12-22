# R11 第二遍全面复审 · CORE（agents / risk_rules / pipeline / llm / dispatch / roles / profiles / gateway / streaming / job runtime / stream ingest / orchestrator）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；branch `1221night`；HEAD `15be2ab`
- 复审对象：HEAD 全量代码（不是只看 diff）。按任务给出的优先级读：
  `src/agents.py`、`src/risk_rules.py`、`src/pipeline.py`、`src/llm.py`、`src/model_dispatcher_r880.py`、
  `src/dispatcher_llm_r884.py`、`src/model_roles.py`、`src/model_profiles_r888.py`、`src/model_gateway.py`、
  `src/streaming.py`、`src/job_runtime_r882.py`、`src/stream_ingest_r876.py`、`src/autonomous_risk_orchestrator.py`。
- 方式：以 HEAD 源码逐段读 + 调用方/测试契约核对 + `%TEMP%\r11core_probe\*.py` 可执行探针。
  **只读**：未改 `src/ app/ ui/ tests/`，只新增本报告。探针均写在 `%TEMP%\r11core_probe\`。
- 基线测试（`.venv\Scripts\python.exe -X utf8 -m pytest -q`
  `tests/test_job_runtime_r882.py tests/test_dispatcher_r880.py tests/test_model_roles.py tests/test_model_gateway_r816.py tests/test_model_profiles_r888.py tests/test_streaming.py tests/test_dispatcher_r896_local_only_fix.py`）：
  **506 passed in 34.16s**。下面的缺陷均在这些现有断言之外。
- 已按要求不重报 `R9-A-06`、`R9-B-02..06`、`R6-B-02`、`R2F-01` 以及已修旧条。

## 结论

**新增 6 条：P0 0 / P1 0 / P2 4 / P3 2。**

| ID | 等级 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R11-CORE-01** | **P2** | 挂死 / stop 契约 | `src/job_runtime_r882.py:1021-1025, 1337-1343, 1439` | `job_timeout_s=None` 时 `JobRuntime.stop()` 无法打断在飞 analyze_fn：`run()` 永久挂起、`stop()` 自身阻塞 10s 后返回 |
| **R11-CORE-02** | **P2** | 预算绕过（顺序即可触发） | `src/dispatcher_llm_r884.py:1250`；`src/model_roles.py:1553-1561` | `SecondaryReviewRuntime.review()` 调 `begin_call(sample_id)` 不传 `estimated_tokens`，token 预算可用 90+90 越过 100 上限，第二次调用实付后才被 `record_success` 判超 |
| **R11-CORE-03** | **P2** | 并发预算错误 / 预留串单 | `src/model_roles.py:1523-1534, 1553-1561` | 预留按 `sample_id` 的 FIFO 列表 `pop(0)`；并发调用完成顺序与准入顺序相反时会释放**别人**的预留，随后可再准入，使真实消耗超总预算（1000 预算实测记到 1800） |
| **R11-CORE-04** | **P2** | 计费漏记（失败读成正常） | `src/dispatcher_llm_r884.py:751-785`（对照 `:652-674`） | 多图直连只成功时 `_record_usage`：`_post` 已拿到 usage、随后 JSON 解析/取值抛错走 except 时，已计费 token 完全不入 `usage_log`，与单图路径“解析失败也记账”不一致 |
| **R11-CORE-05** | **P3** | 状态契约 / 失败读成正常 | `src/job_runtime_r882.py:1487-1499, 1685-1687` | 未知长度 iterator + `max_frames` 截断时：`limit_reached=True` 但 `truncated=False, completed=True`，截断被读成完整完成 |
| **R11-CORE-06** | **P3** | R10-A-02 修复不闭合 / 快照语义 | `src/autonomous_risk_orchestrator.py:595-604` | `_QueueSnapshot` 未覆写 `__iadd__` / `__imul__`：`q += [x]` 静默改隐藏基列表（`len(q)` 不变而 `list.__len__(q)` 变了）；`q *= 1` 后变量变成普通可变 list，只读快照语义丢失 |

---

## R11-CORE-01 · P2 · `job_timeout_s=None` 时 stop 失效，run 永久挂起

**位置**：`src/job_runtime_r882.py:1021-1025`（`_run_attempt` 在 `self.job_timeout_s is None` 时直接同步 `self._fn(job)`）、
`:1337-1343`（`JobRuntime.stop()` 的承诺）、`:1439`（`run()` 里 `self._pool.drain()` 无超时）。

**原因**：超时路径把 `analyze_fn` 放进 daemon 辅助线程并轮询 `_abort_event`，但 `job_timeout_s is None`
分支直接在当前 worker 线程同步调用 `self._fn(job)`，从不检查 `_abort_event`。`stop()` 只能置位
`_abort_event`，无法打断在飞的同步调用。`JobRuntime.run()` 又在 `_feed` 后调用无超时 `_pool.drain()`，
因此永不返回；`stop()` 自己还会 `close(timeout=10)` join 等 10 秒。

**复现**（`%TEMP%\r11core_probe\probe_stop_none_timeout.py`；各 1 个 job，`fn` 里 `time.sleep(60)`）：

```python
rt = jr.JobRuntime(fn, workers=1, cap=1, scale_interval_s=10, job_timeout_s=None)
th = threading.Thread(target=rt.run, args=([job(0)],), daemon=True); th.start()
started.wait(2); rt.stop(); th.join(2.0)
print(th.is_alive(), rt._pool.stats()["in_flight"])
```

```text
job_timeout_s=0.3  run_alive_after_stop_2s= False  elapsed= 0.11  pool_stats={'in_flight': 0, 'cancelled': 1, 'closed': True}
job_timeout_s=None run_alive_after_stop_2s= True   elapsed= 12.02 pool_stats={'in_flight': 1, 'cancelled': 0, 'closed': True}
```

**影响**：`job_timeout_s` 是公开参数，`None` 在 `__init__` 中被明确接受（`:788-794`）；
`JobRuntime.stop()` 的文档写明“在飞等待立即放弃为 status=cancelled”。传 `None` 时（例如评测/本地慢模型、
用户显式关超时）只要有一帧挂住，`run()` 线程与 `stop()` 调用方都无法收尾，且 `in_flight` 永不归零；
只能杀进程。属于服务停机/取消路径的挂死。

**修法提示**：`job_timeout_s is None` 也走“daemon helper + 轮询 `_abort_event`”的同一路径（只是 deadline 无限）；
或者至少在循环里检查 `_abort_event`。`JobRuntime.run()` 的 `drain()` 在 stop 后应有界。

**新缺陷**：此前 R7/R8 报告的是 feeder 预取/成本护栏挂死，未涉及 `job_timeout_s=None` 的取消路径。

---

## R11-CORE-02 · P2 · shadow 复核的 token 预算预留恒为 0，90+90 可越过 100

**位置**：`src/dispatcher_llm_r884.py:1250`（`decision = self.budget.begin_call(sample_id)`，没有
`estimated_tokens=...`）；`src/model_roles.py:1553-1561`（准入只检查 `tokens_used + reserved + estimated_tokens`）。

**原因**：`SecondaryReviewRuntime.review()` 明明已有 `role_config.max_tokens`（就是 `CallBudget.per_call_max_tokens`），
但每次准入都按 `estimated_tokens=0` 申请。`begin_call` 只有在 `tokens_used >= max_total_tokens` 时才拒绝；
剩余 10 tokens 时仍放行一次最多 100 tokens 的调用，调用真实发生、`record_success` 收到 usage 后才因
`tokens_used > max_total_tokens` 返回 `token_budget_exhausted`。也就是说预算是**事后**才发现超了，钱已花。

**复现**（`%TEMP%\r11core_probe\probe_secondary_budget.py`）：`RoleConfig`（预算 `max_tokens=100`、每调用
`max_tokens=100`）+ fake registry + fake backend（每次 `call_vision` 回 `usage.total_tokens=90`、`ok=True`），
对同一条 `status="uncertain"` 的 `RiskFinding` 连续 `rt.review()` 两次：

```text
0 call_ok True outcome True  ok tokens_used 90  budget 100 skipped None
1 call_ok True outcome False token_budget_exhausted tokens_used 180 budget 100 skipped budget_outcome_failed
backend calls: 2
```

**影响**：`review.secondary` 是默认 off、用户显式开启的真实计费 shadow 调用；`budget.max_tokens` 是
`model_roles` 的“总 token 预算”硬上限。当前每轮可超支接近一次完整调用；若调用方把该 budget 当作成本护栏，
会被击穿（且第二次调用的结果被丢弃，纯浪费）。与 R10-B-01（cost_tracker 低估总价）是不同根因。

**修法提示**：`begin_call(sample_id, estimated_tokens=int(role_config.max_tokens))`
（或至少传该次 `max_tokens` 的合理上界），让准入阶段就拒绝剩余预算不足的调用。

---

## R11-CORE-03 · P2 · CallBudget 预留用 FIFO `pop(0)`，并发乱序完成会放错预留 → 超总预算

**位置**：`src/model_roles.py:1523-1534`（`_take_admission` 按 `sample_id` 取 `pending.pop(0)`）、
`:1553-1561`（`begin_call` 把估计追加到同一个按 sample 的队列）。

**原因**：预留是每次准入的 `estimated_tokens`，但回执时只凭 `sample_id` 从队首弹出，不绑定到具体调用。
同一 sample 上并发两个调用（A 估计大、B 估计小），B 先完成后会弹掉 A 的估计，把 A 仍占用的额度提前释放；
此时再准入 C，就会按已释放的余额放行。A 完成后扣实际 token；C 完成后总收入超预算。
`CallBudget` 正是为并发账本设计（`_in_flight`、`_reserved_tokens`、RLock 都在），因此并发是设计内用法。

**复现**（`%TEMP%\r11core_probe\probe_cb_reservation.py`；预算 1000）：

```python
b.begin_call("s", estimated_tokens=900)   # A allowed, reserved 900
b.begin_call("s", estimated_tokens=0)     # B allowed, reserved 900
b.record_success("s", tokens=0)           # B 先完成：弹走 A 的 900 → reserved 0
b.begin_call("s", estimated_tokens=900)   # C allowed（实际 A+C 在飞）
b.record_success("s", tokens=900)         # A ok: used 900
b.record_success("s", tokens=900)         # C: token_budget_exhausted, used 1800
```

```text
A True {'tokens': 900, 'pending_by_sample': {'s': [900]}} 1
B True {'tokens': 900, 'pending_by_sample': {'s': [900, 0]}} 2
record B (out of order) True {'tokens': 0, 'pending_by_sample': {'s': [0]}} 1
C True {'tokens': 900, 'pending_by_sample': {'s': [0, 900]}} 2
record A True ok 900
record C False token_budget_exhausted 1800 budget 1000
stats usage 1800 successful_calls 2
```

**影响**：预算契约被并发破坏：`max_total_tokens=1000` 时实测真实记入 1800（第二发在飞前已按 0 预留）；
`max_total_calls` 不受影响，但 token/成本护栏被击穿。和 R11-CORE-02 不同，这个缺陷即使调用方正确传了
`estimated_tokens` 也会触发。

**修法提示**：回执不能假设同 sample FIFO。至少让调用方拿到 reservation id 并在回执时带上；
最小改法是在 `begin_call` 的 `CallDecision` 里加 `reservation_id`，`_pending_estimates` 改成
`dict[reservation_id] -> (sample_id, estimate)`，`record_*` 接收该 id。若暂别不了接口，至少改成按
`estimated_tokens` 精确匹配（仍不完美），而不是 `pop(0)`。

---

## R11-CORE-04 · P2 · 多图直连在“已拿到 usage、随后解析失败”时漏记全部 token

**位置**：`src/dispatcher_llm_r884.py:751-785`（`_direct_multi_image`）：
- `:753-755` 建 `usage_sink`，`_capture_client_usage(client, usage_sink)` 包住 `_post`，然后
  `data = client.analyze_images(...)`；
- `:758-767` **只有成功路径**才读 `usage_sink` 并 `_record_usage`；
- `:770-785` 的 `except` 只 `_record(...ok=False)`，完全没有 usage 记账。

对照单图 `_dispatch_vision_call`（`:652-674`）：它先收集 attempts 的 usage 并 `_record_usage`，
再解析 JSON——即“usage 已拿到 = 这次调用已计费；即使后续 JSON 解析失败也要记账”。

**原因**：真实 `OpenAICompatibleVisionLLM._post` 成功返回带 `usage` 的原始响应后，`analyze_images`
（`src/llm.py:973-985`）还会 `extract_json(self._content(data))`；正文不是合法 JSON 时 `extract_json`
抛 `ValueError`。`_capture_client_usage` 的 `_wrapped` 已经把 usage 写进 `usage_sink`，但异常路径把
sink 丢弃。`AnthropicVisionLLM` 同样先 `_post` 再取 text/parse。

**复现**（`%TEMP%\r11core_probe\probe_multi_usage.py`；fake `VisionBackend.make_client()` 返回一个
带 `_post`/`_content` 的 client：`_post` 返回 `usage={prompt:1000, completion:500, total:1500}` 与正文
`"this is not json"`；`analyze_images` 复刻真实客户端先 `_post` 再 `extract_json` 的顺序。两张临时图片
触发 `len(paths)>1` → `_direct_multi_image`）：

```text
raised: 多图模型调用失败（task=perception；模型 fake-vision；fallback=human_review）：ValueError: 无法从模型返回中解析 JSON...
usage_log: []
usage_totals: {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
calls: 0
routing tasks: ['perception']
```

**影响**：多图（整图+裁剪图）调用在模型返回非 JSON 时——恰恰是 `human_review` 兜底的常见失败——已经
计费的 1500 tokens 不会进 `llm.usage_log` / `_usage_totals`，server 的 `_ct01_settle_llm_usage`
（`app/server.py:5697-5720`）读不到任何 entry，只会 `release_reservation`、不写 cost ledger；
预算预留整体释放，下一轮可继续调用。与 R3-LLM-06/R9-B-01 的 total-only 记账是不同路径的漏记。

**修法提示**：把 `usage_sink` 的读取与 `_record_usage` 移到 `finally`/两条路径共用（成功、解析失败、
`analyze_images` 抛出但 `_post` 已返回三种情况），与单图路径一样“拿到 usage 就记账”。

---

## R11-CORE-05 · P3 · 未知长度 iterator 被 max_frames 截断仍报 `completed=True`

**位置**：`src/job_runtime_r882.py:1487-1499`（`_feed` 到 `max_frames` 时置 `_limit_reached=True`，
仅当 `_total is not None and _total > _submitted` 才置 `_truncated`）；`:1685-1687`
（`completed = not stopped and not truncated and not cost_limit_hit`，不看 `limit_reached`）。

**原因**：对不知道长度的 iterator（最常见的实时帧生成器，`_guess_total` 返回 None），到达 `max_frames`
就停，但 `truncated` 只能为 False；`completed` 的公式也不看 `limit_reached`。结果是：
“已到帧数上限（还有更多帧）”的截断运行被 API 报告为 `completed=True`。
注释（`:1484-1486`）确实选择“未知长度只标 limit_reached”，但 `completed` 的语义是“已完成全部”，
两者矛盾；调用者若按 `completed` 决定是否继续追帧/是否可信，会把截断当完整。

**复现**（`%TEMP%\r11core_probe\probe_completed_gen.py`）：`gen()` 产出 1000 个 FrameJob 的 generator，
`run_stream_jobs(gen(), analyze, workers=1, cap=1, max_frames=5)`：

```text
{'completed': True, 'truncated': False, 'limit_reached': True, 'stop_reason': None} submitted 5 total None
```

**影响**：公共返回值（`run_stream_jobs` / `JobRuntime.run` 结果顶层字段）语义误导；已有测试只覆盖
“list 恰好 == max_frames”和“list 超长” (`test_job_runtime_exact_max_frames_is_not_truncated`)，
未覆 generator/iterator 这个边界。

**修法提示**：`completed` 至少应包含 `and not self._limit_reached`（未知长度时到达上限也是“因上限停止”，
不应称完整完成）；或者把 `completed` 明确改名为“未失败”，另设 `fully_completed`。
若坚持未知长度无法判断，则 `limit_reached=True` 时 `completed` 应为 False/None，而不是 True。

---

## R11-CORE-06 · P3 · R10-A-02 的“完整 list 语义”还漏了 `__iadd__` / `__imul__`

**位置**：`src/autonomous_risk_orchestrator.py:595-604`（R10 新增了 `__radd__`/`__mul__`/`__rmul__`/
`count`/`index` 等，但 `_QueueSnapshot(list)` 没有覆写 `__iadd__`、`__imul__`），
`:620-627`（`append/...` 才被设为 `_readonly`）。

**原因**：`_QueueSnapshot` 的基列表始终为空，数据在 `_src`（现在加 `_n`）。
`q += [x]` 会调用继承来的 `list.__iadd__`，把 `x` 写进**隐藏的基列表**，而 `__len__`/`__iter__`/
`json.dumps` 仍按 `_src[:_n]` 走，于是看起来“没变”，但 `list.__len__(q)` 与 `len(q)` 已不一致；
`q *= 1` 会调用 `__mul__`（返回普通 list）并由 `*=` 绑定回变量，变量从此变成**可变普通 list**，
不再是只读快照（`append` 等也重新可用）。两者都绕过了 R10-A-02 专门加的只读拦截。

**复现**（`%TEMP%\r11core_probe\probe_queue_imul.py`；对 `src=[{"a":1},{"a":2}]` 的 `_QueueSnapshot`）：

```text
type after *=1: list len 2 same? False
after += type: _QueueSnapshot len 2 list.len 1 src len 2
```

以及 `%TEMP%\r11core_probe\probe_queue_inplace.py` 里 `q += [{"a":3}]` 后
`len(q)==2, list(q)==旧2项, list.__len__(q)==1`。

**影响**：低（当前调用方只做 len/索引/迭代，现有测试用不到 `+=`/`*=`）；但它直接反驳了 R10-A-02 的
“list 子类常用语义都显式实现/只读”修复，任何下游把 `human_review_queue` 快照当普通 list 做
`q += [...]` / `q *= 2` 都会得到与 `len`/迭代不一致的静默结果，或拿到可变的普通 list。

**修法提示**：显式覆写 `__iadd__`/`__imul__` 抛 TypeError（或返回正确语义的新快照），
与 `append = ... = _readonly` 保持一致。

---

## 附：本轮探针清单（均在 `%TEMP%\r11core_probe\`，不在仓库）

| 文件 | 用途 |
|---|---|
| `probe_stop_none_timeout.py` | R11-CORE-01：`job_timeout_s=0.3` vs `None` 的 `stop()` 对比 |
| `probe_secondary_budget.py` | R11-CORE-02：SecondaryReviewRuntime 预算 100 实耗 180，2 次真实调用 |
| `probe_cb_reservation.py` | R11-CORE-03：CallBudget 乱序回执 + 第三次准入 → used 1800 / budget 1000 |
| `probe_multi_usage.py` | R11-CORE-04：多图 `_post` 有 usage、解析失败时 `usage_log=[]` |
| `probe_completed_gen.py` | R11-CORE-05：generator + max_frames=5 → completed True / limit_reached True |
| `probe_queue_imul.py` / `probe_queue_inplace.py` | R11-CORE-06：`+=`/`*=` 绕过 `_QueueSnapshot` 只读/语义 |

本轮未对已记录未修项（R9-A-06、R9-B-02..06、R6-B-02、R2F-01）重复计数；
`src/streaming.py`、`src/stream_ingest_r876.py`、`src/model_gateway.py`、`src/model_profiles_r888.py`
本轮未发现满足“可复现 + 新”门槛的缺陷（R9-B 已记录的 allowlist/逃生门问题不再重报）。
