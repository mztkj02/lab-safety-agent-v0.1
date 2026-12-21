# WIRING_MAINPATH_r884 — 总装接线：DispatcherLLM / 规则判官三态 / 失败人审 / 防抖告警 / routing / 账本

- 执行：`wiring-mainpath-r884`（总装接线）。工作区 `D:\XHHinfo\projects\lab-safety-agent-v0.1`。**未 commit**。
- 时间：2026-12-21 17:44–18:35 Asia/Shanghai（等 `ux-frontdoor-r877` 落盘后（17:54 报告）才改 `app/server.py` / `ui/index.html`）。
- 范围：`app/server.py`、`src/llm.py`、`ui/index.html`、`src/pipeline.py`（仅 +2 行 hook）+ 新模块
  `src/dispatcher_llm_r884.py`、`src/mainpath_wiring_r884.py`、`tests/test_wiring_mainpath_r884.py` + QA 产物。
- 快照（改前 → 改后，SHA256 前 16 位；完整见 `wiring_r884_backup/sha256_before.txt` 与下表）：

| 文件 | 改前 | 改后 |
|---|---|---|
| `app/server.py` | `FB3E9B1A4256B05E`（r877 落盘版，215,226 B） | `48C145D25DC5DAEA`（备份：`wiring_r884_backup/server.py.before-r884`） |
| `src/llm.py` | `B357986CCC636859` | `97931B6BD89128CB`（备份 `llm.py.before-r884`） |
| `ui/index.html` | `4414103F582F2BEE` | `05E0E4689613465D`（备份 `index.html.before-r884`） |
| `src/pipeline.py` | 60990 B @12-19（无 dispatch 键） | `E757E1A0C74690CB`（61219 B；仅加 2 行；备份目录里的 `pipeline.py.before-r884` 是改后快照，非改前） |

> 说明：`server.py/index.html/llm.py` 的备份是**我动手前**的快照；`pipeline.py` 的备份拍在加 hook 之后（同一哈希），改前是 60,990 B / 2026-12-19 版本、无 `dispatch` 键。

---

## 0. 一句话结论

**A–F 全部接线并通过（真模型 + 故障注入 + 真浏览器）**；另有 r883 审计的 3 条范围内 P1 顺手修完。
- **A 失败不再静默 ✅**：非 mock 的 `analysis_errors` → 追加 `analysis_failed` 伪 finding（`needs_human_review=True`、`human_review_reason=analysis_failed`、`error_kind=llm_error`）→ 随 `import_report` 进 events + 复核队列；响应带 `analysis_errors`/`analysis_failed`；GUI 结果页红条+失败卡、事件复核页可见。未配 key 的 mock 明确标 `llm_unconfigured=True`、不生成失败事件（仍不可自动确认）。
- **B DispatcherLLM ✅**：`src/dispatcher_llm_r884.py` 实现 `BaseLLM`（`analyze_image(s)/complete_json/calls/mode/model/is_simulated`），单图真走 `model_dispatcher_r880.Dispatcher`；候选= `load_llm_settings()` 当前模型（`settings_llm`，排第一）+ `build_backends_from_registry(include_llm_settings=True)` 的 enabled 且有 key 的视觉模型（自动去重）；单候选也工作；全失败抛 `LLMCallError`（带 routing，`fallback=human_review`）→ 进 A。
- **C 判官三态 + 防抖告警 ✅（最小主链）**：findings → `risk_judge_mainpath.judge_risks` → 每条 `frame_decision`/`decision_reasons`/`judge_decision`/`routing`，顶层 `decision` ∈ `auto_candidate` / `human_review_required` / `no_candidate`（关人审时 `record_only`）。`auto_candidate` **不改 status、不 confirmed**。同 camera 连续 `alert_debounce_frames`（默认 2，可配 1–10；高风险可 1 帧）帧 auto → shadow 告警候选（`pending_human_confirmation`，不自动确认、不真发通知）落盘 `reports/alerts_r884/` + 响应 + `/api/alerts`。**完整 MainpathOrchestrator 回放/升级状态机未接（见 §8）**。
- **D routing + gateway 真实候选 ✅**：`/api/analyze` 响应含 `routing`（`model_used` / `calls` / `attempts_total` / `fallback_used` / `fallback` / `failed_calls` / `candidate_order` / 每次调用 `routing_log` / `excluded`）；`/api/gateway_status` → `route_preview.dispatch` = 与 analyze 同一构造的真实候选（settings 当前模型优先 + registry），旧 `auto/local_only` 注册表预览保留兼容，GUI 网关页新增「真实调度候选（当前配置优先）」。
- **E 检测级账本 + verify ✅**：每次 `/api/analyze` 往 `review_loop.evidence_store`（同一 `reports/review_ledger/ledger.jsonl` 哈希链，不另起 store）追加一条 run 级记录（`record_type=analysis_run_r884`，含 decision/routing/findings 摘要/alert）；`GET /api/evidence/verify` 只读校验（哈希链 + 与 events 绑定；去掉本机绝对路径；篡改可检出）。
- **F 测试 + 真跑 ✅**：新测 34 passed；回归 485 passed, 2 skipped（25 文件）+ 追加 219 passed（10 文件）；空跑旧断言零改动；**真 glm-4v-flash 两次 analyze**（52.3s / 50.0s，各 4 次真实调用，无降级）→ `auto_candidate` + 第 2 帧告警候选 `ALERT-e40a214e24e8`；**不可达端点真失败**（200 + analysis_failed 进队列）；Edge headless 真浏览器 1440×900 **20/20**（0 page error / 0 console error，7 张截图）。

