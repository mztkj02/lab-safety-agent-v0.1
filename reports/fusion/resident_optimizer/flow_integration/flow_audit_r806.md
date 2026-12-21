# 端到端环节流畅度审计（r806，2026-12-21 00:05）

> 角色：`flow-audit-r806`（常驻·环节间流畅度）。**只读审计 + 自包含桥接脚本**：未改 `src/`、`app/`、`ui/`、`configs/`、`versions/`，未 commit，未启动/触碰活服务与活事件库。
> 所有新增文件都在 `reports/fusion/resident_optimizer/flow_integration/`。
> 本次小跑是**接线验证，不是精度/FPS/验收**；所有数字仅描述 r806 这 10 张真实产物的行为。

## 0. 一句话结论

- **能一条道跑通的只有旧的生产链路**：`/api/analyze` → `SafetyAnalysisPipeline`（YOLO/VLM lab-items + 规则/agents）→ report → `EventStore` → `HumanReviewLoop` → GUI 复核队列 → 策略版本回滚。
- **12-20 新做的 VLM v2 主路径（r788）是离线旁路**：`ds_part*_predictions_v2.json` →（r799 只投影 4 列 CSV）→ `MainpathOrchestrator` 的内存队列/内存账本/mock 告警 → JSON 报告。它在 **“人审队列写入 EventStore → GUI”** 处断开；**bbox 产物、`judge_risks` 规则层、`risk_policy_gate` 政策层都没有接进 r788**。
- r806 用一个脚本把这条离线链的 10 张真实 VLM+bbox 产物接到**临时** EventStore，并验证 `HumanReviewLoop.list_pending` 与 Flask `/api/events/review-queue` 可读到 4 条人审（详见 §5/§6）。**活服务仍未接线**；本脚本是“建议主线合入”的可执行原型。

## 1. 当前真实链路（两条，别混）

### 1.1 生产/默认链路（`app/server.py`，GUI 真正在用）

```
浏览器 → POST /api/analyze (server.py:381)
  → PipelinePool → SafetyAnalysisPipeline.analyze (src/pipeline.py:48/102)
      ├─ YOLO lab items ∥ VLM lab items ∥ OCR (pipeline.py:291-297, lab_yolo.py / lab_items.py)
      ├─ 旧主路径的规则/仲裁/agents/second-opinion/传感器融合（pipeline.py；与 r788 无关）
      └─ report JSON → reports/sessions/<stamp>_<sid>/...
  → EventStore.import_report (src/events.py:234) → reports/events.sqlite3
  → HumanReviewLoop (server.py:145；list_pending = human_review_loop.py:138)
  → GET  /api/events/review-queue (server.py:549)
     POST /api/events/<id>/review | <action> (server.py:576) / .../undo
     GET  /api/events/<id> (含 evidence_chain / review_actions)
  → ui/index.html 渲染复核队列
  /api/rollback (server.py:872) = self_evolution.rollback_strategy 策略版本回滚
```

### 1.2 新 VLM 主路径（r788，离线候选闭环；本审计的重点）

```
reports/fusion/vlm_mainpath_v2_r788/ds_part{1,2,3}_predictions_v2.json  (71 条盲评, 含 confidence/evidence/per_type_checks)
  ├─(r799 只用 4 列 CSV 投影：sample_id,predicted_risk_types,auto_decision_allowed,prediction_status)
  ▼
holdout_r785_frames (mainpath_orchestrator_r788.py:340) → 每图独立 track、1 帧
  ▼
MainpathOrchestrator.process_frame (:169)
  _candidate (:83)  仅按 status / auto_allowed / GAP / 白名单 路由   ← 不调用 judge_risks / risk_policy_gate
  route = human_review_required > no_candidate_with_abstention > auto_candidate > no_candidate
  debounce 内存 streak（同 camera::track 连续 auto 达 2 才 alert）    ← 单帧回放必然 0 alert
  human 队列：内存 self._queue (mpq-0001…) (:262)                    ← 不写 EventStore
  EvidenceLedger 内存 hash chain (src/autonomous_risk_orchestrator.py:305)
  AlertEscalationManager.ingest_frame → RecordingNotifier mock (:279; alert_escalation.py:3 "Mock-only")
  ▼
snapshot()/replay_holdout_r785() → e2e_replay_dsv2_r799.json / r806 run_10.json（磁盘报告）
  ✗ 无 EventStore 写入   ✗ 无 HumanReviewLoop   ✗ 无 /api/events/*   ✗ 无 GUI
  ✗ 没接 bbox 产物（ensemble_boxes_pilot15.json / v3_part*.json 只被 2 个 eval 脚本读取）
  ✗ 没接规则/政策层（risk_judge_mainpath.judge_risks 零调用/零测试；risk_policy_gate 只在影子 orchestrator）
```

