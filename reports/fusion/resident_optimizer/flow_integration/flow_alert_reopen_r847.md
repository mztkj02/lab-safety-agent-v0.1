# r847 flow-integration：复核撤销 → 告警 reopen（undo 级联把告警退回 pending_ack，提醒重新生效）

- 生成：2026-12-21T10:08:04+08:00；**not acceptance**；总耗时 **621.73 ms**（读既有 VLM union-B + bbox 产物；无模型/网络调用，不是 FPS）
- 断点（r838 §limits + r841 §5.2）：r838 的 `sync_review_to_alert` 只管向前（confirm→ack、reject→ack+resolve）。r841 已让 **undo** 级联撤 case / 撤草案 / 回卷 shadow 队列并写 undo 镜像，**但告警仍停在 acknowledged/resolved，tick 永远不会再提醒**（`AlertEscalationManager` 没有 un-ack/reopen API）。
- 本轮最小补丁（只在本目录）：`ReopenableAlertManager(AlertEscalationManager).reopen(alert_id, by, note, now_s)` 把 `acknowledged/resolved → pending_ack`：清 ack/resolve/escalation 字段、`reopened_at=now_s`、`created_at=now_s`（SLA 时钟从 reopen 重启）、`reminders=0`、保留 `first_created_at`、`reopen_count+=1`，并 `_audit_append('manual_reopened', from_status→pending_ack)`。`sync_review_to_alert_with_reopen(...)` 增加：无有效复核结论（undo）且 manager 处于 ack/resolved → reopen（by=撤销人）；`change-types` 也按 confirm 计 → acknowledge；幂等。

## 1. 两个场景（各 9 张真实图 / 11 帧，同 r827 选取）

| 场景 | 首裁 → sync 后 | tick@200 | undo 后 manager（未同步） | undo → sync | tick@300 | 再 confirm → sync | tick@400 | 终态 | audit |
|---|---|---|---|---|---|---|---|---|---|
| confirm | reminded → **acknowledged** | 无事件 | **acknowledged** | **pending_ack** | reminder | **acknowledged** | 无事件 | acknowledged | 7 条 verify=True |
| reject | reminded → **resolved** | 无事件 | **resolved** | **pending_ack** | reminder | **acknowledged** | 无事件 | acknowledged | 8 条 verify=True |

- 两个场景均为 9 图/11 帧、路由 auto 5 / human 4 / no 2（与 r827 相同输入），防抖第 2 帧触发 `ALERT-0001`；tick@31s 先发 1 次 reminder（`reminded`）。
- 复核走**真实 Flask API**（临时 root，`r847-smoke-reviewer` 合成复核人）：首裁前队列 5 → 首裁后 4 → undo 后回 5（r841 级联也撤了 case/草案，见各场景 `undo_cascade_keys`）。

## 2. 每场景明细

### confirm
- 首裁 `confirm`：GUI 复核后 manager 仍 `reminded`、audit n=3（修前不同步仍在）；sync#1 @131s → `acknowledged`，calls=`acknowledge`；sync#1b changed=False。
- tick@200s：`[]`（ack 后不催办）。
- undo HTTP 200 ok=True；undo 后 manager 仍 `acknowledged`（**断点复现**：撤回复核但告警不回头）、audit n=4。
- sync#2 @220s（undo 后）：call=reopen → `pending_ack`；result={'ok': True, 'alert_id': 'ALERT-0001', 'status': 'pending_ack', 'from_status': 'acknowledged', 'reopen_count': 1, 'error': None}；sync#2b changed=False。
- tick@300s（reopen 后）：事件=['reminder'] → status=reminded（提醒重新生效）；随后重新 confirm → sync#3 @320s → `acknowledged`；tick@400s 事件=[]。
- 终态 alert：status=acknowledged，acknowledged_by=r847-smoke-reviewer，reopen_count=1，created_at=220.0（reopen 时钟重启），first_created_at=1.0。
- audit：n=7，verify=True，kinds=`{"alert_created": 1, "dedup_seen": 1, "notification_sent": 2, "manual_acknowledged": 2, "manual_reopened": 1}`，head=`6b4dbc99daece2ad…`；mock 通知 kinds=['reminder', 'reminder']（未发真实消息）。
- 账本镜像：7 条（含 manual_reopened）→ 扩展 ledger 18 条 verify=True；ShadowEvidenceStore `reports/fusion/resident_optimizer/flow_integration/ledger_store_r847_confirm`：append_run ok=True、镜像 7 条、verify_ledger=True、verify_audit=True、重载 18 条 head一致=True。
- 断言 checks：True（20 项）；场景耗时 328.77 ms。

