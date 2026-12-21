# RETRO_DRAFT_B — 系统端到端流程 / 架构 / 状态机

> 平行草稿 B（只写本文件，不改代码、不 commit、不删数据）。
> 快照：2026-12-22 00:40 CST 之后的实际工作区；`git HEAD = 2edce92`，分支 `1221night`（00:39:18 提交）。所有描述以 r896 第二轮修复后的源码为准，而不是 r883/r884 旧报告里的「未接」。
> 证据来源：`README.md`、`docs/AGENT_ARCHITECTURE.md`、`reports/fusion/qa/WIRING_MAINPATH_r884.md`、`PROFILES_WIRING_r893.md`、`UI_WAVE2_r892.md`、`MODEL_ACCESS_r873.md`、`RETRO_PROCESS_r896.md` §3、`CODE_AUDIT_r896_MASTER.md` 及各 `FIX_*_r896.md`；并逐段核对了 `app/server.py`、`src/pipeline.py`、`src/mainpath_wiring_r884.py`、`src/dispatcher_llm_r884.py`、`src/human_review_loop.py`、`src/events.py`、`src/self_evolution.py` 等源码。脱敏：无 key/token/学号/姓名/内网地址。

**读表约定**：`默认` = 不设环境变量、不改配置就会发生；`可选` = 需开关/配置/显式入参才发生；`未接/离线` = 代码仓库里存在，但 `/api/analyze`、`/api/events` 等在线路由不调用它，只出现在 scripts/tests/离线评测里。不要把可选项当默认。

---

## 0. 先给六句话

1. 在线主链**不是三个 LLM Agent 投票**。默认只有一次「感知 VLM」调用（`agents.perception.use_llm=true` + `combined_precheck=true`）；风险分析、证据复核、仲裁都是确定性代码（`agents.analysis.use_llm=false`、`agents.review.use_llm=false`；当前策略 `configs/strategy_current.json` = `v0.9-rules-fast`，`evaluation_status=pending_api_evaluation`）。
2. `/api/analyze` 的顺序是：**校验 → 预算门 → PIPELINE_POOL.analyze → PPE 豁免 → coverage gate → wire_analysis（失败兜底/判官三态/routing/告警防抖/webhook）→ usage→cost → 落盘 JSON/MD → 哈希账本 → `import_report` 进 events**。
3. 「自动候选」永远不是「已确认」：`auto_candidate` 不改 `status`、不写 `confirmed`；判官给出 `auto_confirm=false`。告警候选状态是 `pending_human_confirmation`、`shadow_only=true`。只有人工复核才把事件改成 `confirmed/rejected/resolved`。
4. 默认 `human_review_enabled=true`；关掉后 `human_review_required` 帧变 `record_only`（只记录、不入队、不告警、**不**升 auto），复核队列返回空。
5. **视频 `/api/video/analyze` 与监控流 `/api/stream/*` 不在上述主链里**：不走 r884 判官/防抖/events/ledger/PDF，只存在内存 job + `runs/video_r892`、`runs/stream_r892`；所以视频也不进「分析记录」。
6. 闭环是：人审（confirm/reject/change-types/note/resolve/undo）→ 反馈 case + 策略草案（可同步 experience 数据集）→ 开发集闸门 `dev_metrics.accepted=true` + 确认人 → `/api/promote`；`/api/rollback` 只回退**曾经生效**的版本，未生效的反馈草案走「撤回」（withdrawn）。

---

## 1. 全系统一张图（ASCII）

```text
┌──────────────────────── 浏览器 ui/index.html（12 个 tab）────────────────────────┐
│ 场景分析 / 分析过程 / 监控流 / 分析报告 / 分析记录 / 事件复核 /                   │
│ 试剂登记 / 模型评测 / 框选纠错 / 纠错反馈 / 策略版本 / 模型设置                    │
└───────────────────────────────────┬─────────────────────────────────────────────┘
                                    │ HTTP (Flask create_app, app/server.py)
┌───────────────────────────────────▼─────────────────────────────────────────────┐
│ /api/analyze (单图=1帧；视频走 /api/video/analyze 1FPS)                           │
│ /api/events*  /api/feedback /api/promote /api/rollback /api/preferences           │
│ /api/profiles /api/settings /api/cost/summary /api/benchmark/* /api/report*       │
│ /api/stream/*  (probe/snapshot/start/stop)   /api/fusion_sources  /api/twin       │
└──────┬──────────────────────────────┬──────────────────────────┬────────────────┘
       │ 预算门前置(start_execution   │  PIPELINE_POOL.analyze    │  视频/流：daemon 线程
       │  + check_budget → 402)       │                           │  内存 job + runs/*（不走主链）
       ▼                              ▼                           ▼
┌──────────────────────── src/pipeline.py : SafetyAnalysisPipeline ─────────────────┐
│ 1 _resolve_inputs：图片 1 帧；视频均匀抽帧 max_video_frames=4                      │
│ 2 _recognize_frame_items（ThreadPoolExecutor 4 路，mock 走串行）：                 │
│     YOLO 物品 / OCR 标签 / VLM 物品 / 化学相(可选) → fuse_lab_items 几何融合        │
│ 3 _analyze_frame（每帧）：                                                         │
│     PerceptionAgent(combined_precheck) → facts(items/relations/spills/            │
│       obstructions/ppe_checks/reagent_checks/zones…)，工具 crop/OCR 按需回填       │
│     facts → risk_rules.evaluate_risk → 规则候选 (7 类视觉风险, severity/confidence) │
│     RiskAnalysisAgent（默认不调模型，只走规则候选）                                 │
│     EvidenceReviewAgent（默认确定性；可选 LLM 只能降级/驳回）                       │
│     arbitrate_findings（规则 vs 复核意见 → 最终 status + arbitration 审计）         │
│     evidence_rules.apply_rules（默认只开 R1/R2，只降不升）                          │
│     可选：ppe_zoom / SAFETY_RECHECK / SAFETY_FOCUSED_DS_REVIEW                      │
│ 4 _temporal_fuse 跨帧；可选 sensor_fusion.fuse_events(visual, sensor)              │
│ 5 AnalysisReport → _save_report：<sample_id>_report.json + .md                     │
└─────────────────────────────────┬────────────────────────────────────────────────┘
                                  ▼  回到 server 的「后处理」段
     ① apply_ppe_exemption_to_findings(high_risk_experiment)   ② apply_coverage_to_findings
     ③ wire_analysis：analysis_failed 伪 finding（非 mock + analysis_errors）
        → judge_and_annotate（risk_judge_mainpath.judge_risks + 在线门）→ frame_decision
        → human_review_enabled=false 时 human→record_only
        → AlertDebouncer（仅 auto_candidate；默认每次上传独立 scope；独立新帧才计数）
        → alert_triggered 且 notify_enabled → AsyncNotifier → webhook（仅摘要）
     ④ _r893_attach_online_cost（usage→cost_ledger；无 usage=null 不编 0）
     ⑤ 写最终 JSON；重渲染 Markdown；append_run_evidence 追加哈希链
     ⑥ event_store.import_report → events.sqlite3
                                  ▼
  人工复核 /api/events/<id>/review → 事件状态 + 反馈 case + 策略草案 (+experience)
        → /api/promote（需 dev_metrics.accepted=true + 确认人） → /api/rollback（仅历史生效版）
```

**同一张图的「离线研究侧」**（不进在线主链）：`bbox_fusion.fuse_sources`（多路 bbox 并集/WBF，仅 scripts 评测）、`bbox_methods_r871`（GT v2、SoM/网格）、`e2e_union_zoom_r834`（风险 union+zoom 回溯）、`mainpath_orchestrator_r788` + `alert_escalation`（回放/升级状态机）、`autonomous_risk_shadow` / `abstention_confidence_gate` / `facts_v2_guard` → `fact_candidate_gateway` → `facts_v2_rule_adapter`、`extended_hazard_policy`。它们有单元测试，但没有被 `/api/analyze` 直接调用。

---

## 2. 分层与文件地图

