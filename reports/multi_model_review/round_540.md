# 多模型评审：第 540 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round540-kimi | `tongji/Kimi-K3.1-Pro` | 空模板不应 ok；补 index/文件/标注人校验 |
| round540-deepseek | `deepseek-account/deepseek-flash` | complete=false 应失败；非法标签不要计数 |
| round540-minimax | `minimax/MiniMax-M4` | 空标签行绕过查重；annotator 未校验 |
| round540-glm | `zhipu/glm-5.4` | 默认严格，查重前移，校验路径和 index |

## 已修复

- 默认 `ok` 必须同时满足无错误且标注完整；`--allow-incomplete` 用于进度检查。
- index 唯一、文件存在、文件去重对所有行生效。
- 非法标签不计入 counts；risk 类型非法不计入 risk_type_counts。
- risk/abstain 必须填写 annotator。
- 通用 60 张和真实容器 26 张队列可分别校验。
