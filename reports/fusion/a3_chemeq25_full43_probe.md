# A3 43 图 chemeq25 本地复评 + lab_items 联合 Go/No-Go（task-65，零 API 只读）

- 生成时间（UTC）：2026-12-19T06:15:00+00:00；作者：chemeq25-full43；任务：task-65。
- 范围：`reports/fusion/a3_labeling_filled.csv` 中容器/热源至少一项为数值的 **43 张** real_ehs_curated 图（与 `scripts/a3_labeled_lane_eval.py` 同选集）；容器数值 **37 图**（GT=**241**，其中 7 图≈近似估计）、热源数值 **43 图**（GT=**10**）。
- 权重：`models/chemeq25_yolo11n.pt`（26.65 MB, sha256 `9b916806871c1441…`，25 类，names 与映射运行时校验一致）。配置：`conf=0.25`、`imgsz=640`、`device=cpu`，Ultralytics 8.4.226 / torch 2.15.0+cpu，其余默认（iou=0.7, max_det=300）；**未调阈值、未训练、零 API、未触碰 blind_v1/v2、不改默认**。
- 产物：`reports/fusion/a3_chemeq25_full43_probe.json`（完整逐图 dets/bbox/conf/类/指标/口径）、`scripts/a3_chemeq25_full43_probe.py`、本文件。

## 0. 结论摘要（先看）

- **Go/No-Go（预注册判据）：NO-GO**（若零GT FP按联合总计解释：NO-GO；若按“相对 lab 新增零GT误报”解释则新增 0 张通过，但 R 两种界均 <15% 仍不达标 → 同为 NO-GO）。按预注册关闭 chemeq25 作为 A3 容器/热源直推 lane 并转真实 EHS 域微调/对象级标注；不作为默认、不进入验收。
- **chemeq25 单 lane 容器**：37 图 TP=6 / FP=2 / FN=235 → P=0.7500、R=2.5%、F1=0.0482；any-hit 5/26 (19.2%)；零容器 GT 2/11 图，2 框。
- **联合容器（乐观上界 7.5% / 保守下界 6.6%）**：乐观 TP=18/FP=0/FN=223；保守 TP=16/FP=2/FN=225；原始未去重和 TP=18/FP=4/FN=223（仅诊断）。
- **chemeq25 新增正例图**：lab 无预测而 chemeq 有容器预测的 GT 正例图 = **3** 张（ehs_001_nefu_20240914_p03_000.jpeg, ehs_016_nefu_20240914_p04_020.jpeg, ehs_041_nefu_20250429_p05_017.jpeg）；乐观/保守 TP 增益图 = 5 / 3 张。
- **chemeq25 热源**：TP=0 / FP=0 / FN=10 → P=—、R=0.0%、F1=—；any-hit 0/8 (0.0%)；命中图 无；零热源 GT 0/35 图，0 框。
- **口径与限制**：场景计数粗评（TP=min(pred,gt)），非 bbox IoU/mAP；非盲 dev；lab lane 无 bbox、无法去重，只报乐观/保守两个界，不做假去重。**不是验收**。

## 1. 类别映射（model.names 实测 25 类）

模型实际 names 与任务预注册名称有差异：**没有字面 `Spirit_Lamp`，唯一的加热类是 `alcohol_lamp`（id 18）**；也没有 `Nessler_Reagent_Bottle`→实际 `nessler_reagent_bottle`、`Round_Bottom_Flask_*`→`round_bottom_flask` / `_2_neck` / `_3_neck`、`Volumetric_Pipet?`→实际 `volumetric_pipette`。映射按实际 names 固定如下（运行时若不符会拒绝并中止）：

| cls_id | 实测类名 | 分组 | 是否计入 | 说明 |
|---:|---|---|---|---|
| 0 | `beaker` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 1 | `buchner_funnel` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 2 | `burette_stand` | 其他 | 否 | stand/holder (explicitly excluded) |
| 3 | `calorimeter` | 其他 | 否 | measuring instrument, not a container and not a heat source (see sensitivity: calorimeter_as_heat) |
| 4 | `conical_flask` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 5 | `funnel` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 6 | `glass_rod` | 其他 | 否 | tool/stirring rod, not a container |
| 7 | `measuring_cylinder` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 8 | `mechanical_balance` | 其他 | 否 | balance/instrument (explicitly excluded) |
| 9 | `nessler_reagent_bottle` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 10 | `pipette` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 11 | `mortar_pestle` | 其他 | 否 | grinding tool, not a container |
| 12 | `precision_balance` | 其他 | 否 | balance/instrument (explicitly excluded) |
| 13 | `reagent_bottle` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 14 | `round_bottom_flask` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 15 | `round_bottom_flask_2_neck` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 16 | `round_bottom_flask_3_neck` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 17 | `separatory_funnel` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 18 | `alcohol_lamp` | 热源 | 是 | 模型中唯一加热器材（酒精灯） |
| 19 | `test_tube_holder` | 其他 | 否 | rack/holder, not a container (holder exclusion analogue of funnel rack) |
| 20 | `test_tube` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 21 | `volumetric_flask` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 22 | `volumetric_pipette` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 23 | `wash_bottle` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |
| 24 | `weighing_bottle` | 容器 | 是 | 瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette |

- 容器组 17 类：`beaker`, `buchner_funnel`, `conical_flask`, `funnel`, `measuring_cylinder`, `nessler_reagent_bottle`, `pipette`, `reagent_bottle`, `round_bottom_flask`, `round_bottom_flask_2_neck`, `round_bottom_flask_3_neck`, `separatory_funnel`, `test_tube`, `volumetric_flask`, `volumetric_pipette`, `wash_bottle`, `weighing_bottle`。
- 热源组 1 类：`alcohol_lamp`。排除组 7 类：`burette_stand`, `calorimeter`, `glass_rod`, `mechanical_balance`, `mortar_pestle`, `precision_balance`, `test_tube_holder`。
- 模型没有 laptop/电脑类；`calorimeter` 是量热/测量仪器，不计容器也不计热源（另见敏感性）。

## 2. 总体场景计数（容器 37 图 GT=241；热源 43 图 GT=10）

| lane / 口径 | 图数 | GT和 | 预测和 | TP | FP | FN | P | R | F1 | any-hit（正例图） | 零GT图（含预测） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| chemeq25 容器（单 lane） | 37 | 241 | 8 | 6 | 2 | 235 | 0.7500 | 0.0249 | 0.0482 | 5/26 (19.2%) | 2/11 图，2 框 |
| lab_items 容器（重算，对照） | 37 | 241 | 14 | 12 | 2 | 229 | 0.8571 | 0.0498 | 0.0941 | 5/26 (19.2%) | 2/11 图，2 框 |
| 联合容器·乐观 `min(gt, lab+chemeq)` | 37 | 241 | 18 | 18 | 0 | 223 | 1.0000 | 0.0747 | 0.1390 | 8/26 (30.8%) | 0/11 图，0 框 |
| 联合容器·保守 `max(lab, chemeq)` | 37 | 241 | 18 | 16 | 2 | 225 | 0.8889 | 0.0664 | 0.1236 | 8/26 (30.8%) | 2/11 图，2 框 |
| 联合容器·原始和 `lab+chemeq`（未去重，仅诊断） | 37 | 241 | 22 | 18 | 4 | 223 | 0.8182 | 0.0747 | 0.1369 | 8/26 (30.8%) | 2/11 图，4 框 |
| chemeq25 热源（单 lane） | 43 | 10 | 0 | 0 | 0 | 10 | — | 0.0000 | — | 0/8 (0.0%) | 0/35 图，0 框 |
| lab_items 热源（重算，对照） | 43 | 10 | 0 | 0 | 0 | 10 | — | 0.0000 | — | 0/8 (0.0%) | 0/35 图，0 框 |
| 联合热源·乐观 | 43 | 10 | 0 | 0 | 0 | 10 | — | 0.0000 | — | 0/8 (0.0%) | 0/35 图，0 框 |
| 联合热源·保守 | 43 | 10 | 0 | 0 | 0 | 10 | — | 0.0000 | — | 0/8 (0.0%) | 0/35 图，0 框 |

- 对照校验：重算 lab_items 容器/热源指标与既有 `reports/fusion/a3_labeled_scene_eval_45.json` **完全一致**（容器 TP12/FP2/FN229、热源 TP0/FP0/FN10；热源无预测时旧 artifact 把 P/F1 名义写 0.0，本报告记 `null`（undefined），计数/recall 逐项一致）。
- P/R/F1 均 micro；当 TP+FP=0 或 TP+FN=0 时记 `—`（不写 0.0 冒充）。热源 lab lane 无 heat 框（0 预测），故联合热源 = chemeq25 热源。
- **零GT FP 两种读法**：按“含预测的零GT图数”与“零GT上的 FP 框数”同时给出。容器零GT 图 11 张（容器 GT>0 正例图 26 张）；热源零GT 图 35 张（正例 8 张）。

### 2.1 union 口径（不假去重）

