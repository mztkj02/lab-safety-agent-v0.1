# Pipeline 真实角色映射与模型配置审计（1218noon / 466a2cf）

- 基线：分支 `1218noon`，HEAD `466a2cf`；`configs/strategy_current.json` 未改动（SHA256 前缀 `87AE67F7A4E1`，version `v0.9-rules-fast`）。
- 方法：只读读码 + 两个零网络内存探针 + 既有 API 报告元数据旁证；**未改代码、未调用真实模型 API、未跑/调 blind_v1，未使用 blind_v2 临时标签**。
- 范围：`pipeline.py`、`agents.py`、`risk_rules.py` 关键路径，及 `focused_review.py`、`evidence_rules.py`、`ppe_zoom.py`、`lab_items.py`、`llm.py`、`risk_forecast.py`、`strategy_current.json`。
- 说明：写作期间 HEAD 前进到 `8aaca00`（`Add explicit model settings override and Kimi Code preset`，只改 `src/llm.py`、`app/server.py`、`ui/index.html`、`tests/test_gui.py`；本审计依赖的 `pipeline.py`/`agents.py`/`risk_rules.py`/`focused_review.py`/`evidence_rules.py`/`strategy_current.json` 均未变）。本报告引用行号与结论均以 `466a2cf` 为基线；settings override 新行为不在本报告范围。探针为内联 Python（未在仓库保留独立脚本/JSON），关键输入与输出抄录在 §8。

## 0. 结论摘要

1. **默认配置确实是“模型出结构化 facts → 规则出判定 → 确定性阈值复核 → 硬编码顺序统筹”**：`perception.use_llm=true`，`analysis.use_llm=false`，`review.use_llm=false`，`arbitration.mode=deterministic_rules`；`evaluation` 仍是 `pending_api_evaluation / approved=false`。
2. **默认唯一“判定者”是 `risk_rules.evaluate_risk`**，不是 `RiskAnalysisAgent` 的 LLM：后者在默认规则模式下只把 `rule_findings` 原样转成 `RiskFinding`，可选 LLM 只能补 `recommendation`，默认 0 次模型调用。`evaluate_risk` 按规则卡给出 `status / severity / confidence / rule_id / evidence_chain`。
3. **默认“复核者”是 `EvidenceReviewAgent` 的确定性阈值回退 + `_finalize_rule_arbitration`**：`use_llm=false` 时不调模型；规则已为 `uncertain/rejected` 的不允许升级，已 `confirmed` 的仅在置信度 `<0.45` 或证据 `<8` 字时被阈值降级。`arbitrate_findings`（local/cloud 双候选旧链）**不在默认路径上**，因为默认 `PerceptionAgent` 的输出没有 `arbitration` 键。
4. **统筹调度已经是确定性代码**（`pipeline.analyze` / `_analyze_frame` 的固定顺序与 if/env 开关，无 LLM 规划器；模型只产数据和可选 `crop_region` 请求），**但还不是“单一最终裁决点”**：`evidence_rules`、`evidence_recheck`、后置 `ppe_zoom`、goggles 否决、`focused_review`、跨帧 `_temporal_fuse`、传感器融合 findings 都可能在复核之后改/加结论，且多数不回写 `arbitration`。默认启用项中，跨帧融合对视频会改判；单帧不受影响。
5. **“主 VLM 只调 1 次/样本”目前不成立**：按默认 `analyze` 代码路径，单帧最少 3 次 VLM 调用（实验室物品识别 1 + 合并感知 1 + 实验室场景强制障碍物预检 1；`_analyze_frame` 级零网络探针实测 2 次，见 §8.2），另按事实触发 confidence 修复 / 易燃近热 / 人物头部 PPE / 补漏 / 局部裁剪；73 份既有 API 单帧报告实测 `model_calls=3~6`，全部是同一个导入模型。
6. **模型共用现状**：`self.llm` 一个实例被所有 LLM 角色共用（感知各子调用、物品识别 VLM、复核 LLM、证据复审、PPE 头部复核、分析建议）；唯一独立配置的模型通道是 `focused_review`（`SAFETY_FOCUSED_DS_*`，默认关）。**“导入一个强多模态模型”当前等于全链路共用**；若再让 focused/review 指向同一模型，只能算同源自检，不能算独立第二意见。
7. **不能交给小模型的核心工作**：① 细粒度事实采集（PPE、标签/可读性、距离/紧邻、敞口、放置位置、食品/试剂区分）；② 独立证据复核与任何“升级为 confirmed”的权力；③ 状态/等级/置信度判定与仲裁；④ 统筹、预算/路由、预测门控。`reports/local_vlm_smoke/result.json` 的单图冒烟里 `qwen2.5vl:3b` 用时 9.46 s，输出是中文自由格式（非既定 schema），`PPE=null`、`可见风险=null`，并把“红色液体/透明液体”当试剂——只适合初筛/描述/离线演示/人审辅助，不得终判或独立复核。
8. **最小角色配置**：`P`（强多模态主模型，唯一启用的模型角色；所有事实采集/裁剪/补查共用）+ `J`（`evaluate_risk` 规则，确定性）+ `R`（确定性阈值复核 + 单一裁决写回，无模型）+ `O`（代码统筹，无模型）；`A`（建议 LLM）、`review.second_model`、`focused` 第二意见、`forecast` 全部默认关闭。只有确实需要独立第二意见时，才增加**异 provider / 异模型族 / 异凭据**的 `review.second_model`，且只允许“补结构化 facts 重入规则”或“仅下调/驳回”，不得自由直出 confirmed。

---

## 1. 默认配置与开关事实（HEAD）

`configs/strategy_current.json`：

