# 容器监督微调第二轮 pilot2：切块高召回教师伪框 + 人工框（YOLO11s 单类 container，CPU，30 epochs）

**一句话**：负结果：最佳学生 A_best mAP50=0.5719，远低于较强 COCO-s 基线 0.8942（Δ-0.3223）；mAP50 虽略高于上轮学生最佳 0.5441（+0.0278），但精确率/F1/FP 不如上轮 human+pseudo（P 0.4286 vs 0.2917；F1 0.4390 vs 0.4118；FP 12 vs 34），不能视为整体改进；P/R/F1=0.2917/0.7000/0.4118、FP=34（重复 2，4 图共 48 框；COCO-s P 0.9231/FP 1），仍明显过检/未达基线，不采用该学生权重，不改默认/阈值/pipeline/blind。另：optimizer=auto 忽略请求的 lr0，A/B 实际同为 AdamW lr=0.002 的重复跑，lr0=0.001 vs 0.01 对比并未真正执行（见 §2）。

- 生成时间：2026-12-19T19:24:48+08:00；任务：task-82；范围：pilot 第二轮可行性验证，**非验收、非盲测、非独立 test、非默认改动**；权重/数据在仓外 `D:\XHHinfo\tmp\container_supervised_r744`，不入库；无 git commit。
- 结论状态：`negative`；candidate=false；acceptance=false；default_change=false；blind=false。
- 本轮假设：用**更高召回切块教师伪框**（COCO-s `full + tiles2x2` union，conf≥0.25）覆盖更多未确认数值图，叠加人工确认框，看是否比上轮负结果更接近 COCO-s 基线。

## 1. 数据：同 val 20 框 + 切块伪框训练 + 人工框覆盖

- **val（固定不变）**：`#25`(7)+`#22`(5)+`#45`(5)+`#14`(3) = **20 个确认框 / 4 图**；val GT **只用人工确认框**，教师伪框绝不进入 val。人工报 missing 4 个（仅 #22）未标框，不计 FN，另给 sensitivity recall。
- **train 总计 29 图 / 169 框**（框数=人工 16 + 伪框 153 + 背景 0）。
- **人工确认 train**：7 图 / 16 个人工确认框（`#18,#19,#28,#34,#36,#41,#42`）；这些图上**教师伪框全部丢弃，改用人工确认框**（#36 只用 confirmed box_id 1；#19 只有确认 box 2；#41 确认 3 个、missing1 不标）。
- **切块教师伪框**：11 个未确认且 `container_count_gt>0` 的数值图 / **153 个伪框**（来源=`full` + `tiles2x2` per_image_boxes，conf≥0.25，类间 NMS IoU0.5；全 37 图 union 共 193 框，重算与 probe union `pred=193` 一致）；类别统一 `container`，标签来源标记 pseudo，**非人工 GT**。
- **确认背景负例（本轮新增）**：11 个 `container_count_gt=0` 的数值图，其切块教师 union 也是 0 框 → 以空标签计入 train（`confirmed_background_gt0_teacher0`）。这是相对上轮的额外数据协议变化（上轮只用 7 张人工确认 train 图 + 17 张 V2 伪框图），可能独立影响 FP/精确率。
- **排除**：`#37`（0 确认 + 提案被否 + missing4）不进 train/val；`#10/#32/#43` 虽 `gt>0` 但教师 0 框，不用作空标签背景（避免假阴性）；unknown-GT 的 8 图（`#02,#04,#05,#06,#07,#12,#13,#15`）在 tiled probe 无 per_image 框（probe 恰覆盖 37 个数值图），不编造。
- 伪框上限：任务建议“300-600 框”按上限理解；现有切块教师可提供且未确认正图可用的只有 153 框，未复制/填充。

教师 union 核对：full 119 框 + tiles2x2 175 框 → NMS0.5 后 **193**（probe unions.full+tiles2x2 pred=193，match=True）。

### 逐图来源与框数

