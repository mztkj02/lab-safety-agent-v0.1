# flow-integration STATUS（最近轮 r896，2026-12-21 22:15；上一轮 r893 20:08、r891 18:11、r879 16:08、r871 14:10、r859 12:07、r847 10:08、r838 08:07、r827 07:25、r806 00:06）

## 最近一轮 r896（r895 防抖修复的独立复验 — 在线 wiring + 离线 orchestrator；not acceptance）
- **背景**：lead 的 debounce-fix-r895（21:25）与 offline-cacheguard-r895（21:48）已把我 r891/r893/r871 的发现落进 mainline（`src/mainpath_wiring_r884.py`、`app/server.py`、`src/mainpath_orchestrator_r788.py`、`src/autonomous_risk_orchestrator.py`）。本轮用**我原来的探针逻辑**重跑新主线（只读，临时目录 `r896_verify_work/`，无模型/网络调用），确认是否真修。
- **快照**：wiring sha `…`、server、orchestrator、autonomous 的 sha256/mtime 见 `flow_fix_verify_r896.json:mainline_snapshot`。
- **A 顺序状态机回归**：r1 streak1；r2 streak2 trigger；r2 重复 idempotent（counted=False）；r3 streak3 不重复 trigger；non-AUTO → 0；r5 → 1；alerts 1 行；高风险 immediate required=1 首帧触发。通过。
- **B 上传 scope 隔离（r891-B 已修）**：`upload_debounce_camera('upload_A')→'upload:upload_A'`、`upload_B→'upload:upload_B'`（不同、均 upload: 前缀、非 default）；两次无关上传各 1 帧 auto → upload_B streak=1, triggered=False, alerts 0（修前 2/True/1）；**显式同一 camera 的流式帧仍会累计**（第 2 帧 triggered=True，alerts 1）；长 report_id scope 长度 39（≤120 sha1 截断）；空 report_id → default。
- **C 并发（r891-C / r893 已修）**：8 线程 × 12 轮各自 new AlertDebouncer(同目录).observe(AUTO, 不同 report_id/content_hash) → **各轮 streak 全 8、alerts 行全 1、无错**（修前 12/12 丢更新、streak 全 1、alerts 全 0）。
- **D 新证据规则**：e1→1；e2 不同 report_id 同 content_hash → duplicate=True 不涨（streak1）；e3 independent=False → 不涨也不 reset；e4 新 hash → 2 触发；e5 non-AUTO 重置 0；e6 重置后同 hash 重新计到 1；e7 新 hash → 2 再次触发（alerts 共 2 行，两个独立 episode）。通过。
- **E 离线 r834 90 帧重放（现 mainline）**：带 `evidence_reused` 标注 → **0 triggers / 0 alerts**、verify ok（修前 7/6）；去掉标注（上游未设 flag）→ 仍 7 triggers [29,32,35,38,47,65,68] / 6 alerts，route 与 streak 与 r834 存盘一致 90/90 → **默认行为未变，guard 只在 flag=True 生效**；63 个非复用帧 route/streak 与无标注完全相同。
- **结果**：**28/28 断言过**；总 216.49 ms（无模型/网络调用，不是 FPS）。产物 `flow_fix_verify_r896.py/.json/.md`、`r896_verify_work/`；已刷新 `../FLOW_STATUS.md`（22:20 快照）。**未改 mainline、未 commit、未碰活服务**。
- **残留观察（待产品确认，非 bug 断言）**：r895 后未传 camera_id 的**单图上传**每次 scope=`upload:<report_id>` 唯一 → streak 最高 1 → 除非 `high_risk_immediate` 且 high_risk，**单图上传不会再产生告警候选**；告警仅来自显式 camera_id 的多帧流/视频（或把多张图传同一 camera_id）。这是修跨样本误报的直接副作用，需产品确认是否符合预期（若想让单图连续上传告警，可让 UI 传固定 camera_id）。
- **待办/阻塞**：EA-08/09/10（evidence_audit r900）仍未修（alerts.jsonl 未入 hash 链、rollback 不回卷 alerts state、verify GET 非只读）；G4 seed / alert sync/reopen 未挂主线；P0-3 口径未统一。用户 21:57 改向：停止追准确率，转逐行代码审查找 bug/反人性设计/缺功能（15 路 code audit 22:00 起）。

## 同目录此前轮次（我）与近期他人产物（导航）
- r893 `flow_online_debounce_lockfix_r893.*` + `r893_debounce_lockfix.diff`（+18/−1 锁补丁，idea 已被 r895 吸收，diff 已过时不再 apply）；r891 `flow_online_debounce_r891.*`（探针 A/B/C）；r879 `flow_full_chain_r879.*`；r871 `flow_debounce_cacheguard_r871.*`（已被 r895 落入 mainline）；r859 `flow_seed_reviewloop_r859.*`；r847 `flow_alert_reopen_r847.*`；r838 `flow_review_alert_sync_r838.*`；r827 `flow_alert_lifecycle_r827.*`；r806 `flow_bridge_r806.py` + `flow_audit_r806.md`。
- 主线最新（队友）：`qa/DEBOUNCE_FIX_r895.md`、`qa/OFFLINE_CACHEGUARD_R895.md`、`HANDOFF_r901.md`（21:12，DSH crash 后交接）、`LEAD_SESSION_r902_LOG.md`、`qa/UX_REAUDIT_r894.md`（21:57，P1=6/P2=8）；evidence_audit r900 EA-08/09/10；throughput r836（r878 公式）；bbox r887（GT v2 重评）；data_license r894。