| 层 | 文件（关键函数/类） | 职责 | 在线主链？ |
|---|---|---|---|
| 入口/API | `app/server.py::create_app`、`api_analyze`、`api_event_review`、`api_promote`、`api_rollback`、`api_preferences_*`、`api_video_*`、`api_stream_*` | 所有 HTTP 路由、后处理、落盘、错误人话化 | ✅ |
| 流水线 | `src/pipeline.py::SafetyAnalysisPipeline.analyze/_analyze_frame/_recognize_frame_items/_temporal_fuse/_render_markdown` | 帧级感知→规则→复核→仲裁→报告 | ✅ |
| 感知/复核 | `src/agents.py::PerceptionAgent/RiskAnalysisAgent/EvidenceReviewAgent/BaselineAnalyzer` | 提示词与模型/规则阶段；`_facts_from_result` 归一事实 | ✅（默认仅 Perception 调模型） |
| 风险规则 | `src/risk_rules.py::evaluate_risk`、`arbitrate_findings` | 7 类视觉风险候选、等级、证据链、仲裁审计 | ✅ |
| 证据规则 | `src/evidence_rules.py::apply_rules`（R1/R2） | 「规范操作/可能是水渍反光」→ 降 uncertain | ✅ |
| 后处理 | `src/ppe_exemption_policy.py`、`src/risk_coverage_policy.py`、`src/mainpath_wiring_r884.py` | PPE 豁免、coverage gate、判官三态、失败兜底、防抖、通知、run 账本 | ✅ |
| 判官 | `src/risk_judge_mainpath.py::judge_risks`、`CORE7` | 纯函数规则判官（无 I/O、无模型）；auto_candidate 只是路由标签 | ✅（r884 起） |
| 模型调度 | `src/llm.py::get_llm`、`src/dispatcher_llm_r884.py`、`src/model_dispatcher_r880.py` | 候选构造、策略、失败降级、routing_log、usage | ✅ 默认 `DispatcherLLM` |
| 模型档案 | `src/model_profiles_r888.py` | 多 API Key/多模型档案、tasks 用途、Key 脱敏、ACL | ✅（risk 用途进调度候选） |
| 预算 | `src/cost_tracker_r885.py`、`src/preferences_r885.py` | 单次预算、价格表估算、台账、偏好读写 | ✅ |
| 存储 | `src/events.py`、`src/human_review_loop.py`、`src/shadow_evidence_store.py`、`src/report_pdf_r875.py` | events.sqlite3、人审、哈希链账本、记录索引/PDF | ✅ |
| 告警/通知 | `src/mainpath_wiring_r884.py::AlertDebouncer`、`src/notifier_r885.py::AsyncNotifier` | 连续 auto 帧去抖、可选摘要 webhook | ✅（通知需偏好开启） |
| 视频/流 | `src/video_analyzer_r876.py`、`src/stream_ingest_r876.py` | 1FPS 视频/流采样、逐帧分析、时间线 | ⚠️ 独立分支，不走判官/events |
| 自进化 | `src/self_evolution.py`、`src/feedback_tuning_r891.py`、`src/experience_dataset.py` | 反馈→草案→闸门→晋升/回滚；统计/示例/阈值建议 | ✅ 人审后 |
| 离线原型 | `mainpath_orchestrator_r788.py`、`autonomous_risk_orchestrator.py`、`autonomous_risk_shadow.py`、`abstention_confidence_gate.py`、`facts_v2_guard.py`、`fact_candidate_gateway.py`、`extended_hazard_policy.py`、`alert_escalation.py`、`streaming.py`、`job_runtime_r882.py`、`twin.py`（仅 `/api/twin` 演示） | 仅 scripts/tests/离线评测/演示 | ❌（`twin` 仅 `/api/twin`） |

---

## 3. 端到端主链（逐段）

### 3.1 请求进入 `/api/analyze`

- `multipart/form-data`：`file` 必填；后缀必须 ∈ `IMAGE_SUFFIXES`（jpg/jpeg/png/webp/bmp/gif/tif/tiff）∪ `VIDEO_SUFFIXES`（mp4/mov/avi/mkv/webm）。`MAX_CONTENT_LENGTH=64MB`。
- 其它表单字段：`scenario`（默认 `chemistry_lab`）、`mock`、`high_risk_experiment`（仅 `true/1/yes/on` 算 high；缺省 = unknown → PPE 缺失被豁免）、`observed_at`（≤100 字符、无控制符）、`sensor_events`（JSON 数组或含该键对象，≤1000 条）、`camera_id`（≤120 字符、无控制符；缺省 = 每次上传独立 scope）、消融开关 `no_rules/no_memory/no_review/no_agent_tools`。
- 文件名治理：`normalize_sample_stem` 把空格/括号/# 归一为 `_`，限 80 字符；`sample_id` 用它，落盘 `reports/uploads/<stamp>/<sample>.<ext>` 与 `reports/sessions/<stamp>_<sample>/`；原始名存 `original_filename`（r884 P1-4）。
- **预算前门**（r896 CT-01）：非 mock 时先 `start_execution()` + `_ct01_gate(tracker)`；预算/单价未知 → HTTP 402 `budget_exhausted`，**尚未调用任何模型**。`_ct01_install_budget_llm` 再包一层 `analyze_images/analyze_image/complete_json`，每个顶层请求前 gate、成功后立刻记 usage（depth 防重复）。预算在分析中途触顶 → `BudgetExhausted` → 响应 402 或（在 pipeline 内部时）`blocked` → 走 `analysis_failed` 通道（见 §4）。
- 调 `app.config["PIPELINE_POOL"].analyze(saved, project_root, strategy_path=configs/strategy_current.json, scenario, output_dir, force_mock, ablation, sensor_events, timestamp=observed_at)`。异常映射：`PoolTimeoutError/PoolCapacityError/PoolClosedError → 503 busy`；`ValueError → 400`；`BudgetExhausted → 402`；`Exception → 500 internal`（英文堆栈只进日志）。

### 3.2 预处理：YOLO / OCR / VLM 物品 / 化学相

- `_resolve_inputs`：图片 1 帧（t=0）；旧 `/api/analyze` 对视频用 `VideoFrameExtractor(max_video_frames=4)` 均匀抽帧；**GUI 选视频会改走 `/api/video/analyze`（真正的 1FPS 路径，见 §7）**。
- `_recognize_frame_items`：非 mock 且词表存在时，4 线程并行 `_yolo_items`、`_ocr_reagents`、`_vlm_items`、`_detect_process_states`（HeinSight 化学相，`chem_phase_detector.available` 才生效），最后 `fuse_lab_items` 做几何融合、保留同类多实例。缺词表/缺权重时返回空 + note，不中断主链。
- 物品事实进入两处：注入感知提示词（`render_prompt_block`）、以及 `registry.set_object_results` 给工具用；试剂登记表（`memory/lab_inventory.json`）生成 `inventory_block` 注入提示。OCR 置信度有下限、VLM 自报试剂名一律 `vlm_unconfirmed`（r896 修）。
- 化学相检测默认只作描述线索，不当作试剂名。

### 3.3 facts 与「事实—规则」桥

- `PerceptionAgent._run_combined`（`combined_precheck=true`，默认）：一次结构化 VLM 调用产出 `items/relations/spills/obstructions/ppe_checks/reagent_checks/zones/scene_description` 等；`_facts_from_result` 把 `ppe_precheck/reagent_precheck/people/containers` 等别名归一；非法 `confidence`/`check_type` 归 0/invalid 并记 `validation_error`（不能当「已核实事实」）。
- 工具（`ToolRegistry`，`max_tool_rounds=1`）：当事实缺失/置信不足、疑似障碍/易燃/试剂标签 → 追加预检（`_inspect_missing/_inspect_obstruction/_inspect_flammable/_inspect_ppe_zoom/_repair_confidence`），结果 `_merge_facts_after_tool` 合并（r896 A-01：按身份合并，**不能清掉已 confirmed 的既有结论**）。多图工具复核走 `DispatcherLLM._direct_multi_image`（整图+裁剪图，直连当前策略允许的第一个候选，不降级；local_only 下不会偷用云端）。
- **离线**的事实门（不在 `/api/analyze`）：`facts_v2_guard.guard_facts_response`（证据/标签/flags 校验，裸对象不得 ok）→ `fact_candidate_gateway.gate_fact_candidates`（route/triage，强候选/冲突）→ `facts_v2_rule_adapter` → 规则；`extended_hazard_policy`（危害字段三态）由 tests/scripts 驱动，online 未接。
- 规则侧：`evaluate_risk(facts)`（`risk_rules.py`）用 items/relations/ppe_checks/reagent_checks/spills/obstructions 等生成候选；`_is_heat`/`_is_flammable` 等有否定句处理、GHS 关联、bbox 邻近、库存整名匹配；每条带 `status/severity/confidence/evidence/rule_ids/rule_facts/evidence_chain`。

### 3.4 规则 → 复核 → 仲裁 → 证据规则

- `RiskAnalysisAgent.run(perception)`：`use_rules/use_memory/use_risk_rules` 均为默认 true；`analysis.use_llm=false` 时**不调模型**，直接返回规则候选（如开 LLM，只能补 `recommendation`，状态/等级/置信/证据链以规则为准）。
- `EvidenceReviewAgent`：`use_review_agent=true` 默认启用「确定性复核」；`review.use_llm=false` 只是不调复核模型；阈值 `review.min_confidence=0.45`、`min_evidence_len=8`。模型复核只能 `downgrade/reject`，不能把 uncertain/rejected 升回 confirmed。
- `arbitrate_findings`：规则候选 + 复核意见 → 最终 status、`arbitration{input, review_opinion, selected_source, reason}`；无法裁定保持 uncertain（`tie_break=uncertain`）。
- `evidence_rules.apply_rules`：默认 R1（规范加热）/R2（水渍/反光弱迹象）降级为 uncertain 并写 `post_arbitration_audit`；R3–R5 在 `strategy.agents.review.evidence_rules` 显式列出才开；rejected 不会被降级复活。
- 可选、默认关：`SAFETY_RECHECK`（证据复审）、`SAFETY_PPE_ZOOM`/`strategy.agents.perception.ppe_zoom`（头部裁剪 + 检测器否决）、`SAFETY_FOCUSED_DS_REVIEW`。
- 跨帧：`_temporal_fuse` 按签名/场景差聚类去重、按不同画面数算持续性。传感器：`_resolve_sensor_events` 支持请求入参、pipeline 构造参数、或 `reports/sensor_events.json` 文件（按 sample_id + 时间窗过滤，默认无事件就不融合）；有则 `sensor_fusion.fuse_events(visual_events, sensor_rows)` 生成 `observed_facts/inferred_risks`（`gas_exposure/overheating/temperature_rising/sensor_high_alarm/visual_inferred_risk`），附加成 finding。

