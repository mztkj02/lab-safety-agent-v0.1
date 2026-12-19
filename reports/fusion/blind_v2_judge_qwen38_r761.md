# Blind v2 独立裁判1/3 — Qwen3.8-Flash（r761）

- reviewer: **Qwen3.8-Flash**；role: independent_judge_1；user_authorized: true；**not_gold_yet**
- 输入：`kimi_facts_blindv2_104_r761.json`（104条Kimi视觉事实，verdict/risk/provisional已剥离）；口径：`risk_definition_user_confirmed_r746.md` + 用户r761补充（pure_obstruction不计core7 risk）
- 独立性：未读 snapshot_labels.csv、r750/r752/r756/r7 评审、其他裁判文件、任何人工标签；仅按facts判定
- 机器可读结果：`blind_v2_judge_qwen38_r761.json`（本表为其摘要视图）

## Summary

| 指标 | 值 |
|---|---|
| reviewed | 104 |
| yes / partial / no | **15 / 16 / 73** |
| risk计数（仅yes） | reagent_management **10** · food_or_drink **2** · spill_or_obstruction **2** · flammable_near_heat **1** · ppe_missing 0 · packaging_damage 0 · container_bulging 0 |
| partial候选计数 | reagent_management 7 · spill_or_obstruction 6 · flammable_near_heat 3 · food_or_drink 1 |
| 判定置信 | high 59 · med 38 · low 7 |

## Caveats / 判读原则
1. **yes**=近景清晰满足≥1核心类；**partial**=远距/遮挡/身份不明/静帧无法确认active或新鲜度等灰区（按2A/5A“只人审”口径路由）；**no**=不满足core7，含纯阻挡无液体与out-of-scope。
2. pure_obstruction（无液体的占用/杂乱/线缆横跨）一律no+notes，不计risk（r761）。
3. flammable_near_heat：需active（通电/指示/明火/≤15s余热）+独立明确易燃物+同台≤50cm无隔挡；0016判yes（干燥箱亮灯+同台敞纸箱），0018/0040/0142因active或易燃身份不可确认→partial。
4. 密封/带盖食品饮料（0070/0081/0082/0085/0127/0128/0130/0136、水壶0017）按4B不计→no；已开封/暴露（0002敞餐盒果皮、0139敞箱水果）→yes。
5. 陈旧干渍/棕色残留（0015/0020/0021/0053/0120/0123）按5A只人审→partial；二看已定性为反光/涂层修补（0063/0076/0080/0087）→no。
6. 气瓶标签/状态：近景无标识（0022）、缺状态卡（0054）计入reagent_management；有标签（0026/0074/0075/0086）或保护帽缺失（0056，out-of-scope）不计。
7. ppe_missing：**0条可判**——Kimi facts几乎不含人员穿戴描述（仅0004有人动手但无穿戴事实），此为事实层盲区而非阴性结论。
8. packaging_damage/container_bulging：0条清晰满足（各袋物完整无外露、无鼓胀描述）。
9. 普通在用玻璃器皿/实验设置（0091封口反应容器）按口径排除；0054为偏严判（手写“空”字仍在，缺的是正式状态卡）。
10. 事实源自Kimi二看放大描述，判断受其分辨率声明约束；本裁判未接触原图与任何标签。

## 逐条判定（104）

