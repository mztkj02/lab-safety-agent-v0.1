# FLOW_STATUS · 常驻优化小队总览（`reports/fusion/resident_optimizer/`）

> 维护：`flow-integration`（本轮 `r901` 刷新，**2026-12-22 08:20 Asia/Shanghai** 快照；上一版 06:20 r900）。**最新状态见文末 §7（HEAD `f6064d8`，EA-01..11 全闭环，r940 复验 33 passed 0 xfailed）。**
> 读法：本表只做**导航 + 整链断点**，不替各 area 报数字；各 area 的权威状态以各自 `STATUS.md` 为准。**全部数字 not acceptance**，不 claim 完成。
> 上一版：12-21 22:20（r896）。本轮读了 `qa/CODE_AUDIT_r896_MASTER.md`（23:25）、evidence_audit r910 STATUS（23:05）、各 area 最新 STATUS（risk_recall 22:20、fp_gate 22:25、data_license 22:40、bbox_detect 00:05）并重跑证据 gap 测试。

## 0. 整链一句话（00:20 真实状态）

- **主线处于大修波**：21:57 用户改向逐行代码审计 → 28 路 code audit（430 findings：P0=5、P1≈87、P2=334）→ 多批 `FIX_*_r896`；**5 个 P0 全修**（S4-01 任意 JSON 读取、A-01 crop 清空已确认风险、W3-EXP-01 测试集泄漏 experience、W3-LAB-01/02），P1 已修 52/约87；**commit `d8d31e7` 已做**（在 9ad232a 之后），全量 pytest **3585 passed, 2 skipped, 2 xfailed**；主线文件仍在频繁改动（wiring 23:59、server 00:06）。
- **本轮 r898（02:05）刷新快照**：重跑 r896 复验 → **仍 28/28**（220.04 ms）；重跑 evidence_audit gap 测试（r900+r831）→ **20 passed, 3 xfailed**（EA-07/EA-10 的 xfail 已由 evidence_audit r920 移除并转普通 pass；**仍 xfail：EA-08×2 + EA-09**）。新快照：wiring `aff900a1…` 01:50、server `305d5b4c…` 02:00、shadow_store `912376d9…` 01:52、human_review_loop `c660bfb2…` 02:04（HEAD `fc97d37`）。**EA-07 也已修**（queue 损坏时 rollback 零改动）；EA-06 的旧 diff 因上下文变化 apply 失败，需按新 `verify_ledger` 重做。P2 修复仍在落盘（`P2_FIX_audit-*_r896.md` 01:57–02:04）。
- **本轮 r899（04:06）最终快照：证据链 EA 全部收口**。evidence_audit r921（03:14）修完 EA-05（events.sqlite3 新增 `evidence_review_anchors` 锚对抗双链同尾截断）、EA-06（verify_review_bindings 先 verify_audit 拒伪造豁免）、EA-08×2（run ledger 存告警行 canonical digest → verify_evidence 新增 alert_bindings：改行→alert_digest_mismatch、删行→alert_missing）、EA-09（rollback_to 清理 removed run 的 alerts.jsonl 行并重置 AlertDebouncer state）；EA-07/10 already_fixed。r921 证据相关 12 文件 **133 passed, 0 xfailed**。`flow_postfix_snapshot_r897.py` 重跑：r896 复验 **28/28**（235.9 ms）；r900+r831 gap tests **23 passed, 0 xfailed**。现快照：wiring `e3752e36…` 03:06、server `42860e24…` 03:44、shadow_store `948a4efd…` 03:11、alert_escalation `cf46f991…` 02:59、human_review_loop `d87b0125…` 03:05；HEAD `6e3055f`（前 `8101ee2` P2 cleanup，全量 4273 passed；P2 334 条 = fixed 305 / already_fixed 21 / wontfix 8 / handoff 0）。**仍未达真实世界验收**：无独立 test/人工 GT、无真实 RTSP/VLM 全流程端到端、EA-05 只是同库 anchor 非第三方 witness；**NO-GO 未变**。
- **本轮 r900（06:05）最终状态刷新**：主线**已收尾**——HEAD 仍 `6e3055f`（03:57 后无代码改动）；全量 4273 passed / 2 skipped；P2 334 条 fixed 305/already 21/wontfix 8/handoff 0；复盘终稿 `qa/LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md`。evidence_audit r930（05:00）：HEAD 独立复跑 4 个证据测试文件 31 passed 0 xfailed，**新发现 EA-11（中高，strict xfail×2）**：`verify_alert_bindings` 只查 ledger 引用过的 alert_id → 向 alerts.jsonl 追加未引用的伪造行后 `/api/alerts` count=2、evidence_ok=true、伪造行 trusted/confirmed；本轮复跑 r900+r831+r852+r930 → **29 passed, 2 xfailed**（EA-11×2）。throughput r899（04:58）：**真实 36 s lab 视频 w8 0.706 / w12 0.823 / w16 0.687 FPS，全部 <1 FPS**（36/36 帧成功、真实 API、无 mock）；r876 的 1.042/1.674 只是合成 demo。data_license r900：benchmark56 仍旧 GT v1、licenses 仍错未修。bbox r900：终稿清单 27/27、25 项数字断言 25/25；主尺 GT v2 best .3984、NO-GO。**NO-GO 未变。**
- **仍开（非 EA）**：G4 seed 与 r827+r838+r847 alert sync/reopen 未挂主线（离线原型）；单图上传告警副作用待产品确认；应用内评测仍旧 GT 尺（data_license r898）；MB-01 坐标缩放误判（bbox r897）。
- **NO-GO 未变**（硬线未达；用户已说准确率先不追，转 bug/UX/功能）。

