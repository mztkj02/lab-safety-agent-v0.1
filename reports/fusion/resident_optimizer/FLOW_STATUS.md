# FLOW_STATUS · 常驻优化小队总览（`reports/fusion/resident_optimizer/`）

> 维护：`flow-integration`（本轮 `r871`，**2026-12-21 14:10 Asia/Shanghai** 快照）。
> 读法：本表只做**导航 + 整链断点**，不替各 area 报数字；各 area 的权威状态以各自 `STATUS.md` 为准。**全部数字 not acceptance**，不 claim 完成。
> 上一版：12:10（r859）。本轮重读 `risk_recall / fp_gate / data_license / throughput / bbox_detect / evidence_audit` 的 STATUS（12:24–14:10 更新）与主线 `SMALL_GAPS_r861.md`、`COMPLETION_SCORE_r843.md`。

## 0. 整链一句话（14:10 真实状态）

- **本轮 r871 补一个被门控放大的状态错误**：throughput r834 的 CPU 门控用 `neardup_coalesce` 把上一帧的 VLM 结论复用给近重复帧，但 r788 orchestrator 的防抖把这批“复用帧”算成新的连续 auto → 一个独立 AUTO 放大成一个告警（r834：7 次触发全在 coalesce 帧、6 alerts，未门控同流 1）。补丁原型：复用帧标 `evidence_reused=True` 后不计 streak；真实 90 帧重放 **7→0 触发 / 6→0 alerts**，非复用 63 帧零回归，合成探针证明两个**独立** auto 仍能触发。**diff 只在 flow_integration/，src 未改，未合入**。
- **主线（队友改动）**：r841 复核自动写 case/草案 + 复核+反馈进 hash 链 + undo 级联；r855 GUI 在线开关/权重+回滚、G3 保存视觉模型入融合 runtime、EA-04；r861 小缺口（start_gui.ps1、check_env 等）；evidence-audit r870 已出 EA-06/07 补丁提案（未 apply）。r855 已修 EA-03/04；EA-05/06/07 仍开（r870 提案未合入）。
- **仍未接进 mainline**：flow-integration 的 r806→r827→r838→r847→r859→r871 全部只是本目录原型/临时 root；r788 主路径未进 server 默认 analyze 路由；告警 ack/resolve/reopen 未挂 server 复核/undo 路由；G4 播种仍需人工/脚本调用。
- **数据红线（本轮更新）**：**fresh60 与 fresh60b 都已被模型使用**、均无 gold；`data_license` r866：手里已无未使用的 60 张池。要硬线验收必须另采新池并预注册，或取得真正独立人工 GT/验收方。**NO-GO**。

## 1. 整链断点清单（14:10 状态）

| # | 断点 | 14:10 状态 |
|---|---|---|
| P0-1 | r788 人审队列/账本只在内存，EventStore→HumanReviewLoop→GUI 无桥 | r806 原型（10 张 → 4 人审临时 GUI）与队友 r839/r841 复核闭环已验证；**mainline 默认 analyze 路由未合入**。 |
| P0-2 | bbox 只评测未接入；回放丢 confidence/evidence | 原型内已 join 全部 bbox/几何/sha256；mainline 回放入口仍只读 4 列 CSV。 |
| P0-3 | 规则/政策层分叉（r788 vs `judge_risks`），无唯一路由事实源 | **未裁决**；r838/r847/r859/r871 仍 r788 口径，advisory 只进 evidence。 |
| P1-4 | 告警 mock、无人 tick、账本无 alert_id、告警不在 GUI | r827 原型已通（tick→reminder/escalation→ack→resolved；audit 8 条；镜像扩展 ledger 19 条；临时 GUI count=5）。**未合入**，mock notifier，合成时钟。 |
| P1-4b | 复核结论与告警状态不同步 | r838 正向同步（confirm→ack、reject→ack+resolve；sync 前 tick 仍提醒，sync 后静默、幂等）；未挂 server 路由。 |
| P1-4c | 复核 undo 后告警停在 ack/resolved，永不再提醒 | **r847 原型已修通**：undo 后先复现 stuck，再 `reopen → pending_ack`（manual_reopened audit，时钟重启），tick 再 reminder，重新 confirm→ack；audit 7/8 条 verify ok，扩展 ledger 18/19 条 verify ok。未挂 server 路由。 |
| G4 | `HumanReviewLoop` 只在 `reports/review_ledger` 已有 queue 项时同步 shadow 队列；生产不播种 r788 snapshot → `shadow_queue.skipped=queue_id_not_in_review_ledger_store` | **r859 原型已修通**：noseed 复现 skipped；seeded（append_run snapshot：ledger 11 + queue 4，幂等）后真实 API confirm → shadow 项 closed、undo → pending、verify_evidence ok（n 12→13，review_mirrors=1）。**mainline 未自动调用 seed**。 |
| **P1-6b（本轮）** | **防抖把“复用证据”帧（缓存/近重复合并）算成独立确认 → 一个 VLM AUTO 放大成告警** | **r871 原型修通**：`evidence_reused` 契约 + `_emit` neutral 计分；真实 r834 90 帧 baseline 7 triggers/6 alerts → guarded 0/0；非复用 63 帧 route/streak 零回归；合成探针独立 auto 仍触发。`cacheguard_r871.diff`（+6/−1）待评审；throughput 组装脚本尚未设 flag。 |
| P1-5 / EA | 证据账本只在内存；GUI 回滚 ≠ 证据回滚 | r841 已让复核/反馈同链镜像、undo 级联；r855 修 EA-03 回滚 GUI 列表 / EA-04 文案；r870 复核：r831+r852 20 passed 3 xfailed（只剩 EA-05/06/07）；**EA-06/07 补丁提案 `evidence_audit/proposed_ea06_ea07_r870.diff` 未 apply**（+28/−8）；EA-05 同尾截断需外部锚点/threat model。 |
| P1-6 | 无真实视频时序回放 | 仍无真实连续视频轨迹（throughput r831–r834 是拼接式测试流，且**排空后批处理提交，arrival→ledger 不可引**）。throughput r834：CPU 门控 90 帧 → VLM 调用 **90→36（−60%）**，36/36 严格有效，延迟均 10.09s / p95 13.55 / max 17.12，排空尾 13.12s；成本 $0.000109/到达帧→$0.398/h @1 FPS offered。**门控发现的防抖放大见 P1-6b**。 |
| P2-7 | `replay_holdout_r785` 的 `replay.source` 硬编码 r787 路径 | 未改 mainline。 |
| P2-8 | 两套 orchestrator / 两套 store 并存 | r859 播种是朝合一走的原型；正式合并选型仍待 lead。 |
| P2-9 | bbox 覆盖/口径 | 71 张 holdout 中 58 张有非空 bbox；r827/r847/r859 选 9 张全带；探索性 AI 框非 GT。bbox r857/r858：热源提示词 v2 .7783 / v3 .7866（pilot15 探索性，平手）；56 AP 1.0 是 in-sample 且只 4 个 GT；**56 heat GT 不全**（commons_308 清晰 Bunsen 被 GT 漏标）。 |