- lab_items 现有 lane 的 dets 只有 `{cls, conf, group}`、**没有 bbox 坐标**；chemeq25 有 bbox，但既无对象级 GT 框也无跨 lane 框匹配，因此**不能真正去重**。
- 乐观上界 `p_opt = min(gt, lab_pred + chemeq_pred)`：假设两 lane 框完全不重叠且 chemeq 命中全为真，故 FP=0 是构造结果、不是精度证据；仅给出 R 的上界。
- 保守下界 `p_cons = max(lab_pred, chemeq_pred)`：假设两 lane 检测最大重叠（chemeq 只有超过 lab 计数才贡献新 distinct 数）；仍按 `TP=min(pred,gt)` 计分，是较可信的并集下界。
- 原始和 `lab+chemeq` 未去重，仅作诊断；真实 distinct 数未知，介于两个界之间。

## 3. 分桶（按容器 GT：0 / 1–3 / 4–10 / >10）

| lane | 桶 | 图数 | GT和 | pred和 | TP/FP/FN | P | R | F1 | any-hit | 零GT FP |
|---|---|---:|---:|---:|---|---:|---:|---:|---|---|
| chemeq25 容器 | 0 | 11 | 0 | 2 | 0/2/0 | 0.0000 | — | — | —（无正例图） | 2/11 图，2 框 |
| chemeq25 容器 | 1–3 | 10 | 26 | 1 | 1/0/25 | 1.0000 | 0.0385 | 0.0741 | 1/10 (10.0%) | —（无零GT图） |
| chemeq25 容器 | 4–10 | 9 | 56 | 1 | 1/0/55 | 1.0000 | 0.0179 | 0.0352 | 1/9 (11.1%) | —（无零GT图） |
| chemeq25 容器 | >10 | 7 | 159 | 4 | 4/0/155 | 1.0000 | 0.0252 | 0.0492 | 3/7 (42.9%) | —（无零GT图） |
| lab_items 容器 | 0 | 11 | 0 | 2 | 0/2/0 | 0.0000 | — | — | —（无正例图） | 2/11 图，2 框 |
| lab_items 容器 | 1–3 | 10 | 26 | 3 | 3/0/23 | 1.0000 | 0.1154 | 0.2069 | 2/10 (20.0%) | —（无零GT图） |
| lab_items 容器 | 4–10 | 9 | 56 | 0 | 0/0/56 | — | 0.0000 | — | 0/9 (0.0%) | —（无零GT图） |
| lab_items 容器 | >10 | 7 | 159 | 9 | 9/0/150 | 1.0000 | 0.0566 | 0.1071 | 3/7 (42.9%) | —（无零GT图） |
| 联合·乐观 | 0 | 11 | 0 | 0 | 0/0/0 | — | — | — | —（无正例图） | 0/11 图，0 框 |
| 联合·乐观 | 1–3 | 10 | 26 | 4 | 4/0/22 | 1.0000 | 0.1538 | 0.2666 | 3/10 (30.0%) | —（无零GT图） |
| 联合·乐观 | 4–10 | 9 | 56 | 1 | 1/0/55 | 1.0000 | 0.0179 | 0.0352 | 1/9 (11.1%) | —（无零GT图） |
| 联合·乐观 | >10 | 7 | 159 | 13 | 13/0/146 | 1.0000 | 0.0818 | 0.1512 | 4/7 (57.1%) | —（无零GT图） |
| 联合·保守 | 0 | 11 | 0 | 2 | 0/2/0 | 0.0000 | — | — | —（无正例图） | 2/11 图，2 框 |
| 联合·保守 | 1–3 | 10 | 26 | 4 | 4/0/22 | 1.0000 | 0.1538 | 0.2666 | 3/10 (30.0%) | —（无零GT图） |
| 联合·保守 | 4–10 | 9 | 56 | 1 | 1/0/55 | 1.0000 | 0.0179 | 0.0352 | 1/9 (11.1%) | —（无零GT图） |
| 联合·保守 | >10 | 7 | 159 | 11 | 11/0/148 | 1.0000 | 0.0692 | 0.1294 | 4/7 (57.1%) | —（无零GT图） |

## 4. 逐图结果与 chemeq25 原始检测

逐图完整检测（`cls_id/cls/conf/bbox_xyxy/group/is_container/is_heat`、43 图全部原始框，含被排除类）见 JSON `per_image_inference`；下表为逐图计数与 union 两界（容器列仅 37 张有容器数值标签；热源列 43 张）。