## 1. 整链断点清单（00:20 状态）

| # | 断点 | 00:20 状态 |
|---|---|---|
| ~~P1-新1/新2/6b~~ | 在线默认 camera 跨上传、并发锁、复用证据计 streak | **已修（r895）+ r896/r897 复验通过**；现主线本轮未回归。残留观察：单图上传 scope 每次唯一 → 除高风险 immediate 外单图不再触发告警候选（待产品确认）。 |
| **EA-08** | alerts.jsonl 不在 hash 链：改 risk_types/status/confirmed 或删行后 `/api/evidence/verify` 仍 ok；`/api/alerts` 返回伪造行 | **已修（evidence_audit r921，03:14）**：run ledger 存告警行 canonical digest，verify_evidence 新增 `alert_bindings` → 改行 `alert_digest_mismatch`、删行 `alert_missing`。r899 复跑 r900 tests 全 pass。 |
| **EA-09** | 证据 `rollback_to` 不回卷在线告警 state：alerts 仍 1 条、state streak=2/active/旧 alert_id；下一新帧 streak=3 沿用旧 alert id | **已修（evidence_audit r921，03:14）**：`rollback_to` 计算 removed run 的 alert ids/cameras → 清理 alerts.jsonl 行并重置 AlertDebouncer state（streak/active/id/digest/last…）；r899 复跑 test_evidence_rollback_also_rewinds_online_alert_state PASS。 |
| ~~EA-10~~ | GET `/api/evidence/verify` 会 recover 坏尾改写 ledger（非只读） | **已修**：verify 默认 `recover_tail=False`，坏尾 200 但 ok=false、ledger 不变；r920 已移除 xfail 转普通 pass（r898：20 passed, 3 xfailed 之一不再出现）。 |
| ~~EA-07~~ | queue 首行损坏时 rollback 已截 ledger（非原子） | **已修**（r920）：rollback_to 返回 ok=false/queue_read_failed 时 ledger/queue_events/queue 字节均不变；r898 复跑已普通 pass。 |
| ~~EA-05/06~~ | 同尾截断无外部锚点；审计豁免伪造 | **已修（r921）**：EA-05 = live `events.sqlite3` 新增 `evidence_review_anchors(review_id, ledger_index, record_hash…)`（`_append_mirror` 成功后写锚，verify_review_bindings 用 DB 锚对抗同时截 ledger+audit 尾部；仍是同库 anchor，不是第三方 witness）；EA-06 = verify_review_bindings 在信 audit 的 `ledger_rolled_back` 前调用 `verify_audit()`，哈希链坏 → `audit_hash_mismatch`。历史 r870 两条 xfail 也移除；证据目录 **0 xfail**。 |
| ~~EA-11~~（r930 05:00 新发现） | `verify_alert_bindings` 只检 ledger 引用过的 alert_id：向 alerts.jsonl 追加**未引用**的伪造行后 `/api/alerts` 返回 count=2、evidence_ok=true、伪造行 trusted/confirmed | **已修（dab1725，r931/r940 复验）**：双向校验 `alert_unreferenced`/`alert_duplicate`/`alert_row_invalid`，server 标 invalid_evidence/confirmed=false；r940 在 HEAD `f6064d8` 复跑 5 个证据测试文件 **33 passed, 0 xfailed**；**EA-01..11 全闭环**。r901 复跑 r831+r852+r900+r930 → 31 passed in 2.97s。 |
| P0-1 | 离线 r788 主路径（union-B/bbox 证据）→ EventStore→HumanReviewLoop→GUI 无桥 | r806/r859/r879 原型；r884 在线链是另一套（pipeline findings + judge_risks），两套口径并存。 |
| P0-2 | bbox 只评测未接入；在线 findings 无 bbox 证据链 | 原型内已 join；benchmark56 内嵌旧 GT v1（439 container）→ data_license r898 确认应用内评测仍旧尺（GT v2 852 未接）；bbox r897：MB-01 坐标缩放误判使 v3/Kimi 部分图掉约 4pp。 |
| P0-3 | 规则/政策层分叉（r788 保守口径 vs `judge_risks`） | 在线 r884 用 judge_risks 三态；离线 r788 status 口径；未统一。 |
| P1-4 | 告警 mock、无人 tick、账本无 alert_id、告警不在 GUI | 离线 r827/r879 原型通；在线 r884 AlertDebouncer shadow 候选 + webhook 通知已接（PREFS-01）；仍无 tick/ack/resolve/reopen 状态机、无告警入 hash 链（EA-08）。 |
| P1-4b/c | 复核结论与告警状态不同步；undo 后告警不回退 | r838/r847 原型 + r879 复验；未挂 server 回调；在线 alerts_r884 与 EventStore 复核未连。 |
| G4 | `review_ledger` 未播种 r788 snapshot → shadow_queue skipped | r859 + r879 复验；正式 run 未自动 seed。 |
| P1-6 | 视频/监控流真实时序未接进分析记录 | r902 待办：视频不进分析记录、监控流没连真 RTSP、webhook/升级/ack 未接（webhook 后已由 PREFS-01 接）、feedback_tuning UI 未接、预算门未接进评测运行器、多模型档案未进 benchmark UI。throughput r835/r836 结论仍有效。 |
| P2-7/8 | replay.source 硬编码；两套 orchestrator/store | 未改；offline cacheguard 也修了 autonomous_risk_orchestrator。 |
| 跨组件过时 | GUI 准确率表/ benchmark56 仍旧 GT 尺；许可清单错误 | data_license r898：benchmark.json 仍旧（439 container），licenses 仍漏 CDC3/误列 LabShield3；bbox r886/r887 已给 GT v2 侧车；GUI 数值待刷新。 |

