# flow-integration STATUS（最近轮 r901 刷新，2026-12-22 08:10；上一轮 r900 06:10、r899 04:06、r898 02:05、r897 00:15、r896 12-21 22:15、r893 20:08、r891 18:11、r879 16:08、r871 14:10、r859 12:07、r847 10:08、r838 08:07、r827 07:25、r806 00:06）

## 最近一轮 r901（08:05 快照刷新：HEAD `f6064d8`，EA-11 已修→EA-01..11 全闭环（r940 复验 33 passed 0 xfailed）；真实 VLM 全链与本地 RTSP 实测完成）
- **HEAD `f6064d8`（retrospective v2.1）**，前一条 `dab1725`（EA-11 follow-up + real browser/VLM E2E + sim stream）；之后无代码改动（src 最新 07:42 server、shadow_store；wiring 03:06）。
- **evidence_audit r940（08:00）**：EA-11 已由 `dab1725` 修（verify_alert_bindings 双向：未引用行 `alert_unreferenced`/`alert_duplicate`/`alert_row_invalid`，server 标 invalid_evidence/confirmed=false）；在 HEAD 独立复跑 5 个证据测试文件 → **33 passed, 0 xfailed**；加 6 相关回归文件 141 passed。**EA-01..EA-11 全部闭环，evidence_audit/test_*.py 0 xfail**。残余：anchor/digest/audit 为本地 witness，不防同时改 DB/ledger/audit/alerts 的高权限攻击；证据回归通过 ≠ 硬线验收。
- **本轮复跑**：`flow_postfix_snapshot_r897.py`（08:05）→ r896 复验 **28/28**（246.54 ms）；r900+r831 gap tests **23 passed in 2.62s**（总 3271.33 ms）；另单独跑 r831+r852+r900+r930 → **31 passed in 2.97s**。当前快照：server `b602ec1a…`（07:42）、shadow_store `91675da0…`（07:42）、wiring `e3752e36…`、orchestrator `df22b409…`、autonomous `3bbcad06…`、alert_escalation `cf46f991…`、human_review_loop `d87b0125…`。
- **真实 E2E（队友，08:00–08:04 报告）**：`qa/REAL_VLM_E2E_FULLCHAIN2_r896.md`：真实默认 `/api/analyze`（真 multipart、未 mock、glm-4v-flash 实际 5 次模型调用、全部成功、fallback 未触发）→ status=success，HTTP 墙钟 **36.39 s**，21 项 checks 全 true；`qa/REAL_RTSP_E2E_r896.md`：本地 MediaMTX + ffmpeg lavfi 推流、真实 RTSP 协议（**非真摄像头**）。
- **仍未达**：真实 36 s lab 视频 w8 0.706 / w12 0.823 / w16 0.687 FPS 均 <1 FPS（throughput r899）；无独立 test/人工 GT；数据/许可仍旧尺未修。**NO-GO 未变**。本轮只刷新自身 snapshot JSON/MD/STATUS/FLOW_STATUS；未改 mainline、未 commit。

## 上一轮 r900（06:05 终稿刷新：主线冻结在 `6e3055f`；EA 全收口后又新发现 EA-11；真实视频 1FPS 未过）
- **主线状态**：HEAD `6e3055f`（03:57 后无代码改动；src 最新 03:44 server / 03:11 shadow_store / 03:06 wiring）；全量 4273 passed / 2 skipped；复盘终稿 `qa/LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md`；P2 334 = fixed 305 / already 21 / wontfix 8 / handoff 0。
- **证据链**：evidence_audit r930（05:00）在 HEAD 独立复跑 4 个证据测试文件 → 31 passed 0 xfailed（EA-05/06/07/08/09/10 已关闭）；**新发现 EA-11（中高，strict xfail×2）**：`verify_alert_bindings` 只查 ledger 引用过的 alert_id，向 alerts.jsonl 追加**未引用**的伪造行后 `/api/alerts` count=2、evidence_ok=true、伪造行 trusted/confirmed；建议双向校验（未引用行 → `alert_unreferenced`，verify ok=false、标 invalid_evidence）。**本轮复跑 r900+r831+r852+r930 → 29 passed, 2 xfailed（EA-11×2）**。
- **视频吞吐（新数字）**：throughput r899（04:58）在真实 36 s lab 视频（36 帧，真实 API，无 mock）实测：w8 **0.706 FPS**、w12 0.823、w16 0.687 → **三档全不过 1 FPS（meets_1fps=False）**；r876 的 1.042/1.674 只是合成 demo，不能对外写通用 1FPS 承诺。
- **其他区终稿**：data_license r900：benchmark56 仍旧 GT v1（439）/licenses 错未修；bbox r900 终稿 manifest 27/27＋数字断言 25/25（GT v2 best .3984、oracle 73.9%，NO-GO）；risk r920、fp_gate r913 巡检一致/冻结。**NO-GO 未变**。
- **本目录**：本轮只刷新 STATUS/FLOW_STATUS + 复跑 evidence tests 确认 EA-11；未新增脚本、未改 mainline、未 commit、未碰活服务。上一次实际脚本运行是 04:06 的 `flow_postfix_snapshot_r897.py`（r896 28/28；r900+r831 23 passed 0 xfailed）。