---

## 1. A — 失败不再静默（P0）

落点：`src/mainpath_wiring_r884.py::build_analysis_failed_finding / wire_analysis`，`app/server.py /api/analyze`（coverage 后处理之后、`_pending_review_count` 与写盘之前调用 `wire_analysis`）。

触发：`payload["analysis_errors"]` 非空 **且** `mode != "mock"`（任何 agent trace 的 `error` 都会被 pipeline 汇总进 `analysis_errors`；包括模型 429/超时/拒绝连接/解析失败、以及其它内部错误）。

生成的伪 finding（写进 `payload["findings"]` → 落盘 JSON → `event_store.import_report` → `events` 表；`finding_json` 里保留全部字段）：

```json
{"finding_id":"analysis_failed","rule_id":"analysis_failed_r884","risk_type":"analysis_failed",
 "severity":"high","status":"uncertain","confidence":0.0,"location":"整帧",
 "needs_human_review":true,"human_review_reason":"analysis_failed","error_kind":"llm_error","source":"analysis_error",
 "frame_decision":"human_review_required","decision":"human_review_required","auto_decision_allowed":false,
 "confirmed":false,"auto_confirm":false,"analysis_errors":["…"],"routing":{…},"analysis_failed":true}
```

- 响应新增：`analysis_errors`（已有）、`analysis_failed`（bool）、`decision/frame_decision="human_review_required"`、`decision_reasons`、`routing.fallback="human_review"`、`summary.analysis_failed=true`、`summary.analysis_error_count`、`pending_review` 含该条。
- 事件：`risk_type="analysis_failed"`、`severity=high`、`status=uncertain`、`needs_human_review=true` → `GET /api/events/review-queue` 出现在队列（`review_reasons` 含 `needs_human_review`、`human_review_reason`、`abstain`、`low_confidence`）；`GET /api/events` 的 `finding` 带 `frame_decision`/`decision_reasons`/`routing`。
- 幂等：同一 payload 重复 `wire_analysis` 不会重复追加（按 `risk_type` 判重）；event_id 由 `report_id + finding_id` 稳定生成。
- **未配置 key 的 mock**：`get_llm` 无候选 → `MockLLM`；响应 `mode="mock"`、`simulated=true`、`llm_unconfigured=true`、`routing.unconfigured=true`、`routing.reason="未配置 API Key，本次回落到演示(mock)模式…"`、**不**生成 `analysis_failed`；顶层 decision 保守为 `human_review_required`（模拟结果不可自动确认，但仍走旧低置信入队路径，`needs_human_review` 旧标志不动）。显式 `mock=true` 则 `explicit_mock=true`、`llm_unconfigured=false`。
- GUI：`renderResultSummary`→失败时标题「分析未完成：模型调用失败，不能当作“未发现风险”」、`resultFlags` 加「分析失败」徽标（高风险计数**排除** analysis_failed 伪条目）、`resultSummary.urgent`；`renderReport` 在 `resultBanner` 最前插入红条（逐条列 `analysis_errors` + 怎么办）；`renderRisk` 给 analysis_failed 卡加「分析失败事件」徽标与「它不是“未发现风险”」说明；事件复核卡按 `RISK_LABELS.analysis_failed='分析失败（需人工复核）'` 显示，详情新增「主链决策」「调度路由」两行。
- 说明：伪 finding 的 `severity="high"` 是「需立即处理」标记；`summary.high_risk` 会把它计 1（与 `summary.analysis_failed=true` 一起读）；UI 的高风险徽标已排除它。`analysis_failed` 不在 `risk_types` 白名单里，故对这类事件改类型会被 review_loop 拒绝（预期：对失败事件应重试/人工看图，不是改类型；confirm/reject/resolve 正常）。

## 2. B — DispatcherLLM（P1）

文件：`src/dispatcher_llm_r884.py`（新增，约 600 行）。`src/llm.py::get_llm` 接入：默认（`SAFETY_MODEL_DISPATCH` 未设/非 0）→ `DispatcherLLM`；没有任何可用候选（通常是没 key）→ `MockLLM`；`SAFETY_MODEL_DISPATCH=0` → 旧的 `build_vision_llm()` 单模型直连（回滚开关）。

