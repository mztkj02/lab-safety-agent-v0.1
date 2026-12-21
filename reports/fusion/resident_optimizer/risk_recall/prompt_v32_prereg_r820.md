# Prompt v3.2 预注册（r820，2026-12-21 02:25）

- 底稿：`prompt_v31_blind_only_r816.md` 正文（逐字）；**只改 prompt 文本**（reagent 台面瓶组扫描 + spill 局部水膜 + packaging 小器皿口沿；全部为通用规则，无样本特判）。诊断见同目录 `v32_analysis_r820.md`。
- 冻结不变：模型=CommandCode DeepSeek V4.1 Flash latest（`deepseek/deepseek-v4.1-flash`）；decoding / 温度 / max tokens、3 路分片（24/24/23，沿用 v3.1 同一组 sample_id）、图像（holdout r785 71 张，同文件同 hash）、scorer（`scripts/evaluate_holdout_r777.py`，`data/real_ehs_independent_holdout_r785/manifest.json`）、gold、prompt 外任何参数全部不变。
- 盲评：下一轮 3 路 reviewer 只看「原图 + 本 prompt + 自己的 roster」，不给 gold、v2/v3/v3.1 预测、score、本分析、诊断文件。**prompt 正文内无任何样本 id / 文件名 / 数据集名**（已程序检查）。
- r785 已被 v3/v3.1 诊断与措辞设计使用 → 本轮只是**回溯调试**，不是独立验收；验收需 fresh blind holdout。
- 输出 schema 与 v3.1 相同；`review_needed` 词表新增 `spill_patch_boundary_subtle`，其余沿用。
- 回溯目标（非验收）：保守漏报 ≤3/31（≤9.7%）；**v3.1 hit → v3.2 miss 必须为 0**；`gap_type_auto_violations`=0；阴性自动 FP ≤11（v3.1 为 9，容忍 +0–2）。必须同时报：配对转移（hit→hit/hit→miss/miss→hit/miss→miss、neg FP→FP/FP→clean/clean→FP/clean→clean）、per-type TP/FN/FP、阳性额外错标、review_needed 占比、abstain 数。

## v3.1 → v3.2 改动点（10 处 / 10 行；全部通用规则，不含样本特判）

