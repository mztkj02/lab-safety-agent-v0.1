# 视觉侧探测报告（REPORT）

> 生成：2026-12-18 04:13；脚本 `scripts/iter_yolo_probe.py`；只探测不改 src。

## 结论（TL;DR）

1. **热源类召回是模型能力问题**：84 张里 `alcohol_lamp`/`bunsen_burner`/`heating_mantle`/`hot_plate` 基线 0 命中（conf≥0.25）；TTA 无新增；多尺度仅 `_02` alcohol_lamp 0.53 + 1 误检；**分块 3×3 是唯一有效手段**（`_02` 0.86、`_05` 0.48 稳救；`_01` 0.21 需阈值 0.20；`_03` 仅 ov0.4 出现 hot_plate 0.36 且类型判错；`_04`/`_06` 无解），但全量分块热源命中 11+ 张、8 张误检、耗时 ×8。
2. **护目镜“存在 vs 佩戴”**：YOLO 侧无法区分——`goggles` 类在 84 张最高仅 0.104、从未 ≥0.25，且无 person 检测器；基线报告的“护目镜 0.85/0.98/0.88/0.7”是 VLM 置信度。PPE 误报（12285817/15831822/8531365/9243751/9574397）和漏报（8851786）都在 VLM，应改 prompt/复核而非 YOLO。
3. **OCR**：84 张中仅约 10 张能读到文本；关键词命中仅 `confuse_08`（原图 3-1-0/0.1M/10.0）、`confuse_12`（up2x `BIO BASIC` 0.94）、`confuse_17`（gray2x `Distilledwater` 0.93；sharp2x `DistilledWater`；crop `water` 0.91）；`food_02` 2x 读到 `WATER` 0.88。`confuse_11`（背对标签）与 `reagent_management_04`（模糊手写）无解。**OCR 只能作“可读”正证据，不能反推“无标签”**。
4. **GHS**：严格红菱形只命中 `confuse_11`（红框感叹号）与 `confuse_06`（骷髅/腐蚀），另 `heat_06` 红色发热丝误检；黄黑三角/蓝圆不可用。可作 `ghs_visible` 正向弱证据，不得反向判无 GHS。
5. **食品**：YOLO 无 food/drink 类、OCR 基本无文本（仅 `food_02` 2x 的 `WATER`）；视觉侧无解，维持 VLM。

## 量化数字（全量 84 张）

| 模式 | 总检出 | 热源类命中 | 每张耗时 |
|---|---|---|---|
| 基线 640/0.25 | 112 | 0 图/0 框 | 0.13s |
| 低阈值 640/0.15 | 148 | 1 图/1 框 | 0.00s |
| TTA 原图+水平翻转 | 135 | 0 图/0 框 | 0.12s |
| 多尺度 640+960+1280 | 204 | 2 图/2 框 | 0.69s |
| 分块 3x3 640 | 261 | 4 图/5 框 | 2.04s |

分块仅在关键样本（热源/PPE/标签/食品）上跑，所以其总检出数不与全量模式横向比较；全量分块热源命中数来自 `--blocks-all` 的补充扫描（`web_4031319` 0.63、`web_6285355` 0.61、`web_37951908` 0.51、`web_10187132` 0.51、`synth_confuse_03` 0.45、`synth_food_or_drink_03` 0.25/0.61、`web_4031524` 0.39、`web_8531365` 0.41 等）。

热源 6 样本（分块 ov0.3/0.4 @0.25，括号内为 @0.20）：
- `synth_flammable_near_heat_01`：基线 —；多尺度 —；分块 ov0.3 — (hot_plate 0.21)；ov0.4 — (hot_plate 0.21)
- `synth_flammable_near_heat_02`：基线 —；多尺度 alcohol_lamp 0.53；分块 ov0.3 alcohol_lamp 0.86 (alcohol_lamp 0.86)；ov0.4 alcohol_lamp 0.91 (alcohol_lamp 0.91)
- `synth_flammable_near_heat_03`：基线 —；多尺度 —；分块 ov0.3 — (—)；ov0.4 hot_plate 0.36 (hot_plate 0.36)
- `synth_flammable_near_heat_04`：基线 —；多尺度 —；分块 ov0.3 — (—)；ov0.4 — (—)
- `synth_flammable_near_heat_05`：基线 —；多尺度 —；分块 ov0.3 alcohol_lamp 0.47 (alcohol_lamp 0.47)；ov0.4 alcohol_lamp 0.36 (alcohol_lamp 0.36)
- `synth_flammable_near_heat_06`：基线 —；多尺度 —；分块 ov0.3 — (—)；ov0.4 — (—)

## 建议

- **不要**上 TTA、多尺度全量、全局低阈值；收益极小、耗时/误检不划算。
- **可做**：热源 4 类阈值单独 0.20 + 分块 3×3 仅对高风险/疑似热源样本二次复核（需配“热源与可燃物同框/台面中下部”过滤，压误检）；离线用分块增强试剂容器/器皿召回。
- **OCR**：全量 `full+up2x`，关键瓶体 crop 再跑 `gray2x/sharp2x`；关键词（`Distilled|water|BIO|0.1M|CORROSIVE` 近似）只作正向线索；OCR 为空不判无标签。
- **护目镜**：YOLO 侧不动；改 VLM prompt（强调“佩戴在眼部”与“挂颈/放台面/推额头/普通眼镜”区分），谨慎开启 `ppe_zoom` 头部复核（历史：dev 漏报 0.186→0.116 但误报 0.116→0.233）。
- **GHS**：严格红菱形作 `ghs_visible` 正证据；不得反向判无 GHS。
- **长期**：补采/补标加热套、本生灯明火、发红电热板；或对热源类单独微调。

## 证据与文件

- 详细数据：`probe_yolo.json`、`probe_yolo.md`、`probe_ocr.json`、`probe_ocr.md`、`README.md`。
- 目视核对图：`ghs_debug/heat01_full.jpg`、`ghs_debug/heat01_plate.jpg`（`_01` 发红电热板+纸箱/纸/纸巾）；`ghs_debug/heat_fp_sheet.jpg`（分块误检：`confuse_03` 断电热板、`food_03` 保温杯旁仪器、`web_10187132` 冒烟锥形瓶、`web_4031319` 显微镜、`web_6285355`、`web_37951908`）；`ghs_debug/heat_fp_zoom.jpg`；`ghs_debug/confuse11_red.jpg`、`ghs_debug/confuse06_red.jpg`、`ghs_debug/heat06_red.jpg`（GHS/误检裁剪）；`ghs_debug/ppe_fp_sheet.jpg`（PPE 误报样本）；`ghs_debug/confuse12_tri.jpg`（黄黑三角误检）。

## 口径/事实更正

- 任务描述“dev `synth_flammable_near_heat_03`”有误：`_03` 在 **test**（dev 为 01/05/06，test 为 02/03/04）。
- 任务描述“YOLO 误检 goggles 0.85/0.98/0.88/0.7”有误：这些是基线报告 VLM `lab_items` 的护目镜置信度；YOLO `goggles` 最高 0.104。
- 基线报告 `lab_items` 的 `source=yolo` 条目数少于 `lab_items_note` 的 YOLO 计数（如 8851786 note=4 只列 1 项）；本报告以 note 计数为准，自写后处理复现与 note 完全一致。
- YOLO/OCR 输入通道：必须传 PIL 或 BGR ndarray；传 RGB ndarray 会 R/B 错位（早期探测曾因此得到不可靠数值，已弃用）。