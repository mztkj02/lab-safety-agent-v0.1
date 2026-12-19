# Kimi blind_v2 provisional-only AI复核 Part B（r750）

- reviewer：`kimi-k3.1-pro`；范围：r4 中 `human_visual_status==""`，按 sample_id 升序取 `[35:70]`，共 **35** 张原图。
- 结果：**yes 5 / partial 17 / no 13**；与 provisional 的状态完全一致 **8/35（22.86%）**（只比较 yes/partial/no，不代表风险类型一致）。
- 风险类型计数（每图可多类）：`reagent_management=7`，`spill_or_obstruction=16`；其余五类为 0。

## 逐图结果

| sample_id | provisional | Kimi | Kimi风险类型 | active heat | confidence | 可见证据与备注 |
|---|---|---|---|---|---|---|
| bv2_0054 | yes / reagent_management | yes | reagent_management | no | med | 近景黄色气瓶带手写‘空’字且仍接减压阀/压力表，图内标注明确写有‘气瓶缺状态卡’。 按清晰可见的气瓶状态标识管理问题保留；非鼓胀。 |
| bv2_0055 | yes / other | yes | reagent_management | no | high | 多只绿色带红盖化工桶近景可见，桶身未见标签，图内文字亦标注‘1621_1623无标签’。 provisional为other；按用户2A近看无标签归入reagent_management。 |
| bv2_0056 | yes / other | no | — | no | high | 黑色气瓶带阀门及瓶身标签，图内文字提示缺保护帽；未见七类口径中的标签缺失、液体泄漏或包装/容器异常。 冲突：气瓶保护帽属于other，不在本次七类目标内。 |
| bv2_0057 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | low | 小图中实验台与地面堆放大量袋物、桶和杂物，中间通行空间狭窄，图内文字称房间混乱、异味重。 纯阻挡/杂乱且无可见液体，远距小图无法确认通道或出口被明确阻断，保守不判yes。 |
| bv2_0058 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | med | 门旁及红色消防器材前堆放大量黑色和绿色袋物，明显占用近门地面空间；未见液体。 纯阻挡无液体，按任务保守口径不判yes；需人审是否构成明确通道/出口阻断。 |
| bv2_0059 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | med | 柜体/门边地面堆放大量袋物，多个红色灭火器被袋物包围，近门空间明显被占用。 纯阻挡无液体，保守不判yes；需人审对出口及消防器材可达性的影响。 |
| bv2_0060 | yes / reagent_management | yes | reagent_management | no | high | 近景多个大型白色塑料桶/罐及小容器，桶身未见可辨标签，图内文字明确提示未贴标签。 符合2A近看清晰可见的非普通容器标签缺失。 |
| bv2_0061 | yes / other | no | — | no | high | 实验设备间有大量电缆和插排，图内文字称‘插排负载过高’；未见七类目标中的清晰风险。 冲突：电气过载属于other；台面线缆不等于5A通道/出口阻挡，未见活动热源。 |
| bv2_0062 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | med | 设备之间地面堆放多个纸箱和展开纸板，占用部分行走区域；图内文字称可燃杂物太多。 纯阻挡/可燃杂物，无液体、无活动热源；是否明确阻断通道需人审，保守不判yes。 |
| bv2_0063 | yes / other | partial | spill_or_obstruction | no | high | 多根黑白电线及插线板直接散落在蓝绿色地面，线缆横跨设备间可通行区域并缠绕。 provisional为other；可见纯地面阻挡/绊倒情形但无液体，按任务保守口径不判yes。 |
| bv2_0064 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | high | 设备间地面遍布纸箱、包装、板材、工具及线缆，中间通行区域被多处物品占用。 明显纯阻挡/杂乱但未见液体，按保守口径不判yes，需人审通道边界。 |
| bv2_0065 | partial / spill_or_obstruction | partial | spill_or_obstruction | no | high | 白色方桶内盛棕色液体，旁边红桶、电动工具、纸箱和电缆占据地面；未见明确桶外液体滩。 桶内液体不算泄漏；地面物品属纯阻挡，无清晰新增液体证据，维持partial。 |
| bv2_0066 | yes / spill_or_obstruction | no | — | no | med | 前景为放有笔记本电脑的办公桌/实验桌，中央是带背包的柜体及办公椅；未见液体滩或明确通道/出口阻断。 冲突：台面物品和柜旁杂物不自动满足5A，未见其他七类目标。 |
| bv2_0067 | yes / other | partial | spill_or_obstruction | no | high | 大型设备周围地面有大量电缆、软管、气瓶/容器及纸箱，剩余通行空间狭窄且线缆横跨。 provisional为other；纯阻挡无液体，保守降为partial而非yes。 |
| bv2_0068 | partial / reagent_management | partial | reagent_management | no | low | 设备底部与电线旁可见小型瓶状/黄色物件，但画面模糊且被线缆遮挡，无法辨认容器性质和标签。 遮挡/低清，不能确认近看无标签试剂；维持人审partial，不脑补液体或类别。 |
| bv2_0069 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | high | 设备间地面大量电缆、软管和插线板缠绕并横跨可通行区域，另有纸盒和容器散落。 清晰的纯地面阻挡/绊倒迹象，无液体；按任务保守要求不判yes。 |
| bv2_0070 | yes / food_or_drink | no | — | no | high | 实验台上两瓶带完整瓶盖和包装的深色碳酸饮料，瓶口均未见打开或饮用/暴露状态。 冲突：密封饮料按4B不算；未见其他七类目标。 |
| bv2_0073 | yes / other | no | — | no | high | 窗边设备顶部放有金属桶、长杆和缠绕线缆/软管，周围未见液体、食品、人员操作或标签缺失近景。 冲突：设备顶部置物属于other/杂乱，不满足本次七类；未见活动热源。 |
| bv2_0074 | yes / reagent_management | no | — | no | high | 一只深色气瓶斜放在带轮支架上，瓶身可见标签/色带；未见清晰标签缺失或破损，也未见泄漏。 冲突：气瓶固定/防倾倒及保护帽属other，不在七类2A标签口径内。 |
| bv2_0075 | yes / reagent_management | no | — | no | high | 气瓶立放于带轮小车上，瓶身有竖排文字和标签，顶部连接阀门；未见七类所要求的清晰标签缺陷。 冲突：无固定链条/防倾倒是other，不应按2A标签管理自动判yes。 |
| bv2_0076 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | high | 一根电缆从实验台方向延伸并横跨空旷蓝绿色地面，在可通行区域形成线圈。 纯阻挡/绊倒迹象，无液体；按保守要求不判yes。 |
| bv2_0077 | yes / other | partial | spill_or_obstruction | no | med | 实验台旁地面放有插线板和长电缆，蓝色圆形物体周边散落大量白色碎片及板材。 provisional为other；固体碎片/线缆造成的纯地面障碍，无可见液体，保守partial。 |
| bv2_0079 | yes / spill_or_obstruction | no | — | no | med | 窗边工作台下方有灰色布料和工具，托盘上放有容器，右下有管件；未见明确液体滩或通道/出口被阻断。 冲突：作业区物品堆放不自动等于5A阻挡，地面色泽/纹理不当作液体。 |
| bv2_0080 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | low | 红色大桶旁及右下方地面有不规则深色湿样区域，但低清图中也可能是地面色差、反光或阴影；桶旁另有细线缆。 灰区：无法确认可见液体滩，不能把反光/纹理直接算yes；需人审。 |
| bv2_0081 | yes / food_or_drink | no | — | no | high | 实验台上有一瓶带蓝色瓶盖、标签完整的透明饮用水，未见开盖、饮用或暴露。 冲突：密封饮用水按4B不算风险；周围电子设备/线缆不属于food_or_drink证据。 |
| bv2_0082 | yes / food_or_drink | no | — | no | med | 桌下纸箱内整齐放置多罐带完整拉环盖的绿色罐装饮料，未见开罐、饮用或内容物暴露。 冲突：按密封食品/饮料不算；若实为empty packaging需另行确认，但图中无此证据。 |
| bv2_0083 | yes / spill_or_obstruction | no | — | no | med | 墙边堆放纸箱、塑料筐、自行车和篮球，前景及旁边仍有连续空旷地面；未见液体或明确出口/通道被阻断。 冲突：非实验物品存放/杂乱不自动满足5A，无清晰通道关系时不判阻挡。 |
| bv2_0085 | yes / food_or_drink | no | — | no | high | 绿色台面上放有一瓶带黑盖的绿色饮料和一瓶带黄色瓶盖的深色碳酸饮料，瓶盖均在位，未见饮用或暴露。 冲突：密封饮料按4B不算；包装膜和纸箱不是内容物暴露证据。 |
| bv2_0086 | yes / other | no | — | no | high | 三只气瓶立放在窗边蓝色金属架内，瓶身分别可见文字/标签，未见泄漏、鼓胀或七类标签缺陷近景。 冲突：气瓶防倾倒/固定属于other，不在七类目标；不能仅因气瓶存在判风险。 |
| bv2_0087 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | high | 多根电线和插线板散落在瓷砖地面并跨越可通行区域，旁边可见设备底座。 纯阻挡/绊倒情形，无液体；按任务保守要求不判yes。 |
| bv2_0090 | yes / reagent_management | partial | reagent_management, spill_or_obstruction | no | med | 右上货架可见多个盛黄色液体的瓶罐，但距离较远且标签不可辨；左侧地面另有电缆横跨。 远距/标签不可读按2A人审，不判yes；地面线缆为纯阻挡无液体，同样保守。 |
| bv2_0091 | yes / reagent_management | yes | reagent_management | no | med | 近景两个盛黄色/棕色液体的玻璃实验容器以白色材料封口，正面均未见标签，旁有同类实验瓶罐和管线。 非普通饮用器皿/教学空器皿，按2A近看无标签实验液体容器保留yes。 |
| bv2_0093 | yes / other | partial | spill_or_obstruction | no | low | 极小图中门边地面堆放多袋黄色和黑色袋物，靠近门洞及设备，可能占用出入空间。 远距/低清且为纯阻挡，无液体；不将垃圾袋自然鼓起脑补为container_bulging，需人审。 |
| bv2_0095 | yes / reagent_management | yes | reagent_management | no | med | 近景试剂架上多个蓝盖试剂瓶，中央棕色瓶和相邻透明瓶正面未见标签，旁边有带黄色盖的试管。 实验试剂容器近看标签缺失，符合2A；原图分辨率低故confidence为med。 |
| bv2_0096 | partial / spill_or_obstruction | partial | spill_or_obstruction | no | med | 墙角/柜边堆放黑色袋物，右侧红色灭火器紧邻袋堆，器材前方空间受占用；未见液体。 纯阻挡及消防器材可达性灰区，无液体，维持partial不升yes。 |

