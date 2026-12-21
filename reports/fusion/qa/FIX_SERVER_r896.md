# FIX_SERVER_r896 — server4 修复（S4-02 / S4-03 / S3-02 / S4-07 / S3-03）

- 日期：2026-12-21（22:48 前后 DSH 崩溃后复核修复仍完整，续跑回归并出报告）
- 修改：`app/server.py`（仅本线写）、`src/lab_memory.py`、新增 `tests/test_fix_server_r896.py`（20 个 case）
- 未动：`src/llm.py`（audit-llm 范围）、`src/prompt_templates.py`（audit-llm 的 PT-01 / 原 S2-01 已改由它负责）、`ui/`；未 commit、未重启、未删数据、未打印 key。
- 原始回归输出：`reports/fusion/qa/fix_server_r896_pytest.txt`

## 0. 完成摘要

| 原编号 | 原级别 | 修了什么 | 回归 |
|---|---|---|---:|
| R896-S4-02 | P1 | `make_benchmark_llm_call` 包装 `client._post`，用 `threading.local` 捕获 provider usage；中途发现的并行线程串 usage 也被覆盖 | 3 case |
| R896-S4-03 | P2 | 每个 analyze / benchmark **各自** `CostTracker`；latest tracker 只供 `/api/cost/summary` 的「本次」；追加 ledger 的 Windows 并发丢行加共享写锁 | 1 case |
| R896-S3-02 | P1 | `LabInventory` 同文件模块级 RLock 整段包住 load→改→save；临时文件 + fsync + `os.replace`；损坏 JSON 抛 `InventoryDataError` 且不动原文件；库存 GET/POST/DELETE 500 明确报错 | 3 case |
| R896-S4-07 | P2 | 4 个 POST（profiles/test、stream/probe、stream/snapshot、stream/start）非 dict JSON body 统一 400 | 12 case |
| R896-S3-03 | P2 | `/api/alerts` 的 limit 真取到 1..200（不再被 snapshot 的 50 条硬截）；limit=0→[]，负值 400 | 1 case |

**S2-01（同名提示词模板覆盖）本线未改**：按 lead 更正范围，PT-01 由 audit-llm 唯一负责，contract 为无 id 同名抛 `PromptTemplateError`，server 原 `except PromptTemplateError → 400` 已能闭环；`src/prompt_templates.py` 与同名模板测试我没碰。

本批**不包含**上一轮审计的 S4-01（P0 任意 JSON 读）及 S4-04/05/06/08/09/10/11 —— 仍在，需要另派或后续修。

## 1. R896-S4-02 — benchmark usage 恒 None / tokens=0（已修）

**根因**：`llm.py` 的 OpenAI/Anthropic 客户端 `analyze_images` 只返回 `extract_json(self._content(data))`，原始响应里的 usage 被丢掉；`make_benchmark_llm_call._call` 又写死 `"usage": None`。两个评测引擎只从 `resp["usage"]` 取 token，故真实评测 `tokens.prompt_tokens=0`、`n_with_usage=0`；随后 server 用 `cost_estimate` 的估算 token 写 ledger 并置 `cost_recorded=True`。

**改法**（`app/server.py:5981` 起，`_bench_usage_from_raw` / 包装 `_post` / `_call` at ~6022）：

- 新增本地 `_bench_usage_from_raw(raw)`：兼容 `prompt_tokens/completion_tokens` 与 `input_tokens/output_tokens`，归一成 `{prompt_tokens, completion_tokens, total_tokens}`；没有 usage / 全 0 / 非数字 → None（不伪造 0）。
- 在 `make_benchmark_llm_call` 里拿到 client 后，`client._post = _post_with_usage`（原 `_post` 闭包保留）：每次 `_post` 返回后把归一 usage 写进 `threading.local().usage`。
- `_call` 每次开头清 thread-local，正常返回与异常返回都带 `getattr(_usage_local, "usage", None)`（解析失败但已计费的调用也能记上）。
- **线程隔离**：benchmark 引擎用 `ThreadPoolExecutor(max_workers=workers)` 共享同一 client，不能用共享 dict；用 `threading.local` 8 线程各回各自 usage。
- 没有改 `src/llm.py` / `src/model_dispatcher_r880.py`。

**测试**（`tests/test_fix_server_r896.py`）：

- 假 `_FakeVisionUsage` 的 `analyze_image` 不返回 usage，只有 `_post` 的原始响应带 `usage=100+i/ i`。assert `call()["usage"]` 等于它。
- 8 线程并发同一 call 对象，各自编号 0..7，断言 usage 分别 `prompt=100+i, completion=i` 不串。
- 没有 usage 的假客户端返回 `usage is None`。
- 修前全部真实走 `usage=None`（假客户端最小复现见上一轮报告 `D:\XHHinfo\tmp\audit_s4_usage_repro.py`）。
- server 端已有 `result.tokens` 统计会随之变为真实值；无 usage 时原有的 `cost_estimate` 回退保持不变。

## 2. R896-S4-03 — 共享 CostTracker 并发串桶（已修）

