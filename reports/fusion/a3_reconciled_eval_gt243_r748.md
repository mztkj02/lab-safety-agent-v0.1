# A3 容器场景计数重算（r748；当前 GT243 = GT245 仅 #36 7→5；post-hoc dev 粗评，非验收）

- 生成时间（UTC）：2026-12-19T13:41:01+00:00；round：`r748`；schema：`a3-reconciled-eval-gt243-r748-v1`。
- **零 API、零模型推理、无新预测**：只读既有逐图框/预测与 GT 记录，按 GT243 重算；仅写本报告两个输出文件，未改旧数据/default/blind。
- **范围**：37 张 A3 数值 GT 图（26 正图 / 11 零 GT 图）；容器 GT = **GT243**。
- **口径（必须同读）**：场景计数粗评、post-hoc dev、非盲、**无 bbox GT / 无 IoU / 无 mAP / 非验收**；TP=min(gt,pred) 是计数级上限，不代表框对得上。**旧 GT245/GT241/GT240 数字对当前口径已作废（仅历史追溯）。**

## 0. 必读结论（TL;DR，GT243）

- **当前容器 GT = 243** = GT245 − 2（唯一变化 **#36 7→5**；missing 6→4；Kimi K3.1 Pro 置信 .96 见 5 只大塑料壶）。#25=7、其余 35 张数值图不变；CSV 37 行合计 243。
- **GT245 → GT243 的机理**：所有方法在 #36 的预测数都是 0 或 1（V2=1、fused=1、其余=0）→ **所有方法 TP Δ0 / FP Δ0 / FN −2**；P 不变，Recall/F1 仅因 GT 分母减小而小幅上升（不是模型变好）。anyhit 与零 GT FP 全部不变；#36 仍在 4–10 桶（桶 GT 67→65，无图换桶）。
- **必列关键方法（GT243；Δ vs GT245）**

| 方法 | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶 1-3 / 4-10 / >10 | ΔTP/ΔFP/ΔFN | ΔR(pp) | ΔF1(pp) |
|---|---:|---:|---:|---:|---|---|---|---:|---:|---:|
| COCO-s @640（单模型单尺度） | 118/1/125 | 0.9916 | 48.56% | 0.6519 | 19/26 | 0/0 | 0.4737 / 0.3385 / 0.5472 | +0/+0/-2 | +0.40 | +0.36 |
| COCO-s @960（单模型单尺度） | 137/2/106 | 0.9856 | 56.38% | 0.7173 | 18/26 | 0/0 | 0.4737 / 0.3077 / 0.6792 | +0/+0/-2 | +0.46 | +0.37 |
| COCO-s @1280（单模型单尺度） | 125/3/118 | 0.9766 | 51.44% | 0.6739 | 16/26 | 0/0 | 0.2632 / 0.2462 / 0.6541 | +0/+0/-2 | +0.42 | +0.36 |
| V2 bbox proposals（n_after_nms） | 158/12/85 | 0.9294 | 65.02% | 0.7651 | 23/26 | 0/0 | 0.6316 / 0.6154 / 0.6667 | +0/+0/-2 | +0.53 | +0.37 |
| tiled full† 重复项 | 118/1/125 | 0.9916 | 48.56% | 0.6519 | 19/26 | 0/0 | 0.4737 / 0.3385 / 0.5472 | +0/+0/-2 | +0.40 | +0.36 |
| tiled tiles2x2 | 149/26/94 | 0.8514 | 61.32% | 0.7129 | 20/26 | 0/0 | 0.4737 / 0.4154 / 0.7107 | +0/+0/-2 | +0.50 | +0.34 |
| tiled tiles3x3 | 161/33/82 | 0.8299 | 66.26% | 0.7368 | 21/26 | 1/1 | 0.3158 / 0.3846 / 0.8176 | +0/+0/-2 | +0.54 | +0.34 |
| tiled union full+tiles2x2 | 163/30/80 | 0.8446 | 67.08% | 0.7477 | 21/26 | 0/0 | 0.5263 / 0.5385 / 0.7421 | +0/+0/-2 | +0.55 | +0.34 |
| tiled union full+tiles3x3 | 188/38/55 | 0.8319 | 77.37% | 0.8017 | 21/26 | 1/1 | 0.5263 / 0.5538 / 0.8931 | +0/+0/-2 | +0.63 | +0.34 |
| tiled union tiles2x2+tiles3x3 | 191/85/52 | 0.6920 | 78.60% | 0.7360 | 23/26 | 1/1 | 0.5263 / 0.6000 / 0.8931 | +0/+0/-2 | +0.64 | +0.28 |
| ms union 640+960+1280 | 156/5/87 | 0.9689 | 64.20% | 0.7723 | 19/26 | 0/0 | 0.4737 / 0.4000 / 0.7610 | +0/+0/-2 | +0.52 | +0.38 |
| yolo11n COCO proxy（bottle/cup/wine glass） | 87/0/156 | 1.0000 | 35.80% | 0.5273 | 17/26 | 0/0 | 0.2105 / 0.3385 / 0.3836 | +0/+0/-2 | +0.29 | +0.32 |
| lab_items_yolo（container 组） | 12/2/231 | 0.8571 | 4.94% | 0.0934 | 5/26 | 2/2 | 0.0526 / 0.0308 / 0.0566 | +0/+0/-2 | +0.04 | +0.07 |
| fused V2+tiles3x3（extra 候选池，非核心） | 194/27/49 | 0.8778 | 79.84% | 0.8362 | 23/26 | 0/0 | 0.6316 / 0.6923 / 0.8616 | +0/+0/-2 | +0.65 | +0.36 |

