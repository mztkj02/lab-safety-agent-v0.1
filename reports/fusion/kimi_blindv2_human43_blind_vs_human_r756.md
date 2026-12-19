# Kimi盲审 vs 用户人工标签（blind_v2 human43）— r756

- **Kimi K3.1 Pro盲审（只看ID+图像+用户7条口径，不看人工标签）；对照r5快照中43条user-wechat human标签。**
- 仅作AI复核可靠性诊断；不是验收/不是Kimi准确率结论；人工标签为历史user-wechat标注（可能早于r746 7类口径），有out-of-scope `other`。

## 1. 总体状态一致率
| 指标 | 结果 |
|---|---:|
| 样本 | 43 |
| 状态一致（yes/partial/no exact） | **26/43 = 60.5%** |
| Cohen's κ (3类) | **0.208（弱）** |

### 混淆矩阵（行=human，列=Kimi blind）
| human \ Kimi | yes | partial | no |
|---|---:|---:|---:|
| yes | 3 | 0 | 6 |
| partial | 1 | 2 | 5 |
| no | 2 | 3 | 21 |

## 2. 二值指标（Kimi yes vs human yes；全43）
| 口径 | TP | FP | FN | TN | P | R | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| human_yes_vs_kimi_yes | 3 | 3 | 6 | 31 | 0.5 | 0.3333 | 0.4 |
| human_yes_vs_kimi_yes_or_partial | 3 | 8 | 6 | 26 | 0.2727 | 0.3333 | 0.3 |
| human_yes_or_partial_vs_kimi_yes_or_partial | 6 | 5 | 11 | 21 | 0.5455 | 0.3529 | 0.4286 |
| human_yes_in7_vs_kimi_yes_among_all43 | 2 | 4 | 2 | 35 | 0.3333 | 0.5 | 0.4 |

- 仅看7类内human yes/范围（排除other-yes 5张，n=38）：TP2/FP3/FN2/TN31 → P 0.4 / R 0.5 / F1 0.4444。

## 3. human yes 9条逐条
| sample | human类型 | 是否7类内 | Kimi状态 | Kimi类型 |
|---|---|---|---|---|
| bv2_0011 | other | 否(other) | yes | reagent_management |
| bv2_0012 | other | 否(other) | no | — |
| bv2_0029 | other | 否(other) | no | — |
| bv2_0030 | other | 否(other) | no | — |
| bv2_0107 | flammable_near_heat | 是 | no | — |
| bv2_0118 | spill_or_obstruction | 是 | no | — |
| bv2_0126 | reagent_management | 是 | yes | reagent_management |
| bv2_0138 | reagent_management | 是 | yes | reagent_management |
| bv2_0144 | other | 否(other) | no | — |

- 7类内human yes仅4条：`bv2_0107(heat)`、`bv2_0118(spill)`、`bv2_0126(reagent)`、`bv2_0138(reagent)`；Kimi命中2条（0126/0138），**漏0107、0118**。human yes中5条是`other`（0011/0012/0029/0030/0144，不在7类）——Kimi按7类判no属口径差异，不能直接算Kimi错。

## 4. Kimi判yes但human不是yes（3条）
| sample | human状态 | human类型 | Kimi类型 |
|---|---|---|---|
| bv2_0027 | no | — | reagent_management |
| bv2_0041 | partial | reagent_management | reagent_management |
| bv2_0094 | no | — | reagent_management |

## 5. 结论/边界
- **Kimi与既有用户标签状态一致仅60.5%、κ=0.21（弱）；7类内human yes 4条中仅命中2条（且漏heat/spill各1）** → **Kimi不能替代人工gold/验收；之前“Kimi可替你过目”应改为“Kimi做AI复核/初筛/补标线索，人工复核仍需保留”。**
- 分歧一半来自口径：human yes含5条out-of-scope `other`；另一半是真实判断差（Kimi漏heat0107/spill0118；在human no/partial上多报reagent 0027/0041/0094）。
- human标签为早期user-wechat标注，可能早于用户r746的7类细化；需要你裁决“历史human yes other/heat/spill”是否仍按原判或按新口径重标；在此之前不覆盖human/不改gold。
- 盲审依赖reviewer“未读标签”声明；A/B均报告未读snapshot/labels；无法技术验证但ID清单仅含ID。
- 本对照仅为AI可靠性诊断，不是独立盲测/验收；Kimi/人工标签均未改。

文件：`kimi_blindv2_human43_review_r756_partA/B.json/.md`；本报告 `kimi_blindv2_human43_blind_vs_human_r756.json/.md`。
