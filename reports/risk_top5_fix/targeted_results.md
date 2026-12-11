# Top5 失败原因修复：定向真实 API 验证

- 样本数：22；失败/缺失：0。
- Micro F1：0.5455；Macro F1：0.4667。
- TP/FP/FN：6/2/8。
- 正常样本误报率：0.2500；风险条件召回：0.4286。

| 样本 | 金标准 | positive | abstain | rejected | 结果 | 模型调用 | 感知冲突/补漏 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| synth_spill_or_obstruction_02 | spill_or_obstruction | — | — | — | FN | 3 | 障碍物专项预检查：独立必执行第二遍；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| synth_spill_or_obstruction_04 | spill_or_obstruction | — | — | — | FN | 3 | 障碍物专项预检查：独立必执行第二遍；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| synth_spill_or_obstruction_05 | spill_or_obstruction | — | — | — | FN | 3 | 障碍物专项预检查：独立必执行第二遍；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| synth_confuse_14 | normal | — | — | — | TN | 3 | 障碍物专项预检查：独立必执行第二遍；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| synth_flammable_near_heat_02 | flammable_near_heat | — | reagent_management | — | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：spill |
| synth_flammable_near_heat_03 | flammable_near_heat | — | — | — | FN | 3 | 障碍物专项预检查：独立必执行第二遍；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| synth_flammable_near_heat_04 | flammable_near_heat | — | reagent_management | — | FN | 5 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：reagent、flammable、spill；补漏后 confidence 重试失败，保留 uncertain：无法从模型返回中解析 JSON：
{
    "items": [
        {
            "name": "biosafety_cabinet",
            "category": "其他仪器",
            "confidence": 0.532,
            "location": "画面(50%,50%)",
            "evidence": "YO |
| synth_confuse_09 | normal | — | — | — | TN | 3 | 障碍物专项预检查：独立必执行第二遍；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| 7518749 | normal | — | — | — | TN | 3 | 障碍物专项预检查：独立必执行第二遍；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| synth_food_or_drink_03 | food_or_drink | food_or_drink | — | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_food_or_drink_04 | food_or_drink | food_or_drink | reagent_management | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_confuse_11 | normal | — | reagent_management | — | TN | 5 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：reagent、spill；补漏后缺失 confidence 定点重试 |
| 4031319 | normal | reagent_management | spill_or_obstruction | — | FP | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：spill |
| synth_ppe_missing_05 | ppe_missing | ppe_missing | — | — | TP | 3 | 首次结构化感知失败，已用紧凑预检查恢复 |
| synth_reagent_management_02 | reagent_management | reagent_management | — | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_reagent_management_04 | reagent_management | reagent_management | — | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_reagent_management_05 | reagent_management | — | reagent_management | — | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：reagent、spill |
| synth_ppe_missing_02 | ppe_missing | ppe_missing | — | — | TP | 3 | 首次结构化感知失败，已用紧凑预检查恢复 |
| synth_ppe_missing_03 | ppe_missing | — | — | — | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：reagent；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| synth_confuse_07 | normal | ppe_missing | — | — | FP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| 8531365 | normal | — | — | ppe_missing | TN | 3 | 障碍物专项预检查：独立必执行第二遍 |
| 9243751 | normal | — | — | — | TN | 3 | 障碍物专项预检查：独立必执行第二遍；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |

## 逐类指标

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| flammable_near_heat | 0.0000 | 0.0000 | 0.0000 | 0/0/3 |
| food_or_drink | 1.0000 | 1.0000 | 1.0000 | 2/0/0 |
| ppe_missing | 0.6667 | 0.6667 | 0.6667 | 2/1/1 |
| reagent_management | 0.6667 | 0.6667 | 0.6667 | 2/1/1 |
| spill_or_obstruction | 0.0000 | 0.0000 | 0.0000 | 0/0/3 |
