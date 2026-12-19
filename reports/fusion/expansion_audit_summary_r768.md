# 扩展池Kimi首筛汇总 r768（199图；AI首筛非gold）

- 605张扩展池中先筛 **199张**：incident全118 + risk_topic高危子集81（bunsen/reagent/chemical storage/hazardous waste/sharps/goggles；不是95）；剩余406未筛。
- **core7：yes 17 / partial 6 / no 176**；safety_relevant 119；active yes 22/unclear 9。
- core7 yes类型：{'ppe_missing': 7, 'food_or_drink': 2, 'flammable_near_heat': 1, 'reagent_management': 7}；partial类型：{'ppe_missing': 3, 'reagent_management': 3}；扩展风险观察：{'chemical_container_storage': 10, 'open_liquid_container': 13, 'cable_management': 1, 'dirty_floor': 4, 'gas_cylinder_label_wear': 1}（24图）。
- 按组：incident {'no': 109, 'partial': 3, 'yes': 6}；risk {'no': 67, 'yes': 11, 'partial': 3}。

## core7 阳性19图（yes14 + partial5；待3模型共识/人审）
| ID | 组 | status | 类型 | active | evidence |
|---|---|---|---|---|---|
| incident_005 | incident | partial | ppe_missing | no | 前景有大片黑色反光液体，数名穿银色防护服的人员在边缘作业。另有几名仅穿T恤和迷彩裤的人员站在液体边缘，未见完整呼吸或手部防护，但其是否正在直接处置不清楚。 |
| incident_018 | incident | yes | ppe_missing | no | 一名男子穿普通T恤，向敞口蓝色大桶内倾倒大量深色液体，未见护目镜、面罩或防护服。其靠近桶口操作，只有单手可见戴手套，另一只手被遮挡；桶内液体和敞口状态清晰可见。 |
| incident_022 | incident | partial | ppe_missing | no | 多名穿防化服人员在污染库房内处置桶和装废料的大容器，地面覆盖泥浆与碎屑。中间戴黄色安全帽、背向镜头的人员无法确认是否有呼吸或面部防护，其余可见人员佩戴面罩。 |
| incident_048 | incident | yes | ppe_missing | no | 两名人员俯身直接整理塑料布和袋装物品，虽穿白色防护服并戴手套，但未见护目镜或呼吸/面部防护。周围有多件塑料包裹物，显示其正在进行实际清理操作。 |
| incident_049 | incident | yes | ppe_missing | no | 住宅外的警戒线清理区内，数名穿白色防化服、靴套和呼吸防护的人员正在搬运物品。右侧一名仅穿高可视背心和普通衣物的人员戴橙色手套，弯腰直接搬运袋子/桶，未见面部或呼吸防护。 |
| incident_058 | incident | yes | food_or_drink | no | 左侧人员穿全身防化服、手套和呼吸面罩，正在展示手持容器。紧邻的两名普通着装男子分别用瓶和杯饮水，饮品正在污染清理工作现场被实际饮用。 |
| incident_059 | incident | yes | food_or_drink | no | 多名穿白色防化服、手套和黄色靴套的人员正在黑色容器内给狗冲洗，狗戴蓝色嘴套。右下角清理作业台上有一罐已开拉环的饮料，罐口清楚暴露。 |
| incident_063 | incident | partial | ppe_missing | yes | A historical illustration depicts open flames and smoke on a table while a person in period clothing reaches t |
| incident_114 | incident | yes | ppe_missing | yes | A performer stands immediately beside a very large fireball and burning props, with sparks spreading through t |
| risk_022 | risk_topic | yes | flammable_near_heat | yes | A lit burner heats an open-neck flask of blue liquid on a tripod. Several loose pieces of white paper lie on t |
| risk_044 | risk_topic | partial | reagent_management | no | A clear stoppered glass bottle stands close to the camera on a wooden counter near a sink. No contents label i |
| risk_049 | risk_topic | yes | reagent_management | no | Two large clear reagent reservoirs with orange closures and tubing stand beside a BioTek liquid dispenser. No  |
| risk_050 | risk_topic | yes | reagent_management | no | A stoppered 1000 ml glass reagent bottle contains a yellow liquid in an isolated product-style photograph. Man |
| risk_052 | risk_topic | yes | reagent_management | no | A small clear glass vial contains dark blue liquid and its threaded neck is visibly uncapped. The close-up con |
| risk_053 | risk_topic | yes | reagent_management | no | An amber reagent bottle stands uncapped beside its removed glass stopper in a clean product-style view. The cl |
| risk_057 | risk_topic | partial | reagent_management | no | An open-front reagent cabinet contains many bottles arranged on three shelves. Numerous labels are visible but |
| risk_062 | risk_topic | yes | reagent_management | no | A close product-style view shows a clear laboratory bottle with a blue screw cap and volume graduations. No co |
| risk_066 | risk_topic | yes | reagent_management | no | A capped amber Rhodamine B reagent bottle is shown close-up. The main chemical name remains readable, but the  |
| risk_067 | risk_topic | partial | reagent_management | no | A historical photograph shows a seated man surrounded by dense racks of glass tubes and numerous small contain |
| risk_068 | risk_topic | yes | reagent_management | no | An uncapped clear vial containing yellow liquid stands directly in front of a labeled Sodium ethoxide containe |
| risk_074 | risk_topic | yes | ppe_missing | no | A person in a lab coat is actively pouring liquid from a glass vessel into a laboratory waste funnel. Her pour |
| risk_101 | risk_topic | yes | ppe_missing | no | In a historical black-and-white laboratory photograph, a woman in a lab coat handles glass separation apparatu |
| risk_104 | risk_topic | yes | ppe_missing | no | Three students wear white lab coats and clear eye protection during a practical chemistry session. The student |