### 3.5 服务端后处理（决定最终结论的一层）

1. **PPE 豁免** `apply_ppe_exemption_to_findings(findings, experiment_risk_level)`：只有 `high_risk_experiment=true` 才保留 `ppe_missing`；否则删除该 finding 并重算 `summary`，写 `ppe_exemption_policy`、`ppe_exempted_findings`。**AI 不能自己把实验标成 high**。
2. **coverage gate** `apply_coverage_to_findings`：`risk_coverage_policy_r778.json`——`reagent_management` covered；`flammable_near_heat/spill_or_obstruction/packaging_damage` covered_weak（仍可 auto）；`ppe_missing` policy_waived；**`food_or_drink`/`container_bulging` 是 coverage_gap**（auto_decision_allowed=false、needs_human_review=true、写入 `coverage_gap_findings`）；未知类型 unmapped 同样强人审。不删 finding。
3. **`wire_analysis`**（`mainpath_wiring_r884.py`）：
   - 非 mock 且 `analysis_errors` 非空 → 追加 `analysis_failed` 伪 finding（`severity=high,status=uncertain,confidence=0,needs_human_review=true,coverage_gap=false,auto_decision_allowed=false`）；幂等。pipeline 也先加一条精简版（供 CLI），server 用权威版补全字段。**失败绝不等于「未发现风险」**。
   - `judge_and_annotate`：对每条 finding 先排除 `rejected→suppressed` 与 `analysis_failed→human`；其余拼 claim → 一次 `judge_risks`（纯规则，无模型）；结合在线门 `_gate_reasons`（coverage_gap / needs_human_review / status≠confirmed / auto_decision_allowed≠true / uncertain / warning）→ 每条写 `frame_decision/decision_reasons/judge_decision/judge_reasons`，强制 `auto_confirm=false, confirmed=false`。顶层任一 human→human_review_required；否则任一 auto→auto_candidate；否则 no_candidate。`mock` 全部 human（`mock_simulated_output_not_confirmable`）。
   - `mock`：不调用判官、不改 upstream `needs_human_review`；`mode=mock` 时全部 human，`llm_unconfigured` 标志仅在「无 key 且非 explicit mock」时为 true。
   - `human_review_enabled=false`（偏好或 `SAFETY_HUMAN_REVIEW_ENABLED=0`）：human→`record_only`，`needs_human_review=false`，`mainpath.human_review_gate` 记录原决策；`pending_review=0`、队列空。
   - **routing**：`payload["routing"]` + 每条 finding 的 compact routing；`mainpath`、`summary.decision` 同步。
4. **AlertDebouncer**：仅 `decision==auto_candidate` 且非 mock。默认阈值 2 帧（偏好 `alert_debounce_frames`，1–10；`high_risk_immediate=true` 时 auto 且 severity=high 只需 1 帧）。非 auto 帧重置 streak（仅该 camera 已有状态时写盘）。达到阈值→写 `reports/alerts_r884/alerts.jsonl` 一条 `alert_id=ALERT-<sha1[:12]>`，状态 `pending_human_confirmation`，`shadow_only=true`。
5. **通知**：只有在 `alert_triggered` **且** `prefs.notify_enabled=true` 时才把摘要提交 `AsyncNotifier`（daemon 线程、队列 100、默认 3s 超时、不跟随重定向）；结果（ok/status/http_status/host）回写 `alerts.jsonl` 的 `notification` 字段并追加 `notifications.jsonl`。webhook URL 不回显/不落日志。默认 `notify_enabled=false`，`notify_webhook=""`。
6. **usage→cost**：`_r893_attach_online_cost` 读 `payload.config.dispatch.usage_log`，逐条 `CostTracker.record` → `reports/cost_ledger_r885.jsonl`，返回 `usage / est_cost_usd / cost{execution_id, records, cost_complete, unknown_price_calls…}`。拿不到 usage → `est_cost_usd=null`，不记 0。未知单价 → 只记 token、`est_cost_usd=null`、`cost_complete=false`。
7. **落盘**：`reports/sessions/<stamp>_<sample>/<sample>_report.json`（原子 tmp.replace），随后用最终 payload 重渲染 `<sample>_report.md`（r884 P1-1：豁免/coverage/判官后的 JSON 与 MD 一致）；`capture_hash` 写 `content_hash` 传给防抖。
8. **哈希账本** `review_ledger.evidence_store`（`reports/review_ledger/ledger.jsonl`，与 ShadowEvidenceStore 同一哈希链）：`build_run_record` → `append_run_evidence` 一条 `record_type=analysis_run_r884`；失败不阻断报告（`payload.evidence_ledger={ok:false,error}`）。
9. **事件库**：`event_store.import_report(payload, report_id)` → `reports/events.sqlite3`；event_id = `evt_` + uuid5(report_id+finding 身份)。已复核事件不被覆盖；finding 身份变化会抛「已复核事件身份发生变化」。
10. 响应 `ok=true` 后加 `report_id`、`report_dir`、`event_count`；`pending_review` 按 `human_review_enabled` 计数；`summary.analysis_failed` 等。

**一次 `/api/analyze` 的响应字段（可作为 API 契约读）**：`ok, report_id, report_dir, sample_id, mode, findings[], analysis_errors[], analysis_failed, simulated, llm_unconfigured, decision, frame_decision, decision_reasons, routing{model_used, configured_model, calls, attempts_total, fallback_used, fallback, failed_calls, candidate_order, routing_log, …}, mainpath{schema, decision, reasons, counts, judge, human_review_gate, human_review_enabled, preferences, debounce_scope, alert, alert_candidate_after_debounce, alert_triggered_this_frame, confirmed:false, auto_confirm:false, shadow_alert_only:true}, usage, est_cost_usd, cost, evidence_ledger, pending_review, summary{total, effective, by_status, by_severity, high_risk, needs_human_review, pending_review, decision, coverage_gap_count, auto_decision_allowed_count, analysis_failed…}, ppe_exemption_policy, ppe_exempted_findings, coverage_gap_findings, high_risk_experiment, experiment_risk_level, traces[], lab_items, incompatibility, config{strategy_version, ablation, model, dispatch, risk_facts, rule_findings…}`。
（`findings[]` 内还有：`risk_type, severity, confidence, evidence, location, status, source, rule_ids, rule_id, rule_facts, evidence_chain, needs_human_review, human_review_reason, auto_decision_allowed, coverage_status, coverage_gap, frame_decision, decision_reasons, judge_decision, judge_reasons, routing, arbitration, ppe_exemption_reason, …`）

---

## 4. 硬门总表（每一道防什么错误）

