# 逐行代码审计 · code_audit_r896_pipeline

- 审计人：`audit-pipeline`（子 agent，只读）
- 时间：2026-12-21 22:21 +08:00
- 范围（全量逐行）：`src/pipeline.py`（1219）、`src/mainpath_wiring_r884.py`（1052）、`src/mainpath_orchestrator_r788.py`（395）、`src/risk_judge_mainpath.py`（289），合计 **2955 行**
- 快照 SHA-256（前 16 位）：pipeline `E757E1A0C74690CB`、wiring `08F648B2D8230F09`、orchestrator `AE6E198237CAD7E9`、risk_judge `7BC1D346A9276471`
- 方式：`read` 按行号顺序分段通读（见 §6）；可疑处跨文件核对调用方/测试/旧审计；用 `D:\XHHinfo\tmp\audit_pipeline\*.py` 做只读最小复现（未联网、未调模型、未改 app/src/ui/tests、未 commit、未删数据）
- 基线：`pytest tests/test_debounce_r895.py tests/test_wiring_mainpath_r884.py tests/test_orchestrator_cacheguard_r895.py -q` → **46 passed in 12.49s**

## 0. 结论摘要

| 级别 | 数量 | 说明 |
|---|---:|---|
| P0 | 0 | 本四文件内未发现新的 P0；CLI 的 r883-P0 同类残留列 P1-02 |
| P1 | **3** | ① r895 上传 scope 让默认 GUI 的告警防抖永远到不了阈值；② CLI 直连 pipeline 绕过 r884 失败兜底/判官；③ pipeline 复用后 `config.dispatch` 累计串历史（与 audit-llm LLM-01 重叠，应合并） |
| P2 | **9** | 2 帧「1/2 算多数」置信度反向；防抖跨风险类型凑 streak；判官无视 `auto_decision_allowed=False`；登记表提示词缓存陈旧；record_only 重开人审回流；counts 重复计数；r883 仍存在 3 条 |

- 分类：BUG 10 / DESIGN 2；其中 **r883 仍存在 3 条**（PIPE-10/11/12），**与 audit-llm LLM-01 重叠 1 条**（PIPE-03，计数时请去重）。
- 最重 3 条：**PIPE-01**（告警防抖在用户实际路径上不可达）、**PIPE-02**（CLI 模型失败仍显示「未识别到明确风险」）、**PIPE-03**（复用实例后 routing/usage 串上次报告）。
- 未发现本范围内的新 SECURITY 项（见 §8）。

## 1. 总表

| ID | 级别 | 类别 | 状态 | 标题 | file:line | 信心 |
|---|---|---|---|---|---|---:|
| PIPE-01 | P1 | DESIGN | 新 | r895 上传隔离后，默认 GUI 路径告警防抖永远到不了阈值 | `mainpath_wiring_r884.py:485-493,866`；`server.py:3736-3739`；`ui/index.html:4506-4516` | 确认 |
| PIPE-02 | P1 | BUG | 新 | CLI `main.py analyze` 绕过 r884 失败兜底/判官/防抖；失败仍报「未识别到明确风险」 | `main.py:57-76`；`pipeline.py:211-214,862-1050` | 确认 |
| PIPE-03 | P1 | BUG | 新·与 LLM-01 重叠 | PipelinePool 复用后 `config.dispatch=routing_summary()` 累计串上次报告 | `pipeline.py:112-114,230,241`；`dispatcher_llm_r884.py:504-538` | 确认 |
| PIPE-04 | P2 | BUG | 新 | 2 个不同画面中只出现 1 个，被当成「多数帧持续」加置信度 | `pipeline.py:770,794-831` | 确认 |
| PIPE-05 | P2 | BUG | 新 | AlertDebouncer 只按 camera 累计、不按 risk_type；跨风险凑 streak，告警只记当帧类型 | `mainpath_wiring_r884.py:618-649`；`mainpath_orchestrator_r788.py:212-216,245-249` | 确认 |
| PIPE-06 | P2 | BUG | 新 | 判官对 `auto_decision_allowed=False` 不是 fail-closed：spill/packaging 分支仍 auto，`0/None/"false"` 当允许 | `risk_judge_mainpath.py:93,198,241-262` | 确认 |
| PIPE-07 | P2 | DESIGN | 新 | 登记表更新后池复用的 Pipeline 仍用 `__init__` 时的 `inventory_block` 提示词（最长约 5 分钟陈旧） | `pipeline.py:88,322`；`runtime.py:168-176` | 确认 |
| PIPE-08 | P2 | BUG | 新 | 关闭人审产生的 record_only 线索在重新打开人审后全部回流 `/api/events/review-queue` | `mainpath_wiring_r884.py:395-400,427-441`；`human_review_loop.py:177-224` | 确认 |
| PIPE-09 | P2 | BUG | 新 | `_decision_counts` 把 analysis_failed 同时计进 human_review_required，counts 合计 > findings 数 | `mainpath_wiring_r884.py:453-461` | 确认 |
| PIPE-10 | P2 | BUG | **r883 仍存在** | `_temporal_fuse` 按 (risk_type, location, rule_id) 聚合，同帧同类型同位置多实例被并成 1 条 | `pipeline.py:749-761` | 确认 |
| PIPE-11 | P2 | BUG | **r883 仍存在** | `rule_counts` / `ppe_zoom_hits` / `goggles_veto` 只在 self 上累加，不重置不落报告 | `pipeline.py:400-405,487,508` | 确认 |
| PIPE-12 | P2 | BUG | **r883 仍存在** | `_save_report` 的 JSON/MD 直接 write_text 非原子 | `pipeline.py:862-868` | 确认 |

