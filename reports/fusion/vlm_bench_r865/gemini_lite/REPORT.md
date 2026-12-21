# gemini-lite 小样本（r865）— bbox 12 张 + risk v3.1 6 张

> 模型：`gemini-3.5-flash-lite`（本机 gemini 代理 `http://127.0.0.1:17893/v1beta`，原生 `generateContent`，key=`GEMINI_API_KEY` 从 User 环境变量读取，未落盘/未打印）
> 日期：2026-12-21 13:17–13:19（Asia/Shanghai）｜工作目录：`reports/fusion/vlm_bench_r865/gemini_lite/`
> **一句话：18 次调用全部成功（0 次 429，0 解析失败）。bbox 12 张子集：容错解析 AP50=0.2001（TP 41/109，preds 152）；但 Gemini 没按 prompt 给像素 xyxy（全是 0–1000 归一化、轴序还摇摆），严格按指令解析仅 AP50=0.0279（TP 7）。risk 6 张：5/5 阳性命中、1/1 阴性判 no（sanity 6/6），但 6 张是挑的，不能当比率。配额极小、样本不足，仅参考。**

## 0. 结论速览

| 项 | 结果 |
|---|---|
| 配额 / 调用 | 免费层约 20 次/天；本次用 **18 次**（bbox 12 + risk 6），**0 次 429**，0 次重试，0 次解析失败；余量约 2 次，未再用 |
| bbox 完成 | **12/12** 张（`merged_boxes_r786` items 前 12，109 个 container GT） |
| bbox 主口径（容错解析） | **AP50 0.2001**，TP 41/109，preds 152，recall 37.6%，precision 27.0%，平均 12.67 框/图（GT 9.08） |
| bbox 严格按 prompt 解析 | **AP50 0.0279**，TP 7/109，preds 152（Gemini 未遵守坐标格式，见 §2.2） |
| bbox 同 12 张参照 | DS latest 新跑（同 prompt）0.1788 / DS 旧 v3（旧 prompt）0.3047 / kimi-only 0.2596 / kimi56 融合 0.4355 |
| risk v3.1 小样本 | **5/5 阳性命中**（保守口径，0 abstain），**阴性 1/1 判 no**，gap 违规 0；即 6/6 sanity 对；但逐类有额外标签（packaging FP 1、spill FP 2、reagent FP 1） |
| 限流 | **未遇 429**；未触发任何重试（15 次/分钟量级都未触及） |
| ⚠️ 可比性 | **12 张子集（109 GT）≠ 56 全量（439 GT），不能与 56 全量 AP 直接比**；GT 是 AI 预标（`merged_boxes_r786`，非人确认）；56 已被用于调参（in-sample）；risk 6 张是 lead 指定的 yes/partial 混合（非随机）。**仅参考，不是验收。** |

---

## 1. 运行与配额

- 端点：`POST http://127.0.0.1:17893/v1beta/models/gemini-3.5-flash-lite:generateContent?key=<GEMINI_API_KEY>`；body `{"contents":[{"parts":[{"text":prompt},{"inline_data":{"mime_type":"image/jpeg","data":<b64>}}]}],"generationConfig":{"temperature":0,"maxOutputTokens":…}}`（bbox 8192 / risk 16384；均正常接受，无 400）。
- 图片：bbox 12 张原图均 ≤1024 px，**按原图原始 JPEG 字节直接送入**（未重采样/未再压缩，坐标映射回原图像素）；risk 6 张原图直接送入。**未 resample**，所以不存在缩放映射误差（坐标问题来自模型自身的 0–1000 归一化，见 §2.2）。
- 顺序：先 bbox（12 次）→ 看 state 无 429 → 再 risk（6 次）；每张一次请求，间隔 2s；**遇 429 立即停**的逻辑在 runner 里已实现并生效（本次未触发）。
- 耗时/用量（`usageMetadata` 求和）：