- **最高 F1（required-key 核心）**：`tiled union full+tiles3x3` — TP/FP/FN **188/38/55**，P **0.8319**，R **77.37%**，F1 **0.8017**（GT245 时 0.7983；+0.34pp）。
- **最高 F1（全部唯一方法，含 fused extra）**：`fused V2+tiles3x3` — TP/FP/FN **194/27/49**，P **0.8778**，R **79.84%**，F1 **0.8362**；**extra 候选池，非核心/非验收/非默认**。
- **最高 Recall（核心）**：`tiled union tiles2x2+tiles3x3` — R **78.60%**，P 0.6920，F1 0.7360；TP/FP/FN 191/85/52。
- **最高 P（核心独立）**：`yolo11n COCO proxy（bottle/cup/wine glass）`（COCO nano）— P **100.00%**，R 35.80%，F1 0.5273；零GT 0/0。
- **零 GT FP=0 中最高的核心 F1**：`ms.640+960+1280` — P 0.9689 / R 64.20% / F1 **0.7723**，TP/FP/FN 156/5/87；零GT 0/0。零GT FP=0 中最高 R：`tiled.union.full+tiles2x2` — R **67.08%** / F1 0.7477。
- **V2 / full+2x2 / COCO-s@640 速览**：V2 158/12/85，P 0.9294，R 65.02%，F1 0.7651（ΔF1 +0.37pp）；full+2x2 163/30/80，P 0.8446，R 67.08%，F1 0.7477（+0.34pp）；COCO-s@640 118/1/125，P 0.9916，R 48.56%，F1 0.6519（+0.36pp）。
- **容器-only 门槛通过集合 GT245→GT243 不变**：`v2.bbox_proposals`, `tiled.union.full+tiles2x2`, `tiled.union.full+tiles3x3`, `tiled.union.tiles2x2+tiles3x3`（核心）；fused extra 也通过。**heat/validity 未评估 → 非验收。**

## 1. GT243 对账与校验（GT241 → GT240 → GT245 → **GT243**）

| 版本 | 合计 | Δ 到 GT243 | 说明 |
|---|---:|---:|---|
| GT241（历史） | 241 | +2 | bbox 确认前旧标签 |
| GT240（历史） | 240 | +3 | r741 first8 澄清（7 行改动） |
| GT245（上一版，作废） | 245 | -2 | r743：#25 2→7 +5；#36 人工漏6=GT7 |
| **GT243（当前）** | **243** | 0 | #36 Kimi .96 7→5；#25=7；其余不变 |

### 1.1 GT245 → GT243 唯一改动行

| contact | 图像 | GT245 | GT243 | Δ | 桶 旧→新 | 依据 | 状态 / 置信 | missing | CSV |
|---|---|---:|---:|---:|---|---|---|---:|---:|
| #36 | `ehs_036_shu_2023_06_p04_006.jpeg` | 7 | 5 | -2 | 4-10→4-10 | Kimi .96 见 5 只大塑料壶；GT 7→5、missing 6→4 | ai_reviewed_gt_updated_kimi / 0.96 | 4 | 5 |

