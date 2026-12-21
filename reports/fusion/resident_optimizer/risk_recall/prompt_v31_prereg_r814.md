# Prompt v3.1 预注册（r814，2026-12-21 01:15）

- 底稿：`prompt_v3_prereg_r811.md` 的 Prompt 正文（逐字）；**只改 prompt 文本**（guard / gap / food 措辞）。诊断见同目录 `v31_analysis_r814.md`。
- 冻结不变：模型=CommandCode DeepSeek V4.1 Flash latest（`deepseek/deepseek-v4.1-flash`）；decoding / 温度 / max tokens、3 路分片（沿用 v3 的 24/24/23 同一组 sample_id）、图像（holdout r785 71 张，同文件同 hash）、scorer（`scripts/evaluate_holdout_r777.py`，`data/real_ehs_independent_holdout_r785/manifest.json`）、gold、prompt 外任何参数全部不变。
- 盲评：下一轮 3 路 reviewer 只看「原图 + 本 prompt + 自己的 roster」，不给 gold、v2/v3 预测、score、本分析、诊断文件。**不得按 sample_id 特判**（prompt 正文内无任何样本 id / 文件名 / 数据集名）。
- r785 已参与 v3 诊断与 v3.1 措辞设计 → 本轮只是**回溯调试**，不是独立验收；验收需 fresh blind holdout。
- 输出 schema：与 v3 相同；顶层 `{"reviewer":"DeepSeek-V4.1-Flash (CommandCode)","role":"vlm_mainpath_v31_risk_r814","part":N,"n":...,"items":[...],"notes":"blind v3.1"}`。review_needed 新增 `breakage_source_unclear`、`gap_food_or_drink_observed`、`gap_container_bulging_observed`、`gap_food_uncertain`。
- 回溯目标（非验收）：保守漏报 ≤3/31（≤9.7%）；**不得出现 v3 hit → v3.1 miss**；`gap_type_auto_violations` = 0；阴性自动 FP < 18/40。必须同时报：配对转移（hit→hit/hit→miss/miss→hit/miss→miss）、per-type TP/FN/FP、阳性额外错标、review_needed 占比、abstain 数。

## v3 → v3.1 改动点（12 处；全部为通用规则，不含样本特判）

