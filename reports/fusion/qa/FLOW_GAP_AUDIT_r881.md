# FLOW_GAP_AUDIT_r881 — 在线主链到哪一步、离「真统筹调度 / 复核闭环」还差什么

- 审计员：`flowgap-audit-r881`（只读审计；**未改任何代码**，只新增本文件 + `FLOW_GAP_AUDIT_r881.json`；未 commit）
- 时间：2026-12-21 17:40–17:52 Asia/Shanghai
- 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 快照指纹：`app/server.py` 215,226 B / 4,128 行 / mtime `2026-12-21T17:35:43` / SHA256 前 16 位 `FB3E9B1A4256B05E`
- **行号告警**：审计期间 `app/server.py` 正被其他 agent 并行修改（r877 错误文案等），行号已漂移过数次（如 `/api/analyze` 从 3121 → 3255 → 3257）。
  本文所有 `app/server.py` 行号锚定上述快照；若你读时行号有偏移，请按同行的函数名/锚点字符串搜索（`@app.post("/api/analyze")`、`event_store.import_report` 等）。`src/pipeline.py`、`src/agents.py`、`src/llm.py`、`src/human_review_loop.py`、`src/events.py` 在本快照内未被改动。
- 方法：静态读码 + 只读探针（`describe_backend()` / `CONFIG` 解析 / 文本存在性扫描），**未发任何模型请求，未起服务，未写库**。
- 交叉证据：`reports/fusion/resident_optimizer/FLOW_STATUS.md`（r879, 16:10 快照）同样写着「**mainline 默认 analyze 路由未合入**」「r788 人审队列/账本只在内存」「alert sync/reopen 未挂 server 路由」。

---

## 0. 一句话结论（先看这里）

> **复核 = 实（有界）**：事件库 + 人审 API + 哈希账本镜像 + 自进化草案 + 策略版本晋升/回滚，全部在线可写、可查、可撤；但复核结果**不驱动告警、不触发重跑、不回写分析**，且模型失败根本不产生事件 → 失败进不了人审。
> **调度 = 虚**：`model_gateway.route()` 只在 `/api/gateway_status` 里做候选顺序**预览**；在线分析是**单模型直连**（`llm.get_llm()` → 一个 OpenAI 兼容/Anthropic 客户端），无多候选、无降级、无 `fallback=human_review`。`src/model_dispatcher_r880.py` 已存在且接口成形，但**只有 tests 导入，server/pipeline 都没接**。
> **主链完整度 ≈ 60%**（区间 55–65）：传统「上传→单模型→规则→门控→落盘→事件→人审→版本回滚」这一段是通的；「统筹调度 / 失败兜底 / 防抖告警 / 检测级账本 / bbox·union·zoom 收编」这 5 块为 0。

---

## 1. `/api/analyze` 现在**实际**走哪条链？（逐环节 已接 / 未接）

入口：`app/server.py:3257` `@app.post("/api/analyze")` → 函数 `api_analyze`（3257–3418）。