- 候选构造 `build_candidate_backends()` 直接用 r880 冻结的 `build_backends_from_registry(policy=…, require_key=True, include_llm_settings=True, llm_settings=settings, llm_backend_name="settings_llm")`：settings 当前模型第 1 候选，registry enabled 且有 key 的视觉模型排后并自动去重；支持 OpenAI 兼容 / Anthropic / 本机 Ollama；**没 key 且非本机端点时把 `settings_llm` 从候选剔除**（否则会以 config 错失败，而不是回落 mock 并明确标未配置）。key 不进 notes/日志。
- `DispatcherLLM(BaseLLM)`：`mode="api"`、`is_simulated=False`、`calls`（成功调用数，按增量给 pipeline `model_calls`）、`model` property（真实模型名，如 `glm-4v-flash`，不是后端名 `settings_llm`）。
  - `analyze_images`：单图 → `Dispatcher.dispatch_vision(task, path, prompt, expect_json=True)`；返回 `data`（dict）；解析失败计入 `parse` 并降级。
  - **全失败**：抛 `LLMCallError`（`fallback=human_review`、`routing` 带 attempts/error_kind；无候选时也抛），**不返回空 findings**。agents 的 except 记 `analysis_errors` → A 的 `analysis_failed`。
  - `complete_json(system,user)`：按同一候选顺序/预算循环（OpenAI 路径 `response_format=True`；Anthropic 走 Messages + 顶层 system），失败换候选；同样记 routing_log；默认策略 `use_llm=false` 不会被调用，但有单测。
  - **多图调用**（整图+裁剪图工具复核轮）：r880 只支持单图 → 直连当前配置模型（不降级），routing_log 标 `mode="direct_multi_image"`；失败同样抛 `LLMCallError`。如实写清，不冒充走调度。
  - `routing_summary()`：`schema/policy/configured_model/model_used/calls/attempts_total/fallback_used/fallback_calls/failed_calls/ok/total_latency_s/candidate_order/excluded/model_options/routing_log[]/notes`；每次调用的 routing_log 含 `task/attempts[{backend,kind,model,ok,latency_s,error_kind,error_kind_zh,error}]/tried/error_kinds/chosen/reason/fallback_used/fallback/total_latency_s`。
- `src/pipeline.py` 仅加 2 行：`config["dispatch"] = self.llm.routing_summary() if hasattr(self.llm,"routing_summary") else None`（旧直连/Mock 为 None）。
- 默认 `policy=auto`（`SAFETY_MODEL_DISPATCH_POLICY`）、`max_attempts=2`（候选个数预算，`SAFETY_MODEL_DISPATCH_ATTEMPTS`）；429/超时不原地重试（r880 设计：换候选；单候选立即失败→A 人审）。
- 真跑：单候选 settings_llm=glm-4v-flash，4 次调用 4 attempts、`fallback_used=false`、`model_used=glm-4v-flash`。

## 3. C — 规则判官三态 + 告警防抖（P1，最小主链）

文件：`src/mainpath_wiring_r884.py::judge_and_annotate / AlertDebouncer / wire_analysis`。

**判官适配**（`risk_judge_mainpath.judge_risks`，`mode=api` 时调用一次；mock 不调用）：
- claim：`risk_type`、`prediction_status`（confirmed→yes；其余→partial）、`auto_decision_allowed` = `f.auto_decision_allowed is True and status=="confirmed" and not f.needs_human_review`、`confidence`、`evidence`、`facts=f.rule_facts`。
- 每条 finding 标注：`frame_decision`（=`decision`）、`decision_reasons`（稳定原因码，含判官码 + 在线门码）、`judge_decision`（auto_candidate/human_review/abstain/waived/suppressed/not_in_core7）、`judge_reasons`、`auto_confirm=false`、`confirmed=false`、`routing`（compact）。**不删 finding、不改 `status`、不给 auto 条目设 confirmed。**
- 规则：
  - 判官 `auto_candidate` 且在线门放行 → `auto_candidate`。
  - 判官 `human_review`/`abstain`、判官 suppressed（如「试剂标签可读」但在线 finding confirmed）→ `human_review_required`。
  - `ppe_missing`：判官一律 waived（r773 设计），沿用在线门（`high_risk_experiment` 豁免后 `auto_decision_allowed=True` → auto）。
  - 不在 CORE7（如传感器类 `gas_exposure`）→ `human_review_required`（`risk_type_outside_mainpath_core7`）。
  - `status=rejected` → `suppressed`，不计入顶层决策；`analysis_failed` → 固定 human。
  - **mock** → 所有 finding `human_review_required`（`mock_simulated_output_not_confirmable`），不调用判官，不改旧 `needs_human_review`。
- 顶层：任一 human → `human_review_required`；否则任一 auto → `auto_candidate`；否则 `no_candidate`；`reasons` 汇总 + `frame_route:<decision>`。
- **旧标志语义保留**（r864 旧断言零改动）：判官判人审的条目**不**改 upstream `needs_human_review`，而写 `mainpath_human_review=true` + `human_review_reason`（空时取首个原因码）→ review_loop `_reasons` 的 `human_review_reason` 使其进复核队列；`summary.needs_human_review` 仍是 upstream flag 计数。
- **关人审**（prefs `human_review_enabled=false`，与 `preferences_r885.apply_human_review_gate` 对齐）：`human_review_required → record_only`（`record_only=true`，不入队、不告警、**不自动升 auto**），`mainpath.human_review_gate` 记录原值；`/api/events/review-queue`、`/api/events?review_queue=true` 返回空+`disabled=true`，`pending_review=0`。
- `mainpath` 块：`{schema, decision, reasons, counts{auto_candidate,human_review_required,no_candidate,suppressed,record_only,analysis_failed}, judge{called,decision,risk_types,reasons,requires_human,per_type,claims,error}, human_review_gate, human_review_enabled, preferences{alert_debounce_frames,high_risk_immediate,source}, alert{…}, alert_candidate_after_debounce, alert_triggered_this_frame, confirmed:false, auto_confirm:false, shadow_alert_only:true}`。

