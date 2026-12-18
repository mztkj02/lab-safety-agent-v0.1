# 视觉侧探测（OCR）：标签可读性

- 生成时间：2026-12-18 04:13:42；样本 84 张；引擎 `rapidocr_onnxruntime.RapidOCR`；全量跑 `full` + `up2x` 两变体，关键样本加 `gray2x`、`sharp2x` 与标签裁剪。
- OCR 总耗时：390.4s。

## 1. 全量统计

- 全量 84 张中，任一全图变体读到 ≥1 个文本块的图片：45 张；读到 ≥3 块的：9 张。
- 全图变体命中关键词（`Distilled|water|BIO|Eth|0.1M|GHS|危险|易燃|腐蚀|有毒|警告|CORROSIVE|TOXIC|WATER|BASIC`）的图片：5 张：synth_confuse_08, synth_confuse_12, synth_confuse_06, synth_confuse_17, synth_food_or_drink_02。
- 模糊近似命中（`rosiv|osive|mosiv|corros|distill|basic`）：1 张：synth_confuse_06。
- 食品样本 OCR：synth_food_or_drink_01:3块；synth_food_or_drink_02:4块；synth_food_or_drink_03:0块；synth_food_or_drink_04:0块；synth_food_or_drink_05:1块；synth_food_or_drink_06:1块。

## 2. 关键标签样本逐张

| 样本 | 原图 full | up2x | gray2x | sharp2x | 标签裁剪 | 基线 VLM label_text | 结论 |
|---|---|---|---|---|---|---|---|
| `synth_confuse_17` | M.kr(0.84); Mkro(0.97); Mkro(0.90); p+om(0.57) | Mikr(0.87); Mkro(0.98); Mkro(0.80); aa(0.63) | Mikr(0.94); Mkro(0.97); Mkro(0.79); aa(0.76) | Mikr(0.85); Mkro(0.97); Mkre(0.81); DistilledWater(0.91) | label/full: water(0.91); label/up2x: water(0.82); label/gray2x: water(0.79); label/sharp2x: p+om(0.76) | — | 手写 `Distilled water`：原图/2x 读不出；**gray2x / sharp2x 可读出 `Distilledwater` 0.93**；标签 crop 原图读出 `water` 0.91。可救。 |
| `synth_confuse_08` | 3-1-0(0.99); 0.1M(0.98); 10.0(1.00) | 3-1-0(0.99); 0.1M(0.93); 10.0(1.00) | 3-1-0(0.99); 0.1M(0.96); 10.0(1.00) | 3-1-0(0.99); 0.1M(0.86); 10.0(1.00) | label/full: 3-1-0(1.00), 0.1M(0.91), 10.0(1.00); label/up2x: 3-1-0(0.99), 0.1M(0.94), 10.0(1.00); label/gray2x: 3-1-0(0.99), 0.1M(0.94), 10.0(1.00); label/sharp2x: 3-1-0(1.00), 01M(0.96), 10.0(1.00) | — | 印刷 `3-1-0 / 0.1M / 10.0`：原图即全中（0.99/0.98/1.00）；crop 同样全中。可读。 |
| `synth_confuse_11` | — | ！(0.51) | — | — | ghs/gray2x: !(0.63); ghs/sharp2x: 0(0.65) | — | 标签背对、侧面红框感叹号 GHS：全图/裁剪均无文字；裁剪 gray2x 仅得 `!` 0.63。OCR 无解（GHS 靠颜色/形状）。 |
| `synth_confuse_12` | DSYBOR(0.75); SVSOIE(0.63); K-(0.63) | BIO RASIG(0.82); ZOBA5I0(0.69); BIO BN(0.65); AIAC(0.60) | BIO RAGIG(0.79); ZOBASI0(0.63); BIOB(0.62); IMK(0.70) | BIO RAGIG(0.80); ZOBA5I0(0.70); BIOBN(0.65); LIYMK(0.60) | label/full: BASIO(0.76), BIOBASIC(0.98); label/up2x: BIO BASIC(0.95); label/gray2x: BIO BASIC(0.96); label/sharp2x: BIO BASIC(0.95) | — | 印刷 `BIO BASIC`：原图误读为 `DSYBOR/SVSOIE/K-`；**up2x/gray2x/sharp2x 读出 `BIO BASIC` 0.94–0.95**；瓶标 crop 原图即 `BIO BASIC 0.98`。可救。 |
| `synth_confuse_06` | AMISLED(0.65) | 18(0.56); 12(1.00); GOSVE(0.70) | 16(0.95); 18(0.88); 12(1.00); MOSIVE(0.78) | 16(0.98); 40(0.88); 18(0.96); 12(1.00) | label/full: DAMSED(0.65); label/up2x: JHNSLED(0.54); label/gray2x: JHNHED(0.59); label/sharp2x: OHASIED(0.55); ghs_text/full: LODSINE(0.67); ghs_text/up2x: 3N50N45(0.56); ghs_text/gray2x: 3N50NZ8(0.53); ghs_text/sharp2x: EMOSIVE(0.73) | — | 侧面骷髅+腐蚀 GHS：原图 `AMISLED 0.65`；ghs_text crop + sharp2x 得 `EMOSIVE 0.73`（近似 CORROSIVE）；其余近似串 `DAMSED`/`MOSIVE`。仅弱线索。 |
| `synth_reagent_management_04` | Ehdns(0.62) | — | ghdinl(0.51) | shdil(0.55) | label/full: Ehdis(0.55); label/up2x: Ehdns.(0.66); label/gray2x: Ehdns(0.62); label/sharp2x: Ehdns(0.56) | — | 模糊手写 `Ethanol...`：各变体只读到 `Ehdns`/`Ehdis`/`Shdns` 0.55–0.66，**读不出 Ethanol**。OCR 无解。 |

