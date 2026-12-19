# 热源 / active 人工框标注工作表 r743（8张A3热源正例图；零API）

- 生成时间：2026-12-19T18:39:51+08:00；生成脚本：`scripts/make_heat_review_sheet_r743.py`（只读输入，零API，未训练，未改默认/阈值/blind）。
- 状态：**待 Lead 审核，尚未发用户**；不是 acceptance，不是盲测金标。
- 交付：`reports/fusion/heat_review_sheet_r743.png`（单张 1640×2778）、`reports/fusion/heat_review_sheet_r743.md`、`reports/fusion/heat_review_sheet_r743.json`。

> **一句话**：8 张原GT热源正例（原GT热源合计=10；active=true 仅 #08、#43）逐图放大，叠加 YW-l 模型候选框（绿框+编号，**候选(非GT)，不是答案**）；请用户按图号回复真实热源位置（候选号，或方位+物名，可多框）+ active + 总数。

## 1. 8张图与原GT（唯一GT来源：`reports/fusion/a3_labeling_filled.csv`）

| 工作表位置 | # | 图像 image_id | 原图尺寸 | 原GT热源 | active | 候选(非GT)数 | sweep@0.03全图命中 | sweep@0.05全图命中 |
|---|---|---|---|---:|---|---:|---:|---:|
| 上半张（第1-2行）·TL（R1C1） | #06 | `ehs_006_nefu_20240914_p03_009` | 462×347 | 1 | false | 2 | 2 | 1 |
| 上半张（第1-2行）·TR（R1C2） | #08 | `ehs_008_nefu_20240914_p04_012` | 260×347 | 1 | true | 0 | 0 | 0 |
| 上半张（第1-2行）·BL（R2C1） | #10 | `ehs_010_nefu_20240914_p04_014` | 260×347 | 1 | false | 1 | 1 | 1 |
| 上半张（第1-2行）·BR（R2C2） | #33 | `ehs_033_shu_2023_06_p02_002` | 1076×450 | 1 | false | 1 | 1 | 1 |
| 下半张（第3-4行）·TL（R3C1） | #34 | `ehs_034_shu_2023_06_p03_003` | 951×474 | 1 | false | 0 | 0 | 0 |
| 下半张（第3-4行）·TR（R3C2） | #35 | `ehs_035_shu_2023_06_p04_005` | 873×474 | 1 | false | 3 | 3 | 0 |
| 下半张（第3-4行）·BL（R4C1） | #39 | `ehs_039_nefu_20250429_p03_001` | 260×347 | 1 | false | 2 | 2 | 2 |
| 下半张（第3-4行）·BR（R4C2） | #43 | `ehs_043_nefu_2021_p08_011` | 415×338 | 3 | true | 2 | 1 | 1 |

- 合计：原GT热源 **10**（1+1+1+1+1+1+1+3）；active=true **仅 #08、#43**（其余6张 false）。8张正是 CSV 中 `heat_source_count_gt>0` 的全部行，顺序同 CSV。
- 以上原GT值原样来自 CSV（`heat_source_count_gt`、`active_heat_visible`），本次不改 CSV、不推断新 GT。

## 2. 工作表怎么读（PNG）

- 单张 PNG **1640×2778**：顶部 58px 说明条 + **2列×4行**、每格 **820×680**（可看作两张2×2上下拼：上半 #06/#08/#10/#33；下半 #34/#35/#39/#43）。读取顺序 R1C1 起，行优先。
  - 行1：`#06`(左) `#08`(右)；行2：`#10`(左) `#33`(右)；行3：`#34`(左) `#35`(右)；行4：`#39`(左) `#43`(右)。
