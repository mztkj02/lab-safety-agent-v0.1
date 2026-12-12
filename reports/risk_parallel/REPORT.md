# 端到端风险条件漏报优化报告

## 1. 结论

**未达到 `<10%` 条件漏报率目标。**

最终在相同 43 张图片、最终代码、真实 `glm-4v-flash` API 下：

| 口径 | 正条件数 | TP/FP/FN | 条件漏报率 | 样本漏报率 | 正常误报率 | Macro F1 | Micro F1 |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| v1（原始 43 张标注） | 18 | 12/5/6 | **33.33%** | 33.33% | 16.00% | 0.6767 | 0.6857 |
| v2（4 张 normal→ppe_missing） | 22 | 13/4/9 | **40.91%** | 40.91% | 9.52% | 0.6683 | 0.6667 |

- v2 下 `<10%` 要求最多 2 个 FN，本次为 9 个，差 7 个。
- 相对已有两次全量：v1 从 33.33% / 44.44% 变为 33.33%；v2 从 45.45% / 50.00% 变为 40.91%。有改善，但远未达标。
- 43/43 报告完整，0 个分析失败、0 个无效预测；平均 4.14 次模型调用、37.32 秒/样本。

## 2. 修改范围

只修改了以下四个受允许的文件：

- [src/agents.py](<../../src/agents.py>)
- [src/risk_rules.py](<../../src/risk_rules.py>)
- [tests/test_risk_rules.py](<../../tests/test_risk_rules.py>)
- [tests/test_risk_rules_integration.py](<../../tests/test_risk_rules_integration.py>)

未修改 `pipeline/`、UI、`evaluate.py`、YOLO 代码或权重。PPE 补漏复用已有 `src/ppe_zoom.py` 的“YOLO 检人 + 头部裁剪 + 结构化布尔复核”，没有改 YOLO 实现。

## 3. 主要改动

### 3.1 flammable：结构化事实补漏与关系关联

- 新增独立“易燃近热专项预检”，只索取热源、独立可燃物和 `relations`，避免被大段合并提示词稀释。
- 热源有检测框时，自动附加热源局部裁剪图，重点检查左右两侧/正前方的塑料量筒、塑料洗瓶、纸张、抹布等。
- 对 `relations` 引用了未输出热源 id、或只输出热源却漏掉独立可燃物的情况，分别做一次定点 schema 修复。
- 规则侧把 generic `heat_source` 的 `active` 关联到同名/同位置的具体热源，避免“具体热源 active 未知、generic 热源 active=true”时漏报。
- 纸/塑料/织物等明显可燃物即使被模型写成 `hazard_class=flammable`，也归一化为 `combustible`；未知玻璃容器/未知液体仍要求可读标签或登记表身份。

### 3.2 PPE：实验室护目镜口径与头部裁剪结构化事实

- 提示词明确：实验区内护目镜要求独立于任务类型，记录数据、显微镜观察、讨论也必须佩戴；安全眼镜/防护面屏算眼部防护，普通眼镜不算。
- 实验室场景在没有 confirmed PPE 时，独立执行现有头部裁剪复核；只有结构化 `face_visible=true + protected=false` 才生成 `ppe_zoom` 行。
- 规则侧：实验区内 `goggles=false` 可独立确认；手套/实验服缺失仍要求化学操作上下文。
- `task_type=chemical_handling + hands_visible=true + gloves=false` 视为明确化学操作证据，解决俯视台面只有裸露手臂时的上下文缺失。
- 所有路径仍要求合法 confidence、可见身体部位和专用 precheck 来源；自由文本结论不能升级 confirmed。

### 3.3 spill/obstruction：独立预检交叉印证与护栏收紧

- 障碍物专项第二遍的结构化行标记为 `obstruction_precheck`，在已有通道/过道/门口/出口/两桌之间等上下文时可作为独立对象事实。
- 墙角/墙边收纳且没有明确通道上下文时，不因专项预检的 `obstructs=true` 直接 confirmed，避免 `synth_confuse_14`、`18471527` 误报。
- 粉末/颗粒文字与 `liquid_visible=true` 冲突时保持 uncertain，避免把台面粉末误报为液体滩。

### 3.4 证据链与 uncertain 门控

- 没有把 LLM 自由文本直接升级为 confirmed。
- 新增 confirmed 路径均要求结构化布尔/枚举、合法 confidence、区域/任务上下文和 `evidence_chain`。
- `EvidenceReviewAgent` 原有“uncertain/rejected 不得升级”逻辑未改；定向测试继续覆盖该门控。

## 4. 定向真实 API 验证

最终完整运行中的 30 个失败/护栏样本子集（0 个失败或缺失）：

