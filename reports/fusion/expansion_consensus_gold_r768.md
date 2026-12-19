# 扩展池23阳性·三模型共识结果 r768（AI共识，非人工gold）

- 3裁判：Qwen3.8-Flash / DeepSeek-V4.1-Flash / GLM-5.4；基于Kimi首筛证据facts（verdict剥离）；两票一致→第三模型复判→一致金标，否则人审。
- **金标候选 21/23；转人审 2/23**（risk_066、risk_104：第三模型复判与两票不一致）。
- 金标状态：{'no': 6, 'partial': 11, 'yes': 4}；其中 **in-scope 7 / out-of-scope 14**；out-of-scope多为清理队/舞台/历史照/产品静物。
- 金标 yes：[('risk_022', 'flammable_near_heat', 'in-scope'), ('risk_049', 'reagent_management', 'in-scope'), ('risk_068', 'reagent_management', 'in-scope'), ('risk_074', 'ppe_missing', 'in-scope')]
- 金标 partial：[('incident_018', 'ppe_missing', 'oos'), ('incident_048', 'ppe_missing', 'oos'), ('incident_049', 'ppe_missing', 'oos'), ('incident_058', 'food_or_drink', 'oos'), ('incident_059', 'food_or_drink', 'oos'), ('risk_044', 'reagent_management', 'in-scope'), ('risk_050', 'reagent_management', 'oos'), ('risk_052', 'reagent_management', 'in-scope'), ('risk_053', 'reagent_management', 'oos'), ('risk_057', 'reagent_management', 'in-scope'), ('risk_101', 'ppe_missing', 'oos')]

## 人审2条（第三模型不同意pair）
| ID | 两票结论 | 第三模型复判 | 争点 |
|---|---|---|---|
| risk_066 | partial ['reagent_management'] | yes ['reagent_management'] | 近景带盖琥珀色Rhodamine B试剂瓶，纸标签大面积污渍、磨损且下缘撕裂，属近看清晰可见的标签破损；容器为明确的非普通试剂瓶，满足2A『标签缺失/破损/不可辨』中的『破损』条件。2A将『破损』与『不可辨』并列为独立触发条件，主化学名仍可读并不否定破损事实，故按规则原文判yes |
| risk_104 | yes ['ppe_missing'] | partial ['ppe_missing'] | 三名学生穿白大褂并戴透明护目镜，在化学实验课中徒手持试管/操作玻璃器皿，手套缺失可见。但用户r746对ppe_missing的补充口径明确『006式(白大褂+持试管、无护目镜/手套)=正常』；本图中持试管学生恰属该模式（且多戴护目镜），不能据此判yes。仅『操作玻璃器皿』者是否超 |

## 边界
- **AI共识金标（用户r761流程），非人工双标**；这是扩展池23条Kimi初筛阳性，非随机抽样；out-of-scope不计入范围内阳性；2条待用户/人审；尚未冻结独立test（505? 605池内，已筛199=21金标+2人审+176 Kimi no）。
- 不用于验收/mAP宣称；旧数据/gold/snapshot未改。
- 产物：expansion_judge_*、expansion_rejudge_*、expansion_judges_premerge_r768.json、本报告、`data/real_ehs_expansion_r766/consensus_labels_r768.csv`。
