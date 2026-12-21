# VLM 横评 · qwen-local（Ollama `qwen2.5vl:3b`）· r865

- 日期：2026-12-21（Asia/Shanghai）
- 模型：Ollama `qwen2.5vl:3b`，3.8B / Q4_K_M / gguf，`capabilities: completion, vision`
- 服务：`http://127.0.0.1:11434`，Ollama 0.40.22；GPU = RTX 5070 Laptop 8GB（本地、免费）
- 目录：`reports/fusion/vlm_bench_r865/qwen_local/`
- 定位：**in-sample 探索 / r785 回溯**；bbox GT 是 AI 预标（merged_boxes_r786，非用户确认），不是验收。

## 0. 结论（TL;DR）

| 任务 | 结果 | 判定 |
|---|---|---|
| A · bbox 56 张 | **AP50 = 0.0117**；TP **13** / 439 GT；preds 301；precision 4.32% / recall 2.96%；7/56 图有 ≥1 个 TP | **不可用**：框数乱、框位粗、密集区常只给 1 个大框 |
| B · risk r785 71 张 | **保守漏报 4/31 = 12.90%**；**阴性自动 FP 39/40 = 97.50%**；阳性 abstain 0；阴性 abstain 1（解析失败那条） | **不可用于自动放行**：表面高召回靠"几乎每图都报 4 类"，阴性几乎全自动 FP |

- 耗时：bbox 56 次共 **284.9 s**，平均 **5.09 s/张**（中位 1.56 s，max 34.81 s）；risk 71 次共 **397.5 s**，平均 **5.60 s/张**（中位 5.30 s，p95 6.83 s，max 20.13 s）。均含模型冷加载，单请求串行、无并发、无重试。
- 解析：bbox 56/56 可用（51 严格 JSON + 5 正则兜底）；risk 69 严格 JSON + 1 字段正则救援 + **1 失败**（2000 token 上限内陷入重复，无 verdict，按 abstain 计分）。

## 1. 方法与口径

### bbox
- 图片：`merged_boxes_r786.json` 的 56 张，GT = 439 个 `container` 框。
- prompt：`PROTOCOL.md` §1 **逐字**（348 字符；sha256 `f19fe5c35e3f9f6f28410b4834d82e6fffc2a75a849f049e4e11cbc7d085a29e`，与 gemini-lite/kimi 同一份）。未加任何额外说明。
- 预处理：RGB → 最长边 ≤896 → JPEG q85。56 张里 10 张长边 >896 被缩小（其余原图本来 ≤768）；坐标按比例映回原图。
- 调用：`/v1/chat/completions`，`temperature=0`，`max_tokens=2048`，无 seed、单次调用。未看 GT/旧预测。
- 评分：直接复用 `scripts/eval_vlm_bbox_expand56_r800.py` 的 `ap50()`（按 conf 降序贪心 IoU≥.5，all-point 插值），只评 `container`。
- **坐标约定**：qwen2.5vl:3b 输出的是 **0–1000 归一化坐标**（探针：500×667 图输出 `[225,179,540,806]`，500×375 图输出 `[56,12,960,384]`）。按 `x/1000*w, y/1000*h` 映回原图并 clip。合理性校验：归一化解读 AP50=0.0117 > 当像素直接截断解读 AP50=0.0027；且 500px 图出现 x2=979 只可能是 0–1000。

### risk
- 图片：`data/real_ehs_independent_holdout_r785/manifest.json` 全部 71 张（yes 4 / partial 27 / no 40）；最长边 ≤896、JPEG q85（18 张 >896 被缩小）。
- prompt：`prompt_v31_blind_only_r816.md` **全文**（sha256 `62afdc19af041723f81c38446db513e1062dfbc8611b2a6eaacad98374510fb9`，6645 字符），仅在末尾追加与 glm4v/前序 v3.1 run 相同的一行 wrapper：`【本次输入】下面这张图的 sample_id 是 {sid}。只输出该图的 JSON（一个 JSON 对象，不要 markdown 围栏，不要别的文字）。` 未改 rubric。
- 调用：**Ollama 原生 `/api/chat`**，`options={num_ctx:8192, temperature:0, num_predict:2000}`，无 seed、单次调用。原因见 §1.1。n=71，无条件全跑。
- 评分：直接调用 `scripts/evaluate_holdout_r777.py` 的 `load_gold / load_predictions / score`（与 `score_vlm_v31_risk_r817.py` 同 harness、同口径）。`predictions.csv` 先产出再评分。
- 类型规范化：仅把 `reagent` → `reagent_management`（1 张，`epa_big_piney_mercury_spill`）；其余 4 个 core 名均为原名。gap 类型不删不掩（本 run 未出现在 predicted 里，gap 违规=0）。
- 解析失败（无 verdict）写为 `auto=false, status=abstain`，按 harness 规则计为保守漏报（若为阳性）或 abstain（若为阴性）。

