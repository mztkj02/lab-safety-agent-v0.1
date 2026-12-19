# Kimi 45图AI yes风险对象bbox弱标签（r751）

> **AI估算弱标签，不是人工GT、不是bbox验收。** 仅用于弱监督、证据定位与人工复核；不得作为独立测试集。未修改A3、风险标签、default、blind或gold。

## 1. 范围与方法

- 输入：`kimi_risk_type_audit_r746.json` 的19项AI yes（17图）及 `a3_ai_risk_labels_v1.json` 的yes/review flags。
- 对17张原图逐张执行 `read_image`；对#03/#06/#10/#13/#27/#33/#34/#35/#39/#41/#43的目标区域制作并读取4倍裁剪，坐标仍按原图像素记录。
- 坐标为原图零基 `[x1,y1,x2,y2]`，右下边界exclusive；所有框均校验在图像边界内且宽高非零。
- `confidence` 是AI对定位/对象边界的置信度，不是风险类别 verdict 的验收置信度。低分辨率拼版保留low/med，未硬拆不可靠小对象。
- Overlay中 `F1O1H` = finding 1 / object 1 / high；M=med，L=low。图例给出完整finding id、risk_type、role和confidence。

## 2. 汇总

|指标|数量|
|---|---:|
|AI yes findings|19|
|含至少一个bbox的findings|19|
|unclear（空bbox）findings|0|
|涉及原图|17|
|bbox objects合计|45|

|risk_type|bbox objects|
|---|---:|
|ppe_missing|1|
|reagent_management|24|
|flammable_near_heat|14|
|food_or_drink|4|
|spill_or_obstruction|0|
|packaging_damage|0|
|container_bulging|2|

**19/19 findings均有可用定位框，unclear=0。** #35/#39等仍为低置信弱标签，不等于人工确认。

## 3. 逐finding bbox