- L4–14：`default_architecture = {perception: vlm_structured_facts, analysis: deterministic_rules, review: deterministic_evidence_review, arbitration: deterministic_scheduler}`；`evaluation_status = pending_api_evaluation, approved=false`。
- L38–54：`perception.use_llm=true`、`combined_precheck=true`、`max_tool_rounds=1`、`high_confidence_threshold=0.85`；`analysis.use_llm=false`；`review.use_llm=false`、`skip_high_confidence=true`、**`evidence_rules=[]`**。
- L31–37：`use_rules/use_memory/use_review_agent/use_agent_tools/use_risk_rules` 均为 `true`。
- L56–63：`arbitration.mode=deterministic_rules`；`audit_fields=[input, review_opinion, selected_source, reason]`。
- 当前工作区与进程环境：`SAFETY_FOCUSED_DS_REVIEW`、`SAFETY_RECHECK`、`SAFETY_PPE_ZOOM`、`RISK_FORECAST_ENABLED` 均未设置；`strategy_current` 无 `agents.perception.ppe_zoom` 键；`reports/sensor_events.json` 不存在。因此 focused、recheck、后置 ppe_zoom/veto、forecast、传感器融合默认不触发。CLI `--mode` 默认 `multi_agent`（`main.py:399`）；“默认”均指真实 API 非模拟模式（`llm.is_simulated=false`）。

---

## 2. 真实映射：谁在判定 / 复核 / 统筹

| 阶段或角色 | 实际执行者（HEAD） | 类型 | 默认调用模型？ | 关键代码证据 |
|---|---|---|---|---|
| 输入解析 / 视频抽帧 | `_resolve_inputs` + `VideoFrameExtractor` | 确定性代码 | 否 | `pipeline.py:651-674` |
| 传感器事件融合（可选） | `sensor_fusion.fuse_events` → `_fusion_risk_to_finding` | 确定性规则 | 否 | `pipeline.py:119-124,170-180,1004-1057`；仅传入事件或事件文件中存在样本匹配时触发 |
| 实验室物品识别 | YOLO + OCR + 化学相检测 + **同一主 VLM 的一次 `lab_inventory` 调用** | 混合：本地检测 + VLM | 是（1 次/帧，若 taxonomy 存在） | `pipeline.py:278-302`；`lab_items.py:388-461,543-622`；`lab_items` 还会作为 `_base_item_rows` 并入 `facts.items`（`agents.py:405-464`），同时注入提示和报告；试剂名称/身份受 OCR/登记表门控（`lab_items.py:583-600`） |
| 场景感知 / facts 生产 | `PerceptionAgent._run_combined`（`self.llm`） | VLM（主模型），默认多子调用 | 是 | `agents.py:223-392,949-1131`；`pipeline.py:317-330` |
| **风险判定** | `risk_rules.evaluate_risk(facts)` | **确定性规则**（不接收图片、不调模型） | 否 | `risk_rules.py:1-6,2088-2150`；在感知内 `agents.py:961,982,992,1006,1018,1062,1078,1096` 反复计算，`pipeline.py:340-347` 仅兜底 |
| 风险分析 Agent | `RiskAnalysisAgent._run_rule_candidates` | 规则透传；可选 LLM 仅写处置建议 | **否**（默认 `analysis.use_llm=false`） | `agents.py:1423-1424,1574-1650,1652-1669`；保持 item 的 status/severity/confidence 不变，LLM 只填 recommendation |
| 证据复核 Agent | `EvidenceReviewAgent.run` + `_fallback_verdict` | **确定性阈值复核**；可选 LLM 同源复核默认关 | **否**（默认 `review.use_llm=false`） | `agents.py:1761-1999`；`use_llm=false` → `verdicts={}` → `_fallback_verdict`（L1943-1950）；`min_confidence=0.45`、`min_evidence_len=8` |
| 最终仲裁（单链） | `_finalize_rule_arbitration`（由复核 Agent 调用） | **确定性代码** | 否 | `agents.py:1702-1748`；写 `input/review_opinion/selected_source/reason`；`selected_source="review"` 仅当状态或等级变化，否则 `"rules"` |
| 旧双候选仲裁 | `risk_rules.arbitrate_findings(local, cloud, review, facts)` | 确定性计分（含“专长加权”） | 否（且默认不走） | `risk_rules.py:1090-1253`；调用条件 `agents.py:1483-1491`、`pipeline.py:365-381` 要求 `perception["arbitration"]` 为 dict；默认 `_run_combined` 输出无此键（`agents.py:1110-1117`） |
| 确定性证据规则 R1–R5 | `evidence_rules.apply_rules` | 确定性规则 | 否 | `pipeline.py:387-401`；默认配置 `[]` ⇒ `enabled_rules=()` ⇒ 实际关闭；`evidence_rules.py:68` 的 `("R1","R2","R4","R5")` 未被默认配置采用 |
| 推测词证据复审（可选） | `agents.evidence_recheck`（`self.llm`） | LLM（同主模型） | 仅 `SAFETY_RECHECK=1` | `pipeline.py:407-410`；`agents.py:1366-1421`；只把 confirmed 降为 uncertain，不回写 arbitration |
| 后置 PPE 头部裁剪 + goggles 否决（可选） | `ppe_zoom.scan_image`（逐人头部裁剪，`self.llm`）+ YOLO `has_goggles` | VLM + 检测器 | 仅当 `strategy.agents.perception.ppe_zoom=true` 或 `SAFETY_PPE_ZOOM=1`；默认两者皆无 → 关 | `ppe_zoom.py:30-43,115-158`；`pipeline.py:413-462`。注意感知内部另有一次 `_inspect_ppe_zoom`（见 §2.1），那次默认在实验场景运行、结果先并入 facts 再走规则 |
| 定向第二意见（可选） | `focused_review.review_image`：独立构造 `OpenAICompatibleVisionLLM`，读 `SAFETY_FOCUSED_DS_API_KEY`/`COMMANDCODE_API_KEY`、`SAFETY_FOCUSED_DS_BASE_URL`、`SAFETY_FOCUSED_DS_MODEL` | **第二模型（默认 DeepSeek flash via commandcode）** | 仅 `SAFETY_FOCUSED_DS_REVIEW=1/true/on/yes/triggered/all` | `focused_review.py:49-63,228-242`；`pipeline.py:464-467`；输出**直出 confirmed 0.85**，不重入规则/仲裁（`focused_review.py:283-303`） |
| 跨帧时间融合 | `_temporal_fuse` | 确定性后处理 | 否 | `pipeline.py:678-764`；在复核/仲裁之后运行，可改 confidence（瞬时 ×0.7、持续 +0.05）与 confirmed→uncertain/needs_human_review；`arbitration` 原样复制 |
| 传感器融合 findings | `_fusion_risk_to_finding` | 确定性规则 finding | 否 | `pipeline.py:170-180,1021-1057`；在仲裁后追加，`arbitration={}`、`review_verdict="sensor_fusion"` |
| 风险预测（可选） | `RiskForecaster.forecast`（numpy 逻辑回归） | 统计后处理，非 LLM | 否 | `pipeline.py:254-263`；`risk_forecast.py:345-433`；`RISK_FORECAST_ENABLED` 真值且非模拟才执行；只写 `report.risk_forecast/config`，不改 findings |
| **统筹 / 调度** | `pipeline.analyze` 与 `_analyze_frame` 的固定顺序、if 条件和 env/strategy 开关 | **确定性代码** | 否 | `pipeline.py:101-270,304-471`；无独立“调度 Agent”实例；`pipeline.py:374-379` 的 `"调度 Agent"` 只是旧仲裁分支里的硬编码 trace 标签 |