## 2. 逐环节真实状态表

图例：✅ 可跑（真实生效） / 🟡 离线可跑、未接活链 / 🔴 断点或只有 stub

| # | 环节 | 现在的真实实现 | 状态 | 关键证据 |
|---|---|---|---|---|
| 1 | VLM 风险判定 | 71 条 DeepSeek v2 盲评**产物**（离线，r792）；`ds_predictions_r785.csv` 是它的 4 列投影；线上 `/api/analyze` 的 VLM 是 `lab_items` 识别，不是 v2 风险 rubric | 🟡 离线 | `reports/fusion/vlm_mainpath_v2_r788/ds_part*_predictions_v2.json`；`pipeline.py:291-297` |
| 1b | VLM→规则判定 | `risk_judge_mainpath.judge_risks`（r746/r781/r783 纯函数）存在但**全仓零调用、零测试**；r788 另写了一套更保守的路由 | 🔴 死代码/分叉 | `risk_judge_mainpath.py:161`；全仓 grep 仅定义；`tests/` 无引用 |
| 2 | bbox 检测 | pilot15 ensemble 15 图 / 126 框（94 container + 32 heat_source）；expand56 v3 56/56 图有输出，其中 **58 图有非空框**（43 图 567 container 框 + 15 图 pilot15），13 图零框；union 覆盖 71 中 58；**只被 `eval_vlm_bbox_ensemble_r799.py` / `eval_vlm_bbox_expand56_r800.py` 读取** | 🟡 只评测未接入 | 两个 eval 脚本；全仓 grep 无其它 import；`vlm_bbox_pilot15_r798/`、`vlm_bbox_expand56_r800/v3_part*.json` |
| 3 | 规则/政策 | 生产链路用旧 `risk_rules`/agents；`risk_policy_gate.evaluate_candidate` 只在 `autonomous_risk_orchestrator`（影子）与 tests/scripts 被调用；r788 的 `_candidate` 只按 status/auto_allowed/GAP 白名单 | 🔴 未接入 r788 | `risk_policy_gate.py:282`；`autonomous_risk_orchestrator.py:822`；`mainpath_orchestrator_r788.py:83-124` |
| 4 | 复核/人审 | **生产**：`EventStore + HumanReviewLoop + GUI` 完整可用。**r788**：`self._queue` 只在内存，`enqueue` 仅追加 list；进程退出即消失 | 🔴 断点（本次已用桥接原型验证） | `mainpath_orchestrator_r788.py:236-270`；`server.py:549`；`human_review_loop.py:138` |
| 5 | 告警/防抖 | r788 内存 streak + `AlertEscalationManager` + `RecordingNotifier`（mock，不联网/不发微信）；`tick()` 无任何调用者 → 提醒/升级永远不会发生；告警不进 EventStore、不进 GUI | 🔴 stub/未接入 | `alert_escalation.py:3,157`；`mainpath_orchestrator_r788.py:279`；全仓无 `alert_manager.tick` |
| 6 | 证据账本 | r788：内存 `EvidenceLedger`（hash chain、verify、runtime rollback 都真实可用）；`ShadowEvidenceStore` 可落盘但 r788 不用它；GUI `/api/rollback` 是**策略版本回滚**，不是证据回滚 | 🟡 内存可跑/未落盘 | `mainpath_orchestrator_r788.py:143,302`；`shadow_evidence_store.py:39,162`；`server.py:872`；r806 验证 append_run 可落盘（§6） |
| 7 | GUI | 生产链路完整：`/api/analyze`→events→review-queue→review/undo；**r788 所有产物对 GUI 不可见**；GUI 没有证据账本/bbox 视图 | 🟡 只对旧链生效 | `server.py:381,549,576`；`ui/index.html:1594,1634`；全仓无 `mainpath_orchestrator` 的 server import |

### 2.1 规则层分叉（本次新发现的硬数字，71 张）

用未接线的纯函数 `judge_risks(item)` 对 71 条 v2 盲评产物逐条重算，与 r799 的 r788 路由对照：

| VLM status | r788 路由 | judge_risks 路由 | 条数 |
|---|---|---|---:|
| yes (12) | auto_candidate | auto_candidate | 12 |
| partial (29) | human_review_required | **auto_candidate** | **27** |
| partial (29) | human_review_required | abstain | 2 |
| no (30) | no_candidate | auto_candidate(空 risk_types，等价 no_candidate) | 30 |