|图 / finding_id|risk_type|bbox objects（原图xyxy）|finding conf|证据与关系|
|---|---|---|---|---|
|#03 `#03-reagent-1`|reagent_management|offending_reagent_bottle: `[124, 146, 170, 232]` (high)|high|原图及4倍裁剪可见小瓶轮廓和极淡手写字迹，无可辨规范标签。 框住审计所指的中央小瓶；右侧带手写品名大瓶不计入。|
|#04 `#04-flammable_near_heat-1`|flammable_near_heat|heat_source: `[108, 25, 375, 285]` (high)<br>nearby_flammable: `[90, 263, 368, 335]` (high)|high|原图可见高温警示、绿色指示灯及木质托盘纹理和支撑脚。 设备底面与木托盘直接接触，无可见隔挡。|
|#06 `#06-reagent-1`|reagent_management|offending_reagent_bottle: `[378, 51, 460, 160]` (high)<br>offending_reagent_bottle: `[171, 274, 230, 347]` (med)|med|原图和右侧4倍裁剪确认白色广口瓶与前方小瓶的可见瓶身均无规范标签。 仅框可清楚分离的两只瓶；审计提及的另一只广口瓶若指右缘遮挡部分，不另行硬框。|
|#10 `#10-flammable_near_heat-1`|flammable_near_heat|heat_source: `[20, 140, 221, 324]` (high)<br>nearby_flammable: `[35, 132, 94, 146]` (med)<br>nearby_flammable: `[218, 143, 251, 282]` (med)|med|原图及顶部4倍裁剪可见高温箱、纸张和右侧纸箱的相对位置。 纸张位于箱体顶面左侧，纸箱与箱体右侧紧邻，均未见有效隔挡。|
|#13 `#13-reagent-1`|reagent_management|offending_reagent_container: `[18, 151, 65, 232]` (high)<br>offending_reagent_container: `[64, 151, 112, 237]` (high)<br>offending_reagent_container: `[39, 137, 72, 180]` (med)<br>offending_reagent_container: `[73, 137, 110, 178]` (med)|med|原图及中层4倍裁剪可见多个白色大壶，前排字迹不可辨，未见规范印刷标签。 四框对应中层左侧前后两排白色壶；遮挡处框仅覆盖可估计的整体范围。|
|#18 `#18-food_or_drink-1`|food_or_drink|exposed_food: `[322, 57, 425, 216]` (high)|high|原图可见红色袋身食品字样和敞开的袋顶。 只框已开口零食袋，不把旁边金属罐计入食品风险。|
|#27 `#27-container_bulging-1`|container_bulging|severely_deformed_container: `[126, 244, 180, 331]` (med)|med|原图及柜顶4倍裁剪显示该纸箱侧面明显塌扭，超过自然折痕。 按7A广义容器/包装定位严重变形纸箱；右侧开箱和相邻纸箱不另作风险对象。|
|#29 `#29-container_bulging-1`|container_bulging|severely_deformed_container: `[0, 66, 77, 200]` (high)|high|原图可见最左上纸箱整体轮廓失去长方体形状，顶部和侧面均塌陷。 框限严重变形纸箱；下方黑色袋状物和气瓶不计入。|
|#33 `#33-reagent-1`|reagent_management|offending_reagent_container_group: `[805, 46, 879, 110]` (low)<br>offending_reagent_container: `[829, 96, 898, 164]` (high)<br>offending_reagent_container: `[937, 125, 993, 178]` (med)|med|原图右拼图及4倍裁剪可见多个玻璃试剂瓶/罐；大玻璃罐内含液体。 均位于原图右拼图；后方小瓶分辨率有限，故使用组合框且低置信，不逐瓶硬拆。|
|#33 `#33-flammable_near_heat-1`|flammable_near_heat|heat_source: `[858, 22, 1005, 133]` (high)<br>nearby_flammable: `[884, 24, 1026, 108]` (high)<br>nearby_flammable: `[795, 89, 906, 163]` (med)<br>nearby_flammable: `[999, 74, 1035, 164]` (med)|med|原图右拼图可见绿色指示灯及顶部纸张、周围塑料袋和右侧纸箱。 纸张直接接触设备顶部，塑料袋和纸箱位于左右近邻，无可见隔挡。|
|#34 `#34-ppe_missing-1`|ppe_missing|person_region: `[130, 68, 200, 203]` (high)|med|原图及左上4倍裁剪可见实验服、口罩和双手操作；未见护目镜，手部似裸露。 人员框用于定位PPE证据；可见手部似未戴手套，面部未见护目镜，不对画面外PPE作推断。|
|#34 `#34-flammable_near_heat-1`|flammable_near_heat|heat_source: `[626, 291, 724, 436]` (high)<br>nearby_flammable: `[604, 262, 650, 345]` (high)<br>nearby_flammable: `[619, 388, 666, 443]` (med)|med|原图右下小图及4倍裁剪可见蓝色亮显、左侧白色塑料袋和下方红色容器。 白色塑料袋悬挂在设备左侧，红色塑料容器处于设备下方近邻。|
|#35 `#35-reagent-1`|reagent_management|offending_reagent_container: `[657, 8, 678, 50]` (med)<br>offending_reagent_container: `[676, 9, 699, 52]` (med)<br>offending_reagent_container: `[718, 8, 736, 55]` (med)<br>offending_reagent_container: `[733, 7, 749, 55]` (low)|low|原图及右上柜4倍裁剪支持若干白瓶标签缺失/不可辨；源图较小，具体瓶界仍需人审。 仅框右上小图顶层可分离的无/不可辨标签白瓶；有清楚标签的右侧蓝盖瓶和橙色标签瓶不计。|
|#36 `#36-reagent-1`|reagent_management|offending_reagent_container: `[33, 14, 200, 301]` (high)<br>offending_reagent_container: `[191, 73, 307, 296]` (high)<br>offending_reagent_container: `[305, 65, 480, 293]` (high)<br>offending_reagent_container: `[474, 83, 597, 286]` (high)<br>offending_reagent_container: `[582, 104, 633, 282]` (med)|high|原图近景清晰显示五只白色塑料壶及其无标签可见瓶身。 五框对应上层五只大塑料壶，均未见规范标签；不改A3容器计数。|
|#39 `#39-reagent-1`|reagent_management|offending_reagent_container: `[45, 151, 64, 185]` (med)<br>offending_reagent_container: `[52, 116, 102, 181]` (med)<br>offending_reagent_container: `[131, 133, 160, 178]` (low)<br>offending_reagent_container: `[157, 135, 200, 184]` (low)|low|原图及4倍裁剪可见多个玻璃容器；因源图仅260×347，后两框瓶界和标签状态需复核。 只框中上部非一次性玻璃试剂瓶/罐；纸杯、普通饮品杯和黄色罐不作为本项依据。|
|#41 `#41-food_or_drink-1`|food_or_drink|exposed_food: `[63, 190, 87, 212]` (high)<br>exposed_food: `[105, 229, 169, 324]` (med)|high|原图及4倍裁剪可清楚定位橘子和红色果蔬。 橘子完全裸露；红色果蔬位于开口袋中。旁边带盖饮料瓶不计。|
|#42 `#42-food_or_drink-1`|food_or_drink|opened_drink: `[233, 107, 275, 227]` (high)|high|原图可见杯内分层饮料和穿过杯盖的红色吸管。 框包含杯体、杯盖和吸管；其他带盖瓶不计入。|
|#43 `#43-flammable_near_heat-1`|flammable_near_heat|heat_source: `[47, 132, 164, 287]` (high)<br>nearby_flammable: `[3, 0, 73, 184]` (high)|high|原图及4倍裁剪可见蓝色高温箱通电显示与左侧悬挂实验服。 实验服为织物，紧邻高温箱左侧且中间无隔挡；右侧其他热源不是本框组必需证据。|
|#45 `#45-reagent-1`|reagent_management|offending_reagent_bottle: `[104, 85, 185, 311]` (high)|high|原图近景清楚显示洗瓶弯嘴、液体和无标签瓶身。 框包含弯嘴和瓶身；旁边烧杯、工具不重复计入。|