| 硬门 | 位置 | 防什么错误 |
|---|---|---|
| 后缀白名单 + 64MB `MAX_CONTENT_LENGTH` | `server.py` `ALLOWED_SUFFIXES`；`app.config` | 上传非图像/视频/超限文件；不让解析器吃任意文件 |
| `observed_at`/`sensor_events`/`camera_id` 格式校验（长度/控制符/类型/≤1000） | `api_analyze` | 注入控制字符、畸形传感器数据、超长 key |
| 一次请求一次 `start_execution` + 预算前门/逐调用 gate；未知单价 fail-closed | `_ct01_gate`、`BudgetExhausted` | 不设上限烧钱；预算已用尽/价格未知仍继续调用模型。**残余**：并发 workers 可有 ≤ workers−1 的 overshoot |
| `SAFETY_MODEL_DISPATCH` 默认开，`=0` 才旧单模型直连 | `dispatcher_enabled`、`llm.get_llm` | 调度回滚路径；默认不让失败被静默成空 findings |
| 候选顺序 + 去重 + 无 key 剔除（非本机） | `build_candidate_backends` | 同端点重复调用；把无 key 配置当候选导致误报「模型失败」；漏掉 profiles |
| `local_only` 必须 `kind=local` **且** host 是 loopback/unspecified（`_is_local_url`） | `model_dispatcher_r880.candidates`、`dispatcher_llm` | 云模型/伪装成 127.x 的公网域名收到照片 |
| `SAFETY_MODEL_DISPATCH_POLICY` 非法值抛 ValueError | `normalize_policy` | 静默回退 `auto`（云端优先）导致隐私策略失效 |
| 多图直连必须取 `dispatcher.candidates().selected[0]` | `_pick_multi_image_backend` | 整图+裁剪图绕过 local_only/api_only |
| VLM `confidence` 必须有限数值且 0–1；`check_type` 白名单 | `agents._valid_confidence/_precheck_rows` | NaN/字符串/true/100 把自报字段送过阈值；非法预检当已核实 |
| 工具回填按身份合并，不清空原 facts；已 confirmed 不能被 crop 复检抹掉 | `_merge_facts_after_tool` 等（r896 A-01） | 复检一次把已确认风险「查没了」 |
| rejected 不可被复核/证据规则「降级复活」 | `EvidenceReviewAgent`、`evidence_rules.apply_rules` | 已判误报的条目被 uncertain 重新拉回队列 |
| 规则 `severity` 白名单；常数/统计 bug 修（RULES-01/02） | `risk_rules._valid_severity` 等 | 非法字符串/异常崩溃；「无明火」否定句误报 |
| 仲裁以规则结论为权威；可选 LLM 只补 recommendation；复核只能降/驳，不能升 | `arbitrate_findings`、`_fallback_verdict` | 模型改写规则状态/等级/置信/证据链；把 uncertain 升 confirmed |
| `coverage_gap`/unmapped → `auto_decision_allowed=false` + `needs_human_review=true` | `risk_coverage_policy.apply_coverage_to_findings` | 没有真实标注覆盖的类型被自动判定为风险 |
| PPE 豁免只在用户显式 `high_risk_experiment=true` 时保留 | `ppe_exemption_policy`、`api_analyze` | 不勾选就静默豁免 PPE 缺失；AI/图片不得自称高危 |
| `analysis_failed` 伪 finding（非 mock + errors） | `pipeline.analyze` + `wire_analysis` | 模型 429/超时/解析失败被报告成「风险 0 条＝安全」 |
| 判官三态 + 在线门：auto 需要 `auto_decision_allowed=True & status=confirmed & not needs_human_review`，且无 coverage_gap/uncertain/warning | `judge_and_annotate`、`_gate_reasons` | 规则置信/状态没坐实就被标自动 |
| `auto_confirm=false / confirmed=false` 恒写 | `judge_and_annotate`、`wire_analysis` | 把路由标签当确认结论 |
| mock 全部 `human_review_required`；`llm_unconfigured` 明示 | `judge_and_annotate(mock)` | 没 key 时把演示当真实结论 |
| `human_review_enabled=false` → `record_only`；不自动升 auto；队列空 | `judge_and_annotate`、`preferences_r885.apply_human_review_gate` | 关复核后被理解成自动同意 |
| 告警防抖：只 auto、需 camera scope、独立新帧、同 report 幂等、同内容哈希不重复、按 risk_types 并集连续 | `AlertDebouncer.observe`（r895/r896 PIPE-05） | 同帧/缓存/合并帧被当成连续 2 帧；不同风险类型各 1 次拼成 2 帧 |
| 上传缺省 `camera_id` → `upload:<report_id>` 独立 scope | `upload_debounce_camera`、`api_analyze` | 两张无关上传被当作同一摄像头连续 2 帧 |
| 告警通知只在 `alert_triggered && notify_enabled && webhook`；摘要字段白名单；不跟重定向 | `_enqueue_alert_notification`、`notify` | 默认偷偷发通知；泄露证据/图片/webhook 凭据 |
| `reports/alerts_r884/state.json` 原子写 + 进程内共享锁；损坏 state → 空状态（不炸主链） | `AlertDebouncer._save/_load`、`_shared_debounce_lock` | 并发丢 streak；半写状态给后续帧 |
| 预算 402；预算已耗尽/未知价 → 不调模型 | `api_analyze`、`_ct01_gate` | 继续调用花超预算 |
| 报告路径/记录 id 只允许 session roots 内，`allow_path=False`；record 读取防路径遍历（r896 S4-01） | `report_pdf_r875.load_analysis_record`、`api_analysis_record*` | 任意读本机 JSON（含 key） |
| 监控流 URL 政策：只准公网/显式 `SAFETY_STREAM_ALLOWED_HOSTS`；HTTP 路由禁止本地文件；URL 脱敏 | `stream_ingest_r876.describe_stream/_validate_stream_network` | SSRF/内网探测/任意本地视频外读；密码明文入日志/响应 |
| 视频/流帧路径必须位于 `runs/*` 下（resolve + relative_to） | `api_video_job_frame`、`api_stream_job_frame` | 路径穿越读任意文件 |
| 人审动作白名单 + reviewer 必填 + note ≤500 + 修改类型必须在注册白名单 | `HumanReviewLoop.submit` | 非法动作/匿名确认/脏 risk_type |
| 已复核事件身份不可被重新导入改写；重复 import 幂等 | `EventStore.import_report` | 重跑覆盖人工结论 |
| 证据哈希链 verify 默认不「自动治好」坏尾；rollback 先读全再原子替换（r896 W3-SH-03 / SH-02） | `shadow_evidence_store` | 篡改/坏尾被 verify 改回 ok；回滚一半不一致 |
| 策略晋升：必须 `reviewer`（可读姓名 ≤50，不能 unspecified）、版本号正则、`dev_metrics.accepted is True`，缺失/False 一律拒；`force=True` 才留痕豁免 | `api_promote`、`_validate_promotion` | 没有闸门结论或没确认人的草案悄悄生效 |
| 回滚：必须先校验再还原规则快照；失败恢复原规则 bytes；反馈草案走撤回 | `rollback_strategy`（r896 FB-03/S3-01）、`api_rollback` | 失败的回滚也把规则库改旧；把未生效草案当历史版本「回滚」 |
| 反馈调优独立 opt-in `feedback_tuning_optin`（不能拿 accuracy_optin 代替）；preview 只读不调模型，draft 不自动应用 | `feedback_tuning_r891.optin_info/run_tuning`、`api_feedback_tuning_*` | 误把「仅本机准确率估算同意」当外部模型同意；自动改提示词/阈值 |
| 经验数据集不能泄漏 test：`check_no_leakage`；`record_correction` 走同一检查 | `experience_dataset`（r896 W3-EXP-01） | 人工纠错一条 test 图就把 test 样本写进 experience |
| `prompt_templates` 同名不静默覆盖（需显式覆盖）；模板库不自动切换分析提示词 | `prompt_templates`、`api_prompt_templates*` | 丢用户提示词；以为改模板就改了在线提示词 |
| 模型档案：Key 不回显/不入日志/report；换 base_url 必须重输 Key；`.bak` 不含 key；Windows ACL 收紧 | `model_profiles_r888`、`/api/profiles*`、`api_settings_save` | 密钥泄漏/把旧 Key 带去新端点 |
| `/api/evidence/verify` 脱敏（去掉本机绝对路径）；`/api/alerts` 只读 | server | 响应泄漏本机路径 |

---

## 5. 状态机

### 5.1 finding：status 与 frame_decision 两套并存

```text
规则/复核产出 status：confirmed | uncertain | warning | rejected | simulated（+ pending/candidate/analyzed 兼容值）
        │  (PPE豁免可能删掉 ppe_missing；coverage 可把 auto_decision_allowed 置 false)
        ▼
judge_and_annotate（不再改 status）
   rejected        → frame_decision = suppressed
   analysis_failed → human_review_required
   judge auto + 在线门全过 → auto_candidate   （auto_confirm=false, confirmed=false）
   其它/门不过     → human_review_required
   不在 CORE7      → human_review_required（risk_type_outside_mainpath_core7）
   无任何 live      → no_candidate
   mock            → human_review_required (mock_not_judged)
   关人审          → human→record_only（不升 auto）
```

- 顶层 decision 聚合：任一 human → human；否则任一 auto → auto；否则 no_candidate / record_only。
- `pending_review` 与队列不是因为 status 变成 confirmed，而是因为 `needs_human_review/human_review_reason/abstain/low_confidence/confidence_*` 等 reason code（`HumanReviewLoop._reasons`）；`list_pending` 过滤 status∈{rejected,resolved} 与已复核 confirmed。
- 关人审时 `mainpath.judge` 仍会跑（规则判官是纯函数），但输出被 gate 改 record_only。

### 5.2 事件 / 人工复核（events.sqlite3）

```text
import_report（初始 status 来自 finding：confirmed/uncertain/warning/rejected/simulated…）
   │
   ├─ confirm  → status=confirmed，reviewer/reviewed_at 写；needs_human_review=false
   ├─ reject   → status=rejected，needs_human_review=false
   ├─ change-types → status=confirmed（改 risk_type；写 reviewed_risk_type(s)）
   ├─ note     → 只加 event_reviews + human_review_actions，不改状态
   ├─ resolve  → status=resolved（处置，不产生自进化 case）
   └─ undo     → 恢复 before 状态；把镜像账本/影子队列复原（r841/r896）
```

- 每次非 note 动作：`event_reviews`（review_id/action/status/reviewer/note）+ `human_review_actions`（before/after JSON，可撤销）→ `_apply_review_feedback`：`record_review_case` → `propose_strategy_version` 草案（pending_human_confirmation）→ 可选 `experience_dataset.record_correction` → `_append_mirror` 写哈希链（`review_evidence_mirror`、feedback mirror 等）→ `_mark_shadow_queue_closed`（有 `mainpath.queue_id` 才生效；在线事件通常没有 → skipped）。
- `review_queue` 查询条件：`reviewer='' AND status NOT IN ('rejected','resolved')`；`/api/events/review-queue` 走 `review_loop.list_pending` 再加 reason 过滤。
- 已有人工复核的事件，重导入不会覆盖（import_report 的 ON CONFLICT ... WHERE 无 reviewer/reviewed_at/无 review 行）。

### 5.3 告警候选（AlertDebouncer，按 camera 的请求级防抖）

```text
cam: {streak, alert_active, active_alert_id, last_report_id, last_decision, last_ts,
      high_risk_immediate, last_frame_hash, streak_risk_types}
decision=auto_candidate && 独立新帧 && 非同 report：
   types 与前序不相交 → streak=1；否则 streak+1（streak_risk_types 并集）
   required = 1 if high_risk_immediate && high_risk else alert_debounce_frames（默认 2）
   streak>=required → alert_active=True；若上一帧 False → triggered=True → 写 ALERT 记录
持续 auto：不重复触发；非 auto：streak=0，alert_active=False
```

