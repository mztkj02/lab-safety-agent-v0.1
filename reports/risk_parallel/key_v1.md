# key — v1 口径

- 样本数：4；失败/缺失：0。
- 条件漏报率：0.7500；条件召回率：0.2500。
- 样本漏报率：0.7500；正常误报率：0.0000。
- TP/FP/FN：1/1/3；Macro F1：0.2500；Micro F1：0.3333。

| 样本 | 金标准 | positive | abstain | rejected | 结果 | 模型调用 | 感知冲突/补漏 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| synth_flammable_near_heat_02 | flammable_near_heat | flammable_near_heat | flammable_near_heat,reagent_management | spill_or_obstruction | TP | 6 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；结构化预检查补漏：ppe、spill；补漏后缺失 confidence 定点重试 |
| synth_flammable_near_heat_03 | flammable_near_heat | — | spill_or_obstruction | — | FN | 8 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；结构化预检查补漏：ppe、flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_flammable_near_heat_04 | flammable_near_heat | — | reagent_management | spill_or_obstruction | FN | 6 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；结构化预检查补漏：ppe、flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_ppe_missing_03 | ppe_missing | spill_or_obstruction | — | spill_or_obstruction | FN_FP | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable |

## 逐类指标

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| flammable_near_heat | 1.0000 | 0.3333 | 0.5000 | 1/0/2 |
| ppe_missing | 0.0000 | 0.0000 | 0.0000 | 0/0/1 |