### 1.1 为什么 risk 改用原生 `/api/chat`（重要）
Ollama 的 **OpenAI 兼容端点忽略 `num_ctx`**，服务默认上下文是 **4096**（`ollama ps` 实测 CONTEXT=4096）。v3.1 prompt + 图实测 `prompt_tokens=3786`，**只剩 ~310 token 给输出**。探针让同一 prompt 继续数数，`/v1` 在 `total_tokens=4096` 处 `finish_reason=length` 截断；即使传 `options.num_ctx=8192` 也无效（仍 4096）——照此跑 v3.1 会系统性截断 JSON、把"上下文不够"误记成"模型不守格式"。
原生 `/api/chat` + `num_ctx=8192` 后，探针 `done_reason=stop`、输出完整 JSON；`ollama ps` 可见上下文 8192。同一模型、同一服务、同一 prompt、同温度。bbox 因 prompt 只有 ~1284 token、输出 ~55 token，继续用 `/v1/chat/completions` 不受影响。
（另：本次首次探针时服务启动的新模型 context 默认 4096；`num_ctx=8192` 是唯一与协议"最大输出 2000"相容的设置。）

## 2. 任务 A · bbox 56 张

### 2.1 指标（container; AP50 同 eval_vlm_bbox_expand56_r800.py）

| 指标 | 值 |
|---|---:|
| images | 56 |
| GT containers | 439 |
| preds (valid boxes) | 301 |
| TP (IoU≥0.5) | **13** |
| FP | 288 |
| precision | 0.0432 |
| recall | 0.0296 |
| **AP50** | **0.0117** |
| mean / median boxes per image | 5.38 / 1.0 |
| images with ≥1 pred | 56/56 |
| images with ≥1 TP | 7/56 |
| images with best IoU ≥0.5 / ≥0.3 / ≥0.1 / =0 | 7 / 11 / 19 / 22 |

- 最好 IoU 仅 0.766（`epa_chemicals_above_utensils`），其后 0.714、0.659、0.655、0.570、0.522、0.521。
- 7 个单 GT 图里只有 3 个 IoU≥0.5（risk_066 0.65、risk_044 0.52、risk_052 0.52），其余 4 个：模型给的是"人"大框或极差框（IoU 0–0.04）。
- 按来源：r785 43 图 410 GT / 271 预测；extkimi 6 图 0 GT（该 6 图 GT 无 container 框）/ 8 预测；epa 7 图 29 GT / 22 预测。

### 2.2 解析
- 56/56 都解析出框（**解析失败率 0%**）；51 严格 JSON，5 张（`commons_353`, `commons_355`, `risk_111`, `commons_177`, `labshield_164_head`）输出的是带文字/不规范数组，用 `[x1,y1,x2,y2]` 正则捞回。
- 格式不忠：prompt 要求 `{"boxes":[...]}`，模型常直接输出**裸数组** `[{...}]`，偶尔 `{"boxes":[...]}` 包一层；这些都被容错解析接受。
- confidence 分布：全是 0.5 或 0.9（0.5 多为正则捞回缺省；平均 0.70），无 `与框质量相关` 的不确定度信号。

### 2.3 行为观察
- 对**单容器图**通常只给 1 框，但框偏大/偏移（见上）；对**密集图**经常也只给 1 个大框（如 `commons_245` 39 GT → 1 框，`risk_057` 40 GT → 1 框，`commons_108` 20 GT → 1 框），少数图会爆出 20–44 框但多为低质量/重复。
- 违反"不框"规则：把 `仪器`、`人`、`纸张`、`手套`、`试管架`、`移液枪` 等也当容器框出（预测 type 计数 top：空 153、试剂瓶 57、纸张 14、人 9、仪器 8、试管 7、container 5…）。
- 结论：3B 模型在本任务上既不会稳定多数框、也不会 tight 框；AP50 1.17% ≈ 随机噪声级别，不建议把 qwen2.5vl:3b 用于 bbox 或任何依赖定位的下游。

