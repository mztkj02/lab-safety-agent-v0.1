# 模型共识裁判3/3：GLM-5.4 独立判定104条Kimi事实（r761）

- reviewer: `GLM-5.4`；role: independent_judge_3；只读 `kimi_facts_blindv2_104_r761.json` + 用户r746口径；未看标签/其他裁判。
- 说明：原agent在写MD前上下文耗尽；JSON 104条完整（Lead校验104/104唯一、字段/枚举合法）。

- 状态：**yes 13 / partial 14 / no 77**；risk_types计数：{'food_or_drink': 3, 'spill_or_obstruction': 3, 'flammable_near_heat': 3, 'reagent_management': 18}；confidence：{'high': 58, 'low': 6, 'med': 40}。

| sample | status | risk_types | conf | reasons |
|---|---|---|---|---|
| bv2_0002 | yes | food_or_drink | high | 事实描述台面有敞开的餐盒、筷子、大量柑橘果皮/食物残渣及开口杯装物，属于已食用或暴露食品。 |
| bv2_0013 | yes | spill_or_obstruction | med | 二次复核确认通道地面多张吸污纸周围有连续深色浸湿区，多处黑斑边缘呈液态积聚并有湿亮反射，非单纯纸张或干渍。 |
| bv2_0016 | yes | flammable_near_heat | med | 电热干燥箱数字显示与绿色按键灯亮起（通电=active），同一台面紧邻敞开纸箱，目测约50cm范围内且无隔挡。 |
| bv2_0018 | partial | flammable_near_heat | med | 三只黄色液体方桶紧贴暖气片（距离条件成立），但液体身份/易燃性不能由颜色确认，静帧也无暖气片正在发热或15秒余热窗证据。 |
| bv2_0022 | yes | reagent_management | med | 蓝色气瓶占据画面主体近景，3倍放大后朝向观察者的大面积瓶身为纯蓝色，未见标签、状态卡或可辨标识。 |
| bv2_0024 | partial | spill_or_obstruction | med | 实验室地面中央及设备周围可见多处连片深色湿亮积液，部分与散落物相邻，形态符合容器外液体滩。 |
| bv2_0037 | partial | food_or_drink | low | 右侧托盘上有多份黄色小袋/片状物，放大后仍无法可靠区分食品、实验耗材或密封包装，未见明确食用、果皮或暴露食物。 |
| bv2_0038 | partial | reagent_management | med | 蓝色玻璃门柜内有暗色瓶状轮廓、纸盒和纸张，距离较远、玻璃反光且分辨率低，3倍放大仍无法确认各容器性质及标签是否存在或可读。 |
| bv2_0040 | partial | flammable_near_heat | low | 加热/搅拌设备上放有金属容器，台面另有塑料袋和纸张；事实未确认明确易燃物近active热源，热源状态为unclear。 |
| bv2_0047 | yes | reagent_management | med | 近景透明塑料瓶盛深色液体、橙盖关闭，整个可见瓶身无标签，置于实验货架且周围为容器和器材，非普通饮用器皿展示。 |
| bv2_0049 | yes | reagent_management | high | 近看可见白色塑料方桶/液体容器瓶身完全无标签，置于实验地面杂物旁，图内文字亦标注缺标签。 |
| bv2_0050 | partial | reagent_management | med | 药品柜/架上大量红盖瓶多数可见白色小标签，但拍摄距离远、单瓶像素少，放大后仍无法逐瓶核实标签完整性或辨读内容。 |
| bv2_0054 | partial | reagent_management | med | 近景黄色气瓶带手写'空'字且仍接减压阀/压力表，图内标注明确写有气瓶缺状态卡。 |
| bv2_0055 | yes | reagent_management | high | 多只绿色带红盖化工桶近景可见，桶身未见标签，图内文字亦标注无标签。 |
| bv2_0060 | yes | reagent_management | high | 近景多个大型白色塑料桶/罐及小容器桶身未见可辨标签，图内文字明确提示未贴标签。 |
| bv2_0068 | partial | reagent_management | low | 设备底部与电线旁有小型瓶状/黄色物件，被多根电缆遮挡，可能为小型容器也可能是电气件/挂牌，无法确认容器性质和标签。 |
| bv2_0090 | yes | reagent_management | med | 二次复核：右上货架近景大透明圆瓶装黄色液体，白色瓶盖和完整瓶肩清晰，正面瓶身无标签；相邻较高容器反而可见标签，说明不是全画面均不可辨。 |
| bv2_0091 | partial | reagent_management | med | 近景两个盛黄色/棕色液体的玻璃实验容器以白色材料封口，正面均未见标签，旁有同类实验瓶罐和管线。 |
| bv2_0095 | yes | reagent_management | med | 近景试剂架上多个蓝盖试剂瓶，中央棕色瓶和相邻透明瓶正面未见标签，旁边有带黄色盖的试管。 |
| bv2_0100 | partial | reagent_management | med | 金属气瓶正面确有黄色矩形标签，但原图仅100x133像素，3倍放大后标签文字仍不可辨，无法确认状态标识是否完整。 |
| bv2_0101 | partial | reagent_management | low | 通风橱/台面中央多个瓶罐、纸盒和器皿彼此遮挡，中央棕色瓶正面似无标签，但原始像素不足，无法区分标签缺失与不可见。 |
| bv2_0109 | yes | reagent_management | med | 近景中央为非普通玻璃器皿的棕色试剂瓶，瓶身标签文字不可辨，周围另有多瓶试剂和容器。 |
| bv2_0111 | partial | reagent_management | med | 近景台面前方一只蓝盖透明瓶瓶身未见标签，后方黄色容器也未见可辨标签，周围为实验器具和试管架。 |
| bv2_0115 | partial | reagent_management | med | 两只大型圆柱容器/气瓶立于走廊中部，瓶身主要为素色，远距离低清放大后仍不能确认是否存在小标签或状态标识，周围地面无液体。 |
| bv2_0123 | partial | spill_or_obstruction | low | 试管架下方和前方台面有大片棕色斑及飞溅状点迹，分布似液体泼溅，但放大后大部呈哑光吸附/干痕，少数深色区是否仍湿无法确认。 |
| bv2_0139 | yes | food_or_drink | high | 实验台旁两个开放纸箱内直接盛放大量黄色水果，无任何密封覆盖，食品明确暴露于实验区域。 |
| bv2_0142 | yes | reagent_management | high | 三只大型金属桶占据近景，完整桶身清晰可见且均无内容物标签/危险标识。 |

- 全104条明细见同名JSON；本裁判仅为3模型共识流程一票，未金标；Lead合并后两票一致→交第三模型复判。