- 状态字符串：`reset` / `accumulating` / `alert_candidate`；告警记录 `status=pending_human_confirmation`。
- 幂等/不计帧：同一 `report_id`、`independent=false`（缓存/neardup 合并）、同 `content_hash` 且 prev_streak>0 → 返回 `_unchanged`，不改 streak、不 reset。
- **粒度**：一次 `/api/analyze` 请求 = 1 帧；视频主链（旧 `/api/analyze` 多帧）只算 1 个决策；`/api/video/analyze`、`/api/stream` 完全不经过它。
- 通知状态：`notification.status` ∈ queued/accepted/ok/error/dropped/…；不阻塞分析；结果写 `alerts.jsonl` 与 `notifications.jsonl`。
- 这是最小主链；`mainpath_orchestrator_r788` 的逐 track × 逐帧回放、ack/reminder/reopen 升级状态机**未接**（`alert_escalation.py` 是 mock 原型）。

### 5.4 策略版本 / 回滚（self_evolution）

```text
反馈（/api/feedback 或人审）→ memory/cases.json case → versions/strategy_vX.Y.json 草案
   （change_log 标 pending_human_confirmation，无 dev_metrics → 缺闸门）
   → 开发集闸门：dev_metrics.accepted=true → /api/promote (reviewer 必填) → strategy_current.json
      同时合并 proposed_rules → rules/lab_safety_rules.json；写 versions/rules_vX.Y.json 快照
   → 旧 active → superseded；同一时刻只有一个 active
/api/rollback 到「曾生效」版本：先校验 → 还原 rules 快照 → promote_strategy(allow_ungated_baseline=True)；
      失败则把 rules 写回原 bytes
/api/rollback 到未生效的 feedback 草案：撤回（withdrawn）并撤回其 case，不晋升
```

- 闸门 key：`change_log[].dev_metrics.accepted`；`force=True` 才允许豁免并在 `gate_override` 留痕；`v0.9-rules-fast` 等无闸门历史基线只能走 rollback 白名单。
- 当前策略 `evaluation_status.state=pending_api_evaluation`：工程链路可运行 ≠ 已通过最终 API 风险评测/已批准。

### 5.5 影子账本与证据链（未接在线，但状态字段要认识）

- `ShadowEvidenceStore` 同一 `reports/review_ledger/ledger.jsonl`：记录带 `index/prev_hash/record_hash`；`verify_ledger` 不默认 recover 坏尾；`rollback_to` 先读全再原子替换（r896 W3-SH-02/03）；hash chain 绑定 events 库。
- `autonomous_risk_orchestrator` 的影子人审队列状态：pending/in_review/closed；`alert_escalation` 的 ack/escalated/resolved 等，都是 offline 原型（在线 `/api/events/review-queue` 不来自它）。
- `/api/evidence/verify` 是唯一在线 verify（只读、脱敏路径）；没有 GUI 账本面板。

---

## 6. 模型：profiles / roles / 预算 / local_only / usage

### 6.1 三条配置面要分清

| 入口 | 文件/接口 | 生效方式 |
|---|---|---|
| 旧「模型设置」单模型 | `.env`（`SAFETY_LLM_*`）+ `configs/llm_config.json`；`GET/POST /api/settings`、`POST /api/settings/test` | `load_llm_settings()`；环境变量优先，除非页面 `override_env`；页面覆盖 env 时需重输 Key |
| 多模型档案（r888/r892） | `configs/llm_profiles.json`（含明文 api_key，已 gitignore）；`/api/profiles*` | `tasks`：recognition / risk / orchestrator（orchestrator 默认 false）；`profiles_for("risk")` 进调度候选；benchmark 用 `profile_id` 选择 |
| 注册表 | `configs/model_registry.json` | `build_backends_from_registry(enabled 且有 key)` 追加候选 |

### 6.2 调度候选顺序（`build_candidate_backends`）

```text
1) settings_llm：当前配置模型（有 key 或是本机端点才进；否则 skipped 并标注原因）
2) llm_profile：profiles_for("risk")，enabled + 勾 risk + 有 key（或本机端点），按用户保存顺序
3) registry：enabled 且有 key 的视觉模型
去重键 (base_url 末尾斜杠归一, model)，保留最靠前者
```

- 默认 `SAFETY_MODEL_DISPATCH=1`（`DispatcherLLM`）；`=0` → 旧 `build_vision_llm()` 单模型直连（回滚开关）。
- `SAFETY_MODEL_DISPATCH_POLICY` 默认 `auto`；合法 `auto/local_only/api_only/local_first`；非法**新增**抛 ValueError（不再静默 auto）。
  - `auto` = 云端主路→本地兜底；`local_only` = 只本机（且 host 必须是 loopback/unspecified）；`api_only` = 只云端；`local_first` = 本地主路→云端兜底。
- `SAFETY_MODEL_DISPATCH_ATTEMPTS` 默认 2（候选预算）；429/超时换候选，不原地重试；全失败 → `LLMCallError(fallback="human_review")` → `analysis_errors` → `analysis_failed` 伪 finding → 人审。
- 单图：走 `Dispatcher.dispatch_vision`（候选顺序/预算/routing_log/usage）；**多图（整图+裁剪工具复核）直连策略允许的第一个候选，不降级**（`mode="direct_multi_image"`；local_only 也生效）。
- 无任何候选（无 key 且非本机）→ `get_llm` 返回 `MockLLM`；响应 `mode=mock`、`simulated=true`、`llm_unconfigured=true`、`routing.unconfigured=true`、`routing.reason=未配置 API Key…`，不生成 analysis_failed（按 mock 处理，仍不可自动确认）。
- `routing` 里含 `model_used/configured_model/calls/attempts_total/fallback_used/fallback/failed_calls/candidate_order/excluded/model_options/routing_log[]/notes`；`calls` 按本次增量计（LLM-01 修：`routing_summary(consume=True)` 每次报告消费后清零，避免 PipelinePool 复用串账）。

### 6.3 角色治理（r896 MR-01）

- `strategy.agents.roles` **默认不存在** → `build_model_role_runtime` 返回 None → 零调用。配了 `enabled=true` 的 `review.secondary` → 才真调（`SecondaryReviewRuntime`，shadow only，写 `report.config.model_roles`，**不回写 findings**，`applied=false`，独立性需自报/审计），并计一次 `model_calls`；未支持的角色启动报错。`perception.primary` 未接。不是「多角色自动接管主链」，默认仍是单感知模型。

### 6.4 预算/usage

- `preferences`：`max_cost_usd_per_execution` 默认 0.5（工作区当前 0.5；范围 0–100），`alert_debounce_frames=2`、`high_risk_immediate=false`、`workers_default=8`、`retention_days=1`、`human_review_enabled=true`、`notify_enabled=false`、`accuracy_optin=false`、`feedback_tuning_optin=false`。
- `CostTracker.check_budget`：`spent >= budget` → exceeded；未知单价调用 → `budget_status=unknown`、`can_proceed=false`（fail-closed）。`est_cost_usd` 是按 `configs/model_prices_r885.json` 的 est.，不是账单；未知单价只记 token，`est_cost_usd=null`、`cost_complete=false`。
- 在线 analyze：每次真实调用 usage（OpenAI prompt/completion_tokens 或 Anthropic input/output_tokens）→ `usage_log` → 每条 `tracker.record` → 台账 `reports/cost_ledger_r885.jsonl`；响应 `usage/cost/est_cost_usd`。`SAFETY_MODEL_DISPATCH=0` 旧直连与 mock 没有 usage→cost（`est_cost_usd=null`，不编 0）。
- benchmark 也走预算门：`_ct01_wrap_benchmark_call` 每个请求前 gate，usage 入同一 execution（CT-01），超预算 402。**残余**：并发 workers 可能 overshoot ≤ workers−1；不覆盖 video/stream/pilot。

### 6.5 本地模型 / 隐私

- 支持 OpenAI 兼容 + Anthropic Messages（`click / test connection` 按协议分支，`/api/settings/test`），以及本机 Ollama/LM Studio 等 OpenAI 兼容端点。**没有自动下载本地模型**；用户需自配。
- `local_only` 会剔除 `kind≠local` 和 base_url 非真 loopback 的后端（`127.evil.example` 不是 loopback）；如果没候选 → 全失败 → 人审，不偷用云端。
- 隐私：key 只在本地 config/环境变量；response 不回显（`public_llm_settings`、`profiles` 视图只给 has_key/masked）；`.bak` 清 key、Windows ACL 收紧（r896 PF-03 只修 ACL+备份，主文件仍明文——用户接受的设计）。API/日志不含 key/prompt/图片。
- `accuracy_optin=false`：`/api/accuracy/estimate` 返回 disabled（无指标字段）；开 opt-in 且 n=0 → 「暂时无法估算」不显示 0%/100%（且当前真实库 `event_reviews/human_review_actions` n=0，线上准确率 null）。

---

## 7. 视频与监控流（独立分支，别混进主链）

### 7.1 视频 `/api/video/analyze`（r876 + r892 UI）