## 2. P1 详情

### PIPE-01 · P1 · DESIGN · 新 — r895 上传隔离后，默认 GUI 的告警防抖永远到不了阈值

- **位置**：`src/mainpath_wiring_r884.py:485-493,862-866`；调用方 `app/server.py:3736-3739`；前端 `ui/index.html:4506-4516`（全文件 0 次 `camera_id`）。
- **证据原文**：
  - `def upload_debounce_camera(report_id: str) -> str:` … `scope = UPLOAD_SCOPE_PREFIX + rid`（wiring 485-490）
  - `scope_camera = str(camera_id or "").strip() or upload_debounce_camera(str(payload.get("report_id") or ""))`（wiring 866）
  - `if (not camera_id or len(camera_id) > 120 or any(ord(ch) < 32 for ch in camera_id)):` / `camera_id = mainpath_wiring.upload_debounce_camera(payload["report_id"])`（server 3736-3739）
  - `DEFAULT_DEBOUNCE_FRAMES = 2`、`DEFAULT_HIGH_RISK_IMMEDIATE = False`（wiring 47-48）
  - 前端 `fd.append('file', state.file); fd.append('scenario', …); …`（ui 4506-4515）无 camera_id；`grep camera_id ui/index.html` = 0。
- **触发条件**：按默认 GUI 操作连续上传两张及以上、各自 `decision=auto_candidate` 的不同图片。server 每次 `out_dir = sessions_dir / f"{stamp}_{sample_id}"`（`stamp` 到微秒）→ `report_id` 每次唯一 → `upload_debounce_camera(report_id)` 每次一个全新 scope。`streak` 恒为 1；默认 `required=2`、`high_risk_immediate=false` → `alert_active` 恒 False。`test_debounce_r895.py:56-78` 正好断言了两次上传各 streak=1、`alerts == []`。
- **影响**：r895 治住了「两张无关上传凑成 2 帧误触发」，但把**用户实际唯一的告警入口一起关掉了**：默认 UI 下 `reports/alerts_r884/alerts.jsonl` 永远不会因上传产生候选。只有绕过 UI、由 API 调用方显式反复传同一个 `camera_id` 才可能触发（WIRING_MAINPATH_r884.md 的真实 E2E 就是手工传 `e2e_r884_cam`）；UI 连「摄像头/监测会话语义」都没有。默认 `high_risk_immediate` 只需 1 帧能触发，但默认关。
- **修法**：给前端一个可持久的「监测会话 / 摄像头」标识，并在 `FormData` 里带 `camera_id`（例如用户手动选/建一个监看会话，跨连续抓拍复用）；或视频按采样帧在 server/pipeline 内逐帧调 `AlertDebouncer.observe`；或在 UI 明确告知「告警防抖需 API 指定 camera_id」。不要把「永远独立 scope」当默认唯一行为。
- **测试建议**：当前行为用 Flask test client 复现：3 次不带 camera_id 的 auto 上传 → `/api/alerts` 的 `count==0`、streak 恒 1；修后断言 UI 真实 `FormData` 会带 camera_id，同 camera 第二帧 `alert_triggered=true`。与 `R896-S3-10`（非法长 camera_id 被静默换 scope）相邻但不是同一条：本条触发条件是**无 camera_id 的默认 UI 路径**。
- **信心**：确认（静态+现有测试断言）。

### PIPE-02 · P1 · BUG · 新 — CLI `main.py analyze` 绕过 r884 失败兜底/判官/防抖，失败仍报「未识别到明确风险」

- **位置**：`src/main.py:57-76`（`cmd_analyze`）；`src/pipeline.py:211-214`（只收集 `analysis_errors`）、`862-1050`（`_render_markdown` 无失败分支）。全仓 `wire_analysis(` 只在 `app/server.py:3752` 与测试中出现。
- **证据原文**：main.py 57-66：`pipeline = SafetyAnalysisPipeline(...)` / `report = pipeline.analyze(Path(args.input), args.scenario, out_dir)`——没有 `wire_analysis`；69-75 只打印 `s["total"]`、`s["high_risk"]`、`s["needs_human_review"]` 等，不打印 `analysis_errors`/`analysis_failed`。
  `_render_markdown` 906-907：`if not effective: lines.extend(["", "未识别到明确风险。注意：这不等于场景安全。"])`；897：`f"- 需人工优先复核：{s['needs_human_review']} 条"`；没有任何读取 `report.analysis_errors` 的段落。
- **临时复现**（`tmp\audit_pipeline\r3.py`）：`AnalysisReport(findings=[], analysis_errors=["感知 Agent：HTTP 429"], traces=[AgentTrace(..., error="HTTP 429")])` 调 `_render_markdown` →
  - `- 需人工优先复核：0 条`
  - `未识别到明确风险。注意：这不等于场景安全。`
  - 全文无 `429`；仅在末尾 `Agent 执行过程` 有 `- **感知 Agent**：感知步骤失败，本帧结果不可用`
  - `report.summary()['analysis_failed']` 为 `True`，但 CLI 不打印它。
