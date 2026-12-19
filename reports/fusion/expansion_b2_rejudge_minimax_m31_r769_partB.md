# 扩展池batch2 第三票替补复判 · MiniMax M3.1 Flash (CommandCode) · partB（r769）

- reviewer：`MiniMax M3.1 Flash (CommandCode)`
- role：`expansion_b2_third_model_rejudge_glm_replacement`（原GLM-5.4/zhipu HTTP429，本批为其替补第三票）
- 输入：`D:\XHHinfo\tmp\expansion_b2_rejudge_r769\glm_b_input.json`（17条）
- 口径：r746 用户确认 core7 口径 + 用户7 scope；仅基于 facts_text 独立判读
- 边界：`user_authorized=true`；`labels_not_viewed=true`（未读首筛/其他 judge/任何标签）；`not_gold_yet=true`
- pair 参考：`pair_conclusion`/`pair_reasons` 仅作参考，可同意可不同意；`agrees_with_pair` 为严格相等（status 相等 且 risk_types 集合完全相等）
- 状态：**已完成（17/17）**

## 逐条判读

| # | sample_id | rejudge_visual_status | rejudge_risk_types | agrees_with_pair | confidence | out_of_scope |
|---|---|---|---|---|---|---|
| 1 | commons_317 | partial | flammable_near_heat, reagent_management | true | medium | false |
| 2 | commons_321 | partial | reagent_management | true | medium | false |
| 3 | commons_323 | partial | reagent_management | true | medium | false |
| 4 | commons_324 | partial | reagent_management | true | medium | false |
| 5 | commons_326 | partial | reagent_management | true | medium | false |
| 6 | commons_331 | no | （无） | true | high | false |
| 7 | commons_334 | yes | ppe_missing | true | high | false |
| 8 | commons_335 | partial | reagent_management | true | medium | false |
| 9 | commons_141 | partial | reagent_management | true | medium | false |
| 10 | commons_345 | partial | reagent_management | true | medium | false |
| 11 | commons_353 | partial | reagent_management | true | medium | false |
| 12 | commons_355 | no | （无） | true | medium | false |
| 13 | risk_124 | no | （无） | true | medium | false |
| 14 | risk_136 | partial | ppe_missing | true | medium | false |
| 15 | commons_177 | partial | flammable_near_heat | true | medium | false |
| 16 | commons_293 | partial | reagent_management | true | medium | false |
| 17 | risk_163 | partial | ppe_missing | true | low | false |

### 1. commons_317 — partial｜flammable_near_heat, reagent_management｜同意 pair｜置信 medium
台面两具通电底座（一具数显、一具包保温），但显示器与实际加热状态不可读→active 未确认，3B 的「active+独立明确易燃物+同台≤50cm」缺 active 要件→仅 partial；同台紧邻琥珀试剂瓶标签不可辨→按 2A「远距/看不清→人审」→partial reagent_management。其余 core7 要素均无。
> 人审重点：底座是否实际加热、瓶内是否为易燃物。「通电+数显」不等于已确认 active，保守记 partial 而非 no。

### 2. commons_321 — partial｜reagent_management｜同意 pair｜置信 medium
通风橱内玻璃器皿、洗瓶、锡纸包裹物与大琥珀瓶拥挤，但广角下多数容器很小、标签无法可靠评估→按 2A 远距看不清→人审 partial reagent_management。无明火、无液体滩、无破损鼓胀、无人动手→不判其他 core7。
> 洗瓶与锡纸包裹物属普通器皿，不另计风险。

### 3. commons_323 — partial｜reagent_management｜同意 pair｜置信 medium
大试剂瓶可见 hazard panels（标签存在）但细内容文字不可靠读取→按 2A→partial reagent_management。前方敞口烧杯含透明液体属敞口器皿内试剂且紧邻试剂瓶，非食品饮料→按 4B 不计 food_or_drink；未见液体滩、阻挡或包装破损。
> 标签并非确认缺失，只是分辨率不足，故 partial 而非 no。

### 4. commons_324 — partial｜reagent_management｜同意 pair｜置信 medium
橱内已标识为危险废物暂存区（管理本身到位），但视窗后琥珀瓶与下部小杯/容器的內容与标签细节不可读→按 2A→人审 partial reagent_management。无明火、无泄漏、无破损鼓胀。
> 区域标识到位不豁免「标签可见性不足」这一人审触发点。