- 每格深蓝表头三行：① `#图号  image_id  原GT热源=N  active=true/false`；② 候选图例（或“本格无绿框”提示）；③ 候选清单（编号+类别+置信度+来源标签）。
- 每格图片：原图按统一比例放大（高图约1.6×，宽图满宽804px），**绿框+数字 = YW-l 模型候选(非GT)**；编号在同一格表头/图下明细一致。**绿框不是GT、不是答案**，可能错、也可能漏。
- 宽图（#33/#34/#35）在图片下方留白处给大字号候选明细：`编号 类别 conf xyxy 来源` + 回复模板；高图（其余5张）候选清单在表头第③行，格底一行回复模板。
- 无 ≥0.03 候选的格子（**#08、#34**）不画绿框：表头写“本格无绿框：YW-l 无 ≥0.03 模型候选(非GT)（全图最高 0.011/0.025，低分框未画）”，并请用户直接说方位+物名。
- 未另写“干净原图”文件（写文件 scope 只允许脚本+这3份产物）；每格本身就是原图放大（仅叠绿候选框/编号），原图只读路径见 JSON `images[].image_path`。
- 候选显示阈值：`conf ≥ 0.03`（包含所有 ≥0.05 的命中；0.05 阈值只会更少：sweep@0.05 见上表）。**0.03 只是展示门槛，不是验收/调参阈值**。

## 3. 请用户怎么回（可直接复制模板）

**格式**：`#图号：热源1=____；热源2=____…；active=是/否；总数=N`

- 位置可写：**候选编号**（如 `候选①`，多框写 `候选①/②`），或 **方位+物名**（方位用 左上/上中/右上/左中/中央/右中/左下/中下/右下，可多框），能直接在图上画框后回传更好。
- 绿色候选框是模型候选(非GT)，**可能错、可能漏**；若都不对/少了，直接写：`候选①②不对；热源1=…；漏N个在…`。若候选都对且没漏，可不写“漏”；写 `漏0` 也可以。
- 下面每行的 `active` 与 `总数` 是**原GT（用户此前所报）**，如仍正确无需改，如要改直接改；主要请补上 `____` 里的真实热源位置。

```text
#06：热源1=____（候选①/②或方位+物名）；active=否；总数=1
#08：热源1=____（方位+物名）；active=是；总数=1
#10：热源1=____（候选①或方位+物名）；active=否；总数=1
#33：热源1=____（候选①或方位+物名）；active=否；总数=1
#34：热源1=____（方位+物名）；active=否；总数=1
#35：热源1=____（候选①/②/③或方位+物名）；active=否；总数=1
#39：热源1=____（候选①/②或方位+物名）；active=否；总数=1
#43：热源1=____；热源2=____；热源3=____（候选①②或方位+物名）；active=是；总数=3
```

- 已确认候选正确时，最简回复示例：`#06：热源1=候选①；active=否；总数=1`。
- 原GT热源数超过1的只有 **#43（3个）**，请分别给出热源1/2/3；其余7张原GT热源=1。
- active 原GT=true 仅 **#08、#43**；其余 false。若看图后要改 active/总数，直接改数字即可。
- 看不清/不确定写“不确定”，不要猜。

## 4. 逐图候选框明细（全部为模型候选，非GT）

说明：除 `#08/#34` 外，每张至少1个候选。表内 `xyxy` 为**原图像素坐标**（x1,y1–x2,y2，左上–右下）；`sheet_px_rect` 见 JSON。来源：`yw_l_full`=a3_heat_lowconf_diagnostic.json 的 YW-l 全图（conf0.01诊断）；`yw_l_tiles2x2` 等=a3_yw_l_heat_tiled_probe.json 瓦片探针（conf≥0.25）。

### #06 — `ehs_006_nefu_20240914_p03_009`（R1C1，TL；462×347）

- 原GT热源：**1**；active：**false**（未在加热）；annotation_status：`partial_user_wechat`
- CSV notes（原样）：用户原话：4（？） 1 否 some；container_count_gt记unknown（用户标不确定）
- 候选(非GT)：**2 个**（YW-l，conf≥0.03；绿框编号一致）

| 编号 | cls | conf | xyxy（原图） | 来源 | 合并的原始命中 |
|---|---|---:|---|---|---|
| ① | hot plate | 0.539 | 93.2,24.5–196.1,75.6 | 2×2瓦片+全图（`yw_l_tiles2x2`） | `yw_l_tiles2x2` 0.539 [93.2,24.5–196.1,75.6]；`yw_l_tiledprobe_full` 0.356 [88.9,24.5–196.2,76.5]；`yw_l_full` 0.3555 [88.9,24.5–196.2,76.5] |
| ② | hot plate | 0.0333 | 91,64.4–189.2,93.1 | 全图（`yw_l_full`） | `yw_l_full` 0.0333 [91,64.4–189.2,93.1] |