| 阶段 | 完成 | 429 | 解析失败 | finishReason | prompt tokens | candidates tokens | 平均耗时 |
|---|---:|---:|---:|---|---:|---:|---:|
| bbox | 12/12 | 0 | 0 | STOP ×12 | 15,774 | 6,703 | 4.09 s/张 |
| risk | 6/6 | 0 | 0 | STOP ×6 | 23,494 | 3,204 | 4.21 s/张 |
| **合计** | **18/18** | **0** | **0** | — | **39,268** | **9,907** | — |

- 成本：免费层，无金额费用。调用结束后余量约 2 次/天，**未再冒配额风险去扩样**。
- 限流方面唯一要说明的是：**没有观测到 429**，所以无法给出限流阈值；「约 20 次/天」是既定背景，不是本次测出的。

已冻结的 prompt（逐字）：
- `prompt_bbox_v1.txt` = PROTOCOL §1 统一 bbox prompt 原文，sha256 `f19fe5c35e3f9f6f28410b4834d82e6fffc2a75a849f049e4e11cbc7d085a29e`（与 DS 新跑 / kimi 的 bbox prompt hash 一致）。
- `prompt_risk_v31.txt` = `prompt_v31_blind_only_r816.md` 全文，sha256 `dada92286088760503a5d3fef7e1d2124e1522468355af3653612834a17008ef`；发送时在末尾加一行 `【本次输入】…sample_id 是 {sid}…` wrapper（与 r865 其他 peer 相同约定），未改 prompt 正文。

---

## 2. 任务 A：bbox（前 12 张，子集）

### 2.1 样本与口径

- 取 `merged_boxes_r786.json` 的 **items 前 12 个**（顺序冻结）：
  `risk_044, risk_052, risk_057, risk_068, risk_074, risk_066, risk_104, commons_072, commons_245, commons_093, commons_099, commons_100`
- 这 12 张 GT（container-only）：**109 框**（1,1,40,4,4,1,8,1,39,1,5,4）。56 全量是 439 框。
- 评分函数与 `expand56_fusion_r817.py::ap50` / `eval_kimi56_r827.py::ap50` 一致：class-agnostic，按 conf 降序贪心 IoU≥0.5 匹配，all-point 插值 AP50；gt=sid 的 container boxes。

### 2.2 关键发现：Gemini 不遵守 bbox 输出格式（必须标注）

统一 prompt 写的是「`xyxy` 用图像像素坐标（左上原点）」。Gemini 12/12 张都**没有**给像素坐标，而是给了 **0–1000 归一化坐标**；而且**轴序不稳定**：一部分图按 `[x1,y1,x2,y2]`，另一部分图按 Gemini 原生 grounding 的 `[ymin,xmin,ymax,xmax]`（逐图判定）：

- 例：`risk_044`（500×667）GT 瓶 `[143,115,347,521]`；Gemini 原始 `[290,174,689,778]` → 当作 `xyxy` 归一化×W/1000,×H/1000 得 `[145,116,344.5,519]`，与 GT 几乎重合（正确）。
- 例：`risk_057`（500×375）GT 首瓶 `[89,60,105,108]`；Gemini 原始 `[159,179,290,210]` → 当作 `xyxy` 得 `[79.5,67,145,78.75]`（扁长条，TP=0）；当作 `yxyx` 得 `[89.5,59.6,105,108.75]`（与 GT 几乎重合）。
- 坐标上限全部落在 0–1000 内（如 300×255 的 `risk_104` 出现 x=1000；500×375 的 `risk_057` 出现 y=750、x=810），没有一张是像素坐标；当作像素直接裁会大量越界（有效框 79 个，TP 2）。

**处理（如实披露，不改原始响应）**：
1. 全部原始响应原样存 `raw/bbox/*.json`（含 text + 完整 resp + usage）。
2. 主口径（**tolerant parse**）：0–1000 → 原图 `x*W/1000, y*H/1000`；再用**无 GT 参与**的启发式自动判轴序——「容器多为竖长」，比较两种轴序下 `Σ log(h/w)`，取更大者（`preds_bbox_12.json` 里记录了每图 `axis_order_used` 与两个 logratio）。12 张里 4 张判 `xyxy`（risk_044/074、commons_072/093），8 张判 `yxyx`。
3. 另存 4 种对照口径（`eval_bbox_12.json::parse_variants`）：严格按 prompt 当 `xyxy`、全按 Gemini 原生 `yxyx`、每图用 GT 选轴序的 oracle 上界、不做 0–1000 映射直接当像素。