- **触发条件**：按 README 文档运行 `python src/main.py analyze --input ...`（真实模型 429/超时/JSON 失败等）；agents 捕获异常后 `findings=[]`、`trace.error` 非空；CLI 直连 pipeline，不经 `wire_analysis`。`src/main.py` 也不写事件库/复核队列（CLI 本就没有队列，但「失败不能当无风险」这层也没有）。
- **影响**：r884 的 `analysis_failed` 伪 finding、判官三态、失败转人审、告警全部只挂在 Flask `/api/analyze` 上；CLI 报告的主结论与摘要仍是 `风险条目 0 / 待复核 0 / 未识别到明确风险`，只在末尾细节里提一句「感知步骤失败」。这是 r883 P0-1「模型挂了被显示成画面没风险」在 CLI 主入口的同类残留，也是 r884 接线没有下沉到 pipeline 的结构性问题。
- **修法**：把 server 的后处理（wire_analysis、PPE/coverage 之后用最终 payload 重渲染 MD）抽成共享函数，`main.cmd_analyze` 与 Flask 共用；或最低限度在 `cmd_analyze` 里当 `report.analysis_errors` 非空时调用 `build_analysis_failed_finding`、打印 `analysis_failed` 并明确写“本次分析未完成”；`_render_markdown` 增加 `report.analysis_errors` 醒目标注 + `analysis_failed` 条目。
- **测试建议**：fake LLM 抛 429 跑 `main.cmd_analyze` 或 `SafetyAnalysisPipeline.analyze`（含 wire）→ 断言 stdout 不再只显示 0 条 / 「未识别到明确风险」，断言 `_render_markdown` 里出现错误与待复核 1；`_render_markdown` 的 analysis_errors 非空用例。
- **信心**：确认（渲染部分已跑；CLI 无 wire 为静态+全仓 grep）。

### PIPE-03 · P1 · BUG · 新（与 audit-llm LLM-01 重叠，应合并去重）— PipelinePool 复用后 `config.dispatch=routing_summary()` 累计串上次报告

- **位置**：`src/pipeline.py:112-114,230,241`；`src/dispatcher_llm_r884.py:504-538`（`routing_logs`/`usage_log` 全量）；`src/runtime.py:168-176`（池缓存键不含“本次调用”）。
- **证据原文**：pipeline 113 `calls_before = int(getattr(self.llm, "calls", 0))`、241 `model_calls=int(getattr(self.llm, "calls", 0)) - calls_before` 做了 delta；但 230 `"dispatch": (self.llm.routing_summary() if hasattr(self.llm, "routing_summary") else None),` 取的是 `routing_logs` 全量汇总（`calls = len(calls)`，`attempts_total = sum(...)`, `usage` 为 `_usage_totals` 累计）。`PipelinePool` 以 (root, strategy_key, strategy_digest, options, llm_settings_digest) 做 key 复用同一实例（runtime 168-176）。
- **触发条件**：同一配置连续两次 `/api/analyze`（默认 global_limit 2、poll 复用；`force_mock` 等参数不变）→ 第二次的 `report.config.dispatch.routing_log` 含第一次的调用记录，`calls/attempts_total/total_latency_s/usage` 叠加；server 用该值构造响应 routing，并在 `_r893_attach_online_cost(payload)` 中按 usage 记账，存在重复计费（audit-llm LLM-01 已从 dispatcher 侧复现）。
- **影响**：每次报告的「本次调用次数/尝试/降级历史/token 用量」不可信；会把上次的运行混入本次；成本台账重复入账。`model_calls` 字段显示的是正确的本次 delta，和 `config.dispatch.calls` 直接对不上，两个数互相矛盾。
- **修法**：analyze 前记录 `dispatch_before = len(llm.routing_logs)`、usage 累计基线，报告里只输出本次切片（`routing_summary` 加 `since` 参数 / 构造 delta）；或每份报告结束后 reset（池内串行，注意锁）。成本记录按 delta usage。
- **测试建议**：用脚本化 backend 建真实 `PipelinePool` 连续 `analyze` 两次，断言第二份 `config.dispatch.calls == 第二次调用数` 且不含第一条 routing_log 的 task/调用；同时断言 `usage.total_tokens` 是本次增量。
- **信心**：确认（本文件代码路径；与 audit-llm LLM-01 同一事实，对方已复现；此处只从 pipeline 侧引用，建议 lead 合并为一条）。

## 3. P2 详情

### PIPE-04 · P2 · BUG · 新 — 2 个不同画面中出现 1 个，被当成「多数帧持续」加置信度