| # | sample_id | status | risk_types | conf | 依据（简） |
|---|---|---|---|---|---|
| 1 | bv2_0002 | yes | food_or_drink | high | 敞开餐盒/筷子/果皮残渣/开口杯=已食用暴露 |
| 2 | bv2_0004 | no | — | med | 倾倒无色液体+插线板，无core7对象；无PPE事实 |
| 3 | bv2_0007 | no | — | high | 纸箱占地面但无液体、出口未明确堵（pure_obstruction） |
| 4 | bv2_0008 | no | — | high | 仅电缆插线板，无液无堵（电气out-of-scope） |
| 5 | bv2_0009 | no | — | high | 桌面电缆插排，无七类 |
| 6 | bv2_0010 | no | — | med | 气瓶有手写/喷涂字符，未见近看标签缺失 |
| 7 | bv2_0013 | yes | spill_or_obstruction | med | 通道地面连续浸湿区+液态积聚湿亮反射（二看high证据） |
| 8 | bv2_0015 | partial | spill_or_obstruction | med | 涂层磨损+旧污，无明确液滩→5A陈旧只人审 |
| 9 | bv2_0016 | yes | flammable_near_heat | med | 干燥箱显示+绿灯active，同台敞纸箱≤50cm无隔挡 |
| 10 | bv2_0017 | no | — | high | 水壶盖闭合，无开封/暴露食品 |
| 11 | bv2_0018 | partial | flammable_near_heat | med | 黄液桶紧贴暖气片但易燃性+active均不可确认 |
| 12 | bv2_0020 | partial | spill_or_obstruction | low | 敞口桶深色内容物、桶外无液滩；陈旧残留人审 |
| 13 | bv2_0021 | partial | spill_or_obstruction | low | 桶/墙地黑褐厚垢为干渍→只人审 |
| 14 | bv2_0022 | yes | reagent_management | med | 近景3x放大瓶身纯蓝无标签/状态卡/标识 |
| 15 | bv2_0023 | no | — | med | 急救箱与黄色包装，无试剂瓶或七类 |
| 16 | bv2_0024 | yes | spill_or_obstruction | med | 地面中央多处连片湿亮积液=容器外液滩在通行区 |
| 17 | bv2_0026 | no | — | high | 气瓶标签可见、阀门清楚 |
| 18 | bv2_0028 | no | — | high | 货架纸箱，无液无堵 |
| 19 | bv2_0034 | no | — | high | 带盖水瓶=密封不计4B |
| 20 | bv2_0035 | no | — | high | 仅插线板电缆 |
| 21 | bv2_0036 | no | — | high | 电缆插排，无七类 |
| 22 | bv2_0037 | partial | food_or_drink | med | 黄色袋状物身份（食品/耗材/密封包装）不可分→人审 |
| 23 | bv2_0038 | partial | reagent_management | med | 玻璃门柜远距反光不可辨→2A人审 |
| 24 | bv2_0039 | no | — | med | 插线板跨线但通道大体可见、无液（pure_obstruction） |
| 25 | bv2_0040 | partial | flammable_near_heat | low | 加热/搅拌台旁塑料袋纸张，active未确认（heat=unclear） |
| 26 | bv2_0042 | no | — | med | 黑点像旧污/腐蚀在设备面，非通道液滩 |
| 27 | bv2_0043 | no | — | high | 缠绕电缆，无液无堵 |
| 28 | bv2_0046 | no | — | med | 局部发暗未确认液体，无七类要件 |
| 29 | bv2_0047 | yes | reagent_management | high | 近景深色液塑料瓶整个可见瓶身无标签，非普通器皿 |
| 30 | bv2_0048 | no | — | high | 设备电缆在地，无七类（电气out-of-scope） |
| 31 | bv2_0049 | yes | reagent_management | high | 近看白色方桶完全无标签+图注“缺标签” |
| 32 | bv2_0050 | partial | reagent_management | med | 药品柜远距、无法逐瓶核实→人审 |
| 33 | bv2_0051 | no | — | high | 报警器（未开）不属七类 |
| 34 | bv2_0052 | no | — | high | 插线板串联，无液无堵 |
| 35 | bv2_0053 | partial | spill_or_obstruction | low | 棕黑区二看为锈蚀/干污→棕色残留只人审 |
| 36 | bv2_0054 | yes | reagent_management | med | 近景明确“缺状态卡”+空瓶仍接减压阀（偏严判） |
| 37 | bv2_0055 | yes | reagent_management | high | 近景化工桶无标签+图注佐证 |
| 38 | bv2_0056 | no | — | high | 瓶身有标签；缺保护帽属out-of-scope |
| 39 | bv2_0057 | no | — | med | 二看仍有连续通行地面、无液；clutter/异味仅观察 |
| 40 | bv2_0058 | no | — | high | 门旁袋物占地但干燥无液（pure_obstruction） |
| 41 | bv2_0059 | no | — | high | 灭火器被袋物围堵，无液→不计core7 |
| 42 | bv2_0060 | yes | reagent_management | high | 近景大白桶无可辨标签+图注“未贴标签” |
| 43 | bv2_0061 | no | — | high | 插排过载属电气out-of-scope |
| 44 | bv2_0062 | no | — | high | 纸箱占用但无active热源、无液（pure_obstruction） |
| 45 | bv2_0063 | no | — | high | 线缆横跨；高亮为反光无液 |
| 46 | bv2_0064 | no | — | high | 杂物占用但仍有连续地面、无液 |
| 47 | bv2_0065 | no | — | med | 棕色液体在桶内，桶外无积液→不满足5A |
| 48 | bv2_0066 | no | — | high | 办公场景，无七类 |
| 49 | bv2_0067 | no | — | high | 通道狭窄为纯阻挡；无泄漏点 |
| 50 | bv2_0068 | partial | reagent_management | low | 遮挡下物体是否容器都无法确认→人审 |
| 51 | bv2_0069 | no | — | high | 线缆缠绕横跨，无液（pure_obstruction） |
| 52 | bv2_0070 | no | — | high | 碳酸饮料未开封→4B不计 |
| 53 | bv2_0073 | no | — | high | 设备顶置物，无七类 |
| 54 | bv2_0074 | no | — | high | 气瓶有标签/色带；斜放out-of-scope |
| 55 | bv2_0075 | no | — | high | 气瓶有文字标签 |
| 56 | bv2_0076 | no | — | high | 电缆线圈纯阻挡；高亮为窗反射 |
| 57 | bv2_0077 | no | — | med | 白色碎片为固体散落，无液 |
| 58 | bv2_0079 | no | — | med | 布/工具/容器，无液无堵 |
| 59 | bv2_0080 | no | — | high | 二看定性涂层磨损/修补，非液体 |
| 60 | bv2_0081 | no | — | high | 密封饮用水 |
| 61 | bv2_0082 | no | — | med | 罐装饮料拉环完整未开 |
| 62 | bv2_0083 | no | — | med | 墙边杂物但前景空旷、无液 |
| 63 | bv2_0085 | no | — | high | 两饮料瓶盖子在位 |
| 64 | bv2_0086 | no | — | high | 三气瓶有标签，无鼓胀泄漏 |
| 65 | bv2_0087 | no | — | high | 线缆横跨；白色块为反光 |
| 66 | bv2_0090 | yes | reagent_management | med | 二看近景大瓶黄液正面无标签，相邻瓶标签可见排除全画面不可辨 |
| 67 | bv2_0091 | no | — | med | 封口玻璃实验容器=在用普通器皿，按口径排除 |
| 68 | bv2_0093 | no | — | med | 完整固体袋物近门堆放，无液（pure_obstruction） |
| 69 | bv2_0095 | yes | reagent_management | med | 近景试剂架中央棕瓶+邻瓶正面无标签 |
| 70 | bv2_0096 | no | — | med | 灭火器前袋物占用，干燥无液（pure_obstruction） |
| 71 | bv2_0098 | no | — | med | 器皿/胶带/纸张，无开封食品无外溢 |
| 72 | bv2_0100 | partial | reagent_management | med | 标签存在但100×133像素不可辨→远距看不清人审 |
| 73 | bv2_0101 | partial | reagent_management | low | 遮挡+低清，无法区分标签缺失与不可见 |
| 74 | bv2_0103 | no | — | high | 柜格纸团少量凸出，主通道空旷无液 |
| 75 | bv2_0104 | no | — | high | 篮/管/小器具，无七类 |
| 76 | bv2_0108 | no | — | med | 泡沫碎块为固体纯阻挡（r761不计） |
| 77 | bv2_0109 | yes | reagent_management | med | 近景非普通器皿棕试剂瓶标签文字不可辨 |
| 78 | bv2_0110 | no | — | med | 宽过道连续，无液无挡 |
| 79 | bv2_0111 | yes | reagent_management | med | 近景蓝盖瓶无标签+黄色容器不可辨（存储型容器） |
| 80 | bv2_0113 | no | — | high | 袋完整悬挂，无破裂外露无液 |
| 81 | bv2_0115 | partial | reagent_management | med | 走廊圆柱容器远距不可辨→人审；占走廊为pure_obstruction观察 |
| 82 | bv2_0116 | no | — | high | 椅占过道但干燥、出口未完全封堵 |
| 83 | bv2_0119 | no | — | high | 木箱邻安全柜，无液无堵 |
| 84 | bv2_0120 | partial | spill_or_obstruction | low | 白纸上黑褐团块二看为固体，疑陈旧残留→人审 |
| 85 | bv2_0121 | no | — | high | 袋完整无外露无液 |
| 86 | bv2_0122 | no | — | high | 集中堆放固体杂物，无液无屏障暴露 |
| 87 | bv2_0123 | partial | spill_or_obstruction | med | 台面棕色泼溅样大部为干痕，少数是否湿不可确认→5A人审 |
| 88 | bv2_0124 | no | — | high | 墙面表格记录，out-of-scope |
| 89 | bv2_0125 | no | — | high | 大量固废占用，无液、无内容物暴露 |
| 90 | bv2_0127 | no | — | high | 疑似饮料密封盖紧未暴露 |
| 91 | bv2_0128 | no | — | high | 饮料瓶闭合完整 |
| 92 | bv2_0129 | no | — | med | 小包装袋靠边，无阻断无液 |
| 93 | bv2_0130 | no | — | high | 带盖饮用水+商业标签清洁品 |
| 94 | bv2_0131 | no | — | high | 电缆卷占地纯阻挡，干燥 |
| 95 | bv2_0135 | no | — | high | 电线插线板占地，无液 |
| 96 | bv2_0136 | no | — | med | 冰箱内食品均密封；冰箱是否试剂柜未明→灰区观察不计 |
| 97 | bv2_0139 | yes | food_or_drink | high | 开放纸箱大量水果无覆盖，明确暴露于实验区 |
| 98 | bv2_0140 | no | — | high | 安全柜前扎口固废，无液（pure_obstruction） |
| 99 | bv2_0141 | no | — | high | 台面堆放包装固废，无屏障破坏/暴露 |
| 100 | bv2_0142 | partial | flammable_near_heat, reagent_management | med | 桶近发电机组但active/易燃性不可确认；桶无标识但内容物性质未定→双灰区 |
| 101 | bv2_0143 | no | — | high | 灭火器外形正常，无七类事件 |
| 102 | bv2_0145 | no | — | high | 金属板伸入走廊但右侧可通行、无液 |
| 103 | bv2_0146 | no | — | high | 报警控制器故障属消防设备out-of-scope |
| 104 | bv2_0147 | no | — | high | 管线巡检标注，无泄漏破损火焰 |

> 本裁判输出为共识金标流程的 1/3 独立票，**非gold**；与裁判2/3聚合前不应对任何条目作最终结论。