| 图 | CSV容器数(gt) | 用途/来源 | 教师 full | 教师 tiles2x2 | union | 实际用于标签 | 备注 |
|---|---:|---|---:|---:|---:|---:|---|
| #01 | 8 | tiled_teacher_pseudo | 2 | 2 | 2 | 2 | 伪框(pseudo)，非人工GT |
| #03 | 16 | tiled_teacher_pseudo | 13 | 19 | 19 | 19 | 伪框(pseudo)，非人工GT |
| #08 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #09 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #11 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #14 | 3 | human_confirmed_val | 3 | 4 | 5 | 3 | val人工GT；伪框不入val |
| #16 | 12 | tiled_teacher_pseudo | 9 | 19 | 20 | 20 | 伪框(pseudo)，非人工GT |
| #17 | 10 | tiled_teacher_pseudo | 4 | 3 | 5 | 5 | 伪框(pseudo)，非人工GT |
| #18 | 2 | human_confirmed | 2 | 5 | 5 | 2 | 人工确认框覆盖教师 |
| #19 | 1 | human_confirmed | 0 | 1 | 1 | 1 | 人工确认框覆盖教师 |
| #20 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #21 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #22 | 9 | human_confirmed_val | 4 | 6 | 9 | 5 | val人工GT；伪框不入val |
| #23 | 37 | tiled_teacher_pseudo | 26 | 39 | 39 | 39 | 伪框(pseudo)，非人工GT |
| #24 | 12 | tiled_teacher_pseudo | 13 | 19 | 19 | 19 | 伪框(pseudo)，非人工GT |
| #25 | 7 | human_confirmed_val | 2 | 3 | 4 | 7 | val人工GT；伪框不入val |
| #26 | 5 | tiled_teacher_pseudo | 3 | 4 | 4 | 4 | 伪框(pseudo)，非人工GT |
| #27 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #28 | 2 | human_confirmed | 2 | 3 | 3 | 2 | 人工确认框覆盖教师 |
| #29 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #30 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #31 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #33 | 15 | tiled_teacher_pseudo | 11 | 17 | 17 | 17 | 伪框(pseudo)，非人工GT |
| #34 | 3 | human_confirmed | 2 | 1 | 2 | 3 | 人工确认框覆盖教师 |
| #35 | 55 | tiled_teacher_pseudo | 13 | 19 | 23 | 23 | 伪框(pseudo)，非人工GT |
| #36 | 7 | human_confirmed | 0 | 0 | 0 | 1 | 人工确认框覆盖教师；#36 仅 box1 |
| #38 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #39 | 12 | tiled_teacher_pseudo | 3 | 2 | 3 | 3 | 伪框(pseudo)，非人工GT |
| #40 | 4 | tiled_teacher_pseudo | 0 | 2 | 2 | 2 | 伪框(pseudo)，非人工GT |
| #41 | 4 | human_confirmed | 2 | 0 | 2 | 3 | 人工确认框覆盖教师 |
| #42 | 4 | human_confirmed | 1 | 2 | 2 | 4 | 人工确认框覆盖教师 |
| #44 | 0 | confirmed_background_gt0_teacher0 | 0 | 0 | 0 | 0 | 空标签背景负例 |
| #45 | 5 | human_confirmed_val | 4 | 5 | 7 | 5 | val人工GT；伪框不入val |

被排除/未用的数值图与 unknown-GT 图：
- `#10`：human numeric count>0 but tiled teacher union has 0 boxes; not used as empty-label background (would be false negative)（gt=3, union=0）
- `#32`：human numeric count>0 but tiled teacher union has 0 boxes; not used as empty-label background (would be false negative)（gt=2, union=0）
- `#43`：human numeric count>0 but tiled teacher union has 0 boxes; not used as empty-label background (would be false negative)（gt=3, union=0）
- `#37`：0 confirmed boxes; 4 missing reported; proposal rejected; never used in train or val
- unknown-GT 8 图（`#02,#04,#05,#06,#07,#12,#13,#15`）：`container_count_gt=unknown`，且不在 `a3_coco_s_tiled_probe.json` 的 per_image 键内（无教师框可提取）→ 本轮不用于训练（也没有它们的 tiled 框可跑）。

## 2. 配置与训练