- **位置**：`src/pipeline.py:770,794-831`。
- **证据原文**：`elif unique_seen <= 1 and unique_total >= 3:`（794，单帧才降级）；`item.persistence = round(unique_seen / unique_total, 3)`（770）；`elif item.persistence >= 0.5:`（819）→ `item.confidence = round(min(item.confidence + PERSISTENT_BONUS, 1.0), 3)`（821）→ `item.uncertainty = _join(item.uncertainty, "该风险在多数帧中持续出现，证据较强")`（822）。
- **触发条件**：视频去重后 `unique_total == 2`（两个不同画面/两帧），某 finding 只在其中 1 帧出现：persistence=0.5 命中 `>=0.5`，跳过瞬态降级（`unique_total>=3` 不成立）反而加 `+0.05`。
- **临时复现**（`tmp\audit_pipeline\r1.py`）：两张不同色 32×32 PNG、只有第 1 帧有 `flammable_near_heat` confirmed/0.8/rule_id="" →
  `frames_seen 1 frames_total 2 persistence 0.5 confidence 0.85 status confirmed`；
  `uncertainty: 该风险在多数帧中持续出现，证据较强`；`arbitration.post_arbitration.source = temporal_fusion:persistent`。
- **影响**：1/2 并不是「多数」；一个单帧瞬态风险得到正置信度加成和“证据较强”文字，和整套「去重/单帧瞬态降级」的保守方向相反。若视频只有 2 个不同画面（4 采样帧被合并）最易中；会把置信度从 0.8 抬到 0.85 并污染审计文字。
- **修法**：瞬态条件改为 `unique_seen * 2 < unique_total`（或 `<=` 对 1/2 也降级），加成条件改为 `unique_seen * 2 > unique_total`（严格多数），或加成要求 `unique_total >= 3`；`unique_total==2` 时单帧不给加成。
- **测试建议**：`_temporal_fuse` 用 2 张内容不同图片，finding 只在第 1 张 → 断言 no `temporal_fusion:persistent`、无 `+0.05`（或按预期降级）；补 2/2、2/3、3/3 边界。
- **信心**：确认（已复现）。

### PIPE-05 · P2 · BUG · 新 — AlertDebouncer 只按 camera 累计、不按 risk_type；跨风险凑 streak，告警只记当帧类型

- **位置**：`src/mainpath_wiring_r884.py:618-649`（关键 619、631-632）；同构问题也在 `src/mainpath_orchestrator_r788.py:212-216,245-249`。
- **证据原文**：`if decision == AUTO:\n                streak = prev_streak + 1`（618-619）没有比较 `risk_types`；`alert_active = bool(decision == AUTO and streak >= required)`（622）；`record = {"risk_types": risk_types, ...}`（631-632）中 `risk_types` 来自 `wire_analysis` 871-872 的**当帧** AUTO findings 集合。orchestrator 同样 `state["streak"] += 1`（213）而 `risk_types = sorted({c["risk_type"] for c in candidates if c["decision"] == AUTO})`（245）。
- **触发条件**：同一 camera_id（API 监控）第 1 帧 AUTO `reagent_management`，第 2 帧 AUTO `spill_or_obstruction`。
- **临时复现**（`tmp\audit_pipeline\r2.py`）：第 2 帧 `streak 2 triggered True`；`alerts.jsonl` 记录 `"risk_types": ["spill_or_obstruction"]`，第 1 帧的 `reagent_management` 从告警里消失。
- **影响**：防抖语义“连续 N 帧同一个（类）告警”被变成“连续 N 帧任意 auto”；两个各只出现一次的不同风险会被拼成“持续证据”产生 pending 告警候选；触发记录只带最后帧类型，复核者既看不到第一个风险，也不知道 streak 由不同风险拼成。
- **修法**：按 `(camera_id, risk_type)` 维护各自 streak（至少要求当前 AUTO 类型与前帧有交集）；触发记录保存 `risk_types` 并集/逐帧来源（report_id 列表）；`wire_analysis` 871-872 与 orchestrator 245 对应修改。
- **测试建议**：同 camera 两帧不同类型 → 不得触发；同类型两帧 → 触发且 `risk_types` 含该类型；三帧 A/B/A 的 record 保留 A、B 历史；orchestrator 同构测试。
- **信心**：确认（已复现）。

### PIPE-06 · P2 · BUG · 新 — 判官对 `auto_decision_allowed=False` 不是 fail-closed

