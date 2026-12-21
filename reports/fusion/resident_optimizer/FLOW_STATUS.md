# FLOW_STATUS · 常驻优化小队总览（`reports/fusion/resident_optimizer/`）

> 维护：`flow-integration`（本轮 `r896`，**2026-12-21 22:20 Asia/Shanghai** 快照）。
> 读法：本表只做**导航 + 整链断点**，不替各 area 报数字；各 area 的权威状态以各自 `STATUS.md` 为准。**全部数字 not acceptance**，不 claim 完成。
> 上一版：20:20（r893）。本轮读了新 `HANDOFF_r901.md`（21:12，DSH crash 后交接）、`LEAD_SESSION_r902_LOG.md`、`qa/DEBOUNCE_FIX_r895.md`、`qa/OFFLINE_CACHEGUARD_R895.md`、`qa/UX_REAUDIT_r894.md` 与各 area 最新 STATUS。

## 0. 整链一句话（22:20 真实状态）

- **21:57 用户改向（重要）**：停止追准确率指标（84.51% 只是 pilot15 in-sample 探索，不当对外验收），主线改为**逐行代码审查 → 找 bug / 不人道设计 / 缺失功能 → 修高优先级**；22:00 起 15 路只读 code audit 子智能体（报告 `qa/code_audit_r896_*.md`）。硬线仍是独立验收 90%/漏报<10%/1FPS/可追溯可回滚，**整体 62%，NO-GO**。
- **本轮 r896 = r895 防抖修复的独立复验（通过）**：lead 的 debounce-fix-r895（21:25）与 offline-cacheguard-r895（21:48）已把 r891/r893/r871 的发现落进 mainline（`mainpath_wiring_r884.py`/`server.py`/`mainpath_orchestrator_r788.py`/`autonomous_risk_orchestrator.py`）。我用**自己的原探针**重跑新主线：**28/28 断言过**——上传 scope 隔离（`upload:<report_id>`，两无关上传不再触发；显式同 camera 流仍累计）、并发锁（8 线程×12 轮：streak 全 8、alerts 行全 1，修前 12/12 丢更新）、同 content_hash/independent=False 不计 streak、离线 r834 带 `evidence_reused` 标注 → 0 triggers/0 alerts（修前 7/6），不带标注仍 7/6 且 route/streak 与 r834 存盘 90/90 一致。**不是新修复，是复验**。
- **修后新观察（待产品确认）**：未传 camera_id 的单图上传每次 scope=`upload:<report_id>` 唯一 → streak 最高 1 → 除非 `high_risk_immediate` 且 high_risk，**单图上传不再产生告警候选**（告警只来自显式 camera_id 的多帧流/视频）。这是修跨样本误报的直接副作用，需确认是否符合预期。
- **仍未修/仍开**：EA-08/09/10（r900：在线 alerts.jsonl 未入 hash 链、rollback 不回卷告警 state、verify GET 非只读）；EA-05/06/07 提案未 apply；G4 seed 与 r827+r838+r847 alert sync/reopen 未接主线；P0-3 口径未统；视频/监控流新模块与视频不进分析记录仍待接（r902 待办）。**NO-GO**。

## 1. 整链断点清单（22:20 状态）