**告警防抖**（`AlertDebouncer`，持久化 `reports/alerts_r884/state.json` + 只追加 `alerts.jsonl`；进程内锁 + 原子替换）：
- 阈值：`alert_debounce_frames` 取 `preferences_r885.load()`（默认 2，1–10；env `SAFETY_ALERT_DEBOUNCE_FRAMES` 可覆盖）；`high_risk_immediate=true` 且 auto 条目 severity=high → 1 帧。
- 键：`camera_id`（`/api/analyze` 新可选表单字段 `camera_id`，缺省 `"default"`；≤120 字符、无控制字符，否则 default）。
- 规则：decision=auto → streak+1；否则 streak=0（仅当该 camera 已有状态时写盘，避免 mock/失败污染）；`active = streak >= required`；`triggered = active and not prev_active`；同一 `report_id` 重复提交幂等（不计帧、不重复告警）；触发时写 `alerts.jsonl` 一条 `{alert_id:"ALERT-"+sha1[:12], camera_id, report_id, risk_types, status:"pending_human_confirmation", confirmed:false, confirmed_findings:0, auto_confirm:false, shadow_only:true, created_at, consecutive_auto_frames, required_frames, high_risk_immediate, note}`；持续 auto 不重复触发；`GET /api/alerts` 只读看状态+最近候选。**不自动确认、不发任何真实通知**（webhook/notify 未接，见 §8）。
- 粒度：**以一次 `/api/analyze` 请求为 1 帧**；视频按整份报告 1 个决策（不逐采样帧计数），单图即 1 帧。真实 2 次同 camera 请求已触发。

## 4. D — routing + gateway 真实候选（P1）

- `/api/analyze` 顶层 `routing`：`{schema:"mainpath-wiring-r884-routing", enabled, mode, simulated, configured, explicit_mock, unconfigured(仅mock), policy, policy_hint, configured_model, model_used, calls, attempts_total, fallback_used, fallback, failed_calls, ok, total_latency_s, candidate_order, excluded, model_options, notes, call_log[...], routing_log[...], reason, source}`。有 `analysis_errors` 时顶层 `fallback` 必为 `human_review`、`ok=false`、`analysis_failed=true`（即使 dispatch 层全 ok）。每条 finding 内也带 compact `routing`（写进 `finding_json`）。不含 key / prompt / 图片。
- `GET /api/gateway_status`：`route_preview.dispatch` 新增（与 analyze 同构造、不发请求）：`{schema, policy, policy_hint, primary, candidates[{rank,id,display_name,kind,model,base_url,health_status,key_configured,source,reason}], order, budget, max_attempts, excluded[{id,kind,model,reasons}], fallback_chain, configured_model, settings_candidate, registry, note}`；`route_preview.notes` 说明「看真实候选读 dispatch；旧 auto/local_only 仅是 registry 预览」。旧键 `tasks/policies/auto/local_only/terminal_notes` 原样保留（r825 断言零改动）。
- 实测：真实配置下 `dispatch.order=["settings_llm"]`、`configured_model=glm-4v-flash`、`settings_candidate.included=true`；无 key 时 `candidates=[]`、`settings_candidate.included=false`、`fallback_chain=["human_review"]`。
- UI 网关页：在「路由预览」前插入「真实调度候选（当前配置优先）」卡片（`renderGatewayDispatch`）：首选、策略/预算/配置模型、候选链（→ 人工复核兜底）、候选明细、被排除项与原因；旧的 4 张注册表卡保留并改标题为「注册表路由预览（兼容，仅按 registry last_health）」。

## 5. E — 账本 + verify（P2）

