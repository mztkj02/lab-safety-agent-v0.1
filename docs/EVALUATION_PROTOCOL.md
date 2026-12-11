# 风险评测协议（样本级）

> 适用对象：`src/evaluate.py` 对静态图片/单帧报告的多标签风险评测。
> 本次口径修订日期：2026-12-11。

## 1. 评测层级：当前只有 sample-level

当前标注与报告没有 `track_id`、事件 ID 或跨帧关联信息，因此所有指标均为
**sample-level（样本级）**：一张图/一个报告是一个评测单元。

**event-level（事件级）** 需要先把连续帧或检测记录聚合为同一个事件，再定义事件匹配、
漏报与重复告警规则。没有 track ID 时不能把“样本漏报率”称为“事件漏报率”，也不能把
多帧重复识别当成多个独立事件。JSON 中因此固定输出：

```json
{
  "evaluation_level": "sample",
  "event_level_available": false,
  "event_level": null
}
```

## 2. 风险类型白名单

合法风险类型包括原五类视觉风险，以及传感器融合输出类型。

原五类与 `src/risk_rules.py` 的 `RISK_TYPES` 保持一致：

- `flammable_near_heat`
- `food_or_drink`
- `ppe_missing`
- `reagent_management`
- `spill_or_obstruction`

传感器融合类型与 `src/sensor_fusion.py` 的输出保持一致：

- `gas_exposure`
- `overheating`
- `temperature_rising`
- `sensor_high_alarm`
- `visual_inferred_risk`

这些传感器融合类型是合法预测，不会因为当前图片测试集没有对应标签而被记为
`invalid_prediction`。

`normal` 只表示金标准中的正常样本，不是风险预测类别。

预测中出现白名单外的类型（包括拼写错误、模型自创类别、`normal` Finding）时：

1. 归入独立的 `invalid_prediction` 错误桶，记录无效类型原文；
2. 不进入 `per_class`，不创建新类别，不参与 Macro/Micro F1 的类别计数；
3. 仍在样本级计一次误报，并报告 `invalid_prediction_count`、
   `invalid_prediction_samples`、`invalid_prediction_types`、`invalid_prediction_rate`。

金标准中出现白名单外类型时直接报错，避免静默丢弃或创造新类别。

合法预测但当前数据集没有对应金标准支持时，不创建 `per_class` 行，也不进入 Macro 平均；
它仍作为有效风险预测计入 Micro 的 FP 和样本级误报。这样既不会把传感器类型误判为无效输出，
也不会用无标签类别制造新的分类别指标。

## 3. 分析失败不再排除

报告的 `analysis_errors` 非空即判定为分析失败。失败样本仍占样本分母：

- 风险样本失败：每个金标准风险都计 FN，该样本计为漏报样本；
- 正常样本失败：计为失败，不冒充正确正常样本，也不计为误报；
- 所有失败样本同时计入 `failure_rate = failed_samples / sample_count`。

因此 `sample_count` 是全部标注样本数，`analyzed_samples` 才是成功分析样本数。
成本均值仍只汇总成功分析样本，失败成本保留在原始报告中，不混入成功样本成本均值。

## 4. 指标定义

设：

- `N`：全部标注样本数；
- `R`：至少有一个风险标签的样本数；
- `N_normal`：正常样本数；
- `A_normal`：成功分析的正常样本数；
- `TP/FP/FN`：白名单内风险类别的样本—风险对计数；多标签样本可贡献多个风险对。

| 指标 | 公式 | 说明 |
| --- | --- | --- |
| 样本级漏报率 `sample_miss_rate` | 至少有 1 个 FN 的风险样本数 / `R` | 分母只含风险样本，不含正常图；失败风险样本计入分子 |
| 条件风险召回率 `risk_conditional_recall` | `TP / (TP + FN)` | 条件在“存在风险”上；多标签按样本—风险对计数 |
| 条件风险漏报率 `risk_conditional_miss_rate` | `FN / (TP + FN)` | 与条件召回率互补，即 `1 - recall` |
| 正常样本误报率 `false_positive_rate_on_normal` | 有任意有效误报或无效预测的正常样本数 / `N_normal` | 失败正常样本占分母但不算误报；同时另报仅成功正常样本口径 |
| 成功正常样本误报率 `false_positive_rate_on_analyzed_normal` | 同上分子 / `A_normal` | 用于观察剔除分析失败后的条件误报率 |
| Macro P/R/F1 | 有金标准支持的白名单类别的 per-class 指标算术平均 | 合法但无标签的预测不进入平均 |
| Micro P/R/F1 | 先汇总所有合法预测的 TP/FP/FN，再计算 | 无标签合法预测计 FP；无效预测单列，不伪装成合法风险类别 |
| 分析失败率 `failure_rate` | 失败样本数 / `N` | 与漏报率同时报告 |
| 无效预测率 `invalid_prediction_rate` | 含无效预测的样本数 / `N` | 防止模型靠自创类别绕过评测 |

