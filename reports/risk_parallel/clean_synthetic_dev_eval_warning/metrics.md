# 评测结果

## 总体对比

| 实验组 | 样本数 | 分析失败 | Macro P | Macro R | Macro F1 | F1 95% CI | Micro F1 | 样本漏报率 | 条件漏报率 | 正常误报率 | 无效预测 | 弃权率 | 不可判定标签 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| clean_synthetic_dev_warning | 140 | 0 | 0.486 | 0.926 | 0.565 | 0.367~0.673 | 0.455 | 0.091 | 0.091 | 0.246 | 0 | 0.243 | 0 |

> **F1 95% CI** 是按样本有放回重采样（固定种子 20261129）得到的区间。
> 重采样包含失败样本，风险失败按 FN 计；无效预测不进入 Macro/Micro 类别。
> 测试集每类只有 3~5 个正样本：**两组区间重叠时，不要声称谁更好**。

> **评测层级**：当前报告与标注没有 track ID，以上均为 sample-level（样本级）指标；
> 不计算、也不声称 event-level（事件级）指标。

## 处理成本对比

| 实验组 | 平均耗时 (ms) | 平均模型调用 | 平均工具调用 | 模型调用总数 |
| --- | --- | --- | --- | --- |
| clean_synthetic_dev_warning | 56875.5 | 4.22 | 0.0 | 591 |

## clean_synthetic_dev_warning — 分类别指标

| 风险类型 | Precision | Recall | F1 | 支持数 | TP | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- |
| container_bulging | 1.000 | 0.667 | 0.800 | 3 | 2 | 0 | 1 |
| flammable_near_heat | 0.500 | 1.000 | 0.667 | 3 | 3 | 3 | 0 |
| food_or_drink | 0.429 | 1.000 | 0.600 | 3 | 3 | 4 | 0 |
| packaging_damage | 0.300 | 1.000 | 0.462 | 3 | 3 | 7 | 0 |
| reagent_management | 0.071 | 1.000 | 0.133 | 1 | 1 | 13 | 0 |
| spill_or_obstruction | 0.615 | 0.889 | 0.727 | 9 | 8 | 5 | 1 |

主要混淆对：

- `spill_or_obstruction -> packaging_damage` × 1
- `container_bulging -> reagent_management` × 1
- `container_bulging -> packaging_damage` × 1