- 其余 36 张数值图 GT243 = GT245；#25=7（1-7 全确认、missing0）。CSV 当前 #36=5、#25=7；37 数值行合计 **243** = 26 正图 + 11 零 GT 图；桶合计 0=0 / 1-3=19 / 4-10=65 / >10=159。
- 与 GT245 对比：4–10 桶 GT 67→65，桶内图数仍 11；其余桶 GT/图数不变。**没有图改变桶归属**。
- 历史（不代表当前）：GT240→GT245 仅 #25 2→7（+5，1-3→4-10）；GT241→GT240 为 #14,#18,#19,#28,#41,#42,#45 七行（first8）。详见 JSON `gt_reconciliation` / `gt_rows`。

## 2. 口径定义

- **场景计数指标**：逐图 `tp=min(gt,pred)`、`fp=max(0,pred-gt)`、`fn=max(0,gt-pred)`；micro 汇总 37 图。`P=Σtp/Σpred`，`R=Σtp/Σgt(=243)`，`F1=2TP/(2TP+FP+FN)`。
- **anyhit**：gt>0 且 pred>0 的正图数（共 26 正图）；**零 GT FP**：gt=0 且 pred>0 的图数（共 11 零 GT 图）/ 这些图上的预测框总数。
- **桶**：按当前 GT 数 `0 | 1-3 | 4-10 | >10`；桶 recall = 桶内 Σtp / Σgt。
- **Δ 约定**：`new − old`（GT243 − 基线）；`*_pp` = 原始未四舍五入比率的百分点差；F1 点差（0.01 = 1pp）。
- **TP=min 是计数级上限**，不对应框匹配；**无 bbox GT、无 IoU/mAP、非验收、非盲测**；所有数字仅 post-hoc dev 场景计数粗评。
- `tiled.full` 与 `COCO-s@640` 逐图预测相同（重复项，仅校验用，不另计独立方法）；`fused V2+tiles3x3` 是 **extra 候选池**，不计入 required-key 核心排名。

## 3. 全量方法表（GT243 与 Δ vs GT245 / GT240 / GT241）

