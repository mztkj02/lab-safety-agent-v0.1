# 视觉侧探测报告（README）

> 任务：只探测与给建议，**不改 src**；脚本 `scripts/iter_yolo_probe.py` 可重复运行。

## 0. 一句话结论

- 当前 `models/lab_items_yolo.pt` 在 84 张上**从未以 ≥0.25 检出任何热源类或 goggles**；基线“护目镜 0.85/0.98/0.88/0.7”是 VLM 置信度，不是 YOLO。
- 热源类召回瓶颈在模型本身：TTA/多尺度帮助极小，**分块 3×3 是唯一能救回部分热源样本的手段**（`_02`/`_05` 稳救，`_01` 需阈值 0.20，`_03` 仅 ov0.4 且类型判错，`_04`/`_06` 无解），但误检高、耗时约 ×8。
- OCR 只能作“标签可读”的正向弱证据：能救 `confuse_08`（原图）、`confuse_12`（2x/crop）、`confuse_17`（gray2x/sharp2x/crop），救不了 `confuse_11`（背对）与 `reagent_management_04`（模糊手写）；OCR 为空不能判“无标签”。
- GHS 严格红菱形高精度低召回，可作正证据；黄黑三角/蓝圆不可用。
- 护目镜“存在 vs 佩戴”：YOLO 侧无法区分（goggles 类几乎不触发、无 person 检测器）；PPE 误报主要来自 VLM 对侧脸/口罩/俯身/遮挡的判断，应改 VLM prompt/复核，而不是调 YOLO 阈值。

## 1. YOLO 探测结果

- 样本：test 43 + dev 41 = 84 张；耗时 158.6s；分块样本 37 张。

| 模式 | 总检出 | 热源命中(图/框) | 每张耗时 | 相对基线 |
|---|---|---|---|---|
| 基线 640/0.25 | 112 | 0/0 | 0.13s | 1.0× |
| 低阈值 640/0.15 | 148 | 1/1 | 0.00s | 0.0× |
| TTA 原图+水平翻转 | 135 | 0/0 | 0.12s | 0.9× |
| 多尺度 640+960+1280 | 204 | 2/2 | 0.69s | 5.3× |
| 分块 3x3 640 | 261 | 4/5 | 2.04s | 15.6× |

**热源 6 样本**：
- `synth_flammable_near_heat_01`：基线 —；TTA —；多尺度 —；分块 ov0.3 —（0.20: hot_plate 0.21）；ov0.4 —（0.20: hot_plate 0.21）
- `synth_flammable_near_heat_02`：基线 —；TTA —；多尺度 alcohol_lamp 0.53；分块 ov0.3 alcohol_lamp 0.86（0.20: alcohol_lamp 0.86）；ov0.4 alcohol_lamp 0.91（0.20: alcohol_lamp 0.91）
- `synth_flammable_near_heat_03`：基线 —；TTA —；多尺度 —；分块 ov0.3 —（0.20: —）；ov0.4 hot_plate 0.36（0.20: hot_plate 0.36）
- `synth_flammable_near_heat_04`：基线 —；TTA —；多尺度 —；分块 ov0.3 —（0.20: —）；ov0.4 —（0.20: —）
- `synth_flammable_near_heat_05`：基线 —；TTA —；多尺度 —；分块 ov0.3 alcohol_lamp 0.47（0.20: alcohol_lamp 0.47）；ov0.4 alcohol_lamp 0.36（0.20: alcohol_lamp 0.36）
- `synth_flammable_near_heat_06`：基线 —；TTA —；多尺度 —；分块 ov0.3 —（0.20: —）；ov0.4 —（0.20: —）