### 2.1 感知内部：一个“场景感知 Agent”名下的多次 VLM 子调用

`PerceptionAgent._run_combined`（`agents.py:949-1131`）里，代码按确定性条件决定要不要追加一次 VLM：

- 首次合并观察 `perception_combined`（`agents.py:959-960`），提取 facts 并 `evaluate_risk(facts)`（L961）。
- 实验室场景**总是**追加 `perception_obstruction`（L964-982）；即使无风险也执行。
- `_needs_confidence_repair` 为真时追加 `perception_confidence_repair`（L984-995，可重试 1 次）。
- 实验场景、无工具请求且命中热源/加热词面时追加 `perception_flammable`（L997-1009；内部最多再有 link/fuel repair/retry 调用，`agents.py:756-813`）。
- 实验场景且 `_needs_ppe_zoom` 为真时逐人调用 `ppe_zoom`（L1011-1025 → `ppe_zoom.py:130-151`）；YOLO 无人/依赖不可用则 0 次模型调用，但 trace 的“N 次 VLM”仍会把它计为一轮预检。
- 低置信/关键缺失时，按 `_missing_precheck_tasks` 做一次合并补漏 `perception_combined_followup`（L1032-1065）；补漏后再缺 confidence 可再修复一次。
- `tool_requests` 仅保留 `crop_region`（`agents.py:499-501`），低置信且注册表可用时执行并重问一次（L1066-1080）。`search_rules/search_cases/detect_objects` 不会真正执行；默认提示还明确说它们已由系统复用，不要重复申请（`agents.py:376-377`）。
- **`_facts_from_result` 只把观察/预检字段整理成 facts；风险结论始终再由 `evaluate_risk` 生成**（L404-480, L961 等）。`result.get("findings")` 只保存在输出的 `model_findings` 里（L1115），不进入默认 findings。

因此看代码，**“感知”其实是“1 个主 VLM 被代码编排多次调用产 facts”**，不是 1 个模型自由决定一切；也不是 1 次调用。

### 2.2 复核之后的写/改/加：默认与可选

在 `EvidenceReviewAgent`（默认确定性阈值）之后，`_analyze_frame` 仍有以下后处理（`pipeline.py:365-469`）：

1. 旧 `arbitrate_findings`：仅 `perception.get("arbitration")` 为 dict；默认 combined 输出无此键 → **跳过**。
2. `evidence_rules.apply_rules`：配置 `[]` → **空操作**；若显式改 `["R1","R2"]`，可将 confirmed 降为 uncertain（`review_verdict="rule_downgraded"`），但不更新 `arbitration`、`rule_status`、`needs_human_review`；会把 `reviewed` 中条目改掉，而 `frame_rule_findings` 里的原始快照仍是旧状态（除非走传感/规则重算）。
3. `evidence_recheck`：默认关；开了之后用主模型再看一次图，只降级，不回写 `arbitration`。
4. 后置 `ppe_zoom` + goggles veto：默认关；开了之后可能以 `_rule_finding_to_risk(evaluate_risk 新行)` 替换原 `ppe_missing`（新 finding 的 `arbitration` 来自 `evaluate_risk` 行，通常为空）或直接加 `PPE-ZOOM` 的 uncertain；goggles veto 直接把 confirmed 改 uncertain/`review_verdict="goggles_detected_veto"`，不改 `arbitration`。
5. `focused_review`：默认关；开了之后 `reviewed.extend(...)`，追加的 confirmed/0.85 没有 `rule_id` 规则来源、`rule_status=""`、`arbitration={}`、无 `needs_human_review`，且此后不再有复核/仲裁。`ppe_missing` 在 `focused_review.py:221-223` 被剔除，本通道不会直出 PPE。
6. 跨帧/传感：见 §2 表；在所有帧复核后执行，`pipeline.py:168-180`。单帧图片不触发时间融合；传感器仅在有事件时。

---

## 3. 判定 / 复核 / 统筹：谁真正“说了算”