| 项 | A | B |
|---|---|---|
| 初始化 | `D:\XHHinfo\tmp\coco_yolo11s.pt` | 同 |
| 数据 | 同一 dataset（train 29 图/169 框；val 4 图/20 框） | 同 |
| 请求 lr0（写入 args.yaml） | 0.001 | 0.01 |
| 实际 optimizer / lr0 | **AdamW / 0.002（optimizer=auto 忽略了请求 lr0）** | **AdamW / 0.002（同一有效配置）** |
| lrf / mosaic 等 | 默认（lrf=0.01, 常规增广） | 同 |
| epochs / imgsz / batch / seed / deterministic | 30 / 640 / 8 / 0 / True | 30 / 640 / 8 / 0 / True |
| device / workers / amp | CPU / 0 / False | CPU / 0 / False |
| patience / cache / plots | 100（不早停）/ False / False | 同 |

### 重要口径：optimizer=auto 忽略了 lr0，A/B 实际是同一配置的重复跑

- 现象：Ultralytics optimizer='auto' 显式忽略请求的 lr0：请求 A lr0=0.001 / B lr0=0.01，实际两次都选中 AdamW(lr=0.002)；A/B 是同一有效配置的重复跑，不是学习率对比。
- 原因：Ultralytics build_optimizer: if optimizer=='auto': 'ignoring lr0=...' ; nc=1 -> lr_fit=round(0.002*5/(4+nc),6)=0.002; AdamW is chosen when iterations<=10000 (here ~120 iterations). Trainer log line recorded in log_evidence; results.csv lr/pg0 rises from 0.25*lr0=0.0005 during warmup to a max ~0.001802.
- 日志证据：A `optimizer: AdamW(lr=0.002, momentum=0.9) with parameter groups 81 weight(decay=0.0), 88 weight(decay=0.0005), 87 bias(decay=0.0)`；B `optimizer: AdamW(lr=0.002, momentum=0.9) with parameter groups 81 weight(decay=0.0), 88 weight(decay=0.0005), 87 bias(decay=0.0)`。
- results.csv `lr/pg0`：A first=0.0005 → max=0.001802 → final=8.6e-05；B first=0.0005 → max=0.001802 → final=8.6e-05（二者逐行相同）。
- 自报逐 epoch 曲线 A==B：**True**；独立评估指标 A_best==B_best、A_last==B_last：**True**。
- 结论：A/B 只能视为同一配置的两次运行（权重 sha256 不同但所有自报/独立指标逐项相同）；不能当作 lr0=0.001 vs 0.01 的超参比较，也不能当作独立重复实验估计方差。上轮同样使用默认 optimizer=auto（args.yaml 记录 optimizer:auto），故本轮有效优化器与上轮一致；但本轮 30 epochs 且数据扩为 29 图/169 框，仍非单变量对比。

### 训练结果

| 配置 | 用时(s) | best.pt bytes / sha256 | 自报 best 代理 epoch → P/R/mAP50/mAP50-95 | 自报最终行 epoch30 → P/R/mAP50/mAP50-95 |
|---|---:|---|---|---|
| A（请求lr0=0.001；实际AdamW 0.002） | 695.54 | 19175130 / `d24c169a18e41118…` | [1] → 0.3811/0.6000/0.5148/0.2996 | 0.7388/0.3500/0.4948/0.2727 |
| B（请求lr0=0.01；实际AdamW 0.002） | 691.75 | 19175130 / `8ba8fec75fac4cb4…` | [1] → 0.3811/0.6000/0.5148/0.2996 | 0.7388/0.3500/0.4948/0.2727 |

说明：Ultralytics 自报 val 指标用其自身 conf/NMS 协议，且就是同一人工 val，仅作训练动态诊断，不是本报告主指标；best.pt 按同一 val 的 fitness 选择，有乐观选择偏差，故同时报告 last.pt。两配置自报曲线从 epoch1 起逐项相同（best 代理均为 epoch1，自报 mAP50 .5148；最终 epoch30 自报 .4948），独立评估为 best.pt mAP50 .5719 / last.pt .5535（协议不同，不可直接比自报值）；详见 §3。

## 3. 主结果：val 人工 20 框（IoU≥0.5 贪心匹配；P/R/F1 在 conf≥0.25；mAP50=conf≥0.01 后 101 点 AP50）

