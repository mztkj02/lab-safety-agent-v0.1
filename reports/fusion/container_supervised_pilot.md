# 容器学生监督微调 pilot（人工确认框 → 单类 YOLO11s；CPU，40 epochs）

**一句话**：负结果：学生在留出人工框上 mAP50=0.0499，未超过较强 COCO 基线（最高 0.8942）；P/R 见上表。 虽然 recall 更高（0.7 vs COCO-s 0.6），但 FP 493 vs COCO-s 1、P 0.0276 vs 0.9231：属于严重过检（4 图共 507 个预测框、其中 7 个重复框），不能视为改进。不建议把该权重用于默认/上线，也不建议据此调整阈值。

- 生成时间：2026-12-19T18:43:55+08:00；范围：pilot 可行性验证，**非验收、非盲测、非默认改动**；权重/数据在仓外 tmp，不入库。
- 人工 GT = `a3_bbox_human_confirmations.json` 的 **confirmed_ids** 对应 V2 提案框；旧场景计数不作框，V2 伪框不作人工 GT；missing 未标框不计 FN、单列。
- **人工终局（Lead 2026-12-19 18:31 转述用户澄清）**：12 图人工 GT = **确认 36 框 + 漏 15 框 = 51 框**；其中 val = 确认 20 + 漏 4 = 24，train = 确认 16 + 漏 7 = 23（#41 漏1、#36 漏6），排除 #37（确认0、漏4）。#36 的“漏6个”已确认：confirmed[1]+missing6=GT7，pending 清零；本 pilot **只用确认框 1 作为框 GT（train）**，missing6 不参与框 GT/P/R/AP。
- 说明：`a3_bbox_human_confirmations.json` 已于 2026-12-19 18:24 更新（`updated_at`；#36 `missing_reported=6`、`status=resolved_with_missing6`、`gt_container_updated=7`、`pending_user_clarifications=[]`；全表确认36/漏15），与 Lead 18:31 转述的用户最终澄清一致。训练 state 构建于 18:04 旧快照（#36 missing 0/needs_review_count）；本脚本不改源文件（不在写入范围），渲染时把 #36 对齐到最终值（sha256 见 JSON inputs）。

## 1. 人工框与图像划分（按图 hold-out）

| 图 | 划分 | 人工确认框 | 人工报告 missing（未标框） | 状态/备注 |
|---|---|---:|---:|---|
| #14 | val | 3 | — | resolved_gt_updated |
| #18 | train | 2 | — | resolved_gt_updated |
| #19 | train | 1 | — | resolved_gt_updated |
| #22 | val | 5 | 4 | human reported 4 missing unboxed container(s): ignored in P/R/AP (not labelled) |
| #25 | val | 7 | 0 | resolved_gt_updated |
| #28 | train | 2 | — | resolved_gt_updated |
| #34 | train | 3 | — | resolved_matches_gt |
| #36 | train | 1 | 6 | final user clarification (lead 18:31; on-disk confirmations updated 18:24): '#36 漏6个' -> confir… |
| #37 | excluded | 0 | 4 | 0 explicitly confirmed boxes + missing_reported=4; excluded from train and val; human reported … |
| #41 | train | 3 | 1 | human reported 1 missing unboxed container(s): ignored in P/R/AP (not labelled) |
| #42 | train | 4 | — | resolved_gt_updated |
| #45 | val | 5 | — | resolved_gt_updated |

- **val** = #25(7)+#22(5)+#45(5)+#14(3) = **20 个确认框 / 4 图**（≥10 满足）；**train** = #19(1)+#28(2)+#42(4)+#18(2)+#34(3)+#41(3)+#36(1) = **16 个确认框 / 7 图**；合计 36 确认框 / 12 图。
- **#37**：0 个确认框 + 人工报 missing 4（提案框 1 被否）→ 既不进 train（不能当纯背景）也不进 val。
- **#36**：Lead 转述用户最终确认“漏6个”（18:31）→ confirmed box_id 1 + missing6 = GT7，与旧 GT7 一致、pending 清零；仍**只把明确确认的 box_id 1 用于 train**，missing6 未标框、不作框 GT、不进 val；旧 GT 7 未编码成框。
- val 人工报 missing：**4 个（仅 #22）**——未标框，不计入 FN；下表精确率/召回率仅针对已确认框，另给 sensitivity recall（tp/(20+4)）。
- 全部 12 图 missing 分布：#36=6、#37=4、#22=4、#41=1，合计 15；确认 36 + 漏 15 = 51 个人工对象。
- 数据集：`D:\XHHinfo\tmp\container_supervised_r743\dataset`；YOLO 单类 `0=container` 归一化 xywh，图片为 `data/real_ehs_curated` 原图副本；标签回读校验通过；train 7 图/16 框，val 4 图/20 框。