## 4. Overlay目检

|文件|覆盖图|read_image目检|
|---|---|---|
|`kimi_risk_type_bbox_overlay_r751_01.png`|#03/#04/#06/#10|框、finding/object编号、置信度和图例可见；热源与可燃物关系可辨|
|`kimi_risk_type_bbox_overlay_r751_02.png`|#13/#18/#27/#29|框在目标瓶/食品袋/变形纸箱上；编号与图例完整|
|`kimi_risk_type_bbox_overlay_r751_03.png`|#33/#34/#35/#36|双finding的#33/#34以F1/F2区分；#33图例含F2O4；小拼版框需结合原图复核|
|`kimi_risk_type_bbox_overlay_r751_04.png`|#39/#41/#42/#43|低置信#39框保留；食品/饮料及热源—实验服定位可见|
|`kimi_risk_type_bbox_overlay_r751_05.png`|#45|洗瓶弯嘴和瓶身框完整|

五张最终overlay均已再次 `read_image` 目检。密集小图的编号可能相邻，完整role/conf以图例和JSON为准。

## 5. 使用限制

- 这些是**AI弱标签 / AI估计原像素框**，不是人类标注GT，也不是对r746 AI yes verdict或bbox质量的验收。
- 只能用于弱监督、证据定位、人审排序与规则探索；使用前必须人工复核，尤其是#33后方组合框、#35、#39的小图/遮挡对象。
- **不得作为独立测试集**，不得据此报告检测精确率、召回率、FPR或验收通过率。
- 本任务没有修改A3、`risk_types_gt`、default、blind、gold或原始图像；没有git commit/push。
- 热源active仍沿用AI静帧观察，通电灯不等于已测得温度；15秒余热无法从单张静帧验证。