- **分歧 29/71（全部落在 partial）**。若按 `judge_risks` 口径，auto 候选会从 12 变 39，人审从 29 变 2（abstain 2）。
- 这不是说 judge 对或 r788 错：`judge_risks` 零测试、零调用，且 r788 的保守口径是 r799 记录在案的有意选择。**问题是两套口径并存、没有唯一事实源**，谁的数字被引用取决于跑哪条路径。
- 本 10 张小跑里：3 张 yes 两者一致；4 张 partial 被 r788 送人审、被 judge 判 auto（`risk_022, extheat_013, risk_049, commons_323`）；3 张 no 一致。已作为 advisory 字段写进导出 finding 的 `evidence_chain`，**不参与路由**。

## 3. 断点清单（按影响排序）

### P0-1　r788 人审队列/账本停留在内存，EventStore→HumanReviewLoop→GUI 无桥
- 证据：`mainpath_orchestrator_r788.py:4-6` 自述 “No model, network, UI, server, or production finding store is called”；queue 只在 `:262-270` list；`server.py:143-145` 只把 `EventStore+HumanReviewLoop` 绑在 `/api/analyze`。
- 影响：VLM v2/bbox 的优化结果**用户/复核员在 GUI 里完全看不到**；r788 的人审队列与生产事件库是两套互不相通的 pending 系统；`mpq-*` 与 `evt_*` 无映射。
- r806 处理：**选为“最小断点”**，给出 `flow_bridge_r806.py`，10 张真产物导出后 `/api/events/review-queue` 返回 4 条（§5/§6）。**未改主线，需 lead 决定是否合入。**

### P0-2　bbox 只评测未接入；r799 回放还丢了 confidence/evidence
- 证据：仅 `scripts/eval_vlm_bbox_ensemble_r799.py`、`scripts/eval_vlm_bbox_expand56_r800.py` 引用 bbox 文件；`mainpath_orchestrator_r788.py:340-365` 的 `holdout_r785_frames` 只读 4 列 CSV，`evidence` 只有 `{sample_id,prediction_status}`，`confidence=None`。
- 影响：bbox 的 mAP 进展**对下游 0 影响**；复核员看不到框/几何；ledger 的 `evidence_sha256` 只锁住一个 sample_id+status，无法追溯到 VLM 原文/置信度/bbox 产物。
- r806 处理：脚本从 `ds_part*_predictions_v2.json` 读全字段，并把 bbox 框 + 几何 + 两级 artifact sha256 一起塞进 candidate.evidence；ledger 的 `evidence_sha256` 因此能锁住 81 个框与 VLM 原文（每图 evidence hash 见 `run_10.json:stills.per_frame`）。仍是 advisory 证据，不是规则事实。

### P0-3　规则/政策层与 r788 分叉（29/71 不一致），无唯一路由事实源
- 证据：见 §2.1；`risk_judge_mainpath.py:161` 零调用零测试；`risk_policy_gate` 只接在影子 `autonomous_risk_orchestrator`；r788 `_candidate` 自写路由。
- 影响：r799 的 “auto 12 / 人审 29 / 静默漏 9” 只是 **r788 口径**；若主线以为用的是 r746/r783 规则层，会得到不同候选集（39 auto）。这会直接影响 fp-gate/risk-recall 两个 area 的目标口径。
- 建议：lead 先裁决“r788 保守口径”是否为唯一主线口径；然后把另一套要么接上、要么标 deprecated。r806 不擅自改路由。

### P1-4　告警只有 mock、无人 tick、与账本无正式外键
- 证据：`RecordingNotifier` mock（`alert_escalation.py:3,27`）；`tick()` 全仓无调用 → 首次提醒/升级不触发；r788 只传 `ingest_frame`；ledger record 在 `ingest_frame` **之前** append，因此 `record.alert_candidate` 里**没有 alert_id/delivery**（r806 实测 `ledger_record_carries_alert_id=false`），只能靠 `alert.source_record_hash == frame record_hash` 关联；告警不进 EventStore/GUI。
- 影响：防抖→告警只是“内存里有 ALERT-0001 pending_ack”，不是可送达/可跟踪/可确认的告警；r799 的 0 alert 是单帧构造结果，不能当召回/误报证据。

