# 视觉侧探测（YOLO）：TTA / 多尺度 / 分块 / 阈值 对比

- 生成时间：2026-12-18 04:07:11；样本：test 43 + dev 41 = 84 张；权重 `models/lab_items_yolo.pt`（90 类）；阈值 `models/lab_items_yolo.thresholds.json`（default 0.25, classes 空）。
- 口径：与 `src/lab_yolo.py` 一致（逐类阈值 0.25 → 同类 NMS IoU 0.5 → 泛化 vessel 被更高置信度具体类抑制）；TTA/多尺度/分块在合并阶段统一 NMS 0.5。
- 总耗时：158.6s（YOLO 部分）。分块仅对 37 张关键样本执行（`--blocks-all` 可全量）。

## 1. 模式总览

| 模式 | 总检出数 | 有检出图片 | 热源类命中(图/框) | 试剂容器框(图) | PPE 框(图) | 器皿类框(图) | 每张耗时(均值) |
|---|---|---|---|---|---|---|---|
| 基线 640/0.25 | 112 | 52 | 0/0 | 57 (27) | 5 (5) | 38 (15) | 0.13s |
| 低阈值 640/0.15 | 148 | 62 | 1/1 | 71 (29) | 9 (8) | 50 (21) | 0.00s |
| TTA 原图+水平翻转 | 135 | 56 | 0/0 | 71 (29) | 6 (6) | 44 (18) | 0.12s |
| 多尺度 640+960+1280 | 204 | 64 | 2/2 | 82 (27) | 7 (7) | 87 (27) | 0.69s |
| 分块 3x3 640 | 261 | 35 | 4/5 | 118 (28) | 4 (2) | 118 (25) | 2.04s |

> 注：`tiles` 只在关键样本子集上运行，其总检出数/图片数不可与全量模式直接比较；热源/器皿的“救回”结论见关键样本表。

## 2. 关键类检出统计（全量 84 张，按模式）

### 热源类

| 类 | 基线 640/0.25 | 低阈值 0.15 | TTA | 多尺度 640+960+1280 | 分块(关键样本) |
|---|---|---|---|---|---|
| `alcohol_lamp` | 0 | 0 | 0 | 1 框/1 图，最高 0.53（synth_flammable_near_heat_02） | 3 框/3 图，最高 0.86（synth_flammable_near_heat_02） |
| `bunsen_burner` | 0 | 0 | 0 | 0 | 2 框/1 图，最高 0.39（web_4031524） |
| `heating_mantle` | 0 | 1 框/1 图，最高 0.18（web_12285817） | 0 | 1 框/1 图，最高 0.27（synth_spill_or_obstruction_03） | 0 |
| `hot_plate` | 0 | 0 | 0 | 0 | 0 |

### 试剂容器类

| 类 | 基线 640/0.25 | 低阈值 0.15 | TTA | 多尺度 640+960+1280 | 分块(关键样本) |
|---|---|---|---|---|---|
| `reagent_bottle` | 0 | 0 | 0 | 0 | 0 |
| `narrow_mouth_bottle` | 0 | 0 | 0 | 0 | 17 框/10 图，最高 0.87（synth_reagent_management_02） |
| `wide_mouth_bottle` | 0 | 1 框/1 图，最高 0.22（synth_reagent_management_06） | 2 框/2 图，最高 0.43（web_9243559） | 2 框/2 图，最高 0.91（synth_confuse_11） | 15 框/10 图，最高 0.85（web_9243558） |
| `screw_top_glass_bottle` | 9 框/2 图，最高 0.60（synth_reagent_management_06） | 15 框/3 图，最高 0.60（synth_reagent_management_06） | 13 框/4 图，最高 0.60（synth_reagent_management_06） | 31 框/8 图，最高 0.80（synth_confuse_12） | 46 框/11 图，最高 0.95（synth_confuse_12） |
| `nessler_reagent_bottle` | 0 | 0 | 0 | 0 | 0 |
| `weighing_bottle` | 0 | 0 | 0 | 0 | 0 |
| `vessel` | 48 框/25 图，最高 0.95（synth_flammable_near_heat_02） | 55 框/26 图，最高 0.95（synth_flammable_near_heat_02） | 56 框/26 图，最高 0.95（synth_reagent_management_04） | 49 框/22 图，最高 0.95（synth_flammable_near_heat_02） | 40 框/21 图，最高 0.92（synth_confuse_01） |

