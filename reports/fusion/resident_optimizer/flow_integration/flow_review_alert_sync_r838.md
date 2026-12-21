# r838 flow-integration：复核回写 → 告警生命周期同步（GUI confirm/reject → ack/resolve）

- 生成：2026-12-21T08:07:32+08:00；**not acceptance**；总耗时 **521.9 ms**（读既有 VLM 并集 + bbox 产物；无模型调用，不是 FPS）
- 断点：r827 的告警生命周期由脚本直接驱动，而导出到 EventStore/GUI 的告警 finding 是另一套状态机——**复核员在 GUI 里确认/驳回后，`AlertEscalationManager` 不知道**，告警仍 `reminded`，`tick()` 继续催办/升级。
- 本轮最小补丁：`sync_review_to_alert(manager, event_store, review_loop, now_s)`，读 EventStore 中带 `mainpath.alert_id` 的 finding 的**有效（未撤销）**复核动作，确定映射：`confirm → acknowledge(by=reviewer)`；`reject → acknowledge+resolve(by=reviewer)`；无有效动作/已撤销 → no-op；幂等。只写自己目录，未改 mainline。

## 1. 两个场景（各 9 张真实图 / 11 帧，同 r827 选取）

| 场景 | GUI 动作 | GUI 后 manager 状态（未同步） | 未同步 tick@125s | sync 后状态 | 再 tick@200/500 | 二次 sync | audit 总数 | audit verify | 扩展 ledger |
|---|---|---|---|---|---|---|---|---|---|
| confirm | POST confirm → HTTP 200, event=confirmed | **reminded** | reminder,escalation | **acknowledged** | 无事件 | changed=False | 7 | True | 18条 verify=True |
| reject | POST reject → HTTP 200, event=rejected | **reminded** | reminder,escalation | **resolved** | 无事件 | changed=False | 8 | True | 19条 verify=True |

- 复现了断点：GUI confirm/reject 后 manager 仍是 `reminded`（`gui_vs_manager_in_sync_before_sync=False`），tick@125s 仍发出 reminder/escalation。
- 同步后：confirm → `acknowledged`（acknowledged_by=`r838-smoke-reviewer`）；reject → `resolved`（resolved_by 同）。再 tick@200s、500s 均 **0 事件**。第二次 sync `changed=False`，audit 未增长（幂等）。

## 2. 每场景明细

### confirm
- 帧路由：`{"auto_candidate": 5, "human_review_required": 4, "no_candidate": 2}`；ALERT-0001 由防抖第 2 帧触发；初始 status=pending_ack，audit n=2。
- tick@31s：ok=True，事件=['reminder'] → status=reminded。
- GUI（Flask test_client，临时 root）：GET review-queue count=5 → POST `confirm` HTTP 200 ok=True event_status=confirmed → queue count=4；detail review_actions=1。
- 未同步 tick@125s：ok=True，事件=['reminder', 'escalation'] → status=escalated。
- sync #1 @131s：effective_action=confirm reviewer=r838-smoke-reviewer before=escalated → changed=True calls=['acknowledge'] → after=acknowledged；audit n 7。
- sync #2 @132s：changed=False；audit 未变=True。
- 终态 alert：status=acknowledged，acknowledged_by=r838-smoke-reviewer，resolved_by=None，reminders=2。
- 告警 audit：n=7，verify=True，kinds=`{"alert_created": 1, "dedup_seen": 1, "notification_sent": 3, "alert_escalated": 1, "manual_acknowledged": 1}`；mock 通知 sent=3 kinds=['reminder', 'reminder', 'escalation']（未发真实消息）。
- 账本镜像：7 条（kinds=['alert_created', 'dedup_seen', 'notification_sent', 'notification_sent', 'alert_escalated', 'notification_sent', 'manual_acknowledged']）→ 扩展 ledger 18 条（首条镜像 index=11），verify=True；ShadowEvidenceStore `reports/fusion/resident_optimizer/flow_integration/ledger_store_r838_confirm` append_run ok=True，镜像追加 7 条全 ok=True，重载 18 条 head一致=True，verify_ledger=True，verify_audit=True。
- 场景耗时 276.26 ms。

### reject
- 帧路由：`{"auto_candidate": 5, "human_review_required": 4, "no_candidate": 2}`；ALERT-0001 由防抖第 2 帧触发；初始 status=pending_ack，audit n=2。
- tick@31s：ok=True，事件=['reminder'] → status=reminded。
- GUI（Flask test_client，临时 root）：GET review-queue count=5 → POST `reject` HTTP 200 ok=True event_status=rejected → queue count=4；detail review_actions=1。
- 未同步 tick@125s：ok=True，事件=['reminder', 'escalation'] → status=escalated。
- sync #1 @131s：effective_action=reject reviewer=r838-smoke-reviewer before=escalated → changed=True calls=[{'call': 'acknowledge', 'ok': True, 'error': None}, {'call': 'resolve', 'ok': True, 'error': None}] → after=resolved；audit n 8。
- sync #2 @132s：changed=False；audit 未变=True。
- 终态 alert：status=resolved，acknowledged_by=r838-smoke-reviewer，resolved_by=r838-smoke-reviewer，reminders=2。
- 告警 audit：n=8，verify=True，kinds=`{"alert_created": 1, "dedup_seen": 1, "notification_sent": 3, "alert_escalated": 1, "manual_acknowledged": 1, "manual_resolved": 1}`；mock 通知 sent=3 kinds=['reminder', 'reminder', 'escalation']（未发真实消息）。
- 账本镜像：8 条（kinds=['alert_created', 'dedup_seen', 'notification_sent', 'notification_sent', 'alert_escalated', 'notification_sent', 'manual_acknowledged', 'manual_resolved']）→ 扩展 ledger 19 条（首条镜像 index=11），verify=True；ShadowEvidenceStore `reports/fusion/resident_optimizer/flow_integration/ledger_store_r838_reject` append_run ok=True，镜像追加 8 条全 ok=True，重载 19 条 head一致=True，verify_ledger=True，verify_audit=True。
- 场景耗时 159.0 ms。

## 3. 边界 / 还没接的

- not acceptance; no accuracy/FPS; stored VLM outputs, no new API/vision calls
- reviewer r838-smoke-reviewer is synthetic (Flask test_client on throwaway roots); NOT a real human review
- commons_177 repeated 3 frames on one synthetic track = debounce wiring evidence, NOT video
- RecordingNotifier mock only; no real notification sent
- undo of a GUI review is deliberately a no-op in this prototype (manager has no un-ack API); a revoked review leaves the manager state as ack/resolved -> reopen path still missing
- sync maps only non-undone confirm/reject; note/change-types are ignored
- live server/DB untouched; mainline src/app unchanged; sync is a post-hoc bridge, not embedded in server routes

## 4. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\\.venv\\Scripts\\python.exe reports\\fusion\\resident_optimizer\\flow_integration\\flow_review_alert_sync_r838.py
```

产物：`flow_review_alert_sync_r838.json`（本报告同源机器可读）、`flow_review_alert_sync_r838_findings.json`（confirm 场景导出的 5 条 finding）、`gui_root_r838_confirm/`、`gui_root_r838_reject/`、`ledger_store_r838_confirm/`、`ledger_store_r838_reject/`。
