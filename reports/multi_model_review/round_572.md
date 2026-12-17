# 多模型评审：第 572 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round572-kimi | `tongji/Kimi-K3.1-Pro` | 方向合理；两条路径需统一化学上下文 |
| round572-deepseek | `deepseek-account/deepseek-flash` | 化学任务手部不可见会误降；非化学手套缺失仍 rejected |
| round572-minimax | `minimax/MiniMax-M4` | 配额失败，无结论 |
| round572-glm | `zhipu/glm-5.4` | warning 跳过复核需防漏报；ppe_zoom 会重复补查 |

## 已修复

- 明确 chemical task type 直接视为化学操作，不要求手部可见。
- Focused PPE prompt 增加 chemical_handling 字段；化学操作缺护目镜仍 confirmed/high。
- warning 状态不计 TP/FP/FN，单列 warning_samples/warning_rate。
- warning 在复核 Agent 中保留，不降 uncertain；规则审计记录 warning。
- PPE warning 视为已处理，避免 ppe_zoom/ focused 重复补查。
- 相关 213 tests passed。