## 2. 七个 area 状态（截至 00:20 快照）

| area | 目录 | 最近 STATUS / 可见产物 | 备注 / 下一步 |
|---|---|---|---|
| `flow-integration` | `flow_integration/` | **本轮 r897**（00:15）：`flow_postfix_snapshot_r897.py/.json/.md`；r896 `flow_fix_verify_r896.*`；r893/r891/r879/r871/r859/r847/r838/r827/r806 与队友 r855/r841/r839 | 本轮见 §3。待 lead：EA-08/09、G4 seed、alert sync/reopen、单图上传副作用。 |
| `bbox-detect` | `bbox_detect/` | `STATUS.md` 00:05（r897）：审计 P2 **MB-01** `model_benchmark_r878.detect_coordinate_scale` 把合法像素框（max∈[900,1000] 且长边>1000）误判 norm_0_1000 → v3 在 labshield_164_head AP50 .2157→.1698（−4.59pp）、Kimi .2729→.2330（−3.99pp），best_r837 不受影响；56 张中 10 张长边>1000 可能触发；未改 src | 建议修 MB-01（mx<=longest 即像素）。 |
| `risk-recall` | `risk_recall/` | `STATUS.md` 22:20（r905）：状态冻结 + handoff 链接核对（35 resolvable/0 missing）；r785 gated zoom 2/31=6.45%、FP13/40；无新 gold/池 | 等独立 risk GT。 |
| `fp-gate` | `fp_gate/` | `STATUS.md` 22:25（r906）：audit 22/22 PASS；statusfix 复核 all_pass；handoff refcheck ok；收尾无新声明 | 等独立 GT。 |
| `throughput` | `throughput/` | `STATUS.md` 19:52（r836）无更新：r878 预计 FPS 偏高 1.1–4.5×、alert_lag 非饱和档准、建议 benchmark worker 上限 24–32；r835 3 摄 1 FPS 实测；缓存放大已被 r895 修 | 真实 RTSP/长流未测。 |
| `evidence-audit` | `evidence_audit/` | `STATUS.md`（最新报告 `EVIDENCE_AUDIT_r921.md` 03:14，STATUS 尚未含 r921 段）：**r921 收口 EA-05/06/08/09，证据相关 12 文件 133 passed, 0 xfailed**；EA-07/10 already_fixed；16 触达模块 193 passed。| 证据链 EA 全收口；剩余是真实世界 E2E/独立 witness（非本目录可解）。 |
| `data-license` | `data_license/` | `STATUS.md` 22:40（r898）：**应用内评测跑旧 GT 尺**（benchmark.json 439 container，GT56_PATH 指 r786；GT v2 856 框未接）；licenses 修正未合入（仍漏 CDC3/列 LabShield3）；attribution 补充表 71 行；GT v2 非 gold，唯一用户确认 bbox 仍 pilot15 | 换 GT v2 / 修许可清单。 |