## 2. 配置

| 项 | 值 |
|---|---|
| 基线 | COCO 预训练 `coco_yolo11s.pt`、`yolo11n.pt`；代理类 `bottle/cup/wine glass`；imgsz640 CPU；conf≥0.01 → 类无关NMS0.5 → 操作点 conf≥0.25 |
| 学生 | 初始化 `D:\XHHinfo\tmp\coco_yolo11s.pt`；单类 container；epochs=40、imgsz=640、batch=8、seed=0、deterministic=True、CPU、workers=0、amp=False、patience=100（不提前停） |
| 训练 `student_human40` | 用时 151.45s；best.pt 19176346 B, sha256 `86a818f6a208d246…`；ultralytics 自报 val 的 fitness-proxy 最优 epoch [9, 10, 11, 12, 13, 14, 15, 16]：P 0.03563 / R 0.45 / mAP50 0.02792 / mAP50-95 0.01021（其验证=同一 val，仅参考） |
| 训练 `student_human_pseudo40` | 用时 425.65s；best.pt 19176346 B, sha256 `a18fb26354ef619a…`；ultralytics 自报 val 的 fitness-proxy 最优 epoch [39, 40]：P 0.61438 / R 0.45 / mAP50 0.54499 / mAP50-95 0.37879（其验证=同一 val，仅参考） |

## 3. 主结果：val 人工确认框（IoU≥0.5 贪心匹配；P/R/F1 在 conf≥0.25；mAP50 在 conf≥0.01 后 NMS 的 101 点 AP50）

| 检测器 | TP | FP（其中重复） | FN | P | R | F1 | mAP50 |
|---|---:|---:|---:|---:|---:|---:|---:|
| COCO-s@640 baseline | 12 | 1（0） | 8 | 0.9231 | 0.6 | 0.7273 | 0.8942 |
| COCO-yolo11n@640 baseline | 13 | 0（0） | 7 | 1.0 | 0.65 | 0.7879 | 0.8186 |
| **Student human-only (best.pt)** | 14 | 493（7） | 6 | 0.0276 | 0.7 | 0.0531 | 0.0499 |
| Student human-only (last.pt) | 0 | 28（0） | 20 | 0.0 | 0.0 | 0.0 | 0.0013 |
| Student human+pseudo (best.pt) | 9 | 12（0） | 11 | 0.4286 | 0.45 | 0.439 | 0.5441 |
| Student human+pseudo (last.pt) | 9 | 12（0） | 11 | 0.4286 | 0.45 | 0.439 | 0.5441 |

- 学生 human-only vs COCO-s：ΔmAP50 **-0.8443**，ΔP -0.8955，ΔR +0.1000，ΔF1 -0.6742。
- 学生 human-only vs yolo11n：ΔmAP50 **-0.7687**，ΔP -0.9724，ΔR +0.0500，ΔF1 -0.7348。
- 较强基线 mAP50 = 0.8942；学生 mAP50 = 0.0499（差值 -0.8443）。
- sensitivity（把 #22 人工报的 4 个未标框当作全部漏检，仅参考、非主指标）：COCO-s 0.5、yolo11n 0.5417、student 0.5833。

**主结果解读（按数字）**

