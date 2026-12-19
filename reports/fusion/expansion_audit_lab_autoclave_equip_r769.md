# 扩展池首筛：lab_autoclave_equip（r769）

- **AI first screen only / not gold / 非人工验收**；reviewer=`kimi-k3.1-pro`，role=`expansion_first_screen_lab_autoclave_equip`，task=`task-171`。
- 选择：`group=lab_general` 且 `query ∈ {autoclave laboratory, laboratory equipment}`。
- 完整审图 **54/54**：`laboratory equipment` 29张，`autoclave laboratory` 25张。

## 汇总

| 指标 | 数量 / ID |
|---|---|
| Core7 yes | **0** |
| Core7 partial | **2**：`commons_045`, `commons_047` |
| Core7 no | **52** |
| 扩展风险阳性 | **6**：`commons_042`, `commons_043`, `commons_179`, `commons_185`, `commons_189`, `commons_194` |
| safety_relevant | **10** |
| active_heat=yes | **7**：`commons_055`, `commons_185`, `commons_186`, `commons_188`, `commons_194`, `commons_198`, `commons_205` |

## 阳性及灰区列表

| sample_id | Core7 | 扩展风险 | active_heat | 可见依据与边界 |
|---|---|---|---|---|
| commons_042 | no | open_liquid_container | no | 多个敞口烧杯/锥形瓶含彩色液体；教学摆拍，范围外。 |
| commons_043 | no | open_liquid_container | no | 编号器具静物中的烧杯含透明液体且敞口；教学摆拍。 |
| commons_045 | **partial: ppe_missing** | — | no | 戴手套操作打开的低温容器，前臂裸露；面部未入镜，PPE仅列灰区。 |
| commons_047 | **partial: ppe_missing** | — | no | 戴手套开启设备并处理玻璃器皿，前臂裸露；面部未入镜，PPE仅列灰区。 |
| commons_052 | no | — | no | 历史高压放电演示，电弧附近有人就坐；仅记明确范围外安全线索。 |
| commons_179 | no | cable_management | unclear | 压力容器底部及周围地面有松散黑色走线。 |
| commons_181 | no | — | no | 历史工业设备破损且周围碎片散布；不套用包装或液体标签。 |
| commons_185 | no | cable_management | yes | 通电灭菌器置于地面，多根线缆盘绕在周边通行区域。 |
| commons_189 | no | cable_management | no | 灭菌器支架下方多根管线松垮盘绕；无法逐一区分电线与软管。 |
| commons_194 | no | dirty_floor | yes | 控制箱运行/发热灯亮起，周边地面有多处不规则脏污；未见明确液体滩。 |

## 限制

- 仅按单张可见画面首筛；压力、温度、标签内容和设备实际运行阶段不能由静帧完全确认。`active_heat`是独立观察，**不等同于**`flammable_near_heat`；本批未见独立明确易燃物与热源组合。
- 历史照片、工业现场、产品式静物及示意图均注明范围边界，未向现实教学实验场景外推。纯地面阻挡、普通台面布线、空玻璃器皿和带盖容器未强行计风险。
- `commons_034`, `commons_053`, `commons_054`, `commons_055`, `commons_057`, `commons_059` 原`.jpg`扩展名与实际格式不符，已按协议读取 `D:\XHHinfo\tmp\lab_fix_r769\` 下同名预转PNG；无未审图片。
- 逐图文件、query、license、证据、置信度及notes见同名JSON。
