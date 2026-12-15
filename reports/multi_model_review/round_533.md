# 多模型评审：第 533 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round533-kimi | `tongji/Kimi-K3.1-Pro` | abstain 排除安全但须报覆盖率；other 不进白名单 |
| round533-deepseek | `deepseek-account/deepseek-flash` | other 应拆具名风险；4 张试点无有效阳性 |
| round533-minimax | `minimax/MiniMax-M4` | 保留 abstain 样本系统输出；other 作未覆盖桶 |
| round533-glm | `zhipu/glm-5.4` | 修 pilot 标签派生；补包装完整性感知；other 不计 abstain |

## 已落实

- abstain 标签仍排除出风险/正常指标分母，但新增 ID、系统阳性样本数、阳性结论数和无效预测统计。
- Markdown 增加“不可判定标签”列和 ID/阳性说明。
- `missing_rate` 分母改为 evaluated_samples，与 failure/invalid 口径一致。
- `other` 不进入共享白名单；后续拆为“无菌屏障破损/包装异常/容器鼓胀”等具名风险。
- 试点 4 张仅完成推理，系统未识别 3 张 other 风险；不得宣称评测通过。