- 合并说明：同物体不同视角的命中按 class-agnostic IoU≥0.5 合并为同一个编号；代表框取置信度最高的一条。
- 低于 0.03（未画、非候选，仅记录）：`yw_l_full` alcohol lamp 0.013 [87,0.1–196.5,91.2]
- sweep 全图命中（class/conf，无xyxy）：@0.03 = 2 个（hot plate 0.3555; hot plate 0.0333）；@0.05 = 1 个（hot plate 0.3555）。
- 既有 heat 专项模型瓦片探针（lab_items/chemeq25, tiles2x2）：`lab_items` 0 框、`chemeq25` 0 框（全空，未画）。
- 建议回复：`#06：热源1=____（候选①/②或方位+物名）；active=否；总数=1`

### #08 — `ehs_008_nefu_20240914_p04_012`（R1C2，TR；260×347）

- 原GT热源：**1**；active：**true**（正在加热）；annotation_status：`single_user_wechat`
- CSV notes（原样）：用户原话：0 1 是 all
- 候选(非GT)：**无 ≥0.03 候选**（本格不画绿框）；YW-l 全图最高仅 **0.0112**（低于显示阈值，未画）。
- 低于 0.03（未画、非候选，仅记录）：`yw_l_full` hot plate 0.0112 [0,139.2–40.7,262.1]
- sweep 全图命中（class/conf，无xyxy）：@0.03 = 0 个；@0.05 = 0 个。
- 既有 heat 专项模型瓦片探针（lab_items/chemeq25, tiles2x2）：`lab_items` 0 框、`chemeq25` 0 框（全空，未画）。
- 建议回复：`#08：热源1=____（方位+物名）；active=是；总数=1`

### #10 — `ehs_010_nefu_20240914_p04_014`（R2C1，BL；260×347）

- 原GT热源：**1**；active：**false**（未在加热）；annotation_status：`single_user_wechat`
- CSV notes（原样）：用户原话：3 1 否 all
- 候选(非GT)：**1 个**（YW-l，conf≥0.03；绿框编号一致）

| 编号 | cls | conf | xyxy（原图） | 来源 | 合并的原始命中 |
|---|---|---:|---|---|---|
| ① | heating mantle | 0.0528 | 23.1,135.4–221.5,321.9 | 全图（`yw_l_full`） | `yw_l_full` 0.0528 [23.1,135.4–221.5,321.9] |

- 低于 0.03（未画、非候选，仅记录）：`yw_l_full` hot plate 0.0227 [43.5,78.2–141.4,139.4]
- sweep 全图命中（class/conf，无xyxy）：@0.03 = 1 个（heating mantle 0.0528）；@0.05 = 1 个（heating mantle 0.0528）。
- 既有 heat 专项模型瓦片探针（lab_items/chemeq25, tiles2x2）：`lab_items` 0 框、`chemeq25` 0 框（全空，未画）。
- 建议回复：`#10：热源1=____（候选①或方位+物名）；active=否；总数=1`

### #33 — `ehs_033_shu_2023_06_p02_002`（R2C2，BR；1076×450）

- 原GT热源：**1**；active：**false**（未在加热）；annotation_status：`approx_user_wechat`
- CSV notes（原样）：用户原话：#33 ≈15 1 否 部分可見；container_count_gt 按用户≈估计值录入（近似、非精确）
- 候选(非GT)：**1 个**（YW-l，conf≥0.03；绿框编号一致）

| 编号 | cls | conf | xyxy（原图） | 来源 | 合并的原始命中 |
|---|---|---:|---|---|---|
| ① | alcohol lamp | 0.1333 | 41.1,35.3–112.6,115 | 全图（`yw_l_full`） | `yw_l_full` 0.1333 [41.1,35.3–112.6,115] |