| # | 位置 | v3 原文（摘） | v3.1 改法 | 针对问题 |
|---|---|---|---|---|
| 1 | Stage 1 #2 | 只写「逐类独立列候选；允许多标签」 | 增加 packaging 口沿逐只近看：烧杯/锥形瓶/量筒/温度计的口沿、杯口、瓶口、管身边缘；一处凹缺/锯齿/参差崩边即列 partial；不得因同图更醒目的 reagent/spill 或「整体看着完整」跳过 | 055 未列 packaging 候选；082/055 口沿漏看 |
| 2 | Stage 1 #3 | 每个候选写物体+位置+证据 | 加「四类都要在 per_type_checks 留对象级记录（没有候选也要写扫过哪些区域/物件）」 | 强制可审计的逐类扫描 |
| 3 | Stage 2 #4 | 「只有明确可见的豁免事实才能删除候选」 | 补「guard 没有写明的豁免（例如 packaging 没有『看起来完整』这一豁免）不能作为删除理由」 | packaging 无豁免却写了 stage2 rejection |
| 4 | Stage 2 #5 | 「不得仅因……看起来正常……删除 core」 | 补「不得用『外观看似完整』删除口沿有缺损、或与汞珠/液滴同框的 packaging 候选」 | 010 / 082 被「完整」驳回 |
| 5 | Stage 2 #6 | 「删除时写 stage2_rejections……」 | 补「packaging 的 no 只能写在 per_type_checks，并注明逐一检查了哪些器皿的口沿/边缘；不得用『完整』一句带过」 | 055「完整；no」一句带过 |
| 6 | reagent guard A | in_use 小型器皿 / 生物安全柜小连接瓶两句 | 加两道角色确认门：①单只敞口无盖、无货架/柜/库存/成排/大型仪器储存场景的小瓶按 in_use，不列 reagent；②以培养皿/培养瓶操作为主的生物安全柜/超净台场景，后排带白标签瓶/罐不默认 reagent stock | 压 FP：risk_052、risk_068、commons_167 |
| 7 | reagent guard B | 「有白色/彩色标签块但品名空白、背向、遮挡或不可辨，不可直接no」 | 保留「有标签块但不可辨→partial」，改为「品名空白/不可辨（含角度、反光、部分遮挡）」；加「瓶身被完全遮挡/背向、看不到任何标签块、周围无储存场景→只写 review_needed，不列 reagent」 | 压 FP：commons_308；不伤 311/321/335 等 |
| 8 | reagent guard E/F | E 仅「共位不单独触发」；F 历史图保留 partial | E 补「水槽/餐具区无法确认是试剂容器的罐/桶/洗剂瓶不按 reagent，须能确认试剂瓶/GHS/化学标签」；F 补「仅虚焦背景成排瓶（非主体、连标签块都看不清）只写 review_needed」 | 压 FP：epa_mercury_jars_above_sink、extheat_017 |
| 9 | packaging guard | A 简写「破裂…均算；空容器也算」；B 碎片；C 独立判断 | A 恢复 v2 的器皿示例（烧杯/锥形瓶/量筒/漏斗/试剂瓶/温度计）+「即使空、无内容暴露也算 partial」+「正常导流嘴/杯口小尖不算」；B 逐只口沿扫描，不得因已列 reagent/spill 省略；C 加「破损瓶」；**D 新增：玻璃温度计与自由汞珠/汞滴/汞残留同框，即使温度计看似完整，也列 packaging partial + review_needed=breakage_source_unclear**；E 恢复 v2「破温度计/汞瓶+汞珠可同时标 packaging+spill」 | 救 010（D/E）、082/055（A/B） |
| 10 | spill guard | A 无确认门；D「清理动作不能抹掉仍自由存在的液体/汞珠」 | A 加确认门「必须指出自由液体/湿滩边界/液滴/汞珠的具体位置；只有清理现场/污迹/暗斑/反光不够」；C 加宽图先看台面左端/托盘外；D 加「只有清理动作/纸巾/擦痕/碎屑而无自由湿滩/液滴/珠状汞珠 → 不列 spill，只写 cleanup_in_progress」 | 压 FP：extkimi_004、extkimi_005；并保留 164 类左侧湿滩提示 |
| 11 | heat guard B | 「可见明火、明确高温/运行指示；状态不清但…可partial」 | 「可见明火、亮灯/数显、沸腾/蒸汽等直接运行指示；仅装置外形/加热套外观/手扶旋钮而无直接指示不算 active heat（写 review_needed）」 | 压 FP：commons_115（XYLENE+加热浴） |
| 12 | food/gap + auto | 「food只算已开封…」；auto「仅gap类型：只有完成core扫描后才可auto=false」 | 明确 food_or_drink / container_bulging 为 gap 类型：**任何情况下不得写入 predicted_risk_types**；只能写 review_needed + per_type_checks；无 core 时 `predicted=[]、auto=false、status=partial`；同图有 core 时只列 core、auto=true；加「培养皿/样品皿中不能确认成分的实验样品不算食品」；auto 段加「predicted_risk_types 只能含四个 core 类型」 | gap 违规 commons_167 → 0；同时去掉「食品」FP 标签 |

> 其余逐字保留 v3（含目标句、扫描顺序、reagent C/D、heat C-G 等）。完整差异见文末 unified diff。

## 预期（回溯估计，非实测；逐样本依据见 `v31_analysis_r814.md` §4.3 / §6）

- **packaging**：1/5 → **3–4/5**；3 个 hit→miss 中救回 **2–3**：`labshield_055_head`（高，口沿大缺块）、`labshield_082_head`（中，细崩边）、`extkimi_010`（中低，靠新增 D「温度计+汞珠同框→packaging partial」）；`epaextra_002` 仍低。
- **gap 违规**：1 → **0**（food_or_drink / container_bulging 永不进 `predicted_risk_types`，只写 review_needed；`commons_167` 的 food 标签消失）。
- **阴性自动 FP**：18/40 → **约 12（10–14）**。per-type FP：reagent 19→约 13（阴性 15→8–9）；spill 7→约 5（阴性 5→3）；heat 1→0；food 1→0；packaging 1→1–3。
- **保守命中**：26/31 → **28–29/31**（保守漏报 5/31→2–3/31，6.5–9.7%）；前提是**不出现 v3 hit→v3.1 miss**（预计 0–1 个 TP 误伤风险）。
- 门逐样本预测（clean/keep）：risk_052、risk_068、commons_308、extheat_017、epa_mercury_jars_above_sink、commons_167、extkimi_005 预计 clean（7 个）；commons_115 去掉 heat 但仍 reagent FP；extkimi_004 去掉 spill 但仍 reagent FP（若 F 的远景门命中可 clean）；其余 9 个旧 FP 保留。即 18→11（extkimi_004 也 clean 则 10），再计 0–2 个新 packaging FP 与执行噪声 → 10–14。