| # | 图 | ≈ | 容器GT | lab pred | chemeq pred | 原始和 | 乐观 pred/TP | 保守 pred/TP | 容器 dets（类:conf） | 其他/排除 dets | 热GT | chemeq 热 pred |
|---|---|---|---:|---:|---:|---:|---|---|---|---|---:|---:|
| #01 | ehs_001_nefu_20240914_p03_000.jpeg |  | 8 | 0 | 1 | 1 | 1/1 | 1/1 | test_tube:0.3424 | — | 0 | 0 |
| #02 | ehs_002_nefu_20240914_p03_003.jpeg |  | — | — | — | — | — | — | — | test_tube_holder:0.3082 | 0 | 0 |
| #03 | ehs_003_nefu_20240914_p03_004.jpeg |  | 16 | 3 | 1 | 4 | 4/4 | 3/3 | weighing_bottle:0.5534 | — | 0 | 0 |
| #05 | ehs_005_nefu_20240914_p03_007.jpeg |  | — | — | — | — | — | — | — | — | 0 | 0 |
| #06 | ehs_006_nefu_20240914_p03_009.jpeg |  | — | — | — | — | — | — | nessler_reagent_bottle:0.3041 | — | 1 | 0 |
| #07 | ehs_007_nefu_20240914_p03_010.jpeg |  | — | — | — | — | — | — | — | — | 0 | 0 |
| #08 | ehs_008_nefu_20240914_p04_012.jpeg |  | 0 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 1 | 0 |
| #09 | ehs_009_nefu_20240914_p04_013.jpeg |  | 0 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #10 | ehs_010_nefu_20240914_p04_014.jpeg |  | 3 | 0 | 0 | 0 | 0/0 | 0/0 | — | precision_balance:0.4597 | 1 | 0 |
| #11 | ehs_011_nefu_20240914_p04_015.jpeg |  | 0 | 0 | 0 | 0 | 0/0 | 0/0 | — | precision_balance:0.2999 | 0 | 0 |
| #12 | ehs_012_nefu_20240914_p04_016.jpeg |  | — | — | — | — | — | — | — | precision_balance:0.6729、burette_stand:0.3448 | 0 | 0 |
| #13 | ehs_013_nefu_20240914_p04_017.jpeg |  | — | — | — | — | — | — | — | — | 0 | 0 |
| #14 | ehs_014_nefu_20240914_p04_018.jpeg |  | 4 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #16 | ehs_016_nefu_20240914_p04_020.jpeg |  | 12 | 0 | 2 | 2 | 2/2 | 2/2 | nessler_reagent_bottle:0.434、nessler_reagent_bottle:0.2962 | glass_rod:0.3315 | 0 | 0 |
| #17 | ehs_017_nefu_20250708_p03_001.jpeg | ≈ | 10 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #18 | ehs_018_nefu_20250708_p03_002.jpeg |  | 3 | 0 | 0 | 0 | 0/0 | 0/0 | — | test_tube_holder:0.5911 | 0 | 0 |
| #19 | ehs_019_nefu_20250708_p03_004.jpeg |  | 2 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #20 | ehs_020_nefu_20250708_p04_011.jpeg |  | 0 | 1 | 1 | 2 | 0/0 | 1/0 | reagent_bottle:0.6481 | — | 0 | 0 |
| #21 | ehs_021_nefu_20250708_p04_014.jpeg |  | 0 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #22 | ehs_022_nefu_20250708_p04_015.jpeg |  | 9 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #23 | ehs_023_nefu_20250708_p04_016.jpeg | ≈ | 37 | 0 | 0 | 0 | 0/0 | 0/0 | — | burette_stand:0.3726、precision_balance:0.2773 | 0 | 0 |
| #24 | ehs_024_nefu_20250708_p04_018.jpeg |  | 12 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #25 | ehs_025_nefu_20250708_p04_022.jpeg |  | 2 | 0 | 0 | 0 | 0/0 | 0/0 | — | burette_stand:0.4098 | 0 | 0 |
| #26 | ehs_026_nefu_20250708_p04_023.jpeg | ≈ | 5 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #27 | ehs_027_nefu_20250929_p03_002.jpeg |  | 0 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #28 | ehs_028_nefu_20250929_p03_003.jpeg |  | 3 | 1 | 0 | 1 | 1/1 | 1/1 | — | — | 0 | 0 |
| #29 | ehs_029_nefu_20250929_p04_011.jpeg |  | 0 | 0 | 0 | 0 | 0/0 | 0/0 | — | burette_stand:0.2822 | 0 | 0 |
| #30 | ehs_030_nefu_20250929_p04_013.jpeg |  | 0 | 0 | 0 | 0 | 0/0 | 0/0 | — | burette_stand:0.4635 | 0 | 0 |
| #31 | ehs_031_nefu_20250929_p05_018.jpeg |  | 0 | 0 | 0 | 0 | 0/0 | 0/0 | — | precision_balance:0.4856 | 0 | 0 |
| #32 | ehs_032_nefu_20250929_p05_019.jpeg |  | 2 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #33 | ehs_033_shu_2023_06_p02_002.jpeg | ≈ | 15 | 2 | 1 | 3 | 3/3 | 2/2 | separatory_funnel:0.5287 | — | 1 | 0 |
| #34 | ehs_034_shu_2023_06_p03_003.jpeg | ≈ | 3 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 1 | 0 |
| #35 | ehs_035_shu_2023_06_p04_005.jpeg | ≈ | 55 | 4 | 0 | 4 | 4/4 | 4/4 | — | — | 1 | 0 |
| #36 | ehs_036_shu_2023_06_p04_006.jpeg |  | 7 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #37 | ehs_037_upc_mechatronic_2025_p02_008.jpeg |  | 4 | 0 | 0 | 0 | 0/0 | 0/0 | — | test_tube_holder:0.5398、test_tube_holder:0.34 | 0 | 0 |
| #38 | ehs_038_upc_mechatronic_2025_p03_014.jpeg |  | 0 | 1 | 1 | 2 | 0/0 | 1/0 | test_tube:0.3887 | — | 0 | 0 |
| #39 | ehs_039_nefu_20250429_p03_001.jpeg | ≈ | 12 | 0 | 0 | 0 | 0/0 | 0/0 | — | precision_balance:0.3951 | 1 | 0 |
| #40 | ehs_040_nefu_20250429_p04_009.jpeg |  | 4 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #41 | ehs_041_nefu_20250429_p05_017.jpeg |  | 3 | 0 | 1 | 1 | 1/1 | 1/1 | conical_flask:0.2591 | burette_stand:0.456 | 0 | 0 |
| #42 | ehs_042_nefu_20250429_p05_020.jpeg |  | 5 | 0 | 0 | 0 | 0/0 | 0/0 | — | burette_stand:0.2861 | 0 | 0 |
| #43 | ehs_043_nefu_2021_p08_011.jpeg |  | 3 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 3 | 0 |
| #44 | ehs_044_bucea_2025_p06_022.jpeg |  | 0 | 0 | 0 | 0 | 0/0 | 0/0 | — | — | 0 | 0 |
| #45 | ehs_045_upc_202510_p02_003.jpeg |  | 2 | 2 | 0 | 2 | 2/2 | 2/2 | — | — | 0 | 0 |