- **位置**：`src/risk_judge_mainpath.py:93,198,241-262`。
- **证据原文**：`auto = row.get("auto_decision_allowed", True) is not False`（93）；line 198 同式 `requested_auto = ...`；spill 分支 247-248：`add(risk_type, "partial", "auto_candidate", "r783_visible_spill_or_mercury_partial_without_blockage_requirement")`（不看 requested_auto）；packaging 特定分支 258-259：`if _true(f, _DAMAGE) or f.get("empty") is True or specific_text:` → `add(risk_type, "partial", "auto_candidate", ...)`。
- **触发条件**：任何直接调用 `judge_risks` 的调用方传入 `{"risk_type":"spill_or_obstruction","prediction_status":"yes","auto_decision_allowed":False,...}`（或 packaging_damage 且 `_DAMAGE`/empty/specific_text 成立）；或上游把布尔写成 `0/None/""/"false"`（`x is not False` 都算允许）。
- **临时复现**（`tmp\audit_pipeline\r5.py`、`r6.py`）：spill claim 的 `auto_decision_allowed` 分别为 `0, None, "", "false", False` → `judge_risks` 全部返回 `auto_candidate`；`judge_and_annotate` 的二次门（`auto_gate` 是严格 bool）把它压回 `human_review_required`，但 `judge_decision` 仍是 `auto_candidate`（与 `frame_decision` 不一致）。
- **影响**：纯函数 `judge_risks` 的导出契约（docstring：`auto_candidate` only …；`auto_decision_allowed` 应控 auto）对这两类风险失效；在线只是被 wiring 的 `auto_gate` 第二道门兜住，任何其他直接消费者/离线脚本会错误放行；`judge_decision` 字段也会误导排障。
- **修法**：统一 `allowed = row.get("auto_decision_allowed") is True`（绝不 `is not False`）；`add(...)` 的 auto 决定必须 `requested_auto and ...`，spill/packaging 的“可见证据充分”分支也不能绕过该标志（若确需豁免，另设显式开关并写理由）。
- **测试建议**：对 spill（visible liquid）、packaging_damage（broken）用 `auto_decision_allowed` = False/0/None/"false"/"" 作表驱动 → 断言 per_type 不是 `auto_candidate`；wiring 结果仍 HUMAN 且 `judge_decision` 与 `frame_decision` 一致；`True` 时放行。
- **信心**：确认（已复现）。

### PIPE-07 · P2 · DESIGN · 新 — 登记表更新后，池复用的 Pipeline 仍用 `__init__` 时的 `inventory_block` 提示词（最长约 5 分钟陈旧）

- **位置**：`src/pipeline.py:88,322`（对比 133 `self._inventory_items = self.inventory.items()` 每次 analyze 刷新）；`src/runtime.py:168-176`（缓存 key）、`108`（`idle_ttl: float | None = 300.0`）。
- **证据原文**：`self.inventory = LabInventory(...)` 后 `self.inventory_block = self.inventory.prompt_block()`（88，只在构造时读一次）；`_analyze_frame` 里 `inventory_block=self.inventory_block,`（322）传进 PerceptionAgent；`LabInventory.items()` 每次 `load()` 文件（`lab_memory.py:181-182`），而 `PipelinePool` 的 `base_key = (root_key, strategy_key, strategy_digest, _freeze(options))` / `key = base_key + (_llm_settings_digest(root),)`（runtime 175-176）不含 inventory 文件。
- **触发条件**：用户在登记表新增/修改一条试剂（`POST /api/inventory` 等），在池实例仍缓存且 `idle_ttl=300s` 未过时再次分析 → `_inventory_items`/inventory_hits 是新的，但注入 Perception prompt 的 `inventory_block` 仍是旧列表、旧危害类别/存放位置；最长要等实例过期/销毁。
- **影响**：登记“人工标注一次，以后一直记得”的提示词侧有最长约 5 分钟窗口不生效；新登记的试剂名/VLM 引导与 `_inventory_items` 规则事实自相矛盾（提示词让模型按旧名，规则却按新名）；用户会以为“登记了没用”。
- **修法**：在 `analyze()` 开始处 `self.inventory_block = self.inventory.prompt_block()`（每次读小文件成本可忽略），或把 inventory 文件 mtime/hash 加入 PipelinePool 的 key；`compat_rules` 同理可考虑。
- **测试建议**：构造 pipeline、修改 `memory/lab_inventory.json` 后再 analyze，截获 PerceptionAgent 的 `inventory_block` 断言包含新条目；或对真实 PipelinePool 连续两次 analyze 断言第二次 prompt 已更新。
- **信心**：确认（静态）。

### PIPE-08 · P2 · BUG · 新 — record_only 线索在重新打开人审后全部回流复核队列

- **位置**：`src/mainpath_wiring_r884.py:395-400,427-441`；`src/human_review_loop.py:177-206,208-224`；`app/server.py:3876-3880`（只按当前 prefs 全局挡）。
- **证据原文**：关闭人审时 427-435：`f2["frame_decision"]="record_only"; f2["decision"]="record_only"; f2["record_only"]=True; f2["needs_human_review"]=False; f2["mainpath_human_review"]=True`；**finding 的 `status` 仍为 `uncertain`**。`human_review_loop._reasons` 180-189 把 `finding.status` 放进 `decision_values`，而 `_ABSTAIN_VALUES`（56-59）含 `"uncertain"` → `reasons.append("abstain")`；`list_pending`（212-224）只排除 `status in (rejected, resolved)` 与「confirmed 且已复核」，没有排除 `record_only`。server 只在 `human_review_enabled` 当前为 false 时直接返回空列表。
- **临时复现**（`tmp\audit_pipeline\r4.py`）：`judge_and_annotate(uncertain, mode="api", human_review_enabled=False)` → `frame_decision=record_only, record_only=True, needs_human_review=False`；把该 finding 喂给 `HumanReviewLoop._reasons` → `['abstain', 'low_confidence']`（非空）。
- **触发条件**：`human_review_enabled=false` 时分析一条 status=uncertain 的 finding（record_only），之后把开关改回 true → `GET /api/events/review-queue` 重新扫库，该历史 record_only 记录会作为待复核返回（并不只提示词文档所说的「只记录、不入队」）。
- **影响**：用户明确关掉人审“只记录”的历史线索，在重新打开人审时成批出现，与新分析的待复核混在一起（队列数字突变）；与 `preferences_r885.apply_human_review_gate` / r884 文档承诺“record_only 不入队”相反。
- **修法**：`list_pending` 显式跳过 `finding.get("record_only") is True`（同时 `_reasons` 也不把 record_only 作为理由）；或在 `judge_and_annotate` 转 record_only 时把 status 改成非 uncertain/去掉可入队理由；同时 `_pending_review_count`/queue_count 保持排除。
- **测试建议**：临时项目 + 真 create_app：human_review_enabled=false 注入 uncertain finding → `review-queue` 空；用 preferences 改回 true 后仍空（record_only 永久不入队）；新分析的人类要求项仍能入队。
- **信心**：确认（`_reasons` 复现；list_pending 条件逐行读）。