**根因**：`_r892_cost_tracker` 是 `create_app` 闭包的单例；`_r893_attach_online_cost` 与 `/api/benchmark/run` 都对它调用 `start_execution()`（清空 `_bucket/_by_model` 并改 `_execution_id`）。并发两个 analyze / 评测时一方会清掉另一方的桶，ledger 的 execution_id 也会写错；`/api/cost/summary` 的 execution 与 budget 读到的都是共享桶。

**改法**（`app/server.py:4556, 4569-4594, 4635, 5201`）：

- `_r892_tracker` 不再是单例：新增 `_r892_new_tracker()` 为每次 analyze / 每次 benchmark 各造一个 `CostTracker`（ledger/prices 路径相同，execution bucket 独立）。
- `_r893_attach_online_cost` 用 `tracker = _r892_new_tracker(); execution_id = tracker.start_execution(); _r892_mark_latest_tracker(tracker)`；benchmark 在非 mock 时同理，`_runner` 闭包捕获的是**本次 job 自己的 tracker**。
- `/api/cost/summary` 仍用 `_r892_tracker()` 取「最近一次开始计量的 tracker」；`all` 照旧读 ledger。
- **实现中新发现并修掉**：独立 tracker 后多个线程同时 `open(...,"a")` 写同一个 ledger 在 Windows 上会丢行（测试里 2 个并发 analyze 只剩 2 行）。加 `_R892_COST_WRITE_LOCK` + 本地子类 `_R892SerializedLedgerTracker._append` 串行化落盘（只锁 append 一小段，不锁各自 bucket）。
- 未改 `src/cost_tracker_r885.py`。

**测试**（`test_concurrent_analyze_execution_buckets_do_not_mix`）：

- 用假 `PIPELINE_POOL` 返回带 `config.dispatch.usage_log` 的报告（2 次调用合计 200 in / 100 out）。
- 猴补 `CostTracker.start_execution`：两个线程都完成 start_execution 后才放行（`threading.Barrier(2)`），这是旧实现必串桶的确定性窗口。
- 断言两次响应 `cost.execution_id` 不同；每个 execution 的 ledger 行数 == 该响应 `cost.records` 数 == 2；`summary["all"]["calls"]==4` 且 `summary["execution"]["calls"]==2`。
- 修前：一方响应 id 在 ledger 找不到行 / 另一方被记 4 行（红灯已复现）。

## 3. R896-S3-02 — 试剂登记表并发丢条 / 损坏当空表（已修）

**根因**：`LabInventory.upsert/remove` 是 load→内存改→save 的读改写；实例每次请求新建，没有共享锁，且 `Path.write_text` 非原子。`load()` 把 OSError/JSONDecodeError/非 dict 都当 `EMPTY_STORE`，下一次 upsert 就把损坏表用新表覆盖（原 40 并发仅 30 条）。

**改法**（`src/lab_memory.py`）：

- 新增 `InventoryDataError(RuntimeError)`；新增模块级 `_INVENTORY_LOCKS: resolved-path → threading.RLock` 与 `_inventory_lock(path)`（同路径共用一把，Flask threaded 的多请求才能互斥）。
- `__init__` 的「不存在则建空表」、`load()`、`save()`、`upsert()`、`remove()` 全部在锁内；read-modify-write 整段串行；`load/save` 直接调用也各自加锁（RLock 可重入）。
- `_load_unlocked`：文件不存在 → 空表；`OSError`、空文件、`JSONDecodeError`、非 dict、`items` 非 list → 抛 `InventoryDataError`，消息带「已损坏/不是合法 JSON/第几行 + 原文件未改动，请修复或恢复备份」；不写盘。
- `_save_unlocked`：同目录 `mkstemp` → UTF-8 写 → flush + `os.fsync` → `os.replace`（Windows 杀软/索引器短暂占用时 6 次短重试，仍失败才抛）；失败 finally 清临时文件，原文件保持上一版完整内容。
- server（`app/server.py:4368-4421`）：新增 `_inventory_error(err)` → `500 {"ok": false, "error": str(err), "inventory_corrupt": true}` 并 `logger.error`；`GET /api/inventory`、POST（upsert + 读回 payload 两处）、DELETE 都接住 `InventoryDataError`。源文件不动。
- `app/server.py` 顶部 import 加 `InventoryDataError`。
- 没改 pipeline；损坏时 pipeline 会在 `inventory.prompt_block()/items()` 明确抛错（不再悄悄当空表）——符合「损坏报错不清空」。

**测试**：

- `test_inventory_concurrent_upserts_are_not_lost`：40 线程各自 `LabInventory(path)`（barrier 同放）→ `upsert("试剂NN")`；monkeypatch `save` 先 sleep 5ms 放大旧窗口（新实现持锁只是慢）。断言无异常、40 条且名字齐全。
- `test_inventory_corrupt_json_raises_and_file_is_preserved`：写半截 JSON → `items()` / `upsert()` 抛 `InventoryDataError`，文件逐字节不变。
- `test_inventory_api_corrupt_reports_error_and_keeps_file`：HTTP GET→500 ok:false 且 msg 含损坏/读取失败；POST→500 且原损坏内容不变。

