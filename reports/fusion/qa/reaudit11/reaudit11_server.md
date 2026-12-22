# R11 第二遍全面复审 · SERVER（app/server.py 全文）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `15be2ab`
- 范围：`app/server.py` 全文 8057 行（按段读完，含全部路由、校验、锁/线程、预算/记账、事件/复核、报告/PDF、偏好/保留策略），并对照 `ui/index.html` 调用与 `src/events.py` / `src/pipeline.py` / `src/report_pdf_r875.py` 的接口语义。
- 方式：只读审查 + Flask test client 探针（探针全部在 `%TEMP%`，未进仓库）。未改 `src/ app/ ui/ tests/`。
- 基线：`.venv\Scripts\python.exe -X utf8 -m pytest -q`（13 个 server/events/预算相关测试文件）
  → **165 passed, 2 skipped in 36.61s**（`test_server_api.py`、`test_events.py`、`test_p2_pagination_server_r896.py`、`test_server_final2_r896.py`、`test_server_final_integrations_r896.py`、`test_p2_server4_r896.py`、`test_p2_stream_stop_server_r896.py`、`test_r2_server_fixes_duty.py`、`test_r2_server_fixes_repros.py`、`test_r2_server_fixes_retention.py`、`test_r2_server_fixes_security_budget.py`、`test_fix_ct01_budget_r896.py`、`test_fix_server_r896.py`）。
- 按要求未重报：`R9-A-06`、`R9-B-02..06`、`R6-B-02`、`R2F-01`。

## 结论

**新增 3 条：P0 0 / P1 0 / P2 2 / P3 1。**

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R11-SRV-01** | **P2** | 并发 / 数据一致性（残留事件） | `app/server.py:4522,4566,4593`；`src/pipeline.py:363`；`app/server.py:4303-4310,4447-4473`；`src/events.py:311-327,335-353` | `/api/analyze` 后处理完成前，并发 `/api/events` 的 `sync_reports` 会把 pipeline 先落盘的**原始报告**入库；PPE 豁免把 `ppe_missing` 从 `findings` 移除后，最终导入只 UPSERT、不删旧行 → 事件库永久残留一条已豁免的待复核 `ppe_missing`。探针实测：报告 findings 仅 `reagent_management`、`ppe_exempted_findings=1`，事件库仍有 `ppe_missing` confirmed。 |
| **R11-SRV-02** | **P2** | 并发 / 历史索引丢行 | `app/server.py:6814-6816`（无锁 append）；对照 `app/server.py:5496,5536` 的既有锁/清理 | 两个并发 `/api/benchmark/run` 同时完成时都 `open("a")` 写同一份 `reports/benchmark_r892/history_r893.jsonl`，Windows 下实测偶发只剩 1 行（两 job 均 done）；`/api/benchmark/history` 永久少一次评测记录。 |
| **R11-SRV-03** | **P3** | 入参校验 → 500 | `app/server.py:5153,5194` | `POST /api/promote` / `POST /api/rollback` 的 `reviewer` 传非字符串（如数字 `123`、数组）时 `(data.get("reviewer") or "").strip()` 抛 `AttributeError` → 500，而不是 400。 |

---

## R11-SRV-01 · P2 · 并发 `/api/events` 把被 PPE 豁免的原始 `ppe_missing` 永久留在事件库

**类型**：并发 / 数据一致性（假阳性待复核事件）。

**位置**

