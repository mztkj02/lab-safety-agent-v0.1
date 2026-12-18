# 自进化体系 v2 报告：困难样本挖掘 + 统计闸门

- 对照：**baseline** → **v13**（43 个样本）
- 统计闸门结论：**通过（建议晋升）**
- ΔMacroF1 = +0.5697，配对 bootstrap 95% CI [0.3261, 0.6732]，McNemar 精确检验 p = 0.007812（A 独对 0 / B 独对 8）

## 指标对比

| 指标 | baseline | v13 |
|---|---|---|
| Macro F1 | 0.3213 | 0.891 |
| Micro F1 | 0.4255 | 0.8947 |
| 正常样本误报率 | 0.44 | 0.08 |
| 漏报率 | 0.186 | 0.0233 |
| 弃权率 | 0.1628 | 0.3256 |
| 失败率 | 0.0 | 0.0 |

## 困难样本（baseline）：21 / 43（48.8%）

根因分布：false_alarm ×11，wrong_risk_type ×5，missed_risk ×2，extra_type ×2，abstain ×1

| 样本 | 类型 | 根因 | 真值 | 预测 |
|---|---|---|---|---|
| 4031319 | false_positive | false_alarm | normal | reagent_management |
| 7230876 | false_positive | false_alarm | normal | reagent_management |
| 8442029 | false_positive | false_alarm | normal | reagent_management |
| 8531365 | false_positive | false_alarm | normal | ppe_missing,reagent_management |
| 8851081 | false_positive | false_alarm | normal | reagent_management |
| 8851786 | mixed | wrong_risk_type | ppe_missing | reagent_management |
| 9243372 | false_positive | false_alarm | normal | reagent_management |
| 9243559 | false_positive | false_alarm | normal | reagent_management |
| 9243751 | false_positive | false_alarm | normal | ppe_missing |
| synth_confuse_07 | false_positive | false_alarm | normal | ppe_missing |
| synth_confuse_10 | false_positive | false_alarm | normal | spill_or_obstruction |
| synth_confuse_11 | false_positive | false_alarm | normal | reagent_management |
| synth_flammable_near_heat_02 | mixed | wrong_risk_type | flammable_near_heat | reagent_management |
| synth_flammable_near_heat_03 | mixed | wrong_risk_type | flammable_near_heat | reagent_management |
| synth_flammable_near_heat_04 | false_negative | missed_risk | flammable_near_heat | - |
| synth_food_or_drink_03 | false_negative | missed_risk | food_or_drink | - |
| synth_food_or_drink_04 | mixed | wrong_risk_type | food_or_drink | ppe_missing |
| synth_food_or_drink_05 | mixed | wrong_risk_type | food_or_drink | ppe_missing |
| synth_ppe_missing_03 | extra_type | extra_type | ppe_missing | ppe_missing,reagent_management |
| synth_reagent_management_04 | false_negative | abstain | reagent_management | - |
| synth_reagent_management_05 | extra_type | extra_type | reagent_management | reagent_management,spill_or_obstruction |

## 困难样本（v13）：4 / 43（9.3%）

根因分布：false_alarm ×2，extra_type ×1，missed_risk ×1

| 样本 | 类型 | 根因 | 真值 | 预测 |
|---|---|---|---|---|
| synth_confuse_07 | false_positive | false_alarm | normal | ppe_missing |
| synth_confuse_10 | false_positive | false_alarm | normal | spill_or_obstruction |
| synth_flammable_near_heat_02 | extra_type | extra_type | flammable_near_heat | flammable_near_heat,reagent_management |
| synth_food_or_drink_03 | false_negative | missed_risk | food_or_drink | - |

## 下一步动作

- 统计闸门通过（ΔMacroF1=+0.5697，McNemar p=0.007812），可晋升候选策略。
- 困难样本 false_alarm ×2：正常样本被判为风险（误报）
- 困难样本 extra_type ×1：主风险正确但多报了其它风险类型
- 困难样本 missed_risk ×1：未识别出任何风险（漏报）