### PIPE-09 · P2 · BUG · 新 — `_decision_counts` 把 analysis_failed 同时计进 human_review_required

- **位置**：`src/mainpath_wiring_r884.py:453-461`（关联 851-854 追加 pseudo finding）。
- **证据原文**：
  ```python
  if f.get("risk_type") == ANALYSIS_FAILED:
      counts["analysis_failed"] += 1
  key = str(f.get("frame_decision") or "")
  if key in counts:
      counts[key] += 1
  ```
- **触发条件**：真实模式有 `analysis_errors`，追加一条 `risk_type="analysis_failed"` 且 `frame_decision=HUMAN` 的伪 finding（851-854）。
- **临时复现**（`tmp\audit_pipeline\r2.py`）：`judge_and_annotate([build_analysis_failed_finding(["boom"])], mode="api")["counts"]` → `{'auto_candidate': 0, 'human_review_required': 1, 'no_candidate': 0, 'suppressed': 0, 'record_only': 0, 'analysis_failed': 1}`，1 条 finding 被计成 2 个 bucket。
- **影响**：`mainpath.counts` 内各 bucket 相加 != findings 总数；任何拿 counts 做总数/饼图/验收断言的消费者会多加 1；目前 UI 未消费 counts，属对外 API/审计数据自相矛盾（低）。
- **修法**：`analysis_failed` 用 `elif` 或从 `counts` 移除该 key（改为单独 `error_count`），或在计数处 `continue`；保持各 bucket 互斥。
- **测试建议**：`sum(_decision_counts([build_analysis_failed_finding(["x"])]).values()) == 1`；混入普通 HUMAN 时仍一致。
- **信心**：确认（已复现）。

### PIPE-10 · P2 · BUG · **r883 仍存在** — `_temporal_fuse` 按 (risk_type, location, rule_id) 聚合，同帧同类型同位置多实例被并成 1 条

- **位置**：`src/pipeline.py:749-761`（bucket key 752，`best = max(...)` 757，`RiskFinding.from_dict(best.to_dict())` 758）。
- **证据原文**：`key = (finding.risk_type, finding.location, getattr(finding, "rule_id", ""))` / `buckets.setdefault(key, []).append((frame_index, frame_name, finding))` / `best = max(items, key=lambda x: x[2].confidence)[2]` / `item = RiskFinding.from_dict(best.to_dict())`。
- **触发条件**：单帧（图片）中同一 `risk_type`、同 `location`、同 `rule_id` 的两条 finding（如两处不同位置的洒漏被抓为同 location，或同一条规则给两个无标签瓶各一条）；或视频每帧里的多个实例。不同 `evidence`/`bbox`/`instance_id` 被忽略。
- **影响**：多条独立风险证据合并成一条（只留置信度最高那条的 evidence/bbox），风险条目数、实例覆盖和审计证据都少报；`frames_seen`/`persistence` 也按合并后算。
- **修法**：key 在同帧内加入 `instance_id`/`bbox`/`evidence` 或 rule fact id，只在跨帧时按 track/instance 聚合；或保留 items 里的所有 evidence/bboxes 到融合结果。
- **测试建议**：构造同一帧两条 `RiskFinding`（同 type/location/rule_id，不同 evidence/bbox）→ 断言 `_temporal_fuse` 返回 2 条；跨帧同实例仍能合并。
- **信心**：确认（静态，旧审计 P3-3 原样）。

### PIPE-11 · P2 · BUG · **r883 仍存在** — `rule_counts` / `ppe_zoom_hits` / `goggles_veto` 只在 self 上累加，不重置不落报告

- **位置**：`src/pipeline.py:400-405,487,508`。
- **证据原文**：`self.rule_counts = getattr(self, "rule_counts", {})` … `self.rule_counts[rule] = self.rule_counts.get(rule, 0) + n`（402-404）；`self.ppe_zoom_hits = getattr(self, "ppe_zoom_hits", 0) + 1`（487）；`self.goggles_veto = getattr(self, "goggles_veto", 0) + 1`（508）。无 reset、无任何读出来源。
- **触发条件**：同一 pipeline 实例连续分析多个样本（PipelinePool 正常复用）且命中证据规则/PPE zoom/护目镜否决。
- **影响**：跨样本累计的“死状态”，不进报告不供展示，后续维护者若读取会把上一样本的数字当成本样本；本次没有发现它影响结果（r883 P3-2 原样）。
- **修法**：删除；或 `analyze()` 开头清零并写入 `report.config`。
- **测试建议**：同一实例分析两次，断言若暴露则第二次为本次值。
- **信心**：确认（静态）。