- sweep 全图命中（class/conf，无xyxy）：@0.03 = 1 个（alcohol lamp 0.1333）；@0.05 = 1 个（alcohol lamp 0.1333）。
- 既有 heat 专项模型瓦片探针（lab_items/chemeq25, tiles2x2）：`lab_items` 0 框、`chemeq25` 0 框（全空，未画）。
- 建议回复：`#33：热源1=____（候选①或方位+物名）；active=否；总数=1`

### #34 — `ehs_034_shu_2023_06_p03_003`（R3C1，TL；951×474）

- 原GT热源：**1**；active：**false**（未在加热）；annotation_status：`approx_user_wechat`
- CSV notes（原样）：用户原话：#34 ≈3 1 否 全不可見；container_count_gt 按用户≈估计值录入（近似、非精确）；2026-12-19 17:41 +08:00 bbox确认1、2、3都是容器（GT3）；annotation_status仍approx_user_wechat为保守原≈口径，非新分歧
- 候选(非GT)：**无 ≥0.03 候选**（本格不画绿框）；YW-l 全图最高仅 **0.0254**（低于显示阈值，未画）。
- 低于 0.03（未画、非候选，仅记录）：`yw_l_full` hot plate 0.0254 [769.9,98.3–797.1,139.1]；`yw_l_full` heating plate 0.0214 [768,134.7–796.4,156.7]；`yw_l_full` hot plate 0.017 [767.7,134.4–797.1,157.6]；`yw_l_full` alcohol lamp 0.015 [626.9,35.9–640.6,58.5]；`yw_l_full` hot plate 0.0113 [78.1,240.1–138.1,278.7]；`yw_l_full` hot plate 0.0111 [630.9,298.6–738,355.2]
- sweep 全图命中（class/conf，无xyxy）：@0.03 = 0 个；@0.05 = 0 个。
- 既有 heat 专项模型瓦片探针（lab_items/chemeq25, tiles2x2）：`lab_items` 0 框、`chemeq25` 0 框（全空，未画）。
- 建议回复：`#34：热源1=____（方位+物名）；active=否；总数=1`

### #35 — `ehs_035_shu_2023_06_p04_005`（R3C2，TR；873×474）

- 原GT热源：**1**；active：**false**（未在加热）；annotation_status：`approx_user_wechat`
- CSV notes（原样）：用户原话：#35 ≈55 1 否 部分可見；container_count_gt 按用户≈估计值录入（近似、非精确）
- 候选(非GT)：**3 个**（YW-l，conf≥0.03；绿框编号一致）

| 编号 | cls | conf | xyxy（原图） | 来源 | 合并的原始命中 |
|---|---|---:|---|---|---|
| ① | alcohol lamp | 0.0484 | 708.9,277.4–779.9,442.5 | 全图（`yw_l_full`） | `yw_l_full` 0.0484 [708.9,277.4–779.9,442.5] |
| ② | alcohol lamp | 0.0388 | 680.6,281.5–703.6,316.9 | 全图（`yw_l_full`） | `yw_l_full` 0.0388 [680.6,281.5–703.6,316.9] |
| ③ | hot plate | 0.031 | 132.7,372.6–163.8,383.1 | 全图（`yw_l_full`） | `yw_l_full` 0.031 [132.7,372.6–163.8,383.1] |

- 低于 0.03（未画、非候选，仅记录）：`yw_l_full` alcohol lamp 0.018 [310.6,92.6–332.8,137.2]；`yw_l_full` alcohol lamp 0.0152 [732.9,277.4–762.3,311.6]；`yw_l_full` hot plate 0.015 [192.4,348.5–238.4,373]
- sweep 全图命中（class/conf，无xyxy）：@0.03 = 3 个（alcohol lamp 0.0484; alcohol lamp 0.0388; hot plate 0.031）；@0.05 = 0 个。
- 既有 heat 专项模型瓦片探针（lab_items/chemeq25, tiles2x2）：`lab_items` 0 框、`chemeq25` 0 框（全空，未画）。
- 建议回复：`#35：热源1=____（候选①/②/③或方位+物名）；active=否；总数=1`

### #39 — `ehs_039_nefu_20250429_p03_001`（R4C1，BL；260×347）