- `mainpath_wiring.append_run_evidence(store, record)`：读 `review_loop.evidence_store`（`ShadowEvidenceStore`，`reports/review_ledger/`）现有条目 → `autonomous_risk_orchestrator.EvidenceLedger(existing).append(record)` 生成 `index/prev_hash/record_hash`（`record.seq==index`）→ `store.append_ledger_entry(entry)`；冲突重读重试 3 次；与 `append_run` 同一条链、同一 verify 规则，但不需要 orchestrator 的 `human_review_queue` 结构，**不另起 store**。
- run 记录（`record_type="analysis_run_r884"`、`schema="analysis-run-evidence-r884-v1"`）：report_id/sample_id/generated_at/strategy_version/mode/decision/decision_reasons/analysis_failed/analysis_error_count/findings_total/findings[risk_type,severity,status,frame_decision,needs_human_review,auto_decision_allowed,confidence]/routing(compact)/alert/note。**不含 key、图片、prompt 全文**。结果写回 `payload["evidence_ledger"]`（含 `ok/index/record_hash/prev_hash/idempotent`）并随报告 JSON 落盘。
- `GET /api/evidence/verify`（新，只读）：`review_loop.verify_evidence()` → `{ok, n_records, head_hash, first_bad_index, errors, review_bindings, ledger, read_only, checked_at}`；递归去掉 `event_db/path/quarantine_file` 等本机绝对路径；异常也 200 + `{ok:false,error}`。篡改 ledger 一行 → `ok=false, first_bad_index=0`（单测）。
- `GET /api/alerts`（新，只读）：`{ok, schema, debounce_frames, cameras{…streak/alert_active/…}, alerts[], count, shadow_only:true, note}`。
- 真实账本：2 次真 analyze 后 `n_records=2`、`ok=true`；浏览器/normalize 未改旧 `review_ledger` 条目。

## 6. 顺手修的 r883 范围内 P1/P2（lead 追加）

1. **P1-1 Markdown 与 JSON 双版本**：`app/server.py` 新增 `_analysis_report_from_payload(payload)`（用最终 findings/traces 重建 `AnalysisReport`）→ 在 PPE 豁免 / coverage / r884 失败事件与判官之后调用 `SafetyAnalysisPipeline._render_markdown(...)` 重写 `{sample_id}_report.md`（并插「- 报告 ID：」）；失败则回退旧行为（仅插报告 ID）并记 `markdown_warning`。测试：`ppe_missing` 被豁免后 MD 不再出现它；`food_or_drink` gap 在 MD 中带 `⚠ 需人工优先复核`；`风险条目：1（其中高风险 1）` 与 JSON 一致；落盘 MD 与 `?format=md` 一致。
2. **P1-4 带空格/括号/`#` 的文件名**：新增 `normalize_sample_stem()`（非法字符→`_`、折叠 `_`/`.`、去首尾 `._-`、限 80；空→`sample`）；`/api/analyze` 用归一后的 stem 作为**落盘文件名与 sample_id**（`IMG_1234 (1).png`→`IMG_1234_1`；`实验 照片 #2.png`→`实验_照片_2`，中文 `\w` 保留），原文件名存 `original_filename`。→ `/api/report/<id>`、`?format=md`、`/api/latest`、反馈/媒体寻址均 200。旧合法名（`same_name.jpg`）不变，`/api/compare` 的 stem 口径不变。
3. **P2-3 只设 `provider=anthropic`**：`load_llm_settings` 在协议=Anthropic 且 base_url 仍是 OpenAI 默认（或空）时改用 `ANTHROPIC_DEFAULT_BASE_URL`；model 仍是 OpenAI 默认（`gpt-4o-mini`/空）时改用新增 `ANTHROPIC_DEFAULT_MODEL="claude-sonnet-4-5"`。`build_vision_llm(settings)` 因此返回 `AnthropicVisionLLM`，`public_llm_settings().protocol=="anthropic"`；OpenAI 路径默认不变。
4. P0-1（失败→人审+GUI analysis_errors/summary.analysis_error_count）即 §1/§3。

> 旧测试零改动：未编辑任何既有测试文件；`test_cleanroom_r864::test_pending_review_count_matches_queue_endpoints`（mock? 不，api 假报告，期望 `summary.needs_human_review==1`）通过——因为我保留了 upstream 标志语义（§3）。

## 7. 测试与证据

### 7.1 pytest

- 新增 `tests/test_wiring_mainpath_r884.py`：**34 passed**（15.55s）。覆盖：DispatcherLLM 成功/降级/全失败/无候选/complete_json/多图；候选构造（settings 优先+registry enabled+去重+无 key 空）；`get_llm` 开关；判官 auto/gap/uncertain/ppe waived/suppressed/unknown/mock/关人审 record_only；失败伪 finding 幂等 + mock 不生成；防抖 2 帧/幂等/高风险 1 帧/重置/双 camera；server 失败→队列/事件/账本；routing+两帧告警+/api/alerts；gap 入队；未配置 key 的 mock 标记；真 pipeline 不可达端点失败；gateway dispatch 预览（有/无 key）；账本追加+篡改 verify；MD 重渲染；文件名归一全链路；anthropic 默认；GUI 静态接线。
- 回归（25 文件）：`test_server_api test_review_loop_r788 test_mainpath_orchestrator_r788 test_gui test_gui_a11y test_gui_ai_transparency_r810 test_gui_controls_r855 test_gui_high_risk_ppe_r773 test_gui_model_accuracy_r816 test_gui_refresh_r838 test_dispatcher_r880 test_gateway_wiring_r825 test_cleanroom_r864 test_ui_click_fixes_r866 test_anthropic_support_r873 test_ux_frontdoor_r877 test_risk_coverage_policy test_prefs_cost_r885 test_wiring_mainpath_r884 test_events test_runtime_integration test_router_fallback_r839 test_reviewloop_fix_r841 test_alert_escalation test_prompt_presets_r868` → **485 passed, 2 skipped in 75.09s**。
- 追加（10 文件）：`test_safety_agent test_llm_retry test_llm_error_decode test_env_config test_runtime test_selfevo_api_r791 test_stream_ingest_r876 test_job_runtime_r882 test_ops_r875 test_report_pdf_r875` → **219 passed in 45.09s**。
- 收尾复跑（UI 小改：record_only 文案 / 失败红条关人审文案之后）：`test_wiring_mainpath_r884 + test_ux_frontdoor_r877 + test_gui` → 86 passed；`test_gateway_wiring_r825 + test_cleanroom_r864 + test_ui_click_fixes_r866 + test_gui_a11y + test_gui_controls_r855` → 49 passed。
- 合计不重复计数：**34 新 + 485（含 34；25 文件）+ 219（10 文件）= 704 passed, 2 skipped / 35 文件**。命令见 §10。