### P1-5　证据账本只在内存；GUI 的“回滚”不是证据回滚
- 证据：r788 用 `EvidenceLedger`（内存）；`ShadowEvidenceStore`（`shadow_evidence_store.py:39`，append_run:162、rollback_to:228）只被 `scripts/shadow_e2e_loop_r759.py` 使用；`server.py:872` 的 `/api/rollback` 调 `self_evolution.rollback_strategy`。
- 影响：进程退出账本即失；GUI 上没有任何证据账本/回滚入口；用户说“回滚”时要区分是策略版本还是证据。
- r806 验证：现有 `ShadowEvidenceStore.append_run(r788_snapshot)` 可直接落盘并通过 verify（13 条、head 一致、队列 4 条），**无需改 store**；但 r788 运行时 rollback 后的 tracks/queue/alert 状态还没接到 store（store.rollback_to 只回滚 ledger）。

### P1-6　没有真实时序回放，防抖/持续帧未验证
- 证据：`holdout_r785_frames` 每图独立 track、1 帧（r799 §5）；r806 仍单帧 + **合成** 3 帧重复（extheat_004）。
- 影响：≥1FPS、真实视频 track 下的防抖触发/去重/人审抢占都未测；当前 `streak` 由人工重复帧驱动。

### P2-7　`replay_holdout_r785` 的 `replay.source` 硬编码 r787 基线路径
- 证据：`mainpath_orchestrator_r788.py:374` 写死 `vlm_mainpath_baseline_r787/predictions_r785.csv`，即使传入 v2 CSV 也不变（r799 §8.2 已记）。小但会误导血缘。

### P2-8　两套 orchestrator / 两套 store 并存
- `autonomous_risk_orchestrator.ShadowRiskOrchestrator`（接 risk_policy_gate、ShadowEvidenceStore、AlertEscalationManager，`scripts/shadow_e2e_loop_r759.py` 用它）与 `mainpath_orchestrator_r788.MainpathOrchestrator`（轻量、无 policy gate、无持久化）功能重叠；r788 不写 ShadowEvidenceStore，shadow orchestrator 也不在 server。选型/合并建议 lead 定。

### P2-9　bbox 覆盖/口径
- 71 张 holdout 中 58 张有非空 bbox（pilot15 15 张含 heat_source；expand56 v3 43 张非空、13 张零框、且仅 container）。没有 heat_source 的图不能做“热源邻近”几何；bbox 是探索性 AI 框、非用户确认 GT。

## 4. 我选的“1 个最小断点”及补丁

**断点**：`r788 human_review_queue（内存）` → `EventStore` → `HumanReviewLoop` → `GUI review-queue` 无桥；bundle 里顺手带 bbox 证据是因为没有 bbox 的复核项没有定位证据。

**可执行脚本（不改主线）**：`reports/fusion/resident_optimizer/flow_integration/flow_bridge_r806.py`

做的事（全部自包含，读写只在本目录 + 读既有产物）：
1. 读 `vlm_mainpath_v2_r788/ds_part*_predictions_v2.json` **全字段**（并核对 CSV 投影与全字段在 10 张上 0 不一致）；
2. 读 bbox：pilot15 ensemble（container+heat）优先，expand56 v3（container only；有 BOM 的 part 用 utf-8-sig）兜底；
3. join：每张算 label counts、heat×container 最小边缘 gap/归一化、重叠对、10% diag 内容器数；主框按风险类型选（flammable→最高分 heat_source；其余→最高分 container）；所有 artifact + item + 原图 sha256 进 evidence；
4. 组帧 → `MainpathOrchestrator(debounce_frames=2)` → 10 帧单帧 run；再对同一真实 auto 候选 `extheat_004` 做 **3 帧合成 track** 探针（防抖/告警接线）；再在全新实例上验证 `rollback_to(3)` 后重放 hash 一致；
5. 把 r788 的 4 条人审队列项转成 finding（`status=uncertain`、`needs_human_review`、`human_review_reason`、`evidence_chain=[VLM,bbox,rule advisory,ledger]`、`mainpath` 回链 queue/ledger/record_hash），`EventStore.import_report` 写入 **临时 root** `gui_root_r806/reports/events.sqlite3`；
6. `HumanReviewLoop.list_pending()` 断言 4 条；用 `create_app(gui_root_r806).test_client()` 读 `/api/events/review-queue`（200/4 条），再做一次**合成** confirm→queue 3→undo→queue 4 的写回烟测（非真实人工复核）；
7. 用现有 `ShadowEvidenceStore` 在 `ledger_store_r806/` 验证 r788 snapshot 可落盘/可校验；输出 `run_10.json/.md`、`run_10_ledger.json`、`run_10_findings.json`、`overlays/*.jpg`。

**主线合入建议（未执行）**：把 `finding_for_queue_item` + 导入循环抽成 `MainpathOrchestrator.export_human_review_queue(event_store, report_id_prefix)`（或 `src/mainpath_review_bridge.py`），由 server 的一个显式 `/api/mainpath/...` 或批处理脚本调用；先以 shadow 模式写 `uncertain` 事件、保持 `confirmed=False`；同时把 `replay.source` 改为传入路径。合入前请 lead 先裁 P0-3 的口径。

