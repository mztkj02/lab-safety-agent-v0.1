# FLOW_STATUS · 常驻优化小队总览（`reports/fusion/resident_optimizer/`）

> 维护：`flow-integration`（本轮 `r897`，**2026-12-22 00:20 Asia/Shanghai** 快照）。
> 读法：本表只做**导航 + 整链断点**，不替各 area 报数字；各 area 的权威状态以各自 `STATUS.md` 为准。**全部数字 not acceptance**，不 claim 完成。
> 上一版：12-21 22:20（r896）。本轮读了 `qa/CODE_AUDIT_r896_MASTER.md`（23:25）、evidence_audit r910 STATUS（23:05）、各 area 最新 STATUS（risk_recall 22:20、fp_gate 22:25、data_license 22:40、bbox_detect 00:05）并重跑证据 gap 测试。

## 0. 整链一句话（00:20 真实状态）

- **主线处于大修波**：21:57 用户改向逐行代码审计 → 28 路 code audit（430 findings：P0=5、P1≈87、P2=334）→ 多批 `FIX_*_r896`；**5 个 P0 全修**（S4-01 任意 JSON 读取、A-01 crop 清空已确认风险、W3-EXP-01 测试集泄漏 experience、W3-LAB-01/02），P1 已修 52/约87；**commit `d8d31e7` 已做**（在 9ad232a 之后），全量 pytest **3585 passed, 2 skipped, 2 xfailed**；主线文件仍在频繁改动（wiring 23:59、server 00:06）。
- **本轮 r897 只读快照**：在现主线重跑我的 r896 复验 → **仍 28/28 通过**（上传 scope 隔离、共享锁并发、content_hash/independent、离线 evidence_reused 防抖无回归）。证据链缺口测试（r900+r831）：**EA-10 已修**（verify 不再改坏尾，strict XPASS）；**EA-08×2（alerts.jsonl 不在 hash 链）与 EA-09（rollback 不回卷 alerts state）仍 xfail**。无模型/网络调用。
- **仍开**：EA-08/09；EA-05/06/07 提案未 apply；G4 seed 与 r827+r838+r847 alert sync/reopen 未挂主线；单图上传告警副作用待产品确认；应用内评测仍旧 GT 尺（data_license r898）；MB-01 坐标缩放误判（bbox r897）。
- **NO-GO 未变**（硬线未达；用户已说准确率先不追，转 bug/UX/功能）。

## 1. 整链断点清单（00:20 状态）

| # | 断点 | 00:20 状态 |
|---|---|---|
| ~~P1-新1/新2/6b~~ | 在线默认 camera 跨上传、并发锁、复用证据计 streak | **已修（r895）+ r896/r897 复验通过**；现主线本轮未回归。残留观察：单图上传 scope 每次唯一 → 除高风险 immediate 外单图不再触发告警候选（待产品确认）。 |
| **EA-08** | alerts.jsonl 不在 hash 链：改 risk_types/status/confirmed 或删行后 `/api/evidence/verify` 仍 ok；`/api/alerts` 返回伪造行 | **仍 xfail（本轮复跑确认）**，evidence_audit r900/r910；未修。 |
| **EA-09** | 证据 `rollback_to` 不回卷在线告警 state：alerts 仍 1 条、state streak=2/active/旧 alert_id；下一新帧 streak=3 沿用旧 alert id | **仍 xfail（本轮确认）**，未修。 |
| ~~EA-10~~ | GET `/api/evidence/verify` 会 recover 坏尾改写 ledger（非只读） | **已修**：strict XPASS；`verify_ledger(recover_tail=False)` 默认；r910 之前已变。 |
| EA-05/06/07 | 同尾截断无外部锚点；审计豁免伪造；rollback 非原子 | 未修（r870 EA-06/07 提案未 apply）。 |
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
| `evidence-audit` | `evidence_audit/` | `STATUS.md` 23:05（r910）：r895/r896 后重验（修过期测试前提）；正常路径 PASS；**EA-08/09/10 当时仍开**；r900(6)+r831(17)=19 passed 4 xfailed（当时）；本轮 r897 复跑：EA-10 已 XPASS（修），EA-08×2/EA-09 仍 xfail | 待 lead 修 EA-08/09；EA-05/06/07 提案未 apply。 |
| `data-license` | `data_license/` | `STATUS.md` 22:40（r898）：**应用内评测跑旧 GT 尺**（benchmark.json 439 container，GT56_PATH 指 r786；GT v2 856 框未接）；licenses 修正未合入（仍漏 CDC3/列 LabShield3）；attribution 补充表 71 行；GT v2 非 gold，唯一用户确认 bbox 仍 pilot15 | 换 GT v2 / 修许可清单。 |