- `POST multipart file` → 保存 `runs/video_r892/<job_id>/input.<ext>`；`probe_video` 校验坏文件（坏文件 400）；参数 `fps`（钳 1–5，默认 1）、`workers`（1–16，默认 8）、`max_frames`（1–600，默认 120）、`mock`。返回 202 `{job_id, job_url, video, fps, workers, max_frames}`。
- 后台 daemon 线程：`settings=_r892_current_settings()`；有 key 且非 mock → `build_vision_llm(settings)`，否则 `MockLLM`（`simulated` 明示）；`video_analyzer_r876.analyze_video(saved, fps, workers, max_frames, llm, prompt, out_dir, progress)`。
- `analyze_video`：`sample_frames` 按 fps 采样 → 线程池逐帧 → `build_frame_prompt` → `_analyze_one_frame`（normalize JSON）→ `build_timeline`（按 1 秒步长聚合，时间线含 start–end、risk、帧数、最大置信、证据）→ `_summarize`（measured_fps、sampling cover、headline 等）。进度 `processed/total/fps/lag_s/elapsed_s`；`lag_s` 是估算，不是 SLA。
- 轮询 `GET /api/video/jobs/<job_id>`；缩略图 `GET /api/video/jobs/<job_id>/frame/<index>`（必须位于 runs/video_r892 下）。结果 `result.json` 落盘，`frames[].frame_path` 对外去掉改 `frame_url`。
- **边界**：`mock_selfcheck` 标注；视频不写 `reports/sessions`（不进分析记录/PDF）；不走判官/防抖/events/账本/预算门；HTTP 侧无取消接口、无总超时（循环里能停的只有 stream；video 没有 stop 路由）；不 hot-reload 本地模型。
- 旧 `/api/analyze` 直接收视频：`max_video_frames=4`，只走一次主链（全部帧 1 个决策）；与 `/api/video/analyze` 不是同一条路径。

### 7.2 监控流 `/api/stream/*`（r876 + r892 UI）

| 路由 | 行为 |
|---|---|
| `GET /api/stream/templates` | `supported_vendors()` + `supported_protocols()`（海康/大华/宇视/TP-LINK/通用等；无凭据） |
| `POST /api/stream/probe` | `{url}` 或 `{vendor,host,user,password,channel,stream,port,path}` → `build_url` → `stream_ingest.probe`；失败 200 + 中文 error；只回打码 URL |
| `POST /api/stream/snapshot` | `pull_once(save=True)` 存 `tmp/stream_r892/snapshots`；返回 frame_url/分辨率/耗时/打码 url |
| `POST /api/stream/start` | 202；`max_frames` 钳 1–60（默认 12），`workers=1`（按序）；后台：`grab_frames(url, n, fps=1.0)` **一条连接先抓 N 帧** → 再逐帧 `_analyze_one_frame`（顺序）→ timeline 实时追加 → `_summarize` |
| `GET /api/stream/jobs/<job_id>` | 进度 + frames + timeline + summary + masked_url |
| `POST /api/stream/jobs/<job_id>/stop` | 仅「分析阶段」逐帧检查 `stop_requested`；**采集阶段要等采集结束**才生效 |
| `GET /api/stream/jobs/<job_id>/frame/<index>` | 缩略图（路径限制在 runs 下） |

- **安全政策**（r896 VID-01 修）：`describe_stream(url)` 默认 `allow_local=False`；拒绝本地文件与 loopback/link-local/元数据/私网；私网摄像头必须通过 `SAFETY_STREAM_ALLOWED_HOSTS`（host/name/CIDR）显式放行；明文 URL 不入 job/日志/响应（只存 `masked_url`）；`StreamSource.__repr__` 不含密码；错误文本脱敏。
- **运行形态**：job 是进程内 dict（重启丢失、有 `_r892_prune`）；帧落 `runs/stream_r892/<job>/`；**不走**主链判官/防抖/events/ledger/预算门/通知；`meets_1fps` 是整段墙钟均速，不等于逐帧实时。
- 真实 RTSP/大华/海康未现场测（无设备）；只用本机 HTTP 视频走通了 probe/snapshot/采集；采集是「先抓 N 帧再分析」，采集阶段进度粒度粗。
- 更早的流式吞吐路径（`src/streaming.py` 的 1FPS paced 队列/JobRuntime 超时/取消）**未接**在线路由；r896 只修了它们的超时/取消测试。

---

## 8. 多路融合研究在系统的哪里（oracle / union / auto / AP）

| 概念 | 是什么 | 在哪（离线/配置） | 是否进在线判定 |
|---|---|---|---|
| **bbox AP50** | 检测框与 GT 的 AP@IoU0.5（TP/FP/FN） | `src/model_benchmark_r878.py`（bbox56）、`src/risk_benchmark_r887.py`（risk71）、`scripts/eval_vlm_bbox_ensemble_r799.py`、`eval_vlm_bbox_expand56_r800.py`、`scripts/fusion_eval_r816.py`；`/api/benchmark/*` 只是跑它们的 UI 入口 | 仅「模型评测」页按需跑，**不在 `/api/analyze`** |
| **oracle union** | 多源框**并集的覆盖上限**（任一源有框 IoU≥.5 即覆盖），**不是 AP 上限** | `reports/fusion/qa/METRICS_WEAK_r894.md` B3；GT v2 6 源 **66.08%**（563/852），旧 GT 6 源 74.26%（326/439），全 10 源 73.9% | ❌ 仅研究结论 |
| **union-B / union+zoom** | 多 prompt 结果并集，再对低置信做放大二次复核 | `scripts/flow_fallback_r839.py`、`reports/fusion/resident_optimizer/flow_integration/e2e_union_zoom_r834.md`（风险 r785 回溯：静默漏 2/31=6.45%，auto 10/10，人审 34/无候选 27，639 次 DS 调用） | ❌ 不在线；在线 `/api/analyze` 的 VLM 只发自己那条 prompt |
| **auto finding / 自动层** | 走完「候选→人审→auto_candidate」后的 auto 路由；离线 e2e 的 auto 10/10 是**样本精度**，≠ bbox AP | `e2e_union_zoom_r834.json`、`e2e_union_r824`；`METRICS_WEAK_r894` 的 auto FP 0/40 vs 阴性 any-tile FP 15/40 | 在线有同名的 `auto_candidate` 三态，但**不**自动确认；离线 union+zoom 的 auto 是另一套「门控后路由」实验 |
| **bbox fusion / 我的模型** | 多源加权框融合（WBF/union-NMS）、用户模型来源 | `src/bbox_fusion.py`、`configs/fusion_sources.json`、`/api/fusion_sources*`（在线只读写来源/权重/启用/回滚，写审计 JSONL、备份）；真实推理 `fuse_sources(` 只在 scripts/tests 调用 | 配置管理在线；**推理不在线**（r881 也写明） |
| **sensor fusion** | 视觉事件 + 传感器事件融合（gas/overheat/temp trend 等） | `src/sensor_fusion.py::fuse_events`；`/api/analyze` 的 `sensor_events` 入参或 `reports/sensor_events.json`；`pipeline` 最终 `merged.extend(_fusion_risk_to_finding(...))` | ✅ 但仅当显式给事件；默认没有 sensor_events 就不融合。传感器类型不在 CORE7 → 判官一律人审 |
| **twin / tracking / shadow / 第二意见** | `twin` 2D 示意沙盘（`/api/twin`）；tracking/fusion/r788 回放、`autonomous_risk_shadow`、`second_opinion_review` 等 | `/api/twin` 在线可点（明确非物理仿真、不参与判定）；其余 scripts/tests | 仅 twin 的演示接口；不参与主结论 |

> 一句话：**在线只跑一条 VLM 主路 + 确定性规则/判官；「差量 bbox 的 AP / oracle / union+zoom / 多路融合」是离线研究/评测，不要把它们写成当前 `/api/analyze` 的效果。** 在线 VLM 不返回 bbox 给主判定（AP 由 benchmark 路径算）；`bbox_fusion` 配置在线可改但推理未接。

---

## 9. 前端 12 个 tab 与 API 对应