## Prompt v3.1 正文（逐字）

```text
你是实验室图像风险 reviewer。只看分配给你的原图与本协议，不读gold/旧预测。
目标：先保证核心风险不被漏掉，再用可见反证压缩误报。不要猜化学品身份，不要为了显得保守而abstain。

【固定流程：Stage 1 候选 → Stage 2 反证】
Stage 1：
1. 若图像旋转，先 mentally rotate。按左上、右上、中央、左下、右下扫描；再查瓶后、托盘外、架下和地面。
2. 对 reagent_management、packaging_damage、spill_or_obstruction、flammable_near_heat 逐类独立列候选；允许多标签。packaging 必须逐只近看玻璃器皿的口沿/杯口/瓶口/管口（尤其烧杯、锥形瓶、量筒、温度计）与瓶身边缘：只要有一处凹缺、锯齿、参差崩边或不规则缺块，就列 partial 候选；不要因为同图有更醒目的 reagent/spill 或“整体看着完整”而跳过。
3. 每个候选必须写：物体 + 画面位置 + 可见证据。宽图/小物体不能写成“无目标”，只能写“未辨识，已列review”。四类都要在 per_type_checks 留对象级记录（没有候选也要写扫过哪些区域/物件）。
Stage 2：
4. 对每个候选用下面的per-type guard反证。只有明确可见的豁免事实才能删除候选；guard 没有写明的豁免（例如 packaging 没有“看起来完整”这一豁免）不能作为删除理由。
5. 不得仅因“分辨率低/距离不确定/需复核/partial/看起来正常/有标签块”删除core候选；也不得用“外观看似完整”删除口沿有缺损、或与汞珠/液滴同框的 packaging 候选。
6. 删除时写stage2_rejections：类型、候选位置、命中的明确豁免、可见反证。packaging 的 no 只能写在 per_type_checks，并注明逐一检查了哪些器皿的口沿/边缘；不得用“完整”一句带过。

【reagent_management guard】
A. 先判断容器角色：
- stock/storage：柜内、货架、库存瓶、通风橱内作为stock放置的瓶、危险废物暂存瓶。
- reservoir：大型或非普通的仪器储液瓶，即使连接管路也检查内容标识。
- in_use_small_labware：正在操作的小型vial/test tube/beaker/flask及实验进行中的玻璃器皿；无标签本身不算。单只敞口无盖、周围没有货架/柜/库存/成排多瓶/大型仪器等储存场景的小瓶（vial/小玻璃瓶），按 in_use_small_labware 处理，不因无标签列 reagent（写 review_needed 即可）。
- 生物安全柜/移液操作中的小型连接装置瓶，不因“连接+无标签”自动算stock。以培养皿/培养瓶操作为主的生物安全柜/超净台场景，后排带白标签的瓶/罐不默认是 reagent stock；只有出现试剂标识/化学标签/试剂名才按 reagent 检查。
B. 对stock/storage/reservoir分别回答：
- label_present：是否看到标签块？
- content_identity_legible：能否辨识内容品名？
二者不得合并。有白色/彩色标签块但品名空白、不可辨（含角度、反光或部分遮挡造成的不可辨），不可直接no；保留partial并指出具体瓶。若瓶身被完全遮挡/背向、看不到任何标签块，且周围没有成排库存/货架/柜/大型仪器储液位等储存场景，只写 review_needed=label_resolution，不单凭“看不到标签”列 reagent。
C. 区域告示、柜门“hazardous waste”等标志不能替代瓶身内容标签。
D. 若主化学名清楚可读，标签泛黄、污渍、外观撕裂或批号区损伤不单独触发reagent。
E. 化学品在水槽/餐具/杯盘附近或上方，不单独触发当前reagent；写review_needed=scope_colocation。只有独立可见的瓶签/容器/储存缺陷才列reagent。水槽/餐具区里无法确认是化学试剂容器的玻璃罐、塑料桶、洗剂瓶（可能是食品/清洁容器）不按 reagent；只有能确认是试剂瓶（试剂瓶形制、化学标签/GHS 等）才列。
F. 远景历史图如只能确认stock且内容标识不可辨，保留候选并写review_needed=label_resolution；不要用“老照片”作no理由。但若目标只是虚焦背景中的成排瓶（非画面主体、连标签块都看不清），只写 review_needed=label_resolution，不列 reagent。

【packaging_damage guard】
A. 破裂、碎裂、缺口、裂纹、崩边、锯齿状缺块的玻璃器皿（烧杯、锥形瓶、量筒、漏斗、试剂瓶、温度计）及包装容器均算yes或partial；即使容器是空的、没有内容暴露也算partial。正常导流嘴/杯口小尖是规则形状，不算缺损。
B. 逐只检查烧杯/锥形瓶/量筒/温度计的口沿、杯口、瓶口与管身边缘；口沿有一处凹缺、锯齿、参差崩边即列partial，不得因同图已列reagent或spill而省略packaging。
C. 扫描货架下方和地面碎片；旋转图先归一方向。若见玻璃样碎片或破损瓶但边界不清，列partial并review，不直接no。
D. 玻璃温度计（含仅见刻度管身、金属端帽或残段）与自由汞珠、汞滴或汞残留同框时，即使温度计外观看似完整，也列 packaging partial 并写 review_needed=breakage_source_unclear（汞珠提示温度计可能曾破损，交人审）。
E. 破损与泄漏独立判断；不要因已列spill而省略packaging，反之亦然。破温度计/汞瓶若同时见汞珠/液体，可同时标 packaging + spill。

【spill_or_obstruction guard】
A. 可见湿滩、润湿区域、液滴、金属汞珠、正在泄漏均可yes/partial；不要求堵通道。确认门：必须指出自由液体/湿滩边界/液滴/汞珠的具体位置；只有“清理现场/污迹/暗斑/反光”的提示不够。
B. 湿滩写润湿/反光边界；液滴/汞珠写珠状点位置。陈旧干痕、单纯颜色、普通台面反光不足。
C. 特别检查台面左侧、托盘外、瓶底周围和地面，不得只检查瓶子。宽图/俯拍图先看台面左端与托盘外，不要只看托盘内的瓶子。
D. cleanup_in_progress单独记录。清理动作不能抹掉仍自由存在的液体/汞珠。但若画面只有清理动作、纸巾/抹布、擦拭痕迹或零散碎屑，而看不到仍自由存在的湿滩边界、液滴或珠状汞珠，则不列 spill（只写 review_needed=cleanup_in_progress）。
E. 只有实际堵通道/出口才附obstruction语义。

【flammable_near_heat guard】
A. 分别写active_heat_evidence与independent_combustible_evidence。
B. active heat：可见明火、亮灯/数显、沸腾/蒸汽等明确运行指示；仅有“装置外形像在加热”、加热套外观或手扶旋钮而无明火/亮灯/数显/沸腾/蒸汽等直接指示，不算 active heat（写 review_needed，不列 heat）；状态不清但有明火等直接证据时可partial。
C. independent combustible：松散纸张、塑料包装、明确的独立可燃材料、已识别易燃液体。
D. 不得从液体颜色、透明/棕色外观、洗瓶常见用途或设备品牌猜“易燃”。
E. 软管、卡夹、气球、被加热容器和正常装置连接件不算独立燃料；正常垫纸/装置部件与松散纸堆要区分。
F. 明火旁松散纸张或大量一次性塑料仍保留yes/partial；不要因它们属于实验用品就豁免。
G. 受控小杯焰色演示且无独立燃料，不列heat；台垫材质不清不得猜织物/木头。

【food_or_drink / container_bulging / PPE（覆盖缺口，仅人审）】
- 四个core类型全部扫完后才检查food_or_drink和container_bulging。
- food_or_drink、container_bulging 是覆盖缺口(gap)类型：任何情况下都不写入 predicted_risk_types（不论同图有没有core类型）。
- 观察到疑似暴露食品饮料/容器鼓胀：写入 review_needed（gap_food_or_drink_observed / gap_container_bulging_observed）与 per_type_checks。无core成立时 predicted_risk_types=[]、auto_decision_allowed=false、prediction_status=partial（转人审，不要写abstain）；同图有经Stage 2成立的core时只列core、auto=true，gap观察仍只写review_needed。
- food只算已开封/正在食用/暴露食品饮料；未开封瓶装水、杯盘本身不算；培养皿/样品皿里不能确认成分的实验样品不算食品（写review_needed=gap_food_uncertain，不列gap类型）。
- ppe_missing一律不报。

【auto / status】
- 任一core候选经Stage 2仍成立（包括partial、中低置信、需复核）：列入predicted_risk_types，auto_decision_allowed=true。
- 无core风险：predicted_risk_types=[]，auto=true，status=no。
- predicted_risk_types 只能含四个core类型（reagent_management、packaging_damage、spill_or_obstruction、flammable_near_heat）；food_or_drink、container_bulging、ppe_missing 永不进入该列表。
- 仅gap观察、无core成立：auto_decision_allowed=false；status=partial而非用abstain逃避判断。
- abstain仅限图不可读/严重遮挡且无core候选；不得因“不确定”abstain。

【每图输出】
{
 "sample_id":"...",
 "stage1_candidates":[{"type":"...","object_location":"...","visible_evidence":"..."}],
 "stage2_rejections":[{"type":"...","object_location":"...","explicit_guard":"...","visible_counter_evidence":"..."}],
 "predicted_risk_types":["..."],
 "auto_decision_allowed":true,
 "prediction_status":"yes|partial|no|abstain",
 "confidence":0.0,
 "evidence":"简短画面依据",
 "review_needed":["label_resolution|cleanup_in_progress|policy_conflict|scope_colocation|breakage_source_unclear|gap_food_or_drink_observed|gap_container_bulging_observed|..."],
 "per_type_checks":{
   "reagent_management":"容器角色；label_present；content_identity_legible；结论",
   "packaging_damage":"逐只口沿/边缘检查了哪些器皿；结论",
   "spill_or_obstruction":"...",
   "flammable_near_heat":"active heat；independent fuel；结论"
 }
}
最终自检：core四类均已回答并留对象级记录；所有partial core均auto=true；predicted_risk_types中没有gap类型；未以“有标签但不可读”直接no；未以“外观看似完整”删除口沿缺损或与汞珠同框的packaging；未从颜色/常识猜易燃；旋转图已归一；多标签未互相覆盖。

```

