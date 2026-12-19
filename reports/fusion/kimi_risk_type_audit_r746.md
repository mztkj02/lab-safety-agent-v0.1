# Kimi 真实EHS 45图×7类风险AI视觉复核（r746）

> **AI visual audit / 新风险类型探索标注，不是人工金标、不是验收。未写入、未替换 `risk_types_gt`、gold或任何CSV。**

## 1. 覆盖与方法

- 覆盖：**45/45**；与A3 CSV逐图路径一致。5张3×3接触表全部使用`read_image`阅读；其中**39张**进一步读取原图，只有低风险且未见歧义的#11/#24/#30/#31/#32/#38未另读原图。
 - 判定严格使用用户确认的1A/2A/3B/4B/5A/6A/7A；`partial`表示需人审的相关线索，`unable_to_check`表示对象/区域不可检查。
 - 未做容器数量重标；未改data、CSV、default、blind或gold。

## 2. 类型计数

|风险类型|yes|partial|unable_to_check|no|
|---|---:|---:|---:|---:|
|ppe_missing|1|3|0|41|
|reagent_management|8|9|4|24|
|flammable_near_heat|5|3|0|37|
|food_or_drink|3|6|0|36|
|spill_or_obstruction|0|0|0|45|
|packaging_damage|0|0|0|45|
|container_bulging|2|1|5|37|

合计：**19项yes**，分布于**17图**。`active_heat`：yes=5，unclear=6，no=34。

### active_heat索引

- yes：#04、#10、#33、#34、#43（均见通电显示/指示灯；具体升温阶段仍需现场核实）。
- unclear：#06、#08、#09、#20、#35、#39（热源/疑似热源存在，但静帧没有足够活动指示，不能判断15秒余热窗口）。

## 3. 逐图结果（45/45）

