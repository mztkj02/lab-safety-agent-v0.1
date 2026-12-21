# VLM 横评协议（r865，2026-12-21 13:12）——同一套题、同一 prompt、同一评分

> 目的：用户自己接 API，所以要知道「不同 VLM 拿来干这活到底什么水平」。
> 全部是 **in-sample 探索 / r785 回溯**，GT 是 AI 预标（56）或历史 holdout（r785）→ **不是验收**。

## 0. 候选模型（本机当下可调）
| id | provider | model | 备注 |
|---|---|---|---|
| ds-latest | commandcode | `deepseek/deepseek-v4.1-flash` | 基线；reasoning_effort=off, temp 0 |
| ds-fast | commandcode | `deepseek/deepseek-v4.1-flash-fast` | 同家族 fast |
| kimi | kimicode | `k3.1-pro` | Kimi Code |
| qwen-local | ollama 127.0.0.1:11434/v1 | `qwen2.5vl:3b` | 本地免费 |
| glm4v | zhipu bigmodel | `glm-4v-flash` | 免费；**bbox 之前测过 ≈0**，主要做 risk |
| gemini-lite | gemini proxy 127.0.0.1:17893 | `gemini-3.5-flash-lite` | 免费层 ~20 req/天 → **只做小样本(≤14张)** |

## 1. 任务 A：bbox（容器框）on **56 张**（439 container GT = merged_boxes_r786，AI 预标）
- 图片：`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json` 的 item.image（56 张）。
- **统一 prompt**（逐字用，只换 image）：
```
你是实验室图像容器标注员。只输出 JSON，不要解释。
规则（container-only tight）：
- 只框独立容器——试剂瓶/烧杯/锥形瓶/烧瓶/试管/量筒/容量瓶/广口瓶/试剂罐/样品瓶等；
- 整瓶全形（瓶口/盖顶到瓶底，含盖颈）；
- 密集架/成排逐瓶一框（遮挡只露部分也给可见部分紧框）；
- 细小试管逐支细框；
- 不框：仪器（显微镜/离心机/天平/移液枪/漏斗/冷凝管/培养皿/管架/水槽）、食品/饮料容器、纸箱、手套、耗材、标签/内容物；
- 不确定的也框（confidence 低）。
输出 JSON：{"boxes":[{"xyxy":[x1,y1,x2,y2],"type":"...","confidence":0.9}]}
xyxy 用图像像素坐标（左上原点）。
```
- 图片按最长边 ≤1024 送（base64 JPEG q~85）后把坐标映回原图（或直接原图）。
- 评分：容器 AP50 = 按 conf 降序贪心 IoU≥.5 匹配，all-point 插值（与 `expand56_fusion_r817.py` 同协议）。
- 输出：`preds` json + `eval` json（ap50,tp,gt,preds,recall,precision,平均框数）+ 耗时/成本。

## 2. 任务 B：风险盲评 on **holdout r785 71 张**（yes4/partial27/no40）
- Prompt：`reports/fusion/resident_optimizer/risk_recall/prompt_v31_blind_only_r816.md` **全文逐字**（v3.1）。
- 输出字段：sample_id, predicted_risk_types, auto_decision_allowed, prediction_status, confidence, evidence, review_needed, per_type_checks…（同 prompt 要求）。
- 评分：`scripts/score_vlm_v31_risk_r817.py` 同口径（保守漏报 = gold阳性中 pred 与 gold类型无交集 / abstain；阴性自动FP）。
- 输出：`predictions.csv`（sample_id,predicted_risk_types,auto_decision_allowed,prediction_status）+ score json。

## 3. 通用纪律
- **不要看 GT / 旧预测 / 分析**（盲评）；先冻结 prompt，再跑。
- 每个模型独立目录 `reports/fusion/vlm_bench_r865/<model>/`；报告 `.../<model>/REPORT.md` + 总表由 lead 汇总。
- 失败/限流如实报：成功张数、429/解析失败率。
- 小模型（qwen2.5vl:3b）可能 JSON 解析差 → 记录解析成功率，容错解析（提取 `{...}` 首尾）。