## 主要分歧

- **密封饮料不算（4B）**：bv2_0070、bv2_0081、bv2_0082、bv2_0085 均由 provisional yes 改为 no。
- **other 不强行归入七类**：气瓶缺保护帽/固定问题及电气杂乱等，包括 bv2_0056、bv2_0061、bv2_0073、bv2_0074、bv2_0075、bv2_0086，未见七类目标时判 no。
- **纯阻挡无液体保守不判 yes**：多处地面线缆、袋物、纸箱和设备杂物降为 partial；是否明确阻断通道/出口仍需人审。
- **液体灰区不脑补**：bv2_0080 的深色地面湿样区域无法与色差/反光区分，判 partial；bv2_0065 的液体在桶内，不算泄漏。
- **远距/低清/遮挡人审**：bv2_0090 标签不可辨；bv2_0068、bv2_0093 等证据有限，均保守处理。

## 限制（必须保留）

- 本报告是 **AI视觉复核，不是 human gold，不是验收，也不构成 gold 标签**。
- 仅用于 provisional-only 样本的后续人工复核分流；未更新 snapshot、CSV、gold 或授权状态。
- 来源授权仍为 pending，状态保持不变；本报告不改变来源授权、evaluation/freeze/blind metric 资格。
- 单张静态图无法核实 active heat 的 15 秒时间窗；本批未确认任何 active heat，也未据此判 `flammable_near_heat`。
- `summary.agreement_with_provisional` 仅表示三态状态一致，不表示风险类型一致，更不能解释为准确率。