| # | 环节 | 代码位置（快照） | 状态 | 说明 |
|---|---|---|---|---|
| 1 | 上传校验（文件存在/后缀/大小参数） | server 3259–3293 | **已接** | `ALLOWED_SUFFIXES` = IMAGE ∪ VIDEO；`scenario` / `mock` / `high_risk_experiment` / `observed_at` / `sensor_events` / ablation 四个 `no_*` 开关都可传。 |
| 2 | 保存到 `uploads/<stamp>/<原名>` | server 3302–3309 | **已接** | 时间戳只在目录名，文件名保留供 `sample_id` 对标注。 |
| 3 | 调 `PIPELINE_POOL.analyze(...)` | server 3318–3328 | **已接** | 传 `strategy_path=configs/strategy_current.json`（`current_strategy`，server:1248）、`output_dir=sessions/<stamp>_<stem>`、`force_mock`、`ablation`、`sensor_events`、`timestamp`。 |
| 4 | 策略加载 / LLM 构造 | pipeline 60–62；llm 1025–1031 | **已接（单模型）** | `get_llm()` = `build_vision_llm()`：一个客户端，读 `load_llm_settings()`（`.env` → `SAFETY_LLM_*`，llm:82–103，import 时 `load_env_file()` llm:266）。**没有任何 dispatcher / route 参与**。 |
| 5 | 输入解析（图片 / 视频抽帧） | pipeline 102–125、`_resolve_inputs` | **已接** | 图片 1 帧；视频 `max_video_frames=4` 默认。 |
| 6 | 每帧物品识别 YOLO+OCR+VLM + 化学相 | pipeline 279–303（`ThreadPoolExecutor` 4 路） | **已接（有就生效）** | 依赖 `knowledge/lab_items_taxonomy.json` 与本地权重；缺权重自动返回空并给 note，不中断。 |
| 7 | **感知 Prompt** | agents 1133–1134 → 949 `_run_combined` → 394–399 `_inspect_once` → **310 `_combined_prompt`** | **已接** | 当前策略 `combined_precheck=true` 且非 mock ⇒ 实际发送的是 **`agents.py:310` 硬编码的「结构化观察」组合 prompt**（+ 障碍物/易燃/缺 confidence 的按需追加预检），**不是** `strategy.prompts.perception` 那段 v0.9 文本，更**不是** v3.1/v3.2。 |
| 8 | 规则判定 | agents 958–961 `evaluate_risk(facts)`；pipeline 340–348 | **已接** | 确定性 `risk_rules`；结构化 facts → rule_findings。 |
| 9 | RiskAnalysisAgent（LLM 分析） | pipeline 352–359 | **未接（配置关闭）** | `strategy.agents.analysis.use_llm=false`（strategy_current.json）→ agents:1662/1679 直接返回；**不调模型、不算错**。 |
| 10 | EvidenceReviewAgent（LLM 复核） | pipeline 361–364 | **未接（配置关闭）** | `strategy.agents.review.use_llm=false` → agents:1962 走确定性分支；后面走 `apply_rules` R1/R2（pipeline 384–420）。 |
| 11 | 本地/云端规则仲裁 | pipeline 366–382 `arbitrate_findings` | **已接** | 仲裁的是「规则候选 vs 审核意见」，不是多模型投票。 |
| 12 | 确定性证据规则 R1/R2 降级 | pipeline 384–420 | **已接** | `evidence_rules.apply_rules`，把「规范操作/推断」类降为 uncertain。 |
| 13 | 可选复核门（env 开关） | pipeline 426 `SAFETY_RECHECK`；508 `SAFETY_FOCUSED_DS_REVIEW`；435–506 `ppe_zoom` | **已接但默认关** | `ppe_zoom.enabled()` 默认 false（ppe_zoom:30–43），strategy 无 `ppe_zoom` 键、`.env` 无 `SAFETY_PPE_ZOOM` ⇒ **当前不生效**。 |
| 14 | 跨帧时序融合 / 传感器融合 | pipeline 169–181 | **已接** | 仅当请求带 `sensor_events`（图片不传则空）。 |
| 15 | 报告对象 + 落盘 | pipeline 216–271；server 3343–3410 | **已接** | `report.to_dict()`；server 再改写 json/md（补 `report_id`）。 |
| 16 | r773 PPE 豁免策略 | server 3346–3373 | **已接** | 依 `high_risk_experiment` 开关；豁免计数回写 summary。 |
| 17 | r778 coverage-gap 门（gap guard，在线版） | server 3377–3387 | **已接** | `apply_coverage_to_findings`：`food_or_drink`/`container_bulging`/未映射类型 → `auto_decision_allowed=False`、`needs_human_review=True`（不删 finding，只标注）。 |
| 18 | 待复核数统一 | server 3393–3397；`_pending_review_count` 约 764 | **已接** | 无 reviewer 且 status ∉ {rejected,resolved} 的 finding 计数，写 `pending_review` / `summary.pending_review`。 |
| 19 | **写 EventStore** | server 3411–3414 `event_store.import_report(payload, report_id=...)` | **已接** | `reports/events.sqlite3`（server:1235）。findings → `events` 表；已有人审记录不被覆盖（events:292–327）。 |
| 20 | **HumanReviewLoop** | server:1237 实例化；**analyze 内不调用** | **未接（仅后续人工触发）** | analyze 只做 `import_report`；`review_loop.submit/resolve/undo` 只在 `POST /api/events/<id>/review`（server:3470 起）与 `/review/undo` 被调。**没有自动建队列、没有 mainpath queue_id、没有 run 级账本写入**。 |
| 21 | 返回 | server 3415–3418 | **已接** | `{ok:true, ...整份 payload}`，含 `findings`、`summary`、`traces`、`analysis_errors`、`pending_review`、`report_id`、`report_dir`、`event_count`。 |

**未接总览（analyze 路径里查无此物，已做文本存在性扫描）**：
`mainpath_orchestrator_r788`、`risk_judge_mainpath`、`alert_escalation`、`autonomous_risk_orchestrator`、`risk_ledger`、`facts_v2_guard`、`fact_candidate_gateway`、`abstention_confidence_gate`、`selective_escalation`、`model_dispatcher_r880`、`dispatch_vision`、`bbox_fusion.fuse_sources`、`verify_evidence`、`append_run` —— 在 `app/server.py` 与 `src/pipeline.py` 中**全部为 False**。

### 1.1 人审之后的真实动作（这条是「实」的）

`POST /api/events/<event_id>/<action>`（server:3470 起）→ `review_loop.submit(...)`（server:3482；`human_review_loop.py:514–611`）：
- 写 `events`（status → confirmed/rejected、reviewer、reviewed_at），写 `event_reviews`、`human_review_actions`（可 undo，human_review_loop:564–574，674–767）；
- `_apply_review_feedback`（368–418）→ `self_evolution.record_review_case` + 自动 `propose_strategy_version` 草案（`pending_human_confirmation`）+ 可选 `experience_dataset.record_correction`；
- `_append_mirror` → `ShadowEvidenceStore` 哈希链（`reports/review_ledger`，human_review_loop:128；写入 603）；
- 返回 `evidence`、`self_evolution`、`shadow_queue`（`shadow_queue` 多为 `skipped: no_shadow_queue_link`，因为在线事件没有 `mainpath.queue_id` — 即 r839/r859 的绑定只在离线原型成立）。