**分块误检（非热源样本，ov0.3/0.4）**：`web_4031319` bunsen_burner 0.63；`web_6285355` bunsen_burner 0.61；`web_37951908` bunsen_burner 0.51；`web_10187132` alcohol_lamp 0.51；`synth_food_or_drink_03` hot_plate 0.25/0.61；`synth_confuse_03` hot_plate 0.45；`web_4031524` bunsen_burner 0.39（ov0.3）；`web_8531365` alcohol_lamp 0.41；`web_8851786` bunsen_burner 0.36（ov0.4）；`synth_confuse_01` alcohol_lamp 0.36（ov0.4）；`synth_spill_or_obstruction_06` hot_plate 0.27（ov0.4）。

**器皿召回**：`synth_flammable_near_heat_03` 基线仅 `vessel 0.48`，分块 ov0.3 得 `measuring_cylinder 0.91/0.75/0.48`、`round_bottom_flask 0.83`、`timer 0.41`、`wide_mouth_bottle 0.35`；`_02` 分块得 `alcohol_lamp 0.86` + 多类瓶；`_04` 得 `round_bottom_flask 0.77`/`volumetric_flask 0.65`。

## GHS 危险标识启发式（红菱形 / 黄黑三角 / 蓝圆）

- 严格红菱形（HSV 红 + 4 顶点 + 顶点贴边中点 + fill 0.32–0.68 + 面积≥500）命中：3 张：synth_confuse_11, synth_confuse_06, synth_flammable_near_heat_06。
- 目视核对：`synth_confuse_11`（红框感叹号菱形）、`synth_confuse_06`（骷髅/腐蚀两个红框菱形）为真 GHS；`synth_flammable_near_heat_06` 的命中是电热板红色发热丝/指示灯（非 GHS，误检）。
- 宽松红菱形命中 28 张（含红盖、红架、红色菌落等大量误报）；黄黑三角命中 3 张（均非 GHS：黄色物体/皮肤/反光）；蓝圆命中 3 张。→ 黄黑三角与蓝圆启发式不可用。
- 结论：**严格红菱形 = 高精度、极低召回**（84 张仅 2 个真 GHS 可见样本，另有 1 个红色发热丝误检）；可作 `ghs_visible=True` 的正向弱证据，**不可因未检出而判“无 GHS”**（`confuse_17/08/12` 等标签样本没有红菱形；`confuse_11` 的 GHS 在侧面、标签背对）。

## OCR 结果

- 84 张中 45 张读到文本、9 张 ≥3 块；关键词命中 5 张：synth_confuse_08, synth_confuse_12, synth_confuse_06, synth_confuse_17, synth_food_or_drink_02；模糊近似命中 1 张：synth_confuse_06；食品：synth_food_or_drink_01:3块；synth_food_or_drink_02:4块；synth_food_or_drink_03:0块；synth_food_or_drink_04:0块；synth_food_or_drink_05:1块；synth_food_or_drink_06:1块。
- 关键样本：`confuse_08` 原图即 `3-1-0 / 0.1M / 10.0`；`confuse_12` 原图乱码，up2x/gray2x/sharp2x 得 `BIO BASIC 0.94–0.95`，瓶标 crop 原图即 `BIO BASIC 0.98`；`confuse_17` 原图乱码，gray2x `Distilledwater 0.93`、sharp2x `DistilledWater 0.93`、标签 crop `water 0.91`；`confuse_11` 全空（crop 仅 `!` 0.63）；`reagent_management_04` 仅 `Ehdns 0.55–0.66`，读不出 Ethanol；`confuse_06` crop sharp2x `EMOSIVE 0.73`（近似 CORROSIVE）。

## 2. 建议（按性价比排序）