**判定**：这是模型对统一 prompt 的**格式不遵守 / 不可靠**，不是评分脚本的宽容造假；但**只看严格口径，Gemini 的 bbox 基本不可用**。下游若真要接 Gemini 做 bbox，必须自带「0–1000 归一化 + 双轴序容错解码」解析器，且仍只有下面主口径的水平。

### 2.3 bbox 结果（12 张子集，109 GT）

| 解析口径 | AP50 | TP | preds | recall | precision |
|---|---:|---:|---:|---:|---:|
| **主口径：tolerant（0–1000 映射 + 无监督竖框启发式判轴序）** | **0.2001** | **41** | **152** | 37.6% | 27.0% |
| 严格按 prompt：当 `xyxy`（0–1000→像素） | 0.0279 | 7 | 152 | 6.4% | 4.6% |
| 全部按 Gemini 原生 `yxyx` | 0.1613 | 36 | 152 | 33.0% | 23.7% |
| 每图用 GT 选轴序（**oracle 上界，偏乐观，非合法解析**） | 0.2151 | 41 | 152 | 37.6% | 27.0% |
| 不做 0–1000 映射、当像素直接用（反事实） | 0.0099 | 2 | 79 | 1.8% | 2.5% |

- 主口径平均 **12.67 框/图**（GT 9.08）；召回 37.6% 集中在少数密集图，precision 27.0%。
- 注意：即使 oracle 选轴序，AP50 也只有 0.2151 —— **格式问题只是其中一部分，框本身质量也一般**（见逐图）。

### 2.4 同 12 张参照（**不是同 prompt 的别硬比；下面标清来源**）

| 参照（同一批 12 张 / 109 GT） | AP50 | TP | preds | recall | precision |
|---|---:|---:|---:|---:|---:|
| **DS latest 新跑（r865 `ds/preds_latest.json`，同 prompt，read-only 引用）** | **0.1788** | 25 | 81 | 22.9% | 30.9% |
| DS latest 旧 v3（r800 `v3_part*.json`，旧 prompt 多路，in-sample 调参） | 0.3047 | 45 | 97 | 41.3% | 46.4% |
| Kimi-only（r827 `kimi56_all_r827.json`，54/56；12 张齐全） | 0.2596 | 51 | 334 | 46.8% | 15.3% |
| kimi56 融合配方（r837 `best_preds_56_kimi_r837.json`，kimi+owl+v3+yoloWBF，56 上搜参 → in-sample） | 0.4355 | 59 | 464 | 54.1% | 12.7% |

- DS 新跑与 Gemini **同 prompt**（prompt sha256 一致，已校验 `prompt_sha256_matches_gemini_bbox_prompt=true`）→ 这是最同口径的参照：**Gemini tolerant 0.2001 略高于 DS latest 0.1788，但 Gemini 靠的是容错解析；而 DS 旧 v3（0.3047）、kimi-only（0.2596）、kimi 融合（0.4355）更高。**
- 56 全量背景（仅上下文，**不可与 12 张子集直接比**）：DS fresh 56 = 0.1628（TP 102/439，preds 493）；DS 旧 v3 56 = 0.3366（TP 180/439，preds 567）；kimi-only = 0.4010（54 张）；kimi56 融合 = 0.4674（TP 255，preds 1424）。
- 引用（只读，未改别人文件）：`reports/fusion/vlm_bench_r865/ds/preds_latest.json`（r865 ds agent 的运行产物）、`reports/fusion/vlm_bbox_expand56_r800/v3_part*.json`、`reports/fusion/resident_optimizer/bbox_detect/kimi56_all_r827.json`、`reports/fusion/resident_optimizer/fusion/results_kimi56_r837/best_preds_56_kimi_r837.json`。