### 4.1 全部 25 类的原始检测分布（43 图，conf≥0.25）

| cls_id | 类名 | 组 | 计入 | 框数 | 图数 | 平均 conf | 最大 conf |
|---:|---|---|---|---:|---:|---:|---:|
| 0 | `beaker` | container | 是 | 0 | 0 | — | — |
| 1 | `buchner_funnel` | container | 是 | 0 | 0 | — | — |
| 2 | `burette_stand` | other | 否 | 7 | 7 | 0.3736 | 0.4635 |
| 3 | `calorimeter` | other | 否 | 0 | 0 | — | — |
| 4 | `conical_flask` | container | 是 | 1 | 1 | 0.2591 | 0.2591 |
| 5 | `funnel` | container | 是 | 0 | 0 | — | — |
| 6 | `glass_rod` | other | 否 | 1 | 1 | 0.3315 | 0.3315 |
| 7 | `measuring_cylinder` | container | 是 | 0 | 0 | — | — |
| 8 | `mechanical_balance` | other | 否 | 0 | 0 | — | — |
| 9 | `nessler_reagent_bottle` | container | 是 | 3 | 2 | 0.3448 | 0.4340 |
| 10 | `pipette` | container | 是 | 0 | 0 | — | — |
| 11 | `mortar_pestle` | other | 否 | 0 | 0 | — | — |
| 12 | `precision_balance` | other | 否 | 6 | 6 | 0.4318 | 0.6729 |
| 13 | `reagent_bottle` | container | 是 | 1 | 1 | 0.6481 | 0.6481 |
| 14 | `round_bottom_flask` | container | 是 | 0 | 0 | — | — |
| 15 | `round_bottom_flask_2_neck` | container | 是 | 0 | 0 | — | — |
| 16 | `round_bottom_flask_3_neck` | container | 是 | 0 | 0 | — | — |
| 17 | `separatory_funnel` | container | 是 | 1 | 1 | 0.5287 | 0.5287 |
| 18 | `alcohol_lamp` | heat | 是 | 0 | 0 | — | — |
| 19 | `test_tube_holder` | other | 否 | 4 | 3 | 0.4448 | 0.5911 |
| 20 | `test_tube` | container | 是 | 2 | 2 | 0.3655 | 0.3887 |
| 21 | `volumetric_flask` | container | 是 | 0 | 0 | — | — |
| 22 | `volumetric_pipette` | container | 是 | 0 | 0 | — | — |
| 23 | `wash_bottle` | container | 是 | 0 | 0 | — | — |
| 24 | `weighing_bottle` | container | 是 | 1 | 1 | 0.5534 | 0.5534 |

