# Kimi K3.1 Pro bbox 加票 · pilot15 盲标与融合评估（r813）

## 结论

**有增量价值，值得在 56 张 / 新独立集上验证三家族融合。** Kimi-only container AP50 为 **0.6497**，但召回达到 **80.28%**（57/71），高于 DeepSeek 现有三路融合的 74.65%（53/71）。以低权重 **w=0.3** 加票后：

- DeepSeek 三路融合 + Kimi：AP50 **0.6923 → 0.7476**（**+5.53 pp**），TP **53 → 61**（**+8**），recall **85.92%**。
- DeepSeek v3 容器框 + Kimi：AP50 **0.6480 → 0.7577**（**+10.97 pp**），TP **48 → 61**（**+13**），recall **85.92%**。
- 与题设现成跨家族结果 **0.7229** 相比，DeepSeek 融合 + Kimi 高 **2.47 pp**；v3 + Kimi 高 **3.48 pp**。本轮没有直接重跑 COCO/YOLO + DeepSeek + Kimi 的三方组合，因此这些比较是加入 Kimi 的两组合结果，不冒充已实测的三家族 AP。

## 盲标与评分方法

1. 标框阶段仅读取 `vlm_bbox_pilot15_r798/roster.json` 和对应 15 张原图；放大裁切也只来自原图。未读取 GT、已有预测或 ensemble 文件。
2. 先保存完整盲标 `kimi_boxes_pilot15_r813.json`，随后才读取 GT 与现有预测并评分；评分后未回改盲标。
3. 输出为 container-only：独立瓶 / 烧杯 / 烧瓶 / 试管 / 小瓶等；密集背景逐瓶、试管逐支，仪器、漏斗、冷凝管、管架不框。
4. AP50 直接复用 `scripts/eval_vlm_bbox_ensemble_r799.py` 的 `ap_for` / IoU 逻辑。融合以已有框为主，Kimi confidence 乘 w；若与任一已保留框 IoU≥0.5 则去重，否则追加。

## 总体结果

| 方案 | w | AP50 | TP / GT | Recall | Preds |
|---|---:|---:|---:|---:|---:|
| Kimi-only | — | **0.6497** | 57 / 71 | 80.28% | 164 |
| DeepSeek 三路融合（基线复算） | — | 0.6923 | 53 / 71 | 74.65% | 94 |
| DeepSeek 三路融合 + Kimi | 0.3 | **0.7476** | 61 / 71 | 85.92% | 205 |
| DeepSeek 三路融合 + Kimi | 0.5 | 0.7466 | 61 / 71 | 85.92% | 205 |
| DeepSeek 三路融合 + Kimi | 0.7 | 0.7111 | 61 / 71 | 85.92% | 205 |
| DeepSeek 三路融合 + Kimi | 1.0 | 0.5712 | 61 / 71 | 85.92% | 205 |
| DeepSeek v3 容器框（基线复算） | — | 0.6480 | 48 / 71 | 67.61% | 69 |
| DeepSeek v3 + Kimi | 0.3 | **0.7577** | 61 / 71 | 85.92% | 186 |
| DeepSeek v3 + Kimi | 0.5 | 0.7535 | 61 / 71 | 85.92% | 186 |
| DeepSeek v3 + Kimi | 0.7 | 0.7295 | 61 / 71 | 85.92% | 186 |
| DeepSeek v3 + Kimi | 1.0 | 0.5969 | 61 / 71 | 85.92% | 186 |

**最佳 DeepSeek 融合加票为 w=0.3；w=0.5 仅低 0.10 pp，可作为新集上的次要候选。** 四种 w 的 TP 都相同，差异来自置信度排序与 FP 对 precision envelope 的影响；w=1.0 明显退化，说明 Kimi 适合作低权重召回补充，不宜无条件同权覆盖。

## TP 增量位置

DeepSeek 三路融合 + Kimi（w=0.3）相对基线没有 TP 损失，增加 8 个 TP：

| sample_id | 基线 TP/GT | 融合 TP/GT | ΔTP |
|---|---:|---:|---:|
| extheat_013 | 3/4 | 4/4 | +1 |
| commons_323 | 8/9 | 9/9 | +1 |
| commons_326 | 3/5 | 4/5 | +1 |
| commons_092 | 5/15 | 10/15 | +5 |
| 其余 11 张 | 不变 | 不变 | 0 |

v3 + Kimi（w=0.3）相对 v3 增加 13 个 TP：extheat_004 +4、extheat_013 +1、extheat_015 +1、commons_323 +1、commons_326 +1、commons_092 +5，其余不变。

## 误差与落地建议

- **误检成本仍高。** Kimi-only 164 框对 71 GT；最佳 DeepSeek 融合为 205 框。`commons_092` 的历史照片密集货架产生 88 个候选，`extheat_034` 的 9 个燃烧金属罐在本 GT 中没有 container 目标。低权重可保留 AP 增益，但后续应加容器语义过滤 / 最低面积与清晰度门控 / 场景先验。
- **互补性明确。** Kimi 在密集瓶架、小容器和若干 DeepSeek 漏检上补回 TP；保留 DeepSeek 主框也避免 Kimi 单路在个别场景的定位损失。
- **建议下一阶段：** 在 56 张或全新独立集上预注册 w=0.3（主）与 0.5（次），实测 DeepSeek + COCO/YOLO + Kimi 三家族并集，同时报告 AP、TP、FP/preds、逐图时延与成本。不要继续在本 pilot15 上细调权重。
- **边界：** 本实验只有 15 张，w 在同一 pilot 上比较，属于探索性结果；GT 是用户确认的 AI 预标注而非全人画，不能作为独立验收或“已达到 80%/90%”的证明。

## 产物与复现

- 盲标：`kimi_boxes_pilot15_r813.json`（15 张，164 container 框）
- 指标：`kimi_bbox_pilot15_r813_eval.json`（总体、逐样本、所有 w）
- 复现脚本：`eval_kimi_bbox_pilot15_r813.py`
- 未 commit，未修改 GT 或既有 ensemble 文件。
