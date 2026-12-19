# Batch B 人工确认图（r765；剩余22个AI缺框）

- **只确认是否独立容器**；不是风险验收；A3/A6已在r764确认，不在此表。
- 产物：`missing_remaining22_review_sheet_B1_B11_r765.png`（B1–B11）、`missing_remaining22_review_sheet_B12_B22_r765.png`（B12–B22）；每格=原图padded crop放大+绿原框+编号；PNG**不含AI置信/建议**。
- 回复：`B1留；B2删；B3调 [x1,y1,x2,y2]；…`（不确定写“不确定”）。

| 编号 | 图 | 原框 | 原bbox xyxy | 原conf/certainty（仅清单，PNG不显示） | 说明 |
|---|---|---|---|---|---|
| B1 | #37 | AI-M1 | [117.0, 53.0, 217.0, 137.0] | high/yes | Large clear plastic storage/water jug with red cap |
| B2 | #37 | AI-M2 | [218.0, 79.0, 254.0, 140.0] | high/yes | Small upright clear bottle containing yellow liqui |
| B3 | #22 | AI-M1 | [118.0, 54.0, 181.0, 140.0] | med/yes | Partly occluded rear white bottle/jar with dark-bl |
| B4 | #22 | AI-M2 | [248.0, 69.0, 316.0, 158.0] | high/yes | Tall rear white plastic jar/bottle with pale ribbe |
| B5 | #22 | AI-M3 | [318.0, 68.0, 410.0, 184.0] | high/yes | Large translucent rear jug with molded top handle |
| B6 | #22 | AI-M4 | [386.0, 93.0, 432.0, 176.0] | med/yes | Partly occluded clear bottle with small red cap |
| B7 | #36 | AI-M1 | [32.0, 0.0, 202.0, 301.0] | high/yes | Leftmost large white rectangular plastic jerrycan  |
| B8 | #36 | AI-M2 | [190.0, 71.0, 311.0, 297.0] | high/yes | Second large white rectangular plastic jerrycan |
| B9 | #36 | AI-M3 | [304.0, 62.0, 480.0, 293.0] | high/yes | Broad white plastic jug with rounded shoulder |
| B10 | #36 | AI-M4 | [472.0, 83.0, 598.0, 289.0] | high/yes | Translucent plastic jerrycan with visible molded t |
| B11 | #32 | AI-M1 | [150.0, 68.0, 219.0, 401.0] | high/yes | 右侧与已确认黑色氮气瓶并排的灰色气体钢瓶 |
| B12 | #01 | AI-M1 | [48.0, 183.0, 92.0, 289.0] | med/yes | 下层左后透明袋中的深色瓶 |
| B13 | #01 | AI-M2 | [84.0, 220.0, 137.0, 323.0] | high/yes | 下层左前带白色标签的深色瓶 |
| B14 | #01 | AI-M3 | [112.0, 183.0, 157.0, 273.0] | med/yes | 下层中部偏后透明袋中的深色瓶 |
| B15 | #01 | AI-M5 | [169.0, 211.0, 211.0, 322.0] | high/yes | 下层右侧高透明瓶 |
| B16 | #39 | AI-M1 | [177.0, 67.0, 207.0, 135.0] | high/yes | 后方右侧架子上的高大白色试剂瓶 |
| B17 | #39 | AI-M2 | [119.0, 84.0, 163.0, 122.0] | med/yes | 后方中左带蓝色盖/蓝色内容物的大透明方瓶或罐 |
| B18 | #39 | AI-M3 | [50.0, 115.0, 99.0, 183.0] | med/yes | 左侧后方玻璃仪器旁的大透明烧杯 |
| B19 | #39 | AI-M4 | [151.0, 155.0, 201.0, 202.0] | med/yes | 中右后方金属开口锅/罐状容器 |
| B20 | #17 | AI-M2 | [227.0, 174.0, 258.0, 283.0] | med/yes | 中央袋内中部被遮挡的透明瓶 |
| B21 | #17 | AI-M3 | [281.0, 166.0, 317.0, 280.0] | high/yes | 中央袋内右侧橙色/黄色瓶 |
| B22 | #17 | AI-M4 | [120.0, 118.0, 151.0, 165.0] | med/yes | 后方左侧台面上的透明瓶罐/玻璃容器 |

## 来源/边界
- 来自对象GT v4 `remaining_ai_missing_boxes`：共22个，分布在#37(2)、#22(4)、#36(4)、#32(1)、#01(4)、#39(4)、#17(3)。
- 全是Kimi AI估计框（非人画框）；用户确认的是“是否独立容器”，bbox坐标不因确认而变成人工手画。
- 未改GT/v4/CSV/blind/gold；只备表，不替用户回。