- `src/pipeline.py:363`：`self._save_report(report, output_dir)` —— pipeline 在返回前已把**未做 PPE 豁免 / coverage 标注 / analysis_failed 三态**的原始 JSON 写进 `reports/sessions/<stamp>_<sample>/<sample>_report.json`。
- `app/server.py:4297` 起才拿 `report.to_dict()` 做后处理；`app/server.py:4303` `apply_ppe_exemption_to_findings(...)` 在默认（非高危）实验下把 `ppe_missing` 从 `findings` **移出**到 `exempted_findings`（`src/ppe_exemption_policy.py`）。
- `app/server.py:4447-4452` 才用最终 payload 覆盖该 JSON；`app/server.py:4473` `event_store.import_report(payload, ...)`。
- 但 `GET /api/events`（`app/server.py:4522`）、`GET /api/events/review-queue`（`:4566`）、`GET /api/events/duty-alert-count`（`:4593`）每次都会在读取前 `event_store.sync_reports(sessions_dir)`；**不校验该报告是否仍在生成中**。
- `src/events.py:335-353` 的 `sync_reports` 按 `*_report.json` 的 mtime 增量读取；`src/events.py:234-332` 的 `import_report` 只对本次 `findings` 做 `INSERT ... ON CONFLICT(event_id) DO UPDATE`（`:311`），**从不删除上一次已入库、这一次 findings 里不存在的行**。

**触发条件（可复现）**

1. 一次正常 `POST /api/analyze`（非高危实验，`high_risk_experiment=false`）正在进行；pipeline 已把原始报告落盘但 pipeline 尚未返回 / server 尚未执行到 PPE 豁免。
2. 在这段窗口里，任意一个并发请求访问 `/api/events`（或 `/api/events/review-queue`、`/api/events/duty-alert-count`，或另一个标签页/脚本轮询事件）。
3. `sync_reports` 读入原始报告，把 `ppe_missing` 作为事件入库；随后 server 后处理把它移出 `findings` 并写最终 JSON、再次 `import_report`。
4. 最终 JSON 中没有 `ppe_missing`，但事件表里之前的 `ppe_missing` 行仍在（本轮 `findings` 不含它，UPSERT 永远碰不到这行）。

窗口不只是“pipeline 写文件那一瞬”：真实 pipeline 在 `analyze()` 末尾才写报告，随后 server 还要做 wire/PPE/coverage/ledger 等后处理（`4303-4446`），之后才重写 JSON，窗口是整段后处理时间。

**实测（`%TEMP%\r11_ppe_sync_race_probe.py`，端到端走 `/api/analyze` + 真实 `EventStore`）**

用 `_DummyPool` 在 `analyze()` 中按 pipeline 的行为先写一份含 `[reagent_management, ppe_missing]` 的原始 `*_report.json`，用事件 `raw_written` 卡住后让另一线程请求 `/api/events`：

```
events GET during window: 200 count 2
raw event risk_types: ['reagent_management', 'ppe_missing']
analyze status 200 final findings: ['reagent_management'] exempted: 1
events AFTER final import: 2 [('reagent_management', 'confirmed'), ('ppe_missing', 'confirmed')]
STALE_PPE_PRESENT True
ALL EVENTS [('reagent_management', 'raceptest', 'confirmed', ...), ('ppe_missing', 'raceptest', 'confirmed', ...)]
disk report findings: ['reagent_management'] exempted 1
```

即：**磁盘最终报告已豁免 1 条 PPE，API 响应 `findings` 没有它，但 `/api/events` 仍有 `ppe_missing confirmed`**。该行没有 `reviewer/reviewed_at`，因此之后会一直出现在待复核队列/值班告警计数里；多次 `/api/events` 也不会自愈（原始报告 mtime 变新后只是再 UPSERT 一遍现存 findings）。

**影响**：默认 PPE 策略“非高危实验豁免 ppe_missing、不进入人工复核”的结论与事件/复核/值班队列矛盾；每条残留行会长期挂在待复核里。只影响并发读取事件的场景（单标签页串行一般不会中），但任何后台轮询/第二个客户端都会触发，且无提示、不自动修复。**不是**已记录的 R2-S3-02（camera_id 校验后移）、R9-C-04/05（report_id/sample_id 兜底）；那条已修，本条的根因是“pipeline 先落盘 + 并发 sync + import 只增不删”。

**建议**

