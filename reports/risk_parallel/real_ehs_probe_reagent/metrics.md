# 评测结果

## 总体对比

| 实验组 | 样本数 | 分析失败 | Macro P | Macro R | Macro F1 | F1 95% CI | Micro F1 | 样本漏报率 | 条件漏报率 | 正常误报率 | 无效预测 | 弃权率 | Warning率 | Alert率 | Normal任意Alert率 | 不可判定标签 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| real_ehs_probe_reagent | 28 | 0 | 0.929 | 0.508 | 0.583 | 0.279~0.745 | 0.489 | 0.607 | 0.607 | 0.000 | 0 | 0.321 | 0.000 | 0.536 | 0.000 | 0 |

> **F1 95% CI** 是按样本有放回重采样（固定种子 20261129）得到的区间。
> 重采样包含失败样本，风险失败按 FN 计；无效预测不进入 Macro/Micro 类别。
> 测试集每类只有 3~5 个正样本：**两组区间重叠时，不要声称谁更好**。

> **评测层级**：当前报告与标注没有 track ID，以上均为 sample-level（样本级）指标；
> 不计算、也不声称 event-level（事件级）指标。
> **告警口径**：warning/alert 率分母为成功分析样本；normal_any_alert_rate 分母为全部 normal（含失败/缺失）。
> **无效预测**：白名单外类型计样本级误报，但不进入 Macro/Micro 类别 FP。

## 处理成本对比

| 实验组 | 平均耗时 (ms) | 平均模型调用 | 平均工具调用 | 模型调用总数 |
| --- | --- | --- | --- | --- |
| real_ehs_probe_reagent | 41570.9 | 3.93 | 0.0 | 110 |

## real_ehs_probe_reagent — 分类别指标

| 风险类型 | Precision | Recall | F1 | 支持数 | TP | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- |
| flammable_near_heat | 1.000 | 0.333 | 0.500 | 6 | 2 | 0 | 4 |
| food_or_drink | 0.714 | 1.000 | 0.833 | 5 | 5 | 2 | 0 |
| ppe_missing | 1.000 | 0.500 | 0.667 | 2 | 1 | 0 | 1 |
| reagent_management | 1.000 | 0.200 | 0.333 | 15 | 3 | 0 | 12 |

主要混淆对：

- `flammable_near_heat -> food_or_drink` × 1
- `reagent_management -> food_or_drink` × 1
- `flammable_near_heat -> spill_or_obstruction` × 1
- `reagent_management -> container_bulging` × 1
