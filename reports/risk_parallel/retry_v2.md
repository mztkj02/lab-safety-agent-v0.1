# retry — v2 口径

- 样本数：16；失败/缺失：0。
- 条件漏报率：0.5714；条件召回率：0.4286。
- 样本漏报率：0.5714；正常误报率：0.0000。
- TP/FP/FN：6/3/8；Macro F1：0.4933；Micro F1：0.5217。

| 样本 | 金标准 | positive | abstain | rejected | 结果 | 模型调用 | 感知冲突/补漏 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| synth_flammable_near_heat_02 | flammable_near_heat | flammable_near_heat | flammable_near_heat,reagent_management,spill_or_obstruction | spill_or_obstruction | TP | 6 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；结构化预检查补漏：ppe、flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_flammable_near_heat_03 | flammable_near_heat | — | flammable_near_heat,spill_or_obstruction | — | FN | 6 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；结构化预检查补漏：ppe、flammable；补漏后缺失 confidence 定点重试 |
| synth_flammable_near_heat_04 | flammable_near_heat | reagent_management | reagent_management | spill_or_obstruction | FN_FP | 6 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；结构化预检查补漏：ppe、reagent、flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_ppe_missing_03 | ppe_missing | — | — | spill_or_obstruction | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable |
| 14829613 | ppe_missing | — | ppe_missing | spill_or_obstruction | FN | 5 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜；结构化预检查补漏：ppe |
| 4031319 | ppe_missing | reagent_management | reagent_management,spill_or_obstruction | — | FN_FP | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：reagent、flammable、spill |
| 7230876 | ppe_missing | ppe_missing | reagent_management,spill_or_obstruction | — | TP | 6 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试 |
| 8531365 | ppe_missing | ppe_missing | — | spill_or_obstruction | TP | 5 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试 |
| synth_spill_or_obstruction_02 | spill_or_obstruction | — | spill_or_obstruction | — | FN | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_spill_or_obstruction_04 | spill_or_obstruction | spill_or_obstruction | — | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_spill_or_obstruction_05 | spill_or_obstruction | spill_or_obstruction | — | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_confuse_14 | normal | — | reagent_management,spill_or_obstruction | — | TN | 5 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试 |
| 18471527 | normal | — | spill_or_obstruction | spill_or_obstruction | TN | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_food_or_drink_03 | food_or_drink | food_or_drink | spill_or_obstruction | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_food_or_drink_05 | food_or_drink | ppe_missing | flammable_near_heat,reagent_management | spill_or_obstruction | FN_FP | 6 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；结构化预检查补漏：flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_reagent_management_05 | reagent_management | — | reagent_management | spill_or_obstruction | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：ppe、reagent、flammable、spill |

## 逐类指标

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| flammable_near_heat | 1.0000 | 0.3333 | 0.5000 | 1/0/2 |
| food_or_drink | 1.0000 | 0.5000 | 0.6667 | 1/0/1 |
| ppe_missing | 0.6667 | 0.4000 | 0.5000 | 2/1/3 |
| reagent_management | 0.0000 | 0.0000 | 0.0000 | 0/2/1 |
| spill_or_obstruction | 1.0000 | 0.6667 | 0.8000 | 2/0/1 |
