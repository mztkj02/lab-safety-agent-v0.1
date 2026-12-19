# 扩展池共识总账 r769（两批73阳性；限流pending46）

- 阳性73：**gold共识23**（in-scope **9**、out-of-scope **14**）；**人审4**；**pending第三票46**（Qwen第三12、GLM第三34；pair yes15/partial23/no8）。

| 批次 | 筛查 | 阳性 | gold | in-scope gold | out-of-scope gold | 人审 | pending |
|---|---:|---:|---:|---:|---:|---:|---:|
| batch1 | 199 | 23 | 21 | 7 | 14 | 2 | 0 |
| batch2 | 393 | 50 | 2 | 2 | 0 | 2 | 46 |
| **合计** | **592/605** | **73** | **23** | **9** | **14** | **4** | **46** |

## 当前可用的新来源独立test种子
- in-scope gold 9条（batch1: risk_022,049,068,074,044,052,057；batch2: commons_101,167）；4条人审；46 pending待定。**规模仍远不足以做独立验收**。
- 新来源605池与已用数据hash零重叠、未训练；但必须等标注完成+holdout冻结才算独立test；不得拿out-of-scope凑数。
- CSV：`data/real_ehs_expansion_r766/independent_candidates_r769.csv`（73行）；旧报告未改。

## 限制
- AI共识（Kimi事实+3模型/第三复判），非人工双标；限流导致46 pending；仅内部研究；非验收。
