# Kimi blind_v2 provisional-only 复核 A（r750）

- 范围：r4 快照中 `human_visual_status` 为空的104条，按 `sample_id` 升序取第0–34条；共35张，均逐张以原图执行 `read_image`。
- 口径：用户确认的 `risk_definition_user_confirmed_r746.md` 与 `risk_policy_r746.json`；纯阻挡无液体按本次保守要求不判 `yes`。
- 结果：**yes 4 / partial 10 / no 21**；与 provisional 状态一致6、冲突29（17.14%一致）。

| sample_id | provisional | Kimi | Kimi风险类 | active heat | 置信度 | 可见证据 / 备注 |
|---|---|---|---|---|---|---|
| bv2_0002 | yes / food_or_drink | **yes** | food_or_drink | no | high | 台面有敞开的餐盒、筷子及大量柑橘果皮/食物残渣，另有开口杯装物，属于已食用或暴露食品饮料。 与provisional一致。 |
| bv2_0004 | yes / food_or_drink | **no** | — | no | med | 人员将透明瓶中的无色液体倒入红色盆/碗；旁有插线板与直尺，未见可确认的食品饮料或其余六类目标风险。 与provisional冲突；透明瓶和无色液体不足以认定为饮料，普通演示场景不脑补。 |
| bv2_0007 | yes / spill_or_obstruction | **no** | — | no | med | 货架前堆放纸箱、泡沫和设备包装，占用部分地面；未见液体滩或正在泄漏，画面未明确显示出口被堵。 与provisional冲突；纯堆放/阻挡且无液体，按本次保守口径不判yes。 |
| bv2_0008 | yes / spill_or_obstruction | **no** | — | no | med | 机器人旁的设备区地面有插线板和多根电缆，未见液体、泄漏或明确通道/出口。 与provisional冲突；电缆杂乱不直接等同5A目标风险，纯阻挡保守不判yes。 |
| bv2_0009 | yes / other | **no** | — | no | high | 桌面可见插线板、电源适配器和较多电缆，未见七类口径中的可见目标风险。 与provisional冲突；线缆/插线板杂乱不属于本次七类。 |
| bv2_0010 | yes / reagent_management | **no** | — | no | med | 高大金属气瓶独立立于设备之间，瓶身有手写/喷涂字符，顶部接阀门和管路；未见近看可确认的标签缺失、破损或不可辨。 与provisional冲突；气瓶是否固定不属于本次七类的独立判据，不把未固定脑补为reagent_management。 |
| bv2_0013 | yes / spill_or_obstruction | **partial** | spill_or_obstruction | no | low | 地面散落浸污纸张并有多处深色湿亮斑/黑色积聚，形似液体浸渍；但画面较暗，无法区分新鲜液体与陈旧污渍。 与provisional状态冲突；泄漏/陈旧残留灰区，需人工确认，不直接yes。 |
| bv2_0015 | yes / spill_or_obstruction | **no** | — | no | high | 不锈钢蒸馏水设备紧邻水池和管路，地面主要呈涂层磨损/剥落和旧污，未见明确液体滩或正在泄漏。 与provisional冲突；旧地面纹理和磨损不按5A风险。 |
| bv2_0016 | yes / spill_or_obstruction | **yes** | flammable_near_heat | yes | med | 左侧电热干燥箱数字显示与绿色按键灯亮起，右侧同一台面紧邻敞开纸箱，目测处于约50cm范围且无隔挡。 状态与provisional一致但风险类型不同；纸箱是独立明确易燃物。地面袋装物/凳子属纯堆放，不另计spill。 |
| bv2_0017 | yes / food_or_drink | **no** | — | no | high | 带盖玻璃电热水壶、白色方盒和插线板置于台面，壶盖闭合；未见已开封、食用或暴露的食品饮料。 与provisional冲突；壶内冷凝/液体不等于暴露食品饮料，插线板问题不在七类。 |
| bv2_0018 | yes / flammable_near_heat | **partial** | flammable_near_heat | unclear | med | 多只装有黄色液体的塑料方桶紧邻暖气片，距离很近；但液体身份/易燃性不能由颜色确认，静帧也无法确认暖气片正在发热或处于15秒余热窗。 与provisional状态冲突；active heat和独立明确易燃物均不足，保留人工复核而非yes。 |
| bv2_0020 | partial / other | **partial** | spill_or_obstruction | no | low | 低分辨率画面中数只敞口桶附有黑褐色内容物/残留，桶沿及周围有污染；无法确认桶外新鲜液体或正在泄漏。 与provisional状态一致；内容物与陈旧残留灰区，需人审。 |
| bv2_0021 | yes / spill_or_obstruction | **partial** | spill_or_obstruction | no | low | 低分辨率图像可见金属桶、水池和墙地面大片黑褐污染/残留，无法确认存在新鲜液体滩或正在泄漏。 与provisional状态冲突；陈旧干渍与新鲜泄漏不可可靠区分，转人工。 |
| bv2_0022 | yes / reagent_management | **partial** | reagent_management | no | low | 小尺寸图像中蓝色气瓶靠近红色灭火器放置，瓶身标识无法辨读；未见可确认的近看清晰标签缺失。 与provisional状态冲突；标识不可读且分辨率低，按远距/不清→人审；固定问题不另造类别。 |
| bv2_0023 | partial / reagent_management | **no** | — | no | med | 玻璃后可见带红十字的急救箱及黄色包装/物品，未见可辨识的试剂瓶或其余目标风险。 与provisional冲突；急救箱不是试剂管理风险，模糊涂鸦不据此判风险。 |
| bv2_0024 | yes / spill_or_obstruction | **yes** | spill_or_obstruction | no | med | 实验室地面中央及设备周围可见多处连片深色湿亮积液，部分与散落物相邻，形态符合容器外液体滩。 与provisional一致；图像偏小但积液范围和多处湿亮表面较明确。 |
| bv2_0026 | yes / reagent_management | **no** | — | no | med | 绿色与红色气瓶置于蓝色推车/架内，瓶体贴有可见标签，顶部阀门和管路清楚；未见明确标签缺失或破损。 与provisional冲突；不把气瓶存放/固定问题自动归入标签类风险。 |
| bv2_0028 | partial / spill_or_obstruction | **no** | — | no | high | 金属货架及上方堆放纸箱和储物柜，未见液体滩、正在泄漏或明确通道/出口。 与provisional冲突；货架储物本身不满足5A。 |
| bv2_0034 | yes / other | **no** | — | no | high | 桌上有带盖透明水瓶、插线板和电缆，未见暴露食品饮料、液体泄漏或其他七类目标风险。 与provisional冲突；密封/带盖饮水容器不按4B计，线缆问题不在七类。 |
| bv2_0035 | yes / spill_or_obstruction | **no** | — | no | high | 近景仅见插线板及数根电缆，未见液体滩、正在泄漏或明确通道/出口阻挡。 与provisional冲突；插线板与电线不属于本次七类目标。 |
| bv2_0036 | yes / other | **no** | — | no | high | 矮架及台面周围有大量电缆和插线板，未见七类口径中的可见风险。 与provisional冲突；线缆布置不属于本次七类。 |
| bv2_0037 | yes / reagent_management | **partial** | food_or_drink | no | low | 实验桌堆放书本、纸箱和塑料袋，右侧透明盒中有黄色袋状/食物状物品；原图很小，不能确认是否已开封食品或仅包装。 与provisional状态及类型冲突；食品/包装灰区需人审，未见可确认的试剂标签风险。 |
| bv2_0038 | partial / reagent_management | **partial** | reagent_management | no | med | 蓝色玻璃门柜内可见瓶罐轮廓，但距离较远、玻璃反光且分辨率低，标签是否存在或可辨无法确认。 与provisional一致；柜内标签不清按2A进入人工复核，不判yes。 |
| bv2_0039 | yes / spill_or_obstruction | **no** | — | no | med | 柜间通道大体可见，地面有一个插线板及跨线，未见液体或明确被堵的通道/出口。 与provisional冲突；线缆/纯阻挡无液体按本次保守口径不判yes。 |
| bv2_0040 | yes / reagent_management | **no** | — | unclear | med | 台面有加热/搅拌设备上的金属容器、塑料袋和纸张；未见近看可确认的无标签试剂瓶、明确易燃物近active热源或其他七类风险。 与provisional冲突；设备是否active不明，且塑料袋/纸张不足以单独满足易燃物近热源判据。 |
| bv2_0042 | yes / other | **no** | — | no | med | 红色设备/台面上有插线板、电缆和装在透明袋中的纸张，表面黑点更像旧污/腐蚀；未见新鲜液体滩或七类其他明确风险。 与provisional冲突；旧污、线缆和纸张不自动构成目标风险。 |
| bv2_0043 | yes / other | **no** | — | no | high | 设备旁地面可见缠绕电缆和插座，未见液体、泄漏或明确通道/出口。 与provisional冲突；电气布线问题不在七类，纯阻挡保守不判yes。 |
| bv2_0046 | yes / other | **no** | — | no | med | 仪器旁地面有插线板、电缆和绿色手持电动工具，局部地面发暗但无可确认的液体滩或正在泄漏。 与provisional冲突；暗色地面/旧痕不按新鲜泄漏，电动工具也不等于active热源。 |
| bv2_0047 | yes / food_or_drink | **partial** | reagent_management | no | low | 台面上有一只带橙色瓶盖的透明塑料瓶，内装深色液体且瓶身无可见标签；无法确认是饮料、试剂还是其他液体。 与provisional状态及类型冲突；瓶盖闭合，不满足已开封/暴露食品饮料，但实验台无标签液体容器需人审。 |
| bv2_0048 | yes / reagent_management | **no** | — | no | high | 数台小型机械/真空泵置于地面并有电缆，画面文字指向插排放在地上；未见试剂瓶标签问题或其余七类风险。 与provisional冲突；设备/插排放地面不属于reagent_management。 |
| bv2_0049 | yes / reagent_management | **yes** | reagent_management | no | high | 近看可见白色塑料方桶/液体容器瓶身完全无标签，置于实验地面杂物旁；图中文字亦标注“缺标签”。 与provisional一致；非普通教学玻璃器皿，满足2A近看清晰无标签。 |
| bv2_0050 | yes / reagent_management | **partial** | reagent_management | no | med | 标为药品柜的室内台面和架上有大量红盖瓶罐，多数似有小标签，但原图小且距离远，不能逐瓶确认标签缺失/破损/不可辨。 与provisional状态冲突；远距标签不可核，按2A人审而非yes。 |
| bv2_0051 | partial / other | **no** | — | no | high | 近景为黄色气体报警器，图注称报警器未开；未见七类风险目标。 与provisional冲突；报警器未开不属于本次七类视觉标签。 |
| bv2_0052 | yes / other | **no** | — | no | high | 地面多个插线板串联且有电缆，未见液体、泄漏或其余七类目标风险。 与provisional冲突；插排串联属于电气问题，不在本次七类。 |
| bv2_0053 | yes / other | **partial** | spill_or_obstruction | no | low | 设备与柜体间地面有插线板、电缆及右下大片棕黑湿亮/锈色污染，无法确认是新鲜液体、旧锈迹还是干渍。 与provisional状态冲突；陈旧污渍与液体泄漏灰区需人审；插排本身不计七类。 |

## 主要冲突与灰区

- 清晰支持 `yes`：bv2_0002（暴露食物/残渣）、bv2_0016（显示点亮的干燥箱紧邻纸箱）、bv2_0024（多处地面湿亮积液）、bv2_0049（近看无标签白色液体容器）。
- 多图仅见插线板、电缆、设备或堆放，不属于本次七类；bv2_0007/0008/0039等纯阻挡无液体按保守要求不判yes。
- bv2_0013/0020/0021/0053 的液体与陈旧污渍难分；bv2_0018 的液体易燃性及暖气片active状态不明；bv2_0038/0050 因远距或柜内标签不可核而保留partial。
- bv2_0016 虽状态均为yes，但Kimi判 `flammable_near_heat`，与provisional的 `spill_or_obstruction` 类型不同。

## 限制

- 这是 **internal AI visual review**，不是人工复核、不是human gold、不是gold，也不是盲测验收或接受结论。
- 未修改snapshot、CSV、gold或授权状态；源快照仍 `is_gold=false`，source authorization仍pending。
- 单帧无法可靠判定刚熄热源15秒余热窗；低分辨率、远距、柜内遮挡及陈旧残留均可能需人工复核。
