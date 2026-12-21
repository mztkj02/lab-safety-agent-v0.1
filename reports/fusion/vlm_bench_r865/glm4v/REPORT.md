# glm-4v-flash 风险盲评（r865，r785 回溯调试）

- 日期：2026-12-21（Asia/Shanghai）；任务：VLM 横评 · 任务 B（risk），`vlmbench-glm-r865`
- 模型：智谱 `glm-4v-flash`（`https://open.bigmodel.cn/api/paas/v4/chat/completions`）
- 样本：r785 holdout **71 张**（yes 4 / partial 27 / no 40；GT 为历史 holdout 标签，AI 预标 + 人工裁定）
- Prompt：`reports/fusion/resident_optimizer/risk_recall/prompt_v31_blind_only_r816.md` **全文逐字** + 仅含 `sample_id` 的一行输入包装；prompt sha256 `dada92286088760503a5d3fef7e1d2124e1522468355af3653612834a17008ef`
- 盲评：运行脚本只读 manifest 的 `sample_id/image`，未读 `gold_status/gold_risk_types/evidence` 或旧预测；GT 只在 `score_glm4v_risk_r865.py` 评分阶段加载。
- 结论先行：**保守漏报 12/31 = 38.71%，阴性自动 FP 32/40 = 80.0%，可用判决 69/71；显著弱于 DS latest v3.1（12.9% / 9/40），且大量高置信度误报，不建议作为独立风险判定器。**

## 1. 运行与解析

| 项 | 结果 |
|---|---|
| API 响应 | 71/71 张均拿到 HTTP 200 响应；0 次 429，0 次重试失败 |
| API 调用次数 | 76（71 次首调 + 5 次截断续写） |
| 严格 JSON 完整解析 | **67/71 = 94.4%** |
| 字段级容错救援 | 4/71（`risk_057`、`risk_124` 救出判决；`commons_317`、`commons_355` 无最终判决） |
| 有可用最终判决 | **69/71 = 97.2%**（`auto_decision_allowed` 解析值均为 true，无一条已解析判决缺 auto） |
| 无最终判决（截断） | 2/71 = 2.8%：`commons_317`、`commons_355`；按 harness「缺样本 = abstain」的保守口径记 `auto=false / status=abstain`，不伪造 auto=true 的 no |
| 截断张数 | 3/71：`risk_057`（续写 1 次后救回 `reagent_management`）、`commons_317`、`commons_355`（续写 2 次仍无判决） |
| gap 违规 | **0**；`gap_type_guard_ok=true`；69 条判决中无 `food_or_drink/container_bulging/ppe_missing` |
| 耗时 | 并发 2，总墙钟 **349.6 s（5.83 min）**；单张调用均值 9.78 s、中位 7.51 s、P95 14.30 s、min 3.74 s、max 65.53 s（含续写重试）；调用耗时合计 694.3 s·张 |
| token | prompt 243,191；completion 32,196（均为 76 次调用合计）；按协议该模型免费，未产生费用 |

**max_tokens 偏差（重要）**：任务要求 2048+，但智谱该模型接口硬上限为 **1024**：实测 `max_tokens=2048` 返回 HTTP 400，`code=1210`，message 明确取值范围 `[1,1024]`。因此正式跑用 `max_tokens=1024`，并在 `finish_reason=="length"` 时追加 assistant 前文 + “从断点续写”提示，最多续 2 次（共 3 段）。共 3 张触发截断（7 次 length 片段），2 张始终停在重复 `stage1_candidates` 的循环里、未输出判决字段。**这低于要求的 2048 输出预算，可能低估或扭曲 GLM 完整输出表现，已如实说明。**