| Tab（`ui/index.html`） | 主要调用 | 内容 |
|---|---|---|
| 场景分析（#panel-result） | `POST /api/analyze`、`GET /api/latest` | 引导/上传、结果卡、主链判定/告警候选、视频 `runVideoAnalysis` 分支到 `/api/video/analyze` |
| 分析过程（#panel-trace） | 同上有响应即用 | `#thinkingBox`：模型 routing、判官三态理由、每条 evidence/guard、analysis_errors；**明确写「不是模型的原始思维链」**；`#traces` 执行记录 |
| 监控流（#panel-stream） | `/api/stream/templates`、`probe`、`snapshot`、`start`、`jobs`、`frame`、`stop` | URL/品牌模板→探测→抓帧→1FPS 采集→时间线；只显示打码 URL |
| 分析报告（#panel-report） | `GET /api/report/<sample_id>`（JSON/MD）、`/api/report/<key>/pdf`、`/api/report/<id>/frames|media` | 最终报告 + PDF 下载 + 图/框叠加 |
| 分析记录（#panel-records） | `/api/analysis_records`、`/api/analysis_records/<id>`、`/api/report/<id>/pdf` | 历史列表、打开回结果页、下载 PDF（按 report mtime 缓存） |
| 事件复核（#panel-events） | `/api/events`、`/api/events/review-queue`、`/api/events/<id>`、`POST .../review|resolve|review/undo`、`/api/evidence/verify`、`/api/alerts` | 队列/全部事件、复核卡、人审动作、撤销、证据 verify、防抖状态 |
| 试剂登记（#panel-inventory） | `/api/inventory`、`/api/yolo/corrections*` | 登记表 + 相容性提示；框选纠错 |
| 模型评测（#panel-benchmark） | `/api/benchmark/datasets`、`plan`、`run`、`jobs/<id>` | bbox56/risk71、n/workers、费用预估+确认、mock 自检、按 profile 选模型（r893） |
| 框选纠错（#panel-bbox） | `/api/yolo/corrections*` | 对 finding 重画/确认 bbox |
| 纠错反馈（#panel-feedback） | `POST /api/feedback`、`/api/review-loop/feedback`、`/api/feedback-tuning/preview`、`/draft` | 人工纠错→case+草案；FB-09 的反馈调优预览/草案（opt-in，需统筹调度 AI 配置；不自动应用） |
| 策略版本（#panel-versions） | `/api/versions`、`/api/promote`、`/api/rollback` | 版本状态/闸门、确认人、回滚/撤回 |
| 模型设置（#panel-settings） | `/api/settings*`、`/api/profiles*`、`/api/preferences*`、`/api/cost/summary`、`/api/accuracy/estimate`、`/api/prompt_templates*` | 旧单模型表单 + 多模型档案 + 偏好 + 花费 + 准确率自评 + 提示词模板 |

顶栏 `#costPill`（15s 轮询 `/api/cost/summary` 的 execution/all）；`/api/status` 给就绪/后端信息。UI 只读渲染后端字段，不自己做判断（唯一例外：`analysis_failed` 计数从高风险徽标里排除；已修）。

---

## 10. 人审之后的「进化」闭环（以在线为准）

1. **人审动作**（`POST /api/events/<event_id>/review` / `resolve` / `review/undo`）→ 事件状态、审计表、哈希链镜像。
2. **反馈**：
   - 事件复核：`confirm`（确认风险）→ 生成 **case**（`memory/cases.json`，`review_id` 幂等）→ 自动 `propose_strategy_version` 草案（`versions/strategy_vX.Y.json`，pending_human_confirmation）→ `experience_dataset.record_correction`（若 dataset 存在，失败不阻断）。`reject`/`change-types` 也进；`note` 不进；`resolve` 是处置不进；`undo` 可撤回。
   - 手动 `/api/feedback`：原始风险类型 + 纠错说明（必填、≤500）→ `record_feedback` → 草案 + `experience_dataset.record_correction` + 镜像账本；支持 `review_id` 幂等。
   - `experience_dataset`：把纠正汇总成「模型无关」的经验包（`dataset/experience.json`、`experience_prompt.md`、`sft_dev.jsonl`、`corrections.jsonl`、`eval_test.jsonl`、`manifest.json`）；有 `check_no_leakage`（r896 W3-EXP-01 修：record_correction 也过泄漏检查）。
3. **反馈调优**（`feedback_tuning_r891`；r896 FB-09 才接 UI/API）：
   - 独立 opt-in `feedback_tuning_optin=true`（`accuracy_optin` 不能代替）；preview `GET /api/feedback-tuning/preview` 只读、不调模型；draft `POST /api/feedback-tuning/draft` 需要 opt-in + 当前 settings 有 Key（用 `build_vision_llm(settings).complete_json` 调「统筹调度 AI」）→ 生成 pending draft（`applied=false`、`pending_confirmation=true`），**不写回 strategy/提示词/阈值**。
   - 结果含 `stats`（n、按 origin、human_reviewed、per type）、exemplars（positive/negative，带 provenance）、threshold suggestions（min_n=10 才有数值）、ai proposals；warnings 说明「自动回路不是人工复核」「n 行≠n 张图」。`local_only=true`（模块本身不联网）。
4. **晋升/回滚**：见 §5.4。闸门不满足时 GUI 不渲染「确认并晋升」，显示闸门提示 +「撤回草案」；`/api/rollback` 撤回 draft 并写 `review_loop.record_draft_withdrawal` 镜像。
5. **自进化** `self_evolution.EvolutionAgent`：对 case 做模式分析→提案（规则/提示词）→ `propose_strategy_version` 草案→`dev_metrics.accepted=true` 才能 `/api/promote`。`/api/versions` 只读列表/状态。
6. **影子学习（离线）**：`second_opinion_review` 只 shadow；`autonomous_risk_shadow` 影子报告 `abstention_confidence_gate` 输出；`review_ledger` 的可回滚性主要靠离线 orchestrator + `ShadowEvidenceStore.rollback_to`（只回滚账本/队列；性能/告警回滚在 r896 ORCH-01 修过，但仍不是在线回滚按钮）。

---

## 11. API 一览（按功能归类；均为 app/server.py 路由）

- **分析与报告**：`POST /api/analyze`；`GET /api/latest`；`GET /api/compare`；`GET /api/report/<sample_id>`；`GET /api/report/<sample_id>/frames`；`GET /api/report/<sample_id>/media`；`GET /api/report/<path:record_key>/pdf`；`GET /api/analysis_records`；`GET /api/analysis_records/<path:record_id>`；`GET /api/status`。
- **视频 / 监控流**：`POST /api/video/analyze`；`GET /api/video/jobs/<job_id>`、`.../frame/<int:index>`；`GET /api/stream/templates`；`POST /api/stream/probe`、`snapshot`、`start`、`jobs/<id>/stop`；`GET /api/stream/jobs/<job_id>`、`.../frame/<int:index>`；`GET /api/stream/snapshots/<path:name>`。
- **事件 / 复核 / 证据**：`GET /api/events`、`/api/events/review-queue`、`/api/events/<event_id>`；`POST /api/events/<event_id>/review`（或 `/<action>`）与 `/review/undo`；`GET /api/review-loop/feedback`；`GET /api/evidence/verify`；`GET /api/alerts`。
- **反馈 / 版本 / 自进化**：`POST /api/feedback`；`GET /api/versions`；`POST /api/promote`、`/api/rollback`；`GET /api/feedback-tuning/preview`、`POST /api/feedback-tuning/draft`；`POST /api/yolo/corrections`、`.../<correction_id>/<action>`、`GET /api/yolo/corrections`。
- **模型 / 档案 / 设置**：`GET/POST /api/settings`；`POST /api/settings/test`；`GET/POST /api/profiles`；`PATCH/DELETE /api/profiles/<id>`、`/tasks`、`/test`、`/activate`；`GET /api/gateway_status`；`GET /api/ai_overview`；`GET /api/model_accuracy`；`GET /api/accuracy/estimate`；`GET/POST /api/prompt_templates*`（含 copy/delete）。
- **偏好 / 花费 / 评测**：`GET/POST /api/preferences`、`POST /api/preferences/reset`；`GET /api/cost/summary`；`GET /api/benchmark/datasets`、`/api/benchmark/plan`、`POST /api/benchmark/run`、`GET /api/benchmark/jobs/<job_id>`。
- **试剂 / 融合 / 推演**：`GET/POST /api/inventory`、`DELETE /api/inventory/<path:name>`；`GET /api/fusion_sources`；`POST /api/fusion_sources/update|toggle|weight|rollback`（PATCH 同）；`POST /api/twin`、`GET /twin/<sample_id>/<path:filename>`。
- 静态：`GET /`、`GET /<path:filename>`（ui）。

> 注意：`GET /api/benchmark/models` **不存在（404）**；模型选项来自 `GET /api/benchmark/datasets` 的 `model_options`（bbox56/risk71 各一组）。

---

## 12. 默认 / 可选 / 未接（P2 残余）三态表