- 最小修：把 `/api/analyze` 的 PPE/coverage/analysis_failed 后处理下沉到 pipeline 的 `_save_report` 之前，使 pipeline 首次落盘即最终版本；或
- `sync_reports` 跳过当前正在分析的 session（用与 retention 同样的 active 集合/生成中的标记），并在 server 最终 `import_report` 完成后清除标记；或
- `import_report` 对该 `report_id` 做“全量替换”：不是当前 findings 的旧事件若无人工复核则删除/置 superseded（要保留已复核行的保护逻辑）。
- 回归：按上面探针挂住 pipeline，并发 GET `/api/events`，断言最终报告 `ppe_exempted_findings=1` 时事件库没有 `ppe_missing`。

---

## R11-SRV-02 · P2 · 并发 benchmark 任务同时收尾时 `history_r893.jsonl` 丢行（Windows）

**位置**：`app/server.py:6814-6816`

```python
with (out_dir / "history_r893.jsonl").open("a", encoding="utf-8", newline="\n") as fh:
    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
```

同一个 `create_app` 内已有 `_R892_COST_WRITE_LOCK`（`app/server.py:5496`）专门用于“多个独立 tracker 追加同一成本 ledger 会丢行”（注释写明 Windows 实测），`_r892_prune`（`:5536`）也用 `_R892_LOCK`；但 **benchmark history 的 append 既没拿 `_R892_LOCK` 也没拿 `_R892_COST_WRITE_LOCK`**。`POST /api/benchmark/run`（`:6623` 起）没有“已有任务在跑就拒绝”的闸门：每次请求新建 `job_id`、新起线程，两个并发 POST 都是合法调用，各自跑完后都写同一个 `history_r893.jsonl`。

**触发条件**：两个 `POST /api/benchmark/run` 同时运行并近乎同时完成（正常使用：两个标签页各点一次评测；或脚本并发调用）。两者 `status` 都是 `done`、结果 JSON 都写出，但共享 history 的两条 `open("a").write` 在 Windows 上会互相覆盖/丢行。

**实测 A（路由级，`%TEMP%\r11bench_history_probe.py`）**

在临时项目里用 `test_fix_ct01_budget_r896._project` 建项目，`create_app`，把 `server._import_src_r892("model_benchmark_r878").run_model_benchmark` 换成一个 `threading.Barrier(2)` 同步后立即返回合法结果的 stub（仅让两个 runner 同时“跑完”；不替换任何 server 代码）。每轮并发发两个 `mock=True` 的 `/api/benchmark/run`（`bbox56`,`n=1`,`workers=1`），轮询两个 job 至终态后数 `reports/benchmark_r892/history_r893.jsonl` 的行数：

```
round 3 statuses ['done', 'done'] lines 1 json_ok True
round 5 statuses ['done', 'done'] lines 1 json_ok True
round 6 statuses ['done', 'done'] lines 1 json_ok True
round 7 statuses ['done', 'done'] lines 1 json_ok True
round 9 statuses ['done', 'done'] lines 1 json_ok True
round 12 statuses ['done', 'done'] lines 1 json_ok True
round 13 statuses ['done', 'done'] lines 1 json_ok True
LOST_ROUNDS 7 of 14
```

每一轮都应有 2 行、14/14 均应 2 行；实际 **7/14 轮只剩 1 行**（两 job 都 done，无错误）。

**实测 B（确认是本机 append 语义）**：纯 `threading` 8 线程各自 `open(p,"a",encoding="utf-8",newline="\n").write(json+"\n")`，每轮 8×20 轮；`pad=0` 时写 160 行只读到 155 行，`pad=200` 读到 156 行，`pad=800` 读到 153 行（`%TEMP%\r11_append_small.py`）。与此前成本 ledger 修复前的现象一致。

**影响**：并发评测成功后 `/api/benchmark/history`（`app/server.py:6843` 起）永久缺行，评测历史/审计索引不完整；结果 JSON 与内存 job 不会提示。无并发时不受影响。

**建议**：让 history append 也走一个进程内锁（可复用 `_R892_COST_WRITE_LOCK`，或为 history 单独加 `with _R892_LOCK`/`_R892_HISTORY_LOCK`），锁内完成 open/write/close；`/api/benchmark/history` 读取也可拿同一锁。若要支持跨进程，用追加文件锁/单 writer 队列。测试：Barrier 化两个 mock job，断言完成后 history 行数 == 2 且 `total==2`。