> 主线：`qa/CODE_AUDIT_r896_MASTER.md`（23:25，28 路审计总表 + 修复进度）、`qa/FIX_*_r896.md`（多批）、`LEAD_SESSION_r902_LOG.md`（23:25）、`HANDOFF_r901.md`。Git commit `d8d31e7`（未 push）。

## 3. flow-integration 本轮产出（r897，2026-12-22 00:15）

`flow_integration/flow_postfix_snapshot_r897.py` —— 只读快照复查（无模型/网络调用，总 4159.63 ms）：
- 记录当前 mainline 快照（7 文件 sha256/mtime/bytes）：wiring `b1d7cf82…`（23:59:47）、server `a15192ba…`（00:06:22）、orchestrator `df22b409…`（22:35:53）、autonomous `58c1674b…`、shadow_evidence_store、alert_escalation、human_review_loop。
- **重跑 r896 复验**（调 `flow_fix_verify_r896.py`）：returncode 0，**all_checks_ok=True，28/28**，failed=[]，实测 389.04 ms → 代码大修波后上述防抖/scope/并发/离线 cacheguard 语义无回归。
- **重跑 evidence_audit gap 测试**（r900+r831，`pytest -q -rxX`）：`1 failed, 19 passed, 3 xfailed in 2.80s`（1 failed 是 strict XPASS 计）→ **EA-10 已修**（`verify_ledger` 默认 `recover_tail=False`）；**XFAIL 仍开 3 条：`test_alert_record_tamper_is_detected_by_evidence_verify`、`test_deleted_alert_record_is_detected_by_evidence_verify`（EA-08×2）、`test_evidence_rollback_also_rewinds_online_alert_state`（EA-09）**。
- 产物 `flow_postfix_snapshot_r897.py/.json/.md`；未改 mainline、未 commit、未碰活服务；not acceptance。
- 另：r893 diff 已被 r895 实现吸收（过时）；r896 脚本/结果仍在（本轮复跑已刷新其快照 hash）。

### r898（2026-12-22 02:05，同一脚本刷新；无新脚本）
- 重跑 `flow_postfix_snapshot_r897.py` → r896 复验 returncode 0、**28/28**（220.04 ms）；evidence gap tests（r900+r831）→ **20 passed, 3 xfailed**（3 xfail = EA-08×2 + EA-09；EA-07/EA-10 的 xfail 已由 evidence_audit r920 移除、现为普通 pass）。总 3825.09 ms；无模型/网络调用。
- 现 mainline 快照（7 文件 sha256/mtime 见 `flow_postfix_snapshot_r897.json`）：wiring `aff900a1…` 01:50、server `305d5b4c…` 02:00、orchestrator `df22b409…`、autonomous `3bbcad06…` 01:51、shadow_evidence_store `912376d9…` 01:52、alert_escalation `3e0f852e…`、human_review_loop `c660bfb2…` 02:04；HEAD `fc97d37`。
- 与 r897 差异：EA-07 也修好（rollback 失败零改动）；EA-06 旧 diff 需重做；P2 修复持续落盘中（`P2_FIX_audit-*_r896.md` 01:57–02:04）。