| 方法 id | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶 4-10 R | ΔF1 vs GT245(pp) | ΔF1 vs GT240(pp) | ΔF1 vs GT241(pp) | ΔTP/FP/FN vs GT245 | 备注 |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|---|
| `lanes.lab_items_yolo_container` | 12/2/231 | 0.8571 | 4.94% | 0.0934 | 5/26 | 2/2 | 0.0308 | +0.07 | -0.11 | -0.07 | +0/+0/-2 | required key |
| `lanes.yolo11n_coco_proxy_container` | 87/0/156 | 1.0000 | 35.80% | 0.5273 | 17/26 | 0/0 | 0.3385 | +0.32 | -0.48 | +0.29 | +0/+0/-2 | required key |
| `coco_s.imgsz.640` | 118/1/125 | 0.9916 | 48.56% | 0.6519 | 19/26 | 0/0 | 0.3385 | +0.36 | -0.54 | +0.75 | +0/+0/-2 | required key |
| `coco_s.imgsz.960` | 137/2/106 | 0.9856 | 56.38% | 0.7173 | 18/26 | 0/0 | 0.3077 | +0.37 | -0.57 | +0.68 | +0/+0/-2 | required key |
| `coco_s.imgsz.1280` | 125/3/118 | 0.9766 | 51.44% | 0.6739 | 16/26 | 0/0 | 0.2462 | +0.36 | +0.54 | +0.72 | +0/+0/-2 | required key |
| `v2.bbox_proposals` | 158/12/85 | 0.9294 | 65.02% | 0.7651 | 23/26 | 0/0 | 0.6154 | +0.37 | +1.88 | +3.03 | +0/+0/-2 | required key |
| `tiled.full` | 118/1/125 | 0.9916 | 48.56% | 0.6519 | 19/26 | 0/0 | 0.3385 | +0.36 | -0.54 | +0.75 | +0/+0/-2 | 重复项（=coco_s.imgsz.640） |
| `tiled.tiles2x2` | 149/26/94 | 0.8514 | 61.32% | 0.7129 | 20/26 | 0/0 | 0.4154 | +0.34 | -0.03 | +0.14 | +0/+0/-2 | aux |
| `tiled.tiles3x3` | 161/33/82 | 0.8299 | 66.26% | 0.7368 | 21/26 | 1/1 | 0.3846 | +0.34 | -0.05 | -0.34 | +0/+0/-2 | aux |
| `tiled.union.full+tiles2x2` | 163/30/80 | 0.8446 | 67.08% | 0.7477 | 21/26 | 0/0 | 0.5385 | +0.34 | +0.41 | +0.58 | +0/+0/-2 | required key |
| `tiled.union.full+tiles3x3` | 188/38/55 | 0.8319 | 77.37% | 0.8017 | 21/26 | 1/1 | 0.5538 | +0.34 | +0.34 | +0.94 | +0/+0/-2 | required key |
| `tiled.union.tiles2x2+tiles3x3` | 191/85/52 | 0.6920 | 78.60% | 0.7360 | 23/26 | 1/1 | 0.6000 | +0.28 | +0.35 | +0.49 | +0/+0/-2 | required key |
| `ms.640+960` | 146/2/97 | 0.9865 | 60.08% | 0.7468 | 19/26 | 0/0 | 0.3846 | +0.38 | -0.06 | +1.16 | +0/+0/-2 | aux |
| `ms.640+1280` | 146/3/97 | 0.9799 | 60.08% | 0.7449 | 19/26 | 0/0 | 0.4000 | +0.38 | +0.45 | +1.67 | +0/+0/-2 | aux |
| `ms.960+1280` | 150/5/93 | 0.9677 | 61.73% | 0.7538 | 18/26 | 0/0 | 0.3385 | +0.38 | +0.44 | +1.64 | +0/+0/-2 | aux |
| `ms.640+960+1280` | 156/5/87 | 0.9689 | 64.20% | 0.7723 | 19/26 | 0/0 | 0.4000 | +0.38 | +0.42 | +1.61 | +0/+0/-2 | required key |
| `probe.fused_r744_v2+tiles3x3` | 194/27/49 | 0.8778 | 79.84% | 0.8362 | 23/26 | 0/0 | 0.6923 | +0.36 | +1.63 | +2.24 | +0/+0/-2 | extra 候选池，非核心 |

- 所有 17 条方法记录（含重复/extra）在 GT245→GT243 都是 **TP Δ0 / FP Δ0 / FN −2**，F1 全部上升、无下降/持平。
- 与 GT240/GT241 的 F1 差是跨两轮 GT 改动的净差（含 #25 +5 与 #36 两次变化），仅作历史追溯，不与 GT245 混用。

## 4. #36 的逐方法效应与桶 / 门槛

| 方法 id | #36 pred | 旧GT7 时 TP/FP/FN | 新GT5 时 TP/FP/FN | ΔTP/FP/FN |
|---|---:|---|---|---|
| `lanes.lab_items_yolo_container` | 0 | 0/0/7 | 0/0/5 | +0/+0/-2 |
| `lanes.yolo11n_coco_proxy_container` | 0 | 0/0/7 | 0/0/5 | +0/+0/-2 |
| `coco_s.imgsz.640` | 0 | 0/0/7 | 0/0/5 | +0/+0/-2 |
| `v2.bbox_proposals` | 1 | 1/0/6 | 1/0/4 | +0/+0/-2 |
| `tiled.union.full+tiles2x2` | 0 | 0/0/7 | 0/0/5 | +0/+0/-2 |
| `tiled.union.full+tiles3x3` | 0 | 0/0/7 | 0/0/5 | +0/+0/-2 |
| `tiled.union.tiles2x2+tiles3x3` | 0 | 0/0/7 | 0/0/5 | +0/+0/-2 |
| `ms.640+960+1280` | 0 | 0/0/7 | 0/0/5 | +0/+0/-2 |
| `probe.fused_r744_v2+tiles3x3` | 1 | 1/0/6 | 1/0/4 | +0/+0/-2 |