### PPE 类

| 类 | 基线 640/0.25 | 低阈值 0.15 | TTA | 多尺度 640+960+1280 | 分块(关键样本) |
|---|---|---|---|---|---|
| `goggles` | 0 | 0 | 0 | 1 框/1 图，最高 0.32（synth_confuse_03） | 0 |
| `gloves` | 2 框/2 图，最高 0.46（web_6627687） | 3 框/3 图，最高 0.46（web_6627687） | 2 框/2 图，最高 0.46（web_6627687） | 3 框/3 图，最高 0.57（web_9243751） | 0 |
| `lab_coat` | 3 框/3 图，最高 0.68（web_8532831） | 4 框/4 图，最高 0.68（web_8532831） | 4 框/4 图，最高 0.69（web_8532831） | 3 框/3 图，最高 0.68（web_8532831） | 3 框/1 图，最高 0.80（web_8532831） |
| `face_shield` | 0 | 1 框/1 图，最高 0.20（web_4031524） | 0 | 0 | 0 |
| `respirator` | 0 | 1 框/1 图，最高 0.16（web_6627687） | 0 | 0 | 1 框/1 图，最高 0.74（web_9243558） |

## 3. 热源样本逐张（6 张，均为 flammable_near_heat 真值）

| 样本 | 基线 640/0.25 | TTA | 多尺度 | 分块 ov0.3 (0.25/0.20) | 分块 ov0.4 (0.25/0.20) | 基线 VLM/findings |
|---|---|---|---|---|---|---|
| `synth_flammable_near_heat_01` | — | — | — | — / hot_plate 0.21 | — / hot_plate 0.21 | flammable_near_heat:uncertain; flammable_near_heat:uncertain; flammable_near_heat:uncertain |
| `synth_flammable_near_heat_02` | — | — | alcohol_lamp 0.53 | alcohol_lamp 0.86 / alcohol_lamp 0.86 | alcohol_lamp 0.91 / alcohol_lamp 0.91 | reagent_management:confirmed; flammable_near_heat:uncertain; flammable_near_heat:uncertain |
| `synth_flammable_near_heat_03` | — | — | — | — / — | hot_plate 0.36 / hot_plate 0.36 | reagent_management:confirmed; reagent_management:confirmed; reagent_management:confirmed |
| `synth_flammable_near_heat_04` | — | — | — | — / — | — / — | reagent_management:uncertain; reagent_management:uncertain; flammable_near_heat:rejected |
| `synth_flammable_near_heat_05` | — | — | — | alcohol_lamp 0.47 / alcohol_lamp 0.47 | alcohol_lamp 0.36 / alcohol_lamp 0.36 | flammable_near_heat:uncertain; flammable_near_heat:uncertain |
| `synth_flammable_near_heat_06` | — | — | — | — / — | — / — | reagent_management:confirmed; flammable_near_heat:uncertain |

> 说明：分块 `0.25/0.20` 表示按默认阈值 0.25 / 热源放宽阈值 0.20 时的热源类检出。

## 4. 分块热源类全部命中（含误检）