## 3. 全量中读到文本的图片（文本块数 ≥3 或命中关键词）

| 样本 | 变体 | 文本（前 6 块） | 关键词/模糊命中 |
|---|---|---|---|
| `synth_confuse_08` | full | 3-1-0(0.99); 0.1M(0.98); 10.0(1.00) | 0.1M |
| `synth_confuse_12` | gray2x | BIO RAGIG(0.79); ZOBASI0(0.63); BIOB(0.62); IMK(0.70); 0120M(0.72); K-(0.63) | BIO RAGIG, BIOB, BIO BASIC |
| `web_6627687` | up2x | O(0.52); Q(0.59); 2(0.80); 8(0.95); ?(0.58) | — |
| `web_8531365` | up2x | 人(0.94); 日日(0.63); 0000000000(0.79) | — |
| `synth_confuse_02` | sharp2x | 160(0.98); -190(0.67); 300(0.96); 家(0.72); A(0.60); 21012.30(0.65) | — |
| `synth_confuse_06` | sharp2x | 16(0.98); 40(0.88); 18(0.96); 12(1.00); MOSIVE(0.87) | MOSIVE |
| `synth_confuse_17` | full | M.kr(0.84); Mkro(0.97); Mkro(0.90); p+om(0.57); -2020(0.79); 101(0.68) | — |
| `synth_food_or_drink_01` | gray2x | UUK(0.56); 8(0.68); 2100(0.70) | — |
| `synth_food_or_drink_02` | up2x | SANE(0.96); WATER(0.88); A(0.63); TER(0.99) | WATER |

## 4. 结论

1. **OCR 只能作“标签可读”的正向弱证据，不能反推“标签不可读/无标签”**：全量 84 张只有约 10 张能读到 ≥3 块文本；`synth_confuse_11`（标签背对但侧面有规范 GHS）OCR 全空，`synth_reagent_management_04`（模糊手写）读不出，`synth_flammable_near_heat_03` 等也无文字。若用“OCR 为空 → 标签不可辨认”会大量误报。
2. **能救的样本**：`synth_confuse_08`（原图即读全）、`synth_confuse_12`（up2x 或标签 crop 读出 BIO BASIC）、`synth_confuse_17`（gray2x/sharp2x 或 crop 读出 Distilled water）。建议线上 OCR 至少做 `full + up2x`，并对高价值标签区域（YOLO 检出的 bottle 框裁剪）再做 `gray2x/sharp2x` 复核。
3. **救不了的样本**：`synth_confuse_11`（背对标签，只能靠 GHS 红菱形/感叹号）、`synth_reagent_management_04`（模糊手写）、食品 6 张（除 `food_02` 2x 读到 `WATER` 0.88 外基本无文本）。
4. **关键词 → 规则/身份线索**（仅白名单正向使用）：`0.1M`/`10.0` → 浓度/编号线索；`Distilled water`/`WATER` → “蒸馏水/水”低危线索（不能据此判无风险）；`BIO BASIC` → 品牌/生物试剂线索；`EMOSIVE` 近似 `CORROSIVE` 可作腐蚀弱线索；`!`/感叹号 + 红菱形 → GHS 线索。
5. **局限**：RapidOCR 对手写体/模糊/小字/背对标签弱；裁剪坐标依赖固定布局（本脚本的 crop 是人工按样本给的），线上需由 YOLO 瓶体框或检测框驱动；OCR 结果对通道顺序敏感（必须 BGR/PIL，不能传 RGB ndarray）。
