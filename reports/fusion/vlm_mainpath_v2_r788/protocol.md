# VLM主路 v2 盲评 r788（holdout r785 全71；Kimi K3.1 Pro；3路 24/24/23）

背景：v1盲评保守漏报21/31=67.7%；漏因=过多abstain（保守口径算漏）、旧r746包装口径过严、多标签漏、reagent no过多。本v2按用户r783最新裁定与原r746/r773/r778/r781合并口径重评。**盲评：只读自己roster+原图+本协议；不许读holdout manifest/gold/任何旧预测/其他part。**
若某图读不了（扩展名与编码不符），可使用 `reports/fusion/vlm_mainpath_baseline_r787/tmp_png/<sample_id>.png` 同图副本。

## 必须逐类型检查（checklist；允许多标签！）
对每张图依次问自己以下几类，有任何一类成立就列入 `predicted_risk_types`（可多个）：
1. **reagent_management**：仅指**储存**的试剂瓶/试剂柜/货架：标签缺失、不可读/模糊、污染破损；或储存明显错误。**实验进行中的玻璃器皿无标签不算**（r781）；“在用/连接中储液瓶”模糊→若确实储存标识不可辨可partial。
2. **packaging_damage**：**破裂/碎裂/缺口/裂纹的玻璃器皿、烧杯、锥形瓶、试剂瓶、温度计、包装容器** → partial或yes；**即使容器是空的、没有内容暴露，也算partial packaging**（r783 P1/P3用户裁定）；破温度计/汞瓶若同时有汞珠/液体，可同时标 spill+packaging。
3. **spill_or_obstruction**：可见液渍/湿滩/液滴/金属汞珠/正在泄漏/洒漏 → partial或yes；**不再要求堵住通道/出口**（r783 S1–S5用户裁定：可见汞珠/液渍即partial spill）；只有真正堵通道才加obstruction。
4. **flammable_near_heat**：活动明火/热板/加热套/酒精灯等热源附近有纸张/塑料/易燃液体/包装等独立可燃物；距离不确定→partial。
5. **food_or_drink**：只算已开封/正在食用/暴露的食品饮料；餐具杯盘/水槽边杯子本身不算（r783 F1/F2 no）；实验区食品灰区→如你认为存在，可列但auto=false。
6. **container_bulging**：容器鼓胀/膨胀（覆盖缺口）→如存在，列但auto=false。
7. **ppe_missing**：默认豁免r773，**一律不报**。

## 输出与auto语义（重要）
- `auto_decision_allowed=true` 只要你能指出**任一核心风险类型**（含partial、证据略弱/置信中等）→ 自动候选告警（可人审复核）。**不要因为“partial/需要复核”就设false**。
- `auto_decision_allowed=false` 仅用于：仅覆盖缺口(food_or_drink/container_bulging)或确实无法判断（图不可读/严重遮挡）。
- 无任何核心风险→`predicted_risk_types=[]`, auto=true, status=no。
- `prediction_status`: yes（证据明确）/ partial（有可见证据但不完全确定）/ no / abstain（仅auto=false时）。
- 多标签：能成立就都列；例如破碎汞温度计=packaging_damage+spill_or_obstruction。
- 每图JSON: {"sample_id","predicted_risk_types":[...],"auto_decision_allowed":true/false,"prediction_status":"yes|partial|no|abstain","confidence":0-1,"evidence":"简短画面依据","per_type_checks":{"packaging_damage":"...","spill_or_obstruction":"...","reagent_management":"...","flammable_near_heat":"..."}}。
- 整份: {"reviewer":"Kimi K3.1 Pro (Kimi Code)","role":"vlm_mainpath_v2_r788","part":N,"n":N,"items":[...],"limits":["blind VLM direct risk rubric v2; not full pipeline; not gold"]}。
- 先自检n、唯一ID；写 `partN_predictions_v2.json`；不commit；3路各24/24/23张，尽快交。