旧字段 `miss_rate` 保留为 `sample_miss_rate` 的别名，但分母已从“全部成功分析样本”改为
“风险样本数”。旧字段 `false_positive_rate` 与 `false_positive_rate_on_normal` 同义。

## 5. Bootstrap 置信区间

Macro F1 保留样本级有放回 bootstrap 95% 区间：

- 默认 500 次，固定种子 `20261129`；
- 重采样包含失败样本，风险失败按 FN 计，与点估计完全同口径；
- 重采样前固定有金标准支持的白名单类别集合，避免合法但无标签的预测制造 per-class 指标，
  也避免某个类别在某次重采样中消失后改变 Macro 分母；
- 无效预测不进入类别集合。

测试集每类只有 3~5 个正样本，区间较宽。只有一组结果时不能据此声称组间差异显著；
多组比较时，区间重叠不要解释为“谁更好”。

## 6. 离线重算方法与旧口径对比

重算数据：`data/web_labels_test.csv` + `reports/final_risk_eval_final/multi/`，共 43 份报告。
本批报告没有传感器融合类型，因此下列数值不因白名单扩展而改变。
本次没有覆盖原 `reports/final_risk_eval_final/comparison.json`。

```bash
python src/evaluate.py \
  --labels data/web_labels_test.csv \
  --reports reports/final_risk_eval_final/multi \
  --names "多 Agent + 工具调用" \
  --out-json D:/XHHinfo/tmp/final_risk_eval_corrected.json \
  --out-md D:/XHHinfo/tmp/final_risk_eval_corrected.md
```

| 指标 | 旧口径 | 新口径 | 变化 |
| --- | ---: | ---: | --- |
| 样本数 | 40（失败被排除） | 43 | +3 |
| 分析失败 | 3（6.98%） | 3（6.98%） | 失败率数值不变，但失败已进入漏报 |
| TP / FP / FN | 6 / 7 / 10 | 6 / 7 / 12 | 2 个失败 PPE 风险改为 FN |
| Macro Precision | 0.3467 | 0.3467 | 不变 |
| Macro Recall | 0.3667 | 0.3133 | -0.0534 |
| Macro F1 | 0.3476 | 0.3276 | -0.0200 |
| Micro F1 | 0.4138 | 0.3871 | -0.0267 |
| 样本级漏报率 | 0.2500（10/40，分母含正常图） | 0.6667（12/18 风险样本） | 口径与数值均更正 |
| 条件风险漏报率 | 未报告 | 0.6667（12/18） | 新增 |
| 条件风险召回率 | 未报告 | 0.3333（6/18） | 新增 |
| 正常样本误报率 | 0.2083（5/24 成功正常样本） | 0.2000（5/25 全部正常样本） | 另报成功正常样本口径 0.2083 |
| 无效预测样本 | 未单列 | 0 | 本批报告未出现未知类型 |
| Macro F1 95% CI | 0.1238~0.4933 | 0.1016~0.4691 | 区间仍很宽 |

新口径分类别结果：

| 风险类型 | Support | TP | FP | FN | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| flammable_near_heat | 3 | 0 | 0 | 3 | 0.0000 | 0.0000 |
| food_or_drink | 3 | 2 | 1 | 1 | 0.6667 | 0.6667 |
| ppe_missing | 5 | 2 | 3 | 3 | 0.4000 | 0.4000 |
| reagent_management | 3 | 0 | 2 | 3 | 0.0000 | 0.0000 |
| spill_or_obstruction | 4 | 2 | 1 | 2 | 0.5000 | 0.5714 |

## 7. 对当前结论的影响

1. **不能继续表述为“漏报率 25%”。** 旧分母混入正常图且排除了失败样本；按风险样本分母重算，
   样本级漏报率为 **66.7%**，条件风险漏报率也是 **66.7%**。
2. **整体识别弱于旧报告所示。** Macro F1 从 0.3476 降至 0.3276，Micro F1 从 0.4138 降至
   0.3871；正常样本误报率仍约 20%，不能视为低误报系统。
3. **PPE 是主要受损项。** 两个失败 PPE 样本现在计 FN，PPE Support 从 3 变为 5，
   Recall 从 0.6667 降至 0.4000，F1 从 0.5000 降至 0.4000。
4. **本批没有未知类型污染，但防护已补齐。** 之后模型再输出拼错/自创类型，只会进入
   `invalid_prediction` 错误桶，不能靠新类别抬高或稀释 Macro F1。
5. **仍不能做事件级结论。** 当前没有 track ID，以上都是样本级结果；连续视频的事件级漏报、
   重复告警和事件存活时间指标尚未评测。

## 8. 回归测试

- `tests/test_evaluate.py`：覆盖未知类型归桶、传感器融合类型有效性、无标签合法预测不制造
  per-class、条件漏报率、失败样本分母、bootstrap 同口径、样本级/事件级边界。
- `tests/test_evaluate_paths.py`：更新旧断言，验证失败样本计 FN、正常样本误报率分母。

全量验证：`python -m pytest -q`，**467 passed**（2026-12-11）。