**解析容错**：先剥 markdown 围栏，再用 `JSONDecoder(strict=False)` 扫描平衡 `{...}`（允许续写引入的字符串内原始换行），仅接受含 `predicted_risk_types`/`prediction_status` 的对象，避免把 `per_type_checks` 子对象误当判决；不完整时按字段正则提取 `predicted_risk_types / auto_decision_allowed / prediction_status / confidence / evidence / review_needed`。实测：
- `risk_124`：`finish=stop` 但 JSON 有尾逗号（非法），正则救出 `packaging_damage` + `yes`；
- `risk_057`：首段 1024 截断、续写后拼接处字符串含裸换行导致严格 JSON 失败，正则救出 `reagent_management` + `yes`；
- `commons_317` / `commons_355`：3 段 × 1024 仍反复输出同一候选（`object_location` 分别出现 90 / 76 次，无 `predicted_risk_types`、`per_type_checks`），无可救字段，记解析失败/abstain。
- 69 条已解析判决 `auto_decision_allowed` 全为 true（即“缺 auto 默认 true”规则在已解析判决上实际未触发；两条无判决截断在解析层默认值不计入正式 CSV）。
- 4 条无 `per_type_checks`（即上面两张截断 + `risk_057`/`risk_124` 两条非法 JSON）；67/71 有该字段。13 条 `stage2_rejections=[]`。`risk_057` 的 `per_type_checks` 只是照抄 prompt 模板占位，非真实逐类检查。

### 解析/评分敏感性

| 口径 | 保守漏报 | 阴性自动FP |
|---|---|---|
| **主口径（2 条无判决截断 → abstain）** | **12/31 = 38.71%** | **32/40 = 80.0%** |
| 2 条截断改判为空类型 auto=true 的 “no” | 12/31 = 38.71% | 32/40 = 80.0%（总体不变） |
| 剔除 2 条无判决截断（分母 30/39） | 11/30 = 36.67% | 32/39 = 82.05% |
| 把 2 条 `status=no` 但带类型的自相矛盾项按 no 处理 | 12/31 = 38.71% | 30/40 = 75.0% |

主口径中阳性 abstain 1、阴性 abstain 1；auto-only 漏报 11/30 = 36.67%。`status=no` 但 `predicted_risk_types` 非空有 2 条（`risk_074`、`extkimi_003`，均 gold no）：评分 harness 只看类型与 auto，故按预测类型计入 FP；若以 status 为准 FP 为 30/40=75%。

## 2. 评分结果（`score_vlm_v31_risk_r817.py` 同 harness 口径）

评分直接 import `scripts/evaluate_holdout_r777.py` 的 `load_gold/load_predictions/score`，与 r817 完全同函数、同分母。

| 指标 | GLM-4V-Flash（本次） | DS latest v3.1（r817） |
|---|---:|---:|
| 保守漏报（gold 阳性 31） | **12/31 = 38.71%** | 4/31 = 12.90% |
| 命中（保守） | 19/31 = 61.29% | 27/31 = 87.10% |
| 阳性 abstain | 1 | 0 |
| 阴性自动 FP（gold 阴性 40） | **32/40 = 80.0%** | 9/40 = 22.5% |
| 阴性 abstain | 1 | 0 |
| gap 违规 | 0 | 0 |

- 相对 DS latest：漏报约 **3.0 倍**（38.7% vs 12.9%），阴性自动误报约 **3.6 倍**（80.0% vs 22.5%）。

### 与 DS latest v3.1 配对转移

- 阳性 31：both hit **18**；**DS hit → GLM miss 9**（`risk_022, risk_044, commons_245, commons_092, commons_317, commons_345, commons_357, commons_177, epaextra_011`）；**DS miss → GLM hit 1**（`commons_141`）；both miss 3。
- 阴性 40：both FP 8；DS FP → GLM clean 1（`extheat_004`）；**DS clean → GLM FP 24**；both clean 7。
- 读法：GLM 相对 DS 只多救回 1 个阳性，却丢掉 9 个 DS 命中的阳性，并把 24 个 DS 判干净的阴性新标成 FP；两边同时命中的 18 个也不代表 GLM 有独立增量。

### per-type（仅四个 core 类型；小支持量，探索性）

