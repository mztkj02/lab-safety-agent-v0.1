# Kimi UPC 2025 风险视觉复核（r752）

## 结论摘要

- 共复核 **21** 张：`yes=6`、`partial=2`、`no=13`。
- 7类风险计数（包含yes与partial）：`reagent_management=8`（6张yes、2张partial）；其余6类均为0。
- active heat：`yes=0`、`no=19`、`unclear=2`（04、06均无运行/发热指示，不据此判near-heat）。
- out-of-scope主要观察：杂物/ housekeeping 8张、线缆管理7张、化学/液体物料桶存放6张、插排/插头5张、通道阻挡3张。
- `12_passage_blocked`虽有明确纯阻挡，但无可见液体，按5A保守为`no`；`06_food`饮品密封为`no`；`21_bottle_no_label`实际有完整商品标签且密封，文件名与图像冲突。

## 逐图结果

| 图 | 状态 | 7类风险 | active heat | 置信度 | 具体可见证据 | out-of-scope观察（非7类） | 文件名/边界说明 |
|---|---|---|---|---|---|---|---|
| 01 | yes | reagent_management | no | med | 纸箱内至少5个深色螺口瓶的可见瓶身无内容标签，后方大桶也无可辨标签。 | 化学容器落地纸箱存放。 | 分类本身不能由图确认；yes依据近景标签缺失，不是文件名。 |
| 02 | no | — | no | high | 两个插排、多个适配器及缠绕电线，无7类事件。 | 插排/插头、线缆管理。 | 与power_strip一致，但不属于7类。 |
| 03 | no | — | no | med | 台前和地面堆纸箱、袋装物、瓶罐；无液体滩。 | 杂物/housekeeping、通道受阻。 | 纯阻挡无液体，不判spill_or_obstruction；远瓶不强判标签。 |
| 04 | yes | reagent_management | unclear | med | 后方中央小透明螺口液体瓶近景无内容标签，非普通空玻璃器皿。 | — | 是否open不是依据；左侧带电设备无运行/发热指示，不判near-heat。 |
| 05 | no | — | no | high | 地面插排、线缆、大桶与纸箱堆放，无7类事件。 | 插排、线缆、容器落地存放、杂物。 | 与power_strip一致。 |
| 06 | no | — | unclear | med | 两瓶饮用水有商品标签且瓶盖封闭；未见食用中或暴露食品。 | — | 密封饮品不算food_or_drink；电热水壶无加热指示。 |
| 07 | partial | reagent_management | no | low | 大桶和提桶无可辨内容标签，灰桶小条标识不可读；内容物是否化学废液无法确认。 | 物料桶落地存放、敞口液体容器。 | 废液身份不确定故partial；桶内液体不是地面spill。 |
| 08 | no | — | no | high | 桌下地面插排和大量垂落、缠绕电线。 | 插排/插头、线缆管理。 | 与power_strip一致，仅out-of-scope。 |
| 09 | yes | reagent_management | no | high | 至少5个红盖透明液体储存瓶近景均无内容标签。 | — | 与liquid_no_label一致，直接视觉证据充分。 |
| 10 | partial | reagent_management | no | low | 顶层透明液体瓶及底层红盖容器疑似无标，但图小且部分棕瓶有标签。 | 货架和地面杂物。 | 分辨率/距离限制，partial而非把看不清当缺失。 |
| 11 | no | — | no | high | 两只气瓶在蓝色固定架内，带阀门/压力表；绿色瓶纸签磨损。 | 气瓶标签磨损。 | 气瓶管理不在7类；不能因文件名直接算reagent。 |
| 12 | no | — | no | high | 狭窄通道内盘绕黑色电缆/软管，设备和蓝色容器占地；无液体。 | 线缆管理、通道阻挡。 | 明确纯阻挡但无液体，按5A为no。 |
| 13 | no | — | no | high | 实验台左下地面插排及松散布设电线。 | 插排/插头、线缆管理。 | 与power_strip一致。 |
| 14 | no | — | no | med | 台面纸张、工具、瓶罐和设备杂乱；无近景标签缺陷或泄漏。 | 台面杂物/housekeeping。 | 远处瓶罐标签不可可靠判读，不自动判risk。 |
| 15 | yes | reagent_management | no | med | 大量蓝、灰、绿物料桶近中景可见，朝镜头桶身普遍无可辨内容/危险信息标签。 | 物料桶密集存放、杂物、油桶储存观察。 | yes依据标签，不因“油太多”本身；未见active热源。 |
| 16 | no | — | no | high | 椅子、金属架、设备箱堆放，局部通道狭窄；无液体。 | 杂物、通道阻挡。 | 纯阻挡无液体，不判spill_or_obstruction。 |
| 17 | no | — | no | med | 柜内顶层和底层棕瓶可见白色标签；玻璃有反光，未见清晰无标瓶。 | — | no_inventory台账问题不能由单图证实；看不清不判yes。 |
| 18 | yes | reagent_management | no | med | 多个大型半透明螺盖物料桶近中景无内容标签，仅零星蓝色小标记。 | 容器落地、线缆、杂物、地面灰污。 | yes来自无标桶，不来自dirty_floor；无液体滩。 |
| 19 | yes | reagent_management | no | high | 台下和前景至少4个大型白色/半透明物料桶近景无内容标签。 | 物料桶落地、台面/台旁杂物。 | 与bottle_no_label一致；桶形正常，无鼓胀。 |
| 20 | no | — | no | high | 设备下方地面插排和缠绕电线，地面有灰尘/碎屑。 | 插排/插头、线缆管理。 | 与strip_desk一致，仅out-of-scope。 |
| 21 | no | — | no | high | 两瓶液体均有完整绿色商品标签和封闭瓶盖，可见为包装饮用水。 | — | 与文件名明确冲突；密封饮品不算food_or_drink，也不算无标试剂。 |

## 计数口径

| 项目 | 计数 |
|---|---:|
| yes | 6 |
| partial | 2 |
| no | 13 |
| ppe_missing | 0 |
| reagent_management | 8 |
| flammable_near_heat | 0 |
| food_or_drink | 0 |
| spill_or_obstruction | 0 |
| packaging_damage | 0 |
| container_bulging | 0 |

### Out-of-scope观察计数

| hazard | 图片数 |
|---|---:|
| clutter_or_housekeeping | 8 |
| cable_management | 7 |
| chemical_container_storage | 6 |
| power_strip_or_plug | 5 |
| passage_obstruction | 3 |
| open_liquid_container | 1 |
| gas_cylinder_label_wear | 1 |
| oil_container_storage | 1 |
| dirty_floor | 1 |

同一图片可有多个out-of-scope观察；这些计数不进入用户7类风险统计。

## 方法与限制

- 逐一使用`read_image`查看21张全图，并对01、04、06、07、09、10、15、17、18、19、21查看4倍放大图。
- 源文件虽使用`.png`扩展名，实际字节格式为JPEG；为兼容读取，仅在`D:\XHHinfo\tmp\upc2025_kimi_r752\`生成内容等价的可读PNG副本，**未修改源文件**。
- **本报告是AI视觉复核，不是人工金标，也不是验收结果。** partial、低分辨率和内容物身份不明项目需人工复核。
- 源文件名只用于一致性对照，**不是标签或判定依据**；判定以可见内容为准。
- out-of-scope仅为可见EHS隐患观察，不表示完整安全检查，也不扩展用户7类定义。
- 单张静态图不能确认实际化学品身份、台账、温度、余热15秒窗口或被遮挡面的标签。
- 未修改gold、默认配置、blind数据或源数据；未执行git commit/push。