| # | 断点 | 22:20 状态 |
|---|---|---|
| ~~P1-新1~~ | 在线 AlertDebouncer 默认 camera 跨上传共用 streak → 跨样本误报 | **已修（r895）+ r896 复验通过**：`upload_debounce_camera(report_id)` → `upload:<report_id>`；两无关上传 upload_B streak1 / triggered=False / alerts 0；显式 camera 流仍共享累计（第二帧 trigger）。副作用见 §0。 |
| ~~P1-新2~~ | 在线 AlertDebouncer 每请求新建实例 → 实例内锁不互斥，并发丢 streak | **已修（r895）+ r896 复验通过**：模块级 `_DEBOUNCE_LOCKS` + `_shared_debounce_lock`（与我 r893 diff 同法）；8 线程×12 轮：streak 全 8、alerts 行全 1（修前 12/12 丢更新）。 |
| ~~P1-6b~~ | 防抖把复用证据帧（缓存/近重复合并）算成独立确认 → 放大告警 | **已修（offline-cacheguard r895，落 mainline，两 orchestrator）+ r896 复验**：r834 90 帧带 flag 0 triggers/0 alerts（修前 7/6）；不带 flag 仍 7/6、route/streak 与存盘 90/90；非复用 63 帧零回归。在线 `AlertDebouncer` 也增了 `content_hash`/`independent` 规则。 |
| **EA-08/09/10（新）** | 在线 r884 告警证据链：alerts.jsonl 未入 hash 链；store rollback 不回卷告警 state；verify GET `recover_tail=True` 非只读 | evidence_audit r900（20:05）strict xfail，**仍未修**（约 22:05 STATUS 未更新）。r900 正常路径 PASS：fake pool 两帧 auto → triggered、ledger 两条 verify ok、alert_id 一致。 |
| P0-1 | 离线 r788 主路径（union-B/bbox 证据）→ EventStore→HumanReviewLoop→GUI 无桥 | r806/r859/r879 原型已验证；r884 在线链是另一套（pipeline findings + judge_risks），两套口径并存。 |
| P0-2 | bbox 只评测未接入；离线回放丢 confidence/evidence | 原型内已 join 全部 bbox/几何/sha256；mainline 在线 findings 仍无 bbox 证据链。应用内 benchmark56 内嵌旧 GT v1（r886/r887）→ 应切 GT v2 口径并标注。 |
| P0-3 | 规则/政策层分叉（r788 保守口径 vs `judge_risks`） | 在线 r884 用 judge_risks 三态；r788 回放 status 口径；两套结论可能不同，未统一。 |
| P1-4 | 告警 mock、无人 tick、账本无 alert_id、告警不在 GUI | 离线 r827/r879 原型已通；在线 r884 AlertDebouncer 仍 shadow 候选，无 tick/ack/resolve/reopen；r900 EA-08/09。 |
| P1-4b/c | 复核结论与告警状态不同步；undo 后告警不回退 | r838/r847 原型 + r879 在 r841 复核 API 下复验；未挂 server 复核/undo 回调；在线 alerts_r884 与 EventStore 复核未连（复核不驱动告警；r902 待办含「告警 webhook/升级/ack 未接」）。 |
| G4 | `review_ledger` 未播种 r788 snapshot → shadow_queue skipped | r859 + r879 复验；正式 run 未自动 seed。 |
| P1-5 / EA | 证据账本只在内存；GUI 回滚 ≠ 证据回滚 | r841/r855/r880 EA-03/04 已修并真浏览器 PASS；EA-05/06/07 提案未 apply；r900 新增 EA-08/09/10；r879 整链 alert mirror 混入 r841 链 verify ok。 |
| P1-6 | 视频/监控流真实时序未接进分析记录 | r902 待办：**视频不进分析记录**、监控流没连真 RTSP、告警 webhook/升级/ack 未接、feedback_tuning UI 未接、预算门未接进评测运行器、多模型档案未进 benchmark UI。throughput r835/r836 结果仍有效（3 摄 1 FPS offered 实测；r878 预计 FPS 偏高 1.1–4.5×；alert_lag 非饱和档准；建议 benchmark worker 上限放宽 24–32）。 |
| P2-7/8 | replay.source 硬编码；两套 orchestrator/store | 未改（r895 在 autonomous_risk_orchestrator 也修了同款 cacheguard）。 |
| 跨组件过时 | GUI `MODEL_ACCURACY_STATIC` 仍 snapshot 08:42/r838 旧 GT 尺数字；应用内 benchmark56 也旧 GT v1 | 18:20 复核仍如此；bbox r886/r887 给出 GT v2 sidecar 与重评（best .3984、oracle 630/852=73.9%）；data_license r894：两 benchmark 包 license 清单错误（漏 CDC3、LabShield3 误列）、`all_open`≠可发布。 |