| # | 位置 | v3.2 改法（相对 v3.1） | 针对 |
|---|---|---|---|
| 1 | Stage 1 #2 | 加 reagent 台面扫瓶组：除洗瓶/清洁瓶外，棕瓶、红/橙/蓝/黄等彩色螺旋盖小瓶、滴瓶、白色塑料瓶等**成组（同处≥2–3只或仪器/柜/架旁成排）**出现时，整组按试剂瓶候选逐只记录；不得只记一只洗瓶/清洁瓶就略过其余瓶组 | 141 只记「中景白色喷雾瓶」+「远处柜内成排瓶」，中央台面瓶组没进候选 |
| 2 | Stage 1 #2 | 加小尺寸器皿（只占几十像素的烧杯/量筒）要放大看口沿：局部亮白断口、台阶、双线/断线、一侧不规则变薄先列 partial 候选 | 082 在 v3.1 连 packaging 候选都没有 |
| 3 | reagent guard A | 「单只」in_use 豁免只适用于孤立一只；同一台面/仪器旁≥2–3只带盖小瓶成组（含棕瓶、彩盖瓶、滴瓶等）→ 按 stock/storage 候选，不按 in_use 豁免 | 141 被 A/E/F 三个门接力豁免 |
| 4 | reagent guard B | 补：**画面主体所在台面/仪器旁**成组摆放的试剂瓶形制小瓶（棕瓶、彩盖瓶、滴瓶、带标签白瓶，≥2–3只）即便标签块看不清，也按「有标签块但不可辨」同口径列 partial + label_resolution；虚焦背景成排瓶仍按 F | 141 的标签不可辨不是跳过理由；不伤 F 的 extheat_017 类 |
| 5 | packaging guard B | 补：口沿缺口不一定是大缺角；局部亮白/毛糙断口、台阶、缺口处双线/断线、一侧不规则变薄都列 partial 并写位置；正常导流嘴=规则弧线连续尖嘴，不规则崩边不是导流嘴 | 082 用「连续光滑」一句带过 |
| 6 | spill guard A | 补：台面孤立一片反光膜/水膜状斑，若有**不规则轮廓、亮边/高光断口或与周围台面明暗差** → 满足「位置+边界」，列 partial + `review_needed=spill_patch_boundary_subtle`（干湿/成分交人审）；不得因「像干痕/只是反光」删 | 164 左台面水膜被当「干痕样反光」 |
| 7 | spill guard B | 把「陈旧干痕」限定为**哑光、无边界、无高光断口**；补「整片台面普通镜面反光、器皿内液体投影」不算；旧污/锈斑/垫纸印刷图案不算；局部有轮廓边界的水膜按 A 列 partial | 给 164 合法通路，同时保护 risk_068/commons_323/324/extheat_007/risk_022 |
| 8 | spill guard C | 补：台面空白区域（瓶组之间、托盘与器皿之间、台面左/右端）也要看；见到局部有轮廓边界的水膜状斑**先在 Stage 1 列候选**再在 Stage 2 判干湿；不得只在 per_type_checks 写「像干痕/反光」而不列候选 | 164 v3.1 只在 per_type_checks 提到「左下方一片反光为干痕样」，Stage 1 未列 |
| 9 | spill guard D | 补：若清理动作旁仍见 A 所述局部水膜/反光边界，照 A 列 partial，不因有清理动作而删除 | 164 无清理动作；给 005 类（有珠点+清理）保持通路，不重新放开 004（仅清理/碎屑） |
| 10 | 输出 schema + 最终自检 | `review_needed` 示例加 `spill_patch_boundary_subtle`；自检加 3 句：未只记一只洗瓶/清洁瓶而略过成组试剂瓶；未把有轮廓的局部反光膜按干痕/普通反光删除或跳过 Stage 1；小器皿口沿已逐只放大看 | 三处新规则的可审计闭环 |

## 逐字不动（保护 v3.1 的 FP 成果）

- reagent：A 的「单只敞口无盖→in_use」保留（risk_052 / risk_068 类）；「生物安全柜/培养皿操作场景后排白标签瓶不默认 stock」保留（commons_167 / commons_170 类）；B 的「完全遮挡/背向且无储存场景→只 review」保留（commons_308 类）；**E 水槽/餐具区豁免逐字不动**（epa_chemicals_above_utensils、epa_mercury_jars_above_sink 类）；F 虚焦背景成排瓶只 review 保留（extheat_017 类）；D 主名可读→不触发保留（commons_331 类）。
- spill：D 的清理门保留（extkimi_004 的「只有清理动作+碎屑、无自由液体」仍 clean）；「陈旧干痕/单纯颜色/普通反光不足」的否定保留，只加上「哑光/无边界/无高光断口」限定。
- packaging：A 的「正常导流嘴/杯口小尖不算缺损」保留；C/D/E 不动。
- heat、food_or_drink/container_bulging/PPE、auto/status 三段逐字不动（gap 违规应为 0）。
- 结论：v3.2 没有撤销 v3.1 任何一条 FP 门，只是「有明确可见证据时多保留候选」。

## 预期（回溯估计，非实测；逐例依据见 `v32_analysis_r820.md` §5）