| 类型 | gold 支持 | GLM TP | GLM FN | GLM FP | GLM recall | GLM precision | DS recall / precision |
|---|---:|---:|---:|---:|---:|---:|---:|
| reagent_management | 18 | 12 | 6 | 11 | 66.67% | 52.17% | 94.44% / 68.0% |
| packaging_damage | 5 | 3 | 2 | 46 | 60.00% | 6.12% | 60.0% / 60.0% |
| spill_or_obstruction | 6 | 4 | 2 | 25 | 66.67% | 13.79% | 83.33% / 50.0% |
| flammable_near_heat | 3 | 0 | 3 | 1 | 0.00% | 0.00% | 66.67% / 100% |

- `flammable_near_heat` support=3（<5，`insufficient_support`），不得下 per-type 结论；packaging=5、spill=6 也仅探索性；reagent 支持 18 最大，GLM recall 66.7%、precision 52.2%，明显低于 DS。
- **误报结构**：GLM 在 69 条有判决输出中预测 `packaging_damage` **49 次**（gold 仅 5 个支持）、`spill_or_obstruction` **29 次**（gold 6）、`reagent_management` **23 次**（gold 18）、`flammable_near_heat` **1 次**（gold 3）。packaging/spill 的 precision 仅 6%/14%，是阴性 FP 的主要来源。
- 69 条判决中 `status=yes` 59、`status=no` 10；多标签 36/69（2 标签 31、3 标签 5）；单标签 25、空 10。GLM 倾向“几乎都判有问题 + 多标 packaging/spill”。
- confidence（69 条有效）：中位 0.9、均值 0.738；1.0×18、0.9×33、0.8×4、0.0×14。即大量错误 FP 是在 0.9/1.0 高置信度下给出的，**置信度不可用作自动放行阈值**。

## 3. 失败模式与定性证据

1. **过度报 packaging/spill**：预测 `packaging_damage` 49/71，是 gold 支持的近 10 倍；`spill_or_obstruction` 29/71，是 gold 的约 5 倍。阳性 recall 尚可（reagent/spill/packaging 60–67%）是以高 FP 换来的——绝非可用 trade-off。
2. **格式冗长、自循环导致截断**：`commons_317` 用 3 段 1024 token 一直重复“烧杯底部缺口”的 stage1 候选（90 个 `object_location` 对象），`commons_355` 重复“右上角白色瓶子”（76 个），始终没走到判决字段。其中 1 条 gold 阳性被记为 abstain miss。
3. **证据与结论脱节/幻觉**：例如 `risk_124` 的 `visible_evidence` 写“白色动物尸体”却判 `packaging_damage`（与实验室玻璃/包装破损语义不符）；`risk_057` 的 `per_type_checks` 直接照抄 prompt 模板文本而非该图实际检查结果。说明模型在套 JSON 形状，而非可靠执行 Stage1/Stage2 规则。
4. **status 与 types 自相矛盾**：`risk_074`、`extkimi_003` 输出 `prediction_status=no` 却给出 `predicted_risk_types=["spill_or_obstruction"]`，且 auto=true，两条均为 gold 阴性 FP。按 harness 以类型为准。
5. 所有 69 条有判决输出均 `auto_decision_allowed=true`（没有主动转人审），即使置信度 0.0；prompt 要求的“无把握转人审”未体现为 abstain/auto=false。阳性/阴性各 1 条 abstain 均来自无判决截断，而非模型的主动弃权。

## 4. 与 DS latest v3.1 对比的结论

- 同一 prompt、同一 71 张、同一评分函数下，**GLM-4V-Flash 风险判定明显弱于 DS latest v3.1**：漏报 38.7% vs 12.9%，阴性自动 FP 80.0% vs 22.5%。
- 多标签并没有换来更高的阳性覆盖：命中 19 vs 27；反而是每张平均预测 `(49+29+23+1)/69 ≈ 1.48` 个类型，大量打在阴性上。`packaging_damage` 49 次预测/46 个 FP，`spill_or_obstruction` 29 次/25 个 FP，是拖垮 precision 的两类。
- 若产品目标以“保守漏报低 + 阴性自动 FP 低”为准，GLM 不适合作为独立 reviewer，甚至不适合作为低成本前置筛（32/40 阴性被自动报出会耗尽人审预算）。最多可作为 **弱能力/廉价对照基线**，或用于展示“单模型不可靠”的横评证据。

