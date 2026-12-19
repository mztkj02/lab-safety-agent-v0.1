# 扩展池共识总账 r771（两批73阳性；全部复判完成）

- **gold共识68**（in-scope **47**、out-of-scope **21**）；**人审5**；pending0。
- 金标状态：{'no': 14, 'partial': 35, 'yes': 19}；**in-scope金标状态：{'yes': 19, 'partial': 25, 'no': 3}**；in-scope yes类型：{'flammable_near_heat': 1, 'reagent_management': 3, 'ppe_missing': 15}。

| 批次 | 筛查 | 阳性 | gold | in-scope gold | out-of-scope gold | 人审 | pending |
|---|---:|---:|---:|---:|---:|---:|---:|
| batch1 | 199 | 23 | 21 | 7 | 14 | 2 | 0 |
| batch2 | 393 | 50 | 47 | 40 | 7 | 3 | 0 |
| **合计** | **592/605** | **73** | **68** | **47** | **21** | **5** | **0** |

## in-scope gold 47 = 新来源独立test候选种子
- batch1 7：risk_022(heat),risk_049,068(reagent),risk_074(PPE),risk_044,052,057(reagent partial)
- batch2 40：yes15 + partial22 + no3? 见CSV；主体为PPE/试剂（commons_093/099/100/109/115/308/311/312/334/356/045/047/170、risk_110/111等）+ partial。
- 人审5：risk_066、risk_104（batch1）；commons_095、commons_112、risk_164（batch2）。
- **仍非验收**：in-scope gold仅47，且来自高危主题筛选阳性（非随机），偏PPE/试剂；独立holdout尚未冻结；无独立mAP/漏报证据。
- 第三方模型替换审计：GLM第三票34条因zhipu 429→MiniMax M3.1 Flash(CommandCode)替代；Qwen第三票12条Qwen3.8-Flash重试成功；DeepSeek第三票2条deepseek-account。详见batch2 report。