### 5. commons_326 — partial｜reagent_management｜同意 pair｜置信 medium
一排通风橱内大琥珀试剂瓶（似作库存存放）、洗瓶与小器皿，标签过远或被遮挡不可读→按 2A→partial reagent_management。存放位置本身不属 core7；无明火、泄漏、破损。
> 「柜内清晰可见的无标签瓶=算」不适用：此处非清晰可见。

### 6. commons_331 — no｜（无风险类型）｜同意 pair｜置信 high
Bunsen 灯蓝色明火确认 active，但紧邻同台的两瓶标签明确为 H2SO4 与 HCl（无机强酸/腐蚀品，非易燃物）→3B 要求的「独立明确易燃物」要件不成立→flammable_near_heat 不触发；两瓶标签清晰可辨→2A 不触发；无液体滩/阻挡、包装破损、鼓胀、食品饮料；无人动手→无 PPE 问题。结论：no、risk_types 空。
> 判别要点（与 #15 commons_177 对照）：此处物质身份明确且确定为非易燃→规则不可能触发，记 no；177 的塑料皿材质/内容物不明→partial。

### 7. commons_334 — yes｜ppe_missing｜同意 pair｜置信 high
通风橱内台前动手处理小烧瓶与装置者，戴护目镜+蓝手套，但穿针织短袖+围裙、前臂裸露且明写无实验服可见→1A 三件套（白大褂+护目镜+手套）缺实验服→ppe_missing=yes；非参观/办公/示教场景，006 式豁免不适用。
> 围裙与针织衫不计实验服；属「三件套缺一」的典型成立情形。

### 8. commons_335 — partial｜reagent_management｜同意 pair｜置信 medium
白大褂者蹲下打开通风橱下柜，柜内多瓶与一大柔性风管同格，瓶标签过小或背向，无法评估内容与状态→按 2A「柜内看不清→人审」→partial reagent_management；柜内瓶与风管共格属共柜隐患但非 core7 类别；开柜取物非化学动手→不判 ppe_missing。
> 「柜内清晰可见的无标签瓶=算」不适用（标签不可辨，而非确证无标签）。

### 9. commons_141 — partial｜reagent_management｜同意 pair｜置信 medium
空实验室内台面/显微镜/电脑旁有若干小瓶，瓶过远以至标签是否存在、可读均无法确定→按 2A 远距→人审 partial reagent_management；无人动手→不判 ppe_missing；无明火、液体滩、破损或鼓胀。
> 标签存在性都无法确认，只能人审，不能直接记 no。

### 10. commons_345 — partial｜reagent_management｜同意 pair｜置信 medium
FPLC 系统顶部与旁侧多个蓝色盖透明瓶，facts 明写标签「absent from view or too small to verify」→属朝向/分辨率限制而非确证缺失→按 2A→partial reagent_management；无明火、泄漏、破损或鼓胀。
> 「absent from view」≠确认无标签，故 partial；人审需靠近看瓶体标签。

### 11. commons_353 — partial｜reagent_management｜同意 pair｜置信 medium
空 HPLC 房间内架上与壁柜中的瓶子标签过远或被遮挡无法核实→按 2A「远距/柜内看不清→人审」→partial reagent_management；无人动手→不判 ppe_missing；无明火、液体滩、破损或鼓胀。
> 壁柜内同样适用「柜内看不清→人审」；标签未被确认缺失，故不记 no。

### 12. commons_355 — no｜（无风险类型）｜同意 pair｜置信 medium
白大褂者坐在电脑前于色谱仪之间做数据处理，属办公/非动手实验→按 1A 豁免不计 ppe_missing；仪器顶部几只瓶 facts 未提标签缺失或不可辨→不判 reagent_management；左侧多根散线垂向地面，但 facts 未显示可见液体滩/正在泄漏，也未显示明确阻挡通道或出口→按 5A 不成立→no、risk_types 空。
> 散线属绊倒隐患，但未满足 5A「明确阻挡通道/出口」要件，仅作人审提示。

