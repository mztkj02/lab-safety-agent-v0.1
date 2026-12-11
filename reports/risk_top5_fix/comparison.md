# Top5 定向 API comparison

| 样本 | 金标准 | 首次结果 | 首次 positive | 最终结果 | 最终 positive | 最终 abstain/rejected |
| --- | --- | --- | --- | --- | --- | --- |
| synth_spill_or_obstruction_02 | spill_or_obstruction | FN | — | TP | spill_or_obstruction | spill_or_obstruction/— |
| synth_spill_or_obstruction_04 | spill_or_obstruction | FN | — | TP | spill_or_obstruction | —/— |
| synth_spill_or_obstruction_05 | spill_or_obstruction | FN | — | FN | — | spill_or_obstruction/— |
| synth_confuse_14 | normal | TN | — | FP | reagent_management | spill_or_obstruction/— |
| synth_flammable_near_heat_02 | flammable_near_heat | FN | — | FN | — | reagent_management,spill_or_obstruction/spill_or_obstruction |
| synth_flammable_near_heat_03 | flammable_near_heat | FN | — | FN | — | spill_or_obstruction/— |
| synth_flammable_near_heat_04 | flammable_near_heat | FN | — | FN | — | —/spill_or_obstruction |
| synth_confuse_09 | normal | TN | — | TN | — | —/spill_or_obstruction |
| 7518749 | normal | TN | — | TN | — | —/— |
| synth_food_or_drink_03 | food_or_drink | TP | food_or_drink | TP | food_or_drink | spill_or_obstruction/— |
| synth_food_or_drink_04 | food_or_drink | TP | food_or_drink | TP | food_or_drink | —/spill_or_obstruction |
| synth_confuse_11 | normal | TN | — | TN | — | —/spill_or_obstruction |
| 4031319 | normal | FP | reagent_management | TN | — | reagent_management/— |
| synth_ppe_missing_05 | ppe_missing | TP | ppe_missing | TP | ppe_missing | reagent_management/— |
| synth_reagent_management_02 | reagent_management | TP | reagent_management | TP | reagent_management | reagent_management/spill_or_obstruction |
| synth_reagent_management_04 | reagent_management | TP | reagent_management | TP | reagent_management | —/spill_or_obstruction |
| synth_reagent_management_05 | reagent_management | FN | — | FN | — | —/spill_or_obstruction |
| synth_ppe_missing_02 | ppe_missing | TP | ppe_missing | TP | ppe_missing | —/ppe_missing |
| synth_ppe_missing_03 | ppe_missing | FN | — | FN | — | ppe_missing/spill_or_obstruction |
| synth_confuse_07 | normal | FP | ppe_missing | TN | — | ppe_missing/— |
| 8531365 | normal | TN | — | TN | — | —/ppe_missing,spill_or_obstruction |
| 9243751 | normal | TN | — | TN | — | ppe_missing/— |
