# A3 对象级 GT v2（r748）：17 图 = 12 人工微信 + 5 Kimi AI 复核；53 唯一确认框 / 32 漏报 / GT85

- 生成时间（UTC）：2026-12-19T13:41:38+00:00；round：`r748`；schema：`a3-object-gt-v2-r748`。
- **零 API、零推理、零训练、零旧数据修改**：只读既有确认记录 / V2 提案框 / 已保存 tiles2x2 框 / CSV / 旧 GT v1；仅写本报告两个输出文件。
- **范围**：17 张已确认图 = 12 张人工微信确认（`#14,#19,#28,#42,#18,#34,#41,#45,#25,#37,#22,#36`，其中 #36 终局由 Kimi .96 更新）+ 5 张 Kimi AI 复核新增（`#32,#40,#01,#39,#17`）。7 条未采纳 notes 记录（#05/#06/#12/#26/#16/#24/#03）**排除**。
- **对象单位**：候选框的容器身份（是/不是/重复）+ 复核者报告的漏计无框容器数。**不是 bbox 紧致度/IoU/mAP 标注**；不改变 A3 容器计数 GT243。
- **重要边界**：Kimi 5 图是 **AI 复核，不是人工金标**；5 图非随机选自高召回 V2+切块并集候选（#17 为 V2-only）；V2/并集框被复核确认形成 **提案接受循环**；本报告只是 post-hoc dev 对象级计数，**非验收**。

## 0. 关键数字（全部从确认 JSON + 已保存框实算）

- **17 图提案候选框**：**58** = human-only 40 + Kimi-only 18（#32 1、#40 2、#01 2、#39 7、#17 6）。
- **唯一接受（accepted unique）**：**53**；**拒绝 4**；**重复 1**（#17 box6 = box1 同瓶）；unclear/unspecified 0。
- **漏报（missing_reported，无框）**：**32** = human-only 13（#41 1、#37 4、#36 4、#22 4）+ Kimi-only 19（#32 1、#40 2、#01 6、#39 5、#17 5）。
- **对象 GT v2**：**85** = 唯一接受 53 + missing 32（human-only 49 + Kimi-only 36）；未解释差 0。旧 GT（bbox 确认前）83 → 85（Δ +2）。
- **precision（剔除重复）**：**53/(53+4) = 53/57 = 92.98%**；**含重复口径**：53/58 = **91.38%**（重复计非 TP）。
- **recall**：**53/85 = 62.35%**（missing 32 个无框 → 计数级 FN；不是 bbox IoU）。
- **F1（计数级，剔除重复口径）**：**0.7465**；含重复口径 0.7413。

### 0.1 分来源（human-only 12 vs Kimi-only 5）

| 来源 | 图 | 提案 | 接受唯一 | 拒绝 | 重复 | missing | GT | P（剔重） | P（含重） | Recall | F1（剔重） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| human_wechat（12 图） | 12 | 40 | 36 | 4 | 0 | 13 | 49 | 90.00% | 90.00% | 73.47% | 0.8090 |
| kimi_ai_reviewed（5 图） | 5 | 18 | 17 | 0 | 1 | 19 | 36 | 100.00% | 94.44% | 47.22% | 0.6415 |
| **合计 17 图** | 17 | 58 | 53 | 4 | 1 | 32 | 85 | 92.98% | 91.38% | 62.35% | 0.7465 |

- **human-only 12**：P = 36/40 = **90.00%**；R = 36/49 = **73.47%**；F1 = 0.8090。旧 GT47 → 49（#25 2→7 +5、#36 7→5 −2，first8 净 −1 → 合计 +2）。
- **Kimi-only 5**：候选 18 = 接受唯一 17 + 拒绝 0 + 重复 1；P（剔重）= 17/17 = **100.00%**，P（含重）= 17/18 = **94.44%**；R = 17/36 = **47.22%**；F1 = 0.6415。**这是 AI 复核在高召回候选池上的接受率，不是人工金标/独立检测器精度。**
- **#36 口径**：计入 human-only 12（人工来源），但终局 GT/missing 由 Kimi .96 更新（GT 7→5、missing 6→4）；`provenance=human_wechat`，`ai_update` 明确标记；旧人工「漏6/GT7」保留在 `historical_before_kimi`。

## 1. 口径定义

