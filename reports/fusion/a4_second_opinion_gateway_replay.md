# A4 第二意见 × 候选网关回放（零 API，非盲 dev 8 图）

- 日期：2026-12-19T04:33:22+00:00；GLM B1f guard（同提示词）与独立 Command Code DeepSeek V4.1 Flash A4 guard；gateway `enabled+a4_enabled`；**shadow_only 非验收/非准确率**。
- **confirmed_findings/confirmed_emitted 全0/false = True**

## 总览（帧级/候选级）

| 方向 | frames | candidates | by_decision | confirmed | second_model_used帧 |
|---|---:|---:|---|---:|---:|
| single_glm | 8 | 7 | {"human_review": 5, "rule_reentry_required": 2, "no_candidate": 1} | 0 | 0 |
| single_ind | 8 | 13 | {"rule_reentry_required": 7, "human_review": 6} | 0 | 0 |
| glm_plus_ind | 8 | 7 | {"human_review": 5, "rule_reentry_required": 2, "no_candidate": 1} | 0 | 7 |
| union_glm_plus_ind | 8 | 13 | {"human_review": 11, "rule_reentry_required": 2} | 0 | 8 |
| ind_plus_glm | 8 | 13 | {"rule_reentry_required": 4, "human_review": 9} | 0 | 8 |

## 逐帧

| sample | 组 | single GLM | single IND | GLM主+IND(second) | GLM主+IND(union) | IND主+GLM(second) | 仅独立有/仅GLM有 | GLM主是否surface仅独立候选(union) |
|---|---|---|---|---|---|---|---|---|
| ehs_003_nefu_20240914_p03_004 | positive | reagent_management:human_review | reagent_management:rule_reentry_required; spill_or_obstruction:rule_reentry_required | reagent_management:human_review[agree] | reagent_management:human_review[agree]; spill_or_obstruction:human_review[differ] | reagent_management:rule_reentry_required[agree]; spill_or_obstruction:human_review[differ] | spill_or_obstruction/— | spill_or_obstruction |
| ehs_028_nefu_20250929_p03_003 | positive | reagent_management:rule_reentry_required | reagent_management:rule_reentry_required | reagent_management:rule_reentry_required[agree] | reagent_management:rule_reentry_required[agree] | reagent_management:rule_reentry_required[agree] | —/— | — |
| ehs_014_nefu_20240914_p04_018 | positive | reagent_management:rule_reentry_required | reagent_management:rule_reentry_required; food_or_drink:rule_reentry_required; spill_or_obstruction:human_review | reagent_management:rule_reentry_required[agree] | reagent_management:rule_reentry_required[agree]; food_or_drink:human_review[differ]; spill_or_obstruction:human_review[differ] | reagent_management:rule_reentry_required[agree]; food_or_drink:human_review[differ]; spill_or_obstruction:human_review[differ] | food_or_drink,spill_or_obstruction/— | food_or_drink,spill_or_obstruction |
| ehs_044_bucea_2025_p06_022 | positive | — | spill_or_obstruction:human_review | — | spill_or_obstruction:human_review[differ] | spill_or_obstruction:human_review[differ] | spill_or_obstruction/— | spill_or_obstruction |
| commons_006 | normal | reagent_management:human_review | ppe_missing:rule_reentry_required; reagent_management:human_review | reagent_management:human_review[agree] | reagent_management:human_review[agree]; ppe_missing:human_review[differ] | ppe_missing:human_review[differ]; reagent_management:human_review[agree] | ppe_missing/— | ppe_missing |
| commons_016 | normal | reagent_management:human_review | reagent_management:rule_reentry_required; spill_or_obstruction:human_review | reagent_management:human_review[agree] | reagent_management:human_review[agree]; spill_or_obstruction:human_review[differ] | reagent_management:rule_reentry_required[agree]; spill_or_obstruction:human_review[differ] | spill_or_obstruction/— | spill_or_obstruction |
| commons_021 | normal | reagent_management:human_review | reagent_management:human_review | reagent_management:human_review[agree] | reagent_management:human_review[agree] | reagent_management:human_review[agree] | —/— | — |
| commons_042 | normal | reagent_management:human_review | reagent_management:human_review | reagent_management:human_review[agree] | reagent_management:human_review[agree] | reagent_management:human_review[agree] | —/— | — |

## 结论/发现

- 第二意见只在**主(primary)候选**上标 `a4_status`/加 `a4_divergence`；**主为GLM时，独立模型独有的候选（如 ehs003 spill）不会进入输出**（本批只独立有的候选类型累计见 JSON `only_independent_candidate_types_total`；GLM主surface到的仅独立候选合计见 `glm_primary_surfaced_independent_only_total`）→ A4网关当前**不做候选并集**；若要用独立模型提高候选发现，需把独立guard作primary或显式union（设计缺口，先记录不改）。
- 方向 `IND主+GLM(second)` 会因分歧把独立独有候选标 `a4_divergence` → `human_review`，同时其他候选可 `rule_reentry_required`；**永不confirmed**。
- 8帧样本太小/非盲；A4分歧不等同准确率；不改变默认/不接主线/不碰blind_v1。


## 追加（round706）：默认off的 `a4_candidate_union` 选项已实现并回放

- 实现：`src/fact_candidate_gateway.py` DEFAULT_CFG新增 `a4_candidate_union: False`（**默认仍off，现有行为不变**）。开启且second guard status=ok时：主候选照旧门控；second独有候选进入并集，走**second guard自己的inventory/class_checks**做语义依据/类别一致/弱证据/违规检查；A4分歧或second-only未校验（A4不可用）**一律 human_review**，绝不强候选/绝不confirmed。second无效则不union/A4忽略；primary无效仍abstain；inputs不修改。
- tests：`tests/test_fact_candidate_gateway.py` **22→27 passed**（新增5：默认off不并集；union加second-only→human+origin/source/triage；A4不可用second-only→unverified human；primary无候选+union→可surface；坏second跳过/坏primary仍abstain）。同时修复回归：A4分歧对primary候选必须带`a4_divergence`；非ok second不参与A4。
- **真实8帧回放新增 `union_glm_plus_ind`**（`cfg={enabled:True,a4_enabled:True,a4_candidate_union:True}`）：**13候选 = human_review 11 / rule_reentry_required 2**（原 GLM主+IND second 是7候选 human5/reentry2；主7候选决策不变）；**仅独立候选类型surface 6/6（only_ind_total=6, union_surfaced=6）**，全部 human_review；`confirmed_findings=0/confirmed_emitted=false`。
- 对比：`ind_plus_glm`（独立主+GLMsecond）同为13候选但 reentry4/human9；union以GLM为primary更保守（新增候选全human）。结论：union解决“独立独有候选被丢”缺口，但新增都是**待核实人审**，不是自动召回/准确率提升；默认off、不接主线、不碰blind。
