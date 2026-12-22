# REAL_VLM_E2E_FULLCHAIN2_r896 — 真实默认 `/api/analyze` 全链（5 次真实调用，自然跑完）

- 结论：**status=success（自然跑完，不是 capped）**。同一 `.env` provider，真实 Flask `create_app(ROOT).test_client()` 真 multipart `POST /api/analyze`（默认 multi_agent + combined_precheck），**未 mock、未 monkeypatch LLM**、未改 configs/strategy/server/ui、未打印 key、未 commit。本轮保护上限设 12（只用于防失控）；实际 5 次、没有触发，**非 4-call 硬帽**。
- 时间：2026-12-22 08:02:36–08:03:13（Asia/Shanghai）；HTTP 墙钟 **36.3926s**；report.duration_ms=36219；dispatch total_latency_s=35.806s。
- 输入（与 baseline 同一张）：`data/benchmark56/images/epa_chemicals_above_utensils.jpg`，768×1024 JPEG，84647 bytes，sha256 `02ce783a243dd009bf7f717156caa846a508f32d5700097470c896c092db79ab`。
- 产物（新文件，不改旧 baseline/fullchain1 证据）：
  - 本报告
  - `reports/fusion/qa/REAL_VLM_E2E_FULLCHAIN2_r896.json`（21 项 checks 全 true）
  - `reports/fusion/qa/REAL_VLM_E2E_FULLCHAIN2_r896_stdout.txt`（本次原始 stdout）
  - `reports/fusion/qa/real_vlm_e2e_fullchain2_r896_20261222_080236/`：`response.json`（完整 HTTP 响应）、`server_report.json`、`server_report.md`、`input_evidence.jpg`
  - server 原始落盘：`reports/sessions/20261222_080236_845607_epa_chemicals_above_utensils/epa_chemicals_above_utensils_report.json`（202706 bytes）/ `.md`（55993 bytes），report_id=`20261222_080236_845607_epa_chemicals_above_utensils`

## 1. 真实调用与用法

- `.env` 变量名仅有：`SAFETY_LLM_API_KEY`、`SAFETY_LLM_BASE_URL`、`SAFETY_LLM_MODEL`、`SAFETY_LLM_IMAGE_FORMAT`、`SAFETY_LLM_TIMEOUT`（只列名）。safe settings：provider=`openai` 兼容，model=`glm-4v-flash`，host=`open.bigmodel.cn`（https），image_format=`base64`，override_env=false，has_api_key=true。
- HTTP: `status_code=200`, `Content-Type: application/json`, body 141669 bytes。请求表单：`file=epa_chemicals_above_utensils.jpg`, `scenario=chemistry_lab`, `mock=false`；路由 `app/server.py::api_analyze` → `PIPELINE_POOL.analyze` → 真 `SafetyAnalysisPipeline.analyze`，pipeline 用 `get_llm()` 得到的 `DispatcherLLM`，**不是 MockLLM**。
- 响应确认：
  - `mode="api"`，`analysis_mode="multi_agent"`，`ok=true`；响应没有顶层 `is_simulated` 字段，使用同请求捕获的 `pipeline.llm.is_simulated=false`、`pipeline.llm.mode="api"`、顶层 `routing.simulated=false`、`routing.explicit_mock=false` 交叉确认。
  - `payload.model` 为 null（server 响应不设该顶层字段）；**`config.dispatch.model_used="glm-4v-flash"` 且顶层 `routing.model_used="glm-4v-flash"`**，`routing.configured_model="glm-4v-flash"`，`llm.model="glm-4v-flash"`，class=`DispatcherLLM`。
  - **`model_calls=5`**（≥1）；`dispatch.calls=5`, `attempts_total=5`, `failed_calls=0`, `fallback_used=false`；顶层 routing 同样 `calls=5`, `fallback_used=false`, `simulated=false`, `explicit_mock=false`, `source="dispatcher_r880"`。
  - `analysis_errors=[]`；`summary.analysis_failed=false`, `analysis_error_count=0`。
  - 捕获的 `llm.calls=5`，与 report.model_calls 一致；保护 guard 记录 5 次真实 `analyze_images` 入口全部成功，`guard_blocked` 不存在（没有第 6 次请求尝试）。
- 5 次真实调用（全部 task=`analyze_images`，attempt 全 ok）：

| # | task | 耗时 s | prompt | completion | total |
|---|---|---:|---:|---:|---:|
| 1 | lab_inventory | 13.1498 | 2202 | 632 | 2834 |
| 2 | perception_combined | 12.3624 | 4955 | 696 | 5651 |
| 3 | perception_obstruction | 3.9571 | 1216 | 85 | 1301 |
| 4 | perception_combined_followup | 4.3864 | 1968 | 59 | 2027 |
| 5 | perception_confidence_repair | 1.9550 | 1183 | 75 | 1258 |
| **合计** | | **35.806** | **11524** | **1547** | **13071** |

- token 合计来自 `dispatch.usage`/`usage_log`：prompt_tokens=11524，completion_tokens=1547，total_tokens=13071，calls=5，calls_with_usage=5。
- 费用估算：server 本地估算 `est_cost_usd=0.0 USD`（`cost_recorded=true`, cost_error=null，按 `configs/model_prices_r885.json`；已写本地 cost ledger）。这是本地价格表估算，**实际 provider 账单以服务商为准**。