- **候选提案框**：展示给复核者的候选框。human 12 图与 #17 为 V2 proposals；sheet05 的 #32/#40/#01/#39 为 `V2 + tiled full + tiled tiles2x2` 合并（贪心跨类 NMS IoU0.5，复刻 `make_bbox_sheet05_r743.py`）；**#40 的 V2 提案数为 0**，其 2 个候选框来自已保存的 tiles2x2（sheet05 上编号 1/2）。
- **accepted unique**：复核确认的独立容器实例数（重复只计一次）。
- **rejected**：明确不是容器的候选框。**duplicate**：#17 box6 与 box1 为同一瓶（duplicate_groups [[1,6]]），计入提案但不计入 accepted/rejected。
- **missing_reported**：复核者报告的未框容器数量；只进入 GT 分母并计 FN，无框可匹配。
- **GT** = accepted unique + missing_reported：17 图 = 53 + 32 = 85；逐图 49/36。
- **precision（剔除重复，主口径）** = accepted / (accepted + rejected) = 53/57 = 92.98%；重复不进分母。
- **precision（含重复）** = accepted / 全部 proposals = 53/58 = 91.38%；重复作为非 TP 进分母。
- **recall** = accepted / GT = 53/85 = 62.35%；32 个 missing 无框 → 计数级 FN。
- **F1** = 2·accepted / (2·accepted + rejected + missing) = 106/(106+4+32) = 0.7465（剔重）；含重 = 106/(106+5+32) = 0.7413。
- **不是 bbox IoU/mAP**：未标框紧致度；确认的是提案框身份，坐标为已保存模型候选框坐标（合并候选保留 2 位小数）。

## 2. 逐图汇总

| contact | 来源 | 状态 | 旧GT | 新GT | 候选 | 接受 ids | 拒绝 ids | 重复 ids | missing | GT | P剔重 | R |
|---|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|
| #14 | human | resolved_gt_updated | 4 | 3 | 4 | 1,2,4 | 3 | — | 0 | 3 | 75.00% | 100.00% |
| #19 | human | resolved_gt_updated | 2 | 1 | 2 | 2 | 1 | — | 0 | 1 | 50.00% | 100.00% |
| #28 | human | resolved_gt_updated | 3 | 2 | 2 | 1,2 | — | — | 0 | 2 | 100.00% | 100.00% |
| #42 | human | resolved_gt_updated | 5 | 4 | 4 | 1,2,3,4 | — | — | 0 | 4 | 100.00% | 100.00% |
| #18 | human | resolved_gt_updated | 3 | 2 | 2 | 1,2 | — | — | 0 | 2 | 100.00% | 100.00% |
| #34 | human | resolved_matches_gt | 3 | 3 | 3 | 1,2,3 | — | — | 0 | 3 | 100.00% | 100.00% |
| #41 | human | resolved_gt_updated_with_missing1 | 3 | 4 | 4 | 1,2,4 | 3 | — | 1 | 4 | 75.00% | 75.00% |
| #45 | human | resolved_gt_updated | 2 | 5 | 5 | 1,2,3,4,5 | — | — | 0 | 5 | 100.00% | 100.00% |
| #25 | human | resolved_gt_updated | 2 | 7 | 7 | 1,2,3,4,5,6,7 | — | — | 0 | 7 | 100.00% | 100.00% |
| #37 | human | resolved_matches_gt | 4 | 4 | 1 |  | 1 | — | 4 | 4 | 0.00% | 0.00% |
| #22 | human | resolved_matches_gt | 9 | 9 | 5 | 1,2,3,4,5 | — | — | 4 | 9 | 100.00% | 55.56% |
| #36 | human | ai_reviewed_gt_updated_kimi (Kimi .96 更新) | 7 | 5 | 1 | 1 | — | — | 4 | 5 | 100.00% | 20.00% |
| #32 | Kimi-AI | ai_reviewed_kimi_match_high | 2 | 2 | 1 | 1 | — | — | 1 | 2 | 100.00% | 50.00% |
| #40 | Kimi-AI | ai_reviewed_kimi_match_med | 4 | 4 | 2 | 1,2 | — | — | 2 | 4 | 100.00% | 50.00% |
| #01 | Kimi-AI | ai_reviewed_kimi_match_med | 8 | 8 | 2 | 1,2 | — | — | 6 | 8 | 100.00% | 25.00% |
| #39 | Kimi-AI | ai_reviewed_kimi_match_med | 12 | 12 | 7 | 1,2,3,4,5,6,7 | — | — | 5 | 12 | 100.00% | 58.33% |
| #17 | Kimi-AI | ai_reviewed_kimi_match_med | 10 | 10 | 6 | 1,2,3,4,5 | — | 6 | 5 | 10 | 100.00% | 50.00% |

