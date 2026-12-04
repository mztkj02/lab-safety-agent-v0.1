# 策略在 data/web_labels_test.csv 上的结果

策略：`{"k_map": {"flammable_near_heat": 2, "food_or_drink": 1, "ppe_missing": 1, "reagent_management": 2, "spill_or_obstruction": 1}, "min_conf": 0.0, "zoom_needs_vote": false, "macro_f1": 0.831, "false_positive_rate": 0.049, "miss_rate": 0.073, "tp": 15, "fp": 2, "fn": 3}`

| 指标 | 数值 |
| --- | --- |
| Macro F1 | 0.532 |
| 误报样本率 | 0.093 |
| 漏报率 | 0.14 |
| TP / FP / FN | 12 / 4 / 6 |

错判 10 个：
- synth_confuse_10：真值 normal → 预测 spill_or_obstruction
- 14829613：真值 normal → 预测 ppe_missing
- 8531365：真值 normal → 预测 ppe_missing
- 9243751：真值 normal → 预测 ppe_missing
- synth_flammable_near_heat_02：真值 flammable_near_heat → 预测 normal
- synth_flammable_near_heat_03：真值 flammable_near_heat → 预测 normal
- synth_flammable_near_heat_04：真值 flammable_near_heat → 预测 normal
- synth_reagent_management_02：真值 reagent_management → 预测 normal
- synth_reagent_management_04：真值 reagent_management → 预测 normal
- synth_reagent_management_05：真值 reagent_management → 预测 normal