### PIPE-12 · P2 · BUG · **r883 仍存在** — `_save_report` 的 JSON/MD 直接 write_text 非原子

- **位置**：`src/pipeline.py:862-868`。
- **证据原文**：`json_path.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")`；`md_path.write_text(self._render_markdown(report), encoding="utf-8")`。
- **触发条件**：写 JSON/MD 过程中进程被杀/磁盘满/并发读取；尤其是 CLI 路径（server 之后还会原子重写 JSON 并重新渲染 MD，CLI 没有）。
- **影响**：留下半截 JSON 或旧 JSON+新 MD；server 启动 `sync_reports` 会 `JSONDecodeError` 静默跳过该报告，`/api/latest` 读半截；CLI 报告直接损失（r883 P3-14 原样）。
- **修法**：同目录唯一临时文件 + `os.replace`（JSON/MD 皆然），失败保留旧版本。
- **测试建议**：monkeypatch write 中途抛错，断言旧报告仍在且可解析；并发读取不出现半截。
- **信心**：确认（静态）。

## 4. 与旧审计 / 其他审计的交叉

- **已修，不重复**：r883 P0-1（server 路径把 analysis_errors 变 `analysis_failed` 伪 finding 并进复核队列，`mainpath_wiring_r884.py:152-194,851-854`）；r883 P1-1（server 用最终 payload 重渲染 MD，server 3815-3832）；r883 P1-4（上传 sample_id 归一化）；r883 P2-3（Anthropic base_url 默认，transport 侧）。
- **r883 仍存在（本文件/本范围）**：P3-3 → PIPE-10；P3-2 → PIPE-11；P3-14 → PIPE-12。
- **r883 仍存在（跨文件，不重复计数）**：P2-6 / P2-8「待复核」口径（`/api/events` queue_count = 所有非 rejected/resolved；`/api/events/review-queue` = HumanReviewLoop.list_pending 再按 reasons 过滤；`summary.pending_review`/`pending_review` 由 `_pending_review_count` 另外算）在 r884 增加 `auto_candidate` 后仍不一致：auto_candidate 的 confirmed finding（无 needs_human_review / human_review_reason）被 pending_review 与 queue_count 计数，却不会出现在 review-queue。属 server/events 范围，仅记交叉；r883 已提。
- **与 audit-llm LLM-01 重叠**：PIPE-03（同一事实的 pipeline 侧；建议合并，不重复计）。
- **与 R896-S3-10 相邻**：server3 报的是「非法长 camera_id 被静默换成 upload scope」；PIPE-01 是「默认 UI 根本不传 camera_id，所以每个上传天然独立 scope」——不同触发条件，互补。
- **r788 未接主线**：`mainpath_orchestrator_r788.py` 整个状态机仍仅离线 replay（`wired_into_default_pipeline: False`，doc §8.1 如实声明）；不算缺陷，仅记录未接线。

## 5. 复核过但未报（避免误报）

- `AlertDebouncer` 的共享锁（`_DEBOUNCE_LOCKS` + normcase abspath）、`_save` 临时文件 replace、`snapshot()` 同锁读、`same report_id` 幂等、连续同 `content_hash` 去重：读码与 `test_debounce_r895.py`（含 8 线程并发）一致，未见新漏洞。
- `judge_and_annotate` 的 `auto_gate` 需要 `status=confirmed` + `auto_decision_allowed is True` + `not needs_human_review`，`_gate_reasons` 覆盖 coverage/uncertain/warning 等；这是 PIPE-06 只在纯判官上的原因。
- `wire_analysis` 的 analysis_failed 幂等（`any(risk_type==ANALYSIS_FAILED)`）、`routing.fallback=human_review`、`summary.analysis_failed` 字段、`human_review_enabled=false` 时 counts/alert 不升级 AUTO：代码路径核对一致。
- `mainpath_orchestrator_r788` 的 `evidence_reused` 处理：AUTO 复用帧不涨 streak；HUMAN/NONE 复用帧会重置，`tests/test_orchestrator_cacheguard_r895.py:65-84` 明确断言这是预期（“reused flag does not stop human or no_candidate resets”），不按注释误报；rollback_to 的 ledger 先校验再检查 checkpoints，负索引/越界由 `EvidenceLedger.rollback_to` 拒绝（`autonomous_risk_orchestrator.py:400-426`），未见状态错位。
- `_render_markdown` 的 `effective`/`rejected` 分区、`_fmt_counter`、`report.config` JSON 落盘、`_render_sensor_fusion_prompt` 的“不把传感器报警写成可见事实”提示：逐行未见新错。
- `wire_analysis` 的 `scope_camera` 空 report_id → `"default"`：仅直接调用 `wire_analysis` 且不给 report_id/camera_id 时才发生；server 每次在 3733 先填 `report_id`，故未单列（可在 PIPE-01 修法里顺带杜绝）。

## 6. 已读行号 / 未覆盖

