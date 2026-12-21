# flow-integration STATUS（最近轮 r871，2026-12-21 14:10；上一轮 r859 12:10、r847 10:08、r838 08:07、r827 07:25、r806 00:06）

## 最近一轮 r871（防抖不把“复用证据”记成独立确认，not acceptance）
- **断点**（throughput r834 自报，跨线建议）：CPU 门控的近重复合并帧（`neardup_coalesce`）复用上一独立 VLM 结论，但 r788 `MainpathOrchestrator` 把它当第二个连续 auto 帧 → 一个独立 AUTO 被放大成一个告警：r834 90 帧流 `alert_triggered_this_frame` **7 次全部发生在 coalesce 帧**，去重后 **6** alerts（未门控同流 1）。
- **最小补丁（只在本目录，src 未改）**：`flow_debounce_cacheguard_r871.py` 生成 `mainpath_orchestrator_cacheguard_r871.py`（打补丁副本）+ `cacheguard_r871.diff`（+6/−1 行，仅 `_emit`）：约定 `frame['evidence_reused']=True` 表示该帧结论继承自别帧；**reused 的 AUTO 帧既不 +1 也不重置 streak**（neutral），其他帧行为不变；`debounce` 新增 `evidence_reused`、`streak_credit`（`not_counted_evidence_reused` | `counted`）供审计。
- **真实 r834 90 帧重放（无模型调用）**：从 `raw_gated_r834_…jsonl`（36 次 VLM 输出）+ `…paced90.json`（90 帧决策）重建帧；baseline 重放 90 帧 `record_hash` 与 r834 存盘 `orchestrator_routes` **90/90 一致**（保真）。baseline：7 triggers / 6 alerts；guarded：**0 triggers / 0 alerts**；路由计数两者相同（auto14/human37/abstain3/none36），ledger 90 条、audit ok 均 True；**63 个非 coalesce 帧 route/streak 逐帧相同**；7 个 reused-auto 帧 streak 不增不减、credit 全部正确标出。
- **合成契约探针**（同 track：独立 auto / reused auto / 独立 auto / reused auto / human / 独立 auto）：baseline streak [1,2,3,4,0,1]、triggered 在 index1；guarded streak **[1,1,2,2,0,1]**、triggered 只在 index2（第 2 个独立 auto 帧）一次、human 仍重置。18/18 断言通过。
- **耗时/校验**：总 122.29 ms 首跑（复跑 132.86/112.64 ms；无模型/网络调用，不是 FPS）；重跑 baseline/guarded ledger head 相同（确定性）；`git apply -p0 --check --ignore-whitespace cacheguard_r871.diff` 通过（源文件 CRLF）；`src/mainpath_orchestrator_r788.py` sha256 前后不变（`cb9e5a4821ccb26a…`）；`pytest tests/test_mainpath_orchestrator_r788.py tests/test_alert_escalation.py -q` → **25 passed**。
- **产物**：`flow_debounce_cacheguard_r871.py/.json/.md`、`mainpath_orchestrator_cacheguard_r871.py`、`cacheguard_r871.diff`；已刷新 `../FLOW_STATUS.md`（14:10 快照）。
- **仍需主线 / 卡点**：评审 diff 并在 gate→orchestrator 组装处（throughput `paced_gated_r834.py` 当前没有设 flag）设置 `evidence_reused`；否则补丁对现有调用方不生效。未改 mainline/未 commit/未碰活服务；not acceptance：r834 门控阈值 in-sample，本探针只验防抖计数语义。

## 同目录此前轮次（我）与近期他人产物（导航）
- r859（12:07）`flow_seed_reviewloop_r859.*`：G4 播种 r788 snapshot 进 mainline review_ledger（noseed skipped → seeded closed/pending，verify_evidence ok）。
- r847（10:08）`flow_alert_reopen_r847.*`：undo → 告警 reopen（pending_ack，重新提醒）；r838 `flow_review_alert_sync_r838.*`：复核→告警正向同步；r827 `flow_alert_lifecycle_r827.*`：tick/提醒/升级/ack/resolve/audit 镜像；r806 `flow_bridge_r806.py` + `flow_audit_r806.md`。
- 同目录队友：r855 `gui_controls_r855.md`（GUI 在线开关/权重+回滚、G3、EA-04）；r841 `reviewloop_fix_r841.*`（复核自动桥 G1/G2/G3）；r839 `reviewloop_e2e_r839.*`、`flow_fallback_r839.*`；`gui_refresh_r838.*`。