1. **学生 human-only 是明显负结果，且问题不只是没学会而是严重过检**：best.pt 在操作点 recall 0.7 高于两个基线（0.6/0.65），但 4 图输出 507 个框（约 127 框/图），其中仅 14 个是 TP、493 个 FP（含 7 个对已匹配 GT 的重复框），precision 仅 0.0276，mAP50 0.0499（COCO-s 0.8942，yolo11n 0.8186）。阈值扫描里它的最佳 F1 也只有 0.0825（conf 0.7，P 0.0443 / R 0.6），每个阈值都远低于基线。
2. **last.pt 完全塌缩**：epoch 40 在 conf≥0.25 下 TP 0、FP 28、R 0.0、mAP50 0.0013；说明 7 图/16 框的 40-epoch 微调极不稳定。best.pt 来自早段瞬时高峰（见训练动态），且 best 是在同一人工 val 上选出的（乐观选择偏差），即便如此仍远逊基线。
3. **阈值调低不救 human-only**：COCO-s 在 conf 0.05 可达 P 0.6786 / R 0.95 / F1 0.7917（28 框）；yolo11n 在 conf 0.25 为 P 1.0 / R 0.65 / F1 0.7879（13 框）。学生任何阈值的 F1 都达不到基线水平。可见问题是学生输出质量差，而不是基线阈值偏保守。
4. **human+pseudo 探索臂把过检压下来了，但仍明显不如基线**：mAP50 0.5441、P 0.4286、R 0.45、F1 0.439、FP 12（重复 0）；最佳 F1 0.5806（conf 0.4），仍低于 COCO-s 0.8571 / yolo11n 0.7879 的最佳 F1 且 AP 差距大。伪框让训练稳定了一些，但 178 个 V2 伪框不是人工 GT，混杂因素多，且依然失败。
5. **基线本身在这 4 张富框图上很强**：COCO-s AP50 0.8942，yolo11n AP50 0.8186；COCO-s 在 0.25 的 recall 偏低（0.6）主要是阈值造成，降到 0.05 则 R 0.95、F1 0.7917。这 4 张图是“人工确认框最多”的图，容易高估基线难度/代表性（选择偏差）。
6. **伪框臂训练自报稳定但泛化有限**；且它与主学生同为单一 seed、同一 COCO-s 初始化、同一 val 选 best，仍只作探索，不构成候选。

基线一致性核对：fresh COCO-s 在 val 的 conf≥0.25/NMS0.5 框数 [('#14', 3), ('#22', 4), ('#25', 2), ('#45', 4)] 与既有 `a3_coco_s_imgsz_probe.json` 640 的 per_image_boxes 计数一致（match=True）。

### 逐图（conf≥0.25）

| 图 | GT确认框 | 预测 | TP | FP (重复) | FN | P | R | 匹配GT ids | 未匹配GT ids |
|---|---:|---:|---:|---:|---:|---|---|---|---|
| **COCO-s** | | | | | | | | | |
| #14 | 3 | 3 | 2 | 1 (0) | 1 | 0.6667 | 0.6667 | 1,2 | 4 |
| #22 | 5 | 4 | 4 | 0 (0) | 1 | 1.0 | 0.8 | 1,2,3,4 | 5 |
| #25 | 7 | 2 | 2 | 0 (0) | 5 | 1.0 | 0.2857 | 1,2 | 3,4,5,6,7 |
| #45 | 5 | 4 | 4 | 0 (0) | 1 | 1.0 | 0.8 | 1,4,2,3 | 5 |
| **yolo11n** | | | | | | | | | |
| #14 | 3 | 3 | 3 | 0 (0) | 0 | 1.0 | 1.0 | 2,4,1 | — |
| #22 | 5 | 5 | 5 | 0 (0) | 0 | 1.0 | 1.0 | 1,2,4,3,5 | — |
| #25 | 7 | 2 | 2 | 0 (0) | 5 | 1.0 | 0.2857 | 1,2 | 3,4,5,6,7 |
| #45 | 5 | 3 | 3 | 0 (0) | 2 | 1.0 | 0.6 | 2,4,1 | 3,5 |
| **Student** | | | | | | | | | |
| #14 | 3 | 90 | 3 | 87 (3) | 0 | 0.0333 | 1.0 | 1,4,2 | — |
| #22 | 5 | 101 | 4 | 97 (3) | 1 | 0.0396 | 0.8 | 3,5,2,4 | 1 |
| #25 | 7 | 145 | 2 | 143 (1) | 5 | 0.0138 | 0.2857 | 1,3 | 2,4,5,6,7 |
| #45 | 5 | 171 | 5 | 166 (0) | 0 | 0.0292 | 1.0 | 4,2,1,5,3 | — |

