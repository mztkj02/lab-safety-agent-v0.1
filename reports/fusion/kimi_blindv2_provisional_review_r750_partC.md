# Kimi blind_v2 provisional-only 视觉复核 Part C

- reviewer：`kimi-k3.1-pro`；source snapshot：`r4`
- 范围：筛 `human_visual_status==''`，按 `sample_id` 升序取 `[70:104]`，共 **34** 张；均逐张查看原图，低清/可疑样本另作放大检查。
- 结果：**yes=3，partial=16，no=15**；与 provisional 状态一致 **5/34**，不同 **29/34**。
- 风险标签计数（多标签）：ppe_missing=0；reagent_management=5；flammable_near_heat=1；food_or_drink=1；spill_or_obstruction=13；packaging_damage=0；container_bulging=0。
- 清晰 yes：`bv2_0109`、`bv2_0111`（近景试剂标签不可辨/缺失），`bv2_0139`（开放纸箱内水果直接暴露）。
- 主要冲突：11 张纯地面阻挡但无液体，保守不判 yes；`bv2_0120/0123` 新鲜液体与陈渍难分；`bv2_0142` 热源 active 与桶内易燃性均未核实；密封饮料/食品按 4B 判 no；other 设备问题不强行映射为 7 类。

| sample_id | provisional | Kimi | Kimi risk types | heat | conf | 视觉证据 / 备注 |
|---|---|---|---|---|---|---|
| bv2_0098 | yes / food_or_drink | no | — | no | med | 实验玻璃/塑料容器与纸张；未见可确认的开封饮料。 |
| bv2_0100 | partial / other | partial | reagent_management | no | med | 台边气瓶黄色标签远距不可读；固定问题不纳入7类。 |
| bv2_0101 | yes / spill_or_obstruction | partial | reagent_management | no | low | 瓶罐标签/封口被低清和遮挡影响；未见液滩或堵路。 |
| bv2_0103 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | med | 柜格纸箱略外凸，主通道仍可见；纯阻挡不判yes。 |
| bv2_0104 | partial / other | no | — | no | high | 设备顶篮子与软管，无7类目标。 |
| bv2_0108 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | med | 地面大量泡沫/纸状碎块；无液体，阻断程度人审。 |
| bv2_0109 | yes / reagent_management | yes | reagent_management | no | med | 近景棕色试剂瓶标签文字不可辨。 |
| bv2_0110 | partial / spill_or_obstruction | no | — | no | med | 中央过道连续且较宽，无明确液滩/阻挡。 |
| bv2_0111 | partial / reagent_management | yes | reagent_management | no | med | 近景蓝盖透明瓶无标签，符合2A。 |
| bv2_0113 | yes / spill_or_obstruction | no | — | no | high | 悬挂废物袋完整，无外泄或通道阻挡。 |
| bv2_0115 | partial / spill_or_obstruction | partial | spill_or_obstruction; reagent_management | no | med | 走廊两个圆柱容器占位；无液体，远距标签人审。 |
| bv2_0116 | partial / spill_or_obstruction | partial | spill_or_obstruction | no | high | 过道办公椅、纸箱和桶占位；纯阻挡不判yes。 |
| bv2_0119 | yes / spill_or_obstruction | no | — | no | high | 木箱杂物与黄色安全柜；未见5A目标。 |
| bv2_0120 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | med | 纸上深棕物质及散点，新鲜液体/干渍难分。 |
| bv2_0121 | yes / other | partial | spill_or_obstruction | no | med | 多只黄/黑袋占地面，无液体；纯阻挡人审。 |
| bv2_0122 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | high | 纸箱和袋堆占地面；纯阻挡不判yes。 |
| bv2_0123 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | med | 试管架下棕色泼溅样痕迹，新旧无法确认。 |
| bv2_0124 | partial / reagent_management | no | — | no | high | 仅纸质值日表，无视觉7类目标。 |
| bv2_0125 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | high | 大量开箱与包装占地面，无液体；不等于6A。 |
| bv2_0127 | yes / food_or_drink | no | — | no | high | 红色饮料样瓶白盖密闭，按4B不算。 |
| bv2_0128 | yes / food_or_drink | no | — | no | high | 门边蓝盖饮料瓶密封，未见饮用/泄漏。 |
| bv2_0129 | yes / spill_or_obstruction | no | — | no | med | 台下小包装袋和环状小件靠边，无明确阻断。 |
| bv2_0130 | yes / reagent_management | no | — | no | high | 带盖饮用水与清洁用品，商业标签可见；不脑补为试剂。 |
| bv2_0131 | yes / other | partial | spill_or_obstruction | no | high | 地面插线板和大卷电缆；纯阻挡人审。 |
| bv2_0135 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | high | 地面插线板、适配器和松散线缆；无液体。 |
| bv2_0136 | yes / food_or_drink | no | — | no | high | 冰箱内饮品和包装盒封闭，按4B不算。 |
| bv2_0139 | yes / reagent_management | yes | food_or_drink | no | high | 两箱水果开放暴露于实验区域；纠正风险类型。 |
| bv2_0140 | yes / other | partial | spill_or_obstruction | no | high | 多袋废物与筐占地面；无液体，袋体自然鼓起不算7A。 |
| bv2_0141 | yes / reagent_management | no | — | no | high | 纸箱、泡沫、塑料袋和布料；无试剂标签或6A证据。 |
| bv2_0142 | yes / flammable_near_heat | partial | flammable_near_heat | unclear | med | 三桶紧邻机组/排气管，但active与易燃物身份均未核实。 |
| bv2_0143 | partial / other | no | — | no | high | 两具灭火器外形正常；压力/配置属other，非7类。 |
| bv2_0145 | yes / spill_or_obstruction | partial | spill_or_obstruction | no | high | 金属板靠墙伸入走廊但仍有空余；纯阻挡人审。 |
| bv2_0146 | yes / other | no | — | no | high | 报警控制器通信故障，属other，不映射为7类。 |
| bv2_0147 | partial / other | no | — | no | high | 顶部管线和黄色末端装置，无7类可见异常。 |

## 限制

- 这是 **AI 视觉复核，不是 human gold，也不是验收**；`not_acceptance=true`。
- 未更新 snapshot、CSV、gold 或 merged 字段；`do_not_update_snapshot=true`。
- 数据来源授权仍为 pending，内部快照授权状态保持不变；本报告不授予发布、验收或评测资格。
- 低分辨率静帧不能核实液体新旧、标签文字、容器内容或热源 15 秒 active 窗口；相关样本保留 partial，需人审。