- 全部方法在 #36 的 pred ∈ {0,1}：V2=1、fused=1，其余=0。GT 7→5 不改变 TP/FP（pred 均 ≤5），只让每个方法的 FN 减少 2；这是 GT 分母效应，不是检测改善。
- 因 #36 仍为正图且仍在 4–10 桶：anyhit、零 GT FP、1–3 桶、>10 桶都不变；仅 4–10 桶 GT 67→65，桶 recall 略升。
- **容器-only 门槛**（R≥60% 且 4–10 桶 R≥50% 且 零GT FP 框≤1，heat/validity 未评估）：
  - GT245 通过：`v2.bbox_proposals`, `tiled.union.full+tiles2x2`, `tiled.union.full+tiles3x3`, `tiled.union.tiles2x2+tiles3x3`, `probe.fused_r744_v2+tiles3x3`
  - GT243 通过：`v2.bbox_proposals`, `tiled.union.full+tiles2x2`, `tiled.union.full+tiles3x3`, `tiled.union.tiles2x2+tiles3x3`, `probe.fused_r744_v2+tiles3x3`
  - 通过集合是否不变：**True**（核心 required-key：`v2.bbox_proposals`, `tiled.union.full+tiles2x2`, `tiled.union.full+tiles3x3`, `tiled.union.tiles2x2+tiles3x3`；fused extra 也通过，但非核心/非验收）。

## 5. 额外 fused 候选池（仅参考，非核心/非验收）

- `probe.fused_r744_v2+tiles3x3`：GT243 **TP/FP/FN 194/27/49**，P 0.8778，R 79.84%，F1 **0.8362**；anyhit 23/26，零GT 0/0；桶 4–10 recall 见 JSON。GT245 时 194/27/51（F1 0.8326），ΔFN −2、ΔF1 +0.36pp。
- 该池来自 r744 `V2 + tiles3x3` 保存框，GT245 自有 summary 精确匹配（TP194/FP27/FN51/pred221）；**post-hoc 候选池，非默认/非验收/非盲测**，不计入 required-key 核心排名。

## 6. 历史说明（不得当当前值）

- **GT241**：bbox 确认前旧值 241，作废。**GT240**：r741 first8 澄清后 240，作废。**GT245**：r743（#25 2→7 +5；#36 人工漏6=7）245，现被 GT243 取代（#36 Kimi .96 7→5）。
- 旧报告（`a3_reconciled_eval_gt245_r743.*`, `a3_reconciled_eval_r741.*`, `a3_labeled_scene_eval_45.*` 及各探针旧聚合）中的 GT245/GT241/GT240 数字对当前口径仅历史/诊断；不得与 GT243 混用。

## 7. 复现校验 / 局限

- GT243 sum = 243 = 243; 37 numeric rows; 26 positive / 11 zero-GT; CSV numeric sum = 243.
- GT245 -> GT243 differs only at #36: 7 -> 5 (delta -2); other 36 numeric images identical.
- GT243 = GT240 + 3 = 241 + 2; GT240 = GT241 - 1; GT245 = GT240 + 5; GT243 = GT245 - 2.
- GT241 -> GT240 changed rows: #14,#18,#19,#28,#41,#42,#45 (7 rows; #34 stays 3); GT240 -> GT245 changed rows: #25 only; GT245 -> GT243 changed rows: #36 only.
- Positive-image set and zero-GT image set identical across GT241/GT240/GT245/GT243 -> anyhit and zero-GT FP unchanged for every method.
- CSV current values equal GT243 for all 37 numeric rows; old GT245 report embedded CSV snapshot differs only at #36 (old 7 -> current 5).
- #36 pred counts: coco_s 640/960/1280 = 0; V2 = 1; tiled full/2x2/3x3 = 0; tiled unions = 0; ms 640+960+1280 = 0; COCO nano = 0; lab_items = 0; fused extra = 1.
- For every method: GT245 -> GT243 TP delta 0, FP delta 0, FN delta -2; recall and F1 increase only because GT denominator drops 2 at #36; no new TP/FP.
- #36 GT 7->5 stays in 4-10 bucket: no image moves bucket; 4-10 bucket GT 67->65; 1-3 (19) and >10 (159) unchanged; zero 0 unchanged.
- Required-key method GT245 previous metrics match a3_reconciled_eval_gt245_r743.json methods[].new exactly (TP/FP/FN/pred/rates/anyhit/zeroGT/buckets); GT241/GT240 historical metrics also match.
- Fused extra pool under GT245 matches a3_bbox_proposals_fused_r744.json summary (TP194/FP27/FN51/pred221; P0.8778/R0.7918/F1.8326); under GT243 it is TP194/FP27/FN49/pred221.
- Bucket sums: GT243 0=0, 1-3=19, 4-10=65, >10=159 -> total 243.
- No new inference/API: only saved per-image boxes/pred counts loaded; union counts rebuilt with greedy cross-class NMS IoU0.5 from saved boxes.