| 改动 | 预期收益 | 风险/成本 | 建议 |
|---|---|---|---|
| 热源类阈值单独降到 0.20（仅 alcohol_lamp/bunsen_burner/heating_mantle/hot_plate） | 配合分块可救 `_01`（0.21）；单用基线仍几乎无新增 | 低；`web_12285817` heating_mantle 0.18 误检 | 可试，需配复核 |
| 分块 3×3（仅对高风险/疑似热源样本，非全量） | 热源 6 张救 2–3 张；器皿召回大增 | 误检高（84 张分块命中 11+ 张，8 张误检）、耗时 ×8 | **有条件推荐**：作为二次复核通道 + 热源阈值 0.20 + 上下文过滤（热源与可燃物同框/台面中下部） |
| TTA 水平翻转 | 热源 0 新增；总检出 112→192 | 耗时 ×2、误检增加 | 不推荐 |
| 多尺度 640+960+1280 | 热源仅 `_02` 0.53 + 1 误检 | 耗时 ×4 | 不推荐单独上线 |
| OCR 加 `up2x`（全量）+ 瓶体 crop `gray2x/sharp2x` | 救 `confuse_12`/`confuse_17`，`confuse_08` 原图即中 | 全量 2 变体约 3–4 分钟/84 张；crop 需 YOLO 瓶框驱动 | **推荐作为离线/异步复核**，不要阻塞主链路 |
| OCR 关键词规则（白名单正向） | `0.1M`/`Distilled water`/`BIO BASIC`/`EMOSIVE` 可作线索 | 不能反推“无标签”；易被误读干扰 | 推荐“正向加分/线索”，不单独定风险 |
| GHS 严格红菱形 → `ghs_visible` 正证据 | `confuse_11`/`confuse_06` 可命中 | 召回极低（2/84）、`heat_06` 红色发热丝误检 | 可作正向弱证据；不得反向判“无 GHS” |
| 护目镜“存在 vs 佩戴” | — | YOLO 无 person、goggles 几乎不触发；VLM 误报在侧脸/口罩/俯身/遮挡 | **YOLO 侧不做**；改 VLM prompt/头部裁剪复核（注意 `src/ppe_zoom.py` 头部复核曾使 dev 漏报 0.186→0.116 但误报 0.116→0.233，默认关闭） |
| 食品/饮料 | YOLO 90 类无 food/drink；OCR 基本无文本 | 只能靠 VLM | 维持 VLM，规则层放宽“实验区外/容器带盖”或接受漏报 |

## 3. 基线 FP/FN 对照（与视觉侧相关的部分）

- **热源**：6 个 `flammable_near_heat` 全未 confirmed（01/02/05/06 uncertain，03/04 rejected）；视觉侧根因是加热套/本生灯/电热板全部漏检或判错。
- **PPE 误报**：`web_12285817`（两人穿防护服戴护目镜/手套，confirmed 未戴护目镜）、`web_15831822`（两人戴护目镜/口罩/手套）、`web_8531365`（戴护目镜/口罩）、`web_9243751`（护目镜推额头）、`web_9574397`（显微镜特写无人却报未戴手套）——均非 YOLO 能修；`web_8851786`（真 ppe_missing，戴普通黑框眼镜）被 VLM 误判为戴护目镜（0.7）而漏报。
- **试剂/标签**：`confuse_11` 基线误报“标签无法辨认”（实际标签背对、侧面有规范 GHS）；`confuse_17` 只报“敞口未封”（VLM 读出了 Distilled water 但词表未命中）；`confuse_08` 标签状态冲突（VLM 报可读、规则判无法辨认）；`reagent_management_04` 标签冲突。
- **食品**：6 张均未 confirmed；`food_03` findings 空；`food_04/05` 反被报 ppe_missing。

## 4. 复现

```powershell
$env:PYTHONIOENCODING='utf-8'
$env:YOLO_CONFIG_DIR='D:\工科导论项目\lab-safety-agent-v0.1-1211noon\Ultralytics'
.venv\Scripts\python.exe scripts\iter_yolo_probe.py                 # 全量（约 5–8 分钟）
.venv\Scripts\python.exe scripts\iter_yolo_probe.py --limit 8 --skip-ocr   # 冒烟
.venv\Scripts\python.exe scripts\iter_yolo_probe.py --skip-blocks --skip-ocr
```

产物：`probe_yolo.json`（per-image/per-mode/per-class）、`probe_yolo.md`、`probe_ocr.json`、`probe_ocr.md`、`REPORT.md`、`ghs_debug/`（目视核对用裁剪图）。