|图|risk_types_present（仅yes）|active_heat|partial / unable_to_check|可见证据（yes）|
|---|---|---|---|---|
|#01|—|no|—|—|
|#02|—|no|reagent_management=partial：多排试剂瓶多数有标签，但后排及底层小瓶标签因距离/分辨率不可逐瓶辨清；按2A转人审，不判yes。|—|
|#03|reagent_management|no|—|**reagent_management**：近景中央偏左白色小试剂瓶仅有极淡手写痕迹、无可辨规范标签；属非普通器皿，符合2A。|
|#04|flammable_near_heat|yes|—|**flammable_near_heat**：高温箱正面有注意高温标识、左下绿色电源灯亮；设备直接置于可明确识别的木制托盘上，热源与可燃木材无隔挡且紧贴。|
|#05|—|no|ppe_missing=partial：人员背对镜头在生物安全柜前操作，穿白色实验服；手部伸入柜内且面部不可见，手套/护目镜无法核实，不保守误判yes。<br>reagent_management=unable_to_check：大量培养皿/小容器为远景且被人员、柜体遮挡，标签不可逐件检查。<br>container_bulging=unable_to_check：小容器远距且遮挡，无法可靠检查细微形变；未见明显鼓胀。|—|
|#06|reagent_management|unclear|flammable_near_heat=partial：左上带锅电热设备与红黄纸箱同台面紧邻，纸箱为明确可燃物；但未见火焰/通电发热灯，active无法由静帧确认，故不判yes。|**reagent_management**：右侧两个白色广口塑料瓶及前方小塑料瓶在近景中完全无可见标签，非普通饮水/教学器皿，符合2A。|
|#07|—|no|reagent_management=partial：前排瓶（含两只袋装瓶）标签可见；后排深色瓶仅部分露出，标签不可逐瓶辨清，按2A人审。|—|
|#08|—|unclear|—|—|
|#09|—|unclear|—|—|
|#10|flammable_near_heat|yes|reagent_management=partial：玻璃门内三个容器/器皿反光且距离较远，标签无法逐一辨清，按2A人审。<br>container_bulging=unable_to_check：门内容器受玻璃反光遮挡，无法可靠检查形变。|**flammable_near_heat**：高温箱通电显示亮起；箱体顶部左侧有纸张、右侧紧邻棕色纸箱，均为明确可燃物，距离近且无有效隔挡。|
|#11|—|no|—|—|
|#12|—|no|reagent_management=partial：玻璃门内瓶罐和金属盒有反光/遮挡，标签不可逐件辨清。<br>container_bulging=partial：上层左侧白色透明袋呈明显枕头状鼓起，但无法确认是否密封包装及是否异常充气，按7A灰区人审。|—|
|#13|reagent_management|no|—|**reagent_management**：中层左侧多个白色大塑料壶在近景下无规范标签，个别仅见极淡且不可辨的手写痕迹；非普通器皿，符合2A。|
|#14|—|no|food_or_drink=partial：前方透明袋内黄色/白色块状物可能为食品，也可能是耗材；材质及食用状态不能从图中确认，不判yes。|—|
|#15|—|no|ppe_missing=partial：前景人员穿便服站立，背景人员穿白T恤坐于台旁；未见明确动手操作，且人员身份/参观豁免不明，不直接判yes。<br>reagent_management=unable_to_check：右侧台面容器被人物遮挡且为远景，标签不可检查。<br>container_bulging=unable_to_check：右侧容器被遮挡，无法可靠检查形变。|—|
|#16|—|no|—|—|
|#17|—|no|reagent_management=partial：后方架子上小瓶/培养容器为远景且遮挡，标签不可逐件辨清。<br>food_or_drink=partial：台前娃哈哈饮品多连包外膜明显敞开、饮品瓶外露；但单瓶瓶盖仍似密封，是否达到4B已开封/暴露口径需人审。|—|
|#18|food_or_drink|no|—|**food_or_drink**：台面中央红色袋身清晰标示黑松露火腿味苏打饼干，袋顶敞开，属于实验室台面已开封食品。|
|#19|—|no|food_or_drink=partial：蓝色卡通零食袋、红色袋及小包装袋靠近笔记本电脑；红色袋有皱折但袋口/内容物暴露不清楚，是否已开封需人审。|—|
|#20|—|unclear|flammable_near_heat=partial：明确高温警示设备顶部覆盖/放置大透明塑料袋，塑料为可燃物且直接接触；唯active不能确认，故不判yes。|—|
|#21|—|no|—|—|
|#22|—|no|reagent_management=partial：前排瓶均有标签；后排两个白色大容器被遮挡，可见面无完整标签但无法排除标签位于遮挡面/背面，转人审。|—|
|#23|—|no|reagent_management=partial：多数瓶身有标签，但后排/下层小瓶距离远，标签文字及完整性无法逐瓶核实。|—|
|#24|—|no|—|—|
|#25|—|no|reagent_management=partial：左下绿色液体透明瓶无标签但外观像普通饮水瓶，身份不明；右侧玻璃柜内白壶标签不可辨，需人审而非强行计2A。|—|
|#26|—|no|reagent_management=unable_to_check：背景柜和台面容器均为远景，标签无法可靠检查。<br>container_bulging=unable_to_check：右下透明袋内物品及远处容器分辨率不足，无法可靠判断异常形变。|—|
|#27|container_bulging|no|—|**container_bulging**：柜顶左中部至少一只纸箱侧面大面积塌陷、扭曲并失去原有长方体形状，超过轻微凹陷/自然折痕；右侧箱盖打开本身不作为依据。|
|#28|—|no|—|—|
|#29|container_bulging|no|—|**container_bulging**：最左上方纸箱顶部及侧面明显塌陷、扭曲，整体轮廓严重变形，超过轻微凹陷；气瓶外形正常。|
|#30|—|no|—|—|
|#31|—|no|—|—|
|#32|—|no|—|—|
|#33|reagent_management<br>flammable_near_heat|yes|—|**reagent_management**：右拼图加热炉顶部多个玻璃试剂瓶/罐近景无可见标签，炉注亦称未知液体；非普通饮用器皿，符合2A。<br>**flammable_near_heat**：右拼图active加热炉顶部/旁侧可见纸张、透明塑料袋及纸箱等明确可燃物，直接接触或紧邻且无隔挡。|
|#34|ppe_missing<br>flammable_near_heat|yes|reagent_management=unable_to_check：各小图内实验容器过远，无法检查标签。<br>food_or_drink=partial：右上台面有绿色饮料瓶、零食包装和杯子，图注指实验室内饮食；但瓶盖/零食袋开封状态在小图中不能可靠确认，不判yes。|**ppe_missing**：左上人员穿实验服、戴口罩，正双手操作动物架；可见手部似未戴手套且未见护目镜，三件套不完整。<br>**flammable_near_heat**：右下通电设备左侧直接悬挂白色塑料袋，下方还有红色塑料容器，均为明确可燃物且紧贴设备。|
|#35|reagent_management|unclear|ppe_missing=partial：上方中间小图人员穿实验服在柜前操作，但面部/手部过小，护目镜和手套无法核实。<br>container_bulging=unable_to_check：拼版中小瓶和气瓶细节有限，未见明显鼓胀但不能逐件检查。|**reagent_management**：右侧化学品柜近景可见若干白壶/瓶无可辨标签，图注明确指标签脱落；可见瓶身标签不完整与图注相互支持。|
|#36|reagent_management|no|—|**reagent_management**：腐蚀品柜上层五只大塑料试剂壶近景完全无可见标签，非普通器皿，清楚符合2A。|
|#37|—|no|food_or_drink=partial：前景绿色圆形容器内有白色残留/块状物，后方还有开口碗和饮料瓶；绿色容器似被透明膜/盖覆盖，是否暴露食品不明确。|—|
|#38|—|no|—|—|
|#39|reagent_management|unclear|flammable_near_heat=partial：疑似加热设备紧邻纸杯、塑料容器及右侧黄色罐，存在可燃物近邻；active不明且黄色罐内容不可辨，故不判yes。<br>food_or_drink=partial：右侧有带图案纸杯，杯口可见但内容物/饮用状态不明，不能确认opened drink。|**reagent_management**：实验台中上部多个玻璃试剂瓶/罐近景无可辨标签，非一次性烧杯等普通展示器皿，符合2A。|
|#40|—|no|—|—|
|#41|food_or_drink|no|—|**food_or_drink**：台面中央一颗橘子完全裸露于塑料袋上，右下透明袋内红色果蔬亦外露，属于暴露食品。|
|#42|food_or_drink|no|—|**food_or_drink**：电脑左侧高透明杯内可见分层饮料，杯盖插有红色长吸管，属于已开启/饮用中的饮料。|
|#43|flammable_near_heat|yes|reagent_management=partial：冰箱顶部及右侧少量瓶罐较远/遮挡，标签不可逐件辨清。|**flammable_near_heat**：左侧通电高温箱旁近距离悬挂多件实验服，冰箱侧面还有纸张；织物/纸张为明确可燃物，距热源近且无隔挡。|
|#44|—|no|—|—|
|#45|reagent_management|no|—|**reagent_management**：通风柜中央近景半透明塑料洗瓶内含液体、全瓶无标签，属于可分配试剂的实验室容器而非普通饮用器皿，符合2A；液体身份需现场核实。|

