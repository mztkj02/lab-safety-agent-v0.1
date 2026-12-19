# 扩展池 Kimi 首筛协议 r769（AI first-pass, not gold）

输入：`data/real_ehs_expansion_r766/manifest.json`（items: group, file, query, license, title, page...）。
每图必须 `read_image` 原图（file路径）；若 read_image 因扩展名/格式拒绝：用 `D:\XHHinfo\tmp\lab_fix_r769\<stem>.png`（已预转真PNG；mapping见 `D:\XHHinfo\tmp\lab_fix_r769\mapping.json`）；若仍失败记录 note，不瞎猜。

对每图输出（JSON per_image 数组）：
- sample_id：file stem（如 commons_034 / risk_074）
- file, query, license（来自manifest）
- core7_status：`yes` / `partial` / `no`
- core7_risk_types：仅用户7类子集 `ppe_missing, reagent_management, flammable_near_heat, food_or_drink, spill_or_obstruction, packaging_damage, container_bulging`（[] 表示无）
- extended_risk_types：仅r761扩展7类子集 `power_strip_or_plug, cable_management, chemical_container_storage, oil_container_storage, dirty_floor, gas_cylinder_label_wear, open_liquid_container`（[] 无）
- nonrisk_observation：`pure_obstruction` / `clutter_or_housekeeping` / `other_out_of_scope` 简述 / `none`
- active_heat：`yes` / `no` / `unclear`
- safety_relevant：bool（任一核心/扩展危害或明确不安全线索；仅用于扩展池筛选）
- evidence：2–3句可见事实（避免直接写结论标签）
- confidence：high/med/low
- notes：灰区/out-of-scope理由/看不清

## 口径（用户 r746 + r761）
- 范围：**教学/实验动手场景**。若明显是专业危化清理队/工业事故响应、舞台表演、历史插画/老照片、产品式静物 → 仍可记录可见危害，但标 `out_of_scope` 理由，范围阳性不要外推（scope边缘→partial）。
- PPE：动手三件套（手套+护目镜+实验服）；006式（白大褂+持试管、无护目镜/手套）算正常；visitor豁免；非动手/仅站立不判missing。
- reagent：近看清晰标签缺失/破损/不可辨且非普通玻璃器皿/教学展示；远距/柜内看不清→partial（人审灰区）。
- active heat：明火/通电加热/发热指示/刚熄≤15s + 独立明确易燃物同台≤50cm无隔挡；仅普通纸/距离未实测→partial。
- food：已开封/食用/暴露；密封不算；食品在试剂柜→reagent_management。
- spill：可见液体滩/泄漏 AND 明确阻挡通道/出口；纯阻挡无液体不算core7；陈旧干渍→partial。
- packaging：破裂+屏障破坏/内容暴露；胀袋→container_bulging；bulging需明显鼓胀/严重变形。
- 扩展：r761七类算扩展风险；pure_obstruction仅观察不计risk；clutter除外。
- yes=清晰≥1核心类；partial=不确定/远距/遮挡/scope边缘；no=不满足。
- 仅AI首筛，**非gold、非人工、非验收**；绝不编造。

## 输出文件（只写分配给你的2个文件）
`reports/fusion/expansion_audit_<tag>_r769.json`：{schema, reviewer:"kimi-k3.1-pro", role:"expansion_first_screen_<tag>", ai_first_screen_not_gold:true, task:"task-id", selection, n, per_image:[...], summary:{reviewed, core7_status_counts, core7_yes_ids, core7_partial_ids, extended_positive_count, safety_relevant_count, active_yes_count}}。
同名 `.md`：简短表+阳性列表+限制。
