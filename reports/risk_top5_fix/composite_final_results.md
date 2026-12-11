# Top5 最终定向证据（22样本主跑 + 最终门控复测）

> 这不是单次43张全量评测；spill_05、confuse_14、reagent_05 采用最终代码下的单独真实API复测结果，其余采用22样本主跑结果。

- Micro F1：0.8333；Macro F1：0.7600。
- TP/FP/FN：10/0/4。
- 正常样本误报率：0.0000；风险条件召回：0.7143。

| 样本 | 金标准 | positive | abstain | rejected | 结果 |
| --- | --- | --- | --- | --- | --- |
| synth_spill_or_obstruction_02 | spill_or_obstruction | spill_or_obstruction | spill_or_obstruction | — | TP |
| synth_spill_or_obstruction_04 | spill_or_obstruction | spill_or_obstruction | — | — | TP |
| synth_spill_or_obstruction_05 | spill_or_obstruction | spill_or_obstruction | spill_or_obstruction | — | TP |
| synth_confuse_14 | normal | — | reagent_management,spill_or_obstruction | — | TN |
| synth_flammable_near_heat_02 | flammable_near_heat | — | reagent_management,spill_or_obstruction | spill_or_obstruction | FN |
| synth_flammable_near_heat_03 | flammable_near_heat | — | spill_or_obstruction | — | FN |
| synth_flammable_near_heat_04 | flammable_near_heat | — | — | spill_or_obstruction | FN |
| synth_confuse_09 | normal | — | — | spill_or_obstruction | TN |
| 7518749 | normal | — | — | — | TN |
| synth_food_or_drink_03 | food_or_drink | food_or_drink | spill_or_obstruction | — | TP |
| synth_food_or_drink_04 | food_or_drink | food_or_drink | — | spill_or_obstruction | TP |
| synth_confuse_11 | normal | — | — | spill_or_obstruction | TN |
| 4031319 | normal | — | reagent_management | — | TN |
| synth_ppe_missing_05 | ppe_missing | ppe_missing | reagent_management | — | TP |
| synth_reagent_management_02 | reagent_management | reagent_management | reagent_management | spill_or_obstruction | TP |
| synth_reagent_management_04 | reagent_management | reagent_management | — | spill_or_obstruction | TP |
| synth_reagent_management_05 | reagent_management | reagent_management | — | spill_or_obstruction | TP |
| synth_ppe_missing_02 | ppe_missing | ppe_missing | — | ppe_missing | TP |
| synth_ppe_missing_03 | ppe_missing | — | ppe_missing | spill_or_obstruction | FN |
| synth_confuse_07 | normal | — | ppe_missing | — | TN |
| 8531365 | normal | — | — | ppe_missing,spill_or_obstruction | TN |
| 9243751 | normal | — | ppe_missing | — | TN |