## 4. 与A3容器/热源标注对照

|图|A3|AI视觉|说明|
|---|---|---|---|
|#04|heat/active blank|active=yes; high-temperature device with green power lamp|A3 heat-source omission/field completion needed|
|#06|heat=1, active=false|active=unclear (no indicator; static frame)|state granularity, not proof A3 is wrong|
|#08|heat=1, active=true|active=unclear (no visible flame/indicator)|disagreement; needs original video/field evidence|
|#10|heat=1, active=false|active=yes (red digital display lit)|disagreement on active|
|#20|heat=0, active=false|high-temperature-warning device; active=unclear|possible A3 heat-source omission|
|#33|heat=1, active=false|active=yes (green power lamp lit)|disagreement on active|
|#34|heat=1, active=false|active=yes (blue control display/indicator lit)|disagreement on active|
|#35|heat=1, active=false|active=unclear (stirrer-like device; no indicator)|state/device identity review|
|#39|heat=1, active=false|active=unclear (heated-looking plate; no indicator)|state granularity, not proof A3 is wrong|

- #09另有设备身份待核：A3 heat=0，AI不把黑色多孔设备升级为确定热源。
- #43 heat=3/active=true与A3一致。#06/#08/#10/#33/#34/#35/#39的热源数量未提出新数值。
- 容器：本次未重新计数，无可靠数值分歧。#27/#29的严重纸箱变形按7A“任何容器/密封包装”记录，不据此改A3容器数；#36与当前A3=5一致。

## 5. 重要但超出当前5A联合条件的观察

- **#21**：纸箱堆物使通道变窄；无液体滩/泄漏，故当前`spill_or_obstruction=no`。
- **#44**：多个纸箱直接封堵双扇出口；无液体滩/泄漏，故当前`spill_or_obstruction=no`。建议另设纯通道/出口阻挡类，避免漏掉明确物理安全隐患。

## 6. 使用边界

- 本报告可供人审排序和规则探索，不得当作人工金标、验收结果或自动训练GT。
- 所有阈值/豁免/灰区按用户要求保持可调；15秒余热不能由单张静帧直接测得。
