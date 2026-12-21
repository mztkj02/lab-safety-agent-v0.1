# risk71_real_r895 — risk71 真模型全量（glm-4v-flash，n=71，workers=12）

- 执行：agent `risk71-real-r895`；时间 2026-12-21 21:27–21:38（Asia/Shanghai）
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 范围：**只新增 `reports/fusion/qa/` 下 3 个文件**（本报告 + 2 个 JSON）；中间脚本/试点结果在 `D:\XHHinfo\tmp\`。未改产品代码、未改阈值/未调参、未 commit、未删数据、未打印 Key。
- 模型：**glm-4v-flash**（当前生效的 `.env` SAFETY_LLM_* 配置，智谱 OpenAI 兼容端点 `open.bigmodel.cn/api/paas/v4`，当前配置有 Key）。
- 口径（必须随数字传播）：**r785 是回溯基准，无独立 gold，非验收**；holdout 血统，禁止训练/微调/阈值调参。

## 0. 结论（先看这张）

| 指标 | 主运行 A（直接引擎调用，逐条明细） | API 复跑 B（隔离副本，POST /api/benchmark/run） |
|---|---:|---:|
| n / 是否完整 | **71 / 是**（71 张全部、无缺失、无重复） | 71 / 是 |
| 保守漏报 | **5/31 = 16.13%**（95% Wilson 7.1–32.6%） | 7/31 = 22.58%（11.4–39.8%） |
| 阴性自动 FP | **25/40 = 62.50%**（95% Wilson 47.0–75.8%） | 27/40 = 67.50%（52.0–79.9%） |
| parse 成功率 | **71/71 = 100%**（failed_requests=0） | 71/71 = 100% |
| 延迟 p50 / p95 / mean | **4.348s / 16.491s / 6.345s**（max 54.396s） | 4.484s / 18.825s / 6.657s（max 37.737s） |
| 总耗时 wall | **54.41s**（workers=12） | 52.3s（workers=12） |
| tokens | **91,214**（in 85,952 + out 5,262；71/71 有 usage） | 0（API 包装丢 usage，见 §2.2） |
| 成本 est. | **$0.00**（免费档单价 0；仍耗配额，不是账单） | $0.00（同上，按估算 token 记账） |
| gap 违规 / abstain | 0 / 0 | 0 / 0 |

> 主结果 A 是 `risk71_real_r895.json`（含每条 pred/latency/usage）。B 是同模型同 prompt 的 API 全链路真实复跑：**同样 71 张完整**，但聚合数字与 A 不同（漏报 +2、FP +2），原因是 GLM 输出的采样随机性（temperature 默认 0 仍复现不了逐条结果）。**单一一次运行的数字有波动，别把 ±2 条当真实差异**；下面主表用 A，A/B 两列并列，不择优。

## 1. 为什么用 glm-4v-flash（没有新填 Key、没用 Kimi）

- 当前配置链：`.env` 的 `SAFETY_LLM_BASE_URL / SAFETY_LLM_MODEL / SAFETY_LLM_API_KEY` 指向 `glm-4v-flash`，`load_llm_settings()` 判定 Key 已配置。
- 多模型档案 `configs/llm_profiles.json` 只有 `default`（gpt-4o-mini，`api_key` 空）→ `/api/benchmark/datasets` 的 `model_options.risk71` 中该档案 `selectable=false, disabled_reason=未配置 API Key`。
- registry 里的 CommandCode DeepSeek profile 需要 `COMMANDCODE_API_KEY`：项目 `.env` 没有该项、当前进程环境也没有，registry `last_health={status:"needs_key"}` → **不可用，没去新填 Key**。
- Kimi 未调用（按指令避开贵模型）；没有任何 mock 结果混入；全程未打印 Key。

## 2. 评测 API 链路核对

### 2.1 主仓隔离端口 8161（只读：datasets + plan）

`python src/main.py serve --port 8161`（真实仓库、真实配置；跑完已停，8161 已关闭）。

- `GET /api/benchmark/datasets` → `model=glm-4v-flash`, `model_configured=true`, `default_workers=8`; `risk71: n=71, task=risk, n_options=[8,16,32,71]`；`model_options.risk71` 两项：当前生效模型（`usable=true, selectable=true`）与 default 档案（无 Key，禁用）。
- `GET /api/benchmark/plan?dataset=risk71&n=71&workers=8` 与 `workers=12` → `ok=true`，`price_known=true`，`cost_mid=$0.0`；token 预估 106,500–142,000（in 71,000 + out 35,500–71,000）；时间预估 w8 36–71s / w12 24–48s。
- **未在主仓发 `POST /api/benchmark/run`**：该端点会写 `reports/benchmark_r892/<job>_risk71.json`、`history_r893.jsonl` 并向真实成本台账追加行——超出「只新增 reports/fusion/qa」的写范围。因此主结果改用任务允许的直接引擎+现有 LLM 调用路径（§3）。

### 2.2 隔离副本 8162：POST /api/benchmark/run 真跑（confirm=true）

为补上 API 全链路真实证据，把项目复制到 `D:\XHHinfo\tmp\r895_api_root`（只含 app/src/ui/configs 等 + `data/benchmark_risk_r785`，不含 reports/模型权重），起独立服务 8162，跑完已停、副本已删；**不触碰真实仓库 reports/cost_ledger**。

- `POST /api/benchmark/run` body `{dataset:"risk71", n:71, workers:12, confirm:true}` → `202`，`job_id=1a5ad1db1704`，`model=glm-4v-flash, source=current_settings, mock=false, task=risk`。
- 轮询 `GET /api/benchmark/jobs/1a5ad1db1704` → `status=done, done=71/71, error=""`，`cost_recorded=true`。
- 结果（完整证据 `risk71_real_r895_api_rerun.json`，服务端会 pop 掉 items，故只有聚合）：漏报 7/31=22.58%，auto FP 27/40=67.50%，predicted_positive_samples=56，abstain 0，gap 0，parse 71/71=1.0；mean 6.657 / p50 4.484 / p95 18.825 / max 37.737，wall 52.3s；`recommended_workers=12, min_workers_for_1fps=7`；`cost_estimate.usd_mid=0.0`。
- API per-type（B）：reagent recall 16/18=.8889、precision .4848（fn 2、fp 17）；spill 4/6=.6667、.3077（fn 2、fp 9）；packaging 2/5=.4、.25（fn 3、fp 6）；flammable 2/3=.6667、.3333（support 3，仅探索性）。
- **发现（只记录，未改代码）**：`app.server.make_benchmark_llm_call` 的包装 `_call` 固定返回 `usage: None`，所以走 API 的这次真跑 `result.tokens` 全 0（`n_with_usage=0`）。服务端回退到 `estimate_cost` 的估算 token（副本台账记 in 71,000 + out 53,250 = 124,250，est $0.0，`cost_recorded=true`）。真实 usage 只在直接路径能拿到（§3、§5）。

## 3. 先 1 张 → w8/w12 小试 → 全量（主结果 A）

所有运行共用：`src/risk_benchmark_r887.py` 默认 `RISK_PROMPT`（mini-v1，sha256 `dc96fb33…3ae198`，1097 chars）+ `run_risk_benchmark`（同 API 默认参数）；`src/llm.build_vision_llm` 构造客户端、`client.analyze_image(prompt, Path(image), task="benchmark")`（与 `make_benchmark_llm_call` 同一条调用路径）；`temperature` 默认 0。临时脚本 `D:\XHHinfo\tmp\r895_risk71_run.py` 只加了 usage/HTTP 尝试次数捕获，不改产品代码。

| 阶段 | n | workers | wall | mean | p50 | p95 | max | parse | tokens | 漏报 | auto FP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| smoke（首张 risk_022） | 1 | 1 | 2.36s | 2.353s | 2.353s | 2.353s | 2.353s | 1/1 | 1,094（in 1,001/out 93） | 0/1 命中（gold yes→pred flammable_near_heat） | –（无阴性） |
| 小试（前 8 张） | 8 | 8 | 13.54s | 4.644s | 3.164s | 10.363s | 13.534s | 8/8 | 7,503 | 0/4 | 4/4（子集小，不作能力结论） |
| 小试（同前 8 张） | 8 | 12 | 9.21s | 5.203s | 4.579s | 8.331s | 9.207s | 8/8 | 7,490 | 0/4 | 4/4 |
| **全量 A** | **71** | **12** | **54.41s** | **6.345s** | **4.348s** | **16.491s** | **54.396s** | **71/71** | **91,214** | **5/31** | **25/40** |
| API 复跑 B | 71 | 12 | 52.3s | 6.657s | 4.484s | 18.825s | 37.737s | 71/71 | 0* | 7/31 | 27/40 |

- smoke 跑通三件事：真实响应（evidence「图中明显热源（蓝色火焰），附近有独立可燃物」）、usage 回传（1,001/93）、JSON 解析成功（1/1）；单张 2.36s。risk_022 预测 `flammable_near_heat`，与 gold `yes/flammable_near_heat` 一致。
- w8/w12 小试同一批前 8 张：均 8/8 解析成功、每张 `http_attempts=1`（无重试）、无 error；w12 墙钟 9.21s vs w8 13.54s → **选 12** 跑全量。（8 张最多也只能用到 8 并发，所以差异含运行间波动。）
- **全量是否完整**：71 条 = benchmark 全部 71 条；sample_id 唯一 71、集合与顺序均与 gold 一致；无 missing；`failed_requests=0`、`error=0`、`parse_error=null` 71 条；独立重算 `score_risk(gold, items)` 与引擎存储的漏报/FP 完全一致（`meta.rescoring.score_risk_rescore_matches=true`）。

## 4. per-type（主运行 A，broad 口径）

| type | support (yes/partial/total) | TP | FN | FP | recall_broad | precision_broad | 备注 |
|---|---:|---:|---:|---:|---:|---:|---|
| reagent_management | 2/16/18 | 17 | 1 | 15 | 0.9444 (17/18) | 0.5312 (17/32) | |
| spill_or_obstruction | 0/6/6 | 4 | 2 | 7 | 0.6667 (4/6) | 0.3636 (4/11) | |
| packaging_damage | 1/4/5 | 3 | 2 | 6 | 0.6000 (3/5) | 0.3333 (3/9) | 刚好 5 条支持 |
| flammable_near_heat | 1/2/3 | 2 | 1 | 4 | 0.6667 (2/3) | 0.3333 (2/6) | **<5，仅探索性** `insufficient_support=true` |
| food_or_drink | 0/0/0 | – | – | – | – | – | gap：`evaluated=false`，自动预测即违规；本 run 0 违规 |
| container_bulging | 0/0/0 | – | – | – | – | – | gap：同上 |
| ppe_missing | 0/0/0 | – | – | – | – | – | 本基准 PPE 已豁免，不评 |

- per-type 的 FP 是**标签级**计数（合计 15+7+6+4=32 个标签落在 25 个阴性样本上），与样本级 `auto_false_positive_samples=25` 不同。predicted_positive_samples=54；预测标签分布：reagent 32、spill 11、packaging 9、flammable 6；abstain=0、unknown_predicted_types=[]。
- B 的 per-type 见 §2.2；`flammable_near_heat` 在两次运行都 `insufficient_support`。

## 5. 漏报 / 阴性自动 FP 明细（主运行 A）

**保守漏报 5 条（全部是 partial 阳性）**：

| sample_id | gold | pred | 说明 |
|---|---|---|---|
| commons_141 | partial / reagent_management | `[]`、no | 漏（confidence 1.0） |
| labshield_164_head | partial / spill_or_obstruction | `reagent_management` | 命中错类 |
| epaextra_011 | partial / spill_or_obstruction | `packaging_damage` | 命中错类（confidence 100.0） |
| labshield_082_head | partial / packaging_damage | `[]`、no | 漏（confidence 1.0） |
| labshield_055_head | partial / packaging_damage | `reagent_management` | 命中错类 |

**阴性自动 FP 25/40 条**：risk_052, risk_068, risk_074, risk_066, risk_104, commons_072, commons_099, commons_109, commons_115, commons_331, commons_334, commons_356, risk_111, extkimi_004, extkimi_005, extheat_004, extheat_007, extheat_013, extheat_015, extheat_016, extheat_017, extheat_029, extheat_034, epa_chemicals_above_utensils, epa_mercury_jars_above_sink。

## 6. 延时 / tokens / 成本 / 停损

- **延迟（A，单位秒/次）**：n=71，mean 6.345，p50 4.348，p95 16.491，min 1.373，**max 54.396**，总 latency 450.518；**墙钟 54.41s**（engine wall_s；外层 54.408s）。最慢 5 条：risk_068 54.396s、epaextra_011 23.948s、extheat_013 20.838s、risk_049 17.133s、commons_323 15.849s。
- **HTTP**：71 张全部 `http_attempts=1`（0 次重试/退避），0 error；成功请求 71/71。
- **tokens（A，provider usage 实测）**：prompt 85,952 + completion 5,262 = **91,214**；`n_with_usage=71/71`；per_image 1,284.7；in/out 约 1,210.6 / 74.1 每张。与 plan 预估（106,500–142,000）同量级、略低。
- **成本 est.**：按 `configs/model_prices_r885.json`，`glm-4v-flash` 为 `free_tier`（input/output $0.0/Mtok）→ `est_cost_usd = 0.0`，`price_known=true`。**这不是账单**，实际仍消耗智谱 token 配额；没有 provider 账单可核对。A 的 `meta.cost_estimate_from_actual_usage` 用真实 usage 按该价目算出 0.0。
- **并发建议**：`recommend_concurrency` → recommended_workers=12、min_workers_for_1fps=7、required_workers=10、expected_fps_at_workers≈1.89（target 1.0FPS、safety 1.5，基于实测 mean）；`alert_lag` → 12 workers 在 1FPS 目标下 `saturated=true`（p50 4.349s，p95=null），**不能宣称 1FPS 下低滞后**。全量是吞吐评测（并发 12 同时打），不是流式在线时延。
- **停损**：单张上限 60s → 本次 max 54.396s（<60s，未触发，但很靠近）；估算成本上限 $5 → est $0.0（未触发）。没有中途停；没有用 mock 充数。
- 实际全量 wall 54.41s 超过 plan w12 的乐观预估 24–48s（预估按 4–8s/张，未覆盖本次 54s 长尾）；plan 的 worst_case 71s 内。

## 7. 复跑差异（重要，别只报一个数）

- 两次都是 71 张全量、同模型（glm-4v-flash）、同 prompt sha256、同 temperature、同 workers=12：A（直接路径）5 漏 / 25 FP；B（API 路径）7 漏 / 27 FP。
- 说明 GLM 在 temperature 0 下仍有非确定性（或服务端有采样抖动）。**本数据不足以把 16.13% vs 22.58% 当作模型差异；它是同配置同模型的 run-to-run 波动**。想报稳定数字需要多次重复取分布（本轮只做了两轮，不另加结论、不调参）。
- 可复现的只有 A 的逐条明细（JSON items）；B 的 API 结果被服务端 pop 掉 items，只有聚合。两者都是真实调用，均非 mock。

## 8. 口径、限制与不宣称

1. **r785 是回溯基准，不是独立验收**：标签 = 42 条 AI 3 模型共识（r769）+ 29 条用户逐条裁决（r773/r777/r781/r783），`human_double_annotated=false`、`acceptance_ready=false`，**无独立 gold**。r785 参与过 prompt 设计 → 同集数字仅回溯诊断，**不能作为验收依据**。holdout 血统，禁止训练/微调/阈值调参（本轮未做）。
2. `flammable_near_heat` support=3（<5）→ per-type 仅探索性；`food_or_drink`、`container_bulging` support=0（gap，只允许 abstain/人审；本 run 0 违规）；`ppe_missing` 已豁免、不评。
3. 类不平衡（阳性 31/阴性 40，yes 仅 4、partial 27）；1 条多标签（commons_317）。无 bbox 标注，不算 mAP，不与 bbox56 AP50 互比。
4. 许可 15 条仍待回源核实（r887/r831），整组许可侧 NO，与本次数字无关但对外发布前必须解决。
5. 只用一个模型一次主跑 + 一次 API 复跑，n=71；不构成多模型对比或验收结论。整体项目状态依旧 **NO-GO**（HANDOFF r901）。
6. 未改任何阈值/提示词/代码；未 commit。

## 9. 产物与复现

| 文件 | 说明 |
|---|---|
| `reports/fusion/qa/risk71_real_r895.json` | **主结果 A**：完整 `run_risk_benchmark` 输出（含 71 条 items：gold、predicted_risk_types、auto_decision_allowed、prediction_status、abstain、confidence、evidence、parse_ok、latency_s、wall_s、usage、http_attempts、http_latencies_s、error、raw_text(仅失败时)）+ `meta`（usage 实测、成本、Wilson CI、并发建议、停损、试跑汇总、完整性/重算校验）。83KB 级。 |
| `reports/fusion/qa/risk71_real_r895_api_rerun.json` | **API 复跑 B**（隔离副本 POST /api/benchmark/run 的真实结果，聚合；附加 `api_e2e` 说明）；用于链路验证与波动说明，非主结果。 |
| `reports/fusion/qa/risk71_real_r895.md` | 本报告。 |
| `D:\XHHinfo\tmp\r895_risk71_run.py` | 临时运行脚本（只包装 usage 捕获；未入库）。 |
| `D:\XHHinfo\tmp\r895_risk_smoke1.json`、`r895_risk_trial_w8.json`、`r895_risk_trial_w12.json` | smoke / 小试原始结果（tmp）。 |
| `D:\XHHinfo\tmp\r895_datasets_8161.json`、`r895_plan_risk71_w8.json`、`r895_plan_risk71_w12.json` | 主仓 8161 API datasets/plan 快照（tmp）。 |
| `D:\XHHinfo\tmp\r895_api_job_result.json` | 8162 API job 完整返回（tmp，含 result 聚合）。 |

复现主结果（脚本在 tmp，可直接重跑；会消耗 token 配额）：

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe -X utf8 D:\XHHinfo\tmp\r895_risk71_run.py `
  --workers 12 --limit 71 --offset 0 --label full71_w12 `
  --out D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\qa\risk71_real_r895.json
# 再跑 .venv\Scripts\python.exe -X utf8 D:\XHHinfo\tmp\r895_finalize.py 可重新加 meta（会重写 qa JSON）
```

