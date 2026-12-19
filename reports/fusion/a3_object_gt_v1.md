# A3 对象级人工 GT v1（r743；12 图人工确认：40 提案框 → 36 确认 / 4 拒绝 / 0 unclear；missing 15；#36 终局漏6已解决）

- 生成时间（UTC）：2026-12-19T10:45:39+00:00；round：`r743`；schema：`a3-object-gt-v1-r743`。
- **零 API、零推理、零训练、零数据修改**：只读取既有确认记录 / V2 提案框 / 旧 GT lane / CSV，产出对象级人工 GT v1 与计数。
- **范围**：12 张人工审阅图 = first8（`#14,#19,#28,#42,#18,#34,#41,#45`）+ sheet04（`#25,#37,#36,#22`）；选定的 post-hoc dev 小样本，非随机、非盲、非验收。
- **对象单位**：V2 提案框的容器身份（是/不是容器）+ 人工报告的漏计容器数（无框）。**不是 bbox IoU/mAP**；未做框紧致度标注。

## 0. 关键数字（TL;DR）

- **提案框**：**40** 个（first8 26 + sheet04 14）→ **确认 36** / **拒绝 4** / **unclear 0** / unspecified 0。
- **对象提案精确率（precision）**：**36/40 = 0.9000（90.00%）**；拒绝率 4/40 = 10.00%；unclear 0。（#36 box1 已确认；剔除 #36 则 35/39=89.74%。）
- **人工漏报（missing_reported）**：**15**（#41 1、#37 4、#36 6、#22 4；其余 0）。confirmed + missing = **51**。
- **旧 GT（GT241 旧值）**：12 图合计 **47**；**最终新 GT（GT245 终局，CSV 一致）**：**51**（Δ=+4）。
- **confirmed recall（终局唯一口径）**：**36/51 = 0.7059（70.59%）**；51 个 GT 单位 = 确认 36 + missing 15，全部解释、未解释差 0；15 个无框 missing 计为 FN（计数级，不是 bbox IoU）。
- **#36 已终局（非 pending）**：用户最终确认「**漏6个**」→ confirmed1 + missing_reported6 = GT7（与旧 GT7 一致）；CSV 仍为 7，A3 GT245 不变；missing 9→15。此前「漏0」隐含 GT=1 的反事实（GT239）已被排除、不采用。

## 1. 口径定义（必须与数字一起读）

- **precision** = 确认框数 / 提案框总数 = 36/40 = 90.00%；分母为 V2 的 40 个提案框。
- **recall** = 确认框数 / 新 GT 合计 = 36/51 = 70.59%。分子是确认提案框，分母是人工容器计数 GT（含 missing）；15 个 missing 无框→计为 FN（计数级）。
- **已解释 GT 单位** = 确认框 36 + 人工漏报 15 = 51 = GT 合计；覆盖率 51/51=100%，未解释差 0。
- **missing_reported** 为无框计数：只进入 GT 分母，不能与任何预测框匹配；#41=1、#37=4、#36=6、#22=4（合计 15）。
- **confirmed** 表示用户认可该 V2 提案框为容器实例（框身份），不是独立 bbox 紧致度/IoU 标注；**不产出 bbox IoU/mAP**。
- **#36 box1** 已确认（storage bottle，`yw_l`）；#36 终局 confirmed1+missing6=GT7；precision 分子含它，recall 分母含 GT7。

## 2. 逐图汇总

| contact | 图像 | 旧GT | 新GT | 提案 | 确认 ids | 拒绝 ids | missing | precision | recall | 状态 |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|
| #14 | `ehs_014_nefu_20240914_p04_018.jpeg` | 4 | 3 | 4 | 1,2,4 | 3 | 0 | 0.7500 | 1.0000 | resolved_gt_updated |
| #19 | `ehs_019_nefu_20250708_p03_004.jpeg` | 2 | 1 | 2 | 2 | 1 | 0 | 0.5000 | 1.0000 | resolved_gt_updated |
| #28 | `ehs_028_nefu_20250929_p03_003.jpeg` | 3 | 2 | 2 | 1,2 | — | 0 | 1.0000 | 1.0000 | resolved_gt_updated |
| #42 | `ehs_042_nefu_20250429_p05_020.jpeg` | 5 | 4 | 4 | 1,2,3,4 | — | 0 | 1.0000 | 1.0000 | resolved_gt_updated |
| #18 | `ehs_018_nefu_20250708_p03_002.jpeg` | 3 | 2 | 2 | 1,2 | — | 0 | 1.0000 | 1.0000 | resolved_gt_updated |
| #34 | `ehs_034_shu_2023_06_p03_003.jpeg` | 3 | 3 | 3 | 1,2,3 | — | 0 | 1.0000 | 1.0000 | resolved_matches_gt |
| #41 | `ehs_041_nefu_20250429_p05_017.jpeg` | 3 | 4 | 4 | 1,2,4 | 3 | 1 | 0.7500 | 0.7500 | resolved_gt_updated_with_missing1 |
| #45 | `ehs_045_upc_202510_p02_003.jpeg` | 2 | 5 | 5 | 1,2,3,4,5 | — | 0 | 1.0000 | 1.0000 | resolved_gt_updated |
| #25 | `ehs_025_nefu_20250708_p04_022.jpeg` | 2 | 7 | 7 | 1,2,3,4,5,6,7 | — | 0 | 1.0000 | 1.0000 | resolved_gt_updated |
| #37 | `ehs_037_upc_mechatronic_2025_p02_008.jpeg` | 4 | 4 | 1 | — | 1 | 4 | 0.0000 | 0.0000 | resolved_matches_gt |
| #36 | `ehs_036_shu_2023_06_p04_006.jpeg` | 7 | 7 | 1 | 1 | — | 6 | 1.0000 | 0.1429 | resolved_with_missing6 |
| #22 | `ehs_022_nefu_20250708_p04_015.jpeg` | 9 | 9 | 5 | 1,2,3,4,5 | — | 4 | 1.0000 | 0.5556 | resolved_matches_gt |