## 2. 七个 area 状态（截至 22:20 快照）

| area | 目录 | 最近 STATUS / 可见产物 | 备注 / 下一步 |
|---|---|---|---|
| `flow-integration` | `flow_integration/` | **本轮 r896**（22:15）：`flow_fix_verify_r896.py/.json/.md`、`r896_verify_work/`；此前 r893/r891/r879/r871/r859/r847/r838/r827/r806 与队友 r855/r841/r839 | 本轮见 §3。待 lead：EA-08/09/10、G4 seed、alert sync/reopen 挂接、单图上传告警副作用确认。 |
| `bbox-detect` | `bbox_detect/` | `STATUS.md` 21:57：GT v2 重评（best_r837 .3984、oracle 630/852=73.9%、dense4 yolo-world .3071 等）；qwen3-vl:8b 56/56 完成 **GT v2 AP50 .0782（TP115/852）**、旧 GT v1 .1486，已 `ollama stop` | 只作参考；等复核。 |
| `risk-recall` | `risk_recall/` | `STATUS.md` 20:16（r880 status 契约修复）：zoom 脚本保 union status → `*_statusfixed_r880.csv` yes10/partial32/no29 → r788 replay auto10/human32/none29；r785 gated zoom 2/31=6.45%、FP13/40；fresh60/fresh60b 描述性 | 等独立 GT。 |
| `fp-gate` | `fp_gate/` | `STATUS.md` 20:29（r881）：复核 r880 statusfix all_pass=True；r873 audit 22/22；门 v3 仅 r785 定向补丁，建议 shadow 优先级 | 除独立 GT 外无遗留。 |
| `throughput` | `throughput/` | `STATUS.md` 19:58（r836）：r878 评测公式对账（预计 FPS 偏高 1.1–4.5×；alert_lag 非饱和档准；建议 benchmark worker 上限放宽 24–32）；r835 3 摄 1 FPS 实测；缓存放大跨线建议 → **已被 r895 修** | 真实 RTSP/长流未测。 |
| `evidence-audit` | `evidence_audit/` | `STATUS.md` 20:03（r900）：审计 r884 在线告警证据链；正常路径 PASS；**EA-08 alerts.jsonl 未入 hash 链、EA-09 rollback 不回卷告警 state、EA-10 verify GET 非只读**；EA-05/06/07 提案未 apply | 等 lead 评审修 EA-08/09/10 + r870 EA-06/07。 |
| `data-license` | `data_license/` | `STATUS.md` 19:40（r894）：benchmark56/benchmark_risk_r785 两包保真通过；license 补充表 71 行；许可清单错误（漏 CDC3、LabShield3 误列）；`all_open` ≠ 可对外发布；GT v2 856 框 AI 重标非 gold，唯一用户确认 bbox 仍 pilot15 | 等用户确认 4 张 changed dense；另采新池/独立人工 GT。 |

> 主线最新：`HANDOFF_r901.md`（21:12，DSH renderer OOM 崩溃后交接）；`LEAD_SESSION_r902_LOG.md`（22:01，含 15 路 code audit 派工与待办）；`qa/UX_REAUDIT_r894.md`（P1=6/P2=8：手机顶栏塌/首屏被提醒占满/两套模型入口打架/打开记录滚回页首/mock 思考块矛盾/判定 vs guard 自相矛盾）；`qa/METRICS_WEAK_r894.md`。HEAD 仍 `9ad232a`（第二次 commit 未做）。

## 3. flow-integration 本轮产出（r896，2026-12-21 22:15）

