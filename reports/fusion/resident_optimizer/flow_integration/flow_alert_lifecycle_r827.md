# r827 flow-integration：告警生命周期接通小跑（防抖→tick 提醒/升级→ack/resolve→账本外键→临时 GUI）

- 生成：2026-12-21T07:25:18+08:00；**not acceptance**；总耗时 **409.64 ms**（读既有 VLM v3.1/v3.2 并集产物 + bbox 产物，不含任何模型推理，不是 FPS）
- 断点（r806 审计 P1-4）：`AlertEscalationManager` 只在内存、`tick()` 全仓无调用、触发帧 ledger 记录里没有 alert_id、ShadowEvidenceStore 不落告警、防抖告警候选在 EventStore/HumanReviewLoop/GUI 不可见。
- 本轮只写自己目录（`flow_integration/`）并刷新 `../FLOW_STATUS.md`；未改 mainline 源码、未 commit、未碰活服务/活库。

## 1. 本轮一条道（11 帧 / 9 张真实图）

- 输入：r824 `v3.1∪v3.2` 并集（status 按原预测回填 = r824 变体 B）→ 9 张（3 auto / 4 partial / 2 no），全部 join r806 的 bbox 产物 + 几何 + VLM 原文 + 源文件 sha256。
- 帧：`commons_177` 同一合成 track 连跑 3 帧（ts 0,1,2），其余 8 张各自独立 track（ts 3..10）；`debounce_frames=2`。
- 路由：`{"auto_candidate": 5, "human_review_required": 4, "no_candidate": 2}`；防抖：streak=1→2→3，**第 2 帧（index 1）触发 ALERT-0001**，第 3 帧去重 seen_count=2；其余 auto 单帧各自 streak=1 不触发。
- **注意**：同图 3 帧是防抖/告警接线的合成探针（不是真实视频）；本轮没有新模型调用，没有新的精度数字。

## 2. 告警生命周期（合成时钟，RecordingNotifier mock）

| 时刻 | 调用 | 结果 |
|---|---|---|
| now_s=31.0 | tick | ok=True；reminder |
| now_s=125.0 | tick | ok=True；reminder, escalation |
| now_s=126.0 | tick | ok=True；（无事件） |
| now_s=131.0 | acknowledge | ok=True；status=acknowledged |
| now_s=132.0 | resolve | ok=True；status=resolved |
| now_s=200.0 | tick | ok=True；（无事件） |
| now_s=500.0 | tick | ok=True；（无事件） |

- 终态 `ALERT-0001`：status **resolved**；reminders=2；seen_count=2；ack_by=r827-smoke-reviewer；resolved_by=r827-smoke-reviewer。
- 告警审计链共 8 条、`verify_audit ok=True`；kind 计数：`{"alert_created": 1, "dedup_seen": 1, "notification_sent": 3, "alert_escalated": 1, "manual_acknowledged": 1, "manual_resolved": 1}`。
- mock 通知尝试 3 次、`sent` 3 条（kinds=['reminder', 'reminder', 'escalation']，全部 mock_only/confirmed=false）；**未发真实微信/网络**。

## 3. 账本外键 + 持久化（本轮最小补丁）

- 修前事实：触发帧 ledger record 的 alert_candidate **不含 alert_id** → `False`（orchestrator 先 append ledger 再 ingest_frame，mainline 未改）。
- 补丁做法：不修改已提交帧记录；把 `AlertEscalationManager.audit` 的每条事件镜像追加进 **扩展 EvidenceLedger**（同 `sha256(prev+canonical(record))` 链）。扩展后 ledger **19** 条（帧 11 条 + 镜像 8 条），首条镜像 index=11，`record_type=alert_lifecycle_mirror_r827`，带 alert_id + audit_record_hash。
- `extended.verify().ok` = **True**；`mirror_audit_hashes_exactly_cover_alert_audit` = **True**；`alert.source_record_hash == 触发帧 record_hash` = **True**；扩展 head `08a40c14786fa0cc870f561c…`。
- 持久化（ShadowEvidenceStore，`reports/fusion/resident_optimizer/flow_integration/ledger_store_r827`，全新目录）：append_run ok=True，mirror 追加 8 条全 ok=True；重载 ledger 19 条、head 一致=True；`verify_ledger`=True、`verify_audit`=True；队列重载 4 条。

## 4. 回滚探针（告警状态也回头）

