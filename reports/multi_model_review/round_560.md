# 多模型评审：第 560 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round560-kimi | `tongji/Kimi-K3.1-Pro` | 回退合理；唯一正例丢失，代价过高 |
| round560-deepseek | `deepseek-account/deepseek-flash` | 少量降噪不划算；n=42 不足以定型 |
| round560-minimax | `minimax/MiniMax-M4` | 误报减少伴随弃权增加，是转移不是改善 |
| round560-glm | `zhipu/glm-5.4` | 应做人物可见性归因，不整类门控 |

## 结论

- 42 张冒烟仅 1 个 PPE 正例，无法统计证明门控有效。
- 门控后正常误报 68.6%→60%，但 PPE TP 1→0、样本漏报 40%→60%、Macro F1 0.273→0.25。
- 已回退门控，保留原链路；全量 684 passed。
- 下一步只做 PPE 误报归因和人工标签回收，不再据冒烟集调模型。