- 原GT热源：**1**；active：**false**（未在加热）；annotation_status：`approx_user_wechat`
- CSV notes（原样）：用户原话：#39 ≈12 1 否 部分可見；container_count_gt 按用户≈估计值录入（近似、非精确）
- 候选(非GT)：**2 个**（YW-l，conf≥0.03；绿框编号一致）

| 编号 | cls | conf | xyxy（原图） | 来源 | 合并的原始命中 |
|---|---|---:|---|---|---|
| ① | hot plate | 0.1682 | 60.3,199.5–132.1,241.2 | 全图（`yw_l_full`） | `yw_l_full` 0.1682 [60.3,199.5–132.1,241.2] |
| ② | alcohol lamp | 0.0814 | 34.7,0.1–89,44.4 | 全图（`yw_l_full`） | `yw_l_full` 0.0814 [34.7,0.1–89,44.4] |

- 低于 0.03（未画、非候选，仅记录）：`yw_l_full` alcohol lamp 0.0191 [38.7,98.1–56,128.6]
- sweep 全图命中（class/conf，无xyxy）：@0.03 = 2 个（hot plate 0.1682; alcohol lamp 0.0814）；@0.05 = 2 个（hot plate 0.1682; alcohol lamp 0.0814）。
- 既有 heat 专项模型瓦片探针（lab_items/chemeq25, tiles2x2）：`lab_items` 0 框、`chemeq25` 0 框（全空，未画）。
- 建议回复：`#39：热源1=____（候选①/②或方位+物名）；active=否；总数=1`

### #43 — `ehs_043_nefu_2021_p08_011`（R4C2，BR；415×338）

- 原GT热源：**3**；active：**true**（正在加热）；annotation_status：`single_user_wechat`
- CSV notes（原样）：用户原话：#43 3 3 是 部分可見
- 候选(非GT)：**2 个**（YW-l，conf≥0.03；绿框编号一致）

| 编号 | cls | conf | xyxy（原图） | 来源 | 合并的原始命中 |
|---|---|---:|---|---|---|
| ① | hot plate | 0.39 | 366.7,257.7–415,291.4 | 2×2瓦片（`yw_l_tiles2x2`） | `yw_l_tiles2x2` 0.39 [366.7,257.7–415,291.4] |
| ② | alcohol lamp | 0.0907 | 248.3,64.4–299.4,192.2 | 全图（`yw_l_full`） | `yw_l_full` 0.0907 [248.3,64.4–299.4,192.2] |

- 低于 0.03（未画、非候选，仅记录）：`yw_l_full` alcohol lamp 0.0118 [248.9,65.3–303.4,337.1]
- sweep 全图命中（class/conf，无xyxy）：@0.03 = 1 个（alcohol lamp 0.0907）；@0.05 = 1 个（alcohol lamp 0.0907）。
- 既有 heat 专项模型瓦片探针（lab_items/chemeq25, tiles2x2）：`lab_items` 0 框、`chemeq25` 0 框（全空，未画）。
- 建议回复：`#43：热源1=____；热源2=____；热源3=____（候选①②或方位+物名）；active=是；总数=3`

## 5. 候选来源、交叉核验与边界

1. **原GT来源**：`reports/fusion/a3_labeling_filled.csv`；8行 `image_id`/`width`/`height`/`heat_source_count_gt`/`active_heat_visible` 与 diagnostic JSON 逐项一致（脚本断言：image/gt/active）。
2. **YW-l 全图 xyxy**：`reports/fusion/a3_heat_lowconf_diagnostic.json` 的 `rows[].yw[]`：8张 heat 正例每个 `[cls, conf, xyxy]`，为 conf0.01 全图诊断；本表取 conf≥0.03 者。
3. **sweep 只是交叉核验**：`reports/fusion/a3_openvocab_heat_lowconf_sweep.json` 的 threshold rows 只有 class/conf，**没有 xyxy**（因此不能用它画框）。脚本逐阈值 0.02/0.03/0.04/0.05/0.06/0.08/0.1/0.15/0.2/0.25 核对：sweep 的每图 hit 多重集 == diagnostic `yw[]` 中 conf≥该阈值者，全部一致；故 full-frame 候选完整性与 xyxy 取自 diagnostic，sweep 仅佐证命中数。
4. **YW-l 瓦片探针**：`reports/fusion/a3_yw_l_heat_tiled_probe.json` 的 `per_image_boxes`（full / tiles2x2 / tiles3x3，conf≥0.25，10% overlap，NMS0.5，imgsz640 CPU）。对这8张、conf≥0.03 的命中只有：
   - #06：`full` hot plate 0.356 [88.9,24.5–196.2,76.5]；`tiles2x2` hot plate 0.539 [93.2,24.5–196.1,75.6]
   - #43：`tiles2x2` hot plate 0.39 [366.7,257.7–415,291.4]
   - 其它6张与 tiles3x3 均为空。`#06` 的 full .356 / tiles2x2 .539 与 diagnostic .3555 是同一物体（IoU≥0.5），合并为候选①（取 .539 为代表）；`#43` 的 tiles2x2 .390 是 full 命中(.0907)之外的新增候选，按分排序后编号为①（full .0907 为②）。