| 检测器 | TP | FP（其中重复） | FN | P | R | F1 | mAP50 | conf≥0.25 预测框 | conf≥0.01 框 | 最佳F1阈值(conf→F1) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| COCO-s@640 baseline（本轮重算） | 12 | 1（0） | 8 | 0.9231 | 0.6000 | 0.7273 | 0.8942 | 13 | 55 | 0.1→0.8571 |
| YOLO11n@640 baseline（本轮重算） | 13 | 0（0） | 7 | 1.0000 | 0.6500 | 0.7879 | 0.8186 | 13 | 66 | 0.25→0.7879 |
| Student A best.pt（请求lr0=0.001；实际auto→AdamW 0.002） | 14 | 34（2） | 6 | 0.2917 | 0.7000 | 0.4118 | 0.5719 | 48 | 1181 | 0.5→0.6286 |
| Student A last.pt（epoch30） | 4 | 0（0） | 16 | 1.0000 | 0.2000 | 0.3333 | 0.5535 | 4 | 164 | 0.1→0.5714 |
| Student B best.pt（A 的重复跑，同指标） | 14 | 34（2） | 6 | 0.2917 | 0.7000 | 0.4118 | 0.5719 | 48 | 1181 | 0.5→0.6286 |
| Student B last.pt（A 的重复跑，同指标） | 4 | 0（0） | 16 | 1.0000 | 0.2000 | 0.3333 | 0.5535 | 4 | 164 | 0.1→0.5714 |

- 最佳学生（按 mAP50）：**A_best**；vs COCO-s：ΔmAP50=-0.3223，ΔP=-0.6314，ΔR=+0.1000，ΔF1=-0.3155，FP 差 +33。
- 较强基线 mAP50 = 0.8942（COCO-s；上轮参考 0.8942）；上轮学生最佳 = 0.5441（human+pseudo）；本轮学生最佳 = 0.5719。
- vs 上轮 human+pseudo 学生（mAP50 .5441 / P .4286 / R .45 / F1 .439 / FP 12）：ΔmAP50=+0.0278，ΔP=-0.1369，ΔR=+0.2500，ΔF1=-0.0272，FP 差 +22 → **仅 mAP50 略高，P/F1/FP 更差，不构成整体改进**。
- 注：A_best 与 B_best 指标逐项相同（A_last 与 B_last 同）；二者是 optimizer=auto 下的同一有效配置重复跑，不是两个学习率结果（见 §2）。
- 判定规则（预先写定）：仅当最佳学生 mAP50 超过基线且操作点 P≥COCO-s 0.9231、FP≤1 才记候选；否则负结果/混合。**即使候选也不是验收、不改默认。**

### 上轮基线/学生参考（同一协议、同一 val）

| 项 | TP | FP（重复） | FN | P | R | F1 | mAP50 |
|---|---:|---:|---:|---:|---:|---:|---:|
| COCO-s（上轮参考） | 12 | 1（0） | 8 | 0.9231 | 0.6 | 0.7273 | 0.8942 |
| YOLO11n（上轮参考） | 13 | 0（0） | 7 | 1.0 | 0.65 | 0.7879 | 0.8186 |
| 上轮 Student human-only best | 14 | 493（7） | 6 | 0.0276 | 0.7 | 0.0531 | 0.0499 |
| 上轮 Student human+pseudo best | 9 | 12（0） | 11 | 0.4286 | 0.45 | 0.439 | 0.5441 |

基线重算一致性：COCO-s matches_prior=True（重算 TP/FP/FN 12/1/8，mAP50 0.8942）；YOLO11n matches_prior=True（重算 TP/FP/FN 13/0/7，mAP50 0.8186）。
敏感性 recall（把 #22 人工报的 4 个未标框当作全部漏检：tp/(20+4)，仅参考非主指标）：COCO-s 0.5000、YOLO11n 0.5417、A_best 0.5833、A_last 0.1667、B 同 A。

### 逐图（conf≥0.25）

