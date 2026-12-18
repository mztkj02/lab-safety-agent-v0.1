# blind_v1 试剂 FN 构念分析

> 本文件只消费已冻结的 `real_ehs_blind_v1` 报告与图像，用于界定新规则覆盖范围；没有修改标签、阈值或规则，也没有重跑 blind_v1。

## 结论

blind_v1 的 7 个 `reagent_management` FN 中，只有 **blind_008** 明确属于“实验区内明显装有液体、无可见标签”的窄构念。其余 FN 分别涉及标签模糊、饮料/玻璃器皿、或图内没有可见目标容器，不能靠本规则覆盖。

因此本规则应被定位为**召回补洞**，不能宣称解决 blind_v1 的全部试剂漏报；blind_v1 继续作为已消费的失败验收，不进入调参或回归集。

## 7 个 FN 的可见事实

| 样本 | 冻结预测 | 图内/报告可见事实 | 与本规则的关系 |
|---|---|---|---|
| blind_002 | reagent uncertain | 冰箱内多瓶试剂，标签存在但字迹模糊；身份仍未确认 | 不是“无可见标签”，本规则不应覆盖 |
| blind_005 | spill uncertain | 画面主要为设备和家具，没有明显液体容器 | 无目标对象，本规则不应覆盖 |
| blind_007 | spill uncertain | 棕色瓶有清晰“无水乙醇”标签，放在纸箱中 | 有可见标签，本规则不应覆盖 |
| blind_008 | spill confirmed | 多个白色塑料液桶，其中一只写“废液”，旁边至少一只无标签；主感知只保留了带字容器 | **正例**：主感知漏掉无标签液体桶，需独立 focused 候选 |
| blind_012 | flammable + food confirmed | 实验台有矿泉水/饮料瓶及玻璃器皿 | 食品饮料与玻璃器皿负例，本规则必须排除 |
| blind_013 | reagent uncertain | 多个试剂瓶，部分标签存在但模糊 | 不是明确“无可见标签”，本规则不应覆盖 |
| blind_015 | spill rejected | 画面为腐蚀品柜，未见明显液体容器 | 无目标对象，本规则不应覆盖 |

## 对实现的约束

1. 只在 focused review 层增加通用容器触发与结构化候选，不修改确定性 risk rules，避免与 DS-B 的消费审计重叠。
2. 候选必须同时具备可见液体、实验区、无可见标签三个正事实，并显式排除食品饮料和空玻璃器皿。
3. 保留原有 broad reagent prompt 作为主路径；严格液体候选只作为主路径未命中时的 fallback，避免牺牲原有标签/存储问题召回。
4. fallback 仅覆盖瓶/桶/罐等储存容器；开放玻璃器皿和试管留在原 broad prompt 的既有语义中，避免在 normal dev 上引入误报。

## 证据

- 冻结标签：`../real_ehs_blind_v1_labels.csv`
- 冻结指标：`../real_ehs_blind_v1/metrics.json`
- 冻结报告目录：`../real_ehs_blind_v1/multi/`
- 本规则 dev 设计与回归证据：`dev_eval_labels.csv`、`results_baseline.json`、`results_candidate.json`、`replay_results.json`