**所以「复核」是实在的写操作、可留痕、可撤销、可生草案**；缺的是「复核结果 → 告警/重跑/联动」这一圈。

---

## 2. 生效矩阵：哪些在线、哪些只在离线脚本 / 默认关

| 能力 | 在线（analyze/review/version 路径） | 离线原型（`reports/.../flow_integration/*.py`、`scripts/*`） | 证据 |
|---|---|---|---|
| **v0.9-rules-fast 策略**（当前生效） | ✅ 生效 | — | `configs/strategy_current.json` `version=v0.9-rules-fast`；`agents.analysis.use_llm=false`、`agents.review.use_llm=false`、`perception.combined_precheck=true`；server:1248 |
| **v3.1 / v3.2 prompt** | ❌ 不生效 | ✅ 只做**评分/对比** | `scripts/score_vlm_v31_risk_r817.py`、`scripts/score_vlm_v32_risk_r823.py`；结果在 `reports/fusion/fresh60_r835/risk_v31_*.json` / `risk_v32_*.json`；`src/` `app/` 无引用 |
| **prompt 模板库**（`/api/prompt_templates`，r868） | ⚠️ 仅存/取/复制，不切换 | — | server:1558 原文：「模板库仅用于参考与自定义保存；分析流水线实际使用的提示词仍由 strategy_current.json 决定，不会因模板自动切换」 |
| **union-B**（多路并集融合） | ❌ 不在线 | ✅ `flow_integration/e2e_union_r824.{py,md,json}`（+ zoom 变体 r834） | `src/` 无 union 实现 |
| **bbox fusion**（r816 WBF/union-NMS、expand） | ❌ 推理不在线；**只在线管配置** | ✅ `fusion_eval_r816.py`、`flow_fallback_r839.py`、`bbox_detect/expand_r844/*`、`scripts/fusion_eval_r816.py` | server 仅 `bbox_fusion.add_user_model` / `load_sources` 之类配置读写（server:2032 附近、2423 起 `/api/fusion_sources*`）；`fuse_sources(` 只在 tests/scripts/reports 调用 |
| **zoom**（头部裁剪复核 `ppe_zoom`） | ⚠️ 代码在 pipeline（435–506，含检测器否决），**默认关闭** | ✅ r834 union+zoom 离线复现 | `ppe_zoom.enabled()` 默认 False（ppe_zoom:30–43）；strategy 无 `ppe_zoom` 键；`.env` 无 `SAFETY_PPE_ZOOM` |
| **risk_judge_mainpath.judge_risks** | ❌ 不在线（在线用 `risk_rules.evaluate_risk`+`arbitrate_findings`） | ✅ `flow_bridge_r806.py:41`、`flow_alert_lifecycle_r827.py`、`e2e_v31_r823.py` | `risk_judge_mainpath.py:1–8` 自称 pure VLM-mainpath judge；`app/` `pipeline.py` 无引用 |
| **gap guard** | ✅ 在线版 = `risk_coverage_policy`（r778）：server:3377；+ `evidence_rules` R1/R2 | ✅ 离线版 = `facts_v2_guard` → `fact_candidate_gateway` → `abstention_confidence_gate`（`scripts/a4_*`、`autonomous_risk_shadow.py`） | 在线 `apply_coverage_to_findings`（risk_coverage_policy.py:38）；离线三件套 `app/` `pipeline.py` 无引用 |
| **确认门** | ✅ 两处：① 结论层 = coverage-gap 的 `auto_decision_allowed` + PPE 开关；② 策略层 = `/api/promote` 必须 `reviewer` + `gate_accepted is True`（server:3775–3815），`/api/rollback` 必须确认人（3817–…） | ✅ abstention/confidence gate（`abstention_confidence_gate.py`） | server:3785–3805；离线 gate 未接 |
| **告警防抖**（per-track debounce） | ❌ 无告警概念：`app/server.py` 全文没有 `alert/escalat/notify/webhook` | ✅ `mainpath_orchestrator_r788.MainpathOrchestrator(debounce_frames=2)`（127–150、169 `process_frame`） | r788 docstring 1–11：「No model, network, UI, server, or production finding store is called.」 |
| **告警升级 / reminder / ack / reopen** | ❌ 未挂路由 | ✅ `alert_escalation.AlertEscalationManager`；`flow_alert_lifecycle_r827.py`、`flow_alert_reopen_r847.py`、`flow_review_alert_sync_r838.py`（r879 报：alert sync/reopen 仍是本目录原型，未挂 server 路由） | FLOW_STATUS.md §1 P1-4/P1-4b/P1-4c |
| **升级（策略晋升）** | ✅ `/api/promote` → `self_evolution.promote_strategy`（server:3775–3815） | 离线演练：`reviewloop_e2e_r839.py` 等 | 闸门：`gate_accepted is not True` 直接 400 |
| **回滚** | ✅ 策略回滚 `/api/rollback` → `rollback_strategy`（server:3817）；融合源权重回滚 `/api/fusion_sources/rollback`（server:2705） | ✅ 证据账本回滚 `mainpath_orchestrator.rollback_to`（r788:302）、`ShadowEvidenceStore.rollback_to`（shadow_evidence_store:643） | 在线只能回滚**策略/配置**，没有「回滚某帧检测结论」的入口 |
| **账本** | ⚠️ 在线只有**人审镜像账本**：`ShadowEvidenceStore(reports/review_ledger)` + 复核/反馈/草案撤回镜像（human_review_loop:128、603、785–819）；`verify_evidence()` **只在 `/api/review-loop/feedback` 的 `evidence` brief 里被调**（human_review_loop:802；server:3459），GUI 不调该端点 | ✅ 检测级 `EvidenceLedger`（`autonomous_risk_orchestrator`，r788:143 内嵌）只在离线；`flow_full_chain_r879.py` 的 22 条链（11 run + 4 review mirror + 7 alert mirror）是原型 | `app/server.py` 无 `verify_evidence` 路由、无 `append_run` |
| **多模型真实调度 / 降级** | ❌ `model_gateway.route()` 仅预览（见 §3）；`model_dispatcher_r880.py` 未接 | ✅ `flow_bridge_r806.py`、`flow_fallback_r839.py` 的「route → fuse → rules → 人审」为脚本级 | §3 |

