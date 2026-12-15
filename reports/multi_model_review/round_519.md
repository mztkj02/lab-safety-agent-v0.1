# 多模型评审：第 519 轮

## 派活清单

| 评审员 | 模型 | 结果 |
|---|---|---|
| review-kimi-tongji | `tongji/Kimi-K3.1-Pro` | 数值基本可信；风险 0 漏报不可外推；暂停粗类 TopK |
| review-deepseek | `deepseek-account/deepseek-flash` | 检测可信；风险样本小、标签候选、汇总需可复算；停止粗类路线 |
| review-minimax | `minimax/MiniMax-M4` | test 缺 PPE/安全设施 GT；0 漏报实为高召回高误报；不继续粗类 |
| review-glm | `zhipu/glm-5.4` | test 43/90 类有 GT、小目标 AP 0.060；建议独立安全测试集和去循环风险标注 |

`kimi/kimi-k3.1-pro` 现金通道返回 429，已改用同济积分通道完成同一评审。

## 共识

1. 检测 val/test 数字口径可信，但 test 覆盖严重偏置：90 类中 47 类无 GT，PPE/安全设施类全部 0 GT，小目标 AP50:95 仅 0.0603。
2. 风险 20 TP/0 FN/7 FP 只能作为候选集结果：n=43、标签为候选版且含 DeepSeek 教师事实、裁剪规则事后调整；0 漏报的 rule-of-three 95% 上限约 15%。
3. 粗类 TopK 软路由已回退，不再堆阈值或专家分支；全量路由 2.81 FPS 已满足实时要求。
4. 下一步优先级：独立安全测试集、小目标/零覆盖类别、风险误报归因、可复现 CI。

## 本轮落地

- 新增 test 覆盖审计：`reports/rfdetr_ab/test_coverage_audit.json`
- 新增风险 bootstrap CI 与 rule-of-three 上限：`reports/risk_parallel/focused_ds_integrated_all_v4/metrics_with_ci.json`
- 风险报告同时保留未裁剪与裁剪后指标，禁止只报 0 漏报。
