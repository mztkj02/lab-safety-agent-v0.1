# 多模型评审：第 520 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round520-kimi | `tongji/Kimi-K3.1-Pro` | 建独立真实正负配对安全集；粗类暂停 |
| round520-deepseek | `deepseek-account/deepseek-flash` | 安全证据不足；预注册阈值、双人盲标；粗类暂停 |
| round520-minimax | `minimax/MiniMax-M4` | 补 PPE/安全设施 GT；误报归因；粗类暂停 |
| round520-glm | `zhipu/glm-5.4` | 风险集扩到 ≥60 独立正例；小目标专项；粗类暂停 |

## 共识

1. 当前 test 0.7790 由玻璃器皿主导，90 类中 47 类无 GT，12 个 PPE/安全设施类全部无 GT，小目标 AP50:95 仅 0.0603。
2. focused 风险 0 漏报仅限 43 张同源教师标签候选集，rule-of-three 95% 上限约 15%，不能外推。
3. 粗类 TopK 软路由最佳 0.6510/0.5298，低于全量专家路由 0.6955/0.5647，且对提案阈值敏感，暂停。
4. 下一轮优先级：独立安全测试集 → 误报归因 → 小目标/长尾。

## 下一轮执行门槛

- 安全集必须独立于 train/val/test 和现有 43 张风险评测集。
- 覆盖 12 个安全类：gloves、goggles、lab_coat、face_shield、respirator、fire_extinguisher、fire_blanket、eyewash、safety_shower、first_aid_kit、fume_hood、sharps_container。
- 风险正例 ≥60 张，正常样本另计；关键样本双人盲标。
- 阈值与裁剪规则在评测前冻结，只评不调。
- 报告逐类召回、条件漏报、正常误报、bootstrap CI、告警负担和时延。
