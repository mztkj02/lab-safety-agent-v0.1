# 评测结果

## 总体对比

| 实验组 | 样本数 | 分析失败 | Macro P | Macro R | Macro F1 | F1 95% CI | Micro F1 | 样本漏报率 | 条件漏报率 | 正常误报率 | 无效预测 | 弃权率 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| expert_router_clean_targeted_v2 | 30 | 0 | 0.813 | 0.756 | 0.754 | 0.429~0.902 | 0.714 | 0.318 | 0.318 | 0.250 | 0 | 0.100 |

> **F1 95% CI** 是按样本有放回重采样（固定种子 20261129）得到的区间。
> 重采样包含失败样本，风险失败按 FN 计；无效预测不进入 Macro/Micro 类别。
> 测试集每类只有 3~5 个正样本：**两组区间重叠时，不要声称谁更好**。

> **评测层级**：当前报告与标注没有 track ID，以上均为 sample-level（样本级）指标；
> 不计算、也不声称 event-level（事件级）指标。

## 处理成本对比

| 实验组 | 平均耗时 (ms) | 平均模型调用 | 平均工具调用 | 模型调用总数 |
| --- | --- | --- | --- | --- |
| expert_router_clean_targeted_v2 | 30435.1 | 4.0 | 0.0 | 120 |

## expert_router_clean_targeted_v2 — 分类别指标

| 风险类型 | Precision | Recall | F1 | 支持数 | TP | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- |
| flammable_near_heat | 1.000 | 0.667 | 0.800 | 3 | 2 | 0 | 1 |
| food_or_drink | 1.000 | 0.667 | 0.800 | 3 | 2 | 0 | 1 |
| ppe_missing | 0.667 | 0.444 | 0.533 | 9 | 4 | 2 | 5 |
| reagent_management | 0.600 | 1.000 | 0.750 | 3 | 3 | 2 | 0 |
| spill_or_obstruction | 0.800 | 1.000 | 0.889 | 4 | 4 | 1 | 0 |

主要混淆对：

- `ppe_missing -> reagent_management` × 1
- `food_or_drink -> reagent_management` × 1
- `food_or_drink -> ppe_missing` × 1