- **判定（severity/status/confidence/证据链）**：默认 `evaluate_risk`。规则卡覆盖 `flammable_near_heat / food_or_drink / ppe_missing / reagent_management / spill_or_obstruction / packaging_damage / container_bulging`，关键事实不全 → `uncertain`，有排除条件 → `rejected`，全齐 → `confirmed`（`risk_rules.py:55-63,132-244,2088-2150`）。`RiskAnalysisAgent` 的 LLM 路径（`agents.py:1495-1558`）在默认 `use_risk_rules=true` 且有 `rule_findings` 列表时不走；即使 `analysis.use_llm=true`，也只改 `recommendation`（L1659-1663 的提示明确说 rule/severity/status/confidence 不得修改，代码 L1598-1635 只取 `got["recommendation"]`）。
- **复核**：默认 `EvidenceReviewAgent` 的 `_fallback_verdict`：规则派生且 `uncertain/rejected` → 保持；`warning` → 直接通过不进复核；其余按 `confidence<0.45` 或 `len(evidence)<8` → uncertain，否则 confirmed（`agents.py:1842-1850,1943-1950`）。这是**阈值复核**，不是第二个独立规则引擎；默认 closed 的 `evidence_rules` 才是“证据规则复核”。随后 `_finalize_rule_arbitration` 记录 `review_opinion.source="deterministic"`、`selected_source="rules"`（未改变时）。`use_llm=true` 时 `_ask_llm`（`agents.py:1952-1999`）用 `self.llm` 看图（失败退回文本），只有“非全部规则 confirmed 且 ≥0.85”时才批量问整批；可 confirmed/rejected/uncertain，但规则派生 uncertain/rejected 想被 confirmed 会被改为 `upgrade_blocked`（L1884-1891），所以**升级被拦、降级/驳回可发生**。它不是独立第二模型，与感知同源。
- **统筹**：`pipeline.analyze` 是代码顺序：`_resolve_inputs` → `_resolve_sensor_events` →（逐帧）`_recognize_frame_items` → `_analyze_frame` → `_temporal_fuse` →（有传感器）`fuse_events` + 追加 → `_collect_conflicts` → 写报告 →（可选）forecast。所有“是否再调模型/调哪个预检”的判断都在 `_run_combined` 的 if 条件和策略/env 字段里；模型本身没有调度权（只有 `crop_region` 申请权，且默认报告 0 次实际工具调用）。**所以“代码统筹”方向已经落地，但现状是“固定顺序 + 多处后置修改”，不是带唯一 finalizer、预算/熔断/单一审计的调度器。**

### 3.1 与目标“代码统筹、模型出事实、规则复核”的逐项判断

| 目标 | 现状 | 判断 |
|---|---|---|
| 模型出事实 | 默认 combined 提示 `只做结构化观察，不给风险结论、不猜试剂名称`（`agents.py:321-383`）；输出 facts/prechecks 再进 `evaluate_risk`；`model_findings` 不进 findings | **基本一致（默认路径）**；例外：`focused_review` 环境开启可直出 confirmed；legacy 路径（`combined_precheck=false` 或模拟）会让模型直出候选 findings、再经默认确定性分析与复核；后置 `ppe_zoom` 策略开启可直出；均为非默认 |
| 规则判定 | `evaluate_risk` 给出状态/等级/置信度；RiskAnalysis 只透传；`_rule_finding_to_risk` 保留 rules | **基本一致**；规则是唯一默认判定来源 |
| 规则复核 | 默认是阈值回退，不是独立规则二遍；`evidence_rules=[]` 实关；`arbitrate_findings` 旧链不在默认；LLM 复核关闭 | **偏弱/名实不完全一致**：“复核”在默认只是阈值兜底；若目标含 R1/R2 证据规则，则当前没有启用；需要显式策略决定 |
| 代码统筹 | 硬编码顺序、env/strategy 条件；无 LLM 选模型/选阶段 | **方向一致**；缺单一最终裁决/全量回写、无每样本硬调用预算、trace “N 次 VLM” 是预检轮数而非实际调用数 |

---

## 4. 模型导入后：谁能共用、谁不能给小模型

### 4.1 现状绑定（HEAD）

- `pipeline.__init__` 只构造一个 `self.llm = get_llm(...)`（`pipeline.py:61`）；`get_llm` 返回 `OpenAICompatibleVisionLLM`（配置来自 `SAFETY_LLM_*` 或 `configs/llm_config.json`），遇异常（如缺 Key）**静默回退 `MockLLM`**（`llm.py:632-638`；配置读取 `llm.py:67-83`；GUI 校验在 `app/server.py:63-78,249-283`）。因此导入的“主模型”会同时被以下全部角色使用：
  1. `LabItemRecognizer._vlm_items`（`lab_items.py:543-561`）；
  2. `PerceptionAgent` 的所有 VLM 子调用（`agents.py:398-401` 及 §2.1）；
  3. `RiskAnalysisAgent._ask_recommendations`（仅 `analysis.use_llm=true` 时，`agents.py:1652-1669`）；
  4. `EvidenceReviewAgent._ask_llm`（仅 `review.use_llm=true` 时，`agents.py:1952-1999`）；
  5. `evidence_recheck`（仅 `SAFETY_RECHECK=1`，`agents.py:1409`）；
  6. 后置 `ppe_zoom.scan_image`（仅策略/env 开启时，`ppe_zoom.py:137`）。
- `focused_review` 是唯一**独立构造**的模型客户端（`focused_review.py:53-63,228-242`；默认 `commandcode.ai` + `deepseek/deepseek-v4.1-flash`）；可通过 env 指向同一导入模型，但代码没有 provider/model 族/凭据独立性校验（只有硬编码 `source: "commandcode"` 写在 evidence_chain 里，`focused_review.py:301`）。
- `risk_forecast` 只用本地 `models/risk_forecast.json` 的 numpy 逻辑回归，不接 LLM；`risk_rules`、`evidence_rules`、阈值复核、`_temporal_fuse`、`fuse_events`、`pipeline` 流程不调用模型。

### 4.2 共用/小模型矩阵