| 能力 | 默认 | 可选（怎么开） | 未接/残余 |
|---|---|---|---|
| 感知 VLM | ✅ 一次（combined_precheck） | `baseline` 模式；`use_llm` 策略切换 | 三个独立 LLM Agent 不是默认 |
| 分析/复核 LLM | ❌（use_llm=false） | `agents.analysis.use_llm=true`（只补 recommendation）/ `agents.review.use_llm=true`（只降/驳） | — |
| 确定性复核/仲裁 | ✅ | — | — |
| 证据规则 | ✅ R1/R2 | `review.evidence_rules` 列 R3–R5 | — |
| PPE 豁免 | ✅ 但只有显式 high 才保留 ppe_missing | `high_risk_experiment=true` | 文档/UI 现在会回显豁免（UI1-01 已修） |
| ppe_zoom / SAFETY_RECHECK / focused review | ❌ | 环境变量或 strategy 键 | 缺 ultralytics 自动跳过 |
| 传感器融合 | ❌（无 events） | `sensor_events` 入参/文件 `reports/sensor_events.json` | 默认不融合；传感器类型→人审 |
| 判官三态 / analysis_failed / routing / 防抖 / run 账本 | ✅（r884 起） | — | — |
| Alert webhook | ❌（notify_enabled=false） | 设置 `notify_enabled=true` + `notify_webhook` | 只有摘要、无重试/升级/ack；地址配置错误不阻断分析 |
| 告警升级（reminder/ack/reopen） | ❌ | 无在线开关 | `alert_escalation.py` 仅 mock |
| MainpathOrchestrator 逐 track 回放 | ❌ | 无 | 仅离线 prototype；在线是 request 级 AlertDebouncer |
| 多模型 profiles 进 analyze | ✅（r893 起 risk 用途候选） | 配 tasks.risk、enabled、key | registry 候选仍追加；benchmark 需 `profile_id`；`/api/benchmark/models` 未实现 |
| 模型角色 `agents.roles` | ❌（默认无） | 配 review.secondary → shadow | perception.primary 未接；orchestrator 用途档案仅登记（feedback_tuning 用的是旧 settings 模型） |
| 预算门 | ✅（CT-01） | 设 `max_cost_usd_per_execution` | 并发 overshoot ≤ workers−1；未知价 fail-closed；不覆盖 video/stream |
| local_only | ❌（policy 默认 auto） | 环境变量设 `SAFETY_MODEL_DISPATCH_POLICY=local_only` 且候选是本机 | 无 key 无本机 → mock/mock 不可 auto |
| 视频 1FPS | ✅（`/api/video/analyze`） | fps/workers/max_frames；`mock` | 不进记录/PDF/events/ledger/防抖；无取消/总超时；未做真模型视频验收 |
| 监控流 | ✅（`/api/stream/*`） | 公网 URL 或 `SAFETY_STREAM_ALLOWED_HOSTS` 放行的摄像头 | 未验真 RTSP；采集阶段不能 stop；job 内存；≤60 帧 |
| 模型评测 | ✅ UI/API | 勾 confirm；mock 自检；profile | bbox 仍读旧 GT v1 的 AP（UI 已标旧尺）；无 `/api/benchmark/models` |
| 分析记录 / PDF | ✅ | — | 视频不在记录；PDF 依赖本机 Edge；无账本 GUI |
| 反馈调优 UI | ✅（r896 FB-09） | `feedback_tuning_optin=true` + settings Key | 不自动应用；draft 需要统筹调度 AI（settings 模型，不是 orchestrator 档案） |
| accuracy 自评 | ❌（opt-in=false） | `accuracy_optin=true`（只在本机估算） | 真实库 n=0；关闭清估算文件 |
| 保留天数 | 配置项（1 天） | 手动运行 cleanup 脚本（`scripts/cleanup_by_prefs_r885.py`，默认 dry-run） | **无自动清理/自动删除 API**（UI1-02 只改文案） |
| 试剂登记 / 框选纠错 / prompt 模板 | ✅（管理/存储） | 模板库不自动切换主分析提示词 | — |
| 多路 bbox 融合 / oracle / union+zoom | ❌ 在线 | 仅 scripts/离线评测；`/api/fusion_sources` 只是配置管理 | `fuse_sources` 未接在线 |
| `facts_v2_guard` / `fact_candidate_gateway` / `extended_hazard_policy` | ❌ 在线 | 仅 tests/scripts/影子模块 | online 主链用 risk_coverage_policy 代替 |
| streaming.py 1FPS 队列 / JobRuntime 超时取消 | ❌ 在线 | tests/CLI | 修了 bug，但未挂 server |
| twin | 仅 `/api/twin` 手动 | — | 明示非物理仿真，不参与判定 |
| `model_policy` 偏好 | 仅保存（默认 auto） | — | 无消费者（P2） |
| RiskLedger / IncidentService | ❌ | — | 零生产调用（P2） |

---

## 13. 失败兜底速查（遇到问题会看到什么）

| 失败点 | 行为 | 用户看到 |
|---|---|---|
| 无文件/坏后缀/超限 | 400；不写任何报告 | 中文错误 |
| 预算已超/未知价 | 402 或 分析中途 `BudgetExhausted` → `budget_exhausted` 标记 → `analysis_failed=true`、`summary.analysis_failed`、`analysis_errors` 追加 `budget_exhausted:`；不算无风险 | 红条「分析未完成」+「分析失败」徽标；预算提示 |
| 模型全失败（429/超时/连不上/解析失败） | `LLMCallError(fallback=human_review)` → `analysis_errors` → pipeline + server 的 `analysis_failed` 伪 finding → `human_review_required` → 入队 | 标题「分析未完成：模型调用失败，不能当作『未发现风险』」；红条 + 失败卡；事件复核队列出现「分析失败（需人工复核）」 |
| 无 key | `MockLLM`；`mode=mock/simulated=true/llm_unconfigured=true`；不造 analysis_failed；全部 human；不自动确认 | mock 大横幅；`mainpath.judge.called=false` |
| 判官抛异常 | `judge_raw` 变 human_review + `judge_error`；不崩 | 人审队列 |
| 防抖/通知写失败 | 捕获异常写 `mainpath.alert.error` 或 notification status；分析结果仍返回 | 仅告警为 error/dropped |
| events 入库失败 | 捕获；`payload.event_error`；不隐藏报告 | 报告还在，事件缺失 |
| 账本写失败 | 捕获；`payload.evidence_ledger={ok:false,error}` | 报告还在；verify 可能不通过 |
| markdown 重渲染失败 | 捕获；`markdown_warning`，保留原 MD 仅插 report_id | 报告可读 |
| 服务内部异常 | 500 `internal`，英文堆栈只进本地日志 | 中文「分析失败：内部错误…」 |
| 视频坏文件 | 400 | 中文「无法读取视频…」 |
| 流 URL 被政策拒绝 | 400（probe 可能 200+ok:false） | 打码 URL，提示需加白名单 |
| 复核非法动作/缺 reviewer/非法类型 | 400 | 中文错误 |
| 晋升缺闸门/缺确认人/版本不存在 | 400/404 | 中文原因（非 accepted、请用回滚等） |

---

## 14. 你可能不确定 / 待核的点（我读代码后仍保留的）

1. **行号会漂**：本报告不写死行号，只写函数/路由名；若要贴行号，以提交 `2edce92` 重新 grep 为准。
2. `docs/AGENT_ARCHITECTURE.md` 仍说「原有五类视觉风险」，但 `risk_registry.VISUAL_RISK_TYPES` / `strategy_current.risk_types` / `CORE7` 实际是 **7 类**（含 packaging_damage、container_bulging）。这是文档口径滞后，不是代码缺；引用时以 7 类为准。
3. `_CORE7` 与 `coverage_gap` 有重叠（food_or_drink/container_bulging），在线流程是「PPE(server) → coverage(server) → 判官(wire)」；`coverage_gap` 会在 `_gate_reasons` 强制 human，但 `judge_risks` 自身对不同 risk_type 的 per_type 判断（例如 reagent 的 suppressed 规则）细节很多，**本报告只保证接口/门/状态的描述**，逐类型文字规则以 `risk_judge_mainpath.py` 为准（它有约 700 行）。
4. **告警防抖的「连续帧」语义**：在线是每 `/api/analyze` 请求 1 帧；旧 `/api/analyze` 视频仍整份报告 1 个决策；`/api/video/analyze` 与 `/api/stream` 根本不进防抖。若你看到「视频连续帧触发告警」的说法，那属于离线 orchestrator，不是在线。
5. **`/api/analyze` 的 `sensor_events` 入参**在 `parse` 后如果是 dict 会取 `sensor_events/events`；融合结果是否进入 finding 取决于 `inferred_risks` 非空；`observed_facts` 只做证据文本。线上下发的 `sensor_fusion` payload 形状以 `models.py::to_dict` 为准（我没逐一展开它）。
6. **自进化的「回滚」与「撤回」**：`/api/rollback` 现在对未生效反馈草案的支持是 r841/r896 修补后的行为；对无 `dev_metrics` 的历史基线的白名单依赖 `ROLLBACK_BASELINE_WHITELIST`，名单内容需以源码常数核对（我没抄全）。`force=True` 的 CLI 豁免是代码路径，不代表已被批准使用。
7. **视频/监控流是否应该有判官**：当前代码明确没有（我实读了 `/api/video/analyze`、`/api/stream/start` 两段：不含 wire_analysis/import_report/AlertDebouncer/event_store）。如果这是缺陷，属于「未接的 P2 缺口」而不是我漏读。
8. **`mainpath` 的 counts 口径**：`_decision_counts` 把 `analysis_failed` 单独计数，同时又把它计入 living 里的 human；引用 `mainpath.counts` 时别把它与 `summary` 的 `needs_human_review`（upstream flag 计数）混成一回事。
9. **`notify` 是否真的发出**：需要偏好 `notify_enabled=true` 且 `notify_webhook` 非空，且该帧 `alert_triggered=true`；`alerts_r884/state.json` 的 streak 默认来自真实上传独立 scope，正常单次上传几乎不会到 2 帧（PIPE-01 是已登记设计取舍，所以 UI 才加了可选 camera_id）。不要把「告警防抖已接」读成「每个上传都会触发告警」。
10. **数据/评测**：本报告只写系统流程，不重复准确率结论；线上的「准确率自评」是 opt-in 的本地估算（默认关），与离线 bbox AP / 风险漏报不是同一口径（详见 `RETRO_DRAFT_C_PITFALLS_METRICS.md` 与 `METRICS_WEAK_r894.md`）。

---

*草稿 B 完。可交叉校核的文件：`reports/fusion/qa/WIRING_MAINPATH_r884.md`、`PROFILES_WIRING_r893.md`、`UI_WAVE2_r892.md`、`CODE_AUDIT_r896_MASTER.md`、`RETRO_PROCESS_r896.md`。*