### 2.4 耗时
- 合计 **284.9 s** / 56 次；平均 **5.09 s**，中位 **1.56 s**，min 0.48 s，**max 34.81 s**（`commons_353`，输出 43 框；另有 3 张 17–19 s）。串行单并发，含冷加载。按图平均成本 = 本地 GPU 电费，API ¥0。

## 3. 任务 B · risk 盲评 71 张（v3.1）

### 3.1 总览（harness 原样口径；含全部 71 张，失败→abstain）

| 指标 | qwen2.5vl:3b | 参考：DS latest v3.1（r817） |
|---|---:|---:|
| 阳性（yes+partial） | 31 | 31 |
| 保守命中 | 27 | 27 |
| **保守漏报** | **4/31 = 12.90%** | 4/31 = 12.90% |
| 阳性 abstain | 0 | 0 |
| **阴性自动 FP** | **39/40 = 97.50%** | 9/40 = 22.50% |
| 阴性 abstain | 1（=唯一解析失败） | — |
| gap 自动违规 | 0（`gap_type_guard_ok=true`） | 0 |
| 平均预测类型数/图 | 3.34 | — |

**注意**：漏报数"看起来和 DS 相同"没有意义——qwen 平均每图报 ~3 个类型（49/71 图报满 4 类），阴性几乎全被判 auto=yes，是"全报"换来的表面召回。唯一没被计 FP 的阴性正是解析失败按 abstain 的那张；**可解析的 39 张阴性全部自动 FP**。

- 漏报 4 张：`risk_022`（gold `flammable_near_heat`，pred reagent+packaging）、`epaextra_004` / `epaextra_007` / `epaextra_011`（gold `spill_or_obstruction`，pred 仅 packaging）。即 spill 漏 3、heat 漏 1；reagent/packaging 无漏报（因几乎必报）。
- 阴性自动 FP：39 张，`fp_ids` 见 `score_r785.json`；按预测类型计：packaging 64、spill 49、reagent 48、heat 48（per-type FP 含"阳性图但非该类型"的误报）。

### 3.2 per-type（broad: yes+partial）

| 类型 | 支持 | TP | FN | FP | recall | precision | 备注 |
|---|---:|---:|---:|---:|---:|---:|---|
| reagent_management | 18 | 18 | 0 | 48 | 1.0000 | 0.2727 | 几乎每图都报 |
| packaging_damage | 5 | 5 | 0 | 64 | 1.0000 | 0.0725 | 支持=5，临界 |
| spill_or_obstruction | 6 | 3 | 3 | 49 | 0.5000 | 0.0577 | 3 张 epaextra 漏 |
| flammable_near_heat | 3 | 2 | 1 | 48 | 0.6667 | 0.0400 | 支持=3 <5 → insufficient_support |

### 3.3 解析成功数
- 71/71 请求返回，0 超时/0 请求错误。
- **严格 JSON 69/71（97.2%）**；**字段正则救援 1/71**（`commons_293`：在意料外的 `evidence` 字段里把"左侧架子上有瓶子，右侧架子上有瓶子…"重复到 2000 token 上限 `done_reason=length`，但前面的 `predicted_risk_types/auto/status` 已完整输出，按已出现字段恢复，types=4 类、auto=true、status=yes）。
- **解析失败 1/71（1.4%）**：`epa_mercury_jars_above_sink`，在 `stage1_candidates` 里把同一条"无标签玻璃瓶"重复到 `num_predict=2000` 上限，始终没输出判决 → 记 `abstain`（该张为阴性 → 阴性 abstain）。
- 即 **可用判决 70/71**；`done_reason`: stop 69 / length 2。
- 文件格式基本照 prompt 走：中文类型名未出现（除 1 次 `reagent` 别名）、preamble 无、围栏 JSON 普遍有；字段缺失：`confidence` 1、`evidence` 2、`per_type_checks` 2、`stage1/stage2` 2、`review_needed` 2、`prediction_status` 1。
- `prediction_status`: yes 70 / null 1；`auto_decision_allowed`: true 70 / false 1（同解析失败）。即模型从不说 no / partial / abstain。

