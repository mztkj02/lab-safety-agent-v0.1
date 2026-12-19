# 扩展池首筛：lab_gas_storage（r769）

- Role: `expansion_first_screen_lab_gas_storage`
- Task: `task-168`
- Reviewer: `kimi-k3.1-pro`
- Selection: `group == "lab_general"` 且 `query ∈ {"gas cylinder laboratory", "chemical storage laboratory"}`
- **AI first screen only；非 gold、非人工标注、非验收结果。**

## 汇总

| 项目 | 数量 |
|---|---:|
| Reviewed | 53 / 53 |
| chemical storage laboratory | 24 |
| gas cylinder laboratory | 29 |
| Core7 `yes` | 0 |
| Core7 `partial` | 1 |
| Core7 `no` | 52 |
| Extended 阳性图 | 5 |
| `safety_relevant = true` | 7 |
| `active_heat = yes` | 0 |

## 阳性列表

### Core7

- `yes`: 无。
- `partial`: `commons_245` — `reagent_management`；历史药品储存室内瓶罐标签在现有距离与分辨率下无法核验。

### Extended

| Sample | 类型 | 首筛依据摘要 |
|---|---|---|
| `commons_237` | `open_liquid_container` | 大型工业工艺槽顶部敞开并有大量蒸汽/气雾。 |
| `commons_238` | `open_liquid_container` | 中央敞口工业槽内可见深色液体。 |
| `commons_273` | `gas_cylinder_label_wear` | 气瓶表面和标签区域斑驳，内容物标识不可辨。 |
| `commons_275` | `cable_management`, `gas_cylinder_label_wear` | 仪器台后方及狭窄通道可见松散线缆；前景气瓶标签细节不清且表面磨损明显。 |
| `commons_287` | `open_liquid_container` | 历史加工间的圆形敞口槽内可见深色液体。 |

### 其他安全相关

- `commons_259`: 工业储罐维护中，一名人员站在罐顶，未见护栏或明确防坠连接；属于范围外的高处作业线索，不计入 Core7/Extended 类型。

## 限制

- 本批次大量图片为历史工业设施、建筑外观、技术插图、航天/天文图像或产品式静物；可见范围外线索未外推为教学实验场景阳性。
- `commons_265`、`commons_271` 的原始 `.jpg` 因扩展名与实际格式不符被 `read_image` 拒绝，已按协议读取 `D:\XHHinfo\tmp\lab_fix_r769\commons_265.png` 和 `commons_271.png`。
- 远距离标签、遮挡、历史照片分辨率和工艺容器内容物存在不确定性；相关判断已用 `partial`、`med/low` confidence 或 notes 标示。
- 完整逐图事实、风险类型、范围说明与置信度见同名 JSON；所有结果仍需人工复核。