- 合计：提案 **40**，确认 **36**，拒绝 **4**，unclear **0**，missing **15**；
- 旧 GT **47** → 最终新 GT **51**（Δ+4）；confirmed 36 + missing 15 = 51，未解释差 0。

### 2.1 按批次

| 批次 | 图 | 提案 | 确认 | 拒绝 | unclear | missing | 旧GT | 新GT | precision | recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| first8（8图） | 8 | 26 | 23 | 3 | 0 | 1 | 25 | 24 | 0.8846 | 0.9583 |
| sheet04（4图） | 4 | 14 | 13 | 1 | 0 | 14 | 22 | 27 | 0.9286 | 0.4815 |

- first8：确认 23/26（88.46%），missing 1（#41），GT 25→24，recall 23/24=95.83%。
- sheet04：确认 13/14（92.86%），missing 14（#37 4、#36 6、#22 4），GT 22→27，recall 13/27=48.15%；confirmed 13 + missing 14 = 27，未解释差 0。

## 3. 确认框明细（box id / xyxy / class / source；来自 `a3_bbox_proposals_v2.json`）

| contact | box_id | class | sources | conf | xyxy (x1,y1,x2,y2) | 用户物体类型 |
|---|---:|---|---|---:|---|---|
| #14 | 1 | bottle | coco_l | 0.6637 | [117.2, 97.3, 148.9, 178.7] | 保温杯 |
| #14 | 2 | storage bottle | yw_l | 0.6631 | [363.6, 160.0, 421.0, 263.1] | 保温杯 |
| #14 | 4 | bottle | coco_l | 0.3446 | [156.7, 130.4, 212.9, 224.0] | 保温杯 |
| #19 | 2 | bottle | yw_l | 0.2789 | [3.2, 0.0, 59.8, 53.8] | 塑料罐（容器） |
| #28 | 1 | bottle | coco_l | 0.7106 | [21.8, 0.0, 44.6, 37.5] | 罐子 |
| #28 | 2 | bottle | coco_l | 0.6696 | [42.9, 0.0, 65.7, 35.5] | 罐子 |
| #42 | 1 | cup | coco_l | 0.5582 | [236.2, 130.7, 271.6, 231.6] | — |
| #42 | 2 | cup | coco_m | 0.5145 | [202.8, 96.8, 233.0, 143.1] | — |
| #42 | 3 | storage bottle | yw_l | 0.4428 | [259.6, 106.2, 286.5, 202.7] | — |
| #42 | 4 | bottle | l:broad_bottle | 0.2571 | [374.6, 99.5, 389.2, 147.1] | — |
| #18 | 1 | cup | coco_m | 0.7868 | [288.1, 183.1, 361.3, 292.7] | — |
| #18 | 2 | bottle | l:broad_bottle | 0.6752 | [298.7, 47.8, 331.0, 97.5] | — |
| #34 | 1 | storage bottle | yw_l | 0.5080 | [711.7, 103.9, 728.5, 142.9] | — |
| #34 | 2 | storage bottle | yw_l | 0.3533 | [749.2, 111.5, 764.2, 145.8] | — |
| #34 | 3 | cup | coco_s | 0.3353 | [632.3, 98.0, 664.0, 131.3] | — |
| #41 | 1 | bottle | m:broad_bottle | 0.7439 | [66.0, 99.4, 102.9, 158.6] | — |
| #41 | 2 | cup | coco_l | 0.4336 | [94.9, 107.2, 127.5, 146.1] | — |
| #41 | 4 | bottle | yw_l | 0.2959 | [136.0, 202.7, 177.2, 238.2] | — |
| #45 | 1 | cup | coco_m | 0.8468 | [193.8, 193.4, 258.6, 276.6] | — |
| #45 | 2 | cup | coco_l | 0.7631 | [0.0, 200.5, 28.2, 292.7] | — |
| #45 | 3 | cup | coco_m | 0.7194 | [162.4, 151.4, 209.4, 219.8] | — |
| #45 | 4 | bottle | coco_s | 0.6514 | [105.7, 156.6, 184.7, 312.6] | — |
| #45 | 5 | cup | coco_l | 0.5331 | [223.4, 170.8, 273.5, 241.2] | — |
| #25 | 1 | bottle | coco_l | 0.8004 | [148.4, 225.0, 184.8, 318.7] | — |
| #25 | 2 | storage bottle | m:lab_terms | 0.5879 | [358.7, 141.6, 388.5, 195.9] | — |
| #25 | 3 | storage bottle | m:lab_terms | 0.5622 | [280.2, 252.0, 294.2, 304.2] | — |
| #25 | 4 | storage bottle | m:lab_terms | 0.5575 | [477.9, 213.0, 503.1, 253.5] | — |
| #25 | 5 | storage bottle | m:lab_terms | 0.3441 | [460.5, 223.8, 484.2, 257.1] | — |
| #25 | 6 | storage bottle | m:lab_terms | 0.3185 | [369.8, 238.0, 391.5, 270.0] | — |
| #25 | 7 | storage bottle | yw_l | 0.3080 | [360.8, 72.4, 377.2, 114.5] | — |
| #36 | 1 | storage bottle | yw_l | 0.3203 | [573.5, 105.7, 631.4, 282.6] | — |
| #22 | 1 | bottle | coco_s | 0.8553 | [156.9, 78.4, 244.6, 247.6] | — |
| #22 | 2 | bottle | coco_m | 0.8045 | [220.4, 112.3, 313.8, 260.2] | — |
| #22 | 3 | bottle | coco_s | 0.7754 | [80.5, 73.1, 175.7, 235.8] | — |
| #22 | 4 | bottle | coco_s | 0.6726 | [294.0, 130.8, 371.1, 266.4] | — |
| #22 | 5 | bottle | coco | 0.3368 | [366.4, 134.0, 450.0, 274.6] | — |