| 角色/子任务 | 当前绑定 | 可共用导入的主模型？ | 可交小模型？ | 理由与边界 |
|---|---|---|---|---|
| 主事实采集：`perception_combined`、obstruction、confidence repair、flammable、缺失补漏、crop 重问、内部 PPE 头裁剪 | `self.llm` | **可以，且现状就是共用**；同属“取事实”，同模型复用可省二次导入 | **不可以作为权威 facts** | 需要细粒度视觉（护目镜位置/手套/实验服、标签可读性、开口/密封、距离与紧邻、是否实验区等）与严格 JSON/confidence；小模型漏检/幻觉会被规则直接放大或误杀。仅可做离线初筛/人审提示，不得产 facts、不得抑制云端事实 |
| 实验室物品识别 `lab_inventory` | `self.llm` | **可以共用同一强 VLM**；1 次/帧 | **不建议作为权威 facts** | 需开放词表物品/位置/bbox；试剂名受 OCR/登记表门控（`lab_items.py:583-600`），但输出会作为 `_base_item_rows` 进入 `facts.items`（`agents.py:405-464`）并注入提示/报告；弱模型会直接污染规则输入，不是纯展示 |
| EvidenceReview 的 LLM 复核（`review.use_llm=true`） | `self.llm` | 技术上可以，但**与感知同源，不构成独立复核** | **不可以承担可升级/可终判的复核** | 默认关；开则仅在非全部规则高置信时整批问；只应视为同源自检/降级守卫；若弱模型误驳回 confirmed 会造成漏报 |
| `evidence_recheck`（`SAFETY_RECHECK`） | `self.llm` | 可以（同源自检）；默认关 | 不建议 | 只对含推测词的 confirmed 再问一次图，只降级不改升级；弱模型误判会压真阳性；且不回写 arbitration |
| `focused_review` 第二意见（env 开启） | 独立的 `OpenAICompatibleVisionLLM`（`SAFETY_FOCUSED_DS_*`） | 仅当指向同一模型；但**同源、不算独立第二意见** | **不可以** | 当前直出 confirmed 0.85、绕过规则和仲裁；`ppe_missing` 被 discard；无独立来源/人审字段。若要“独立升级”，必须异 provider+异模型族+异凭据（`orchestration_model_design.md` 同结论）；小模型不适合做独立证据源 |
| `RiskAnalysisAgent` 的建议 LLM（`analysis.use_llm=true`） | `self.llm.complete_json` | 当前只能共用主模型（单 `self.llm` 无 role 级客户端；把主模型换成便宜文本模型会同时拖垮感知） | **未来 role 级配置后可交给小模型，且仅限非权威建议** | 代码只读 `recommendation`；不改 status/severity/confidence；默认关；无证据表明有增益，最小配置保持 off |
| `risk_rules.evaluate_risk` / `EvidenceReview` 阈值 / `arbitrate_findings` / evidence_rules / temporal / sensor fusion | 纯 Python / numpy | **不是模型角色**，不可“共用”；不得交给任何 LLM（大小都不行） | **不可以** | 判定必须可复现、可审计、零模型成本；尤其不得让 LLM 仲裁/改规则输出 |
| 统筹 / 工具路由 / 预算 | `pipeline.py` Python 代码 | 不是模型角色 | **不可以** | 路由/阶段必须可回放，LLM 只增不确定性/延迟；模型最多申请 `crop_region`，不能决定流程 |
| `risk_forecast` | numpy 逻辑回归 JSON | 不接导入模型 | 不适用 | 默认关；只做后处理排序/分流，不是证据、不作门控，不改 findings |
| 本地小模型（如 qwen2.5vl:3b） | 无独立槽位；要走 GUI 导入则只能作为主模型（且默认禁 localhost/私网，需 `SAFETY_ALLOW_PRIVATE_LLM=1`，`app/server.py:63-78`） | 不应作为主模型共用 | 只能离线/初筛/人审辅助 | 单图冒烟：9.46 s，非 schema 中文输出，`PPE=null`、`可见风险=null`，凭外观猜“红色/透明液体”；不能进实时主链、不能终判、不能做独立复核（详见 `reports/local_vlm_smoke/result.json`，单样本，非评测） |

**一句话**：**一个强多模态 VLM 可以且当前已经服务“所有取事实/看图”的职责（P 角色下的多个子调用）；但“判定、复核裁决、统筹、预测”不是模型职责，不能共用模型，更不能交给小模型；第二模型要想叫“独立”，必须异源且不能被当装饰。**

---

## 5. 最小角色配置建议（不改现有默认行为，先设计契约）

| 角色 ID | 执行者 | 默认 | 权限/约束 | 模型归属 |
|---|---|---|---|---|
| `perception.primary` | 强多模态 VLM（当前 `self.llm`） | **唯一启用的模型角色** | 只产结构化 facts/预检；可做物品识别、裁剪/放大、confidence 补全；不直接产 confirmed；非法 confidence/check_type 归零/不确定 | 导入的强多模态模型；`provider/model_family/base_url/model/api_key_ref/timeout/max_calls/independence_group` 固定并落盘 |
| `judgment.rules` | `risk_rules.evaluate_risk` | 常开 | 状态/等级/置信度/证据链唯一来源；规则卡+版本固定 | **无模型** |
| `review.deterministic` | 阈值回退 + `_finalize_rule_arbitration`（未来统一 finalizer） | 常开 | 规则派生只能保持或下调；不能把 uncertain/rejected 升为 confirmed；所有后置修改必须经此回写 `arbitration` | **无模型** |
| `review.second_model` | 独立第二模型（可选，当前仅 focused 雏形） | **off** | 仅定向触发（uncertain/低置信/高风险遮挡/跨帧冲突/无规则覆盖）；只补 facts 重入规则或仅下调/驳回；升级必须异 provider+异族+异凭据；硬预算/超时/熔断；失败回落确定性复核 | 异源模型；不得与 `perception.primary` 共用同一模型/凭据；**不可用小模型** |
| `analysis.advisory` | `RiskAnalysisAgent` 可选 LLM | **off** | 只写 recommendation；不写 status/severity/confidence | 当前实现下只能共用主模型；未来 role 级配置可单配便宜文本模型，仍非权威 |
| `orchestrator` | Python 流程/状态机 | 常开 | 阶段顺序/触发/预算/超时/重试/版本/回滚/审计；不判风险 | **无模型** |
| `forecast` | numpy 逻辑回归后处理 | **off** | 只排序/分流，不改 findings、不作证据/门控 | 本地模型文件，非 LLM |
| `local_assist` | 小 VLM（仅初筛/描述/人审辅助/离线演示） | 不在主链 | 不得产权威 facts、不得终判/独立复核、不得抑制云端发现；标 `local` | 可选，离线 |