## 上一轮 r899（04:05 最终快照：EA-05/06/08/09 已由 r921 收口，证据相关测试 0 xfail；r896 复验仍 28/28）
- **重跑 `flow_postfix_snapshot_r897.py`** 刷新（无模型/网络调用，总 2226.48 ms）：r896 复验 returncode 0、**28/28 断言**（235.9 ms）；evidence gap tests（r900+r831）→ **23 passed, 0 xfailed**。
- **evidence_audit r921（03:14）EA 全收口**：EA-05（双链同尾截断，events.sqlite3 新增 `evidence_review_anchors` 锚）、EA-06（verify_review_bindings 先 verify_audit 拒伪造豁免）、EA-08×2（run ledger 存告警行 canonical digest，verify_evidence 新增 alert_bindings：改行→alert_digest_mismatch、删行→alert_missing）、EA-09（rollback_to 计算 removed run 的 alert ids/cameras → 清理 alerts.jsonl 行并重置 AlertDebouncer state）**全部 fixed**；EA-07/EA-10 already_fixed。r921：证据相关 12 文件 **133 passed, 0 xfailed**；16 触达模块 193 passed。
- **当前快照（04:06）**：wiring `e3752e36…`（03:06）、server `42860e24…`（03:44）、orchestrator `df22b409…`、autonomous `3bbcad06…`、shadow_evidence_store `948a4efd…`（03:11）、alert_escalation `cf46f991…`（02:59）、human_review_loop `d87b0125…`（03:05）。HEAD `6e3055f`（retrospective v2.0 文档提交）；前一条 `8101ee2`（P2 cleanup，全量 4273 passed）。**P2 处置：334 = fixed 305 / already_fixed 21 / wontfix 8 / handoff 0。**
- **仍未达（真实世界）**：独立 test / 独立人工 GT 没有；真实 RTSP/HLS 摄像头、真实 VLM 全流程、真浏览器点击端到端未验；EA-05 只是同库 anchor 不是第三方 witness。**NO-GO 未变**；用户已说准确率先不追。**未改 mainline、未 commit**；本轮只刷新了自身快照 JSON/MD。
- 产物：刷新 `flow_postfix_snapshot_r897.json/.md`、`flow_fix_verify_r896.json`（同一脚本）；无新脚本。

## 上一轮 r898（02:05 刷新快照：P2 存储修复后 r896 仍 28/28；EA-07/10 已转普通 pass，EA-08×2/EA-09 仍 xfail；只读，not acceptance）
- **做法**：重跑 `flow_postfix_snapshot_r897.py`（内部重跑 r896 复验 + evidence_audit r900/r831 gap 测试 + 记录当前 sha256）。无模型/网络调用；总 3825.09 ms；HEAD `fc97d37`（r896 round2+retro commits）。
- **主线快照（02:05）**：wiring `aff900a1…`（01:50）、server `305d5b4c…`（02:00）、orchestrator `df22b409…`、autonomous `3bbcad06…`（01:51）、shadow_evidence_store `912376d9…`（01:52）、alert_escalation `3e0f852e…`、human_review_loop `c660bfb2…`（02:04）。
- **r896 复验**：returncode 0，**28/28 断言**，实测 220.04 ms → P2 存储修复与后续改动后，上传 scope/共享锁/content_hash/independent/离线 evidence_reused 语义无回归。
- **gap tests（r900+r831，当前测试文件）**：**20 passed, 3 xfailed in 3.17s**；evidence_audit r920（02:05）状态：**EA-07 已修（普通 pass）、EA-10 已修（普通 pass）**；**仍 xfail：EA-08×2（alerts.jsonl 不在 hash 链）、EA-09（rollback 不回卷在线告警 state）**；EA-05/06 仍开；旧 `proposed_ea06_ea07_r870.diff` 因上下文变化已 apply 失败（EA-06 需重做）。
- **其它**：evidence_audit r920 回归 126 passed / 5 xfailed（11 文件）；P2 修复仍在落盘（`P2_FIX_audit-*_r896.md` 01:57–02:04，多个文件）。待 lead：EA-08/09、EA-05/06（重做 EA-06 patch）、G4 seed、alert sync/reopen、单图上传告警副作用。
- 产物：本轮刷新了 `flow_postfix_snapshot_r897.json/.md` 和 `flow_fix_verify_r896.json`（同一脚本，快照 hash/耗时已更新为本轮值）；未新增脚本；未改 mainline、未 commit。