### 7.2 真模型 E2E（glm-4v-flash，`.env` 当前配置）

样本 `data/benchmark56/images/risk_044.jpg`；`camera_id=e2e_r884_cam`；`high_risk_experiment=true`；真实 `create_app(ROOT).test_client()` → `POST /api/analyze`。两次（连续 2 帧）：

| 项 | 第 1 次 | 第 2 次 |
|---|---|---|
| report_id | `20261221_181515_808184_risk_044` | `20261221_181628_777076_risk_044` |
| 耗时 / model_calls | 52.3 s / 4 | 50.0 s / 4 |
| routing | `model_used=glm-4v-flash`, `calls=4`, `attempts_total=4`, `fallback_used=false`, `failed_calls=0`, `candidate_order=["settings_llm"]` | 同左 |
| decision | `auto_candidate` | `auto_candidate` |
| findings | `reagent_management` confirmed → auto_candidate（medium, conf 1.0）；`spill_or_obstruction` rejected → suppressed | 同左 |
| 告警 | streak 1 → `accumulating`，未触发 | streak 2/2 → **`ALERT-e40a214e24e8`** `pending_human_confirmation`，`confirmed=false, auto_confirm=false, shadow_only=true` |
| 账本 | `evidence_ledger.index=0`，`ok=true` | `index=1`，`prev_hash` 接上一条 |
| verify | `ok=true, n_records=1` | `ok=true, n_records=2` |

- 事件：`GET /api/events?sample_id=risk_044` → 4 条（2 次 × 2 findings），`finding.frame_decision` 分别为 `auto_candidate`/`suppressed`，`finding.routing.model_used="glm-4v-flash"`。
- 队列：`/api/events/review-queue` 当时 7 条（均为历史 simulated 事件，旧行为）；**本次高置信 auto_candidate 按设计不进人工队列**（浏览器 check `real_auto_candidate_not_in_human_queue` 通过）；事件复核页「全部事件」可见 4 条新事件及「主链决策 / 调度路由」。
- `/api/alerts` → `count=1`，`ALERT-e40a214e24e8`，`camera_id=e2e_r884_cam`。
- 证据文件：`wiring_mainpath_r884_real_analyze.json`、`wiring_mainpath_r884_real_analyze_2nd.json`、`reports/alerts_r884/state.json`、`reports/alerts_r884/alerts.jsonl`（真实状态目录）。
- 说明：这是 1 个样本 2 次真实调用（4 次模型调用/次），**不是评测**，不构成准确率结论；仅证明在线主链/调度/路由/告警/账本真实生效。

### 7.3 故障注入（真失败路径）

- pytest `test_server_real_dispatch_unreachable_endpoint_fails_closed`：真 pipeline + 真 `DispatcherLLM`，env `SAFETY_LLM_API_KEY=sk-test-fake`、`SAFETY_LLM_BASE_URL=http://127.0.0.1:9/v1`、`SAFETY_LLM_MODEL=fake-model`、`SAFETY_LLM_TIMEOUT=1`、`SAFETY_MODEL_DISPATCH=1` → `POST /api/analyze` 返回 **200**、`analysis_failed=true`、`analysis_errors` 非空、findings=[`analysis_failed`]、`decision=human_review_required`、`routing.enabled=true`、`routing.fallback="human_review"`、`failed_calls>=1`、`model_used=null`、`attempts_total>=1`；复核队列 1 条 `analysis_failed`；`summary.analysis_failed=true`、`pending_review=1`。
- 另有 fake-pool 单测 `test_server_failure_creates_analysis_failed_review_event` 断言事件/队列/落盘 JSON/账本/verify。
- 手工（scratch）真实运行：不可达 + timeout 2 → 9.8 s，200，errors=1，findings=[analysis_failed]，routing.attempts_total=3/failed_calls=3，queue 1。
- 浏览器（隔离副本 8142，env 指不可达）：§7.4 的 10 项 failure checks。

### 7.4 真浏览器（Edge headless + CDP）