**落地最小集**：只配置 `perception.primary` 一个导入模型（覆盖当前 `self.llm` 的全部看图调用），`judgment.rules`、`review.deterministic`、`orchestrator` 保持纯代码；`analysis.advisory`、`review.second_model`、`focused`、`forecast` 默认关。**不要为了“三角色各有模型”而给 analysis/review 各配一个模型**——当前默认已有 0 次 analysis/review 模型调用，维持它是成本最低、审计最干净的最小配置。只有在能证明“增量召回/ΔFPR > 0、且异源独立”后，才为 `review.second_model` 增加一个异 provider 模型（且只能进 §5 的受限路径）。

---

## 6. 与 `orchestration_model_design.md` / `focused-review-audit` 的交叉核对

**一致（已独立复现/读码确认）**：

- 默认仅感知调模型；analysis/review 默认 `use_llm=false`；仲裁是确定性；`evaluation=pending_api_evaluation/approved=false`。
- `evidence_rules=[]` 使 R1/R2 实际为关闭（`pipeline.py:387-397` 的代码默认值 `"R1","R2"` 只在配置键缺失/非 list 时生效）。
- `focused_review` 默认 env off；开启则直出 confirmed/0.85，绕过规则与仲裁；PPE 被 discard；属 latent blocker。
- `arbitrate_findings` 的 local/cloud “专长加权”不是默认互证；`upgrade_blocked` 方向正确。
- `forecast` 默认关、只后处理、不改 findings；本地小模型不适合权威角色。

**需要补进（或与设计稿措辞对齐）的差异/边界**：

1. **默认没有调用 `arbitrate_findings`**：默认 combined 路径 `perception` 输出没有 `arbitration` 键，故 `pipeline.py:365-381` 与 `agents.py:1483-1491` 的旧双候选分支不执行；“调度 Agent”trace 也不出现。默认 `arbitration` 是 `EvidenceReviewAgent` 调 `_finalize_rule_arbitration` 写的单链四字段。既有 73 份报告里 148/148 findings 的 `arbitration` 只有 `input/review_opinion/selected_source/reason`，没有 `local_status/cloud_status/local_opinion/cloud_opinion`，也印证这一点。（`focused_review_audit_probe` 的上游 fixture 提供了 `arbitration` 输入，所以它观测到了 `arbitrate_findings` 事件；真实默认 combined 不会。）
2. **“复核默认走确定性”不等于“复核会产生不同结论”**：默认阈值回退在大多规则 confirmed 上只是形式通过（`selected_source="rules"`）；148/148 报告 `status=rule_status=review_verdict`、`selected_source=rules`。`selected_source="review"` 可能是确定性阈值降级（`review_opinion.source="deterministic"`），不一定是 LLM；审计应同时看 `review_opinion.source`。
3. **“主 VLM ≤1 次/样本”是目标不是现状**：HEAD 零网络 stub 探针在 `_analyze_frame` 观测到 2 个 VLM task（`perception_combined` + `perception_obstruction`），加上完整 `analyze` 的 `lab_inventory`（代码路径，1 次/帧）最少 3 次；抽样 73 份单帧 API 报告实际 3–6 次（`glm-4v-flash`，同一模型）。因此“成本上限/预算/调用次数”还需单独实现，不能按 1 次假设。
4. **仲裁后的 mutate 清单还需加上“默认启用”的跨帧融合与可选传感器融合**：`_temporal_fuse` 可在视频多帧时把 confirmed 降为 uncertain/改 confidence，而 `arbitration` 仍复制旧值、`rule_status` 仍是原 confirmed；`_fusion_risk_to_finding` 追加的条目没有 arbitration。设计稿只列了 evidence_rules/head-zoom/否决/focused，建议把这两条纳入“无 finding 绕过裁决”的验收。
5. **模型角色配置尚未落地**：默认没有 per-role provider 配置；`self.llm` 单实例被全部看图/文本角色共用；`focused` 只有 env 级独立配置；`get_llm` 异常时回退 Mock。导入模型前需要能力 smoke 与显式 `mode=api` 校验，否则可能“看起来导入了，实际跑的是 simulated”。
6. **R1/R2 的 intended default 需 lead 明示**：若策略本意是关闭（当前 `[]`），应删掉/修正 `pipeline.py:387` 的 `("R1","R2")` 回退与注释，避免“代码认为开着、配置实际关着”；若本意开启，则应回写审计并纳入上述验收。两种情况下 `selected_source/rule_status` 的一致性问题都在。

---

## 7. 后续可接活清单（均另认领；不碰 blind_v1、不跑真实 API 调参；默认关闭、先影子/单测）

已落盘的审计/修复不重复：`focused_review_audit.md`（focused-review-audit）、`orchestration_model_design.md`（orchestration-design）、`gui_screenshot_review.md`、`api_settings_smoke.md`、`user_api_onboarding.md`、lead 的 settings override（`8aaca00` 及对应报告）；下列任务开工前请先在团队聊天室认领，避免和已完成/在跑的任务做重复活用。

