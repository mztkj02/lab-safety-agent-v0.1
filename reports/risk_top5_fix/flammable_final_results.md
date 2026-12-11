# Top5 失败原因修复：flammable_final 真实 API 验证

- 样本数：3；失败/缺失：0。
- Micro F1：0.0000；Macro F1：0.0000。
- TP/FP/FN：0/0/3。
- 正常样本误报率：0.0000；风险条件召回：0.0000。

| 样本 | 金标准 | positive | abstain | rejected | 结果 | 模型调用 | 感知冲突/补漏 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| synth_flammable_near_heat_02 | flammable_near_heat | — | — | spill_or_obstruction | FN | 5 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项补漏；结构化预检查补漏：ppe、reagent、spill |
| synth_flammable_near_heat_03 | flammable_near_heat | — | spill_or_obstruction | spill_or_obstruction | FN | 5 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项补漏；结构化预检查补漏：ppe |
| synth_flammable_near_heat_04 | flammable_near_heat | — | — | flammable_near_heat,spill_or_obstruction | FN | 5 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项补漏；结构化预检查补漏：ppe、reagent、spill |

## 逐类指标

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| flammable_near_heat | 0.0000 | 0.0000 | 0.0000 | 0/0/3 |
