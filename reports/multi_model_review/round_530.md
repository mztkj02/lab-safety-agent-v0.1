# 多模型评审：第 530 轮

| 评审员 | 模型 | 结论 |
|---|---|---|
| round530-kimi | `tongji/Kimi-K3.1-Pro` | 不安全；同图同规则可能对应不同对象/位置，会折叠独立风险 |
| round530-deepseek | `deepseek-account/deepseek-flash` | 有条件安全；空 rule_id 可能误并，且会丢证据 |
| round530-minimax | `minimax/MiniMax-M4` | 键缺 location；应合并证据而非保留最高分 |
| round530-glm | `zhipu/glm-5.4` | temporal fusion 已去重；新逻辑边际作用只剩跨位置误并 |

## 决定

- 回退 `_dedupe_findings`，不新增跨位置去重。
- 保留 `_temporal_fuse` 原有 `(risk_type, location, rule_id)` 逻辑。
- 若未来确需合并，必须保留 location/bbox、证据链、冲突标记和来源，不得只留最高置信度。
- 回退后全量 677 passed。
