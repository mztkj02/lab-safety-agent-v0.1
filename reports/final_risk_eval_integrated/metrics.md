# 评测结果

## 总体对比

| 实验组 | 样本数 | 分析失败 | Macro P | Macro R | Macro F1 | F1 95% CI | Micro F1 | 样本漏报率 | 条件漏报率 | 正常误报率 | 无效预测 | 弃权率 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| integrated_multi | 43 | 0 | 0.352 | 0.370 | 0.280 | 0.095~0.406 | 0.400 | 0.611 | 0.611 | 0.200 | 0 | 0.093 |

> **F1 95% CI** 是按样本有放回重采样（固定种子 20261129）得到的区间。
> 重采样包含失败样本，风险失败按 FN 计；无效预测不进入 Macro/Micro 类别。
> 测试集每类只有 3~5 个正样本：**两组区间重叠时，不要声称谁更好**。

> **评测层级**：当前报告与标注没有 track ID，以上均为 sample-level（样本级）指标；
> 不计算、也不声称 event-level（事件级）指标。

## 处理成本对比

| 实验组 | 平均耗时 (ms) | 平均模型调用 | 平均工具调用 | 模型调用总数 |
| --- | --- | --- | --- | --- |
| integrated_multi | 24229.3 | 2.33 | 0.0 | 100 |

## integrated_multi — 分类别指标

| 风险类型 | Precision | Recall | F1 | 支持数 | TP | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- |
| flammable_near_heat | 0.000 | 0.000 | 0.000 | 3 | 0 | 0 | 3 |
| food_or_drink | 0.000 | 0.000 | 0.000 | 3 | 0 | 0 | 3 |
| ppe_missing | 0.429 | 0.600 | 0.500 | 5 | 3 | 4 | 2 |
| reagent_management | 0.333 | 1.000 | 0.500 | 3 | 3 | 6 | 0 |
| spill_or_obstruction | 1.000 | 0.250 | 0.400 | 4 | 1 | 0 | 3 |

主要混淆对：

- `flammable_near_heat -> reagent_management` × 2
- `food_or_drink -> reagent_management` × 1
- `food_or_drink -> ppe_missing` × 1