### 阈值扫描（P/R/F1 @ conf；AP50 不随操作点变）

| conf | COCO-s TP/FP/FN → P/R/F1 | yolo11n TP/FP/FN → P/R/F1 | Student human-only TP/FP/FN → P/R/F1 | Student human+pseudo TP/FP/FN → P/R/F1 |
|---:|---|---|---|---|
| 0.05 | 19/9/1 → 0.6786/0.95/0.7917 | 17/12/3 → 0.5862/0.85/0.6939 | 15/826/5 → 0.0178/0.75/0.0348 | 13/45/7 → 0.2241/0.65/0.3333 |
| 0.10 | 18/4/2 → 0.8182/0.9/0.8571 | 14/4/6 → 0.7778/0.7/0.7368 | 14/666/6 → 0.0206/0.7/0.04 | 13/20/7 → 0.3939/0.65/0.4906 |
| 0.15 | 14/2/6 → 0.875/0.7/0.7778 | 14/2/6 → 0.875/0.7/0.7778 | 14/592/6 → 0.0231/0.7/0.0447 | 11/16/9 → 0.4074/0.55/0.4681 |
| 0.20 | 13/1/7 → 0.9286/0.65/0.7647 | 13/1/7 → 0.9286/0.65/0.7647 | 14/554/6 → 0.0246/0.7/0.0476 | 9/16/11 → 0.36/0.45/0.4 |
| 0.25 **←** | 12/1/8 → 0.9231/0.6/0.7273 | 13/0/7 → 1.0/0.65/0.7879 | 14/493/6 → 0.0276/0.7/0.0531 | 9/12/11 → 0.4286/0.45/0.439 |
| 0.30 | 11/1/9 → 0.9167/0.55/0.6875 | 12/0/8 → 1.0/0.6/0.75 | 14/454/6 → 0.0299/0.7/0.0574 | 9/7/11 → 0.5625/0.45/0.5 |
| 0.35 | 10/1/10 → 0.9091/0.5/0.6452 | 10/0/10 → 1.0/0.5/0.6667 | 14/424/6 → 0.032/0.7/0.0611 | 9/3/11 → 0.75/0.45/0.5625 |
| 0.40 | 9/1/11 → 0.9/0.45/0.6 | 9/0/11 → 1.0/0.45/0.6207 | 14/400/6 → 0.0338/0.7/0.0645 | 9/2/11 → 0.8182/0.45/0.5806 |
| 0.50 | 7/0/13 → 1.0/0.35/0.5185 | 8/0/12 → 1.0/0.4/0.5714 | 13/351/7 → 0.0357/0.65/0.0677 | 7/1/13 → 0.875/0.35/0.5 |
| 0.60 | 7/0/13 → 1.0/0.35/0.5185 | 7/0/13 → 1.0/0.35/0.5185 | 13/302/7 → 0.0413/0.65/0.0776 | 5/1/15 → 0.8333/0.25/0.3846 |
| 0.70 | 4/0/16 → 1.0/0.2/0.3333 | 2/0/18 → 1.0/0.1/0.1818 | 12/259/8 → 0.0443/0.6/0.0825 | 3/0/17 → 1.0/0.15/0.2609 |

### 训练动态（Ultralytics 自报 val；同一 val，仅诊断，不是本报告主指标）

