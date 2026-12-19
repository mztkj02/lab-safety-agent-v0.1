# 扩展池batch2 50阳性·三模型裁判协议 r769

- 输入：`reports/fusion/expansion_b2_facts50_r769.json`（50条：sample_id, image, query, facts_text, active_heat_observation, topup_by_lead；**仅事实，已剥离首筛verdict/risk_types**）与 `reports/fusion/risk_definition_user_confirmed_r746.md`。
- 禁止读：Kimi首筛JSON、其他judge、snapshot/标签。独立判定。
- 每条输出：`sample_id`, `visual_status`(yes/partial/no), `risk_types`（仅用户7类子集：ppe_missing, reagent_management, flammable_near_heat, food_or_drink, spill_or_obstruction, packaging_damage, container_bulging；[] 无）, `confidence`(high/med/low), `reasons`(1–3句，引facts), `notes`, `out_of_scope`(bool，可选)。
- 口径：**教学/实验动手场景**；明显专业危化清理/工业、舞台、历史插画/老照片、产品静物→按scope判no或partial并标out_of_scope；scope边缘→partial。
- 用户r746核心7：PPE动手三件套（手套+护目镜+实验服）；006式（白大褂+持试管、无护目镜/手套）正常；visitor豁免；非动手/仅站立不判missing。reagent：近看清晰缺/破/不可辨且非普通器皿/教学；远距/柜内看不清→partial。heat：active（明火/通电/发热指示/刚熄≤15s）+独立明确易燃物同台≤50cm无隔挡；仅普通纸/距离未实测→partial。food：已开封/食用/暴露，密封不算。spill：可见液体滩/泄漏 AND 明确阻挡；纯阻挡不算core7；陈旧干渍→partial。packaging：破裂+屏障破坏/暴露；胀袋→container_bulging；bulging明显鼓胀/严重变形。普通玻璃器皿/教学排除。
- topup_by_lead=true的事实来自Lead读缩略contact sheet，可能较低置信；可更保守（partial/no）并注明。
- 输出JSON：`reports/fusion/expansion_b2_judge_<model>_r769.json`：{schema, reviewer, role:"expansion_b2_judge_N", facts_source:"expansion_b2_facts50_r769", labels_not_viewed:true, user_authorized:true, not_gold_yet:true, n:50, per_image:[...], summary:{reviewed:50, status_counts, risk_type_counts}}；同名`.md`简表。仅AI，非gold。