### 2.5 逐图（主口径 tolerant）

| sample_id | GT | preds | TP | 图 AP50 | 轴序 | DS fresh TP（同 12 张） |
|---|---:|---:|---:|---:|---|---:|
| risk_044 | 1 | 1 | 1 | 1.000 | xyxy | 1 |
| risk_052 | 1 | 1 | 1 | 1.000 | yxyx | 1 |
| risk_057 | 40 | 66 | 27 | 0.384 | yxyx | 15 |
| risk_068 | 4 | 3 | 1 | 0.083 | yxyx | 4 |
| risk_074 | 4 | 3 | 3 | 0.750 | xyxy | 2 |
| risk_066 | 1 | 1 | 1 | 1.000 | yxyx | 1 |
| risk_104 | 8 | 13 | 3 | 0.087 | yxyx | 0 |
| commons_072 | 1 | 1 | 0 | 0.000 | xyxy | 1 |
| commons_245 | 39 | 54 | 2 | 0.051 | yxyx | 0 |
| commons_093 | 1 | 1 | 1 | 1.000 | xyxy | 0 |
| commons_099 | 5 | 5 | 1 | 0.040 | yxyx | 0 |
| commons_100 | 4 | 3 | 0 | 0.000 | yxyx | 0 |
| **合计** | **109** | **152** | **41** | **0.2001**（全局 AP） | — | **25** |

读法：
- 单瓶/少瓶简单图（risk_044/052/066/093、risk_074）接近满分；`risk_074` Gemini 3/4，DS 2/4。
- 密集货架：`risk_057` Gemini 27/40（66 框，过框明显）比 DS 15/40 好；但 `commons_245` Gemini 2/39（54 框）几乎全错（框成斜排小条，DS 也 0/39）—— **密集图两者都不行**。
- `commons_072` 的 GT 是一根贯穿全高的试管 `[279,41,307,596]`，Gemini 给了个 168×363 的宽框，错对象；`commons_100` 0/4。
- 逐图 AP 已写入 `eval_bbox_12.json::gemini_lite_12_per_image`。

### 2.6 bbox 局限

1. **只 12/56 张（109/439 GT）**，非随机（固定前 12），**不能与 56 全量的 AP 直接比较**，也不能外推全量。
2. GT 是 `merged_boxes_r786` 的 **AI 预标**（Kimi 预标），非用户确认、非人画；56 已用于调参（in-sample）。
3. Gemini 输出格式违反 prompt：**0–1000 归一化 + 轴序不稳定**；主口径依赖启发式判轴序（4 张判 xyxy、8 张判 yxyx），其中 `risk_068`、`commons_100` 与 oracle 选择不同。严格按 prompt 的 `xyxy` 解析 AP50 只有 0.0279。
4. 单次采样（temperature 0），无多次投票/自一致性；`maxOutputTokens 8192` 未截断（12/12 `STOP`）。
5. 免费层余量不足，未能扩样验证。

---

## 3. 任务 B：risk v3.1 小样本（6 张，sanity）

### 3.1 样本与 prompt

- 6 张（lead 指定，**非随机**，yes/partial 混合 + 1 张阴性）：`risk_022, extkimi_009, extkimi_010, extheat_004, labshield_055_head, labshield_164_head`（`extheat_004` 是唯一的 no）。
- prompt：`prompt_v31_blind_only_r816.md` 全文 + 一行 sample_id wrapper；6 张请求前**未读** gold/旧预测；gold 是跑完后才加载并评分的（`risk_score_6.json` 里仍保留原始预测与 gold 对照）。
- 评分：`scripts/evaluate_holdout_r777.py::score` 仅限这 6 张（与 `score_vlm_v31_risk_r817.py` 同口径）；保守命中 = gold 为 yes/partial 且非 abstain 且 `predicted ∩ gold类型 ≠ ∅`；阴性自动 FP = gold no 且非 abstain 且预测类型非空。

