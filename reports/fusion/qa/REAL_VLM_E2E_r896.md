# REAL_VLM_E2E_r896 — 真实视觉模型端到端（1 次真实调用，非 Mock）

- 结论：**REAL_VLM_E2E_OK**。使用当前项目 `.env` 的 `SAFETY_LLM_*` 配置，真实 `DispatcherLLM` → `Dispatcher` → 云端 provider，视觉调用 **恰好 1 次**，HTTP/模型请求成功，报告 JSON/MD 已落盘。未使用 MockLLM、未 monkeypatch LLM、未新建付费配置、未改 configs/server/ui、未打印 key。
- 时间：2026-12-22 07:22:39–07:22:42（Asia/Shanghai）；主脚本墙钟 2.7307s（provider attempt latency 2.6986s；report duration_ms 2721）。
- 证据文件：
  - 本报告
  - `reports/fusion/qa/REAL_VLM_E2E_r896.json`（脱敏证据 JSON）
  - `reports/fusion/qa/REAL_VLM_E2E_r896_stdout.txt`（本次脚本原始 stdout，已脱敏）
  - `reports/fusion/qa/real_vlm_e2e_r896_run_20261222_072239/epa_chemicals_above_utensils_report.json`（真实 report JSON）
  - 同目录 `epa_chemicals_above_utensils_report.md`（真实报告 MD）
  - 同目录 `input_evidence.jpg`（本次输入图片副本，sha256 见下）
- 运行方式：`D:\XHHinfo\tmp\real_vlm_e2e_r896.py` 用 `.venv\Scripts\python.exe` 执行，stdout 用 `Tee-Object` 捕获。**已真实调用 1 次，勿把此脚本放进自动全量测试重复跑（不在 tests 中）。**

## 1. 输入与真实模型

- 输入图：`data/benchmark56/images/epa_chemicals_above_utensils.jpg`
  - 768×1024 JPEG，84,647 bytes
  - sha256 `02ce783a243dd009bf7f717156caa846a508f32d5700097470c896c092db79ab`
  - 画面：实验室柜内试剂瓶/化学品与下方水槽边的杯子、餐具；人工看是清晰的真实场景图。
- `.env` **变量名**（只列名，不输出值）：`SAFETY_LLM_API_KEY`、`SAFETY_LLM_BASE_URL`、`SAFETY_LLM_MODEL`、`SAFETY_LLM_IMAGE_FORMAT`、`SAFETY_LLM_TIMEOUT`。
- 生效设置（脱敏）：provider=`openai`（OpenAI 兼容），model=`glm-4v-flash`，base_url host=`open.bigmodel.cn`（https），image_format=`base64`，override_env=false，api_key 已配置（仅 `has_api_key=true`；不落值）。
- 路径核对（读当前源码，未改）：
  - `app/server.py:4069` `/api/analyze` → `app.config["PIPELINE_POOL"].analyze(...)`（`server.py:4195`）→ `SafetyAnalysisPipeline.analyze` → `get_llm(force_mock=False)`（`src/llm.py:1183`）→ `dispatcher_enabled()==True` → `build_dispatcher_llm()` → `DispatcherLLM`（`src/dispatcher_llm_r884.py`）。
  - `DispatcherLLM.analyze_images` → `_dispatch_vision_call` → `Dispatcher.dispatch_vision` → `OpenAICompatBackend.call_vision` → `OpenAICompatibleVisionLLM` → provider。
  - 预检确认：`llm_class=DispatcherLLM`, `mode="api"`, `is_simulated=false`, `configured_model=glm-4v-flash`, `calls_before=0`, `dispatcher_enabled=true`，候选只有 `settings_llm`（kind=api, model=glm-4v-flash, key_configured=true，health=unknown），`is_simulated` 不是 Mock。
- **为什么不是 Flask `/api/analyze` multipart**：默认 `/api/analyze` 的 strategy 是 `agents.perception.combined_precheck=true` 的 multi_agent 链：`_run_combined` 首次 `_inspect_once` + `_inspect_obstruction`（chemistry_lab 含 "lab" 时必做第二遍），还可能 confidence repair / missing precheck 等，**至少 2 次，可能 3+ 次**模型调用。为守住用户“最多 1–2 次调用”的预算，本轮走同一个真实 `SafetyAnalysisPipeline.analyze` 的受支持单发模式 `analysis_mode="baseline"`（BaselineAnalyzer：单模型直出，1 次调用）。**Flask 路由本轮没有起/没有走**（证据 JSON `path_decision.server_route_exercised=false`）；不是 Mock，也不是 UI 路径。未改 server/ui。
- 运行 preflight 另确认 `pipeline.llm.dispatcher.candidates()` 仅在构造时本地计算，不发起网络调用；之后只调用 `pipeline.analyze` 一次（没有额外重试/补调）。