---

## 3. `model_gateway.route` 与 `model_dispatcher_r880` 的适配性

### 3.1 `route()` 没有被真实调用路径用到
- `src/model_gateway.py:860–893` docstring 明说：返回候选顺序 + 理由 + fallback 链，「**不实际调用模型、不发网络请求**」；`fallback_chain` 尾部 `local_bbox_fusion / rules / human_review` 只是**标签**。
- `app/server.py` 唯一调用点：`_gateway_status_payload` 内 server:2996 `result = model_gateway.route(task, policy=policy, registry=route_registry)`，结果进 `route_preview`（server:3049、3174），页面 note 原文 server:3197：「route_preview 为候选顺序预览，不是实际调用；真实调用仍以运行时策略为准。」
- `app/server.py` 无 `dispatch_vision` / `model_dispatcher` 字样（存在性扫描 False）。

### 3.2 `src/model_dispatcher_r880.py` 现状（17:32 落盘，48 KB，仅 tests 引用）
- 接口（对 server/pipeline 而言）：
  - `build_backends_from_registry(registry=None, policy=None, *, env=None, timeout=120, max_tokens=1024, require_key=True, include_discovered_local=False) -> (backends, notes)`（913–…）；
  - `Dispatcher(backends, policy="auto"|"local_only"|"api_only"|"local_first", max_attempts=2, *, ledger_path=None, require_vision=True, ledger_meta=None)`（673–691）；
  - `.dispatch_vision(task, image, prompt, *, max_tokens=None, expect_json=False) -> dict{ok,text,data,model_used,backend_kind_used,attempts,fallback_used,fallback,reason,usage,latency_s,routing_log}`（734–864）；全失败 `ok=False, fallback="human_review"`，**永不抛**；
  - `.candidates()` / `.describe()`（700、892）；`append_ledger/read_ledger/verify_ledger`（565/597/613）。
- **导入情况**：`tests/test_dispatcher_r880.py`、`tmp/dispatcher_r880_smoke.py`；**`app/server.py`、`src/pipeline.py` 都没有 import**。

### 3.3 接口适配性：形状合适，但有两处硬缺口，不能「一行接线」
1. **配置源不同（关键）**：dispatcher 从 `configs/model_registry.json` + `apiKeyEnv` 取 key。当前 registry 只有 1 个 API 视觉模型 `deepseek_vlm`（`apiKeyEnv=COMMANDCODE_API_KEY`，`last_health=needs_key`），而本机环境 `COMMANDCODE_API_KEY` **未设置** → `build_backends_from_registry(require_key=True)` 会把它 skip，**API 后端为 0**（只剩 local_weights，被跳过/或被 `require_vision` 逻辑排除）。而**在线真正在跑的模型**来自 `.env` 的 `SAFETY_LLM_*`：`provider=openai`、`base_url=https://open.bigmodel.cn/api/paas/v4`、`model=glm-4v-flash`（`describe_backend()` 实测 `mode=api`）——它**不在 registry 里**。⇒ 接线必须先做「settings → 1 个 `OpenAICompatBackend`/`AnthropicBackend`」的适配（或往 registry 补一条 `glm-4v-flash` 并配 `apiKeyEnv`），否则 dispatcher 一接就是「零候选 → 全部 fallback 人审」。
2. **调用形状不同**：pipeline/agents 依赖的是 `llm.py` 的 `BaseLLM` 接口——`analyze_images(prompt, [paths], task=...)`（多图）、`analyze_image`、`complete_json(system,user)`，并读取 `llm.calls`、`llm.mode`、`llm.model`、`llm.is_simulated`（pipeline:113、220、228、239、255、275、286、341；agents 多处）。`Dispatcher.dispatch_vision` 是**单图 + 一个 prompt**。⇒ 需要一层 `DispatcherLLM(BaseLLM)` 适配（把 `analyze_images([p])` 映射到 `dispatch_vision(...)`，把 `data` 归一到 `extract_json` 结果，累加 `calls`、设 `mode="api"`/`model=所选后端名`、`is_simulated=False`），pipeline:62 的 `self.llm = get_llm(...)` 用 env 开关切到它。
3. 其余匹配：`max_attempts` 是**候选数预算**（不是单后端重试），需要 registry 里 ≥2 个启用且健康的后端才有「换人」可换；单模型场景下 `demo_single_model_mode()`（1074）已覆盖「单候选失败 → human_review」的语义。
4. 附带发现：`src/model_benchmark_r878.py` 也已存在（评测引擎，见 `reports/fusion/qa/MODEL_BENCHMARK_r878.md`），同样**未接 server**；与本审计的调度/基准面相关但独立。

