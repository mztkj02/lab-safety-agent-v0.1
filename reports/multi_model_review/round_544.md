# 多模型评审：第 544 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round544-kimi | `tongji/Kimi-K3.1-Pro` | 否决合理；不再盲试 soup |
| round544-deepseek | `deepseek-account/deepseek-flash` | 补低 AP/小目标数据，冻结模型 |
| round544-minimax | `minimax/MiniMax-M4` | 同源分支平均多样性低，收益重叠 |
| round544-glm | `zhipu/glm-5.4` | 小目标最弱；soup 多样性不足 |

## 结论

- soup val 0.5222/0.4127，低于 YOLO 基线 0.5394/0.4257，双指标下降，否决。
- 三模型同源、仅差百余张图，权重平均缺乏多样性；不再继续盲试。
- 检测配置保持冻结；下一步优先小目标与安全类独立数据。
- 修正 soup 报告 model 元数据，避免误标为基线。