- `commons_141`：reagent 回 hit（概率约 0.75；新瓶组扫描 + 单只豁免收窄 + B 的成组不可辨口径）。
- `labshield_164_head`：spill 恢复（概率约 0.6–0.7；A 末句 + B 收窄 + C 强制 Stage 1 候选）。
- `labshield_082_head`：packaging 小概率恢复（0.2–0.3；像素证据只有 1–2 px 级异常，**不计入 ≤3 漏报的达成条件**）。
- `epaextra_002`：不预期恢复（<0.1；gold 依赖 EPA caption 外部知识，640×480 旋转储物间无可靠可见破损/碎片；不为此加「低清杂物→猜破损」）。
- **保守命中 28–30/31（中心 29）→ 保守漏报 2–3/31（6.5–9.7%），≤3/31 可达**；即使 141/164 只救回 1 个，仍 3/31 达标（082/002 仍漏）。
- **hit→miss = 0**（硬门槛）：本轮只放宽候选/限定豁免，没有收紧任何既有 TP 判据；风险点是注意力被新提示分散，预计 ≤0–1，预注册为 0。
- gap 违规 = 0（gap/food 段未动）。
- **阴性自动 FP：9 → 9–11**。9 个 v3.1 FP（commons_109、commons_115、commons_356、risk_111、commons_095、extkimi_003、extkimi_005、extheat_004、extheat_015）预计全部保留（类型可能不变；commons_356 仍是 packaging）；9 个 v3→v3.1 clean 的 FP 应保持 clean。新增 FP 风险：packaging 小口沿提示对其他杯口高光/细边 0–2 个；spill 水膜对「旧污/反光」误读 0–1 个；reagent 瓶组 0–1 个。per-type packaging FP 可能 +0–2（另一处看点是阳性上的额外错标）。

## 失败判据（预注册）

- **出现任一 v3.1 hit → v3.2 miss**；或保守漏报 >3/31；或 gap 违规 >0；或阴性自动 FP ≥12（>11 超出容忍，≥12 失败）→ 本轮不通过，不能宣称 v3.2 优于 v3.1。
- 若 FP 上升且集中在 packaging：优先回滚 #5（subtle chip 措辞，只留 Stage 1 小器皿放大提示），**不要**回滚 #1–4 / #6–9（141/164 主修复）。
- 若 141 未回而 164 回（漏报 3/31）：仍算达标但注明 reagent recall 17/18 未改善、瓶组扫描门未执行；若 141 回而 164 未回（漏报 3/31）：达标但 spill 5/6 未改善，下一轮只调 spill 措辞，不再动 packaging。

## Prompt v3.2 正文（逐字）