## 4. 拒绝框明细（4 个）

| contact | box_id | class | sources | conf | xyxy | 用户理由 |
|---|---:|---|---|---:|---|---|
| #14 | 3 | bottle | coco_s | 0.4705 | [230.1, 0.5, 301.5, 139.5] | 用户：3号是袋子，不算容器（1、2、4 是保温杯，算容器） |
| #19 | 1 | bottle | yw_l | 0.6513 | [54.7, 0.0, 194.9, 101.1] | 用户最终确认：1号不算容器（唯一塑料罐=2号） |
| #41 | 3 | bottle | coco_s | 0.3126 | [121.3, 0.0, 164.6, 55.3] | 用户：3号是窗户，不算容器 |
| #37 | 1 | storage bottle | yw_l | 0.2565 | [266.8, 55.5, 314.3, 108.4] | 用户：#37 1不是（漏4） |

- unclear = 0；unspecified = 0。所有 40 个提案框均有人工是/否决定。

## 5. #36 终局（已解决，非 pending）：用户确认漏6 → confirmed1 + missing6 = GT7

- 图：`ehs_036_shu_2023_06_p04_006.jpeg`；用户终局回复：**「漏6个」**（此前 sheet04 曾回「1是；漏0」，已被终局取代）。box1 **确认**（storage bottle，`yw_l`，conf 0.3203，xyxy [573.5,105.7,631.4,282.6]）；**missing_reported=6**。
- 终局 GT：confirmed **1** + missing_reported **6** = **7** = implied **7** = gt_container_updated **7** = 旧 GT/CSV **7**；状态 `resolved_with_missing6`；不再 pending。
- 12 图 GT：旧 GT241 合计 **47** → GT245 合计 **51**（Δ+4）；其中 confirmed 36 + missing 15 = 51（#41 1、#37 4、#36 6、#22 4）；recall = 36/51 = **70.59%**；15 个无框 missing 计为 FN（计数级）。
- **被排除的反事实（不采用）**：若按早先「漏0」推断 GT=1，则 #36 GT 7→1，12 图 GT=45（Δ−2）、A3 总 GT 239；用户最终选择「漏6」→ GT7，故 GT245/GT51 不变，GT239 不作当前值（仅留档说明）。
- **与 GT245 报表一致**：A3 总 GT245 = GT240 + #25 2→7（+5）不变；missing 合计 9→15；CSV #36 仍为 7，与终局 confirmed1+missing6=GT7 自洽（未改 CSV）。