## 5. 10 张端到端小跑（真实读取 VLM + bbox 产物）

- 命令：`.\.venv\Scripts\python.exe reports\fusion\resident_optimizer\flow_integration\flow_bridge_r806.py`
- 时间：**630.71 ms**（不含任何模型推理；VLM/bbox 读既有产物）。分项：load 58.71 / join 25.31 / rule crosswalk 0.66 / 10 帧编排 10.60 / 合成探针 9.26 / 回滚探针 31.77 / ShadowStore 落盘 60.96 / 导出+reviewloop 60.73 / Flask test-client 193.85 / 叠图 151.04。
- 选取（先定 10 张再看路由）：`extheat_004, commons_177, labshield_055_head`（yes）; `risk_022, extheat_013, risk_049, commons_323`（partial）; `extheat_007, commons_311, commons_245`（no）。7 张 pilot15 ensemble + 3 张 expand56 v3；共 81 框。
- 结果：
  - 路由：**auto_candidate 3 / human_review_required 4 / no_candidate 3 / abstain 0**；单帧 **0 alert**（每图独立 track，预期，不代表告警能力）。
  - 4 条人审 `mpq-0001..0004` → 临时 EventStore 4 findings → `list_pending=4` → `/api/events/review-queue` **200, count=4**（queue_ids 一一对应）；合成 confirm→3→undo→4；`/api/events?review_queue=true` queue_count=4。
  - 合成 3 帧探针：`streaks=[1,2,3]`、`triggered=[false,true,false]`、`ALERT-0001 pending_ack`（risk_types=flammable_near_heat+spill_or_obstruction），`source_record_hash == 触发帧 record_hash`（`53aadf4c…`），第 3 帧去重 `seen_count=2`，`notifications_sent=0`（mock）。
  - 账本：10 帧 ledger head `501952a5…`；+3 探针后 13 条 head `8f9879c6…`，verify ok；`rollback_to(3)` kept 4/removed 9、runtime_state_rewound、重放 9 帧 hash 与原始逐项一致、final head 一致；同一输入连跑两次 head 相同（evidence 内不放 wall-clock）。
  - `ShadowEvidenceStore.append_run(snapshot)`：ledger added 13 / queue added 4，`verify_ledger ok n=13`、`verify_audit ok`、重载队列 4。
  - 叠图 `overlays/*.jpg`（10 张，蓝=container、橙=heat_source）已肉眼抽查 `extheat_004`/`commons_323`，框与原图对齐。
- 已知卡点/没做的事：
  - 没有真实 VLM 调用/延迟/吞吐，也没有 bbox 推理；总耗时只是“读产物+桥接+GUI API”耗时，**不是 FPS**。
  - 合成探针/合成 confirm 都不是真实视频时序、真实人工复核；无真实通知。
  - 4 条人审是 r788 保守口径；r806 没有改任何路由决策。

## 6. 复现与产物

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe reports\fusion\resident_optimizer\flow_integration\flow_bridge_r806.py
# 输出末尾 ok=true；回归：pytest tests/test_mainpath_orchestrator_r788.py tests/test_review_loop_r788.py -q → 16 passed
```

| 文件 | 内容 |
|---|---|
| `flow_bridge_r806.py` | 可执行桥接原型（读 VLM+bbox → r788 → 临时 EventStore → review loop → GUI test client） |
| `run_10.json` | 机器可读：路由/耗时/探针/回滚/持久化/导出/GUI/全 71 规则对照 |
| `run_10.md` | 10 张小跑简报 |
| `run_10_ledger.json` | 13 条 ledger 全文（~172KB） |
| `run_10_findings.json` | 4 条导出 finding（含 evidence_chain） |
| `overlays/*.jpg` | 10 张叠框图 |
| `gui_root_r806/` | 临时 GUI root + `reports/events.sqlite3`（不是活库） |
| `ledger_store_r806/` | ShadowEvidenceStore 落盘（ledger 13 条 + queue 4 条） |

## 7. 边界（不许越过）

- 所有数字 **not acceptance**；10 张来自 r785 holdout（非独立 test，也不是随机抽样）；pilot15 权重在同一集上选过 → 探索性；expand56 v3 是 AI 框、未用户确认；bbox 不是 GT。
- 未做精度/漏报/误报评估；不改优先级/阈值/路由；不写 `confirmed`；不真实通知；不碰活服务；不 commit。
- 本文件是“当前状态 + 证据”，不是对任何 area 精度的背书。