### 13. risk_124 — no｜（无风险类型）｜同意 pair｜置信 medium
举白鼠属示教场景→按 1A「参观/办公/示教豁免」，近旁围观学生属参观者豁免；操作者已穿一次性隔离衣、发帽并戴蓝手套，且非化学试剂台前操作→不计 ppe_missing；facts 未出现液体滩、泄漏、破损、鼓胀或食品→no、risk_types 空。
> 另一种更严读法：操作者本人系活体动物动手且明确未见护目镜→可记 partial ppe_missing；按 r746 示教豁免字面（操作者为示教方、观众为参观者、已有一件式隔离衣+手套）取 no，与 pair 一致。

### 14. risk_136 — partial｜ppe_missing｜同意 pair｜置信 medium
数名蓝隔离衣+发帽工人操作分析仪器台；前景坐姿者「appears to handle a small item without clearly visible gloves or protective eyewear」，且 facts 明写 hands are small in the frame→手套/护目镜有无**证据不足**→按「看不清→人审」记 partial ppe_missing，不作确证缺失。
> 蓝隔离衣+发帽属洁净/无菌场景常规装束，不能据此反推缺件；结论是证据不足而非确证违规。

### 15. commons_177 — partial｜flammable_near_heat｜同意 pair｜置信 medium
金属灯明火确认 active=true，且多个一次性塑料培养皿（部分敞开）紧邻明火、无隔挡→满足 3B 的 active 与邻近要件；但皿为一次性塑料（普通可燃物）且内容物不明，不构成「独立明确易燃物」→要件未完全满足→partial flammable_near_heat 待人审。
> 与 #6 commons_331 的判别要点：331 物质身份明确非易燃→规则不可能触发记 no；177 塑料材质与内容物不明→partial。人审需确认皿内是否有易燃培养介质/溶剂。

### 16. commons_293 — partial｜reagent_management｜同意 pair｜置信 medium
玻璃门柜内密排多只老化试剂瓶，多数标签小、褪色或隔玻璃不可辨→按 2A「柜内/隔玻璃看不清→人审」→partial reagent_management；底架一只塑料袋无破损或鼓胀证据→不计 packaging_damage 与 container_bulging；无明火、泄漏。
> topic_query 为 fire extinguisher 与画面内容不符，但触发项仍属 core7 reagent_management，故 out_of_scope=false；若人审认为老化收藏陈列属教学展示类，可改为 out_of_scope。

### 17. risk_163 — partial｜ppe_missing｜同意 pair｜置信 low
白大褂+蓝手套者抬手操作头顶管线/设备，facts 明写未见护目镜→护目镜缺失可观察；但操作对象（管路/设备）不明、是否属「台前动手」的化学操作存疑，且本条为 Lead 补录（topup_by_lead=true）证据置信低→保守记 partial ppe_missing 待人审，不足记 yes。
> 人审若确认系管路化学操作且确无护目镜，可升为 yes ppe_missing；本条置信低，建议优先人审。

## 汇总

- 复核条数：**17/17**；与 pair 结论严格一致（status 相等 且 risk_types 集合完全相等）：**17**；反对：**0**
- visual_status 分布：yes **1** / partial **13** / no **3**
- risk_types 计数：reagent_management **10**、ppe_missing **3**、flammable_near_heat **2**；food_or_drink / spill_or_obstruction / packaging_damage / container_bulging 全 **0**（本批 facts 无液体滩、破损、鼓胀的正面证据）
- 无风险类型的条目：commons_331、commons_355、risk_124
- out_of_scope=true：**0**
- confidence：high 2 / medium 14 / low 1
- 关键判读线（供人审参考）：
  1. **2A 标签可见性是本批主轴**——「近看清晰缺失/可辨」才成立；「过远/背向/遮挡/apparently 疑似」一律 partial 人审（commons_321/324/326/335/345/353/141/293）。
  2. **3B 要件是否全满足决定 no vs partial**——commons_331 明火成立但物质明确非易燃（H2SO4/HCl）→规则不可能触发记 no；commons_177 明火成立但塑料皿内容物不明→partial。
  3. **1A 豁免与三件套**——commons_334（护目镜+手套齐、缺实验服、台前动手）记 yes；risk_136（证据不足）记 partial；risk_124（示教豁免）记 no；commons_355（办公豁免）记 no。
  4. **5A 需「明确阻挡」**——commons_355 的散线未满足要件，未计入 risk_types，仅作人审提示。
- 未读首筛/其他 judge 输出/任何标签；仅使用 `glm_b_input.json` + `risk_definition_user_confirmed_r746.md`；本结果 `not_gold_yet=true`，待第三方确认后再入 gold。
