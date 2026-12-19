# blind_v2 104图 模型共识金标（用户r761决策#4；r761）

- **用户授权模型共识流程**：Kimi列事实→3个不同模型独立判定→若两模型结论一致，把这两结论交第三个模型复判→第三模型也一致则金标；三个都不一致→人工复核。
- 这是**用户授权的模型共识gold（非人工双标gold）**；source authorization仍pending；非验收；详见限制。

## 1. 流程与审计
- Facts：`kimi_facts_blindv2_104_r761.json`（Kimi r750/r752视觉证据，去掉Kimi verdict/risk_types/provisional标签）；104条。
- 三个独立裁判（不同家族）：**Qwen3.8-Flash**（CommandCode）、**DeepSeek-V4.1-Flash**（CommandCode）、**GLM-5.4**（智谱）。替换记录：MiniMax-M4→QUOTA HTTP402；StepFun step-5→402；最终DeepSeek-V4.1-Flash入列。
- 三裁判各自只读facts+用户r746口径，声明未读标签/其他裁判；输出 per_image status+risk_types+reason。
- 预合并：**all3一致94；Qwen+DeepSeek一致7；DeepSeek+GLM一致1；全不一致2**。
- 第三模型复判：GLM-5.4复判101条（拆A34/B34/C33），**101/101同意**；Qwen3.8-Flash复判1条（bv2_0015），**同意**。
- Lead独立复算：missing0；third-model mismatch0；raw agrees flag与重算不一致0；复算不一致0。

## 2. 三裁判判定汇总
| 模型 | yes | partial | no |
|---|---:|---:|---:|
| Qwen3.8-Flash | 15 | 16 | 73 |
| DeepSeek-V4.1-Flash | 16 | 15 | 73 |
| GLM-5.4 | 13 | 14 | 77 |

## 3. 共识金标结果（102/104）
| 项目 | 数量 |
|---|---:|
| **金标（三模型一致 after third rejudge）** | **102** |
| 金标 no | 73 |
| 金标 yes | 15 |
| 金标 partial | 14 |
| **转人工复核（全不一致）** | **2** |

### 金标 yes（15）
| sample | 风险类型 |
|---|---|
| bv2_0002 | food_or_drink |
| bv2_0013 | spill_or_obstruction |
| bv2_0016 | flammable_near_heat |
| bv2_0022 | reagent_management |
| bv2_0024 | spill_or_obstruction |
| bv2_0047 | reagent_management |
| bv2_0049 | reagent_management |
| bv2_0054 | reagent_management |
| bv2_0055 | reagent_management |
| bv2_0060 | reagent_management |
| bv2_0090 | reagent_management |
| bv2_0095 | reagent_management |
| bv2_0109 | reagent_management |
| bv2_0111 | reagent_management |
| bv2_0139 | food_or_drink |

### 金标 partial（14，共识仍为灰区/需人审才能用于自动决策）
| sample | 候选风险类型 |
|---|---|
| bv2_0018 | flammable_near_heat |
| bv2_0020 | spill_or_obstruction |
| bv2_0021 | spill_or_obstruction |
| bv2_0037 | food_or_drink |
| bv2_0038 | reagent_management |
| bv2_0040 | flammable_near_heat |
| bv2_0050 | reagent_management |
| bv2_0053 | spill_or_obstruction |
| bv2_0068 | reagent_management |
| bv2_0100 | reagent_management |
| bv2_0101 | reagent_management |
| bv2_0115 | reagent_management |
| bv2_0120 | spill_or_obstruction |
| bv2_0123 | spill_or_obstruction |

### 金标 no（73）
- IDs：bv2_0004, bv2_0007, bv2_0008, bv2_0009, bv2_0010, bv2_0015, bv2_0017, bv2_0023, bv2_0026, bv2_0028, bv2_0034, bv2_0035, bv2_0036, bv2_0039, bv2_0042, bv2_0043, bv2_0046, bv2_0048, bv2_0051, bv2_0052, bv2_0056, bv2_0057, bv2_0058, bv2_0059, bv2_0061, bv2_0062, bv2_0063, bv2_0064, bv2_0065, bv2_0066, bv2_0067, bv2_0069, bv2_0070, bv2_0073, bv2_0074, bv2_0075, bv2_0076, bv2_0077, bv2_0079, bv2_0080, bv2_0081, bv2_0082, bv2_0083, bv2_0085, bv2_0086, bv2_0087, bv2_0093, bv2_0096, bv2_0098, bv2_0103, bv2_0104, bv2_0108, bv2_0110, bv2_0113, bv2_0116, bv2_0119, bv2_0121, bv2_0122, bv2_0124, bv2_0125, bv2_0127, bv2_0128, bv2_0129, bv2_0130, bv2_0131, bv2_0135, bv2_0136, bv2_0140, bv2_0141, bv2_0143, bv2_0145, bv2_0146, bv2_0147

## 4. 转人工复核（2）
| sample | Qwen | DeepSeek | GLM | 原因 |
|---|---|---|---|---|
| bv2_0091 | no [] | yes ['reagent_management'] | partial ['reagent_management'] | 三模型全不一致 |
| bv2_0142 | partial ['flammable_near_heat', 'reagent_management'] | partial ['flammable_near_heat'] | yes ['reagent_management'] | 三模型全不一致 |

## 5. 关键配置/边界
- 共识定义：`visual_status` + `risk_types`集合同时一致才算一致；第三模型复判按同一结论重算，不依赖agent自报flag。
- **金标bais**=`user_authorized_3model_consensus_r761`（用户r761授权），**非人工双标gold**；三裁判模型均为AI，不是human ground truth。
- facts层来自Kimi视觉证据，无独立第三人复核；**facts未包含人员穿戴描述→ppe_missing=0是输入盲区**（不能据此称PPE合规）；2张全不一致已转人审。
- 金标partial14仍是灰区（远距/旧渍/热源活性等）；可作共识标签，但自动决策/验收仍需谨慎或人审。
- source authorization仍pending147；不对外发布；不是独立test/验收；不改变r5/r6/r7旧快照。
- 产物：`blind_v2_judge_qwen38/deepseek_v41/glm54_r761.json/.md`；`blind_v2_rejudge_glm54_r761_partA/B/C`、`blind_v2_rejudge_qwen38_r761`；`blind_v2_judges_merge_pre_r761.json`；本报告JSON `blind_v2_model_consensus_gold_r761.json`。

