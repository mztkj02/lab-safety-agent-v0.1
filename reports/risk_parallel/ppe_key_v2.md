# ppe_key — v2 口径

- 样本数：5；失败/缺失：0。
- 条件漏报率：0.8000；条件召回率：0.2000。
- 样本漏报率：0.8000；正常误报率：0.0000。
- TP/FP/FN：1/0/4；Macro F1：0.3333；Micro F1：0.3333。

| 样本 | 金标准 | positive | abstain | rejected | 结果 | 模型调用 | 感知冲突/补漏 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| 14829613 | ppe_missing | — | ppe_missing | spill_or_obstruction | FN | 5 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜；结构化预检查补漏：ppe |
| 4031319 | ppe_missing | — | ppe_missing,reagent_management | spill_or_obstruction | FN | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：reagent、flammable、spill |
| 7230876 | ppe_missing | — | — | spill_or_obstruction | FN | 7 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试 |
| 8531365 | ppe_missing | ppe_missing | — | spill_or_obstruction | TP | 4 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable |
| synth_ppe_missing_03 | ppe_missing | — | ppe_missing | spill_or_obstruction | FN | 5 | 障碍物专项预检查：独立必执行第二遍；PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜；结构化预检查补漏：ppe |

## 逐类指标

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| ppe_missing | 1.0000 | 0.2000 | 0.3333 | 1/0/4 |