### 3.2 结果（6/6 HTTP + JSON 解析成功，全部 `STOP`、全部 `auto_decision_allowed=true`、0 gap 违规）

| sample_id | gold | gold 类型 | Gemini 预测类型 | auto | status | 保守命中 | 备注 |
|---|---|---|---|---|---|---|---|
| risk_022 | yes | flammable_near_heat | packaging_damage, flammable_near_heat | true | yes | ✅ | 多报 packaging（FP） |
| extkimi_009 | yes | packaging_damage | packaging_damage, spill_or_obstruction | true | yes | ✅ | 多报 spill（FP）；review=breakage_source_unclear |
| extkimi_010 | partial | packaging_damage | packaging_damage, spill_or_obstruction | true | yes | ✅ | 多报 spill（FP）；review=breakage_source_unclear |
| extheat_004 | no | — | （空） | true | no | 阴性 clean ✅ | 判 no 正确（DS 此张 FP）|
| labshield_055_head | partial | packaging_damage | packaging_damage | true | yes | ✅ | 精确命中 |
| labshield_164_head | partial | spill_or_obstruction | reagent_management, spill_or_obstruction | true | partial | ✅ | 多报 reagent（FP）；review=label_resolution |

**汇总（`risk_score_6.json::overall`）**：
- positives 5（yes 2 + partial 3）：**hits_conservative 5/5**，misses 0，abstain_positives 0，auto_positives 5/5。
- negatives 1：**auto_false_positive_samples 0/1**，abstain 0。→ **sanity 6/6 对**（5/5 阳性命中 + 1/1 阴性判 no）。
- gap 违规 0；predicted 中无 gap 类型；6/6 都填了 4 类 `per_type_checks`；6/6 JSON 解析成功（无 markdown 围栏问题）。
- **逐类型（broad，n 极小）**：

| 类型 | support | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| packaging_damage | 3 | 3 | 0 | 1 | 1.00 | 0.75 |
| spill_or_obstruction | 1 | 1 | 0 | 2 | 1.00 | 0.33 |
| flammable_near_heat | 1 | 1 | 0 | 0 | 1.00 | 1.00 |
| reagent_management | 0 | 0 | 0 | 1 | — | 0.00 |

→ 召回好看，但**多标签偏松**：5 个阳性里 4 个多报了类型（risk_022 +packaging；extkimi_009/010 +spill；labshield_164_head +reagent）。6 张里只有 labshield_055_head、extheat_004 完全干净。

### 3.3 同 6 张 DS v3.1 参照（读自 `v31_predictions_r785.csv`，in-sample）

| 模型（同 6 张） | 阳性命中 | 阴性自动 FP |
|---|---|---|
| **gemini-3.5-flash-lite** | **5/5** | **0/1** |
| DS v3.1（r817 预测） | 4/5（漏 labshield_164_head） | 1/1（extheat_004 报 spill） |

- DS v3.1 全 71 张背景（`v31_score_r785.json`）：27/31 命中（漏 4/31，12.9%），阴性自动 FP 9/40，abstain 0。
- **不能由此说 Gemini 比 DS 强**：这 6 张是 lead 按 yes/partial 混合**挑的**（5 阳 1 阴、且 4/6 是已知 DS 易错/边缘样本），样本量 6，没有统计意义。能说的只是：**Gemini-lite 在这 6 张上方向判对了，没有因“不确定”abstain，也没有把阴性误报。**

### 3.4 risk 局限

1. **6 张、非随机、非独立**（r785 已参与 prompt 设计；这 6 张是 lead 指定）→ **不能给命中率/漏报率，不能与 71 张全量对比**。
2. 逐类 support 最多 3，precision/recall 只是描述，不作结论。
3. 多标签偏松（4 个阳性带额外 FP 类型）——如果部署时按「任一类型命中即告警」，召回高但人工复核负担会上升。
4. 单次运行，temperature 0；未见 429 或截断（6/6 `STOP`）。
5. gold = r785 manifest（yes/partial/no 由更早轮次给定），回溯性质。