1. **统一裁决写回与不变量（P0，需 lead 先定 R1/R2 intended default）**
   - 范围：`src/pipeline.py`、`src/agents.py`、`src/risk_rules.py`、`tests/`（以及 focused 如已解禁后的接入点）。
   - 内容：为所有复核后的状态/等级/置信度变更提供单一 finalizer/审计写回：`evidence_rules`、`evidence_recheck`、后置 `ppe_zoom`、goggles veto、`focused_review`、`_temporal_fuse`、`_fusion_risk_to_finding`。至少保证：任何 status/severity/confidence 变化都有 `arbitration.review_opinion` 与 `selected_source`；`rule_status` 与真实规则原判可区分；`selected_source` 不把确定性阈值误标成独立复核；新增 finding 不携带空 arbitration。
   - 验收：默认策略（focused 关）在既有 dev 报告上仅审计字段变化、decision 不变（需记录 diff 计数）；合成视频/传感器/开 R1/R2/开 focused 四类探针下 audit 覆盖 100%；`upgrade_blocked` 仍拦截规则 uncertain/rejected 升级；禁止在 blind_v1 调参；不修改 `reports/fusion/focused_review_audit_probe.*` 等既有证据。
2. **`focused_review` facts-only 重入规则/仲裁实现（P1，依赖 focused 审计定论；默认保持 env off）**
   - 将 `focused_review.py:209-303` 的追加 confirmed 改为产出结构化 facts（或只作下调/驳回意见），重新走 `evaluate_risk` + 统一仲裁；补 provider/model 族/独立标记/人审字段；`ppe_missing` 仍保持剔除/结构化门控；不得在默认路径产生直出 confirmed。
   - 验收：开启 focused 的探针中，无 `FOCUSED-DS-*` 直接 confirmed；同源/异源标记正确；无独立来源不得升级；默认 off 行为零变化；纯离线/合成 fixture 可复现。
3. **感知模型调用账本与单样本硬预算（P1，独立于 focused）**
   - 范围：`src/agents.py`、`src/pipeline.py`、`src/llm.py`、`tests/`、只读影子报告。
   - 内容：为每次 `analyze_images/complete_json` 记录 `task/role/phase/token或耗时`，使 `report.model_calls` 与 trace 的“N 次 VLM”一致（当前 trace 计预检轮数，可能把不可用的 ppe_zoom 也算一轮）；增加每样本/每帧 `max_calls` 预算与超时/超限降级（预算尽 → uncertain + 人审，不放行）；评估是否把 lab item recognition 或 obstruction 合并以减少固定开销。
   - 验收：合成 fixture 上调用账本与实际相符 100%；超预算时无额外模型调用且 findings 不产生 confirmed；默认策略决策不变（除新增审计字段）；不跑 blind_v1。
4. **模型导入角色能力冒烟 + 最小 roles 适配（P1，建议与 orchestration 后续第 3 项合并，不重复认领）**
   - 范围：`src/llm.py`、`app/server.py`、`tests/`、只读脚本；不改真实配置/真实 Key。
   - 内容：导入新模型时跑一组离线/合成（或用户显式授权的 1–3 张图）能力探针：是否接受图片、是否返回严格可解析 JSON（schema/字段/confidence）、能否输出稳态的 `ppe_precheck`/`reagent_checks` 字段；失败或 `get_llm` 回退 Mock 时在 UI/报告显式标红；角色注册表最小实现仅 `perception.primary` 启用，其余 off；记录 provider/model_family/base_url/model/key_ref（禁明文）/timeout/max_calls/independence_group。
   - 验收：缺 Key、错误 URL、文本模型、JSON 不稳定模型均被拒并提示；真实配置不被测试污染；默认角色只有 perception 调模型；0 真实 Key 泄露；相关单测 + settings 回归通过。
5. **默认路径“无双候选/无误触发”契约测试（P2，可并入 1）**
   - 增加只读单测/内存 fixture：默认 `strategy_current` + combined 路径下，`arbitrate_findings`、`scheduling Agent` trace、`evidence_rules`、`evidence_recheck`、focused、后置 ppe_zoom/veto、forecast 都不应触发；`RiskAnalysisAgent`/`EvidenceReviewAgent` 0 次 LLM；报告中 `rule_id` 非空且 `arbitration` 四字段齐全；确认 `analysis_mode=baseline` 时属对照而非默认。
   - 验收：上述各断言在默认 fixture 通过；打开各可选环境变量时能分别观测到对应触发（作为对照）；不依赖真实 API。

> 不建议接的活：重复跑 focused/pipeline 两份审计；为 analysis/review 各配模型；把规则/仲裁/统筹迁移给 LLM；在默认策略上直接全开 focused/R1R2 后“调参”盲测；把 blind_v2 临时标签当验收金标。

---

## 8. 证据与探针输出（可复现）

### 8.1 零网络内存探针 A：默认规则复核（HEAD，真实 `RiskAnalysisAgent` / `EvidenceReviewAgent`，stub LLM）

- 构造 `facts = {items:[{id:"food1", name:"咖啡", kind:"drink", confidence:0.9, location:"实验台", zone:"lab_bench"}], zones:{"food1":"lab_bench"}, scene_zone:"wet_lab"}`。
- `evaluate_risk(facts)` → `[('food_or_drink','RR-FOOD-LAB-001','confirmed','medium',0.9)]`。
- 用 stub LLM（`is_simulated=false`；`analyze_images`/`complete_json` 被调用即抛错）跑 `RiskAnalysisAgent` → 状态不变，`conflicts=[]`；跑 `EvidenceReviewAgent`（默认策略）→ `confirmed/medium`，`FakeLLM calls=0`。
- `arbitration = {input:{source:"deterministic_rules", rule_id:"RR-FOOD-LAB-001", ...}, review_opinion:{verdict:"confirmed", reason:"通过阈值复核", source:"deterministic"}, selected_source:"rules", reason:"复核未改变规则结论，调度保留确定性规则状态与等级"}`。
- 低置信探针：同一规则 confirmed 但 `confidence=0.3` → 复核后被降为 `uncertain/uncertain`（`review_verdict=uncertain`），说明阈值回退确实有降级能力；该情况下 `selected_source` 会成 `review` 但 `review_opinion.source` 仍为 `deterministic`（LLM 0 次调用）。
- 默认配置值：`analysis.use_llm=False`、`review.use_llm=False`、`evidence_rules=[]`。