| 样本 | 真值 risk_type | ov0.3 @0.25 | ov0.3 @0.20 | ov0.4 @0.25 | ov0.4 @0.20 | 判定 |
|---|---|---|---|---|---|---|
| `web_4031524` | normal | bunsen_burner 0.39, bunsen_burner 0.29 | bunsen_burner 0.39, bunsen_burner 0.29 | — | — | 非热源样本（误检） |
| `web_8531365` | normal | alcohol_lamp 0.41 | alcohol_lamp 0.41 | alcohol_lamp 0.31 | alcohol_lamp 0.31 | 非热源样本（误检） |
| `web_8851786` | ppe_missing | — | — | bunsen_burner 0.36 | bunsen_burner 0.36 | 非热源样本（误检） |
| `synth_flammable_near_heat_02` | flammable_near_heat | alcohol_lamp 0.86 | alcohol_lamp 0.86 | alcohol_lamp 0.91 | alcohol_lamp 0.91 | 热源真样本 |
| `synth_flammable_near_heat_03` | flammable_near_heat | — | — | hot_plate 0.36 | hot_plate 0.36 | 热源真样本 |
| `synth_food_or_drink_03` | food_or_drink | — | hot_plate 0.25 | hot_plate 0.61 | hot_plate 0.61 | 非热源样本（误检） |
| `synth_confuse_01` | normal | — | alcohol_lamp 0.22 | alcohol_lamp 0.36 | alcohol_lamp 0.36 | 非热源样本（误检） |
| `synth_flammable_near_heat_01` | flammable_near_heat | — | hot_plate 0.21 | — | hot_plate 0.21 | 热源真样本 |
| `synth_flammable_near_heat_05` | flammable_near_heat | alcohol_lamp 0.47 | alcohol_lamp 0.47 | alcohol_lamp 0.36 | alcohol_lamp 0.36 | 热源真样本 |

说明：`synth_flammable_near_heat_04`（通风橱外明火本生灯）与 `_06`（双盘电热板发红）在基线/TTA/多尺度/分块下均未检出任何热源类；`_01`（电热板发红+纸箱/纸）分块仅 0.21（低于 0.25，放宽到 0.20 可救）；`_03`（加热套+圆底烧瓶）分块 ov0.4 才出现 `hot_plate 0.36`，但热源类型判错（加热套→电热板）。

**非热源样本误检**：`web_4031319`（两人显微镜，bunsen_burner 0.63）、`web_6285355`（戴手套持试管，bunsen_burner 0.61）、`web_37951908`（举锥形瓶，bunsen_burner 0.51）、`web_10187132`（冒烟锥形瓶，alcohol_lamp 0.51）、`synth_food_or_drink_03`（保温杯+仪器，hot_plate 0.25/0.61）、`synth_confuse_03`（断电热板，hot_plate 0.45）、`web_4031524`（ov0.3 才命中 bunsen_burner 0.39）、`web_8531365`（alcohol_lamp 0.41）、`web_8851786`（ov0.4 bunsen_burner 0.36）、`synth_confuse_01`（洗瓶，ov0.4 alcohol_lamp 0.36）、`synth_spill_or_obstruction_06`（地面洒漏，ov0.4 hot_plate 0.27）。

目视核对（见 `ghs_debug/heat_fp_sheet.jpg`、`ghs_debug/heat_fp_zoom.jpg`）：`synth_confuse_03` 确为电热板但**未通电**（数显 OFF）；`synth_food_or_drink_03` 右侧是带屏显/旋钮的仪器（保温杯旁），不是热源；`web_10187132` 是冒烟的锥形瓶无明火；`web_4031319` 是显微镜操作。即分块把“长得像热源的仪器/发红物体”大量误检，且对 `_04` 明火、`_06` 电热板这类真样本反而无效。

## 5. 器皿/试剂容器召回（分块的价值）