## 2. 真实调用证据

| 字段 | 值 |
|---|---|
| LLM 类 | `DispatcherLLM`（`dispatcher_llm_r884`），不是 `MockLLM` |
| 是否模拟 | `is_simulated=false`；report.mode=`api`（非 mock） |
| 模型 | `glm-4v-flash`（`configured_model` 与 `model_used` 一致） |
| 调用次数 | `llm.calls` 0→1；`report.model_calls=1`；`dispatch.calls=1`；`dispatch.attempts_total=1`；routing_log_count=1 |
| 请求成功 | attempt ok=true；fallback_used=false；failed_calls=0；analysis_errors=[] |
| 用量（provider 返回） | prompt_tokens=1175；completion_tokens=131；total_tokens=1306；calls_with_usage=1 |
| 延迟 | provider attempt latency_s=2.6986；pipeline 墙钟 elapsed_s=2.7307；report.duration_ms=2721 |
| usage_log | task=`baseline`，model=`glm-4v-flash`，ts=`2026-12-22T07:22:42+08:00`，tokens 同上 |
| 报告 | `analysis_mode="baseline"`，`mode="api"`，frame_count=1，findings_count=1，status_counts `{confirmed:1,simulated:0}` |

- 解析后的真实模型返回（报告首条）：`risk_type=food_or_drink`，`severity=high`，`status=confirmed`，`confidence=0.5`，`location=水槽附近`；`evidence=在实验室内有食物或饮料存在（如洗碗机中的杯子）。`；`recommendation=应将所有食物和饮料物品移出实验室，以防止交叉污染和误用化学品。`
- 报告开头自述：运行模式=`真实模型 API`；处理耗时=2721 ms；模型调用=1 次；工具调用=0 次。
- 以上均来自实际请求后的 `report.to_dict()` / `dispatch.routing_summary()` 消费结果；不是模拟输出。真实 provider 返回的 JSON 由 BaselineAnalyzer 解析为 1 条 finding。

**checks 全部 true**（见证据 JSON `checks`）：real_llm_class、not_simulated、report_mode_not_mock、baseline_single_shot、model_calls_exactly_one、llm_calls_after_exactly_one、routing_calls_exactly_one、attempts_total_exactly_one、attempt_ok_true、real_model_used、usage_tokens_positive、no_analysis_errors、no_simulated_findings。

## 3. 脱敏与安全

- 脚本只从 `.env` 读取值到内存；stdout 仅打印 `has_api_key=true`、host、model 等脱敏字段，不打印 key 或完整 URL/prompt。
- 对 `REAL_VLM_E2E_r896*` 与 run 目录下 5 个证据文件做字节级 secret 扫描（用 `.env` 的 key 值匹配）：**leaks=0**。
- 未改 `app/server.py`、`ui/index.html`、`configs/*`、`.env`；未 commit；未创建付费配置。
- 本次只调用 1 次真实 VLM（预算上限内），没有第二次重试。若该模型服务商按量计费，以 provider 账单为准。

## 4. 边界 / 限制

- **不是 Flask `/api/analyze` HTTP multipart 路径**：为控制调用次数走真实 pipeline 的 baseline 单发模式（见 §1 原因）；若需要覆盖默认 multi_agent 的 `/api/analyze` 端到端，会超过 1–2 次调用预算，需要另行授权/设置更小策略或接受更多调用。
- baseline 是“单模型直出”对照模式：不跑 Agent/工具/规则/复核；所以本证据不能证明 multi_agent 链路的完整端到端，只证明当前真实 LLM + Dispatcher + pipeline.analyze + report 落盘链路可工作。
- 仅有报告 JSON/MD 与输入图副本；baseline pipeline 不生成标注叠加图（本报告不声称有 overlay）。
- 真实模型判断只作参考；报告自带免责声明（辅助分析，必须人工复核）；本证据不评估该 finding 的准确率。
