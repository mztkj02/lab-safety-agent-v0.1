# Top5 失败原因修复：targeted_final 真实 API 验证

- 样本数：22；失败/缺失：0。
- Micro F1：0.6957；Macro F1：0.6533。
- TP/FP/FN：8/1/6。
- 正常样本误报率：0.1250；风险条件召回：0.5714。

| 样本 | 金标准 | positive | abstain | rejected | 结果 | 模型调用 | 感知冲突/补漏 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| synth_spill_or_obstruction_02 | spill_or_obstruction | spill_or_obstruction | spill_or_obstruction | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_spill_or_obstruction_04 | spill_or_obstruction | spill_or_obstruction | — | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_spill_or_obstruction_05 | spill_or_obstruction | — | spill_or_obstruction | — | FN | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_confuse_14 | normal | reagent_management | spill_or_obstruction | — | FP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_flammable_near_heat_02 | flammable_near_heat | — | reagent_management,spill_or_obstruction | spill_or_obstruction | FN | 5 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：ppe、flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_flammable_near_heat_03 | flammable_near_heat | — | spill_or_obstruction | — | FN | 5 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：ppe、flammable；补漏后缺失 confidence 定点重试 |
| synth_flammable_near_heat_04 | flammable_near_heat | — | — | spill_or_obstruction | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：ppe、reagent、flammable、spill |
| synth_confuse_09 | normal | — | — | spill_or_obstruction | TN | 3 | 障碍物专项预检查：独立必执行第二遍 |
| 7518749 | normal | — | — | — | TN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| synth_food_or_drink_03 | food_or_drink | food_or_drink | spill_or_obstruction | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_food_or_drink_04 | food_or_drink | food_or_drink | — | spill_or_obstruction | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_confuse_11 | normal | — | — | spill_or_obstruction | TN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：reagent、flammable |
| 4031319 | normal | — | reagent_management | — | TN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：reagent、flammable、spill |
| synth_ppe_missing_05 | ppe_missing | ppe_missing | reagent_management | — | TP | 3 | 首次结构化感知失败，已用紧凑预检查恢复 |
| synth_reagent_management_02 | reagent_management | reagent_management | reagent_management | spill_or_obstruction | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_reagent_management_04 | reagent_management | reagent_management | — | spill_or_obstruction | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_reagent_management_05 | reagent_management | — | — | spill_or_obstruction | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：reagent、flammable |
| synth_ppe_missing_02 | ppe_missing | ppe_missing | — | ppe_missing | TP | 3 | 首次结构化感知失败，已用紧凑预检查恢复 |
| synth_ppe_missing_03 | ppe_missing | — | ppe_missing | spill_or_obstruction | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：ppe |
| synth_confuse_07 | normal | — | ppe_missing | — | TN | 5 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable、spill；补漏后缺失 confidence 定点重试 |
| 8531365 | normal | — | — | ppe_missing,spill_or_obstruction | TN | 6 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试 |
| 9243751 | normal | — | ppe_missing | — | TN | 5 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试 |

## 逐类指标

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| flammable_near_heat | 0.0000 | 0.0000 | 0.0000 | 0/0/3 |
| food_or_drink | 1.0000 | 1.0000 | 1.0000 | 2/0/0 |
| ppe_missing | 1.0000 | 0.6667 | 0.8000 | 2/0/1 |
| reagent_management | 0.6667 | 0.6667 | 0.6667 | 2/1/1 |
| spill_or_obstruction | 1.0000 | 0.6667 | 0.8000 | 2/0/1 |