- **human-only**：fitness-proxy 最优 epoch [9, 10, 11, 12, 13, 14, 15, 16]（P 0.03563 / R 0.45 / mAP50 0.02792 / mAP50-95 0.01021）；epoch 40 最终行 P 0.00083 / R 0.05 / mAP50 6e-05 / mAP50-95 1e-05。
- **human+pseudo**：fitness-proxy 最优 epoch [39, 40]（P 0.61438 / R 0.45 / mAP50 0.54499 / mAP50-95 0.37879）；epoch 40 最终行 P 0.61438 / R 0.45 / mAP50 0.54499 / mAP50-95 0.37879。
- human-only 的 Ultralytics val 曲线在 epoch 9–16 出现唯一明显高峰（mAP50 0.0279 / mAP50-95 0.0102；epoch 1–8 约 0.0005 / 0.0002），epoch 17–32 归零，epoch 33–40 仅 6e-05 / 1e-05；因此 ultralytics 的 best.pt 对应早段瞬时 checkpoint（独立评估 AP50 0.0499），而 last.pt（epoch 40）已崩溃（操作点 TP 0，AP50 0.0013）。pseudo 臂曲线多次波动，epoch 39–40 达到最高（mAP50 0.545），best.pt 与 last.pt 指标相同。注意 best.pt/last.pt 的文件 mtime 都是训练收尾（strip optimizer）时间，不能用来推断保存 epoch；判断依据是 results.csv 与两份权重的独立评估差异。

### 学生是否在 train 上拟合（诊断，不是泛化指标）

- human-only student 在 7 张 train 图 / 16 个确认框上（conf≥0.25；train 另有 7 个未标 missing 忽略）：TP 9，FP 680，FN 7，P 0.0131，R 0.5625，F1 0.0255，mAP50 0.0354。
- human+pseudo student 在 7 张人工 train 图上：TP 8，FP 8，FN 8，P 0.5，R 0.5，F1 0.5，mAP50 0.5838（pseudo 图未计）。
- 探索臂 human+pseudo（V2 伪框 17 图 / 178 框，**pseudo 非人工 GT、不进 val**）：val mAP50 0.5441，P 0.4286，R 0.45，F1 0.439，FP 12（重复 0）；仅探索、混杂因素多，不能替代主学生结论。

## 4. 限制与诚实解读