> 主线：`qa/CODE_AUDIT_r896_MASTER.md`（23:25，28 路审计总表 + 修复进度）、`qa/FIX_*_r896.md`（多批）、`LEAD_SESSION_r902_LOG.md`（23:25）、`HANDOFF_r901.md`。Git commit `d8d31e7`（未 push）。

## 3. flow-integration 本轮产出（r897，2026-12-22 00:15）

`flow_integration/flow_postfix_snapshot_r897.py` —— 只读快照复查（无模型/网络调用，总 4159.63 ms）：
- 记录当前 mainline 快照（7 文件 sha256/mtime/bytes）：wiring `b1d7cf82…`（23:59:47）、server `a15192ba…`（00:06:22）、orchestrator `df22b409…`（22:35:53）、autonomous `58c1674b…`、shadow_evidence_store、alert_escalation、human_review_loop。
- **重跑 r896 复验**（调 `flow_fix_verify_r896.py`）：returncode 0，**all_checks_ok=True，28/28**，failed=[]，实测 389.04 ms → 代码大修波后上述防抖/scope/并发/离线 cacheguard 语义无回归。
- **重跑 evidence_audit gap 测试**（r900+r831，`pytest -q -rxX`）：`1 failed, 19 passed, 3 xfailed in 2.80s`（1 failed 是 strict XPASS 计）→ **EA-10 已修**（`verify_ledger` 默认 `recover_tail=False`）；**XFAIL 仍开 3 条：`test_alert_record_tamper_is_detected_by_evidence_verify`、`test_deleted_alert_record_is_detected_by_evidence_verify`（EA-08×2）、`test_evidence_rollback_also_rewinds_online_alert_state`（EA-09）**。
- 产物 `flow_postfix_snapshot_r897.py/.json/.md`；未改 mainline、未 commit、未碰活服务；not acceptance。
- 另：r893 diff 已被 r895 实现吸收（过时）；r896 脚本/结果仍在（本轮复跑已刷新其快照 hash）。

## 4. 待 lead 裁决 / 建议合入（flow-integration 不自行动主线）

1. **EA-08/09**（现在最直接的未修证据链缺口）：alerts_r884 行/state 与 hash 链绑定+防篡改（EA-08）；`ShadowEvidenceStore.rollback_to` 级联回卷 alerts_r884 state/alerts（EA-09）。EA-10 已修。
2. EA-05/06/07：r870 EA-06/07 diff 仍未 apply；EA-05 需外部锚点。
3. **G4 seed / 告警生命周期**：r859 seed 自动调用；r827+r838+r847 alert 镜像/sync/reopen 挂复核/undo 回调。
4. **单图上传告警副作用**：r895 后单图上传（无 camera_id）scope 每次唯一 → 除高风险 immediate 外不再产生告警候选；确认是否符合产品预期（若需「连续上传」告警，UI 传同一 camera_id）。
5. **新目标/审计跟进**：应用内评测与 GUI 表换 GT v2 口径、修 MB-01 坐标缩放、修 benchmark56 license 清单；视频/监控流进分析记录。
6. 用户 21:57 改向：继续逐行修 bug / 反人性设计 / 缺失功能（P1 余 ~35 未修）。

## 5. 刷新规则

- 每个 area 收工前更新自己的 `STATUS.md`（10 行内：本轮做了什么/数字/下一步/阻塞/需主线合入）。
- `flow-integration` 每轮刷新本文件：先扫各 `STATUS.md` 与最近产物，再更新 §0–§4；**不覆盖**各 area 的结论，只引用。
- 本表所有时间均为 Asia/Shanghai；数字为各 area 自报或本轮实测，**一律 not acceptance**。
