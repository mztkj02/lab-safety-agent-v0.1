# Top5 失败原因修复：guardrail_final 真实 API 验证

- 样本数：2；失败/缺失：0。
- Micro F1：1.0000；Macro F1：1.0000。
- TP/FP/FN：1/0/0。
- 正常样本误报率：0.0000；风险条件召回：1.0000。

| 样本 | 金标准 | positive | abstain | rejected | 结果 | 模型调用 | 感知冲突/补漏 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| synth_spill_or_obstruction_05 | spill_or_obstruction | spill_or_obstruction | spill_or_obstruction | — | TP | 3 | 障碍物专项预检查：独立必执行第二遍 |
| synth_confuse_14 | normal | — | reagent_management,spill_or_obstruction | — | TN | 5 | 障碍物专项预检查：独立必执行第二遍；结构化预检查补漏：flammable；补漏后缺失 confidence 定点重试 |

## 逐类指标

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| spill_or_obstruction | 1.0000 | 1.0000 | 1.0000 | 1/0/0 |