### r899（2026-12-22 04:06，同一脚本刷新；EA 全收口）
- 重跑 `flow_postfix_snapshot_r897.py` → r896 复验 **28/28**（235.9 ms）；r900+r831 gap tests **23 passed, 0 xfailed**。总 2226.48 ms；无模型/网络调用。
- evidence_audit r921（03:14，`EVIDENCE_AUDIT_r921.md`）已修 EA-05/06/08×2/09（见 §1 表）；EA-07/10 already_fixed；证据相关 12 文件 133 passed / 0 xfailed。当前快照：wiring `e3752e36…` 03:06、server `42860e24…` 03:44、shadow_store `948a4efd…` 03:11、alert_escalation `cf46f991…` 02:59、human_review_loop `d87b0125…` 03:05；HEAD `6e3055f`；P2 334 = fixed 305 / already_fixed 21 / wontfix 8 / handoff 0。
- 仍未验：独立 test/人工 GT、真 RTSP/HLS、真 VLM 全流程、真浏览器点击 E2E、第三方 witness；NO-GO 未变。

## 4. 待 lead 裁决 / 建议合入（flow-integration 不自行动主线）

1. **EA 系列已由 evidence_audit r921（03:14）全部收口**：EA-05/06/08×2/09 fixed，EA-07/10 already_fixed → 证据相关 12 文件 133 passed, 0 xfailed；r899 复跑 r900+r831 → 23 passed, 0 xfailed。**剩余是真实世界 E2E/独立 witness**（真实 RTSP/HLS、真实 VLM 全流程、独立 test/人工 GT、第三方时间戳）未验。
2. 其他仍开：G4 seed / alert sync+reopen 未挂主线（离线原型）；单图上传告警副作用待产品确认；应用内评测仍旧 GT 尺；MB-01 坐标缩放；data_license 许可清单。
3. **G4 seed / 告警生命周期**：r859 seed 自动调用；r827+r838+r847 alert 镜像/sync/reopen 挂复核/undo 回调。
4. **单图上传告警副作用**：r895 后单图上传（无 camera_id）scope 每次唯一 → 除高风险 immediate 外不再产生告警候选；确认是否符合产品预期（若需「连续上传」告警，UI 传同一 camera_id）。
5. **新目标/审计跟进**：应用内评测与 GUI 表换 GT v2 口径、修 MB-01 坐标缩放、修 benchmark56 license 清单；视频/监控流进分析记录。
6. 用户 21:57 改向：继续逐行修 bug / 反人性设计 / 缺失功能（P1 余 ~35 未修）。

## 5. 刷新规则

- 每个 area 收工前更新自己的 `STATUS.md`（10 行内：本轮做了什么/数字/下一步/阻塞/需主线合入）。
- `flow-integration` 每轮刷新本文件：先扫各 `STATUS.md` 与最近产物，再更新 §0–§4；**不覆盖**各 area 的结论，只引用。
- 本表所有时间均为 Asia/Shanghai；数字为各 area 自报或本轮实测，**一律 not acceptance**。

## 6. 06:05 最终刷新（r900）——各区最新 STATUS 一句话（覆盖上表旧行）