---

## 4. 单模型（只配一个 API）/ 本地模型 / 模型失败：在线链现在怎么处理

### 4.1 当前实际状态（只读探针）
`llm.describe_backend()` → `has_api_key=True, provider=openai, base_url=https://open.bigmodel.cn/api/paas/v4, model=glm-4v-flash, image_format=base64, protocol=openai, mode=api`。
⇒ **在线现在 = 单个真实远端模型（智谱 GLM-4V-Flash，OpenAI 兼容协议）**，通过 `.env` 的 `SAFETY_LLM_API_KEY/BASE_URL/MODEL/IMAGE_FORMAT` 生效（`.env` 只含这 5 个键）。所有视觉调用（感知组合预检、PPE 预检、物品识别 VLM、可选 focused review）共用这一个客户端。`llm.py` 已支持 Anthropic Messages（`build_vision_llm` 1011–1022；`is_anthropic_endpoint` 等）。

### 4.2 没配 key 时
- `OpenAICompatibleVisionLLM.__init__` 无 key 抛 `ValueError`（llm:719–720）；`get_llm()` 用**裸 `except Exception`** 吞掉 → 静默回落 `MockLLM`（llm:1025–1031）。`describe_backend()` 会显示 `mode="mock"`。
- mock 模式下 `is_simulated=True` ⇒ `PerceptionAgent.run` 走 `_run_legacy`/模拟分支（agents:1134）→ 产出演示性 findings；报告 `mode="mock"`。**没有「未配置模型」的报错或人审兜底**（除非调用方显式 `mock=true`）。
- 单模型链路**没有任何「本地模型」兜底**：`model_gateway.discover_local_endpoints()` 只用于 `/api/gateway_status` 的 `discovered_local` 展示（server:2897），不参与 analyze；`dispatcher` 的 `LocalBackend`（r880:521）也未接。

### 4.3 模型失败时（核心缺口）
- `llm._post` 有重试：普通错误 `max_retries=2` + 429 额外 `rate_limit_retries=6`（llm:689–690、753）；401/403 立即失败不重试（llm:780–785）。重试耗尽后抛异常。
- `PerceptionAgent._run_legacy` 捕获：`result={"scene_description":"感知失败：…","findings":[]}`、`failure="感知调用失败：…"`（agents:1191–1196）→ `trace.error=failure`（agents:1305–1316 附近）→ pipeline 汇总 `analysis_errors`（pipeline:212–214）→ 写进报告字段 `analysis_errors` / `analysis_error_count`（models.py:149、178、210）。
- 但：**`findings=[]` ⇒ `event_store.import_report` 写 0 条事件**（events:278–279 `if not rows: return 0`）⇒ 复核队列里没有它 ⇒ **模型失败不会入人审**。
- **GUI 也不显示 `analysis_errors`**：`ui/index.html` 对 `analysis_errors`/`analysis_error_count` 无任何引用（仅 `UX_COPY.errors` 错误码表，index.html:4095）。⇒ 用户会看到一份 `ok=true`、0 findings 的「正常报告」，`analysis_error` 只躺在 JSON 里。这是当前最危险的静默失败面（与 `mainpath_orchestrator._fail_closed` 的设计相反：离线 r788:161–167 对坏帧会 fail-closed 到 `human_review_required`）。
- 对比 dispatcher r880：全失败会返回 `ok=False, fallback="human_review"` + `routing_log`（r880:808–820）——**一旦接线即可天然补上「失败入人审」**；现在这条语义在线不存在。

---

## 5. 最小接线方案（按优先级，≤8 条；含接点 / 风险 / 回滚 / 验证）

> 原则：全部用 **env 开关（默认关/灰度）** 包住，任一步可一开关回退回当前单模型直连；**不改 pipeline 签名**，先加适配层。以下不涉及本轮实施，只是给 lead 的接线清单。

