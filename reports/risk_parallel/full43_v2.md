# full43 — v2 口径

- 样本数：43；失败/缺失：0。
- 条件漏报率：0.4091；条件召回率：0.5909。
- 样本漏报率：0.4091；正常误报率：0.0952。
- TP/FP/FN：13/4/9；Macro F1：0.6683；Micro F1：0.6667。

| 样本 | 金标准 | positive | abstain | rejected | 结果 | 模型调用 | 感知冲突/补漏 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| synth_confuse_04 | normal | — | — | spill_or_obstruction | TN | 3 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people |
| synth_confuse_07 | normal | ppe_missing | — | — | FP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_confuse_08 | normal | — | — | spill_or_obstruction | TN | 4 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：ppe、flammable、spill |
| synth_confuse_09 | normal | — | — | spill_or_obstruction | TN | 3 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people |
| synth_confuse_10 | normal | spill_or_obstruction | — | spill_or_obstruction | FP | 3 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people |
| synth_confuse_11 | normal | — | — | spill_or_obstruction | TN | 4 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：reagent、flammable |
| synth_confuse_12 | normal | — | — | — | TN | 3 | 首次结构化感知失败，已用紧凑预检查恢复；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| synth_confuse_14 | normal | — | spill_or_obstruction | — | TN | 3 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people |
| 10419527 | normal | — | — | spill_or_obstruction | TN | 4 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：flammable |
| 12703057 | normal | — | — | spill_or_obstruction | TN | 4 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：ppe、spill |
| 14829613 | ppe_missing | — | ppe_missing | spill_or_obstruction | FN | 5 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜；结构化预检查补漏：ppe、flammable |
| 18471527 | normal | — | — | spill_or_obstruction | TN | 3 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people |
| 4031319 | ppe_missing | reagent_management | ppe_missing | spill_or_obstruction | FN_FP | 6 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核：2 人，未见明确未佩戴护目镜；结构化预检查补漏：ppe、reagent、flammable、spill |
| 4031524 | normal | — | — | — | TN | 3 | 障碍物专项预检查：独立必执行第二遍；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| 6285355 | normal | — | ppe_missing | spill_or_obstruction | TN | 4 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：ppe、flammable |
| 6627687 | normal | — | ppe_missing | spill_or_obstruction | TN | 4 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：ppe、flammable |
| 7230876 | ppe_missing | — | reagent_management,spill_or_obstruction | — | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：reagent、flammable |
| 7518749 | normal | — | — | — | TN | 5 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| 8442029 | normal | — | — | spill_or_obstruction | TN | 5 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试 |
| 8531365 | ppe_missing | ppe_missing | — | spill_or_obstruction | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| 8533087 | normal | — | — | spill_or_obstruction | TN | 4 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：ppe、reagent、flammable、spill |
| 8851081 | normal | — | — | — | TN | 3 | 首次结构化感知失败，已用紧凑预检查恢复；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| 8851786 | ppe_missing | ppe_missing | ppe_missing,spill_or_obstruction | spill_or_obstruction | TP | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable、spill |
| 9243372 | normal | — | — | — | TN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable、spill；规则引擎未产生候选（可能画面正常，也可能结构化事实不足） |
| 9243559 | normal | — | — | spill_or_obstruction | TN | 5 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试 |
| 9243751 | normal | — | ppe_missing | — | TN | 6 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试 |
| synth_flammable_near_heat_02 | flammable_near_heat | — | flammable_near_heat,reagent_management,spill_or_obstruction | spill_or_obstruction | FN | 6 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：ppe、flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_flammable_near_heat_03 | flammable_near_heat | — | spill_or_obstruction | — | FN | 8 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：ppe、flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_flammable_near_heat_04 | flammable_near_heat | flammable_near_heat | — | flammable_near_heat,spill_or_obstruction | TP | 6 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：ppe、reagent、flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_food_or_drink_03 | food_or_drink | food_or_drink | spill_or_obstruction | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people |
| synth_food_or_drink_04 | food_or_drink | food_or_drink | — | spill_or_obstruction | TP | 4 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜 |
| synth_food_or_drink_05 | food_or_drink | ppe_missing | flammable_near_heat,reagent_management | spill_or_obstruction | FN_FP | 7 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；结构化预检查补漏：flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_ppe_missing_02 | ppe_missing | ppe_missing | — | spill_or_obstruction | TP | 7 | 障碍物专项预检查：独立必执行第二遍；易燃近热专项预检：热源、独立可燃物与关系补漏；结构化预检查补漏：flammable、spill；补漏后缺失 confidence 定点重试 |
| synth_ppe_missing_03 | ppe_missing | — | — | spill_or_obstruction | FN | 5 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜；结构化预检查补漏：flammable |
| synth_ppe_missing_05 | ppe_missing | ppe_missing | reagent_management | spill_or_obstruction | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_ppe_missing_06 | ppe_missing | ppe_missing | reagent_management | spill_or_obstruction | TP | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable、spill |
| synth_reagent_management_02 | reagent_management | — | — | spill_or_obstruction | FN | 3 | 首次结构化感知失败，已用紧凑预检查恢复 |
| synth_reagent_management_04 | reagent_management | reagent_management | — | spill_or_obstruction | TP | 3 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people |
| synth_reagent_management_05 | reagent_management | reagent_management | — | spill_or_obstruction | TP | 4 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people；结构化预检查补漏：ppe、reagent、flammable、spill |
| synth_spill_or_obstruction_01 | spill_or_obstruction | spill_or_obstruction | — | spill_or_obstruction | TP | 3 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people |
| synth_spill_or_obstruction_02 | spill_or_obstruction | — | spill_or_obstruction | — | FN | 4 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜 |
| synth_spill_or_obstruction_04 | spill_or_obstruction | spill_or_obstruction | — | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people |
| synth_spill_or_obstruction_05 | spill_or_obstruction | spill_or_obstruction | spill_or_obstruction | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核不可用：no_people |

## 逐类指标

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| flammable_near_heat | 1.0000 | 0.3333 | 0.5000 | 1/0/2 |
| food_or_drink | 1.0000 | 0.6667 | 0.8000 | 2/0/1 |
| ppe_missing | 0.7143 | 0.5556 | 0.6250 | 5/2/4 |
| reagent_management | 0.6667 | 0.6667 | 0.6667 | 2/1/1 |
| spill_or_obstruction | 0.7500 | 0.7500 | 0.7500 | 3/1/1 |
