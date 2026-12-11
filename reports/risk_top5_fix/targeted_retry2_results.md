# Top5 失败原因修复：targeted_retry2 真实 API 验证

- 样本数：14；失败/缺失：0。
- Micro F1：0.4348；Macro F1：0.3917。
- TP/FP/FN：5/7/6。
- 正常样本误报率：0.6667；风险条件召回：0.4545。

| 样本 | 金标准 | positive | abstain | rejected | 结果 | 模型调用 | 感知冲突/补漏 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| synth_spill_or_obstruction_02 | spill_or_obstruction | spill_or_obstruction | — | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_spill_or_obstruction_04 | spill_or_obstruction | spill_or_obstruction | — | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_spill_or_obstruction_05 | spill_or_obstruction | spill_or_obstruction | — | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_flammable_near_heat_02 | flammable_near_heat | — | flammable_near_heat,reagent_management | spill_or_obstruction | FN | 5 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：ppe、flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_flammable_near_heat_03 | flammable_near_heat | spill_or_obstruction | — | — | FN_FP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_flammable_near_heat_04 | flammable_near_heat | spill_or_obstruction | — | — | FN_FP | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：ppe、reagent、flammable |
| synth_ppe_missing_03 | ppe_missing | — | — | spill_or_obstruction | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable |
| synth_confuse_07 | normal | — | ppe_missing | spill_or_obstruction | TN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable、spill |
| synth_reagent_management_05 | reagent_management | spill_or_obstruction | reagent_management | — | FN_FP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| 4031319 | normal | reagent_management | — | spill_or_obstruction | FP | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable、spill |
| synth_reagent_management_02 | reagent_management | — | — | spill_or_obstruction | FN | 3 | 首次结构化感知失败，已用紧凑预检查恢复 |
| synth_reagent_management_04 | reagent_management | reagent_management,spill_or_obstruction | — | — | TP_FP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_ppe_missing_05 | ppe_missing | ppe_missing,spill_or_obstruction | reagent_management | — | TP_FP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_confuse_11 | normal | spill_or_obstruction | — | — | FP | 3 | 障碍物专项预检查：独立必执行第二遍 |

## 逐类指标

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| flammable_near_heat | 0.0000 | 0.0000 | 0.0000 | 0/0/3 |
| ppe_missing | 1.0000 | 0.5000 | 0.6667 | 1/0/1 |
| reagent_management | 0.5000 | 0.3333 | 0.4000 | 1/1/2 |
| spill_or_obstruction | 0.3333 | 1.0000 | 0.5000 | 3/6/0 |