| 口径 | TP/FP/FN | 条件漏报率 | 正常误报率 | Macro F1 |
| --- | --- | ---: | ---: | ---: |
| v1 | 12/4/6 | 33.33% | 25.00% | 0.6981 |
| v2 | 13/3/9 | 40.91% | 12.50% | 0.6898 |

关键最终结果：

- flammable：`04` TP；`02` 仍缺可靠热源—纸卷距离，`03` 仍缺独立可燃物或足够置信度的关系。
- PPE：`8531365`、原 PPE 正样本多数 TP；`synth_ppe_missing_03` 仍未形成 confirmed；v2 的 `14829613/4031319/7230876` 未确认。
- spill：`01/04/05` TP；`02` 因首轮把纸箱/篮子描述为墙边杂物、专项行虽有过道信息但规则未采纳而 uncertain。
- 护栏：`confuse_09/confuse_14/7518749/4031524/9243751/18471527/12703057` 未产生 positive；`confuse_07` 因模型报“未戴手套”产生 PPE FP。

逐样本证据见 [targeted_final_v2.md](<targeted_final_v2.md>) 与 [targeted_final_v1.md](<targeted_final_v1.md>)。

## 5. 完整 43 张评测

官方指标文件：

- [full43_metrics_v2.json](<full43_metrics_v2.json>) / [full43_metrics_v2.md](<full43_metrics_v2.md>)
- [full43_metrics_v1.json](<full43_metrics_v1.json>) / [full43_metrics_v1.md](<full43_metrics_v1.md>)
- 完整逐样本表：[full43_v2.md](<full43_v2.md>) / [full43_v1.md](<full43_v1.md>)
- 运行清单：[full43_api/multi/run_manifest.json](<full43_api/multi/run_manifest.json>)

最终 v2 逐类：

| 风险类型 | Precision | Recall | F1 | TP/FP/FN |
| --- | ---: | ---: | ---: | --- |
| flammable_near_heat | 1.000 | 0.333 | 0.500 | 1/0/2 |
| food_or_drink | 1.000 | 0.667 | 0.800 | 2/0/1 |
| ppe_missing | 0.714 | 0.556 | 0.625 | 5/2/4 |
| reagent_management | 0.667 | 0.667 | 0.667 | 2/1/1 |
| spill_or_obstruction | 0.750 | 0.750 | 0.750 | 3/1/1 |

## 6. v2 标签冲突

v2 实际改了 4 张 `normal → ppe_missing`，不是 5 张。逐张核查见 [label_conflicts.md](<label_conflicts.md>)：

- `14829613`：ppe_zoom 裁剪主要显示手部/试剂瓶，未清晰显示完整面部，却被记为未戴护目镜。
- `4031319`：原图/crop 可见透明防护眼镜，却被记为未戴护目镜。
- `7230876`：原图/crop 两人均戴透明防护眼镜，改判与图像相反。
- `8531365`：确实未戴护目镜，但 v2 的 severity 仍为 `normal`、evidence 未同步。

因此 v2 的 `<10%` 目标与“保持证据门控”存在直接张力：3/4 张改判缺少可靠视觉证据，不能为了达标而强行 confirmed。

## 7. 测试结果

- 定向规则/集成测试：**165 passed**。
- 全量 pytest：**648 passed，1 failed**。
  - 失败：`tests/test_incidents.py::test_cross_process_concurrency_creates_one_active_incident`。
  - 断言 `event_count == 30`，实测 10； earlier full run 实测 25，单独重跑实测 25，表现为无关的 SQLite 跨进程并发竞争。
  - 本任务未修改 incident 相关文件；详细输出见 [pytest_final.txt](<pytest_final.txt>)。

## 8. 剩余问题与下一步

1. **flammable 感知仍不稳定**：`02` 的关系距离不可靠，`03` 的独立塑料可燃物/关系仍常缺；需要更稳定的局部裁剪或专用小样本感知校准，不能降 confidence 门槛。
2. **PPE 俯视/遮挡样本仍漏**：`synth_ppe_missing_03` 的头部裁剪未稳定返回未佩戴结论；v2 的 3 张冲突标签也不能靠规则“修复”。
3. **v2 标签需要人工裁决**：至少先确认 `4031319/7230876` 的安全眼镜是否算护目镜，以及 `14829613` 的面部不可见样本能否作为 PPE 正样本。
4. **其他残留 FN**：`food_or_drink_05` 仍漏杯/饮用动作，`reagent_management_02` 首次 JSON/感知失败后紧凑恢复未拿到试剂标签事实，`spill_or_obstruction_02` 的墙边/过道上下文冲突。
5. **误报护栏仍有回归**：`confuse_07` 的 PPE 手套 FP、`confuse_10` 的反光/液体 FP；本次主要优化漏报，未同时把正常误报压到基线以下。

**最终判断：本轮完成了保守结构化补漏与规则关联，真实 API 证明有改善，但 v1/v2 均未达到 `<10%`，不能宣称达标。**
