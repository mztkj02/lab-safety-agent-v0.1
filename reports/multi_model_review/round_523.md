# 多模型评审：第 523 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round523-kimi | `tongji/Kimi-K3.1-Pro` | TTA 健康但应收敛；冻结配置，优先独立安全双标 |
| round523-deepseek | `deepseek-account/deepseek-flash` | 边际递减；val 反复选型有过拟合风险；停加分支 |
| round523-minimax | `minimax/MiniMax-M4` | 重做 TTA 后风险阈值复评；做分支消融；统一报告口径 |
| round523-glm | `zhipu/glm-5.4` | TTA 不是达标主路径；优先独立评测、bootstrap CI、小目标数据 |

## 共识

1. 三路 TTA 将干净路由 val 从 0.6955/0.5647 提升到 0.7157/0.5806，收益真实但递减。
2. YOLO26l TTA 仅提升约 0.001，拒绝合理；11 分支 2.61 FPS 仍达标。
3. 最大风险是同一 val 被反复用于选专家、选 TTA 和调阈值，逐渐变成训练信号；TTA 增益尚无独立验证。
4. 下一步停止堆分支，冻结当前配置；推进 222 张候选池人工双标，重做风险阈值复评，并报告小目标与置信区间。

## 口径修复

- `clean_router_with_tta.json`：当前已部署 11 分支配置，val 0.7157/0.5806 与 0.7060/0.5982。
- `clean_router_with_tta_yolol_probe.json`：未部署的 YOLO26l TTA 探针，val 0.7166/0.5822 与 0.7081/0.5996。
- 两者不再混写；探针增益约 0.001，不接入运行时。