`flow_integration/flow_fix_verify_r896.py` —— **r895 防抖修复的独立复验**（只读 mainline，临时目录 `r896_verify_work/`，无模型/网络调用，不是 FPS）：
- 快照（sha256/mtime 见 JSON `mainline_snapshot`）：`mainpath_wiring_r884.py`、`app/server.py`、`mainpath_orchestrator_r788.py`、`autonomous_risk_orchestrator.py`。
- **A 顺序回归**：r1→1；r2→2 trigger；同 report_id 重放 idempotent（counted=False）；r3→3 不再 trigger；non-AUTO→0；r5→1；alerts 1 行；高风险 immediate required=1 首帧触发。
- **B 上传 scope（r891-B 已修）**：`upload_debounce_camera('upload_A') → 'upload:upload_A'`、`'upload_B' → 'upload:upload_B'`；两无关上传 → upload_B streak=1 / triggered=False / alerts 0（修前 2/True/1）；显式同 camera 的流式帧仍累计（第 2 帧 triggered=True，alerts 1）；长 report_id scope 长 39；空 report_id→default。
- **C 并发（r891-C / r893 已修）**：8 线程 × 12 轮各自 new AlertDebouncer(同目录).observe(AUTO, 不同 report_id/content_hash) → 各轮 **streak 全 8、alerts 行全 1、无错**（修前 12/12 丢更新、streak 全 1、alerts 全 0）。
- **D 证据规则**：e1→1；e2 同 content_hash → duplicate=True 不涨；e3 independent=False → 不涨也不 reset；e4 新 hash → 2 触发；e5 non-AUTO → 0；e6 重置后同 hash → 1；e7 新 hash → 2 再次触发（alerts 2 行 = 两个 episode）。
- **E 离线 r834 90 帧（现 mainline orchestrator）**：带 `evidence_reused` 标注 → **0 triggers / 0 alerts**、verify ok（修前 7/6）；去掉标注 → 仍 7 triggers [29,32,35,38,47,65,68] / 6 alerts，route 与 streak 与 r834 存盘一致 90/90（默认行为未变，guard 只在 flag=True 生效）；63 个非复用帧 route/streak 与无标注全同。
- **结果**：**28/28 断言通过**；总 216.49 ms（无模型/网络调用）。产物 `flow_fix_verify_r896.py/.json/.md`、`r896_verify_work/`；**未改 mainline、未 commit、未碰活服务**；r893 diff 已被 r895 的实现吸收（不再需要 apply）。
- **残留观察（待产品确认）**：单图上传（未传 camera_id）scope 每次唯一 → streak 最高 1 → 除非 `high_risk_immediate` 且 high_risk，**单图上传不再产生告警候选**；告警仅来自显式 camera_id 多帧流/视频。若要单图也连续触发，UI 需给连续上传传同一 camera_id。

## 4. 待 lead 裁决 / 建议合入（flow-integration 不自行动主线）

1. **EA-08/09/10**（evidence_audit r900）：alerts.jsonl 入 hash 链/防篡改；store rollback 级联回卷 alerts_r884 state；verify 只读（`recover_tail=False`）。**（现在最直接的未修缺口）**
2. **G4 seed / 告警生命周期**：r859 seed 由正式 run 自动调用；r827+r838+r847 alert 镜像/sync/reopen 挂复核/undo 回调（r879 整链已验证兼容 r841；在线 r884 的 alerts 与复核未连）。
3. **单图上传告警副作用**：r895 后单图上传永不达 2 帧阈值（除非高风险 immediate）——确认是否符合产品预期；若需「连续上传」告警，UI 传同一个 camera_id。
4. **P0-3 口径**：在线 judge_risks 三态 vs 离线 r788 保守口径。
5. **新目标**：视频/监控流接 `/api/analyze` 并进分析记录；benchmark56/风险包与 GUI 准确率表换 GT v2 口径并修许可清单；throughput r836 的 r878 公式建议交评测 lane。
6. 用户 21:57 改向：逐行 code audit（15 路）→ 修高优先 bug/反人性设计/缺功能。

## 5. 刷新规则

- 每个 area 收工前更新自己的 `STATUS.md`（10 行内：本轮做了什么/数字/下一步/阻塞/需主线合入）。
- `flow-integration` 每轮刷新本文件：先扫各 `STATUS.md` 与最近产物，再更新 §0–§4；**不覆盖**各 area 的结论，只引用。
- 本表所有时间均为 Asia/Shanghai；数字为各 area 自报或本轮实测，**一律 not acceptance**。