## 2. 七个 area 状态（截至 14:10 快照）

| area | 目录 | 最近 STATUS / 可见产物 | 备注 / 下一步 |
|---|---|---|---|
| `flow-integration` | `flow_integration/` | **本轮 r871**（14:09）：`flow_debounce_cacheguard_r871.md/.json`、`mainpath_orchestrator_cacheguard_r871.py`、`cacheguard_r871.diff`；此前 r859/r847/r838/r827/r806 与队友 r855/r841/r839 | 本轮见 §3。待 lead：P0-3 裁决、是否合入各原型与 diff。 |
| `bbox-detect` | `bbox_detect/` | `STATUS.md` 13:57（r857/r858）：热源首次单遍 VLM 评测：pilot15 v1 .2495→v2 .7783（TP18/23）→v3 .7866（TP19/23，平手）；56 heat AP 1.0000（TP4/4）但 in-sample、仅 4 GT 且 GT 不全；目检 commons_308 漏标、commons_321 疑似 hot plate；container 默认 .4852（+3px 外扩，in-sample） | 热源短板未验证；先补 GT。 |
| `risk-recall` | `risk_recall/` | `STATUS.md` 12:24（r857–r859）：**全新池 fresh60b（r853）** 冻结应用 v3.1+v3.2→union→gated zoom：v3.1 阳性 25/60、v3.2 39/60、union 40/60（yes2/partial38/no20，packaging35/reagent22/spill14/heat2）；zoom 540 片全解析，门后 0 added（5 flag 中 2 个仅 review_note：freshb_004/047）；**无 gold → 无漏报/召回数字** | fresh60b 现已被使用（data_license r866）；r785 回溯仍 2/31=6.45%（r839 复测稳定）。 |
| `fp-gate` | `fp_gate/` | `STATUS.md` 12:28（r860）：fresh60b（无 gold）r788 replay auto2/human38/none20 → 门 v3（H1 +14 词 + H2 自含“证据不足”类）→ freshb_053 demote、freshb_059 pass（厚布隔热手套），auto 1/human39/none20；r785 零回归；H1 词表两轮被证脆 | 建议只当人审优先级/影子层，不生产化。 |
| `throughput` | `throughput/` | `STATUS.md` 13:49（r834）：CPU 门控 90→36 次 VLM（−60%），36/36 stop；延迟均 10.09s、p95 13.55、max 17.12，排空尾 13.12s；gate 开销 1.47ms；**7/7 alerts 触发在 neardup_coalesce 帧 → 告警放大**；r833 paced 90 帧 w24 in-stream 1.000 FPS、含尾 0.817 | 下一步修防抖缓存计数（本轮 r871 给出原型）；真实 RTSP/连续变化画面未验。 |
| `evidence-audit` | `evidence_audit/` | `STATUS.md` 14:00（r870）：r855 已修 EA-03/04；最新 r831+r852 20 passed 3 xfailed（只剩 EA-05/06/07）；**产出 `proposed_ea06_ea07_r870.diff`（未 apply）**：verify_ledger 末尾验 audit（EA-06）、rollback 先读后写（EA-07）；临时副本验证通过 | 等 lead 评审 apply；EA-05 另定 threat model。 |
| `data-license` | `data_license/` | `STATUS.md` 13:38（r866）：**fresh60b（r853）也已被使用**（risk r857–r859 冻结跑过 540 片）；当前无未使用的 60 张池；EXIF 隐私修复 r863（20 张改字节、像素逐位一致，原始 sha 保留）；confirm56 叠图 443 框待用户确认 | 要硬线验收必须另采新池并预注册，或取得独立人工 GT。 |