## 6. 校验与与 GT245 的衔接

- 12 images = confirmations.records keys exactly (first8 8 + sheet04 4).
- V2 proposals for each image: len(proposals)==n_after_nms==len(proposal_ids); box_id set equals proposal_ids.
- confirmed/rejected/unclear/unspecified ids are disjoint and exactly partition each image's proposal boxes.
- old_gt == confirmation gt_container_previous == V2 gtC == a3_labeled_lanes_43.json container_gt for all 12.
- For every image (12/12): new_gt == gt_container_updated == implied_container_count == confirmed + missing_reported.
- #36 final (resolved_with_missing6): confirmed 1 + missing_reported 6 = GT7 = old GT7 = CSV value; no pending. Earlier 「漏0」 implied GT=1 is a rejected counterfactual only.
- missing_reported total = 15 (#41 1, #37 4, #36 6, #22 4); confirmed 36 + missing 15 = GT 51 = new_gt_total; zero unexplained gap.
- CSV numeric rows: 37, sum 245; all 37 numeric values equal GT245 (GT240 + #25 2→7); 12-image CSV sum 51.
- GT241 check: old GT241 sum 241 = 12-image old 47 + other 25 images 194; other 25 unchanged in GT245 (194); 245 = 51 + 194.
- Proposal boxes: first8 26 + sheet04 14 = 40; decisions: confirmed 36 + rejected 4 + unclear 0 + unspecified 0 = 40.
- Precision = 36/40 = 0.9000 (90.00%); rejection rate 4/40 = 10.00%; unclear rate 0/40.
- Recall = confirmed 36 / GT 51 = 0.7059 (70.59%); missing units 15 have no boxes and are counted as FN at count level (not bbox IoU).

- **与 GT245 衔接**：A3 容器最终 GT245 = GT240 + #25 2→7（+5）。这 12 图：旧 GT241 合计 47 → GT245 合计 51；其余 25 张数值 GT 图合计 194 不变；47+194=241，51+194=245。missing 合计 15；#36 终局漏6已解决；GT239 反事实不采用。
- **与 GT240 的关系**：GT240 时这 12 图合计 46（#25 仍为旧 2）；GT245 只把 #25 2→7，故本表只改 #25 一行。

## 7. 限制（不得越界解读）

- post-hoc dev；非盲；未接触 blind_v1/v2；不能作为 Go/验收证据。
- 非随机小样本：12/37 数值 GT 图（first8 + sheet04）；不是全体 real-EHS 对象级 GT。
- 确认仅针对 V2 提案框的容器身份（是/不是容器）；未做独立 bbox 紧致度/IoU 标注，不产出 bbox IoU/mAP。
- missing_reported 只有计数、无坐标（#41 1、#37 4、#36 6、#22 4；合计 15）；计数指标中只进入 GT 的分母（对应 FN），不能与预测框匹配，也不产生 bbox IoU/mAP。
- precision 36/40 是这 12 张选定图上的对象提案精确率（含 #36 box1 的确认）；不外推到 37/43/45 图，也不是整体 validity 验收。
- recall 以人工计数 GT 为分母：confirmed 36 / GT 51 = 70.59%；missing 15 个无框容器计为 FN（计数级），不是框匹配 recall。
- #36 已终局（非 pending）：用户最终确认「漏6」→ confirmed1 + missing_reported6 = GT7，与旧 GT7/CSV 一致；A3 总 GT245 不变、missing 9→15。此前若 GT=1 的反事实（GT239）已被排除，不采用。
- 首轮回复（first pass）中 #14/#28/#42/#19 的待澄清假设已被最终确认取代；本 GT v1 只采用最终状态。

## 8. 输入与复现

- `reports/fusion/a3_bbox_human_confirmations.json` — 13950 bytes, sha256 `4a1db4c7b644974cd24c9c793f3662a6f50c0af0f529d5490de1ca241cfcd4bb`
- `reports/fusion/a3_bbox_proposals_v2.json` — 272731 bytes, sha256 `ff158080934610cd6411dcf40936e2d95726e6852f5fdb1a37e5aaceb44494a6`
- `reports/fusion/a3_labeled_lanes_43.json` — 63300 bytes, sha256 `a114df36d828e73b9c3167b7e5b288607e1dfb8d36a63455e8309b9e68b1cfa5`
- `reports/fusion/a3_labeling_filled.csv` — 12684 bytes, sha256 `4adbb0e640ab4973696882629d1cf86dfc56b945e7adaf8a82c6a60af393ce46`

- 复现：`.venv\Scripts\python.exe scripts\a3_object_gt_r743.py`（纯本地 JSON/CSV；无 torch/模型/网络）。
- 输出：`scripts/a3_object_gt_r743.py`、`reports/fusion/a3_object_gt_v1.json`、`reports/fusion/a3_object_gt_v1.md`。