## 5. 误差分析（错误分析驱动 Go 线）

- chemeq25 在 43 图共出 **27** 框（21/43 图非零），其中容器组 **9** 框、热源组 **0** 框、排除组 **18** 框。排除组实际起火的类：`burette_stand`, `glass_rod`, `precision_balance`, `test_tube_holder`。
- 排除组明细：`burette_stand`×7、`glass_rod`×1、`precision_balance`×6、`test_tube_holder`×4——均为支架/天平/试管架/玻棒，不含容器，按预注册不计入容器。容器组 9 框分布在 43 图中 8 张（#01/#03/#06/#16/#20/#33/#38/#41）；其中 #06 的 1 框位于容器 GT=unknown 的图，不计入 37 图容器指标；37 图容器评估内预测合计 8 框（=TP 6 + FP 2）。极端上界敏感性把 25 类全部算容器，单 lane 也仅 TP17/FP6、R 7.0%，联合保守 R 11.2% / 乐观 12.0% 仍 <15% 且零GT误报增至 6/11 图 6 框——类别映射是否含天平/支架救不了 Go 线。
- 容器框 conf 区间 **0.2591–0.6481**（9 框全部 <0.65）；最高的 0.6481（`reagent_bottle`，#20）恰落在零容器 GT 图上成为 FP，#38 的 `test_tube` 0.3887 也是零GT FP。3 张新增正例图的命中框 conf **全部 <0.5**（#01 test_tube 0.3424；#16 nessler_reagent_bottle 0.434/0.2962；#41 conical_flask 0.2591），紧贴默认 conf=0.25；按任务不调阈值，仅记为脆弱性（这些“新增”不是高置信稳定检出）。
- 容器预测只出现在 8 张图：ehs_001_nefu_20240914_p03_000.jpeg, ehs_003_nefu_20240914_p03_004.jpeg, ehs_006_nefu_20240914_p03_009.jpeg, ehs_016_nefu_20240914_p04_020.jpeg, ehs_020_nefu_20250708_p04_011.jpeg, ehs_033_shu_2023_06_p02_002.jpeg, ehs_038_upc_mechatronic_2025_p03_014.jpeg, ehs_041_nefu_20250429_p05_017.jpeg；其中 GT>0 且 chemeq≥1 的正例图 5 张（ehs_001_nefu_20240914_p03_000.jpeg, ehs_003_nefu_20240914_p03_004.jpeg, ehs_016_nefu_20240914_p04_020.jpeg, ehs_033_shu_2023_06_p02_002.jpeg, ehs_041_nefu_20250429_p05_017.jpeg）。lab lane 命中过的容器正例图为 5 张（ehs_003_nefu_20240914_p03_004.jpeg, ehs_028_nefu_20250929_p03_003.jpeg, ehs_033_shu_2023_06_p02_002.jpeg, ehs_035_shu_2023_06_p04_005.jpeg, ehs_045_upc_202510_p02_003.jpeg）。
- 26 张容器正例图中，chemeq 完全零预测 **21** 张。最大 chemeq FN 图：#35 ehs_035_shu_2023_06_p04_005.jpeg（GT=55, pred=0, FN=55）；#23 ehs_023_nefu_20250708_p04_016.jpeg（GT=37, pred=0, FN=37）；#03 ehs_003_nefu_20240914_p03_004.jpeg（GT=16, pred=1, FN=15）；#33 ehs_033_shu_2023_06_p02_002.jpeg（GT=15, pred=1, FN=14）；#24 ehs_024_nefu_20250708_p04_018.jpeg（GT=12, pred=0, FN=12）；#39 ehs_039_nefu_20250429_p03_001.jpeg（GT=12, pred=0, FN=12）；#16 ehs_016_nefu_20240914_p04_020.jpeg（GT=12, pred=2, FN=10）；#17 ehs_017_nefu_20250708_p03_001.jpeg（GT=10, pred=0, FN=10）。
- **新增正例图**（lab 零容器预测、chemeq 有容器预测、GT>0）：3 张：ehs_001_nefu_20240914_p03_000.jpeg, ehs_016_nefu_20240914_p04_020.jpeg, ehs_041_nefu_20250429_p05_017.jpeg。 TP 增益（乐观）5 张、TP 增益（保守）3 张。
- **零容器 GT 误报**：chemeq 单 lane 在零GT图 2/11 图，2 框（#20 `reagent_bottle` 0.6481、#38 `test_tube` 0.3887）；这两张恰好也是 lab_items 基线原有的 2 个零GT FP 图，因此相对 lab **新增**零GT误报图 0 张（无）；联合保守在零GT图 2/11 图，2 框，即仍为 #20/#38 各 1 个。若“零GT FP≤1”按 chemeq 自身或联合总计解释均不通过；仅按“相对 lab 新增零GT误报”解释才通过——两种读法结论相同（R 均不达标，仍 NO-GO）。
- **热源**：8 张正例图（ehs_006_nefu_20240914_p03_009.jpeg, ehs_008_nefu_20240914_p04_012.jpeg, ehs_010_nefu_20240914_p04_014.jpeg, ehs_033_shu_2023_06_p02_002.jpeg, ehs_034_shu_2023_06_p03_003.jpeg, ehs_035_shu_2023_06_p04_005.jpeg, ehs_039_nefu_20250429_p03_001.jpeg, ehs_043_nefu_2021_p08_011.jpeg）中 chemeq 命中 0 张（无）；35 张零热源图误报 0/35 图，0 框（无）。10 个 GT 中仅 0 个被命中。
- **归因判断**：chemeq25 是 ChemEq25 合成域 25 类器材检测器，在真实 EHS 巡检图上共 27 框/21 图，容器组仅 9 框/8 图，26 张容器正例图有 21 张零容器预测 → 问题主要是域不匹配导致的大面积漏检（密集瓶罐、遮挡、视角/分辨率），不是把容器类映射漏了（25 类已逐类核对；预注册排除类不并入容器，即便极端并入全部 25 类的算术上界 R 也仅 7.0%/联合保守 11.2%/乐观 12.0%，且零GT误报更差）。少量框置信度偏低（容器框 0.259–0.648）且最高置信框落在零GT图上，不能支撑召回/精度主张。