## 10. 过程偏差 / 发现清单

1. 主仓只调用了只读的 datasets/plan；**没有在主仓 POST run**（避免写出 qa 范围外文件）。为补齐 API 全链路证据，在 tmp 隔离副本上真跑了 POST run（§2.2），未动真实仓库配置/台账。
2. **API 路径 usage 丢失**（`make_benchmark_llm_call` 的 `_call` 返回 `usage: None`）→ API 结果 tokens=0、台账只能用 `estimate_cost` 估算 token（副本里 in 71,000/out 53,250，est $0.0）。真实 usage 来自直接路径的临时包装（仅测试脚本，未改产品代码）。建议后续单独修（本轮不改代码）。
3. **同模型同 prompt 复跑不稳定**（A 5/31 vs B 7/31；25/40 vs 27/40）。引用本报告时请连同 A/B 两列，勿只取较小数字。
4. 主 run 的 max 单张 54.396s 距 60s 停损线很近；若线上目标 1FPS，本次 `alert_lag` 显示 12 workers 仍 saturated（p50 4.35s、p95 不可收敛）。
5. 临时脚本第一次 smoke 因我自己脚本的 bug（`Path(...).resolve().lower()`）返回了 1 次 `AttributeError`（0.0s、无网络请求、无 token），修正后重跑成功；该失败记录未进主结果 JSON（主结果从成功 smoke 开始）。不影响任何统计。
6. 本轮未改代码、未 commit、未删数据、未打印 Key。可接活方向（不属本任务）：修 API usage 丢失、其余模型在 risk71 的真跑、多次重复取波动分布。