| 模型 | 图 | GT | 预测 | TP | FP(重复) | FN | P | R | 未匹配GT ids |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| COCO-s@640 baseline | #14 | 3 | 3 | 2 | 1（0） | 1 | 0.6667 | 0.6667 | 4 |
| COCO-s@640 baseline | #22 | 5 | 4 | 4 | 0（0） | 1 | 1.0000 | 0.8000 | 5 |
| COCO-s@640 baseline | #25 | 7 | 2 | 2 | 0（0） | 5 | 1.0000 | 0.2857 | 3,4,5,6,7 |
| COCO-s@640 baseline | #45 | 5 | 4 | 4 | 0（0） | 1 | 1.0000 | 0.8000 | 5 |
| YOLO11n@640 baseline | #14 | 3 | 3 | 3 | 0（0） | 0 | 1.0000 | 1.0000 | — |
| YOLO11n@640 baseline | #22 | 5 | 5 | 5 | 0（0） | 0 | 1.0000 | 1.0000 | — |
| YOLO11n@640 baseline | #25 | 7 | 2 | 2 | 0（0） | 5 | 1.0000 | 0.2857 | 3,4,5,6,7 |
| YOLO11n@640 baseline | #45 | 5 | 3 | 3 | 0（0） | 2 | 1.0000 | 0.6000 | 3,5 |
| Student A best.pt | #14 | 3 | 12 | 3 | 9（1） | 0 | 0.2500 | 1.0000 | — |
| Student A best.pt | #22 | 5 | 8 | 4 | 4（1） | 1 | 0.5000 | 0.8000 | 5 |
| Student A best.pt | #25 | 7 | 23 | 6 | 17（0） | 1 | 0.2609 | 0.8571 | 7 |
| Student A best.pt | #45 | 5 | 5 | 1 | 4（0） | 4 | 0.2000 | 0.2000 | 1,2,3,5 |
| Student A last.pt | #14 | 3 | 1 | 1 | 0（0） | 2 | 1.0000 | 0.3333 | 2,4 |
| Student A last.pt | #22 | 5 | 1 | 1 | 0（0） | 4 | 1.0000 | 0.2000 | 1,3,4,5 |
| Student A last.pt | #25 | 7 | 2 | 2 | 0（0） | 5 | 1.0000 | 0.2857 | 2,3,5,6,7 |
| Student A last.pt | #45 | 5 | 0 | 0 | 0（0） | 5 | — | 0.0000 | 1,2,3,4,5 |
| Student B best.pt | #14 | 3 | 12 | 3 | 9（1） | 0 | 0.2500 | 1.0000 | — |
| Student B best.pt | #22 | 5 | 8 | 4 | 4（1） | 1 | 0.5000 | 0.8000 | 5 |
| Student B best.pt | #25 | 7 | 23 | 6 | 17（0） | 1 | 0.2609 | 0.8571 | 7 |
| Student B best.pt | #45 | 5 | 5 | 1 | 4（0） | 4 | 0.2000 | 0.2000 | 1,2,3,5 |
| Student B last.pt | #14 | 3 | 1 | 1 | 0（0） | 2 | 1.0000 | 0.3333 | 2,4 |
| Student B last.pt | #22 | 5 | 1 | 1 | 0（0） | 4 | 1.0000 | 0.2000 | 1,3,4,5 |
| Student B last.pt | #25 | 7 | 2 | 2 | 0（0） | 5 | 1.0000 | 0.2857 | 2,3,5,6,7 |
| Student B last.pt | #45 | 5 | 0 | 0 | 0（0） | 5 | — | 0.0000 | 1,2,3,4,5 |

### 阈值扫描（P/R/F1 @ conf；AP50 不随操作点变）