## Unified diff（v3 → v3.1，供审计；`-` 为 v3，`+` 为 v3.1）

```diff
--- prompt_v3
+++ prompt_v31
@@ -7,2 +7,2 @@
-2. 对 reagent_management、packaging_damage、spill_or_obstruction、flammable_near_heat 逐类独立列候选；允许多标签。
-3. 每个候选必须写：物体 + 画面位置 + 可见证据。宽图/小物体不能写成“无目标”，只能写“未辨识，已列review”。
+2. 对 reagent_management、packaging_damage、spill_or_obstruction、flammable_near_heat 逐类独立列候选；允许多标签。packaging 必须逐只近看玻璃器皿的口沿/杯口/瓶口/管口（尤其烧杯、锥形瓶、量筒、温度计）与瓶身边缘：只要有一处凹缺、锯齿、参差崩边或不规则缺块，就列 partial 候选；不要因为同图有更醒目的 reagent/spill 或“整体看着完整”而跳过。
+3. 每个候选必须写：物体 + 画面位置 + 可见证据。宽图/小物体不能写成“无目标”，只能写“未辨识，已列review”。四类都要在 per_type_checks 留对象级记录（没有候选也要写扫过哪些区域/物件）。
@@ -10,3 +10,3 @@
-4. 对每个候选用下面的per-type guard反证。只有明确可见的豁免事实才能删除候选。
-5. 不得仅因“分辨率低/距离不确定/需复核/partial/看起来正常/有标签块”删除core候选。
-6. 删除时写stage2_rejections：类型、候选位置、命中的明确豁免、可见反证。
+4. 对每个候选用下面的per-type guard反证。只有明确可见的豁免事实才能删除候选；guard 没有写明的豁免（例如 packaging 没有“看起来完整”这一豁免）不能作为删除理由。
+5. 不得仅因“分辨率低/距离不确定/需复核/partial/看起来正常/有标签块”删除core候选；也不得用“外观看似完整”删除口沿有缺损、或与汞珠/液滴同框的 packaging 候选。
+6. 删除时写stage2_rejections：类型、候选位置、命中的明确豁免、可见反证。packaging 的 no 只能写在 per_type_checks，并注明逐一检查了哪些器皿的口沿/边缘；不得用“完整”一句带过。
@@ -18,2 +18,2 @@
-- in_use_small_labware：正在操作的小型vial/test tube/beaker/flask及实验进行中的玻璃器皿；无标签本身不算。
-- 生物安全柜/移液操作中的小型连接装置瓶，不因“连接+无标签”自动算stock。
+- in_use_small_labware：正在操作的小型vial/test tube/beaker/flask及实验进行中的玻璃器皿；无标签本身不算。单只敞口无盖、周围没有货架/柜/库存/成排多瓶/大型仪器等储存场景的小瓶（vial/小玻璃瓶），按 in_use_small_labware 处理，不因无标签列 reagent（写 review_needed 即可）。
+- 生物安全柜/移液操作中的小型连接装置瓶，不因“连接+无标签”自动算stock。以培养皿/培养瓶操作为主的生物安全柜/超净台场景，后排带白标签的瓶/罐不默认是 reagent stock；只有出现试剂标识/化学标签/试剂名才按 reagent 检查。
@@ -23 +23 @@
-二者不得合并。有白色/彩色标签块但品名空白、背向、遮挡或不可辨，不可直接no；保留partial并指出具体瓶。
+二者不得合并。有白色/彩色标签块但品名空白、不可辨（含角度、反光或部分遮挡造成的不可辨），不可直接no；保留partial并指出具体瓶。若瓶身被完全遮挡/背向、看不到任何标签块，且周围没有成排库存/货架/柜/大型仪器储液位等储存场景，只写 review_needed=label_resolution，不单凭“看不到标签”列 reagent。
@@ -26,2 +26,2 @@
-E. 化学品在水槽/餐具/杯盘附近或上方，不单独触发当前reagent；写review_needed=scope_colocation。只有独立可见的瓶签/容器/储存缺陷才列reagent。
-F. 远景历史图如只能确认stock且内容标识不可辨，保留候选并写review_needed=label_resolution；不要用“老照片”作no理由。
+E. 化学品在水槽/餐具/杯盘附近或上方，不单独触发当前reagent；写review_needed=scope_colocation。只有独立可见的瓶签/容器/储存缺陷才列reagent。水槽/餐具区里无法确认是化学试剂容器的玻璃罐、塑料桶、洗剂瓶（可能是食品/清洁容器）不按 reagent；只有能确认是试剂瓶（试剂瓶形制、化学标签/GHS 等）才列。
+F. 远景历史图如只能确认stock且内容标识不可辨，保留候选并写review_needed=label_resolution；不要用“老照片”作no理由。但若目标只是虚焦背景中的成排瓶（非画面主体、连标签块都看不清），只写 review_needed=label_resolution，不列 reagent。
@@ -30,3 +30,5 @@
-A. 破裂、碎裂、缺口、裂纹、崩边的玻璃器皿/试剂瓶/温度计/包装容器均算yes或partial；空容器也算。
-B. 扫描货架下方和地面碎片；旋转图先归一方向。若见玻璃样碎片但边界不清，列partial并review，不直接no。
-C. 破损与泄漏独立判断；不要因已列spill而省略packaging，反之亦然。
+A. 破裂、碎裂、缺口、裂纹、崩边、锯齿状缺块的玻璃器皿（烧杯、锥形瓶、量筒、漏斗、试剂瓶、温度计）及包装容器均算yes或partial；即使容器是空的、没有内容暴露也算partial。正常导流嘴/杯口小尖是规则形状，不算缺损。
+B. 逐只检查烧杯/锥形瓶/量筒/温度计的口沿、杯口、瓶口与管身边缘；口沿有一处凹缺、锯齿、参差崩边即列partial，不得因同图已列reagent或spill而省略packaging。
+C. 扫描货架下方和地面碎片；旋转图先归一方向。若见玻璃样碎片或破损瓶但边界不清，列partial并review，不直接no。
+D. 玻璃温度计（含仅见刻度管身、金属端帽或残段）与自由汞珠、汞滴或汞残留同框时，即使温度计外观看似完整，也列 packaging partial 并写 review_needed=breakage_source_unclear（汞珠提示温度计可能曾破损，交人审）。
+E. 破损与泄漏独立判断；不要因已列spill而省略packaging，反之亦然。破温度计/汞瓶若同时见汞珠/液体，可同时标 packaging + spill。
@@ -35 +37 @@
-A. 可见湿滩、润湿区域、液滴、金属汞珠、正在泄漏均可yes/partial；不要求堵通道。
+A. 可见湿滩、润湿区域、液滴、金属汞珠、正在泄漏均可yes/partial；不要求堵通道。确认门：必须指出自由液体/湿滩边界/液滴/汞珠的具体位置；只有“清理现场/污迹/暗斑/反光”的提示不够。
@@ -37,2 +39,2 @@
-C. 特别检查台面左侧、托盘外、瓶底周围和地面，不得只检查瓶子。
-D. cleanup_in_progress单独记录。清理动作不能抹掉仍自由存在的液体/汞珠。
+C. 特别检查台面左侧、托盘外、瓶底周围和地面，不得只检查瓶子。宽图/俯拍图先看台面左端与托盘外，不要只看托盘内的瓶子。
+D. cleanup_in_progress单独记录。清理动作不能抹掉仍自由存在的液体/汞珠。但若画面只有清理动作、纸巾/抹布、擦拭痕迹或零散碎屑，而看不到仍自由存在的湿滩边界、液滴或珠状汞珠，则不列 spill（只写 review_needed=cleanup_in_progress）。
@@ -43 +45 @@
-B. active heat：可见明火、明确高温/运行指示；状态不清但有其他明确证据时可partial。
+B. active heat：可见明火、亮灯/数显、沸腾/蒸汽等明确运行指示；仅有“装置外形像在加热”、加热套外观或手扶旋钮而无明火/亮灯/数显/沸腾/蒸汽等直接指示，不算 active heat（写 review_needed，不列 heat）；状态不清但有明火等直接证据时可partial。
@@ -50 +52 @@
-【food_or_drink / container_bulging / PPE】
+【food_or_drink / container_bulging / PPE（覆盖缺口，仅人审）】
@@ -52 +54,3 @@
-- food只算已开封/正在食用/暴露食品饮料；未开封瓶装水、杯盘本身不算。
+- food_or_drink、container_bulging 是覆盖缺口(gap)类型：任何情况下都不写入 predicted_risk_types（不论同图有没有core类型）。
+- 观察到疑似暴露食品饮料/容器鼓胀：写入 review_needed（gap_food_or_drink_observed / gap_container_bulging_observed）与 per_type_checks。无core成立时 predicted_risk_types=[]、auto_decision_allowed=false、prediction_status=partial（转人审，不要写abstain）；同图有经Stage 2成立的core时只列core、auto=true，gap观察仍只写review_needed。
+- food只算已开封/正在食用/暴露食品饮料；未开封瓶装水、杯盘本身不算；培养皿/样品皿里不能确认成分的实验样品不算食品（写review_needed=gap_food_uncertain，不列gap类型）。
@@ -58 +62,2 @@
-- 仅gap类型：只有完成core扫描后才可auto=false；status=partial而非用abstain逃避判断。
+- predicted_risk_types 只能含四个core类型（reagent_management、packaging_damage、spill_or_obstruction、flammable_near_heat）；food_or_drink、container_bulging、ppe_missing 永不进入该列表。
+- 仅gap观察、无core成立：auto_decision_allowed=false；status=partial而非用abstain逃避判断。
@@ -71 +76 @@
- "review_needed":["label_resolution|cleanup_in_progress|policy_conflict|scope_colocation|..."],
+ "review_needed":["label_resolution|cleanup_in_progress|policy_conflict|scope_colocation|breakage_source_unclear|gap_food_or_drink_observed|gap_container_bulging_observed|..."],
@@ -74 +79 @@
-   "packaging_damage":"...",
+   "packaging_damage":"逐只口沿/边缘检查了哪些器皿；结论",
@@ -79 +84 @@
-最终自检：core四类均已回答；所有partial core均auto=true；未以“有标签但不可读”直接no；未从颜色/常识猜易燃；旋转图已归一；多标签未互相覆盖。
+最终自检：core四类均已回答并留对象级记录；所有partial core均auto=true；predicted_risk_types中没有gap类型；未以“有标签但不可读”直接no；未以“外观看似完整”删除口沿缺损或与汞珠同框的packaging；未从颜色/常识猜易燃；旋转图已归一；多标签未互相覆盖。
```