## 3. 已知确认框清单（53 个 accepted unique；ids / xyxy / class / sources / provenance）

坐标为原图像素 `[x1,y1,x2,y2]`；`v2_box_ids` 为对应 V2 原始 box_id（#39 的 sheet 候选号与 V2 号不同，见 §4；#40 无 V2 框）。完整字段见 JSON `per_image[].confirmed_boxes`。

| contact | sheet box | v2 box | class | conf | sources | xyxy | provenance |
|---|---:|---|---|---:|---|---|---|
| #14 | 1 | 1 | bottle | 0.6637 | coco_l | [117.2, 97.3, 148.9, 178.7] | human_wechat |
| #14 | 2 | 2 | storage bottle | 0.6631 | yw_l | [363.6, 160.0, 421.0, 263.1] | human_wechat |
| #14 | 4 | 4 | bottle | 0.3446 | coco_l | [156.7, 130.4, 212.9, 224.0] | human_wechat |
| #19 | 2 | 2 | bottle | 0.2789 | yw_l | [3.2, 0.0, 59.8, 53.8] | human_wechat |
| #28 | 1 | 1 | bottle | 0.7106 | coco_l | [21.8, 0.0, 44.6, 37.5] | human_wechat |
| #28 | 2 | 2 | bottle | 0.6696 | coco_l | [42.9, 0.0, 65.7, 35.5] | human_wechat |
| #42 | 1 | 1 | cup | 0.5582 | coco_l | [236.2, 130.7, 271.6, 231.6] | human_wechat |
| #42 | 2 | 2 | cup | 0.5145 | coco_m | [202.8, 96.8, 233.0, 143.1] | human_wechat |
| #42 | 3 | 3 | storage bottle | 0.4428 | yw_l | [259.6, 106.2, 286.5, 202.7] | human_wechat |
| #42 | 4 | 4 | bottle | 0.2571 | l:broad_bottle | [374.6, 99.5, 389.2, 147.1] | human_wechat |
| #18 | 1 | 1 | cup | 0.7868 | coco_m | [288.1, 183.1, 361.3, 292.7] | human_wechat |
| #18 | 2 | 2 | bottle | 0.6752 | l:broad_bottle | [298.7, 47.8, 331.0, 97.5] | human_wechat |
| #34 | 1 | 1 | storage bottle | 0.5080 | yw_l | [711.7, 103.9, 728.5, 142.9] | human_wechat |
| #34 | 2 | 2 | storage bottle | 0.3533 | yw_l | [749.2, 111.5, 764.2, 145.8] | human_wechat |
| #34 | 3 | 3 | cup | 0.3353 | coco_s | [632.3, 98.0, 664.0, 131.3] | human_wechat |
| #41 | 1 | 1 | bottle | 0.7439 | m:broad_bottle | [66.0, 99.4, 102.9, 158.6] | human_wechat |
| #41 | 2 | 2 | cup | 0.4336 | coco_l | [94.9, 107.2, 127.5, 146.1] | human_wechat |
| #41 | 4 | 4 | bottle | 0.2959 | yw_l | [136.0, 202.7, 177.2, 238.2] | human_wechat |
| #45 | 1 | 1 | cup | 0.8468 | coco_m | [193.8, 193.4, 258.6, 276.6] | human_wechat |
| #45 | 2 | 2 | cup | 0.7631 | coco_l | [0.0, 200.5, 28.2, 292.7] | human_wechat |
| #45 | 3 | 3 | cup | 0.7194 | coco_m | [162.4, 151.4, 209.4, 219.8] | human_wechat |
| #45 | 4 | 4 | bottle | 0.6514 | coco_s | [105.7, 156.6, 184.7, 312.6] | human_wechat |
| #45 | 5 | 5 | cup | 0.5331 | coco_l | [223.4, 170.8, 273.5, 241.2] | human_wechat |
| #25 | 1 | 1 | bottle | 0.8004 | coco_l | [148.4, 225.0, 184.8, 318.7] | human_wechat |
| #25 | 2 | 2 | storage bottle | 0.5879 | m:lab_terms | [358.7, 141.6, 388.5, 195.9] | human_wechat |
| #25 | 3 | 3 | storage bottle | 0.5622 | m:lab_terms | [280.2, 252.0, 294.2, 304.2] | human_wechat |
| #25 | 4 | 4 | storage bottle | 0.5575 | m:lab_terms | [477.9, 213.0, 503.1, 253.5] | human_wechat |
| #25 | 5 | 5 | storage bottle | 0.3441 | m:lab_terms | [460.5, 223.8, 484.2, 257.1] | human_wechat |
| #25 | 6 | 6 | storage bottle | 0.3185 | m:lab_terms | [369.8, 238.0, 391.5, 270.0] | human_wechat |
| #25 | 7 | 7 | storage bottle | 0.3080 | yw_l | [360.8, 72.4, 377.2, 114.5] | human_wechat |
| #22 | 1 | 1 | bottle | 0.8553 | coco_s | [156.9, 78.4, 244.6, 247.6] | human_wechat |
| #22 | 2 | 2 | bottle | 0.8045 | coco_m | [220.4, 112.3, 313.8, 260.2] | human_wechat |
| #22 | 3 | 3 | bottle | 0.7754 | coco_s | [80.5, 73.1, 175.7, 235.8] | human_wechat |
| #22 | 4 | 4 | bottle | 0.6726 | coco_s | [294.0, 130.8, 371.1, 266.4] | human_wechat |
| #22 | 5 | 5 | bottle | 0.3368 | coco | [366.4, 134.0, 450.0, 274.6] | human_wechat |
| #36 | 1 | 1 | storage bottle | 0.3203 | yw_l | [573.5, 105.7, 631.4, 282.6] | human_wechat |
| #32 | 1 | 1 | bottle | 0.2599 | m:broad_bottle | [88.1, 72.5, 160.0, 401.1] | kimi_ai_reviewed |
| #40 | 1 | — | bottle | 0.5975 | tiled:tiles2x2 | [392.2, 164.5, 439.2, 258.8] | kimi_ai_reviewed |
| #40 | 2 | — | bottle | 0.3652 | tiled:tiles2x2 | [433.4, 164.5, 493.6, 251.7] | kimi_ai_reviewed |
| #01 | 1 | 1 | bottle | 0.9132 | coco_s, tiled:full, tiled:tiles2x2 | [64.68, 22.85, 125.3, 147.99] | kimi_ai_reviewed |
| #01 | 2 | 2 | bottle | 0.9120 | coco_s, tiled:full, tiled:tiles2x2 | [136.25, 35.31, 193.15, 151.42] | kimi_ai_reviewed |
| #39 | 1 | 2 | bottle | 0.8519 | coco, tiled:full, tiled:tiles2x2 | [186.2, 190.6, 226.2, 290.7] | kimi_ai_reviewed |
| #39 | 2 | 1 | bottle | 0.7828 | coco_m, tiled:full, tiled:tiles2x2 | [126.6, 242.3, 155.9, 297.6] | kimi_ai_reviewed |
| #39 | 3 | 3 | cup | 0.5615 | coco_m, tiled:full | [94.4, 228.1, 118.0, 260.6] | kimi_ai_reviewed |
| #39 | 4 | 4 | storage bottle | 0.4690 | yw_l | [127.9, 0.0, 144.8, 28.0] | kimi_ai_reviewed |
| #39 | 5 | 5 | cup | 0.4119 | coco_m | [131.4, 174.9, 154.9, 206.1] | kimi_ai_reviewed |
| #39 | 6 | 6 | bottle | 0.3897 | l:broad_bottle | [47.0, 154.5, 60.8, 178.2] | kimi_ai_reviewed |
| #39 | 7 | 7 | bottle | 0.3095 | m:lab_terms | [156.9, 223.5, 183.3, 271.0] | kimi_ai_reviewed |
| #17 | 1 | 1 | bottle | 0.7662 | coco_m | [191.9, 187.1, 229.3, 298.9] | kimi_ai_reviewed |
| #17 | 2 | 2 | bottle | 0.5597 | coco_l | [197.3, 94.8, 226.7, 140.8] | kimi_ai_reviewed |
| #17 | 3 | 3 | cup | 0.5286 | coco_m | [151.4, 114.0, 180.2, 150.2] | kimi_ai_reviewed |
| #17 | 4 | 4 | bottle | 0.4160 | coco_s | [252.9, 160.3, 289.4, 243.3] | kimi_ai_reviewed |
| #17 | 5 | 5 | bottle | 0.3603 | yw_l | [448.2, 118.9, 462.0, 157.8] | kimi_ai_reviewed |