---

## 4. 429 / 限额 / 成本 / 重试

- **本次 18 次请求全部 HTTP 200，0 次 429，0 次 5xx/网络重试**；12 张 bbox + 6 张 risk 均一次成功，全部 `finishReason=STOP`。
- 每条请求均记录了 `attempts`（均为 1 次）与 `usageMetadata`：见 `raw/**/*.json`、`run_log.jsonl`。
- 按「约 20 次/天」估算：已用 18 次，**剩约 2 次**；为不把配额打光，不再追加调用（也未做第二次重复采样）。
- 成本：免费层；无付费调用。
- 若后续有人重跑：`run_gemini_lite_r865.py --stage bbox` / `--stage risk` 会跳过已有成功 raw 并继续；遇 429 会在 `state.json` 记 `quota_stop` 并停止该阶段。

---

## 5. 文件清单（全部在本目录）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `prompt_bbox_v1.txt` / `prompt_risk_v31.txt` | 冻结 prompt（sha256 见 §1） |
| `raw/bbox/{sid}.json` ×12 | 原始响应（text、resp、usage、attempts、parse 诊断、latency），**未改** |
| `raw/risk/{sid}.json` ×6 | 同上（risk） |
| `parsed/risk/{sid}.json` ×6 | 归一化后的 risk 字段（predicted_risk_types、auto、status、confidence、evidence、review_needed、per_type_checks、stage1/2） |
| `preds_bbox_12.json` | bbox 预测（主口径 tolerant；每图记录 `axis_order_used`、logratio、coord_scale） |
| `eval_bbox_12.json` | bbox 评分：主口径、`parse_variants` 5 种口径、同 12 张参照、逐图、run 统计、局限 |
| `predictions_risk_6.csv` | `sample_id,predicted_risk_types,auto_decision_allowed,prediction_status` |
| `risk_score_6.json` | 6 张 risk 评分（overall/per_type/gap/逐样本/DS 同 6 参照/局限） |
| `score_summary.json` | 机器可读汇总 |
| `state.json` / `run_log.jsonl` | 运行状态（quota_stop=null）与逐事件日志 |
| `run_gemini_lite_r865.py` / `score_gemini_lite_r865.py` | 可复现：调用脚本 / 评分脚本（评分不调 API） |
| `bbox_stdout.log` / `risk_stdout.log` / `score_stdout.log` | 运行输出 |

---

## 6. 给 lead 的汇总口径（建议直接引用）

1. **gemini-lite：18/18 成功（bbox 12 + risk 6），0 次 429，0 解析失败，免费层余 ~2 次。**
2. **bbox（前 12 张，109 GT，子集不可与 56 全量比）**：容错解析 **AP50=0.2001，TP 41/109，preds 152**；但 Gemini 全部返回 **0–1000 归一化坐标**且 **xyxy/yxyx 轴序不稳定**（12/12 均非像素），**严格按 prompt 的 xyxy 解析 AP50 仅 0.0279（TP 7）**；即使 oracle 选轴序上界也只 0.2151。同 12 张参照：DS latest 新跑（同 prompt）0.1788、DS 旧 v3 0.3047、kimi-only 0.2596、kimi56 融合 0.4355。
3. **risk v3.1（6 张，lead 指定 yes/partial 混合 + 1 阴性）**：5/5 阳性保守命中、0 abstain、阴性 1/1 判 no、gap 违规 0 → **sanity 6/6**；但多标签偏松（packaging FP 1，spill FP 2，reagent FP 1）；6 张非随机，**不能当比率或与 71 张比较**（同 6 张 DS v3.1 为 4/5 命中 + 1 阴性 FP，仅参照）。
4. **定位**：配额极小（20/天），12/6 张样本不足，GT 为 AI 预标、56 已调参、6 张为挑选样本 → **仅参考，不是验收**。若想用 Gemini 做 bbox，**必须先解决坐标解码（0–1000 + 轴序容错），否则按 prompt 字面解析基本不可用**。
