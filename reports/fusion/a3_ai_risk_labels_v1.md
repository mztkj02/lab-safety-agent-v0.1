# Kimi 45图7类风险审计 → 结构化 AI 风险标签 v1（r748）

- **AI视觉复核，非人工金标、非risk_types_gt、非gold、非验收；不修改A3容器/热源GT或CSV。**
- 来源：`kimi_risk_type_audit_r746.json`（reviewer `kimi-k3.1-pro`，用户授权；45/45图×7类；真读5 contact sheets+39原图）。
- 覆盖：{'expected': 45, 'completed': 45, 'contact_indices_completed': ['#01', '#02', '#03', '#04', '#05', '#06', '#07', '#08', '#09', '#10', '#11', '#12', '#13', '#14', '#15', '#16', '#17', '#18', '#19', '#20', '#21', '#22', '#23', '#24', '#25', '#26', '#27', '#28', '#29', '#30', '#31', '#32', '#33', '#34', '#35', '#36', '#37', '#38', '#39', '#40', '#41', '#42', '#43', '#44', '#45']}；yes合计 19 项，涉及 17 图。

## 1. 类型汇总
| 风险类型 | yes | partial | unable_to_check | no |
|---|---:|---:|---:|---:|
| ppe_missing | 1 | 3 | 0 | 41 |
| reagent_management | 8 | 9 | 4 | 24 |
| flammable_near_heat | 5 | 3 | 0 | 37 |
| food_or_drink | 3 | 6 | 0 | 36 |
| spill_or_obstruction | 0 | 0 | 0 | 45 |
| packaging_damage | 0 | 0 | 0 | 45 |
| container_bulging | 2 | 1 | 5 | 37 |

`active_heat`: yes 5 / unclear 6 / no 34

## 2. 建议复核/新增标注清单（仅建议，不改A3/AI gold）

| 图 | AI yes | partial | active(AI) | A3 heat/active | flags |
|---|---|---|---|---|---|
| #03 | reagent_management | — | no | 0/false | has_AI_yes_risk |
| #04 | flammable_near_heat | — | yes | / | AI_active_yes_vs_A3_not_true, A3_heat_metadata_possible_omission, has_AI_yes_risk |
| #06 | reagent_management | flammable_near_heat | unclear | 1/false | has_AI_yes_risk |
| #08 | — | — | unclear | 1/true | AI_active_unclear_vs_A3_true |
| #10 | flammable_near_heat | reagent_management | yes | 1/false | AI_active_yes_vs_A3_not_true, has_AI_yes_risk |
| #13 | reagent_management | — | no | 0/false | has_AI_yes_risk |
| #18 | food_or_drink | — | no | 0/false | has_AI_yes_risk |
| #20 | — | flammable_near_heat | unclear | 0/false | A3_heat_metadata_possible_omission |
| #21 | — | — | no | 0/false | pure_obstruction_no_liquid_new_category_candidate |
| #27 | container_bulging | — | no | 0/false | severe_deformation_under_7A_do_not_change_container_count, has_AI_yes_risk |
| #29 | container_bulging | — | no | 0/false | severe_deformation_under_7A_do_not_change_container_count, has_AI_yes_risk |
| #33 | reagent_management, flammable_near_heat | — | yes | 1/false | AI_active_yes_vs_A3_not_true, has_AI_yes_risk |
| #34 | ppe_missing, flammable_near_heat | food_or_drink | yes | 1/false | AI_active_yes_vs_A3_not_true, has_AI_yes_risk |
| #35 | reagent_management | ppe_missing | unclear | 1/false | has_AI_yes_risk |
| #36 | reagent_management | — | no | 0/false | has_AI_yes_risk |
| #39 | reagent_management | flammable_near_heat, food_or_drink | unclear | 1/false | has_AI_yes_risk |
| #41 | food_or_drink | — | no | 0/false | has_AI_yes_risk |
| #42 | food_or_drink | — | no | 0/false | has_AI_yes_risk |
| #43 | flammable_near_heat | reagent_management | yes | 3/true | has_AI_yes_risk |
| #44 | — | — | no | 0/false | pure_obstruction_no_liquid_new_category_candidate |
| #45 | reagent_management | — | no | 0/false | has_AI_yes_risk |

## 3. A3 热源对照（Kimi审计原文）

| 图 | A3 | AI | 评估 |
|---|---|---|---|
| #04 | heat/active blank | active=yes; high-temperature device with green power lamp | A3 heat-source omission/field completion needed |
| #06 | heat=1, active=false | active=unclear (no indicator; static frame) | state granularity, not proof A3 is wrong |
| #08 | heat=1, active=true | active=unclear (no visible flame/indicator) | disagreement; needs original video/field evidence |
| #10 | heat=1, active=false | active=yes (red digital display lit) | disagreement on active |
| #20 | heat=0, active=false | high-temperature-warning device; active=unclear | possible A3 heat-source omission |
| #33 | heat=1, active=false | active=yes (green power lamp lit) | disagreement on active |
| #34 | heat=1, active=false | active=yes (blue control display/indicator lit) | disagreement on active |
| #35 | heat=1, active=false | active=unclear (stirrer-like device; no indicator) | state/device identity review |
| #39 | heat=1, active=false | active=unclear (heated-looking plate; no indicator) | state granularity, not proof A3 is wrong |

## 4. 超出当前5A的观察

- #21: Cardboard boxes narrow the aisle; no liquid, so not spill_or_obstruction=yes under current joint 5A wording.
- #44: Multiple cardboard boxes directly block the double-door exit; no liquid, so not spill_or_obstruction=yes under current joint 5A wording. Recommend a separate pure obstruction class.

## 5. 下一步优先级（4天）

- **P0 复核**：AI active=yes 而 A3 false 的 #10/#33/#34；A3 active=true 但AI unclear的 #08；A3热源元数据空白/0但见高温设备的 #04/#20。
- **P0 新增/复核**：#21/#44 纯通道/出口阻挡（建议新增 pure obstruction 类别或明确5A是否覆盖）；#27/#29 严重变形按7A列AI yes，但不据此改容器计数。
- **P1 规则校准**：AI yes reagent 8图（#03,#06,#13,#33,#35,#36,#39,#45）与 food 3图（#18,#41,#42）；配合 r746 policy gate 与人审/独立测试。
- **不得**：把本AI标签当人工金标、写risk_types_gt/gold或用于独立验收；不得据AI标签自动确认finding。
- 所有阈值/豁免/灰区可调；`partial`/`unable_to_check` 需人工或新增近景/多角度证据。