| conf | COCO-s (TP/FP/FN → P/R/F1) | YOLO11n | A best | A last | B best (=A best) | B last (=A last) |
|---:|---|---|---|---|---|---|
| 0.05 | 19/9/1 → 0.6786/0.9500/0.7917 | 17/12/3 → 0.5862/0.8500/0.6939 | 19/256/1 → 0.0691/0.9500/0.1288 | 10/7/10 → 0.5882/0.5000/0.5405 | 19/256/1 → 0.0691/0.9500/0.1288 | 10/7/10 → 0.5882/0.5000/0.5405 |
| 0.10 | 18/4/2 → 0.8182/0.9000/0.8571 | 14/4/6 → 0.7778/0.7000/0.7368 | 17/122/3 → 0.1223/0.8500/0.2138 | 8/0/12 → 1.0000/0.4000/0.5714 | 17/122/3 → 0.1223/0.8500/0.2138 | 8/0/12 → 1.0000/0.4000/0.5714 |
| 0.15 | 14/2/6 → 0.8750/0.7000/0.7778 | 14/2/6 → 0.8750/0.7000/0.7778 | 16/72/4 → 0.1818/0.8000/0.2963 | 6/0/14 → 1.0000/0.3000/0.4615 | 16/72/4 → 0.1818/0.8000/0.2963 | 6/0/14 → 1.0000/0.3000/0.4615 |
| 0.20 | 13/1/7 → 0.9286/0.6500/0.7647 | 13/1/7 → 0.9286/0.6500/0.7647 | 14/49/6 → 0.2222/0.7000/0.3373 | 4/0/16 → 1.0000/0.2000/0.3333 | 14/49/6 → 0.2222/0.7000/0.3373 | 4/0/16 → 1.0000/0.2000/0.3333 |
| 0.25 | 12/1/8 → 0.9231/0.6000/0.7273 | 13/0/7 → 1.0000/0.6500/0.7879 | 14/34/6 → 0.2917/0.7000/0.4118 | 4/0/16 → 1.0000/0.2000/0.3333 | 14/34/6 → 0.2917/0.7000/0.4118 | 4/0/16 → 1.0000/0.2000/0.3333 |
| 0.30 | 11/1/9 → 0.9167/0.5500/0.6875 | 12/0/8 → 1.0000/0.6000/0.7500 | 14/27/6 → 0.3415/0.7000/0.4590 | 2/0/18 → 1.0000/0.1000/0.1818 | 14/27/6 → 0.3415/0.7000/0.4590 | 2/0/18 → 1.0000/0.1000/0.1818 |
| 0.35 | 10/1/10 → 0.9091/0.5000/0.6452 | 10/0/10 → 1.0000/0.5000/0.6667 | 13/21/7 → 0.3824/0.6500/0.4815 | 1/0/19 → 1.0000/0.0500/0.0952 | 13/21/7 → 0.3824/0.6500/0.4815 | 1/0/19 → 1.0000/0.0500/0.0952 |
| 0.40 | 9/1/11 → 0.9000/0.4500/0.6000 | 9/0/11 → 1.0000/0.4500/0.6207 | 12/12/8 → 0.5000/0.6000/0.5455 | 0/0/20 → —/0.0000/0.0000 | 12/12/8 → 0.5000/0.6000/0.5455 | 0/0/20 → —/0.0000/0.0000 |
| 0.50 | 7/0/13 → 1.0000/0.3500/0.5185 | 8/0/12 → 1.0000/0.4000/0.5714 | 11/4/9 → 0.7333/0.5500/0.6286 | 0/0/20 → —/0.0000/0.0000 | 11/4/9 → 0.7333/0.5500/0.6286 | 0/0/20 → —/0.0000/0.0000 |
| 0.60 | 7/0/13 → 1.0000/0.3500/0.5185 | 7/0/13 → 1.0000/0.3500/0.5185 | 8/3/12 → 0.7273/0.4000/0.5161 | 0/0/20 → —/0.0000/0.0000 | 8/3/12 → 0.7273/0.4000/0.5161 | 0/0/20 → —/0.0000/0.0000 |
| 0.70 | 4/0/16 → 1.0000/0.2000/0.3333 | 2/0/18 → 1.0000/0.1000/0.1818 | 5/3/15 → 0.6250/0.2500/0.3571 | 0/0/20 → —/0.0000/0.0000 | 5/3/15 → 0.6250/0.2500/0.3571 | 0/0/20 → —/0.0000/0.0000 |

## 4. 过检/FP 计数与诊断