- **主线**：HEAD `6e3055f`，之后无代码改动（src 最新 03:44 server / 03:11 shadow_store / 03:06 wiring）；全量 4273 passed / 2 skipped；复盘终稿 `qa/LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md`。本目录快照仍对应 03:44 前文件（见 `flow_postfix_snapshot_r897.json`）。r896 28/28 复验仍通过（04:06 最后运行）。
- **evidence-audit**（STATUS 04:59，r930）：r921 后独立复跑 31 passed 0 xfailed（4 个证据测试文件）；**新发现 EA-11（strict xfail×2，未引用伪造告警行被信任）**；r900 本目录复跑 29 passed, 2 xfailed。EA-05/06/07/08/09/10 已关闭。
- **throughput**（STATUS 04:58，r899）：**真实 36 s lab 视频（36 帧、真实 API、无 mock）w8 0.706 / w12 0.823 / w16 0.687 FPS，三档全不过 1 FPS**（`meets_1fps=False`）；r876 demo 1.042/1.674 只建立于 640×640 合成素材。建议对外别写通用 1FPS 承诺；引擎补 retry/429/usage 记录；workers 上限 16→24–32 重测。r831–r836 旧结论仍有效（paced 合成流 1.000/1.041 in-stream 等）。
- **data-license**（STATUS 04:35，r900）：benchmark56 `benchmark.json` 仍旧 GT v1（439 container）、GT v2 未接评测；licenses 仍漏 CDC3/误列 LabShield3（r894 修正未合入）；仅复盘如实记录 D3/D4；无人工 gold/独立 test、对外许可 NO、仓库仍 public。
- **bbox-detect**（STATUS 05:56，r900）：终稿清单 `FINAL_MANIFEST_bbox_detect_r900.md` 27/27、25 项数字断言 25/25；r899 总账 `BBOX_DETECT_SUMMARY_r899.md`：GT v2 best .3984（TP446/852）、oracle 73.9%、clean52 .6954、dense4 .2712；旧尺退役；硬线 90% 未达、NO-GO。
- **risk-recall**（STATUS 04:15，r920）：巡检终稿 risk 数字一致（r785 回溯 gated zoom 2/31=6.45%，Wilson 上限 20.7%，非验收）；**fp-gate**（04:25，r913）：终稿指针/manifest 29/29、audit 22/22；两线无新数字，等独立 GT。
- 本目录本轮（r900）仅刷新 STATUS/FLOW_STATUS，重跑 evidence tests 以确认 EA-11（未新增脚本、未改 mainline、未 commit）。

## 7. 08:05 最终刷新（r901）—— HEAD `f6064d8`，EA 全闭环，真实 E2E 补充

- **HEAD `f6064d8`（retrospective v2.1）**，前一条 `dab1725`（EA-11 follow-up + UI1-02/UI4-18 + real browser/VLM E2E + sim stream）；之后无代码改动。最新源文件：server `b602ec1a…` 07:42、shadow_evidence_store `91675da0…` 07:42；wiring `e3752e36…` 03:06、orchestrator `df22b409…`、autonomous `3bbcad06…`、alert_escalation `cf46f991…`、human_review_loop `d87b0125…`。
- **EA-11 已修 → EA-01..EA-11 全闭环**：evidence_audit r940（08:00）在 HEAD 独立复跑 5 个证据测试文件（r831/r852/r900/r930/r870）→ **33 passed, 0 xfailed**；加 6 个相关回归文件 141 passed。r901 本目录复跑：`flow_postfix_snapshot_r897.py` → r896 复验 **28/28**（246.54 ms）；r900+r831 **23 passed in 2.62s**；另跑 r831+r852+r900+r930 → **31 passed in 2.97s**。残余边界：anchor/digest/audit 为本地 witness，不防同时改 DB/ledger/audit/alerts 的高权限攻击；证据回归通过 ≠ 硬线验收。
- **真实 E2E（队友，08:00–08:04）**：`qa/REAL_VLM_E2E_FULLCHAIN2_r896.md` — 真实默认 `/api/analyze` 全链（真 multipart、未 mock、glm-4v-flash 实际 5 次模型调用全成功、fallback 未触发）→ status=success，**HTTP 墙钟 36.39 s**，21 项 checks 全 true；`qa/REAL_RTSP_E2E_r896.md` — 本地 MediaMTX + ffmpeg lavfi 推流、真实 RTSP 协议（**非真摄像头**）。
- **仍未达**：throughput r899 真实 36 s lab 视频 w8 0.706 / w12 0.823 / w16 0.687 FPS（全 <1 FPS；1.042 仅合成 demo）；无独立 test/人工 GT；benchmark56 仍旧 GT v1 439、licenses 仍错未修。**NO-GO 未变**。
- 本目录本轮只刷新自身快照 JSON/MD、STATUS、FLOW_STATUS；未新增脚本、未改 mainline、未 commit、未碰活服务。
