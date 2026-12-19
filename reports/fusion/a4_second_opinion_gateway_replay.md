# A4 第二意见 × 候选网关回放（零 API，非盲 dev 8 图）

- 日期：2026-12-19T04:26:33+00:00；GLM B1f guard（同提示词）与独立 Command Code DeepSeek V4.1 Flash A4 guard；gateway `enabled+a4_enabled`；**shadow_only 非验收/非准确率**。
- **confirmed_findings/confirmed_emitted 全0/false = True**

## 总览（帧级/候选级）

| 方向 | frames | candidates | by_decision | confirmed | second_model_used帧 |
|---|---:|---:|---|---:|---:|
| single_glm | 8 | 7 | {"human_review": 5, "rule_reentry_required": 2, "no_candidate": 1} | 0 | 0 |
| single_ind | 8 | 13 | {"rule_reentry_required": 7, "human_review": 6} | 0 | 0 |
| glm_plus_ind | 8 | 7 | {"human_review": 5, "rule_reentry_required": 2, "no_candidate": 1} | 0 | 7 |
| ind_plus_glm | 8 | 13 | {"rule_reentry_required": 4, "human_review": 9} | 0 | 8 |

## 逐帧

| sample | 组 | single GLM | single IND | GLM主+IND(second) | IND主+GLM(second) | 仅独立有/仅GLM有 | GLM主是否surface仅独立候选 |
|---|---|---|---|---|---|---|---|
| ehs_003_nefu_20240914_p03_004 | positive | reagent_management:human_review | reagent_management:rule_reentry_required; spill_or_obstruction:rule_reentry_required | reagent_management:human_review[agree] | reagent_management:rule_reentry_required[agree]; spill_or_obstruction:human_review[differ] | spill_or_obstruction/— | — |
| ehs_028_nefu_20250929_p03_003 | positive | reagent_management:rule_reentry_required | reagent_management:rule_reentry_required | reagent_management:rule_reentry_required[agree] | reagent_management:rule_reentry_required[agree] | —/— | — |
| ehs_014_nefu_20240914_p04_018 | positive | reagent_management:rule_reentry_required | reagent_management:rule_reentry_required; food_or_drink:rule_reentry_required; spill_or_obstruction:human_review | reagent_management:rule_reentry_required[agree] | reagent_management:rule_reentry_required[agree]; food_or_drink:human_review[differ]; spill_or_obstruction:human_review[differ] | food_or_drink,spill_or_obstruction/— | — |
| ehs_044_bucea_2025_p06_022 | positive | — | spill_or_obstruction:human_review | — | spill_or_obstruction:human_review[differ] | spill_or_obstruction/— | — |
| commons_006 | normal | reagent_management:human_review | ppe_missing:rule_reentry_required; reagent_management:human_review | reagent_management:human_review[agree] | ppe_missing:human_review[differ]; reagent_management:human_review[agree] | ppe_missing/— | — |
| commons_016 | normal | reagent_management:human_review | reagent_management:rule_reentry_required; spill_or_obstruction:human_review | reagent_management:human_review[agree] | reagent_management:rule_reentry_required[agree]; spill_or_obstruction:human_review[differ] | spill_or_obstruction/— | — |
| commons_021 | normal | reagent_management:human_review | reagent_management:human_review | reagent_management:human_review[agree] | reagent_management:human_review[agree] | —/— | — |
| commons_042 | normal | reagent_management:human_review | reagent_management:human_review | reagent_management:human_review[agree] | reagent_management:human_review[agree] | —/— | — |

## 结论/发现

- 第二意见只在**主(primary)候选**上标 `a4_status`/加 `a4_divergence`；**主为GLM时，独立模型独有的候选（如 ehs003 spill）不会进入输出**（本批只独立有的候选类型累计见 JSON `only_independent_candidate_types_total`；GLM主surface到的仅独立候选合计见 `glm_primary_surfaced_independent_only_total`）→ A4网关当前**不做候选并集**；若要用独立模型提高候选发现，需把独立guard作primary或显式union（设计缺口，先记录不改）。
- 方向 `IND主+GLM(second)` 会因分歧把独立独有候选标 `a4_divergence` → `human_review`，同时其他候选可 `rule_reentry_required`；**永不confirmed**。
- 8帧样本太小/非盲；A4分歧不等同准确率；不改变默认/不接主线/不碰blind_v1。


## 追加（Lead读后）：确切总数与A4接线缺口

- **single_glm**：8帧共 **7个候选**（human_review 5 / rule_reentry_required 2；另1帧 no_candidate=ehs044）；confirmed0。
- **single_ind**（Command Code DeepSeek V4.1 Flash）：8帧共 **13个候选**（rule_reentry_required 7 / human_review 6）；confirmed0。
- **glm_plus_ind（GLM主+IND第二）**：仍 **7候选**、决策与single_glm**完全相同**（human5/reentry2；ehs044无候选）；`second_model_used`在7帧为true，但**只对主候选标a4_status=agree**；**独立模型独有的候选类型累计6个（only_ind_total=6），被surface出来=0（glm_primary_surfaced_independent_only_total=0）**。 → 若只把独立模型当second_guard、主还是GLM，**不会带来任何新候选/决策变化**。
- **ind_plus_glm（IND主+GLM第二）**：**13候选**，决策变为 **rule_reentry_required 4 / human_review 9**（单IND 7/6 → A4分歧把3个候选移到human_review，例如 ehs003 spill、ehs014 food、commons006 ppe）；`second_model_used`=8帧；confirmed0。
- **不变式**：四个方向全部 `confirmed_findings=0`、`confirmed_emitted=false`（invariant_confirmed_zero=true）。
- **设计缺口（不改代码，先记录）**：A4网关当前只在主候选循环里做分歧标记，**不做候选集合并集**；若要用独立模型提高候选发现，需（a）独立模型作primary（但independent仍有正常4/4候选FP、成本高），或（b）显式union+分歧→human_review，同时保留confirmed=0门与gateway basis gate。不能宣称“加了second_guard就提升召回”。
- 小样本非盲dev（8帧），方向性；不作为准确率；未触碰blind_v1/默认/规则/权重。