- 重放 11 帧 → `rollback_to(0)`（kept=1, removed=10）→ alerts=0, audit.n=0；重放 frames[1:] 后 11 个 record_hash 逐项一致=True，**告警 audit head 也一致=True**，final verify=True。

## 5. 导出到临时 EventStore → HumanReviewLoop → GUI API

- `5` findings（4 条人审队列项 + 1 条告警候选）→ `list_pending` **5** 条；其中告警候选 pending=True。
- Flask test_client（临时 root `reports/fusion/resident_optimizer/flow_integration/gui_root_r827`）：GET `/api/events/review-queue` → HTTP 200、**count=5**、alert_visible=True、event_id=evt_8a2b4c4ea1cf5c44873a1134；`/api/events?review_queue=true` queue_count=5。
- 合成复核烟测（**非真实人审**）：对导出告警 finding confirm → HTTP 200、status=confirmed、queue→4；undo → HTTP 200、status=uncertain、queue→5；closed=True。

## 6. 逐帧路由

| i | frame_id | sample | route | streak | triggered | queue | record_hash |
|---|---|---|---|---:|---|---|---|
| 0 | r827-commons_177-f0 | commons_177 | auto_candidate | 1 | False | — | `0860880eb855e2e7` |
| 1 | r827-commons_177-f1 | commons_177 | auto_candidate | 2 | True | — | `b7c347ae74802337` |
| 2 | r827-commons_177-f2 | commons_177 | auto_candidate | 3 | False | — | `fc817115ecdb47d5` |
| 3 | labshield_055_head | labshield_055_head | auto_candidate | 1 | False | — | `6ae52ee584fcdc13` |
| 4 | risk_022 | risk_022 | auto_candidate | 1 | False | — | `e0596e5df6e81d03` |
| 5 | commons_317 | commons_317 | human_review_required | 0 | False | mpq-0001 | `878a2097a639f36f` |
| 6 | risk_044 | risk_044 | human_review_required | 0 | False | mpq-0002 | `ddfbbd96b60400b0` |
| 7 | extheat_013 | extheat_013 | human_review_required | 0 | False | mpq-0003 | `c479ff77a5ed5b10` |
| 8 | commons_311 | commons_311 | human_review_required | 0 | False | mpq-0004 | `b5850ee861352c98` |
| 9 | risk_052 | risk_052 | no_candidate | 0 | False | — | `6766d68523a29915` |
| 10 | commons_072 | commons_072 | no_candidate | 0 | False | — | `a2d0d738d038d9d1` |

## 7. 耗时（ms，实测 wall clock；不含模型推理）

- load_inputs: 29.93
- build_bundles_9: 20.83
- orchestrator_11_frames: 6.6
- alert_lifecycle_ticks_ack_resolve: 3.35
- extend_ledger_mirror: 2.58
- persist_shadow_store_with_mirror: 75.09
- rollback_alert_state_probe: 20.16
- export_eventstore_reviewloop: 76.82
- gui_api_test_client: 153.39
- **total**: 409.64

## 8. 边界 / 还没接的

- not acceptance; no accuracy/FPS claim; stored VLM outputs, no new API/vision calls
- r785 holdout used for diagnosis only; union-B status is a retrospective variant; gold is context only
- commons_177 repeated 3x on one synthetic track is debounce wiring evidence, NOT a real video sequence
- tick/ack/resolve times are a synthetic replay clock; ack/resolve done by script, NOT a real human review
- RecordingNotifier is a mock, notifications_sent counts mock messages only; no WeChat/network sent
- GUI verified via Flask test_client on a THROWAWAY root (gui_root_r827); live server/DB untouched
- extended ledger mirrors AlertEscalationManager.audit AFTER the run; mainline orchestrator source unchanged
- alert lifecycle was attached as an uncertain finding with needs_human_review; auto_confirm never set
- 还没做：GUI 没有告警 ack/resolve 按钮/路由（本轮仅脚本驱动 manager + 把告警当 uncertain finding 列进 review-queue）；接入真实视频/真实轨迹仍需 data-license 提供连续帧。

## 9. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\\.venv\\Scripts\\python.exe reports\\fusion\\resident_optimizer\\flow_integration\\flow_alert_lifecycle_r827.py
```

结果：ok=True（全链审计通过）。机器可读结果见 `flow_alert_lifecycle_r827.json`；findings 见 `flow_alert_lifecycle_r827_findings.json`。