| 模型 | conf≥0.25 预测框 | 其中FP | 重复FP | TP | P | conf≥0.01 框 | 逐图预测框 (#14/#22/#25/#45) | 最佳F1点(conf→P/R/F1) |
|---|---:|---:|---:|---:|---:|---:|---|---|
| COCO-s | 13 | 1 | 0 | 12 | 0.9231 | 55 | 3/4/2/4 | 0.1→0.8182/0.9000/0.8571 |
| YOLO11n | 13 | 0 | 0 | 13 | 1.0000 | 66 | 3/5/2/3 | 0.25→1.0000/0.6500/0.7879 |
| A best | 48 | 34 | 2 | 14 | 0.2917 | 1181 | 12/8/23/5 | 0.5→0.7333/0.5500/0.6286 |
| A last | 4 | 0 | 0 | 4 | 1.0000 | 164 | 1/1/2/0 | 0.1→1.0000/0.4000/0.5714 |
| B best | 48 | 34 | 2 | 14 | 0.2917 | 1181 | 12/8/23/5 | 0.5→0.7333/0.5500/0.6286 |
| B last | 4 | 0 | 0 | 4 | 1.0000 | 164 | 1/1/2/0 | 0.1→1.0000/0.4000/0.5714 |

- 过检定义：操作点 conf≥0.25 下，预测框总数 - TP = FP；其中与任一 GT IoU≥0.5 但因 GT 已被更高分预测占用/重复的记为重复 FP。逐图预测框可自行对比 COCO-s（#14/#22/#25/#45 = 3/4/2/4）。
- 本轮过检事实：A_best 在 4 图输出 48 框（conf≥0.25），TP14/FP34（重复2）/FN6，P=0.2917、F1=0.4118；FP 分布 #14=9、#22=4、#25=17、#45=4。把阈值提高到 conf=0.5 时达到最佳 F1：TP11/FP4/FN9 → P=0.7333/R=0.55/F1=0.6286（15 框），仍低于 COCO-s 最佳 F1 .8571（conf0.1：18/4/2，P .8182/R .9/F1 .8571）与 YOLO11n 最佳 F1 .7879。A_last 阈值最佳 F1 .5714（conf0.1：8/0/12，P1.0/R.4）但 AP50 仍仅 .5535。

## 5. 判定与诚实解读

- **状态：`negative`；candidate=false；default_change=False；acceptance=False。** 负结果：最佳学生 A_best mAP50=0.5719，远低于较强 COCO-s 基线 0.8942（Δ-0.3223）；mAP50 虽略高于上轮学生最佳 0.5441（+0.0278），但精确率/F1/FP 不如上轮 human+pseudo（P 0.4286 vs 0.2917；F1 0.4390 vs 0.4118；FP 12 vs 34），不能视为整体改进；P/R/F1=0.2917/0.7000/0.4118、FP=34（重复 2，4 图共 48 框；COCO-s P 0.9231/FP 1），仍明显过检/未达基线，不采用该学生权重，不改默认/阈值/pipeline/blind。另：optimizer=auto 忽略请求的 lr0，A/B 实际同为 AdamW lr=0.002 的重复跑，lr0=0.001 vs 0.01 对比并未真正执行（见 §2）。
- 这是单 seed、小 val（20 框/4 图）、选中富框图、非独立、非盲测的 pilot；`best.pt` 在**同一人工 val** 上按 fitness 选出，存在乐观选择偏差，故同时列出 `last.pt`。mAP50 是本报告 20 框上的 AP50，不可与 COCO val mAP 比较。
- 伪框是 COCO-s 切块教师预测（full+tiles2x2 union），含教师错检/漏检，**不是人工 GT**；人工确认 train 图用人工框覆盖；#36 只确认 box1，missing6 未标；#37 排除。
- 新增的 11 张 gt=0 空标签背景负例是相对上轮的协议变化；本轮 A_best FP=34 反而高于上轮 human+pseudo 的 12（且 epochs 30 vs 40、伪框来源不同），背景负例的独立影响无法从本轮分离，后续需消融。
- **optimizer=auto 口径**：Ultralytics 显式忽略请求的 lr0（A 请求 0.001、B 请求 0.01），实际两次都选 AdamW lr0=0.002；A/B 自报逐 epoch 曲线与独立 val 指标全同，权重文件 sha256 不同但属于同一有效配置的重复跑。有效独立配置=1；lr0=0.001 vs 0.01 的对比**并未真正执行**，不能据此得出 lr 敏感性结论。上轮也使用 auto（实际同族优化器），但仍非单变量对比（30 vs 40 epochs、数据扩为 29 图/169 框且含 11 张背景负例、伪框来源不同）。
- 相对上轮 human+pseudo，首次把伪框换成切块 union 高召回教师并加 11 张零 GT 背景负例：mAP50 仅从 .5441 变到 .5719（+.0278），但 P .4286→.2917、F1 .439→.4118、FP 12→34，**没有整体改善**；不能把本轮当成切块伪框优于 V2 伪框的证据（更多扰动/非单变量）。
- 更多限制见 JSON `limitations`（逐条）。

## 6. 建议

- Do not adopt this student; do not change defaults/thresholds/pipeline/blind. Negative result stands under the pre-stated rule (mAP50 must exceed the stronger baseline without worse precision/FP).
- Do NOT claim the tiled-pseudo direction is validated: mAP50 only edged above round-1 human+pseudo by +0.0278 (0.5719 vs 0.5441) while precision/F1 were worse (0.2917 vs 0.4286; 0.4118 vs 0.439) and FP higher (34 vs 12); it remains far below COCO-s 0.8942/P 0.9231/FP 1. Treat as negative / not an overall improvement.
- Fix the optimizer for any follow-up: optimizer='auto' ignored requested lr0 and made A/B duplicates (both AdamW lr=0.002). Pin optimizer explicitly (e.g. optimizer='AdamW', lr0=0.001 vs optimizer='SGD', lr0=0.01 or another explicit pair) and verify results.csv lr/pg0 before interpreting any lr contrast.
- If continuing research-only: expand independent human-confirmed images (not selected for rich boxes), label missing unboxed boxes, ablate the 11 zero-GT background negatives, try multi-seed and a true held-out test before any candidate claim. per-image FP: A_best = #14 9, #22 4, #25 17, #45 4 FP at conf>=0.25 (48 boxes total across 4 images); best F1 point is conf=0.5 -> TP11/FP4/FN9, P .7333/R .55/F1 .6286, still below COCO-s best F1 .8571 and YOLO11n .7879.

## 7. 文件

- 脚本：`scripts/container_supervised_pilot2.py`（`--prepare` / `--train A|B` / `--evaluate`；evaluate 可重跑重建报告）
- 报告：`reports/fusion/container_supervised_pilot2.json` / `reports/fusion/container_supervised_pilot2.md`
- 数据与权重：`D:\XHHinfo\tmp\container_supervised_r744`；dataset=`D:\XHHinfo\tmp\container_supervised_r744\dataset_tiled_pseudo`
- 基线权重：`D:\XHHinfo\tmp\coco_yolo11s.pt`
- 基线权重：`D:\XHHinfo\projects\lab-safety-agent-v0.1\models\yolo11n.pt`
- Student A（请求lr0=0.001；实际AdamW 0.002）：best=D:\XHHinfo\tmp\container_supervised_r744\runs\student2_A_tiled_human_lr1e-3_e30\weights\best.pt，last=D:\XHHinfo\tmp\container_supervised_r744\runs\student2_A_tiled_human_lr1e-3_e30\weights\last.pt；runs=`D:\XHHinfo\tmp\container_supervised_r744\runs\student2_A_tiled_human_lr1e-3_e30`，log=`D:\XHHinfo\tmp\container_supervised_r744\train_A.log`
- Student B（请求lr0=0.01；实际AdamW 0.002）：best=D:\XHHinfo\tmp\container_supervised_r744\runs\student2_B_tiled_human_lr1e-2_e30\weights\best.pt，last=D:\XHHinfo\tmp\container_supervised_r744\runs\student2_B_tiled_human_lr1e-2_e30\weights\last.pt；runs=`D:\XHHinfo\tmp\container_supervised_r744\runs\student2_B_tiled_human_lr1e-2_e30`，log=`D:\XHHinfo\tmp\container_supervised_r744\train_B.log`