## 2. 响应结果（不是模拟）

- summary：`total=5`, `by_status={uncertain:5}`, `by_severity={uncertain:5}`, `high_risk=0`, `decision="human_review_required"`, `analysis_failed=false`, `pending_review=5`, `needs_human_review=0`。
- findings（5 条，全部 status=uncertain, severity=uncertain, confidence=0.49；0 条 simulated）：
  1. `reagent_management` / uncertain — 位置「上层架子左数第三个」；evidence「标签状态未知，且没有可见 GHS/可读标签证据」；建议停止使用、核对登记表/SDS、补清晰标签。
  2. `reagent_management` / uncertain — 位置「上层架子左数第二个」；同上 evidence/建议。
  3. `reagent_management` / uncertain — 位置「上层架子最右边」；同上。
  4. `reagent_management` / uncertain — 位置「上层架子最左边」；同上。
  5. `spill_or_obstruction` / uncertain — 位置「化学反应室工作台」；evidence「障碍物声明缺少场景或物品清单交叉印证」；建议移走障碍物、恢复通道/出口。
- traces：3 个 agent；`场景感知 Agent` duration_ms=23053，output「5 次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次」，conflicts 记录了 obstruction 必做第二遍 / PPE 裁剪 no_people / structural 补漏 flammable,food / 补漏后 confidence 定点重试；`风险分析 Agent` 0ms（analysis.use_llm=false，保留规则等级；该 trace 的「演示：未调用真实模型」是旧的规则路径文案，**不代表 perception 没调真模型**）；`证据复核 Agent` 3ms，确认 0/不确定 5/驳回 0。所有 trace.error 为空。
- 报告 JSON/MD 已真实落盘；报告大小 202706/55993 bytes。`model_roles` 未启用（默认 off），`config.dispatch` 与 `routing` 均在 JSON 中。

## 3. 与上一轮 baseline 对比（同一图）

| 项 | baseline（REAL_VLM_E2E_r896） | 本轮 fullchain2 |
|---|---|---|
| 路径 | 真实 `SafetyAnalysisPipeline.analyze`，`analysis_mode="baseline"`（单发；未走 Flask） | 真 Flask test_client 真 multipart `POST /api/analyze`，`multi_agent` + combined_precheck |
| 真实调用 | 1 次 | **5 次**（lab_inventory、perception_combined、obstruction、combined_followup、confidence_repair） |
| 耗时 | HTTP/pipeline 墙钟 2.7307s；dispatch 2.6986s | HTTP 36.3926s；report 36.2s；dispatch 35.806s |
| tokens | 1175 prompt + 131 completion = 1306 (1 call) | 11524 + 1547 = 13071 (5 calls) |
| fallback / errors | fallback=false；analysis_errors=[] | fallback=false；analysis_errors=[] |
| findings | 1 条：`food_or_drink` high **confirmed** 0.5 / 水槽附近 | 5 条全部 **uncertain**：4×reagent_management + 1×spill_or_obstruction；无 high/confirmed |
| 模式 | mode=api，analysis_mode=baseline | mode=api，analysis_mode=multi_agent |

- 对比结论：同一图、同一真 provider/模型，baseline 单发直接给出 1 条“食物/饮料高风险”确定结论；默认全链多花 4 次调用/约 13.3× 时间，产出 5 条 uncertain 的试剂标签/障碍物候选（更保守、全部需人审）。两者结论**方向不同**，显示结构化预检/规则/复核会改变输出；这不是准确率结论（未有人工 gold），仅说明全链真实运行成功且成本/时延更高。baseline 未走 server，故没有 server cost 字段；fullchain2 的 cost 估算为 0.0 USD（本地价表）。

## 4. 前一次 fullchain1 的情况（保留，不覆盖）

- `REAL_VLM_E2E_FULLCHAIN_r896.json/md` 仍是第一轮的 **partial_budget_capped**：用户给 4 次上限时，4 次成功调用后 guard 拦住了第 5 次 `perception_confidence_repair`（及重试），所以第一轮不能算默认全链完成。本轮按 lead 指示**不加 4 硬帽**，仅在 12 次保护上限内自然跑完 5 次，未触发上限。旧文件保留、未改。

## 5. 边界

- 本轮 `create_app(ROOT).test_client()` 是同进程真实 Flask 路由 + 真 multipart，不是独立监听端口的服务器；路由/管线/响应/报告落盘都是真实的。
- 12 次只是临时防失控 guard（包装 `llm.analyze_images/complete_json` 计数），**没有改变响应、没有 mock**；实际 5 次，guard 没触发、`status=success`。无任何阻断/补测缺口。
- `payload` 无顶层 `is_simulated` 字段，证据用同请求 `pipeline.llm.is_simulated=false` 及顶层 routing 的 `simulated=false/explicit_mock=false` 确认；不改变 server。
- 全部新 evidence 文件对 `.env` key 做了字节级扫描：**leaks=0**；没有打印 key/prompt 秘密。未改旧 baseline/fullchain1 文件，未改 src/configs/server/ui，未 commit。