## 4. R896-S4-07 — 4 个 POST 非 dict JSON body → 500（已修）

- 位置：`app/server.py` 的 `api_profiles_test`（4893 起）、`api_stream_probe`（5517）、`api_stream_snapshot`（5543）、`api_stream_start`（5583）。
- 原：`body = request.get_json(silent=True) or {}` 后直接 `body.get(...)`；body 是 `[]`/`"x"`/`1` → `AttributeError` → 500。
- 改：`body = request.get_json(silent=True); if body is None: body = {}; if not isinstance(body, dict): return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400`。空 body / `{}` / 合法对象行为不变。
- 测试：4 端点 × `[1,2]`、`"x"`、`1` = 12 case 全部断言 400 + ok:false；修前多数直接 `AttributeError: 'list' object has no attribute 'get'`。

## 5. R896-S3-03 — `/api/alerts` limit 被硬截 50（已修）

- 根因：`snap = AlertDebouncer(...).snapshot()` 内部固定 `recent_alerts(50)`，server 再从 `snap["alerts"]` 切片；`limit=200` 永远最多 50。`alerts[-max(1, min(limit, 200)):]` 还把 `limit=0` 变成 1。
- 改（`app/server.py:3924-3945`）：limit 先 `int` → `limit < 0` 400；`limit = min(limit, 200)`；`debouncer = AlertDebouncer(...); snap = debouncer.snapshot()` 只拿 state/cameras，`alerts = debouncer.recent_alerts(limit) if limit > 0 else []`（直接按上限重读，不再走 snapshot 的 50）。
- 测试：临时 ALERT_STATE_DIR 写 60 行；`limit=200` → 60 条且顺序正确；`limit=10` → 最后 10 条；`limit=0` → `count=0, alerts=[]`；`limit=-1` / `limit=abc` → 400。修前 `limit=200→50`、`limit=0→1`。

## 6. 测试记录

**红灯（改代码前）**：`python -m pytest tests/test_fix_server_r896.py -q --tb=line`
→ **19 failed, 1 passed**（唯一过的是 `no_usage_stays_none`：旧行为恰好就是这样）。
**绿灯（本文件）**：`python -m pytest tests/test_fix_server_r896.py -q`
→ **20 passed in 2.35s**。

**相关回归（最终）**：17 个测试文件，共
```
tests/test_fix_server_r896.py tests/test_benchmark_streaming.py tests/test_debounce_r895.py
tests/test_lab_items.py tests/test_lab_items_bbox_fail_closed.py tests/test_lab_memory.py
tests/test_llm_r896_fixes.py tests/test_model_benchmark_r878.py tests/test_model_profiles_r888.py
tests/test_prefs_cost_r885.py tests/test_profiles_security_r896.py tests/test_profiles_wiring_r893.py
tests/test_prompt_presets_r868.py tests/test_risk_benchmark_r887.py tests/test_server_api.py
tests/test_ui_wave2_r892.py tests/test_wiring_mainpath_r884.py
```
→ **435 passed, 2 skipped in 38.76s**（pytest exit 0）；原始输出见 `reports/fusion/qa/fix_server_r896_pytest.txt`。
说明：重跑中曾见 `test_ui_wave2_r892::test_stream_templates_probe_snapshot_and_collect` 因 audit-video 正同步改 VID-01 的旧测试（HTTP 默认拒本地 mp4）暂红；其完成后（改为 127.0.0.1 临时 HTTP 假流 + 显式 `SAFETY_STREAM_ALLOWED_HOSTS`）复跑为 435 passed，无剩余失败。该文件最终由 audit-video 更新，本线未改它。

**复现/辅助脚本（均在 `D:\XHHinfo\tmp`，不进仓库）**：`debug_inv_concurrency.py`（库存并发调试）、`run_final_regress_s4.py`（本轮最终回归的 subprocess 采集脚本）。

## 7. 未覆盖 / 备注

- 本批不含、仍未修的既有 finding：S4-01（P0 任意 JSON 读取）、S4-04（job 响应绝对路径）、S4-05（snapshot 撞名）、S4-06（畸形流 URL 500）、S4-08~11；以及 S2-01 由 audit-llm 的 PT-01 处理。
- 未改 `src/llm.py`、`src/prompt_templates.py`、`ui/index.html`、`src/cost_tracker_r885.py`、`src/mainpath_wiring_r884.py`。
- 没有跑全量 pytest（只跑相关 17 文件），没有联网/调真实模型；临时项目根在 pytest tmp 与 `D:\XHHinfo\tmp` 下，未写仓库 `memory/lab_inventory.json`、`reports/cost_ledger_r885.jsonl` 等真实数据。
- 本轮新增 `_R892_COST_WRITE_LOCK` 只覆盖本 Flask app 的各 tracker；跨进程同时写同一 ledger 的互斥仍不在这次修复范围（原设计也没有）。