## 5. 局限

- **r785 是回溯调试，不是独立验收**：prompt v3.1 已在 r785 上迭代设计；本次结果只说明在该 holdout 上的表现，不能外推为泛化验收。GLM 未参与 prompt 设计，但样本本身已“见过世面”。
- **GLM 语义能力弱、历史上已被打假**：其 bbox 任务曾测 AP≈0（56 张 AP 0，只作语义审计）；历史审计也发现过假阳性/不一致。本次 risk 的高 FP 与幻觉证据与这一背景一致，进一步说明不能把它的“yes”当成真实阳性。
- **API 输出上限 1024**：未满足要求的 2048+；3 张截断、2 张无判决，续写策略是人工容错而非原 prompt 行为。若接口未来放宽，结果可能不同；主口径已对无判决作保守 abstain 处理并给出敏感性。
- **单次运行（temperature=0.1、top_p=0.7）**：未做重复采样/稳定性测；免费模型可能随负载/量化版本波动，无置信区间。
- **小样本/小支持**：n=71；per-type 中 heat 3、packaging 5、spill 6 均只作探索性，不能单独下类型级结论；reagent 18 也仅此一 holdout。
- **GT 性质**：r785 标签由 AI 预标 + 人工裁定混合，非双人独立金标；FP/TP 以该标签集为准。
- **评分口径**：harness 只用 `predicted_risk_types` + `auto_decision_allowed`，忽略 `prediction_status/confidence/evidence/per_type_checks`（故 2 条 status=no 但带类型按 FP 计，已另给敏感性 30/40）。
- **成本**：模型按协议免费，未计费；记录的是 token 与时间，不代表长期免费/限流不变。

## 6. 文件清单

| 文件 | 说明 |
|---|---|
| `glm4v/predictions.csv` | 71 行正式预测：`sample_id,predicted_risk_types,auto_decision_allowed,prediction_status`（2 条无判决截断按 `false,abstain`） |
| `glm4v/score_r785.json` | 完整评分：overall/per_type/gap/paired DS 对比/敏感性/解析诊断/耗时 |
| `glm4v/score_summary.md` | 自动生成的评分摘要 |
| `glm4v/run_glm4v_risk_r865.py` | 正式盲评 runner（并发 2、退避、截断续写、增量 raw/parsed 保存） |
| `glm4v/reparse_glm4v_risk_r865.py` | 只重跑容错解析（不调 API，修正 `risk_057` 等续写解析） |
| `glm4v/score_glm4v_risk_r865.py` | r817 同 harness 评分 + 对比/敏感性 |
| `glm4v/raw/*.json` (71) | 每次 API 返回的完整 content、finish_reason、usage、attempts、request_ids |
| `glm4v/parsed/*.json` (71) | 容错解析后的字段 + `_parse_mode/_truncated/_meta` |
| `glm4v/_img/*.jpg` (71) | 送模型的 ≤1024 长边 JPEG q85 缓存 |
| `glm4v/run_meta.json`、`run_summary.json`、`run_log.jsonl` | 运行参数、prompt sha256、墙钟、事件日志（不含 key） |

复现（User 环境变量 `ZHIPU_API_KEY`，不写入任何文件/日志）：

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
$env:ZHIPU_API_KEY=[Environment]::GetEnvironmentVariable('ZHIPU_API_KEY','User')
$py='C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py reports/fusion/vlm_bench_r865/glm4v/run_glm4v_risk_r865.py --workers 2
& $py reports/fusion/vlm_bench_r865/glm4v/reparse_glm4v_risk_r865.py
& $py reports/fusion/vlm_bench_r865/glm4v/score_glm4v_risk_r865.py
```