| 序 | 接什么 | 接点（函数/位置） | 风险 | 回滚 | 怎么验 |
|---|---|---|---|---|---|
| **1 (P0)** | **模型失败 → 进人审 + GUI 可见**（最小、最保命） | server `/api/analyze`：`payload = report.to_dict()`（3343）之后、`import_report`（3412）之前：若 `payload["analysis_errors"]` 非空，追加一条 `status="uncertain"`、`severity="high"`、`needs_human_review=True`、`human_review_reason="analysis_error"`、`risk_type="analysis_incomplete"`（或专用 event 类型）的拟 finding；`ui/index.html` 结果页渲染 `analysis_errors`。等价落点：pipeline 212–214 生成 `analysis_errors` 时同步造 finding。 | 污染统计（findings 数/误报率）→ 用独立 `risk_type`、`source="analysis_error"`；并同步 `summary` | env `SAFETY_FAIL_CLOSED` 开关；关掉即恢复旧行为（仅记录字段） | 单测：monkeypatch `llm.analyze_images` 抛错 → `POST /api/analyze` 后 `GET /api/events/review-queue` 含该样本、`review_reasons` 含 `needs_human_review`；`GET /api/events?q=analysis_incomplete` 命中 |
| **2 (P1)** | **r880 真调度接入（适配层）** | 新增 `src/llm_dispatcher_adapter.py`：`DispatcherLLM(BaseLLM)` 实现 `analyze_image/analyze_images/complete_json` + `calls/mode/model/is_simulated`；内部 `build_backends_from_registry()` **并** 用 `load_llm_settings()` seed 一个 `OpenAICompatBackend`/`AnthropicBackend`（补 3.3 缺口 1，因为 registry 无 glm 且 `COMMANDCODE_API_KEY` 未设）；`Dispatcher(backends, policy="auto", max_attempts=2, ledger_path=reports/dispatch_ledger.jsonl)`。`pipeline.py:62`：`self.llm = DispatcherLLM(...) if os.getenv("SAFETY_MODEL_DISPATCH")=="1" else get_llm(force_mock=force_mock)`。 | 多图调用语义、JSON 解析(`expect_json`)、`calls` 计数、延迟；单模型时无改进但只要后端列表=当前模型则等价 | env 开关默认关；关 = 原 `get_llm` 路径；dispatcher 自带 `ledger` 可单独删 | `tests/test_dispatcher_r880.py` 的 `_ScriptedBackend` 注入失败→成功，断言 `dispatch_vision` 走第 2 候选；对 `/api/analyze` 拍「同图同 prompt：开关前后 findings 一致」；`routing_log.attempts` 落进 report.config |
| **3 (P1)** | **调度结果入报告 + 全失败触发 #1** | adapter 把 `dispatch.routing_log`（chosen/attempts/fallback）挂到 `llm.last_routing`；pipeline 写 `report.config["dispatch"]`；`DispatcherLLM` 在 `ok=False` 时**不要**抛错，而是标记 `last_dispatch_failure`，由 #1 的 `analysis_errors` 路径统一入审（或 adapter 直接抛特定异常走 agents 的 `failure` 分支） | 报告体积增大；routing_log 不落 prompt 全文/key（dispatcher 已保证，r880:866–889） | 同 #2 的 env 开关 | 单测：2 个 scripted backend 均失败 → report `analysis_errors` 含 `fallback=human_review` 且 review-queue 出现该样本；成功时 `config.dispatch.chosen` = 候选名 |
| **4 (P1)** | **让 /api/gateway_status 的「预览」变成真候选** | server:2996 处改调 `Dispatcher.candidates()`（或新增 `model_dispatcher_r880.describe()`），字段沿用 `route_preview` 形状；UI 模型设置页显示「当前实际生效：<model>（单模型直连）」vs「候选/降级顺序」。 | payload 兼容（保留旧键）；`enabled=false`/`needs_key` 后端要如实进 `excluded` 并给原因 | 保留旧 `route_preview` 字段并存；前端读新键失败回落旧渲染 | 只读接口单测：registry 注入 2 个 api 模型 → `candidates.selected` 顺序符合 health/成本；页面快照不含 key |
| **5 (P2)** | **检测级证据账本 / run 队列（复用已在线的 r841 store）** | 不需要新 store：`review_loop.evidence_store`（human_review_loop:129）已是 `reports/review_ledger` 的 `ShadowEvidenceStore` 实例。在 server `/api/analyze` `import_report` 之后：用 `review_loop.evidence_store.append_ledger_entry(...)`（shadow_evidence_store:183）写一条 run-level 记录（key 用 `report_id` 幂等），或直接接 `autonomous_risk_shadow.run_autonomous_risk_shadow(...)`（476）→ `append_run(...)`（253）以同时生成 `human_review_queue`；队列 id 作为 `mainpath.queue_id` 落到事件 finding 里，这样 `review_loop._mark_shadow_queue_closed` 才能在复核时命中（现在总是 `skipped: no_shadow_queue_link`）。 | 写放大 / 损坏尾部（store 有 recover_tail）；schema 严格（`append_run` 要 `ledger`+`human_review_queue`）；**不要**再起第二个 store | env `SAFETY_EVIDENCE_LEDGER=1`；关闭即不写（现有 review ledger 不受影响，`verify_evidence` 仍按旧记录通过） | 单测：`POST /api/analyze` 后 `review_loop.evidence_store.verify_ledger()` ok、`n` +1；同 report 重跑幂等；复核 submit 返回 `shadow_queue.ok=true, before=pending, after=closed` |
| **6 (P2)** | **告警防抖 + 升级（接入 r788/r827 原型，先 shadow）** | 不改 analyze。另起「event → 告警」小层：将 `MainpathOrchestrator`（r788，`process_frame` 169）包在一个后台 tick/或复核回调里，仅在 finding `status=="confirmed"` 之后入队；`AlertEscalationManager`（alert_escalation）做 reminder/ack/reopen；复核 `confirm/reject/undo` 后调 sync（r838/r847 的 `flow_*_sync` 逻辑）。**第一步只写 shadow 文件 + audit 镜像，不发任何真实通知**（`RecordingNotifier`，r788:144 默认）。 | 大：多一套状态/时钟；告警误发风险 → 只允许 `RecordingNotifier`；重复告警需 `debounce_frames` + `evidence_reused`（r871 未 apply） | 整层由 env `SAFETY_ALERT_SHADOW=1` 控制；不碰 `/api/analyze` 与事件库；关掉零影响 | 用 `flow_alert_lifecycle_r827.py`、`flow_alert_reopen_r847.py` 既有断言集在**临时 root** 复跑；再补一条「confirm→ack、undo→reopen」的 API 级 smoke |
| **7 (P2)** | **GUI 证据校验可见**（最低风险） | 新只读 `GET /api/review-loop/evidence` → `review_loop.verify_evidence()`（human_review_loop:290）；或在现有 `/api/review-loop/feedback`（server:3459）返回的 `evidence` brief 基础上，事件复核页加「证据链校验：ok / 账本 N 条 / head_hash 前 8 位」徽标（数据已在反馈里，只差前端消费）。 | 只读，无写入；性能（全链读文件，记录大时慢）→ 限流/缓存 | 新端点可删；前端徽标纯展示 | 单测：篡改 ledger 一行 → 端点返回 `ok=false, first_bad_index`；正常返回 `ok=true, head_hash` 与 `feedback` 一致 |
| **8 (P3)** | **bbox / union / zoom / risk_judge 收编到在线**（大工程，排在最后） | 方案 A：`risk_judge_mainpath.judge_risks` 替掉/对照 `evaluate_risk`（需先裁决 P0-3 口径，FLOW_STATUS §4.1）；方案 B：把 `bbox_fusion.fuse_sources` 作为感知前处理，结果只做 `evidence`/provenance 注入，不做独立结论；`ppe_zoom` 只需在 `configs/strategy_current.json` 加 `agents.perception.ppe_zoom=true`（**改配置**）或在请求里开 env（注意 43 样本实测误报 0.116→0.233，FLOW_STATUS 记录过）。 | 口径分叉、误报上升、依赖权重/GPU；r863 GT v2 后旧数字已过时 | 每条独立 env/配置开关；`risk_judge` 先 shadow 对照（双跑只记录不替换） | 先跑 `tests/test_risk_judge_mainpath*.py`、`e2e_v31_r823.py` 的离线断言；在线用同一批图做 `evaluate_risk` vs `judge_risks` 差异清单，人工抽查后再切 |

