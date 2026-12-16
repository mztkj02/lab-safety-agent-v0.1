# 多模型评审：第 549 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round549-kimi | `tongji/Kimi-K3.1-Pro` | 0 漏报和 F1 有小样本支持；10.3% 口径错误 |
| round549-deepseek | `deepseek-account/deepseek-flash` | 10.3% 是弃权率；正常误报实际 0% |
| round549-minimax | `minimax/MiniMax-M4` | 不可当达标；23 风险样本 0 漏报上限约 13% |
| round549-glm | `zhipu/glm-5.4` | 正常样本仅 6 张；精确率才是真短板 |

## 更正

- `metrics_v4_adjudicated.json` 中 `false_positive_rate_on_normal=0.0`（0/6）。
- `0.1034` 是 `abstain_rate`（3/29），不是正常误报率。
- 条件漏报 0% 基于 23 张风险样本，rule-of-three 95% 上限约 13%，不能证明 ≤5%。
- Macro F1 0.8437，95% CI 0.7043–0.9267；8 条 FP 落在风险样本上，宏 Precision 0.7454。
- 通用队列 43/60 已标，容器队列 0/26；evaluation_ready=false。
