# B1f vs B1h 提示词扰动分歧诊断（零 API，A4 工具）

- 日期：2026-12-19；输入：task-52 B1f dev shadow 8帧 + task-53 B1h dev pilot 8帧（同一8张非盲dev图、同glm-4v-flash）
- 工具：`src/facts_v2_guard.guard_facts_response` + `src/claim_disagreement.from_facts_v2`；**同一模型不同提示词，不是独立模型/不是独立证据**。

## 总览

- 对比帧：**8**；候选集合发生变化：**7/8**（仅 ehs_014 两版都为 reagent_management 候选）
- slot 总数 260：agree 131、differ 34、only_a 42、only_b 53、missing 0、unmatched 95
- **槽位分歧率 13.08%**（differ/total_slots）；所有8帧均有 `cls:reagent_management` 槽分歧

## 逐样本

| sample | B1f候选 | B1h候选 | 候选变化 | 分歧率 | differ/only_a/only_b/unmatched |
|---|---|---|---|---:|---|
| ehs_003_nefu_20240914_p03_004 | ['reagent_management'] | [] | 是 | 0.1628 | 7/0/0/0 |
| ehs_028_nefu_20250929_p03_003 | ['reagent_management'] | [] | 是 | 0.4737 | 5/4/0/4 |
| ehs_014_nefu_20240914_p04_018 | ['reagent_management'] | ['reagent_management'] | 否 | 0.8261 | 5/2/50/52 |
| ehs_044_bucea_2025_p06_022 | [] | ['reagent_management'] | 是 | 0.375 | 2/5/2/7 |
| commons_006 | ['reagent_management'] | [] | 是 | 0.7407 | 4/16/0/16 |
| commons_016 | ['reagent_management'] | [] | 是 | 0.45 | 4/5/0/5 |
| commons_021 | ['reagent_management'] | [] | 是 | 0.129 | 4/0/0/0 |
| commons_042 | ['reagent_management'] | [] | 是 | 0.5185 | 3/10/1/11 |

## 结论与边界

- **提示词一改，8帧中7帧的候选集合就变化**；cls:reagent_management 8/8分歧，slot分歧率约13%；说明当前候选判定对提示措辞高度敏感，不能把某一版pilot的候选当稳定事实。
- 这正是 A4 的价值：**分歧→不确定性/人审**，而不是投票或取高置信；A5/A8 应接住这批不稳定候选。
- 本诊断不是独立模型分歧（同模型同端点，提示扰动），**不能作为独立第二意见证据**；B1h提示含缺陷注释，变化不能全归因于约束；无准确率/FPR/召回。
- 下一步：若做真实 A4 需异provider/异host/异族/独立凭据的视觉模型 + `model_roles.assess_independence`；在拿到前，提示扰动仅用于稳定性监控/人审优先级。

- JSON：`reports\fusion\prompt_perturbation_disagreement.json`
- 脚本：`scripts/prompt_perturbation_disagreement_probe.py`
