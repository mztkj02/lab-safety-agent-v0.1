# Top5 失败原因修复报告

## 1. 结论

- 已完成 5 类修复，未修改 `pipeline/UI/evaluate`。
- 定向单元/集成测试：**180 passed**；最终全量 pytest：**638 passed**。
- 22 个失败/护栏样本全部真实 API 跑通，0 个分析失败或缺失。
- 最终定向证据表（22 样本主跑 + 3 个最终门控样本单独复测）达到 **TP/FP/FN = 10/0/4**，Macro F1 **0.7600**，Micro F1 **0.8333**，8 个 normal 护栏 **0 FP**。
- 仍未解决：`flammable_near_heat` 3/3 漏报、`synth_ppe_missing_03` 1/3 漏报。规则没有把缺失事实强行升级为 confirmed。
- **值得做一次全量 43 张复测**，且建议预算允许时跑 2 次；本次定向结果来自多次真实 API 运行，不能替代单次全量指标。

> 最终定向数字是复合证据表，不是单次 43 张全量评测：`spill_05`、`confuse_14`、`reagent_05` 使用最终代码下的单独真实 API 复测，其余使用 22 样本主跑结果。机器可读结果见 [composite_final_results.json](<composite_final_results.json>)。

## 2. 修改范围

### 源码