### 3.4 行为诊断：格式像 JSON，语义是"模板全报"
- 预测类型数分布：4 类 **50/71**（其中 49 张恰为四类全集）、3 类 2、2 类 13、1 类 5、0 类 1。`reagent_management` 被报 66 次、`packaging_damage` 69、`spill_or_obstruction` 52、`flammable_near_heat` 50。
- `confidence` = **0.0 的有 62/71**（0.9 7 张、0.7 1 张、缺 1）——置信度退化为常数，无校准意义。
- **自相矛盾**：65/71 张里，某类型在 `stage2_rejections` 被明确"反证删除"后仍出现在 `predicted_risk_types`；28/71 张存在"predicted 了某类型但自己 `per_type_checks` 写 `结论：无`"；多张 `per_type_checks` 全是"无"却 `prediction_status=yes` 并 auto=true。`review_needed` 也泛化：`gap_container_bulging_observed` 60/71、`gap_food_or_drink_observed` 38/71（仅 review 字段，未进 predicted，所以 gap 违规仍 0）。
- 典型（risk_044）：stage2 把 packaging 以"瓶身无明显缺损"驳回、per_type_checks 全"无"，predicted 却列四类 + auto=true + status=yes。
- 因此**不能把 qwen 的高 recall 当作能力**：它没有从 Stage 2 反证收敛，也没有做"无风险则空列表"的判断，是典型的 3B 指令遵循失败（输出结构在、判决语义崩）。

### 3.5 耗时与 token
- 合计 **397.5 s** / 71 次；平均 **5.60 s**，中位 **5.30 s**，p95 **6.83 s**，min 3.59 s，**max 20.13 s**（两条 length 截断）。串行、含冷加载。
- usage：prompt 合计 267,236 token（均 3763.9/图），completion 合计 32,796（均 461.9/图）；均本地、¥0。

## 4. 局限（必须与数字一起引用）

1. **3B 小模型 + Q4_K_M 量化**：能力上限低；本报告结论只针对 `qwen2.5vl:3b` 这一本地量化版，不代表 Qwen2.5-VL 7B/72B 或云端版。
2. **in-sample**：bbox 56 张的 GT 是 Kimi Code AI 预标（`merged_boxes_r786`，**非用户确认、非 gold**），且 56 张本身来自 r785 集合；risk 的 v3.1 prompt 是在 r785 上设计/迭代的。两者都是**回溯诊断，不是独立验收**。
3. **单次、temperature 0、未固定 seed**：无重复 run/方差估计；Ollama 的采样/并行确定性未验证。`max_tokens=2000` 截断 2 条已如实记。
4. **接口差异**：risk 用原生 `/api/chat` + `num_ctx=8192`，bbox 用 `/v1/chat/completions`（默认 4096 ctx）。原因与探针证据见 §1.1；若强行用 `/v1` 默认 ctx，risk 会有更多截断，数字不可比。
5. **bbox 坐标约定**是探针推断的 0–1000 归一化，不是模型文档保证；已用"直接像素解读"敏感性检查（AP 0.0027 vs 0.0117）佐证，但无法 100% 排除其他映射。
6. **风险评分口径对"全报"有利**：保守漏报只看"pred 与 gold 类型有无交集"，不看 precision；所以必须和阴性自动 FP（39/40）一起读。per-type 的 heat 支持=3（<5）按 harness 属 insufficient support，packaging=5 临界，不能单独下强结论。
7. **解析容错**：5 张 bbox 用正则兜底、1 张 risk 用字段正则救援；若要求严格 JSON，bbox 严格率 51/56=91.1%，risk 69/71=97.2%。另有 1 张 risk 无判决按 abstain（对阴性是"不计 FP"，对阳性会是漏报）。

## 5. 文件

- `REPORT.md`（本文件）
- `bbox_preds.json`：56 张逐项 raw_content、解析框（原图像素坐标）、耗时、usage、parse_mode；
- `bbox_eval.json`：container AP50/TP/preds/recall/precision、解析与耗时汇总、by_source；
- `bbox_response.jsonl`：bbox 原始追加日志；
- `risk_preds.json`：71 张逐项 raw_content、解析字段、耗时、token、done_reason；
- `risk_responses.jsonl`：risk 原始追加日志；
- `predictions.csv`：sample_id,predicted_risk_types,auto_decision_allowed,prediction_status（供 lead 总表/复算；已用 harness CLI 复验）；
- `score_r785.json`：完整 harness 结果 + qwen diagnostics（miss/fp ids、parse_mode、alias、runtime、parsed-only 敏感性）；
- `score_summary.md`：简版评分摘要；
- 脚本：`run_bbox.py`, `eval_bbox.py`, `run_risk.py`, `score_risk.py`, 探针 `probe_bbox1.py`, `probe_multi.py`, `probe_risk1.py`。

复算：`python scripts/evaluate_holdout_r777.py --predictions reports/fusion/vlm_bench_r865/qwen_local/predictions.csv --manifest data/real_ehs_independent_holdout_r785/manifest.json`