### reject
- 首裁 `reject`：GUI 复核后 manager 仍 `reminded`、audit n=3（修前不同步仍在）；sync#1 @131s → `resolved`，calls=`[{'call': 'acknowledge', 'ok': True, 'error': None}, {'call': 'resolve', 'ok': True, 'error': None}]`；sync#1b changed=False。
- tick@200s：`[]`（ack 后不催办）。
- undo HTTP 200 ok=True；undo 后 manager 仍 `resolved`（**断点复现**：撤回复核但告警不回头）、audit n=5。
- sync#2 @220s（undo 后）：call=reopen → `pending_ack`；result={'ok': True, 'alert_id': 'ALERT-0001', 'status': 'pending_ack', 'from_status': 'resolved', 'reopen_count': 1, 'error': None}；sync#2b changed=False。
- tick@300s（reopen 后）：事件=['reminder'] → status=reminded（提醒重新生效）；随后重新 confirm → sync#3 @320s → `acknowledged`；tick@400s 事件=[]。
- 终态 alert：status=acknowledged，acknowledged_by=r847-smoke-reviewer，reopen_count=1，created_at=220.0（reopen 时钟重启），first_created_at=1.0。
- audit：n=8，verify=True，kinds=`{"alert_created": 1, "dedup_seen": 1, "notification_sent": 2, "manual_acknowledged": 2, "manual_resolved": 1, "manual_reopened": 1}`，head=`dcf1486581482360…`；mock 通知 kinds=['reminder', 'reminder']（未发真实消息）。
- 账本镜像：8 条（含 manual_reopened）→ 扩展 ledger 19 条 verify=True；ShadowEvidenceStore `reports/fusion/resident_optimizer/flow_integration/ledger_store_r847_reject`：append_run ok=True、镜像 8 条、verify_ledger=True、verify_audit=True、重载 19 条 head一致=True。
- 断言 checks：True（20 项）；场景耗时 211.03 ms。

## 3. 边界 / 还没接的

- not acceptance; no accuracy/FPS; no model or network call in this script (stored VLM outputs)
- reviewer r847-smoke-reviewer synthetic; Flask test_client on throwaway roots (configs/rules/memory/versions/dataset copies)
- commons_177 repeated 3x on one synthetic track = debounce wiring evidence, NOT a video sequence
- RecordingNotifier mock only; notifications_sent counts mock reminder/escalation messages
- reopen semantics prototype: SLA clock restarts at reopen (created_at=now_s, reminders=0); first_created_at kept
- reopen is implemented by subclassing AlertEscalationManager in this directory - src/alert_escalation.py untouched; not wired into server routes
- alert finding exported to EventStore before r841-style self-evolution: it is still an uncertain finding, not confirmed
- 仍需主线：把 `ReopenableAlertManager.reopen` 与 sync 挂进 server 的复核/undo 路由（或并入 r838 建议的 `mainpath_review_bridge`）；本轮仅按现有 mainline API 做只读集成验证，源码未改。

## 4. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\\.venv\\Scripts\\python.exe reports\\fusion\\resident_optimizer\\flow_integration\\flow_alert_reopen_r847.py
```

产物：`flow_alert_reopen_r847.json`（同源机器可读）、`flow_alert_reopen_r847_findings.json`、`gui_root_r847_confirm/`、`gui_root_r847_reject/`、`ledger_store_r847_confirm/`、`ledger_store_r847_reject/`。
