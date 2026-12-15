# 多模型评审：第 538 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round538-kimi | `tongji/Kimi-K3.1-Pro` | 停止 Chem25；完成安全双标和误报归因 |
| round538-deepseek | `deepseek-account/deepseek-flash` | 不追总 mAP，转风险端到端验收 |
| round538-minimax | `minimax/MiniMax-M4` | 只做安全双标；用 CI 上界报告漏报 |
| round538-glm | `zhipu/glm-5.4` | 至多邮件作者；冻结模型做安全集评测 |

## 共识

- Chem25 的 Figshare 403、CORS 520、Mendeley 空 API 连续失败，停止继续找。
- 外部扩量路线已多次无收益，瓶颈是安全类 GT 与小目标，不是再多一个通用数据集。
- 冻结当前检测配置；test 0.7790 已使用，不再据此调参。
- 下一轮集中完成 60 张安全集双标、#9 仲裁、鼓胀正例/硬负例和误报归因。
- 验收报告增加逐类覆盖、置信区间和风险端到端指标；不改动用户设定的 90% 目标。