## 6. 敏感性（post-hoc 诊断，不用于 Go 判据、非调参）

| 变体 | 单 lane TP/FP/FN | R | F1 | 零GT FP | 联合保守 R | 联合乐观 R |
|---|---|---:|---:|---|---:|---:|
| 容器·primary_pre_registered | 6/2/235 | 2.5% | 0.0482 | 2/11 图，2 框 | 6.6% | 7.5% |
| 容器·exclude_pipettes | 6/2/235 | 2.5% | 0.0482 | 2/11 图，2 框 | 6.6% | 7.5% |
| 容器·exclude_funnels_and_pipettes | 6/2/235 | 2.5% | 0.0482 | 2/11 图，2 框 | 6.6% | 7.5% |
| 热源·primary_alcohol_lamp_only | 0/0/10 | 0.0% | — | 0/35 图，0 框 | — | — |
| 热源·alcohol_lamp_plus_calorimeter | 0/0/10 | 0.0% | — | 0/35 图，0 框 | — | — |
| 容器·extreme_all_25_classes_as_container_diagnostic | 17/6/224 | 7.0% | 0.1287 | 6/11 图，6 框 | 11.2% | 12.0% |

- **仅精确行**（去掉 7 张≈近似图：ehs_017_nefu_20250708_p03_001.jpeg, ehs_033_shu_2023_06_p02_002.jpeg, ehs_026_nefu_20250708_p04_023.jpeg, ehs_035_shu_2023_06_p04_005.jpeg, ehs_039_nefu_20250429_p03_001.jpeg, ehs_023_nefu_20250708_p04_016.jpeg, ehs_034_shu_2023_06_p03_003.jpeg；剩 30 图，GT=104）复算：chemeq25_container TP=5/FP=2/FN=99 R=4.8% P=0.7143；lab_items_container_recomputed TP=6/FP=2/FN=98 R=5.8% P=0.7500；union_container_optimistic TP=11/FP=0/FN=93 R=10.6% P=1.0000；union_container_conservative TP=10/FP=2/FN=94 R=9.6% P=0.8333。
- 容器变体仅改极端边界（去掉 pipette 类 / 去掉 funnel 类）以验证“映射含不含移液管/漏斗”不会翻转结论；`extreme_all_25_classes_as_container_diagnostic` 是**不合法的极端上界**（把天平/支架/holder/玻棒全部当容器），只用于证明类别映射宽容度救不了 Go 线：即便这样仍 <15% R 且零GT误报更多。热源 `alcohol_lamp_plus_calorimeter` 仅看 calorimeter 是否带来额外热源命中（仍 0）。

## 7. 预注册 Go 线判定