### 8.2 零网络内存探针 B：HEAD 真实 `SafetyAnalysisPipeline._analyze_frame`（stub VLM，真实 Agent/规则/复核/后处理）

- 以 `strategy_current.json` 构造 pipeline，替换 `pipeline.llm` 为 stub（记录 task；`complete_json` 调用即抛错），`ppe_zoom.scan_image` 置 unavailable，`SAFETY_FOCUSED_DS_REVIEW/SAFETY_RECHECK/SAFETY_PPE_ZOOM` 清空；`SAFETY_TOOL_LOG` 指向临时目录（不写仓库）。
- 输出：`VLM tasks = ['perception_combined', 'perception_obstruction']`（**2 次**；未计 `analyze` 层 `lab_inventory`）。
- traces：`场景感知 Agent → 风险分析 Agent → 证据复核 Agent`（3 条；无“调度 Agent”）。
- findings：`food_or_drink / confirmed / medium / 0.9 / RR-FOOD-LAB-001 / review_verdict=confirmed / arbitration 非空`。
- `arbitration.selected_source="rules"`、`review_opinion.source="deterministic"`；`rule_findings` 快照含同一 arbitration；实际 `agent_tool.*` 调用 0。与 §2/§3 结论一致。

### 8.3 既有 API 报告元数据旁证（非本 HEAD 新跑，均为单帧 `glm-4v-flash` / `v0.9-rules-fast`）

样本：`reports/final_risk_eval_top5_repeat/multi`（43 份，生成于 2026-12-11 19:04–19:11）与 `reports/flammable_recall/api_normal_after/multi`（30 份，生成于 2026-12-18 10:43–10:50）；均为工作区既有 untracked 报告，非本审计写入/生成。元数据统计：

- `mode=api`，`analysis_mode=multi_agent`，`strategy_version=v0.9-rules-fast`；`frame_count=1`。
- `model_calls`：3–6 次/样本（43 份：均值 3.88，分布 3:17/4:16/5:8/6:2；30 份：均值 3.90，分布 3:12/4:10/5:7/6:1）。
- `tool_calls=0`（73/73）；每份 traces 恰好 3 个：场景感知、风险分析、证据复核；**无“调度 Agent”**。
- findings 共 148：`rejected 88 / uncertain 36 / confirmed 24`。**148/148** 有 `rule_status`（规则派生）、**148/148** `status == rule_status == review_verdict`；**148/148** 有 `arbitration`，`selected_source` 全为 `rules`；无 `selected_source=review`。
- 注意：这些报告只作“运行时默认行为方向”的旁证；生成日期早于 HEAD，且为 untracked 工作区产物，不能替代本 HEAD 探针与后续回归验收。

### 8.4 关键行号索引（HEAD）

- `pipeline.py`：单 `self.llm` L61；主流程 L101-270；`_recognize_frame_items` L278-302；`_analyze_frame` L304-471（感知 L317-330、规则 L338-347、分析 L351-358、复核 L360-363、旧仲裁 L365-381、evidence_rules L387-401、recheck L407-410、后置 ppe_zoom/veto L413-462、focused L464-467）；`_temporal_fuse` L678-764；`_fusion_risk_to_finding` L1021-1057；`_rule_finding_to_risk` L1060-1071；forecast L254-263。
- `agents.py`：`PerceptionAgent` L223-392；`_facts_from_result` L404-480；`_run_combined` L949-1131；`RiskAnalysisAgent` L1423-1688；`_run_rule_candidates` L1574-1650；`_finalize_rule_arbitration` L1702-1748；`EvidenceReviewAgent` L1761-1999；`_fallback_verdict` L1943-1950；`_ask_llm` L1952-1999。
- `risk_rules.py`：规则引擎说明 L1-44；`RULE_CARDS` L132-244；`arbitrate_findings` L1090-1253（“专长加权” L1178-1196）；`evaluate_risk` L2088-2150；shelf 例外 L1761-1798。
- `focused_review.py`：开关 L49-50；触发 L66-90；PPE discard L221-223；独立客户端 L228-242；直出 finding L283-303。
- `evidence_rules.py`：`DEFAULT_RULES` L68；`apply_rules` L71-90。
- `ppe_zoom.py`：`enabled` 默认 false L30-43；`scan_image` L115-158。
- `lab_items.py`：`_vlm_items` L543-562（`self.llm` L546/555）。
- `llm.py`：设置读取 L67-83；`OpenAICompatibleVisionLLM` L446-484；`get_llm` 回退 L632-638。
- `risk_forecast.py`：`forecast` L398-433（只读 report 输入、返回新 dict）。
- `configs/strategy_current.json`：L4-14 默认架构/evaluation；L38-54 agents；L56-63 arbitration；L53 `evidence_rules=[]`。
- `reports/local_vlm_smoke/result.json`：`qwen2.5vl:3b`、`elapsed_seconds=9.4594`、`PPE:null`、`可见风险:null`、中文自由格式（单图冒烟，非大规模评测）。

---

**审计结论一句话**：默认链已经做到“**一个强 VLM 取 facts、`evaluate_risk` 判定、阈值复核、Python 硬编码统筹**”，方向与目标一致；但复核层目前只是阈值兜底（R1/R2 实关、旧双候选仲裁不在默认），且复核之后的 evidence_rules/ppe_zoom/否决/focused/时间融合/传感 findings 存在多处不经统一仲裁的改判或追加——在补齐“单一 finalizer + 全量写回 + 预算/调用账本 + 可选第二模型异源门控”之前，只能称“**默认方向正确、审计链尚未闭合**”，不宜对外宣称已完全实现“代码统筹、模型出事实、规则复核”。