**不建议现在做的**：直接把 `mainpath_orchestrator_r788` 塞进 `/api/analyze`。它的输入是「每帧 VLM 候选 + camera_id/track_id/timestamp_s」的 replay 帧（r788:68–125、169），而在线 `findings` 是已经过规则/仲裁/证据规则的最终结论，且单图请求没有 track/timestamp；docstring 也写明它不碰 server/生产 finding store。正确顺序是 #2/#3 先让「真调用/失败兜底」成立，再谈把事件层接到 r788。

---

## 6. GUI 已知页面：哪些已在线可用

| GUI 页面/能力 | 在线? | 后端 / 证据 |
|---|---|---|
| 上传分析（结果卡 / 分析过程 / 分析报告） | ✅ | `/api/analyze`、`/api/latest`、`/api/report/<id>`、`/api/report/<id>/frames`、`/api/status`（server 1335） |
| **事件复核页**（列表 / 待复核队列 / 详情 / 确认·驳回·改类型·备注·解决 / 撤销） | ✅ **真可用** | `GET /api/events`、`GET /api/events/review-queue`（server:3442）、`GET /api/events/<id>`、`POST /api/events/<id>/review`、`POST /api/events/<id>/review/undo`、`GET /api/review-loop/feedback`；`ui/index.html` 有 `tab-events` 面板与 `eventAction`/`submitEventReview`（约 1132–1189）。写 events.sqlite3 + review_ledger + 草案，前文 §1.1 已证。 |
| **策略版本页**（查看 / 晋升 / 回滚） | ✅ **真可用** | `GET /api/versions`（server:3984）、`POST /api/promote`（3775，需 reviewer + dev 闸门）、`POST /api/rollback`（3817，需 reviewer）；`ui/index.html` 有 `tab-versions`。 |
| 模型设置（含 `/api/gateway_status` 预览） | ✅ 页面可用，⚠️「调度」仅预览 | `GET /api/gateway_status`（server:3243）、`POST /api/settings`、`POST /api/settings/test`（1448）、`/api/prompt_templates*`；route_preview 不驱动真实调用（§3）。 |
| 融合源 / 我的模型（权重、启停、回滚） | ✅ 配置面可用；❌ 推理不在线 | `/api/fusion_sources*`（server:2423 起）；只改配置，不跑 `fuse_sources`。 |
| 纠错反馈 / 框选纠错 / 试剂登记 | ✅ | `/api/feedback`、`/api/yolo/corrections*`、`/api/inventory*`。 |
| **「证据」页（哈希链校验 / 证据链浏览）** | ❌ **不存在** | UI 无 `evidence` 链面板（无 `ledger/verify/shadow_queue` 字样）；`verify_evidence()` 无独立路由，只藏在 `/api/review-loop/feedback` 的 `evidence` 字段里，而前端未调用该端点。 |
| **告警 / 升级 / 防抖** | ❌ | 无任何告警 UI 与 API（server 无 `alert` 字样）。 |
| **调度账本 / 失败降级** | ❌ | 无 dispatch 页面/端点；`routing_log` 尚无。 |
| 模型准确率 / AI 透明 | ✅（静态快照，可能过期） | `/api/model_accuracy`、`/api/ai_overview` 为 `*_STATIC`；r879 已记「准确率表仍是旧 GT 尺数字」，与本审计的调度无关，但别把它当实时。 |