**判据原文**：联合容器 R≥15% 且新增≥3 张正例图，零GT FP≤1；否则关闭/转域微调。

- 判定采用保守并集作联合主口径（无法去重，乐观上界不足以确认）；新增正例图按“lab 零预测 & chemeq>0 & GT>0”的 any-hit 新增计；零GT FP 主检查针对 chemeq25 新 lane（图数≤1 且 FP框数≤1），联合总计口径另报。

| 检查项 | 阈值 | 实测 | 是否通过 |
|---|---|---|---|
| 联合容器 R（保守 `max`） | ≥15% | 6.6%（TP 16/241） | ❌ |
| 联合容器 R（乐观上界 `min(gt,sum)`，仅上界） | ≥15% | 7.5%（TP 18/241） | ❌ |
| chemeq25 新增正例图（lab0 & chem>0 & GT>0） | ≥3 | 3（ehs_001_nefu_20240914_p03_000.jpeg, ehs_016_nefu_20240914_p04_020.jpeg, ehs_041_nefu_20250429_p05_017.jpeg） | ✅ |
| 新增 TP 增益图（保守） | 参考 ≥3 | 3 | ✅ |
| 新增 TP 增益图（乐观） | 参考 ≥3 | 5 | ✅ |
| chemeq25 零GT FP 图数 | ≤1 | 2/11 | ❌ |
| chemeq25 零GT FP 框数 | ≤1 | 2 | ❌ |
| 新增零GT误报图（lab0 & chem>0, GT=0） | 参考 ≤1 | 0（无） | ✅ |
| 联合保守零GT FP 图数（含 lab 基线） | ≤1（备选口径） | 2/11 | ❌ |
| 联合保守零GT FP 框数（含 lab 基线） | ≤1（备选口径） | 2 | ❌ |

- **主判据结论：NO-GO**；若把零GT FP≤1 解释为联合总计（含 lab 基线 #20/#38 的 FP）：**NO-GO**。
- **处置建议**：按预注册关闭 chemeq25 作为 A3 容器/热源直推 lane 并转真实 EHS 域微调/对象级标注；不作为默认、不进入验收。
- 注：Go 线是错误分析驱动的继续/停止门槛，不是验收标准；即使达标也只是允许进入下一阶段小规模独立验证。

## 8. 限制与边界（务必与数字一起引用）

- 仅场景计数粗评：逐图 TP=min(pred,gt)、FP=max(pred-gt,0)、FN=max(gt-pred,0)，再 micro 求和。没有对象级 GT 框，未算 bbox IoU/mAP/AP，不评估定位或重复框质量；计数可“算术相等”而不是同一对象。不是验收。
- 非盲 A3 dev 子集：用户微信单标数值（single_user_wechat / approx_user_wechat），7 行容器为≈近似估计（#17,#23,#26,#33,#34,#35,#39）；无双标/仲裁；blind_v1/blind_v2 未读未碰。不是泛化估计、不是盲测验收。
- 联合严禁假去重：lab_items lane JSON 只有 {cls,conf,group}、没有 bbox 坐标；chemeq25 有 bbox 但没有对象级 GT 或跨 lane 框匹配。乐观 p_opt=min(gt, lab+chemeq) 假设零重叠且 chemeq 命中全为真（FP=0 是构造结果）；保守 p_cons=max(lab, chemeq) 假设最大重叠。真实 distinct 数未知，仅在这两个启发式界之间；原始和只作诊断。
- 热源：仅 8 张正例图上的 10 个 GT（35 张零热源图），单一加热类 alcohol_lamp；active_heat_visible 未评测；无温度/是否在加热状态推断；零GT零误报对特异性证据很弱。
- 选集：容器 unknown 行 #02/#04/#05/#06/#07/#12/#13 不进容器指标（其中 6 行仍进热源评估）；#04/#15 无数值标签整行排除。容器 GT=241 覆盖 37 图；热源 GT=10 覆盖 43 图。
- 标签只是 dev 标；chemeq25 为 25 类合成域 ChemEq25 检测器；上表类别映射精确且运行时校验，但未审计其训练数据语义/合成到真实域差距。post-hoc 敏感性仅诊断，不用于 Go 判据、非调参。
- 零 API、只读本地推理；未调阈值、未训练、未改默认、未碰 blind、未 git commit/push。
## 9. 运行阻塞/异常记录

- 无（43/43 图推理成功；names 与预注册映射一致；lab lane 43/43 join 一致；与既有 lab eval 复算一致）。

## 10. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.venv\Scripts\python.exe -X utf8 scripts\a3_chemeq25_full43_probe.py
```

零网络/零 API；只读权重与数据；仅写上述 3 个文件；不 git commit/push。