| 文件 | 行数 | 已读（read 顺序） | 覆盖 |
|---|---:|---|---|
| `src/pipeline.py` | 1219 | 1–300、301–600、601–900、901–1219 | 100% |
| `src/mainpath_wiring_r884.py` | 1052 | 1–280、281–580、581–860、861–1052 | 100% |
| `src/mainpath_orchestrator_r788.py` | 395 | 1–395 | 100% |
| `src/risk_judge_mainpath.py` | 289 | 1–289 | 100% |
| **合计** | **2955** | | **100%** |

- 跨文件核对（非逐行）：`app/server.py` 3600–3840、970–1040、1470–1540 相关段；`src/models.py` 全文 1–214；`src/human_review_loop.py` 40–74、165–284；`src/events.py` 用 grep 查队列 SQL；`src/risk_coverage_policy.py` 全文 1–82；`src/ppe_exemption_policy.py` 60–114；`src/preferences_r885.py` 1–130；`src/runtime.py` 95–294；`src/dispatcher_llm_r884.py` 440–559；`src/lab_memory.py` 72–142、178–250；`src/agents.py` 41–160、1280–1360、1460–1600、1850–1945、2000–2074；`src/evidence_rules.py` 1–125；`src/autonomous_risk_orchestrator.py` 305–454；`src/shadow_evidence_store.py` 180–299。
- 测试：`tests/test_debounce_r895.py` 全文 1–186；`tests/test_wiring_mainpath_r884.py` 1–240、325–564；`tests/test_orchestrator_cacheguard_r895.py` 1–140。**未跑全量 pytest**（只跑上述 3 文件 46 条，全通过）。
- 未覆盖：未联网、未调真实模型、未起浏览器/未做 HTTP 端到端；`agents.py`、`server.py`、`ui/index.html` 只读相关段（其他审计员负责）；未复现与本四文件无关的准确率指标（按用户 21:57 改向不追）。

## 7. 临时复现（只读）

脚本在 `D:\XHHinfo\tmp\audit_pipeline\`（不在仓库）：
- `r1.py` → PIPE-04：`frames_seen 1 frames_total 2 persistence 0.5 confidence 0.85`，`temporal_fusion:persistent`。
- `r2.py` → PIPE-05/PIPE-09/PIPE-08：跨风险 streak=2 + 触发、告警 `risk_types` 只有末帧；`counts` 双计；record_only 的 `needs_human_review=False`。
- `r3.py` → PIPE-02：失败报告 `_render_markdown` 仍输出「需人工优先复核：0 条」「未识别到明确风险…」，无 429 文本。
- `r4.py` → PIPE-08：record_only finding 的 `HumanReviewLoop._reasons` = `['abstain','low_confidence']`（会再入 pending）。
- `r5.py` / `r6.py` → PIPE-06：`auto_decision_allowed` = False/0/None/"false"/"" 时 `judge_risks` 仍 `auto_candidate`；wiring 的 `frame_decision` 被第二道门压回 HUMAN（`judge_decision=auto_candidate`）。
- PIPE-01 证据：`grep camera_id ui/index.html` = 0；`tests/test_debounce_r895.py:56-78` 断言两次默认上传各自 streak=1、无告警。
- PIPE-07：`LabInventory.items()` 每次读盘；`inventory_block` 只在 pipeline `__init__` 生成；`runtime.py` 池 key 不含 inventory。

## 8. 做对了什么（防误报）

- r884 失败兜底（**server 路径**）确实进 events/复核队列：`analysis_failed` 伪 finding + `summary.analysis_failed/analysis_error_count` + `_build_routing` 的 `fallback=human_review` + UI 的 `analysis_errors` 渲染；r883 P0 在 Web 路径已修（CLI 见 PIPE-02）。
- `AlertDebouncer` 的跨实例共享锁、`state.json` 原子替换、`same report_id` 幂等、同内容 hash 去重、8 线程并发不丢 streak 的测试（`test_debounce_r895.py:97-131`）通过。
- `judge_and_annotate` 对 coverage gap / status!=confirmed / needs_human_review / auto_decision_allowed != True 都有 gate；mock 模式永不 auto；判官异常 catch → fail-closed 到人审（对非 ppe 项）。
- `wire_analysis` 的 `analysis_failed` 幂等、`record_only` 不升 auto、`summary` 重算 consistent（除 PIPE-09）、`compact_routing` 只传摘要。
- `_temporal_fuse` 的重复帧内容/感知哈希聚类（md5 + 16×16 灰度差 2.5）、跨帧时间范围文字、单帧不确定标注；`_resolve_sensor_events` 的 sample/time window 过滤与“非法事件保留让 schema 显式失败”；`_cluster_frames` 代表元聚类。
- orchestrator 的守恒边界检查、fail-closed、rollback（ledger 校验优先）、断点 checkpoint deepcopy，`test_orchestrator_cacheguard_r895.py` 通过。
- 无新 SECURITY 结论：本四文件未发现可入手的路径穿越/密钥回显/任意写；`AlertDebouncer` 只写 `alerts_dir` 下的 state/alerts，`camera_id` 120 截断；判官纯函数无 I/O。

---

*方法限制：未做真实 HTTP/浏览器端到端；`camera_id` UI 缺失、CLI 无 wire 为全仓 grep + 代码路径；`_reasons` 复现为单函数调用；其余均给出文件行号，可逐条复核。*