### 3.1 被拒绝的 4 个候选框

| contact | box | class | sources | xyxy | 原因 |
|---|---:|---|---|---|---|
| #14 | 3 | bottle | coco_s | [230.1, 0.5, 301.5, 139.5] | 用户语音：3号是袋子，不算容器（1、2、4 保温杯算容器） |
| #19 | 1 | bottle | yw_l | [54.7, 0.0, 194.9, 101.1] | 用户最终确认：唯一塑料罐=2号（容器）；1号不算 |
| #41 | 3 | bottle | coco_s | [121.3, 0.0, 164.6, 55.3] | 用户语音：3号是窗户，被误识别成容器；不算 |
| #37 | 1 | storage bottle | yw_l | [266.8, 55.5, 314.3, 108.4] | 用户：1不是；漏4（0确认+漏4=GT4） |

### 3.2 重复框 1 个

- #17 box 6（bottle，['coco']，xyxy [192.9, 184.0, 228.7, 246.0]）：与 box [1] 为同一物理容器；1号为整瓶，6号为同瓶上半部；同一物理容器只计一次。 → 不计入 accepted unique / rejected，仅计入 proposals。

## 4. 关键变更与特殊说明

- **v1 → v2**：v1 仅 12 张人工图（40 框→36 确认/4 拒绝，missing 15，#36=7，GT51）；v2 保留 12 图并加入 5 张 Kimi 图（36 GT）；#36 终局 7→5、missing 6→4 → 12 图 GT 49；合计 GT **85**。v1 的 GT51/GT245 对象数字已作废。
- **#36**：人工原确认 box1、漏6 → GT7；Kimi K3.1 Pro 置信 **0.96** 复核见 5 只大塑料壶 → GT 7→5、missing 6→4；CSV 5；1+4=5。旧人工记录保留在 `historical_before_kimi`。
- **#25**：1-7 框全确认、漏0 → GT 7（旧 GT2）；CSV 7；全部 7 个 V2 框被接受（P=100%）。
- **#40**：V2 提案 0；确认记录 `proposal_ids=[]` 而 `confirmed_ids=[1,2]`（补建时只写确认）；sheet05 展示的 2 个 tiles2x2 框（`[392.2,164.5,439.2,258.8]`、`[433.4,164.5,493.6,251.7]`，conf 0.5975/0.3652）均被 Kimi med 确认；missing 2 → GT4。候选数 2 取自 sheet05 候选池/已保存 tiled probe。
- **#39**：sheet05 合并候选 1..7 全确认；候选号按合并池 conf 顺序：候选 1 = V2 box2（`[186.2,190.6,226.2,290.7]`），候选 2 = V2 box1（`[126.6,242.3,155.9,297.6]`）；候选 3-7 = V2 box3-7。接受集合与 V2 等价，`v2_box_ids` 记录映射。
- **#17**：6 个 V2 候选；box1-5 接受、box6 为 box1 同瓶上半部重复（duplicate）；missing 5 → GT10；P 剔重 5/5=100%，含重 5/6=83.33%。
- **not adopted 7 条**：#05/#06/#12/#26/#16/#24/#03 仅作 notes 记录，不进入 GT v2；A3 容器计数不变（GT243）。原因与 AI 置信见 JSON `excluded_not_adopted`。