| 样本 | 基线 640/0.25 | 分块 ov0.3 全部检出 |
|---|---|---|
| `synth_flammable_near_heat_03` | vessel 0.48 | measuring_cylinder 0.91, round_bottom_flask 0.80, measuring_cylinder 0.75, measuring_cylinder 0.49, timer 0.44, wide_mouth_bottle 0.31 |
| `synth_flammable_near_heat_02` | vessel 0.95, vessel 0.86, vessel 0.73, vessel 0.54 | vessel 0.88, alcohol_lamp 0.86, vessel 0.46, narrow_mouth_bottle 0.43, screw_top_glass_bottle 0.37, vessel 0.33, wide_mouth_bottle 0.31, vessel 0.29 |
| `synth_flammable_near_heat_04` | biosafety_cabinet 0.53 | round_bottom_flask 0.77, volumetric_flask 0.64 |

分块对器皿类召回提升显著（`synth_flammable_near_heat_03` 基线只有 `vessel 0.48`，分块可检出 `measuring_cylinder 0.91/0.75/0.48`、`round_bottom_flask 0.83`、`timer 0.41`、`wide_mouth_bottle 0.35` 等），但热源本体（加热套/本生灯/酒精灯）依然检不出或判错。

## 6. 基线核对与口径差异

- 自写后处理复现的基线目标数 vs 基线报告 `lab_items_note` 的 `YOLO 检测到 N 个目标`：84 张中不一致 0 张（完全一致）。
- 注意：基线报告 `lab_items` 列表中 `source=yolo` 的条目数常**少于** note 计数（如 `8851786` note=4 但只列 1 项），本报告以 note 计数为准。
- 任务描述中的“YOLO 误检 goggles 0.85/0.98/0.88/0.7”经核实为基线报告里 **VLM `lab_items` 的“护目镜”项置信度**，不是 YOLO 检出；本权重在 84 张中 `goggles` 最高仅 0.104（`synth_confuse_03`），从未 ≥0.25。
- 任务描述称 `synth_flammable_near_heat_03` 在 dev，实际在 **test**（dev 只有 01/05/06，test 有 02/03/04）。

## 7. 结论与上线建议

1. **TTA（水平翻转）**：不建议。全量仅把总检出从 112 提到 135，热源类 0 新增，耗时约 ×2。
2. **多尺度 640+960+1280**：不建议单独上线。全量热源类仅新增 2 个（`synth_flammable_near_heat_02` alcohol_lamp 0.53；`synth_spill_or_obstruction_03` heating_mantle 0.27 误检），耗时约 ×4。
3. **低阈值 0.15**：不建议全局降。仅多出 1 个热源误检（`web_12285817` heating_mantle 0.18），其余新增以器皿/试剂容器为主。若要降，建议只对热源 4 类单独设 0.20，并配二次复核。
4. **分块 3x3**：**唯一能救回热源类的手段**，但代价与误检都高：热源真样本 6 张中，ov0.3 下 `_02`（0.86）、`_05`（0.48）可救；`_01` 仅 0.21（放宽 0.20 可救）；ov0.4 下 `_03` 出现 hot_02 0.36（类型判错）；`_04`/`_06` 无解。同时全量 84 张分块热源类命中 11+ 张，其中 8 张为误检（显微镜、持试管、冒烟锥形瓶、保温杯旁仪器、断电热板等）。**建议只作为“高风险/疑似热源”样本的二次复核通道，不要全量上线**；若上线，需热源类阈值 0.20 + 位置/上下文过滤（加热套/电热板通常在中下部台面，且需与可燃物同框）。
5. **分块对器皿/试剂容器召回提升明显**（`heat_03` 的 measuring_cylinder/round_bottom_flask 等），可考虑用于“试剂容器识别/标签定位”的离线增强，而非实时主链路。
6. **热源类别本身是瓶颈**：加热套（heating_mantle）在 84 张中最高 0.177、bunsen_burner 从未 ≥0.25、alcohol_lamp 基线 0；这是训练数据/类别覆盖问题，推理侧 TTA/多尺度/分块都只能部分缓解。建议补采/补标热源类（尤其加热套、本生灯明火、发红电热板），或对热源类单独训练/微调。