- Pilot only; small-n single split selected post-hoc after seeing boxes: 4 val images / 20 confirmed boxes (#25=7,#22=5,#45=5,#14=3). No independent or blind test; no independence claim.
- Val images were chosen from the richest human-confirmed images (many boxes, teacher-confirmed count-rich), so COCO baseline difficulty on them is not representative; selection bias is likely optimistic for both detector and student.
- Student best.pt is selected by Ultralytics fitness on the SAME human val labels (optimistic checkpoint selection); last.pt metrics are also reported to expose this. Baselines are fixed COCO weights with no val selection.
- Only explicitly human-confirmed boxes are GT. Final human numbers (lead-relayed 2026-12-19T18:31+08:00): 12 images = 36 confirmed boxes + 15 reported-missing unboxed = 51 human-implied containers; val = 20 confirmed + 4 missing (#22) = 24; train = 16 confirmed + 7 missing (#41=1, #36=6) = 23; excluded #37 = 0 confirmed + 4 missing. Missing unboxed boxes are ignored in P/R/AP and NOT counted as FN; sensitivity recall with reported missing as all-FN is listed separately. Student/baseline detections of those real unboxed containers count as FP, so precision/recall on annotated boxes are noisy and likely pessimistic for #22.
- #36 final user clarification (relayed by lead 2026-12-19 18:31+08:00; a3_bbox_human_confirmations.json updated 2026-12-19 18:24 now records missing_reported=6, status=resolved_with_missing6, pending_user_clarifications=[]): '漏6个' -> confirmed box_id1 + missing6 = GT7, consistent with old GT7; pending cleared. Only explicitly confirmed box_id 1 is used as a box, TRAIN only; the 6 missing unboxed containers are NOT labelled and NOT in box GT/P/R/AP. The training state was built from the 18:04 snapshot; this script does not edit the confirmations JSON (out of write scope) and overlays the final values at render time. Old scene counts are never used as boxes. #37 has zero confirmed boxes and is excluded from train/val entirely.
- COCO baselines are 80-class models restricted to the prior proxy class set {bottle, cup, wine glass}; other COCO container-like classes (e.g. vase) are ignored, so baseline recall may be understated. Student is single-class container trained on human-confirmed examples.
- Object matching is greedy IoU>=0.5 at conf>=0.25 (single operating point); AP50 is 101-point interpolated over post-NMS detections at conf>=0.01. n=20 is tiny; AP/P/R are unstable and not comparable to COCO val mAP.
- Train labels are incomplete where humans reported missing boxes (#41 missing 1, #36 missing 6); unboxed containers in train images are treated as background by the loss. 40 epochs CPU on 7 images / 16 boxes is a tiny fine-tune; seed effects and overfitting are likely.
- Human-only training was unstable (Ultralytics self-reported val): mAP50 peaked transiently around epoch 9-16, then fell to ~0 from epoch 17 on; best.pt caught the early transient, while last.pt (epoch 40) has TP=0 at conf>=0.25. best.pt is selected on the same human val, which is an optimistic selection; the pseudo arm began from the same COCO-s init and ended at epoch 40 as its best. Single seed only; no multi-seed variance estimate.
- Pseudo arm is exploratory: V2 teacher boxes on 17 unconfirmed images (178 boxes) labeled pseudo, never human GT and never in val; teacher proposals include errors (e.g. #37's only proposal was rejected by the human), so pseudo labels are noisy and confounded.
- Weights and datasets live in D:\XHHinfo\tmp\container_supervised_r743 (outside repo). No default/threshold/pipeline/blind change; no git commit.

## 5. 建议

- **status: `negative`；default_change=False；acceptance=False；candidate=False。** 负结果：学生在留出人工框上 mAP50=0.0499，未超过较强 COCO 基线（最高 0.8942）；P/R 见上表。 虽然 recall 更高（0.7 vs COCO-s 0.6），但 FP 493 vs COCO-s 1、P 0.0276 vs 0.9231：属于严重过检（4 图共 507 个预测框、其中 7 个重复框），不能视为改进。不建议把该权重用于默认/上线，也不建议据此调整阈值。
- **明确建议：不采用该学生权重，不改默认、阈值、pipeline 或 blind。** 用户批的“4天加强”包含负结果价值：这次证明 7 图/16 框的 40-epoch CPU 微调（human-only）会严重过检且不稳定；加 17 图/178 个 V2 伪框能明显稳定训练/压低 FP，但 mAP50 仍只有基线的约六成（0.5441 vs 0.8942），不足以替换现有 COCO 基线。
- 判定规则（post-hoc 描述用，非预注册闸门）：mAP50 需超过两个基线中的较高者，且不能以更差的精确率/更多 FP 换来 → 否则记为负结果/过检；即使为候选，也**不是验收，不改默认、阈值、pipeline、blind**。
- 若要继续（仅研究者）：优先扩充**更多独立人工确认图**（尤其非提案富集、非本批来源；先解决 #36/#37/#41/#22 的未标框补标），再考虑从更大数据/冻结主干/更强正则或蒸馏的初始化训练、多随机种子与真正独立 test；先看每图 FP 与漏标敏感性，再谈候选。在此之前不要把该权重当作可用检测器。

## 6. 文件

- 脚本：`scripts/container_supervised_pilot.py`（支持 `--render-only` 从 tmp state 重渲染本报告）
- 报告：`reports/fusion/container_supervised_pilot.json` / `reports/fusion/container_supervised_pilot.md`
- 人工确认输入：`reports/fusion/a3_bbox_human_confirmations.json`、坐标 `reports/fusion/a3_bbox_proposals_v2.json`（sha256 见 json）
- 数据集：`D:\XHHinfo\tmp\container_supervised_r743\dataset`；伪标签臂：`D:\XHHinfo\tmp\container_supervised_r743\dataset_pseudo`
- 学生权重：best.pt=`D:\XHHinfo\tmp\container_supervised_r743\runs\student_human40\weights\best.pt`，last.pt=`D:\XHHinfo\tmp\container_supervised_r743\runs\student_human40\weights\last.pt`；pseudo 臂 best=`D:\XHHinfo\tmp\container_supervised_r743\runs\student_human_pseudo40\weights\best.pt`；均仓外 tmp，不入库