5. **既有 heat 专项模型**：`reports/fusion/a3_heat_tiled_existing_models_probe.json` 的 `lab_items_tiles2x2` 与 `chemeq25_tiles2x2` 对这8张全部为 `[]`（0框）——作为“现有模型给不出候选”的反证记录；未画。
6. **模型背景（来自原JSON metrics，非本表验收）**：YW-l 瓦片探针 conf0.25 在43张 heat numeric 图上 full tp1/fn9（anyhit 1/8）、tiles2x2 tp2/fn8（anyhit 2/8）、tiles3x3 tp0/FP1/fn10（anyhit 0/8）——零样本候选很弱，**候选大概率错/漏**，这正是需要人工框的原因。候选框仅作“指位置”的辅助，不能当GT、不能拿来做召回分母。
7. **diagnostic 中其它低分字段**：`lab` 全空；`chemeq` 仅 #39 有 2 条（0.0219/0.0104，均<0.03）。不属于本次 YW-l 候选池，未画；JSON 的 `below_threshold_hits` 只收 YW-l(diag yw + tiled probe) 命中。
8. **阈值/默认/blind**：未训练；未调阈值/默认；0.03 仅本表显示阈值；未读/未改 blind 数据；未改任何已有 CSV/JSON/PNG；只写 `scripts/make_heat_review_sheet_r743.py` 与三份 `reports/fusion/heat_review_sheet_r743.*`。

## 6. 本表的限制（请 Lead/用户不要误读）

- 表头 `原GT热源` 是**原GT场景计数**（用户此前所报），不是框标注；本表要用户补的是“热源在哪（框/方位）+ active 确认”，**不会自动改原GT计数**。用户若回复总数不同，应作为新的人工更正后续单独入账（本任务不动 CSV）。
- 候选框全为 **YW-l 模型候选(非GT)**；绿框可能盖住/偏离真实热源，也可能漏掉真实热源。
- `#08`、`#34` 没有 ≥0.03 候选（best 0.0112 / 0.0254，未画），用户必须直接描述位置或画框。
- 候选类别名（如 `hot plate`、`alcohol lamp`、`heating mantle`）是 YW-l 开放词表输出，不一定符合图中真实器物件名/中文习惯；仅作候选描述。
- 单张 PNG 为 2列×4行（两张2×2上下拼）；如果 Lead 更希望拆成两张独立 PNG 或每张严格 2×2×2 文件，需要 Lead 明确后另改（本次受写文件 scope 限制只出 `heat_review_sheet_r743.png` 一张）。

## 7. 交接 / 下一步

- Lead 审核本表（PNG 可读性、候选标注非GT是否醒目、模板是否好回）。
- 审核通过后：发 PNG + 第3节回复模板/说明给用户；用户回复后（例如 `#06：热源1=候选①；active=否；总数=1`），再据此生成/补热源 bbox GT 与 active 复核记录（另行任务，不在本表写 CSV）。
- 相关文件：`heat_review_sheet_r743.png`、`heat_review_sheet_r743.json`（逐图 image_rect/candidates/all_hits/sheet_px_rect、模板 lines、crosschecks）。