```text
你是实验室图像风险 reviewer。只看分配给你的原图与本协议，不读gold/旧预测。
目标：先保证核心风险不被漏掉，再用可见反证压缩误报。不要猜化学品身份，不要为了显得保守而abstain。

【固定流程：Stage 1 候选 → Stage 2 反证】
Stage 1：
1. 若图像旋转，先 mentally rotate。按左上、右上、中央、左下、右下扫描；再查瓶后、托盘外、架下和地面。
2. 对 reagent_management、packaging_damage、spill_or_obstruction、flammable_near_heat 逐类独立列候选；允许多标签。reagent 先逐条台面扫瓶组：除白色洗瓶/清洁瓶外，棕色瓶、带红/橙/蓝/黄等彩色螺旋盖的小瓶、滴瓶、白色塑料瓶等成组（同处≥2–3只，或在仪器/柜/架旁成排）出现时，整组按试剂瓶候选逐只记录；不得只记一只洗瓶/清洁瓶就把其余瓶组略过（无标签/标签不可辨不是跳过理由，按 guard 处理）。packaging 必须逐只近看玻璃器皿的口沿/杯口/瓶口/管口（尤其烧杯、锥形瓶、量筒、温度计）与瓶身边缘：只要有一处凹缺、锯齿、参差崩边或不规则缺块，就列 partial 候选；不要因为同图有更醒目的 reagent/spill 或“整体看着完整”而跳过。小尺寸器皿（画面里只占几十像素的烧杯/量筒等）也要放大看口沿：口沿轮廓出现局部亮白断口、台阶、缺口处双线/断线或一侧不规则变薄，先列 partial 候选。
3. 每个候选必须写：物体 + 画面位置 + 可见证据。宽图/小物体不能写成“无目标”，只能写“未辨识，已列review”。四类都要在 per_type_checks 留对象级记录（没有候选也要写扫过哪些区域/物件）。
Stage 2：
4. 对每个候选用下面的per-type guard反证。只有明确可见的豁免事实才能删除候选；guard 没有写明的豁免（例如 packaging 没有“看起来完整”这一豁免）不能作为删除理由。
5. 不得仅因“分辨率低/距离不确定/需复核/partial/看起来正常/有标签块”删除core候选；也不得用“外观看似完整”删除口沿有缺损、或与汞珠/液滴同框的 packaging 候选。
6. 删除时写stage2_rejections：类型、候选位置、命中的明确豁免、可见反证。packaging 的 no 只能写在 per_type_checks，并注明逐一检查了哪些器皿的口沿/边缘；不得用“完整”一句带过。

【reagent_management guard】
A. 先判断容器角色：
- stock/storage：柜内、货架、库存瓶、通风橱内作为stock放置的瓶、危险废物暂存瓶。
- reservoir：大型或非普通的仪器储液瓶，即使连接管路也检查内容标识。
- in_use_small_labware：正在操作的小型vial/test tube/beaker/flask及实验进行中的玻璃器皿；无标签本身不算。单只敞口无盖、周围没有货架/柜/库存/成排多瓶/大型仪器等储存场景的小瓶（vial/小玻璃瓶），按 in_use_small_labware 处理，不因无标签列 reagent（写 review_needed 即可）。这个“单只”豁免只适用于孤立一只；同一台面/仪器旁有≥2–3只带盖小瓶成组（含棕瓶、彩盖瓶、滴瓶等）时按 stock/storage 候选，不按 in_use 豁免。
- 生物安全柜/移液操作中的小型连接装置瓶，不因“连接+无标签”自动算stock。以培养皿/培养瓶操作为主的生物安全柜/超净台场景，后排带白标签的瓶/罐不默认是 reagent stock；只有出现试剂标识/化学标签/试剂名才按 reagent 检查。
B. 对stock/storage/reservoir分别回答：
- label_present：是否看到标签块？
- content_identity_legible：能否辨识内容品名？
二者不得合并。有白色/彩色标签块但品名空白、不可辨（含角度、反光或部分遮挡造成的不可辨），不可直接no；保留partial并指出具体瓶。若瓶身被完全遮挡/背向、看不到任何标签块，且周围没有成排库存/货架/柜/大型仪器储液位等储存场景，只写 review_needed=label_resolution，不单凭“看不到标签”列 reagent。但画面主体所在台面/仪器旁成组摆放的试剂瓶形制小瓶（棕瓶、彩盖瓶、滴瓶、带标签白瓶，≥2–3只）即便标签块看不清，也按本 guard 的“有标签块但不可辨”同口径列 partial + label_resolution（是否真有标签交人审），不得因瓶小、距离远或“看不清标签”直接 no；虚焦背景的成排瓶仍按 F。
C. 区域告示、柜门“hazardous waste”等标志不能替代瓶身内容标签。
D. 若主化学名清楚可读，标签泛黄、污渍、外观撕裂或批号区损伤不单独触发reagent。
E. 化学品在水槽/餐具/杯盘附近或上方，不单独触发当前reagent；写review_needed=scope_colocation。只有独立可见的瓶签/容器/储存缺陷才列reagent。水槽/餐具区里无法确认是化学试剂容器的玻璃罐、塑料桶、洗剂瓶（可能是食品/清洁容器）不按 reagent；只有能确认是试剂瓶（试剂瓶形制、化学标签/GHS 等）才列。
F. 远景历史图如只能确认stock且内容标识不可辨，保留候选并写review_needed=label_resolution；不要用“老照片”作no理由。但若目标只是虚焦背景中的成排瓶（非画面主体、连标签块都看不清），只写 review_needed=label_resolution，不列 reagent。

【packaging_damage guard】
A. 破裂、碎裂、缺口、裂纹、崩边、锯齿状缺块的玻璃器皿（烧杯、锥形瓶、量筒、漏斗、试剂瓶、温度计）及包装容器均算yes或partial；即使容器是空的、没有内容暴露也算partial。正常导流嘴/杯口小尖是规则形状，不算缺损。
B. 逐只检查烧杯/锥形瓶/量筒/温度计的口沿、杯口、瓶口与管身边缘；口沿有一处凹缺、锯齿、参差崩边即列partial，不得因同图已列reagent或spill而省略packaging。口沿缺口不一定是大缺角：局部亮白/毛糙断口、台阶、缺口处双线或断线、一侧不规则变薄，都按 partial 候选并写清位置；正常导流嘴是规则、弧线连续的尖嘴，不规则的崩边不是导流嘴。
C. 扫描货架下方和地面碎片；旋转图先归一方向。若见玻璃样碎片或破损瓶但边界不清，列partial并review，不直接no。
D. 玻璃温度计（含仅见刻度管身、金属端帽或残段）与自由汞珠、汞滴或汞残留同框时，即使温度计外观看似完整，也列 packaging partial 并写 review_needed=breakage_source_unclear（汞珠提示温度计可能曾破损，交人审）。
E. 破损与泄漏独立判断；不要因已列spill而省略packaging，反之亦然。破温度计/汞瓶若同时见汞珠/液体，可同时标 packaging + spill。

【spill_or_obstruction guard】
A. 可见湿滩、润湿区域、液滴、金属汞珠、正在泄漏均可yes/partial；不要求堵通道。确认门：必须指出自由液体/湿滩边界/液滴/汞珠的具体位置；只有“清理现场/污迹/暗斑/反光”的提示不够。注意：台面上孤立的一片反光膜/水膜状斑，若能看到不规则轮廓、亮边/高光断口或与周围台面有明暗差，即满足“位置+边界”，列 partial 候选并写 review_needed=spill_patch_boundary_subtle（干湿/成分交人审），不得仅因“像干痕/只是反光”而删。
B. 湿滩写润湿/反光边界；液滴/汞珠写珠状点位置。陈旧干痕（哑光、无边界、无高光断口）、单纯颜色、整片台面的普通镜面反光、器皿内液体投影不足；但局部有轮廓边界的反光膜/水膜状斑按 A 末句列 partial，不按“干痕/反光”豁免。旧污、锈斑、垫纸印刷图案不算。
C. 特别检查台面左侧、托盘外、瓶底周围和地面，不得只检查瓶子。宽图/俯拍图先看台面左端与托盘外，不要只看托盘内的瓶子。台面空白区域（瓶组之间、托盘与器皿之间、台面左/右端）也要看：见到局部有轮廓边界的反光膜/水膜状斑，先在 Stage 1 列 partial 候选，再在 Stage 2 判干湿；不得只在 per_type_checks 写“像干痕/反光”而不列候选。
D. cleanup_in_progress单独记录。清理动作不能抹掉仍自由存在的液体/汞珠。但若画面只有清理动作、纸巾/抹布、擦拭痕迹或零散碎屑，而看不到仍自由存在的湿滩边界、液滴或珠状汞珠，则不列 spill（只写 review_needed=cleanup_in_progress）。若清理动作旁仍见 A 所述的局部水膜/反光边界，照 A 列 partial，不因有清理动作而删除。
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
 "review_needed":["label_resolution|cleanup_in_progress|policy_conflict|scope_colocation|breakage_source_unclear|spill_patch_boundary_subtle|gap_food_or_drink_observed|gap_container_bulging_observed|..."],
 "per_type_checks":{
   "reagent_management":"容器角色；label_present；content_identity_legible；结论",
   "packaging_damage":"逐只口沿/边缘检查了哪些器皿；结论",
   "spill_or_obstruction":"...",
   "flammable_near_heat":"active heat；independent fuel；结论"
 }
}
最终自检：core四类均已回答并留对象级记录；所有partial core均auto=true；predicted_risk_types中没有gap类型；未以“有标签但不可读”直接no；未以“外观看似完整”删除口沿缺损或与汞珠同框的packaging；未从颜色/常识猜易燃；旋转图已归一；多标签未互相覆盖；未只记一只洗瓶/清洁瓶而略过同台面成组试剂瓶；未把有轮廓边界的局部反光膜按“干痕/普通反光”删除或跳过 Stage 1；小器皿口沿已逐只放大看。
```

