# 评测结果

## 总体对比

| 实验组 | 样本数 | 分析失败 | Macro P | Macro R | Macro F1 | F1 95% CI | Micro F1 | 样本漏报率 | 条件漏报率 | 正常误报率 | 无效预测 | 弃权率 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| focused_ds_integrated_full_v4_final_v2 | 43 | 0 | 0.543 | 0.750 | 0.597 | 0.393~0.762 | 0.604 | 0.273 | 0.273 | 0.238 | 0 | 0.116 |

> **F1 95% CI** 是按样本有放回重采样（固定种子 20261129）得到的区间。
> 重采样包含失败样本，风险失败按 FN 计；无效预测不进入 Macro/Micro 类别。
> 测试集每类只有 3~5 个正样本：**两组区间重叠时，不要声称谁更好**。

> **评测层级**：当前报告与标注没有 track ID，以上均为 sample-level（样本级）指标；
> 不计算、也不声称 event-level（事件级）指标。

## 处理成本对比

| 实验组 | 平均耗时 (ms) | 平均模型调用 | 平均工具调用 | 模型调用总数 |
| --- | --- | --- | --- | --- |
| focused_ds_integrated_full_v4_final_v2 | 43886.9 | 3.93 | 0.0 | 169 |

## focused_ds_integrated_full_v4_final_v2 — 分类别指标

| 风险类型 | Precision | Recall | F1 | 支持数 | TP | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- |
| flammable_near_heat | 0.500 | 0.333 | 0.400 | 3 | 1 | 1 | 2 |
| food_or_drink | 0.750 | 1.000 | 0.857 | 3 | 3 | 1 | 0 |
| ppe_missing | 0.667 | 0.667 | 0.667 | 9 | 6 | 3 | 3 |
| reagent_management | 0.300 | 1.000 | 0.462 | 3 | 3 | 7 | 0 |
| spill_or_obstruction | 0.500 | 0.750 | 0.600 | 4 | 3 | 3 | 1 |

主要混淆对：

- `ppe_missing -> reagent_management` × 1
- `flammable_near_heat -> spill_or_obstruction` × 1
- `flammable_near_heat -> reagent_management` × 1