## 扩展风险观察22图（非核心7；r761扩展类）
| ID | 扩展类型 | 证据 |
|---|---|---|
| incident_001 | chemical_container_storage | 大量桶装容器杂乱堆叠，许多桶横倒并散落于泥土地面。右侧地面有浅色斑块，但无法确认是泄漏液体，也不存在可辨识的通道或出口阻挡。 |
| incident_018 | open_liquid_container | 一名男子穿普通T恤，向敞口蓝色大桶内倾倒大量深色液体，未见护目镜、面罩或防护服。其靠近桶口操作，只有单手可见戴手套，另一只手被遮挡；桶内液体和敞口状态清晰可见。 |
| incident_020 | cable_management,chemical_container_storage,dirty_floor | 烟尘弥漫的库房内，一名橙色全身防护人员正在桶旁操作，多个金属桶倾倒在台架上。地面遍布碎屑、污迹及多根盘绕管线，行走面杂乱。 |
| incident_021 | dirty_floor | 大型库房内弥漫明显黄褐色烟尘，能见度较低，远处有防护人员作业。地面覆盖污物和碎屑，右侧堆放大量黑色桶，但未见明确活动热源或正在喷出的液体。 |
| incident_022 | dirty_floor | 多名穿防化服人员在污染库房内处置桶和装废料的大容器，地面覆盖泥浆与碎屑。中间戴黄色安全帽、背向镜头的人员无法确认是否有呼吸或面部防护，其余可见人员佩戴面罩。 |
| incident_023 | chemical_container_storage | 蓝色防化服人员提着两个桶穿过烟尘弥漫的库房，前景右侧有一只表面严重锈蚀、顶部敞开的金属桶。周围还有桶和清理设备，未见桶内液体表面。 |
| incident_024 | chemical_container_storage,dirty_floor | 两名橙色全身防化服人员在烟尘中使用带软管的清理设备，近景有两只黑色锈蚀桶，顶部可见残留物。地面潮湿且有碎屑和清理残留，未见活动火焰。 |
| incident_083 | open_liquid_container | A worker in a white protective suit handles a metal chute beside a large tanker. A small clear open- |
| risk_004 | open_liquid_container | This book illustration depicts a beaker and thermometer supported above a burner and retort stand. N |
| risk_006 | open_liquid_container | The illustration depicts vapor rising from an evaporating dish mounted above a burner. The setup ind |
| risk_007 | open_liquid_container | A drawn beaker contains bubbling liquid and sits above a burner with a support stand. The depiction  |
| risk_009 | open_liquid_container | This illustration depicts a burner heating an inclined test tube beside a beaker and a graduated gla |
| risk_010 | open_liquid_container | The illustration shows a visible burner flame heating an inclined test tube, with vapor leaving its  |
| risk_011 | open_liquid_container | A drawn flame heats an inclined test tube that emits vapor at its open end. Four small dishes of mat |
| risk_019 | gas_cylinder_label_wear | An orange metal camping-fuel cartridge with an attached burner stands unlit on a laboratory bench. T |
| risk_022 | open_liquid_container | A lit burner heats an open-neck flask of blue liquid on a tripod. Several loose pieces of white pape |
| risk_049 | chemical_container_storage | Two large clear reagent reservoirs with orange closures and tubing stand beside a BioTek liquid disp |
| risk_050 | chemical_container_storage | A stoppered 1000 ml glass reagent bottle contains a yellow liquid in an isolated product-style photo |
| risk_052 | chemical_container_storage,open_liquid_container | A small clear glass vial contains dark blue liquid and its threaded neck is visibly uncapped. The cl |
| risk_053 | chemical_container_storage | An amber reagent bottle stands uncapped beside its removed glass stopper in a clean product-style vi |
| risk_058 | open_liquid_container | An open beaker containing clear liquid sits beside a capped bottle handwritten with calcium chloride |
| risk_061 | open_liquid_container | An old book illustration shows a distillation flask connected to a condenser and several open test t |
| risk_062 | chemical_container_storage | A close product-style view shows a clear laboratory bottle with a blue screw cap and volume graduati |
| risk_068 | chemical_container_storage,open_liquid_container | An uncapped clear vial containing yellow liquid stands directly in front of a labeled Sodium ethoxid |

## 边界/下一步
- **仅Kimi单次AI首筛，非gold/非人工/非验收**；很多incident阳性是清理/表演/历史场景，未必符合用户教学实验室动手口径；试剂阳性有产品图（开盖/无塞）可能out-of-scope。
- 下一步：将core7阳性19图送3个不同模型独立判定→两票一致→第三模型复判→一致金标/否则人审（沿用用户r761流程）；扩展阳性另列；未筛406可继续。
- 这199图来自新来源扩展池，与已用图hash不重叠且未训练→可作独立test候选；但在标注/holdout冻结前不宣称独立test。
