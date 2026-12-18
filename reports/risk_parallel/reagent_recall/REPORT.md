# 未标注液体容器 focused recall 补洞

## 1. 范围与非目标

- 只修改 `src/focused_review.py` 的 reagent focused prompt、候选解析和触发规则，并补独立测试。
- 不改 `src/risk_rules.py`、`src/agents.py`、taxonomy、config、权重或现有阈值配置；与 DS-B 的 ChemEq25 消费审计不重叠。
- `real_ehs_blind_v1` 只做冻结失败分析，不修改标签、不调参、不重跑。
- 新规则是窄召回补洞，不宣称覆盖全部 `reagent_management` FN。

## 2. 实现

### 2.1 通用触发

`_trigger_types` 在已有 uncertain 触发之外，增加通用容器线索：试剂、溶剂、瓶、桶、容器、罐、液体及对应英文。只有 focused review 已开启、且当前没有 confirmed/warning reagent 结论时，才会进入 reagent 复核。

### 2.2 主路径 + 严格 fallback

- 主路径保留原有 broad reagent prompt，继续覆盖标签缺失、模糊和存储问题，避免召回回归。
- 主路径未命中时，调用新的 `REAGENT_LIQUID_PROMPT`。候选行必须同时满足：
  - `contains_liquid=true`：有可见液面、体积、颜色或透明度证据；
  - `in_lab_area=true`：位于实验台、试剂柜、通风橱等实验区；
  - `label_visible=false` 且 `label_status∈{missing,detached}`；
  - `is_food_or_drink=false`；
  - `is_empty_glassware=false`；
  - `confidence>=0.8` 且 `evidence` 非空。
- fallback 只接受 `bottle/jug/bucket/canister` 储存容器；开放玻璃器皿和试管留在原 broad prompt 的既有语义中，避免 normal dev 误报。
- fallback 命中时输出独立规则 ID `FOCUSED-DS-REAGENT-UNLABELED-LIQUID`，便于审计。

## 3. blind_v1 FN 构念分析

7 个试剂 FN 中只有 `blind_008` 明确符合“实验区内明显装有液体、无可见标签”：主感知只看到带“废液”字样的容器，漏掉旁边无标签液体桶。其余 FN 是标签模糊、饮料/玻璃器皿或图中无明显目标容器，详见 `BLIND_V1_FN_ANALYSIS.md`。

## 4. Dev 验证

### 4.1 Prompt-only A/B（45 张目标构念 dev）

清单：`dev_eval_labels.csv`。8 个目标正例（2 张真实 EHS + 6 张合成试剂），37 个负例（真实 normal、合成 normal、食品饮料、空瓶/空玻璃器皿）。不含 blind_v1。

| 变体 | TP | FP | FN | Precision | Recall | F1 | 负例误报率 | API 错误 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline broad prompt | 8 | 0 | 0 | 1.000 | 1.000 | 1.000 | 0.000 | 2 |
| candidate broad + strict fallback | 8 | 0 | 0 | 1.000 | 1.000 | 1.000 | 0.000 | 2 |

结论：新结构化 fallback 在该 dev 子集上没有造成 P/R 回归；主路径已覆盖全部正例，因此 fallback 的增量召回无法由这 45 张证明。

证据：`metrics_baseline.json`、`metrics_candidate.json`、`results_baseline.json`、`results_candidate.json`。

### 4.2 独立 frozen dev replay（58 张）

基线来自既有独立 dev 报告：`real_ehs_probe_reagent`（28 张，15 张 reagent 正例）和 `normal30_final2`（30 张 normal）。replay 只在“新通用容器触发且基线未 confirmed reagent”时追加 focused 复核，不重跑完整管线。

| 数据集 | 变体 | TP | FP | FN | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| real EHS dev | baseline | 3 | 0 | 12 | 1.000 | 0.200 | 0.333 |
| real EHS dev | candidate | 5 | 0 | 10 | 1.000 | 0.333 | 0.500 |
| normal30 | baseline | 0 | 0 | 0 | — | — | — |
| normal30 | candidate | 0 | 0 | 0 | — | — | — |
| combined | baseline | 3 | 0 | 12 | 1.000 | 0.200 | 0.333 |
| combined | candidate | 5 | 0 | 10 | 1.000 | 0.333 | 0.500 |

- reagent recall：**0.200 → 0.333**（+0.133，相对 +66.7%）；precision 保持 1.000。
- 新增 TP：`ehs_013_nefu_20240914_p04_017`、`ehs_036_shu_2023_06_p04_006`，均为既有真实 EHS dev，不是 blind_v1。
- normal30 reagent FP 保持 0/30；原 normal any-alert 4/30，因未新增 reagent FP，仍为 4/30。
- 29 个样本触发 focused 调用；1 次 provider HTTP 400（`commons_054`），按保守口径不新增结论。
- 两个新增 TP 都由主 broad prompt 命中；本次实测增益主要来自**新通用触发**，严格 fallback 未额外增加 TP。

证据：`replay_metrics.json`、`replay_results.json`。

### 4.3 回归测试

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_focused_review.py tests\test_server_api.py tests\test_speed_pipeline.py tests\test_evaluate.py -q
```

结果：**96 passed**。

新增测试覆盖：严格液体候选全部门控、食品饮料/空玻璃器皿/开放玻璃器皿排除、置信度边界、通用容器触发、主路径未命中 fallback、fallback 不接受 broad identity-only、行级 evidence 回退和独立规则 ID。

## 5. 复现

```powershell
.\.venv\Scripts\python.exe reports\risk_parallel\reagent_recall\run_focused_ab.py --variant baseline --workers 4
.\.venv\Scripts\python.exe reports\risk_parallel\reagent_recall\run_focused_ab.py --variant candidate --workers 4
.\.venv\Scripts\python.exe reports\risk_parallel\reagent_recall\replay_dev_focused.py
```

## 6. 限制与残留风险

- replay 是“冻结 dev 报告 + focused 干预”，不是全新端到端运行；不能替代冻结构建全量验收。
- 严格 fallback 的增量召回尚未在 dev 中找到“broad prompt 漏报但 fallback 命中”的正例；已有证据只证明它不回归、能按结构化门控工作。
- fallback 只覆盖储存容器；开放玻璃器皿/试管的未标注液体风险需要另行定义构念和标注，不能直接扩大。
- 模型 API 存在少量 HTTP 400；当前策略保守跳过，不会把失败当阳性。
