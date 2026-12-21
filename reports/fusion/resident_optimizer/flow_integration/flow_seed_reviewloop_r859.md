# r859 flow-integration：把 MainpathOrchestrator snapshot 播种进 mainline `reports/review_ledger`（G4 双轨合一）

- 生成：2026-12-21T12:07:39+08:00；**not acceptance**；总耗时 **529.9 ms**（读既有 VLM union-B + bbox 产物；无模型/网络调用，不是 FPS）
- 断点（r841 §5.1 G4）：mainline `HumanReviewLoop` 只有在 `reports/review_ledger` 里已有该帧 queue 项时，才会把复核 verdict 同步进 shadow 队列；生产 server 从不把 r788 `MainpathOrchestrator.snapshot()` 播种进去 → 复核后 `shadow_queue.skipped=queue_id_not_in_review_ledger_store`。
- 本轮最小补丁（只在本目录，1 步可执行）：`store = ShadowEvidenceStore(root/'reports'/'review_ledger', event_db=root/'reports'/'events.sqlite3')` → `store.append_run(orchestrator.snapshot())`（幂等，第二次 added=0）。以下 A/B 在同一份 11 帧 snapshot 上验证。

## 1. A/B 对照（各 9 张真实图 / 11 帧，同 r827 选取）

- 输入：VLM union 变体 B + r806-joined bbox 证据；路由 `{"auto_candidate": 5, "human_review_required": 4, "no_candidate": 2}`；snapshot ledger **11** 条、queue **4** 条；快照内防抖触发 `ALERT-0001`。导出的 5 条 finding（4 条 `mpq-*` + 1 条告警）进临时 EventStore。

| 项 | A 未播种（noseed） | B 播种（seeded） |
|---|---|---|
| seed append_run | 未执行 | ledger added=11 / queue added=4；第二次 added=0/0（幂等）；verify=True |
| 复核前 shadow 队列项 `mpq-0001` 状态 | None | pending |
| POST `/api/events/<id>/review` confirm（HTTP / event） | 200 / confirmed | 200 / confirmed |
| API 响应 `shadow_queue` | `{"ok": true, "queue_id": "mpq-0001", "skipped": "queue_id_not_in_review_ledger_store"}` | `{"after_status": "closed", "before_status": "pending", "error": "", "ok": true, "queue_id": "mpq-0001"}` |
| shadow 队列项状态（confirm 后） | None | **closed** |
| `verify_evidence()`（confirm 后） | ok=True，n=1，review_mirrors=1 | ok=True，n=12，review_mirrors=1 |
| POST `/review/undo`（HTTP / event） | 200 / uncertain | 200 / uncertain |
| undo 响应 `shadow_queue` | `{"ok": true, "queue_id": "mpq-0001", "skipped": "review_did_not_close_shadow_queue"}` | `{"error": "", "ok": true, "queue_id": "mpq-0001", "restored_status": "pending"}` |
| shadow 队列项状态（undo 后） | None | **pending** |
| `verify_evidence()`（undo 后） | ok=True，n=2 | ok=True，n=13 |
| review-queue API count（首→confirm→undo） | 5←4←5 | 5←4←5 |
| 断言 checks | True（10/10） | True（16/16） |

## 2. 判读

- **A（未播种）复现断点**：`shadow_queue.skipped=queue_id_not_in_review_ledger_store`；EventStore 事件已 confirmed，但 shadow 队列项（不存在/未变）没有 closed → 双轨脱节在 mainline r841 下依然存在。
- **B（播种后）修通**：confirm → `shadow_queue.ok=true, before_status=pending, after_status=closed`，shadow 队列项状态 closed；undo → `restored_status=pending`，shadow 队列项回 pending；`verify_evidence()` 在 confirm/undo 后均 ok（含 review mirror 绑定）。
- 播种对同一 snapshot 幂等：第二次 `append_run` ledger added=0 / queue added=0（不重复落盘）。
- 确定性（复跑逐条比对）：种下的 11 条 snapshot ledger record_hash 逐条不变；复核后 2 条 `review_action_mirror_r841` 因含 uuid `review_id`/`reviewed_at` 时间戳而变化（链仍 verify ok，非字节可重放）。

## 3. 边界 / 还没接的

- not acceptance; no accuracy/FPS; no model or network call in this script
- synthetic reviewer r859-smoke-reviewer on throwaway roots (Flask test_client); NOT real human review
- 9 real images / 11 frames with commons_177 repeated on one synthetic track: debounce wiring only, not video
- seed is a post-hoc script in flow_integration/ — mainline server still does not call append_run automatically
- the confirm/undo were performed on the temp root only; live reports/review_ledger and events.sqlite3 untouched
- 仍需主线：在 race-free 的正式 run 提交处调用 seed（`ShadowEvidenceStore(reports/review_ledger, event_db=events.sqlite3).append_run(snapshot)`），或由 orchestrator 持久化层自动写同一 store；本轮只做只读集成验证，未改主线。

## 4. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\\.venv\\Scripts\\python.exe reports\\fusion\\resident_optimizer\\flow_integration\\flow_seed_reviewloop_r859.py
```

产物：`flow_seed_reviewloop_r859.json`（同源机器可读）、`flow_seed_reviewloop_r859_findings.json`、`gui_root_r859_noseed/`、`gui_root_r859_seeded/`。