> 其他：主线 `SMALL_GAPS_r861.md`（start_gui.ps1、check_env、example config、prelabel guard 修复）；`COMPLETION_SCORE_r843.md`≈62% NO-GO；`RESIDENT_OPTIMIZER_r802_HANDOFF.md` 09:00 §11 仍为最新交接（后续以各 STATUS 为准）。

## 3. flow-integration 本轮产出（r871，2026-12-21 14:09）

**选的 1 个最小断点 = 防抖把复用证据放大成独立确认**（throughput r834 自报）。`flow_integration/flow_debounce_cacheguard_r871.py`（只写本目录）生成：
- `mainpath_orchestrator_cacheguard_r871.py`：`src/mainpath_orchestrator_r788.py` 的打补丁副本（**src 未改**）；`cacheguard_r871.diff`：+6/−1 行，仅 `_emit`；
- 改动：读 `frame["evidence_reused"]`；**reused 且 route=AUTO 的帧不 +1 也不重置 streak**（neutral）；其他帧 revert 原逻辑；`debounce` 增加 `evidence_reused`、`streak_credit`；
- **真实 r834 90 帧重放**（从 `raw_gated_r834_…jsonl` 36 次 VLM 输出 + `paced90.json` 90 帧决策重建；按 `arrival_index` 映射——注意本流 frame_id 字符串跨 3 段视频重复）：baseline 重建 `record_hash` 与 r834 存盘 `orchestrator_routes` **90/90 相同** → baseline 7 triggers / 6 alerts；guarded **0 triggers / 0 alerts**；路由计数两者相同（auto14/human37/abstain3/none36）；ledger 90 条、audit ok；**非 coalesce 63 帧 route/streak 逐帧相同**；7 个 reused-auto 帧 streak 不增不减且 credit=`not_counted_evidence_reused`；
- **合成契约探针**（同 track：独立 auto / reused auto / 独立 auto / reused auto / human / 独立 auto）：baseline streak `[1,2,3,4,0,1]`、triggered 在 index1；guarded streak **`[1,1,2,2,0,1]`**、triggered 只在 index2（第二个独立 auto）一次、human 仍重置；18/18 断言通过；
- **耗时/校验**：122.29 ms 首跑（复跑 132.86/112.64 ms；无模型调用，不是 FPS）；重跑 ledger head 相同；`git apply -p0 --check --ignore-whitespace cacheguard_r871.diff` 通过（源 CRLF）；`src/mainpath_orchestrator_r788.py` sha256 前后不变 `cb9e5a4821ccb26a…`；`pytest tests/test_mainpath_orchestrator_r788.py tests/test_alert_escalation.py -q` → **25 passed**；
- **边界**：not acceptance；无模型调用、不验精度；r834 门控阈值 in-sample；契约需上游在 gate→orchestrator 组装处设 `evidence_reused=True`（throughput r834 脚本当前未设）——否则补丁对现有调用方不生效；未改 mainline、未 commit、未碰活服务。

## 4. 待 lead 裁决 / 建议合入（flow-integration 不自行动主线）

1. **P0-3 口径裁决**：r788 保守口径 vs `judge_risks` 谁唯一主线路由？未定前所有数字注明口径。
2. **r871 防抖契约/diff**：评审 `cacheguard_r871.diff`（+6/−1）并在 Gate→orchestrator 组装处设 `evidence_reused`；throughput 在 gated 下复跑；可同时把 `debounce.streak_credit` 写进 ledger 审计。
3. **G4 播种进主线**：在 race-free 正式 run 提交处调用 `ShadowEvidenceStore(reports/review_ledger, event_db=events.sqlite3).append_run(snapshot)`（r859 原型），否则复核→shadow 队列同步对 r788 产物永远 skipped。
4. **告警生命周期并入**：r827 镜像/导出 + r838 正向 sync + r847 reopen，挂 `/api/events/<id>/review` 与 `/review/undo` 成功回调。
5. **证据审计后续**：评审 evidence-audit r870 的 EA-06/07 diff；EA-05 需外部锚点；r855 已修 EA-03/04。
6. **数据**：fresh60/fresh60b 都已用且无 gold；验收需另采新池预注册或独立人工 GT。

## 5. 刷新规则

- 每个 area 收工前更新自己的 `STATUS.md`（10 行内：本轮做了什么/数字/下一步/阻塞/需主线合入）。
- `flow-integration` 每轮刷新本文件：先扫各 `STATUS.md` 与最近产物，再更新 §0–§4；**不覆盖**各 area 的结论，只引用。
- 本表所有时间均为 Asia/Shanghai；数字为各 area 自报或本轮实测，**一律 not acceptance**。