- 脚本：`reports/fusion/qa/wiring_mainpath_r884_verify.mjs`；结果 `WIRING_MAINPATH_r884_browser.json`；截图 `wiring_mainpath_r884_shots/`（7 张）；**20/20 passed**，Edge `159.0.4402.55`，pageErrors=0，consoleErrors=0。
- 环境：① 隔离副本 `D:\XHHinfo\tmp\r884_browser\root` 服务 8142（`.env` 空、env 强制不可达端点 → 真失败路径）；② 真实仓库服务 8141（glm-4v-flash，`?latest=1` 打开第 2 次真报告）。
- 失败路径 checks：标题「分析未完成…不能当作“未发现风险”」；红条含错误明细+怎么办；`resultFlags` 有「分析失败」+待复核 1；风险卡「分析失败（需人工复核）」+「分析失败事件」；技术详情有「主链决策/需人工复核/调度路由/已降级|失败」；`resultSummary.urgent` 可见；事件复核队列出现「分析失败（需人工复核）」卡（含为什么需要复核）；事件详情有「主链决策」「调度路由」；网关出现「当前配置实际调度候选」+ `fake-browser-model` + `settings_llm`。
- 真实路径 checks：结果卡出现；flags「自动候选（未确认）」；`resultBanner`「主链判定：自动候选（未确认）」+「告警候选（待人工确认）…不自动确认、不发送真实通知」；技术详情 `glm-4v-flash` / `settings_llm` / 主链决策 / 调度路由；事件复核（全部事件）risk_044 试剂管理异常卡打开，详情含「自动候选（未确认）」+「glm-4v-flash」；网关「真实调度候选」首选 `settings_llm` + `glm-4v-flash`；高置信 auto 不在「只看待复核队列」视图。
- 截图：`failure_result_1440.png`、`failure_events_1440.png`、`failure_event_detail_1440.png`、`failure_gateway_1440.png`、`real_result_1440.png`、`real_event_detail_1440.png`、`real_gateway_1440.png`。

### 7.5 其它

- `pytest` 证据汇总：`reports/fusion/qa/wiring_mainpath_r884_pytest.txt`。
- 备份/哈希：`reports/fusion/qa/wiring_r884_backup/`。

## 8. 没接什么 / 边界（如实）

1. **完整 `MainpathOrchestrator` 回放状态机未接**：没有逐帧 track 时间线 / `process_frame` / `rollback_to` / EvidenceLedger 复放 / 队列 id 绑定；接的是「`risk_judge_mainpath` 判官 + 三态 + 告警防抖 + 写 event」最小主链。防抖是自建的 `AlertDebouncer`（按 camera 的请求级连续帧），不是 r788 的 `debounce_frames`/track 状态机。
2. **告警升级未接**：`alert_escalation.AlertEscalationManager` 的 reminder / ack / reopen、`alert_escalation` audit、复核回调 sync、webhook/notify 均未接；只落 `pending_human_confirmation` shadow 候选，不真发通知、不自动确认；没有 ack/resolve 路由。
3. **多图调用绕过 Dispatcher**：`direct_multi_image`（当前配置直连、不降级）；`complete_json` 虽已实现但默认 strategy `use_llm=false` 不调用。
4. **`model_profiles_r888`（多 API Key/档案）未纳入候选**：候选仍= `load_llm_settings()` + `configs/model_registry.json` enabled 且 key 在环境（按本任务口径）。r888 的 profiles 候选接入留后续。
5. **mock 的保守决策**：mock findings 标 `human_review_required`（不可自动确认），但旧 `needs_human_review` 标志不动；哨兵`llm_unconfigured` 只是标注，未把「未配 key」升级成失败事件（按 lead 口径 mock 除外）。
6. **`analysis_failed` 与统计**：它进入 `findings`/events/`summary.total`/`high_risk`（severity=high）；UI 高风险徽标已排除；下游若按 `findings` 统计误报率需按 `risk_type` 过滤它（或读 `summary.analysis_failed`）。
7. **MD 重渲染**：只重渲染既有 `_render_markdown` 模板（不新增 r884 的 decision/routing 段落）；`analysis_failed` 在 MD 里以普通 finding 形式出现（带 ⚠ 需人工优先复核）。
8. **账本**：run 级一条/次 analyze（非逐帧/逐框）；verify 仅 API，无 GUI 账本面板；`GET /api/evidence/verify` 做全链读取（记录多时可能慢，未加缓存）。
9. **gateway dispatch 预览** health 固定 `unknown`（不探测 /models、不发请求）；按 policy 排序，不读 last_health；旧 auto/local_only 仅 registry。
10. **防抖粒度**：一次 `/api/analyze` 请求=1 帧；视频不按采样帧累计；`camera_id` 需调用方显式传（默认 `default`，会跨不同用户/样本共用 streak；真实 E2E 用了专用 `e2e_r884_cam`）。
11. **未做的 r883 项**：`promote_strategy` 缺 dev_metrics 闸门（P1-2，self_evolution 不在我范围）、JobRuntime 边界（P1-3，另派）。静态准确率旧数（lead 另派人）未动。
12. **cleanroom/真实库写入**：真实 E2E 写了 `reports/sessions/20261221_181515_*`、`20261221_181628_*`、`reports/events.sqlite3`、`reports/review_ledger/ledger.jsonl`（+2 run 记录）、`reports/alerts_r884/`；隔离失败测写在 `D:\XHHinfo\tmp\r884_browser\root`；未清理真实新增（是本次验收证据）。

