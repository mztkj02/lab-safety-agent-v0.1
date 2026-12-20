# 风险类型覆盖缺口与降级策略 r778

| 类型 | holdout r777证据 | 状态 |
|---|---|---|
| reagent_management | 20 in-scope gold | covered |
| flammable_near_heat | 3（+heat8 8人审pending） | covered_weak |
| spill_or_obstruction | 1 partial（extkimi_001） | covered_weak |
| packaging_damage | 2（yes1+partial1） | covered_weak |
| ppe_missing | 按r773默认豁免；GUI高危开关才要求全套 | policy_waived |
| food_or_drink | 0（Commons80规格/Pexels机器人out-of-scope/本地池无） | **coverage_gap → abstain/人审** |
| container_bulging | 0（仅ANL参考PDF，无复用声明） | **coverage_gap → abstain/人审** |

- 对food_or_drink、container_bulging：**系统不宣称自动检出；候选只进不确定/人审；不计入验收/覆盖率宣称**。
- 合成图（synth/synthetic_round2）只用于演示/训练增强，**绝不算真实金标/验收**。
- 验收只能限“已有独立证据的类”（试剂/热源/泄漏/包装），且整体7类覆盖不全→**整体仍NO-GO**。
- 本策略待用户确认（回“可以”即按此收口；另有新授权图源可随时补）。
