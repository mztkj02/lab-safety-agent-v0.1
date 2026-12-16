# 多模型评审：第 567 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round567-kimi | `tongji/Kimi-K3.1-Pro` | 剔除中庭/楼外景/暗走廊/编号图示 |
| round567-deepseek | `deepseek-account/deepseek-flash` | C004/C007/C013 非实验场景；多张老照 |
| round567-minimax | `minimax/MiniMax-M4` | CLIP 仍漏检地窖；C001 带水印 |
| round567-glm | `zhipu/glm-5.4` | 后续批次还有水彩、武器图、NIOSH 示意图 |

## 已处理

- CLIP 阈值收紧为 lab≥0.55、bad≤0.35。
- 标题过滤增加 watercolour、schematic、diagram、internals、DPLA、Wellcome、book page。
- 人工排除中庭、暗隧道、老照片、带水印图共 7 张。
- 候选从 183 降至 147；首批 C001–C024 已重发。