---

## 7. 完整度评分（主观加权，可复核）

| 段 | 权重 | 得分 | 依据 |
|---|---:|---:|---|
| 分析主链：上传→单模型感知→规则→仲裁→证据规则→门控(PPE/覆盖)→落盘→事件入库 | 30 | 30 | §1 第 1–19 行全部已接，且有测试 (`tests/test_server_api.py`、`test_events.py`、`test_runtime_integration.py` 等) |
| 复核：事件队列→人审写库/撤销→账本镜像→自进化草案 | 25 | 22 | §1.1 已接；扣分：无 mainpath queue 绑定（`shadow_queue` 总 skip）、反馈不驱动告警/重跑、队列只按低置信/uncertain 筛 |
| 失败/降级：模型失败→人审、多模型 fallback | 15 | 0 | §4.3；dispatcher 未接 |
| 策略版本：晋升闸门 + 回滚 | 10 | 10 | §2 / server:3775、3817 |
| 防抖 / 告警升级 / reminder·ack·reopen | 10 | 0 | §2；仅离线 r827/r838/r847 |
| 检测级证据账本（run/帧级、verify 可见） | 5 | 1 | 只有人审镜像在线，`append_run` 未接；verify 无路由/无 UI |
| bbox / union / zoom / judge_risks 收编在线 | 5 | 0 | §2 全部离线或默认关 |
| **合计** | **100** | **≈ 60–63** | |

**对外口径建议**：
- 「复核」→ **实（有界）**：能确认/驳回/改类型/撤回，落库、落哈希链、生成自进化草案；**不是**「复核 ⇄ 告警 ⇄ 重跑」的闭环。
- 「调度」→ **虚**：route 只是候选预览；analyze 是单模型直连；r880 是「已写完、未接线」的零件。
- 「主链完整度」→ **≈60%**（传统单模型分析+人审+版本管理这一段 ≈100%；统筹调度/失败兜底/告警/检测级账本 ≈0）。

---

## 8. 复现命令（只读）

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
# 1) 当前在线模型（不打印 key）
.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'src'); from llm import describe_backend; print(describe_backend())"
# 2) 关键模块是否被在线文件引用（应全部 False，除 import 已列的 model_gateway/bbox_fusion 配置面）
.venv\Scripts\python.exe -c "t=open('app/server.py',encoding='utf-8').read(); print({k:(k in t) for k in ['mainpath_orchestrator','risk_judge_mainpath','alert_escalation','autonomous_risk_orchestrator','model_dispatcher','dispatch_vision','fuse_sources(','append_run(','verify_evidence']})"
# 3) 策略/提示词
.venv\Scripts\python.exe -c "import json;s=json.load(open('configs/strategy_current.json',encoding='utf-8'));print(s['version'], s['agents'])"
# 4) 定位锚点
Select-String -Path app\server.py -Pattern '@app.post\("/api/analyze"\)|event_store\.import_report|model_gateway\.route\(|review_loop\.submit\('
```

**未做/边界**：没有启动服务或发真实请求；没有重跑 r879 的 29 条离线断言；没有把 `model_dispatcher_r880.py` 跑起来（只读其代码与 tests 引用）；模型名/模式来自本机 `.env` 实测 `describe_backend()`。`app/server.py` 在审计期间被并行编辑，行号以 §头部 指纹为准。

**关联文件**：`reports/fusion/qa/FLOW_GAP_AUDIT_r881.json`（结构化摘要）；`reports/fusion/resident_optimizer/FLOW_STATUS.md`（r879 16:10 快照）；`reports/fusion/qa/DISPATCHER_r880.md`（若已落盘，r880 自述）；`reports/fusion/qa/MODEL_BENCHMARK_r878.md`。