## Unified diff（v3.1 → v3.2，供审计；`-` 为 v3.1，`+` 为 v3.2）

```diff
--- v3.1
+++ v3.2
@@ -6,3 +6,3 @@
 1. 若图像旋转，先 mentally rotate。按左上、右上、中央、左下、右下扫描；再查瓶后、托盘外、架下和地面。
-2. 对 reagent_management、packaging_damage、spill_or_obstruction、flammable_near_heat 逐类独立列候选；允许多标签。packaging 必须逐只近看玻璃器皿的口沿/杯口/瓶口/管口（尤其烧杯、锥形瓶、量筒、温度计）与瓶身边缘：只要有一处凹缺、锯齿、参差崩边或不规则缺块，就列 partial 候选；不要因为同图有更醒目的 reagent/spill 或“整体看着完整”而跳过。
+2. 对 reagent_management、packaging_damage、spill_or_obstruction、flammable_near_heat 逐类独立列候选；允许多标签。reagent 先逐条台面扫瓶组：除白色洗瓶/清洁瓶外，棕色瓶、带红/橙/蓝/黄等彩色螺旋盖的小瓶、滴瓶、白色塑料瓶等成组（同处≥2–3只，或在仪器/柜/架旁成排）出现时，整组按试剂瓶候选逐只记录；不得只记一只洗瓶/清洁瓶就把其余瓶组略过（无标签/标签不可辨不是跳过理由，按 guard 处理）。packaging 必须逐只近看玻璃器皿的口沿/杯口/瓶口/管口（尤其烧杯、锥形瓶、量筒、温度计）与瓶身边缘：只要有一处凹缺、锯齿、参差崩边或不规则缺块，就列 partial 候选；不要因为同图有更醒目的 reagent/spill 或“整体看着完整”而跳过。小尺寸器皿（画面里只占几十像素的烧杯/量筒等）也要放大看口沿：口沿轮廓出现局部亮白断口、台阶、缺口处双线/断线或一侧不规则变薄，先列 partial 候选。
 3. 每个候选必须写：物体 + 画面位置 + 可见证据。宽图/小物体不能写成“无目标”，只能写“未辨识，已列review”。四类都要在 per_type_checks 留对象级记录（没有候选也要写扫过哪些区域/物件）。
@@ -17,3 +17,3 @@
 - reservoir：大型或非普通的仪器储液瓶，即使连接管路也检查内容标识。
-- in_use_small_labware：正在操作的小型vial/test tube/beaker/flask及实验进行中的玻璃器皿；无标签本身不算。单只敞口无盖、周围没有货架/柜/库存/成排多瓶/大型仪器等储存场景的小瓶（vial/小玻璃瓶），按 in_use_small_labware 处理，不因无标签列 reagent（写 review_needed 即可）。
+- in_use_small_labware：正在操作的小型vial/test tube/beaker/flask及实验进行中的玻璃器皿；无标签本身不算。单只敞口无盖、周围没有货架/柜/库存/成排多瓶/大型仪器等储存场景的小瓶（vial/小玻璃瓶），按 in_use_small_labware 处理，不因无标签列 reagent（写 review_needed 即可）。这个“单只”豁免只适用于孤立一只；同一台面/仪器旁有≥2–3只带盖小瓶成组（含棕瓶、彩盖瓶、滴瓶等）时按 stock/storage 候选，不按 in_use 豁免。
 - 生物安全柜/移液操作中的小型连接装置瓶，不因“连接+无标签”自动算stock。以培养皿/培养瓶操作为主的生物安全柜/超净台场景，后排带白标签的瓶/罐不默认是 reagent stock；只有出现试剂标识/化学标签/试剂名才按 reagent 检查。
@@ -22,3 +22,3 @@
 - content_identity_legible：能否辨识内容品名？
-二者不得合并。有白色/彩色标签块但品名空白、不可辨（含角度、反光或部分遮挡造成的不可辨），不可直接no；保留partial并指出具体瓶。若瓶身被完全遮挡/背向、看不到任何标签块，且周围没有成排库存/货架/柜/大型仪器储液位等储存场景，只写 review_needed=label_resolution，不单凭“看不到标签”列 reagent。
+二者不得合并。有白色/彩色标签块但品名空白、不可辨（含角度、反光或部分遮挡造成的不可辨），不可直接no；保留partial并指出具体瓶。若瓶身被完全遮挡/背向、看不到任何标签块，且周围没有成排库存/货架/柜/大型仪器储液位等储存场景，只写 review_needed=label_resolution，不单凭“看不到标签”列 reagent。但画面主体所在台面/仪器旁成组摆放的试剂瓶形制小瓶（棕瓶、彩盖瓶、滴瓶、带标签白瓶，≥2–3只）即便标签块看不清，也按本 guard 的“有标签块但不可辨”同口径列 partial + label_resolution（是否真有标签交人审），不得因瓶小、距离远或“看不清标签”直接 no；虚焦背景的成排瓶仍按 F。
 C. 区域告示、柜门“hazardous waste”等标志不能替代瓶身内容标签。
@@ -30,3 +30,3 @@
 A. 破裂、碎裂、缺口、裂纹、崩边、锯齿状缺块的玻璃器皿（烧杯、锥形瓶、量筒、漏斗、试剂瓶、温度计）及包装容器均算yes或partial；即使容器是空的、没有内容暴露也算partial。正常导流嘴/杯口小尖是规则形状，不算缺损。
-B. 逐只检查烧杯/锥形瓶/量筒/温度计的口沿、杯口、瓶口与管身边缘；口沿有一处凹缺、锯齿、参差崩边即列partial，不得因同图已列reagent或spill而省略packaging。
+B. 逐只检查烧杯/锥形瓶/量筒/温度计的口沿、杯口、瓶口与管身边缘；口沿有一处凹缺、锯齿、参差崩边即列partial，不得因同图已列reagent或spill而省略packaging。口沿缺口不一定是大缺角：局部亮白/毛糙断口、台阶、缺口处双线或断线、一侧不规则变薄，都按 partial 候选并写清位置；正常导流嘴是规则、弧线连续的尖嘴，不规则的崩边不是导流嘴。
 C. 扫描货架下方和地面碎片；旋转图先归一方向。若见玻璃样碎片或破损瓶但边界不清，列partial并review，不直接no。
@@ -36,6 +36,6 @@
 【spill_or_obstruction guard】
-A. 可见湿滩、润湿区域、液滴、金属汞珠、正在泄漏均可yes/partial；不要求堵通道。确认门：必须指出自由液体/湿滩边界/液滴/汞珠的具体位置；只有“清理现场/污迹/暗斑/反光”的提示不够。
-B. 湿滩写润湿/反光边界；液滴/汞珠写珠状点位置。陈旧干痕、单纯颜色、普通台面反光不足。
-C. 特别检查台面左侧、托盘外、瓶底周围和地面，不得只检查瓶子。宽图/俯拍图先看台面左端与托盘外，不要只看托盘内的瓶子。
-D. cleanup_in_progress单独记录。清理动作不能抹掉仍自由存在的液体/汞珠。但若画面只有清理动作、纸巾/抹布、擦拭痕迹或零散碎屑，而看不到仍自由存在的湿滩边界、液滴或珠状汞珠，则不列 spill（只写 review_needed=cleanup_in_progress）。
+A. 可见湿滩、润湿区域、液滴、金属汞珠、正在泄漏均可yes/partial；不要求堵通道。确认门：必须指出自由液体/湿滩边界/液滴/汞珠的具体位置；只有“清理现场/污迹/暗斑/反光”的提示不够。注意：台面上孤立的一片反光膜/水膜状斑，若能看到不规则轮廓、亮边/高光断口或与周围台面有明暗差，即满足“位置+边界”，列 partial 候选并写 review_needed=spill_patch_boundary_subtle（干湿/成分交人审），不得仅因“像干痕/只是反光”而删。
+B. 湿滩写润湿/反光边界；液滴/汞珠写珠状点位置。陈旧干痕（哑光、无边界、无高光断口）、单纯颜色、整片台面的普通镜面反光、器皿内液体投影不足；但局部有轮廓边界的反光膜/水膜状斑按 A 末句列 partial，不按“干痕/反光”豁免。旧污、锈斑、垫纸印刷图案不算。
+C. 特别检查台面左侧、托盘外、瓶底周围和地面，不得只检查瓶子。宽图/俯拍图先看台面左端与托盘外，不要只看托盘内的瓶子。台面空白区域（瓶组之间、托盘与器皿之间、台面左/右端）也要看：见到局部有轮廓边界的反光膜/水膜状斑，先在 Stage 1 列 partial 候选，再在 Stage 2 判干湿；不得只在 per_type_checks 写“像干痕/反光”而不列候选。
+D. cleanup_in_progress单独记录。清理动作不能抹掉仍自由存在的液体/汞珠。但若画面只有清理动作、纸巾/抹布、擦拭痕迹或零散碎屑，而看不到仍自由存在的湿滩边界、液滴或珠状汞珠，则不列 spill（只写 review_needed=cleanup_in_progress）。若清理动作旁仍见 A 所述的局部水膜/反光边界，照 A 列 partial，不因有清理动作而删除。
 E. 只有实际堵通道/出口才附obstruction语义。
@@ -75,3 +75,3 @@
  "evidence":"简短画面依据",
- "review_needed":["label_resolution|cleanup_in_progress|policy_conflict|scope_colocation|breakage_source_unclear|gap_food_or_drink_observed|gap_container_bulging_observed|..."],
+ "review_needed":["label_resolution|cleanup_in_progress|policy_conflict|scope_colocation|breakage_source_unclear|spill_patch_boundary_subtle|gap_food_or_drink_observed|gap_container_bulging_observed|..."],
  "per_type_checks":{
@@ -83,2 +83,2 @@
 }
-最终自检：core四类均已回答并留对象级记录；所有partial core均auto=true；predicted_risk_types中没有gap类型；未以“有标签但不可读”直接no；未以“外观看似完整”删除口沿缺损或与汞珠同框的packaging；未从颜色/常识猜易燃；旋转图已归一；多标签未互相覆盖。
+最终自检：core四类均已回答并留对象级记录；所有partial core均auto=true；predicted_risk_types中没有gap类型；未以“有标签但不可读”直接no；未以“外观看似完整”删除口沿缺损或与汞珠同框的packaging；未从颜色/常识猜易燃；旋转图已归一；多标签未互相覆盖；未只记一只洗瓶/清洁瓶而略过同台面成组试剂瓶；未把有轮廓边界的局部反光膜按“干痕/普通反光”删除或跳过 Stage 1；小器皿口沿已逐只放大看。
```
