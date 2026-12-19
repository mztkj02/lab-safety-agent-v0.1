# 用户确认的7类风险口径（r746；2026-12-19）

- 记录时间：2026-12-19 20:16 +08:00；用户微信原文如下；全部规则/阈值/例外**用户可自行调节**。

```text
1.A，006正常，但是这个口径要允许用户自己调节，之后六条也是
2.A，算
3.B，时间限制15s
4.B， management
5.A
6. A，归 container
7.A
```

| 类 | 用户选择 | 口径摘要 | 用户补充/默认假设 | 可调参数 |
|---|---|---|---|---|
| ppe_missing | 1A | 台前动手=白大褂+护目镜+手套三件套；参观/办公/示教豁免 | 006式(白大褂+持试管、无护目镜/手套)=正常 | 三件套/豁免/边界均可调 |
| reagent_management | 2A | 只算近看可见的标签缺失/破损/不可辨+非普通器皿/教学展示；远距/柜内看不清→人审 | 柜内清晰可见的无标签瓶=算 | label可见性/柜内规则可调 |
| flammable_near_heat | 3B | active含刚熄仍烫；≤15s | residual_heat_active_window_s=15；近热源需active+独立明确易燃物+同台面≤50cm(默认假设可调) | 时间15s/距离/条件可调 |
| food_or_drink | 4B | 只算已开封/食用/暴露的 | 食品在试剂柜归reagent_management；空包装未定→默认人审 | 状态/归属可调 |
| spill_or_obstruction | 5A | 可见液体滩/正在泄漏+明确阻挡通道/出口；陈旧干渍/棕色残留→只人审 | — | 阈值/陈旧残留可调 |
| packaging_damage | 6A | 包装破裂+无菌屏障破坏/内容暴露；压皱/仅标签坏不算 | 胀袋归container_bulging | 范围可调 |
| container_bulging | 7A | 任何容器/密封包装明显鼓胀或严重变形（轻微凹陷/自然褶皱不算） | commons_035 auto+abstention是否整帧人审未明确→默认保守整帧人审 | 范围/灰区策略可调 |

## 立即影响
- **A4 R1 `F_reagent_label_nonempty` 与2A冲突**：近看label absent/illegible应算风险，R1作废/需改写为v2（近看清晰缺失/不可辨可保留；远距/柜内看不清→human_review）；a4-prereg2已收到更新要求。
- **active heat 15s窗口**：熄灭/停止加热/最后发热指示后≤15s仍active；需在状态机/规则内实现可调参数；超过15s不凭余热自动判。
- 食品在试剂柜→reagent_management；胀袋→container_bulging（非packaging）。
- 所有口径/阈值/例外必须config-driven、用户可调；当前是用户确认policy输入，非验收/尚无自动确认。