---

## R11-SRV-03 · P3 · `/api/promote` / `/api/rollback` 的 `reviewer` 非字符串 → 未捕获 `AttributeError` → 500

**位置**：`app/server.py:5153`（promote）、`:5194`（rollback）

```python
reviewer = (data.get("reviewer") or "").strip()
```

只在顶层做了 `data = request.get_json(silent=True) or {}`，没有校验 `data` 是对象，更没有校验 `reviewer` 是字符串。`reviewer` 为数字/数组/对象/`true` 时 `.strip()` 抛 `AttributeError`；这两个路由的 `except` 只接 `FileNotFoundError/ValueError`（`:5179-5182`,`:5221-5224`），异常逃到通用 500 处理器。

**复现（Flask test client，临时项目；`%TEMP%\r11fuzz_types.py`）**

```
POST /api/promote  {"version":"v1.0","reviewer":123} -> 500 服务器处理失败，请查看服务端日志
POST /api/rollback {"version":"v0.1","reviewer":123} -> 500 服务器处理失败，请查看服务端日志
```

（同批探针的 `/api/preferences`、`/api/inventory` 等异常字段均正确回落 400；只有这两个是 500。`reviewer` 传 `[1]`/`{}` 也一样。）

**影响**：仅 API/表单被异常客户端传错类型时把 4xx 变成 5xx，UI 正常输入是 string 不会触发；不影响鉴权/闸门（错误在业务校验前发生，未发生任何晋升/回滚）。属于输入校验的小缺陷。

**建议**：把 `reviewer` 统一成 `reviewer = data.get("reviewer") if isinstance(data.get("reviewer"), str) else ""` 后 `.strip()`（或先 `if not isinstance(data, dict): return 400`，再显式类型检查并返回 400）；顺带覆盖 `approved_by` 别名（如路由契约需要）。补两个 400 用例：`reviewer=123`、`reviewer=["x"]`。

---

## 复核范围与未报项

- 逐段读完 `app/server.py`（含 205-787 的静态 AI_OVERVIEW/MODEL_ACCURACY/FUSION 常量、Fusion 锁/备份/回滚、settings 加密与 base_url 迁移、profiles、gateway 预览、analyze 上传/预算/后处理、events/alerts/incidents/ledger、yolo 纠错、feedback/promote/rollback、inventory、report/compare/latest、preferences、benchmark、video/stream、analysis records/PDF、retention）。
- 已核对但本次**不单独计数**（避免与既有记录重复）：R9-A-06、R9-B-02..06、R6-B-02、R2F-01；R10-B-01/02（total-only 计价与 benchmark 预算）已在当前代码修复；`/api/feedback`、`/api/promote`、`/api/rollback` 的“非对象 JSON body → AttributeError”在 `reaudit2_audit-server-3.md` 已作为观察记录（本轮只在 R11-SRV-03 报新的 reviewer 非字符串触发，不重复报 body 数组）。
- 已知边界未重报：视频/监控流/反馈调优等独立模型入口不在 CT-01 每执行预算门范围内（`FIX_CT01_r896.md` / `FIX_CT01_FINAL_r896.md` 已声明）；报告/响应中的本机绝对路径（`PRIVACY_AUDIT_r860.md` P2-1 已记）；`/api/events` 并发 sync 自愈前已有 `_pi` 的观察（本轮 R11-SRV-01 是新的可见残留结果，不是“队列计数短时多一行”）；R10-A-02 的 `_QueueSnapshot` 语义已由 core 复审另报。
- 探针（均 `%TEMP%`，未入仓）：
  - `r11_ppe_sync_race_probe.py`（R11-SRV-01）
  - `r11bench_history_probe.py`（R11-SRV-02 路由级）
  - `r11_append_small.py`（R11-SRV-02 append 语义）
  - `r11fuzz_types.py`（R11-SRV-03）
  - `r11fuzz_json.py`、`r11_twin_concurrency_probe.py`（未形成新条目的探索）
