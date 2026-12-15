# 多模型评审：第 546 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round546-kimi / round546b-kimi | `tongji/Kimi-K3.1-Pro` | 800 当前权重不晋升；分支增益需独立验证 |
| round546-deepseek / round546b-deepseek | `deepseek-account/deepseek-flash` | +0.0024 可能为噪声；固定负载复测 |
| round546-minimax / round546b-minimax | `minimax/MiniMax-M4` | 不建议保留；val 选枝机械增益 |
| round546-glm / round546b-glm | `zhipu/glm-5.4` | 可暂留但收益未证；需 bootstrap 区间 |

## 决定

- 800 单模型整体 val 0.5801/0.4512，低于 640 基线，不晋升主模型。
- 小目标 AP 0.3562 高于基线 0.2794，但加入路由后仅 +0.0024，且属于同一 val 选枝噪声量级。
- 与先前 YOLO26l TTA +0.001 否决标准保持一致，运行时移除 800 分支。
- 保留 800 研究脚本、指标和报告；未来若有独立数据或明确假设再复验。