- [src/agents.py](<../../src/agents.py#L133>)：PPE schema 归一化、障碍物独立第二遍、JSON/confidence 定点重试、补漏调度与 uncertain 保留。
- [src/risk_rules.py](<../../src/risk_rules.py#L315>)：食品别名/kind、flammable 危害类别、试剂冲突/GHS/证据门控、PPE 任务上下文、障碍物交叉印证。
- [src/lab_items.py](<../../src/lab_items.py#L55>)：VLM JSON 重试、登记表身份与容器证据关联、禁止把火焰确认为乙醇。

### 测试

- [tests/test_risk_rules.py](<../../tests/test_risk_rules.py>)
- [tests/test_risk_rules_integration.py](<../../tests/test_risk_rules_integration.py>)
- [tests/test_lab_items.py](<../../tests/test_lab_items.py>)
- [tests/test_speed_pipeline.py](<../../tests/test_speed_pipeline.py>)：经主会话授权，把实验室场景旧“2 次 VLM”断言更新为“3 次 VLM（物品识别 + 合并感知 + 障碍物专项第二遍）”。

## 3. 五项修复

### 3.1 障碍物独立必执行第二遍

- 实验室场景无论是否已有高风险 confirmed，都额外执行一次最小化障碍物专项预检，不再依赖词面 trigger。
- 专项提示词要求逐项检查纸箱、篮子、推车、凳子、椅子、电线、插排、仪器箱；明确不阻塞也要输出 `obstructs=false`，禁止直接空数组。
- 规则只接受上述通道阻塞候选，并要求与首轮场景/物品清单交叉印证；瓶子、实验台、纸巾卷等不会仅凭 `obstructs=true` 形成 positive。
- 专项补漏为空但场景同时出现通道与阻塞物线索时，保留 `uncertain` 候选，不静默归零。
- 位置：[_inspect_obstruction](<../../src/agents.py#L632>)、[_retain_obstruction_uncertainty](<../../src/agents.py#L696>)、[_spill_rule](<../../src/risk_rules.py#L1554>)。

### 3.2 flammable 事实链

- `lab_inventory` JSON 解析失败自动定点重试一次；合并感知/补漏 JSON 截断也会重试。
- 缺失/非法 `confidence` 只做一次定点索取；模型仍不给合法数值时保持 `0.0/uncertain`，不补默认高置信。
- `易燃液体/可燃物/flammable liquid/combustible material` 等前缀归一化到 `flammable/combustible`。
- 明确火焰证据不再被当作乙醇容器；VLM 自报名 + 登记表命中还必须有容器或可读标签证据。
- generic heat id 与具体 fuel id 的关系解析保留；纸张/文件/抹布/塑料等 structured combustible 可进入证据链。
- 关键 flammable 补漏不会被无关的 reagent confirmed 短路。
- 位置：[_repair_confidence](<../../src/agents.py#L661>)、[_vlm_items](<../../src/lab_items.py#L538>)、[_direct_identity/_identity_map](<../../src/risk_rules.py#L636>)。

### 3.3 食品饮料别名与 kind 归一化

- 增加不锈钢杯子、饮料杯、奶茶杯、珍珠奶茶杯、随行杯等别名。
- `食品/食物/饮料/饮品/奶茶/咖啡` 等 kind 归一化为 `food/drink`；名称命中食品别名时同步设置 `is_food/is_drink`。
- 保留 `non_consumable` 与非实验区排除。
- 位置：[_food_kind](<../../src/risk_rules.py#L315>)。

### 3.4 试剂标签冲突合并与证据门控

- 同一 `item_id` 的 `present/readable` 与 `missing/detached/illegible` 不再 last-wins，合并为 `conflict/uncertain`。
- GHS 标记按空间关系关联到容器；容器自身 evidence 中的 GHS/菱形/感叹号也作为反证。
- `illegible` 必须有可见标签/字迹证据；`missing/detached` 要求标签区域可见或已完成二次试剂复核。
- `missing/detached` 组合状态归一化；塑料/玻璃材质证据可用于标记试剂容器。
- 仅放地面、未侵入通道的试剂放置降为 uncertain，避免靠墙塑料桶误报。
- 与 flammable 候选并存时，label-only reagent confirmed 合并降级为 uncertain，不额外制造单标签 FP。
- 位置：[_link_spatial_ghs](<../../src/risk_rules.py#L509>)、[_link_reagent_checks](<../../src/risk_rules.py#L541>)、[_reagent_rule](<../../src/risk_rules.py#L1344>)。

### 3.5 PPE schema 与任务上下文

- 完整包含 `visible/face_visible/hands_visible/body_visible/goggles/gloves/coat` 的行，即使漏写或写错 `check_type/source`，也归一化为 `ppe_precheck`；不完整的自由文本仍不可确认。
- 新增 `task_type/chemical_handling` 提示与证据链。
- 明确记录、显微镜观察、讨论等非化学任务 rejected；任务上下文未知 uncertain。
- 模型仅写 `task_type=chemical_handling` 但没有明确布尔值或操作证据时，不直接 confirmed，避免 `confuse_07` 误报。
- 位置：[_structured_ppe_row](<../../src/agents.py#L133>)、[_ppe_task_context](<../../src/risk_rules.py#L1252>)。

## 4. 逐样本真实 API 结果

模型：`glm-4v-flash`，项目真实 API 配置，temperature=0。22 个样本主跑 0 失败；最终门控样本单独复测 0 失败。

| 样本 | 原集成结果 | 最终定向结果 | 说明 |
| --- | --- | --- | --- |
| synth_spill_or_obstruction_02 | FN | **TP** | 独立第二遍 + 纸箱交叉印证 |
| synth_spill_or_obstruction_04 | FN | **TP** | 电线/椅子专项第二遍命中 |
| synth_spill_or_obstruction_05 | FN | **TP** | 最终门控复测通过 |
| synth_confuse_14 | TN | **TN** | 最终门控复测：reagent/spill 均未 positive |
| synth_flammable_near_heat_02 | FN_FP | FN | 仍缺可信燃料身份/关系，reagent FP 已消除 |
| synth_flammable_near_heat_03 | FN | FN | 仍缺 plastic fuel 与热源可信关系 |
| synth_flammable_near_heat_04 | FN_FP_ABSTAIN | FN | 火焰不再被确认为乙醇；仍缺独立燃料关系 |
| synth_confuse_09 | TN | **TN** | 断电热源护栏保持 |
| 7518749 | TN | **TN** | 未点燃酒精灯护栏保持 |
| synth_food_or_drink_03 | FN | **TP** | 不锈钢杯子别名/kind 命中 |
| synth_food_or_drink_04 | FN_FP | **TP** | 饮料杯命中，reagent FP 消除 |
| synth_confuse_11 | FP | **TN** | 标签冲突/GHS 证据门控 |
| 4031319 | FP | **TN** | illegible 无可见标签字迹证据，降 uncertain |
| synth_ppe_missing_05 | TP_FP | **TP** | PPE 保留，reagent 不再额外 positive |
| synth_reagent_management_02 | TP | **TP** | 正样本保留 |
| synth_reagent_management_04 | TP | **TP** | 正样本保留 |
| synth_reagent_management_05 | TP | **TP** | 最终正样本复测通过 |
| synth_ppe_missing_02 | FN_ABSTAIN | **TP** | 完整 PPE schema 归一化 |
| synth_ppe_missing_03 | FN | FN | 模型输出人物但 face/body 不可见、PPE=null，规则保持 uncertain |
| synth_confuse_07 | FP | **TN** | 无明确化学操作证据，PPE 降 uncertain |
| 8531365 | FP | **TN** | data_recording 任务 rejected |
| 9243751 | FP | **TN** | microscope_observation 任务 rejected |

### 4.1 最终定向指标（复合证据表）

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| flammable_near_heat | 0.0000 | 0.0000 | 0.0000 | 0/0/3 |
| food_or_drink | 1.0000 | 1.0000 | 1.0000 | 2/0/0 |
| ppe_missing | 1.0000 | 0.6667 | 0.8000 | 2/0/1 |
| reagent_management | 1.0000 | 1.0000 | 1.0000 | 3/0/0 |
| spill_or_obstruction | 1.0000 | 1.0000 | 1.0000 | 3/0/0 |
| **Macro** | **0.8000** | **0.7333** | **0.7600** | — |
| **Micro** | **1.0000** | **0.7143** | **0.8333** | **10/0/4** |

- normal 护栏：8/8 TN，FPR 0/8。
- reagent 正样本：3/3 保留。
- 额外 rejected findings 不作为 positive；uncertain 只计 abstain。

完整逐样本字段见 [composite_final_results.md](<composite_final_results.md>) 与 [composite_final_results.json](<composite_final_results.json>)。

## 5. 全量测试

```text
.venv/Scripts/python.exe -m pytest -q
638 passed in 15.67s
```

定向测试：

```text
.venv/Scripts/python.exe -m pytest -q \
  tests/test_risk_rules.py tests/test_risk_rules_integration.py \
  tests/test_lab_items.py tests/test_speed_pipeline.py
180 passed
```

## 6. 是否值得全量 43 张复测

**值得，建议至少跑 1 次，预算允许跑 2 次。**

原因：

1. 本次改动涉及全局感知调度（实验室场景新增障碍物第二遍）和多个规则门控，22 个定向样本不能覆盖其余 21 张正常/风险样本的回归。
2. 定向 API 显示模型输出方差明显；最终复合表使用了 22 样本主跑和 3 个最终门控复测，不能替代一次性全量指标。
3. 当前仍有 4 个 FN（flammable 3 + PPE 1），需要全量结果判断是否值得继续投入感知侧改进，而不是继续放宽规则。
4. 成本从原集成平均 2.33 次模型调用/样本上升到本次 22 样本主跑平均 3.77 次；全量前应确认额度。按 4 并发估算约 6–10 分钟。

## 7. 残留风险与下一步

- **flammable 仍未修复到实测召回**：专项最小提示词试验 3 样本仍 0/3，且调用数升至 5 次/样本，已回退该无收益方案。当前保留 JSON/confidence 重试、危害类别归一化和身份关联，但模型仍常缺热源 active、fuel identity 或 heat–fuel relation。建议下一步做 flammable 专用小样本感知校准，而不是降低 confirmed 门槛。
- `synth_ppe_missing_03` 的最终模型输出是人物可见但 face/body 不可见、PPE=null；规则正确保持 uncertain。若要提高召回，需要更好的人体/手臂裁剪或专用 PPE 复核。
- 本次没有把 LLM 自由文本直接升级为 confirmed；所有新增确认路径仍要求结构化布尔/枚举、合法 confidence、任务/区域上下文和证据链。
