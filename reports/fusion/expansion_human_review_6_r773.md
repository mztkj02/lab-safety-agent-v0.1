# 扩展池未决6条人工裁决（Q1–Q6；r773）

- 图：`expansion_human_review_6_r773.png`；Q1–Q5为共识流程未决，Q6为最后13张新增阳性（未共识）。

| 编码 | sample | 未决原因/分歧 | 用户裁定 |
|---|---|---|---|
| Q1 | risk_066 | Qwen partial[reagent]；DeepSeek partial[reagent]；GLM yes[reagent]。争点：标签严重污损/撕裂但主名称仍可读，“破损”是否独立算yes。 | 待填 |
| Q2 | risk_104 | Qwen yes[ppe]；DeepSeek yes[ppe]；GLM partial[ppe]。争点：白大褂+护目镜、裸手操作玻璃器皿，是否属006式豁免。 | 待填 |
| Q3 | commons_095 | Qwen no[]；DeepSeek yes[ppe]；GLM partial[ppe]。争点：白大褂+裸手、无护目镜，动手操作；是否算PPE缺失。 | 待填 |
| Q4 | commons_112 | Qwen no[]；DeepSeek yes[ppe]；GLM partial[ppe]。争点：白大褂+裸手操作烧瓶，无护目镜；是否算PPE缺失。 | 待填 |
| Q5 | risk_164 | DeepSeek partial[ppe]；GLM partial[ppe]；Qwen第三票 yes[ppe]。争点：白大褂+手套移液、无护目镜；是否算PPE缺失/是否006式例外。 | 待填 |
| Q6 | risk_210 | 仅Lead首筛partial[ppe]（低置信）；尚未三裁判。争点：生物安全柜内操作，蓝长袖+手套，是否缺实验服/护目镜；是否教学实验场景。 | 待填 |

- 用户裁定后：Q1–Q5补齐扩展共识（gold/human定稿）；Q6按其裁定作为扩展gold/人审；更新holdout53；旧报告保留。
- 非验收；不对外。