- Post-hoc dev scene-count coarse evaluation only: TP=min(gt,pred) is a count-level ceiling; no bbox GT, no IoU/mAP object-level validation, NOT acceptance, NOT blind/test evidence.
- GT243 #36 5/missing4 was updated by user-delegated Kimi K3.1 Pro vision review (confidence 0.96), not human gold; it is the current A3 container count per team decision.
- Only #36 changed (7->5); all other 36 numeric images unchanged; positive/zero-GT sets unchanged.
- Every method's pred at #36 is 0 or 1 (V2=1, fused=1, all others 0), so GT 7->5 leaves TP/FP unchanged and only shrinks FN by 2; F1/recall gains are denominator effects, not model improvements.
- No image changes GT bucket (#36 stays in 4-10); 4-10 bucket GT 67->65, its recall rises slightly; 1-3 and >10 buckets unchanged.
- Fused V2+tiles3x3 pool is an extra post-hoc candidate pool (best F1 overall 0.8362) — not required core, not default, not acceptance; kept labeled extra.
- Old GT245/GT241/GT240 figures and r741/r743/scene-eval reports are historical only and superseded for current reporting.
- Duplicate method tiled.full (=COCO-s@640) and single-scale duplicates not counted as independent methods in rankings.
- No heat/validity gates evaluated; container-only checks are not acceptance.
- No new predictions; ms/tiled unions reconstructed from saved boxes via greedy NMS IoU0.5; failures/uncertainty are inherited from saved boxes.
- A3 scene-count GT243 covers 37 numeric-GT images; object GT v2 (17 images, GT85) is separate and does not alter GT243.

## 8. 输入与复现

| 文件 | sha256（前 16） | 用途 |
|---|---|---|
| `reports/fusion/a3_labeling_filled.csv` | `153fad4477722cc1` | current GT243 source: 37 numeric rows sum 243 (#36=5, #25=7) |
| `reports/fusion/a3_bbox_human_confirmations.json` | `e3219eec30eb1337` | GT243 provenance: #36 Kimi .96 7->5/missing4; #25=7; sheet04/#36 history |
| `reports/fusion/a3_labeled_lanes_43.json` | `a114df36d828e73b` | COCO nano proxy / lab_items_yolo container per-image counts |
| `reports/fusion/a3_coco_s_imgsz_probe.json` | `6e49197fa0f7aa03` | COCO-s saved per-image boxes @640/960/1280 |
| `reports/fusion/a3_bbox_proposals_v2.json` | `ff158080934610cd` | V2 proposals per-image counts (n_after_nms) |
| `reports/fusion/a3_coco_s_tiled_probe.json` | `09d19d80288f4544` | saved full / tiles2x2 / tiles3x3 per-image boxes for unions |
| `reports/fusion/a3_bbox_proposals_fused_r744.json` | `33c4bf0bce9142d5` | extra fused V2+tiles3x3 candidate pool per-image boxes (not required core) |
| `reports/fusion/a3_reconciled_eval_gt245_r743.json` | `917ae70e6ffa545c` | previous GT245 metrics + GT241/GT240/GT245 maps; cross-check & history only |

- 复现：`python scripts/a3_reconciled_eval_gt243_r748.py`（本机 Python 标准库；零 API；秒级）；上游适配 `scripts/a3_reconciled_eval_gt245_r743.py`。
- 输出：`reports/fusion/a3_reconciled_eval_gt243_r748.json`、`reports/fusion/a3_reconciled_eval_gt243_r748.md`；保护标志：{"cloud_api_called": false, "model_inference_called": false, "existing_inputs_modified": false, "blind_v1_v2_touched": false, "default_changed": false, "git_commit_or_push": false, "only_outputs": ["reports/fusion/a3_reconciled_eval_gt243_r748.json", "reports/fusion/a3_reconciled_eval_gt243_r748.md"]}