## 5. 一致性校验

- 17 adopted images = 12 human_wechat + 5 kimi_ai_reviewed; 24 confirmation records = 17 adopted + 7 excluded notes records.
- Adopted candidate ids per image are contiguous 1..n and partition exactly into confirmed / rejected / duplicate / unclear / unspecified (unclear=unspecified=0 on all 17).
- Proposals: 58 = human-only 40 + Kimi-only 18 (#32 1, #40 2, #01 2, #39 7, #17 6).
- Accepted unique: 53 = human-only 36 + Kimi-only 17 (#32 1, #40 2, #01 2, #39 7, #17 5).
- Rejected: 4 (all human-only: #14 box3, #19 box1, #41 box3, #37 box1); Kimi-only rejected 0.
- Duplicate: 1 (#17 box6 = same bottle as box1; duplicate group [1,6]); counted as proposal but neither accepted-unique nor rejected.
- Proposal partition: 53 accepted unique + 4 rejected + 1 duplicate = 58 proposals.
- Missing unboxed reported: 32 = human-only 13 (#41 1, #37 4, #36 4, #22 4) + Kimi-only 19 (#32 1, #40 2, #01 6, #39 5, #17 5).
- GT units: 85 = human-only 49 + Kimi-only 36 = accepted 53 + missing 32; unexplained gap 0.
- Old GT (before bbox confirmations, gt_container_previous): 83 = human-only 47 + Kimi-only 36; delta +2 (human #25 2->7 +5, #36 7->5 -2, first8 net -1? -> total +2).
- CSV cross-check: 17 adopted images sum to 85; all 37 numeric CSV rows sum to 243; #36 CSV=5, #25 CSV=7.
- #36: box1 confirmed; human history before Kimi missing6/GT7; final Kimi .96 update missing4/GT5; implies 1+4=5; CSV 5.
- #25: boxes1-7 all confirmed, missing0 -> GT7 (CSV 7); old GT2.
- #40: record proposal_ids=[] because V2 had 0 boxes; sheet05 showed 2 tiles2x2 candidates, both confirmed; candidate count 2 from saved tiled probe boxes.
- #39: sheet05 candidate ids 1/2 map to V2 boxes 2/1 (confidence order); cands 3-7 map to V2 3-7; all 7 accepted.
- Human-origin 12: confirmed ids, rejected ids, and confirmed xyxy exactly match a3_object_gt_v1.json (only #36 GT/missing and #25 GT changed).
- Object GT v1 (12 images, GT51) superseded: current 12 human-origin images sum to 49 (#36 7->5) and +5 Kimi images (36) -> GT85.
- Provenance is image/box level: human_wechat vs kimi_ai_reviewed; #36 is human-origin with explicit kimi_ai_reviewed update flagged.

## 6. 局限（必须与数字同读）

- Kimi 5 images are AI-reviewed, NOT human gold; conclusions about those images must carry AI provenance.
- Non-random, post-hoc dev selection; not acceptance, not blind/test evidence.
- Kimi 5 came from a high-recall union pool (V2+tiled) / V2-only sheet06 -> proposal precision is acceptance rate and inflated by selection; not independent detector precision.
- V2/union boxes were confirmed, so object GT is a proposal-acceptance loop (design choice); 53 is accepted unique candidate count, not total visible containers.
- Missing unboxed units are count-level FN only; no bbox for them -> no IoU/mAP from this GT.
- Confirmed boxes are identity acceptance, not tightness/IoU annotations; box coordinates are saved model proposal coordinates (rounded to 2dp for sheet05 merged candidates).
- #36 final GT/missing were AI-updated (.96) on a human-origin record; old human missing6/GT7 history retained in historical_before_kimi.
- #40 candidate boxes come from saved tiles2x2 (V2 had 0 proposals); confirmation record proposal_ids=[] while confirmed_ids=[1,2]. Candidate count 2 is derived from sheet05 candidate pool.
- #39 sheet05 candidate ids are in confidence order (1=V2 box2, 2=V2 box1); box identity sets match, per-box v2_box_ids give the mapping.
- No independent re-annotation of all visible containers in the 17 images; GT85 is only accepted+missing under the reviewer's count, not a full golden inventory.
- A3 container scene-count GT is 243 (37 numeric images); object GT v2 covers 17 images and does not change GT243.

## 7. 输入与复现

| 文件 | sha256（前 16） | 用途 |
|---|---|---|
| `reports/fusion/a3_bbox_human_confirmations.json` | `e3219eec30eb1337` | adopted 17 + excluded 7 records; final confirmation state |
| `reports/fusion/a3_bbox_proposals_v2.json` | `ff158080934610cd` | V2 proposals: human 12 images + Kimi #32/#17 candidates; merged sheet05 base for #01/#39 |
| `reports/fusion/a3_coco_s_tiled_probe.json` | `09d19d80288f4544` | saved tiles2x2 boxes for #40 (V2 had 0 boxes on #40); tiled full/tiles2x2 members for sheet05 candidates |
| `reports/fusion/a3_labeling_filled.csv` | `153fad4477722cc1` | image paths / CSV container GT cross-check (read-only; not modified) |
| `reports/fusion/a3_object_gt_v1.json` | `5e35b9a84b09b0d4` | previous 12-image object GT v1 (validation / superseded lineage only) |

- 复现：`python scripts/a3_object_gt_v2_r748.py`（本机 Python 标准库；零 API；秒级）。
- 输出：`reports/fusion/a3_object_gt_v2.json`、`reports/fusion/a3_object_gt_v2.md`；保护标志：{"cloud_api_called": false, "model_inference_called": false, "training_or_finetune_called": false, "existing_inputs_modified": false, "csv_modified": false, "blind_v1_v2_touched": false, "default_changed": false, "git_commit_or_push": false, "only_outputs": ["reports/fusion/a3_object_gt_v2.json", "reports/fusion/a3_object_gt_v2.md"]}