## 上一轮 r897（代码大修波后的状态快照：r896 复验仍通过；EA-10 已修，EA-08/09 仍开；只读，not acceptance）
- **背景**：21:57 用户改向逐行代码审查 → 28 路 code audit（430 findings：P0=5/P1≈87/P2=334）+ 多批 FIX_*_r896 修复；主线反复改动（wiring 23:59、server 00:06），commit `d8d31e7` 已做（HEAD 之前 9ad232a），全量 pytest 3585 passed。本轮只读复查是否回归与证据链缺口现状。
- **本轮产出**：`flow_postfix_snapshot_r897.py/.json/.md`（调 r896 复验脚本 + pytest evidence_audit r900/r831 gap 测试 + 快照 sha256；无模型/网络调用；总 4159.63 ms）。快照表见 JSON `mainline_snapshot_after_run`（wiring `b1d7cf82…` 23:59、server `a15192ba…` 00:06、orchestrator `df22b409…` 22:35、autonomous `58c1674b…`、shadow_evidence_store、alert_escalation、human_review_loop）。
- **r896 复验仍通过**：在现主线重跑 → returncode 0，**28/28 断言**（在线上传 scope 隔离、共享锁并发 8 线程×12 轮无丢、content_hash/independent、离线 evidence_reused 0 triggers/0 alerts 等均无回归），实测 389.04 ms。
- **证据链缺口复跑**（pytest r900+r831 → `1 failed, 19 passed, 3 xfailed in 2.80s`）：**EA-10 已修**（strict XPASS：`verify_ledger` 默认 `recover_tail=False`，GET /api/evidence/verify 不再静默修坏尾）；**EA-08×2（alerts.jsonl 不在 hash 链：改/删告警行 verify 仍 ok）与 EA-09（rollback 不回卷在线 alerts state/streak）仍 xfail 未修**。
- **仍开/待 lead**：EA-08/09（本轮确认）；EA-05/06/07 提案未 apply；G4 seed 与 r827+r838+r847 alert sync/reopen 未挂主线；单图上传告警副作用待产品确认；data-license r898 指应用内评测仍旧 GT 尺（benchmark.json 439 container；GT v2 852 未接）；bbox r897 审计 P2 MB-01 坐标缩放误判使 v3/Kimi 在部分图掉约 4pp。
- **同目录结论**：r893 diff 已被 r895 吸收过时；r871 语义已由 offline-cacheguard 落入 mainline；r896 复验脚本仍可重跑。

## 同目录此前轮次（我）与近期他人产物（导航）
- r896 `flow_fix_verify_r896.*`（r895 修复独立复验 28/28）；r893 `flow_online_debounce_lockfix_r893.*` + `r893_debounce_lockfix.diff`（已被吸收）；r891 `flow_online_debounce_r891.*`；r879 `flow_full_chain_r879.*`；r871 `flow_debounce_cacheguard_r871.*`（已落 mainline）；r859 `flow_seed_reviewloop_r859.*`；r847 `flow_alert_reopen_r847.*`；r838 `flow_review_alert_sync_r838.*`；r827 `flow_alert_lifecycle_r827.*`；r806 `flow_bridge_r806.py` + `flow_audit_r806.md`。
- 队友：`qa/DEBOUNCE_FIX_r895.md`、`qa/OFFLINE_CACHEGUARD_R895.md`、`qa/CODE_AUDIT_r896_MASTER.md`（28 路审计总表）、`qa/FIX_*_r896.md` 多批修复、`LEAD_SESSION_r902_LOG.md`、`HANDOFF_r901.md`、evidence_audit r910/r900。
