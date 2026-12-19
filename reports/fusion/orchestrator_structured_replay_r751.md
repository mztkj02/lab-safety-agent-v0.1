# Shadow orchestrator × Kimi结构化证据回放（48槽/37帧；post-hoc dev shadow）

- **Shadow only / post-hoc dev AI evidence；非人工金标、非FPR/召回、非真实视频、非验收、未接默认。**
- 输入：`kimi_a4_structured_fields_r750.json`（dev 20槽/15帧；sha256 `0b220bf7ce97…`）+ `kimi_normal30_structured_fields_r751.json`（normal30 28槽/22帧；sha256 `de2058e56d42…`）；policy hash `b3a9d448a605129d2bce01e4d7e576893cb5f059e8c70a0daf3e22220009ea3e` (expected match=True)。

## 1. 汇总
- **槽48：risk_candidate 6 / human_review 16 / suppressed 26**；参考 {'suppressed': 26, 'human_review': 16, 'risk_candidate': 6}；槽级一致 **48/48**。
- 帧37：与同优先级参考rollup一致 **37/37**；human_review_queue=16；alerts_triggered=0（静态单帧，防抖不触发）；ledger records=37，verify=True。

## 2. 分数据集

| 数据集 | 槽 | 帧 | 槽决策 risk/human/suppressed | 槽参考 | 槽一致 | 帧决策 | 参考rollup | 帧一致 | human_queue | alerts |
|---|---:|---:|---|---|---:|---|---|---:|---:|---:|
| dev20 | 20 | 15 | 2/9/9 | {'suppressed': 9, 'human_review': 9, 'risk_candidate': 2} | 20/20 | {'human_review': 9, 'suppressed': 5, 'risk_candidate': 1} | {'human_review': 9, 'suppressed': 5, 'risk_candidate': 1} | 15/15 | 9 | 0 |
| normal30 | 28 | 22 | 4/7/17 | {'human_review': 7, 'suppressed': 17, 'risk_candidate': 4} | 28/28 | {'human_review': 7, 'risk_candidate': 3, 'suppressed': 12} | {'human_review': 7, 'risk_candidate': 3, 'suppressed': 12} | 22/22 | 7 | 0 |

## 3. 帧级不一致（解释）


## 4. 解读/边界
- 槽级：gate读Kimi结构化字段的决策与Kimi视觉参考48/48一致（dev20 20/20 + normal30 28/28，均与各自报告一致）；orchestrator端到端保留该候选决策。
- 帧级：orchestrator按`human_review > risk_candidate > suppressed`汇总；同一帧只要有一个槽需要人审，整帧就落human_review（保守）。因此混合帧（如pos_a4 ehs003、normal30 035）的帧决策与“只要任一risk就算risk”的参考口径不同；这是策略选择，不是错报/漏报证据。
- 静帧每sample一帧：无heat_observation时序、不伪造15s窗口；无连续帧→debounce不触发；防抖/热时序由43+17单测覆盖。
- 所有结果仅证明组件连通与AI证据一致性；**非准确率/FPR/召回/独立test/验收**；同dev post-hoc AI非gold；不改默认/blind。