## 9. 回滚 / 开关

- `SAFETY_MODEL_DISPATCH=0` → `get_llm` 回旧单模型直连（r884 前行为）；`SAFETY_MODEL_DISPATCH_POLICY`（auto/local_only/api_only/local_first）、`SAFETY_MODEL_DISPATCH_ATTEMPTS`。
- `SAFETY_HUMAN_REVIEW_ENABLED=0` 或 `configs/ux_preferences.json human_review_enabled=false` → record_only + 队列空（`preferences_r885` 同款开关）；`alert_debounce_frames`/`high_risk_immediate` 读 preferences；`SAFETY_ALERT_DEBOUNCE_FRAMES` 可覆盖。
- 回滚代码：`reports/fusion/qa/wiring_r884_backup/{server.py,index.html,llm.py}.before-r884`；`pipeline.py` 去掉 `dispatch` 2 行即可（`llm.get_llm` 也需一起回退）。
- 告警状态：删 `reports/alerts_r884/` 即清 streak/候选；账本 append-only，不能删（可 verify 定位；rollback 工具不在此次范围）。

## 10. 复现命令

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
# 新测
.venv\Scripts\python.exe -X utf8 -m pytest -q tests\test_wiring_mainpath_r884.py
# 回归（25 文件，485 passed / 2 skipped）
.venv\Scripts\python.exe -X utf8 -m pytest -q tests\test_server_api.py tests\test_review_loop_r788.py `
  tests\test_mainpath_orchestrator_r788.py tests\test_gui.py tests\test_gui_a11y.py tests\test_gui_ai_transparency_r810.py `
  tests\test_gui_controls_r855.py tests\test_gui_high_risk_ppe_r773.py tests\test_gui_model_accuracy_r816.py `
  tests\test_gui_refresh_r838.py tests\test_dispatcher_r880.py tests\test_gateway_wiring_r825.py tests\test_cleanroom_r864.py `
  tests\test_ui_click_fixes_r866.py tests\test_anthropic_support_r873.py tests\test_ux_frontdoor_r877.py `
  tests\test_risk_coverage_policy.py tests\test_prefs_cost_r885.py tests\test_wiring_mainpath_r884.py `
  tests\test_events.py tests\test_runtime_integration.py tests\test_router_fallback_r839.py tests\test_reviewloop_fix_r841.py `
  tests\test_alert_escalation.py tests\test_prompt_presets_r868.py
# 真模型 E2E（两次；约 2×50s；写真实 reports/events/ledger/alerts）
#   见 §7.2；可用 create_app(ROOT).test_client() + data/benchmark56/images/risk_044.jpg，camera_id=e2e_r884_cam
# 隔离失败服务 8142（.env 清空；环境变量指不可达端点；tmp 副本见 §7.4）
# 真浏览器：Node = C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe
& $node reports\fusion\qa\wiring_mainpath_r884_verify.mjs   # 需 8142 + 8141 两服务在跑
```

---

## 11. 文件清单

| 文件 | 说明 |
|---|---|
| `src/dispatcher_llm_r884.py` | 新：DispatcherLLM / build_candidate_backends / build_dispatcher_llm / LLMCallError |
| `src/mainpath_wiring_r884.py` | 新：判官三态 / analysis_failed / AlertDebouncer / routing 摘要 / run 账本追加 / wire_analysis |
| `src/llm.py` | `get_llm` 接 DispatcherLLM（默认启用+回退）；anthropic 默认 base/model；`ANTHROPIC_DEFAULT_MODEL` |
| `src/pipeline.py` | +2 行：`config["dispatch"]=routing_summary()` |
| `app/server.py` | analyze 接 wire_analysis / ledger / MD 重渲染 / 文件名归一；gateway dispatch 预览；`/api/evidence/verify` `/api/alerts`；队列尊重 human_review_enabled |
| `ui/index.html` | 失败红条/失败卡/徽标；主链判定 & 告警候选 & 降级提示；技术详情决策/routing；事件详情主链决策/路由；新增 analysis_failed 标签；网关真实调度候选卡片 |
| `tests/test_wiring_mainpath_r884.py` | 新：34 用例 |
| `reports/fusion/qa/wiring_mainpath_r884_verify.mjs` | 新：真浏览器走查（20 checks / 7 shots） |
| `reports/fusion/qa/WIRING_MAINPATH_r884_browser.json` + `wiring_mainpath_r884_shots/*.png` | 浏览器证据 |
| `reports/fusion/qa/wiring_mainpath_r884_real_analyze*.json` | 两次真模型响应摘要 |
| `reports/fusion/qa/wiring_mainpath_r884_pytest.txt` | pytest 计数与命令 |
| `reports/fusion/qa/wiring_r884_backup/` | 改前备份 + sha256 |
| `reports/alerts_r884/{state.json,alerts.jsonl}` | 真实告警防抖状态（camera e2e_r884_cam → ALERT-e40a214e24e8） |
