# r744 热源专项训练 pilot（task-83）：中断恢复与诚实部分报告（r745）

> 生成：2026-12-19T19:56:51+08:00　｜　恢复执行：`heat-recover-r745`（CommandCode）　｜　任务：task-83（原 owner `heat-specialist`；Lead 已改派给 `heat-recover-r745`，rev 3）
> 原始脚本：`scripts/heat_specialist_pilot_r744.py`（未修改）　｜　本报告为 **report-partial**（原 `--stage report` 因缺 eval 摘要失败，由 r745 依据现有产物手工汇总）

## 0. 结论（先看）

- **状态：INCOMPLETE / INTERRUPTED（不完整、训练被打断）。真实热源训练未完成：0/14 epochs，无最终权重，无 A/B 的 A3 指标。** 不采用、不推荐默认、不改 default/threshold/blind。
- **数据准备已完成、可复用**：v13 `heat_core` train 实际 **140 图 / 191 框**（scout 的 260 框/195 图是 train+val+test 全 split 合计；train-only 才是 140/191）；ChemEq25 零下载回加 **+133 图 / +133 框**（全部 alcohol_lamp）；配置 A 540 train / 150 val，配置 B 673 train / 150 val。
- **泄漏检查干净**：A3 43 数值图 vs v13+v3 训练池 21,599 图 → basename 重叠 **0**、SHA256 重叠 **0**、确认近重复 **0**。唯一 dHash≤8 候选 #34（Hamming 6）经尺寸/像素相关性/直方图/目检排除，不构成泄漏；A3 45 行从未进入 train/val，A3 零热源图也未用作负例。
- **训练中断事实**：A/B 于 19:28:43 启动，配置 **yolo11n、epochs=14**（不是 24；脚本默认才 24；args.yaml 与日志头均为 14），AdamW(lr=0.002) 由 optimizer=auto 解析；A 在 epoch 1 train 68/68 (100%) 完成后、val 进度 1/10 时中断；B 在 epoch 1 train 62/85 (72%) 时中断。两者均无 `weights/*.pt`、`results.csv`、`train_*.json`。
- **1-epoch bench（config A）本身已退化**：yolo11s 内部 val mAP50=0.0；yolo11n mAP50=6e-05。r745 在 A3 43 图上快速复评这两个 bench 权重：**43/43 图都输出 max_conf=1.0 的饱和框**，**35/35 零热源图在全部 7 个阈值上均被误报**；yolo11s 每图 300 框（max_det 打满），yolo11n 每图 40–105 框（中位 61）。最佳 F1 仅 **0.001549（s @0.10）/ 0.007485（n @0.50）**；TP≥5/10 且零热源 FP 图≤1 的目标 **0/7 阈值达标**。**这不是有效热源检测器。**
- **TP=10/10、anyhit 8/8、Recall=1.0 是框数饱和假象，不是检测成功**：count 级指标 TP=Σmin(gt,pred)，任何在每张图上喷 ≥gt 个高置信框的退化模型都会得到 TP=10/10，同时 FP 爆炸、35/35 零热源图误报。
- **判定：无热源改善证据；不采用、不改默认/blind；未 git commit/push；数据/默认/blind 未改。** 1-epoch bench 的退化既不能证明 heat specialist 路线可行，也不能当作路线不可行的定论——本轮是未完成、无有效评估。
- **下一步**：仅在用户批准更长 CPU/GPU 运行后，复用现有 prepared 数据，显式指定 optimizer（不要让 auto 忽略 lr0）、设时间/epoch 预算、加断点续训，完成训练后再做 A3 复评（详见 §8）。

## 1. 数据准备（prepare，已完成）

`--stage prepare` 于 2026-12-19 19:17:17–19:17:22 完成（4.5s，`prepare.log`）。

### 1.1 口径校正与 ChemEq25 回加

- scout 报的 v13 heat_core **260 框 / 195 图** 是**全 split 合计**：recount 为 **train 191 框/140 图 + val 38 框/30 图 + test 31 框/25 图 = 260 框/195 图**。本 pilot 不用 val/test 训练，train-only 正例为 **140 图 / 191 框**。
- v13 train 热源逐类框数：alcohol_lamp 154、bunsen_burner 2、heating_mantle 10、hot_plate 11、muffle_furnace 10、oven 2、vacuum_oven 1、water_bath 1（合计 191；非 alcohol_lamp 的 7 类合计仅 **37 框**）。v13 train 全部框数 16,419。
- ChemEq25 回加：v3 train 中 `base_chemeq_*` 的 alcohol_lamp 热源正例 **160 图 / 160 框**；27 图已在 v13 全 split，**133 图 / 133 框**不在 v13 任何 split（且 SHA256 与 v13 train/额外集合无重复）→ 配置 B 新增 **+133 图/+133 框**，全部 alcohol_lamp；跳过：name_in_v13_all_splits 27、sha_in_v13_train 0、no_heat_label 2,978、a3_collision 0。
- A3 数值图 43 = **8 正例图（GT 合计 10；#43 的 gt=3，其余 7 张 gt=1）+ 35 零热源图**；原表 45 行中 #04/#15 的 heat count 空白被排除（这两行同样不进入任何训练/val 池）。

### 1.2 配置 A / B 数据集

| 配置 | 正例来源 | train 正例图/框 | train 负例图（无热源框） | train 总图 | 正例逐类框数（映射→class 0 `heat_source`） | 内部 val |
|---|---|---:|---:|---:|---|---|
| A（`A_heat_core`） | positive = unified_v13_clean_weak2 train heat_core (8 classes -> heat_source) | 140 / 191 | 400 | 540 | {"alcohol_lamp": 154, "bunsen_burner": 2, "heating_mantle": 10, "hot_plate": 11, "muffle_furnace": 10, "oven": 2, "vacuum_oven": 1, "water_bath": 1} | 150（30 正 / 38 框 + 120 零热源负） |
| B（`B_heat_core_plus_chemeq25`） | positive = v13 train heat_core + v3 train ChemEq25 alcohol_lamp images absent from v13 | 273 / 324 | 400 | 673 | {"alcohol_lamp": 287, "bunsen_burner": 2, "heating_mantle": 10, "hot_plate": 11, "muffle_furnace": 10, "oven": 2, "vacuum_oven": 1, "water_bath": 1} | 150（30 正 / 38 框 + 120 零热源负） |

- 配置 A train：140 v13_train 正例 + 400 v13_train_neg 负例 = 540；val：150。
- 配置 B train：140 v13_train 正例 + 400 v13_train_neg 负例 + 133 v3_chemeq25_train_extra 正例 = 673；正例 273 图 / 324 框（alcohol_lamp 287 = 154+133，其余 7 类同 A）；val 同 A 的 150。
- 负例采样：v13 train 中 heat_core 框为空（过滤后）的池 8,206 张（剔除 A3 碰撞后的安全池仍 8,206），seed=0 均匀无放回抽 **400** 张；A/B 共用同一批 400 负例（空 label 文件，控制变量）；**A3 零热源图用作负例数 = 0**。
- 内部 val（v13 val 热源正例 30 图/38 框 + seed 0 抽 120 张 v13 val 零热源负例）**仅用于 best.pt 模型选择**，不是最终泛化指标；最终指标只看 A3 43 图。
- 图像/标签：v13、v3 均为 90 类；热源 8 类索引 {0,6,35,36,46,49,80,87} → class 0 `heat_source`，其余类框全部移除（对单类热源任务为背景）；A/B data.yaml 均为 `names: {0: heat_source}`。

## 2. 泄漏检查（A3 vs 训练池）

- 对照池：v13 train 8,346 图 + v3 train 13,253 图 = **21,599 张**（全量 SHA256 + 64-bit dHash 指纹，`fingerprints_train_pool.json`）；另对 v13 全 split 11,440 图、v3 全 split 17,327 图做 basename 检查；A3 指纹 43 图 `fingerprints_a3.json`；不可读指纹 0。
- 结果：basename 重叠 **train 0 / all-splits 0**；SHA256 重叠 **0**；**a3_images_in_training 0**；**confirmed_near_duplicates 0**；**a3_zero_heat_images_used_as_negatives 0**。
- dHash（43 张 A3 图各自最近邻）：min Hamming **6**、max 18；≤4 共 0 张；**≤8 共 1 张**；≤12 共 10 张；确认同场景 0、排除巧合 1。唯一 ≤8 候选：
  - **#34**（`ehs_034_shu_2023_06_p03_003.jpeg`，正例 gt=1）最近邻 `base_ctg_23_1791152855.jpg`（v13 train），Hamming=6；尺寸 951×474 vs 409×409，aspect 2.0063 vs 1.0000，gray32 corr **0.4145**，rgb32 MAE **53.19**/255，rgb32 corr **0.3980**，rgb_hist16 intersection mean **0.6439** → `same_scene_screen=false`；经像素指标+目检（`leak_pair_34.png`）判定为感知哈希巧合碰撞，**不构成近重复泄漏**。
- A3 排除策略：A3 45 行（43 数值 + 2 空白）按 basename+SHA256 从**每个** train/val 池排除；A3 零/正例图从未用于训练或模型选择。
- 边界：以上是精确/近重复层泄漏检查，不等于对语义/领域相似性的保证；A3 仍是小样本、单用户标注、非盲 post-hoc dev。

## 3. 真实训练尝试 A / B（epochs=14，epoch 1 被 DSH 崩溃打断）

| 配置 | 中断时进度 | 日志最后写入 | 完成 epochs | 权重 / results.csv / train_json |
|---|---|---|---:|---|
| A（`runs/A_heat_core`） | epoch **1/14**：train **68/68（100%）**，耗时 3:52；随后 val 启动，最后一行 **1/10（10%）**，4.7s/it | 2026-12-19T19:32:46+08:00 | **0** | 均无（目录仅 `args.yaml` + 空 `weights/`） |
| B（`runs/B_heat_core_plus_chemeq25`） | epoch **1/14**：train **62/85（72%）**，耗时 3:31，2.7s/it；val 尚未开始 | 2026-12-19T19:32:45+08:00 | **0** | 均无（目录仅 `args.yaml` + 空 `weights/`） |

- 启动：19:28:43 两端同时启动（console header）；初始化权重 `D:\XHHinfo\projects\lab-safety-agent-v0.1\models\yolo11n.pt`（A/B 都是 yolo11n fallback，不是 yolo11s / `tmp\coco_yolo11s.pt`）；`epochs=14, batch=8, imgsz=640, device=cpu, seed=0, deterministic=true, threads=12, workers=2, close_mosaic=4, patience=6, amp=false, cache=false`；Transferred 493/499 pretrained items。
- 优化器：`optimizer=auto`，日志明确写 `'optimizer=auto' found, ignoring 'lr0=0.001' ...`，实际解析为 **AdamW(lr=0.002, momentum=0.9)**。数据集扫描：A 540 图（400 backgrounds）0 corrupt；B 673 图（400 backgrounds）0 corrupt；val 150 图（120 backgrounds）0 corrupt。
- **epochs 口径更正**：脚本 argparse 默认 `--epochs 24`，但本次实际启动的 A/B 的 `args.yaml` 与 UTF-16 日志头均写 **epochs: 14**（`Starting training for 14 epochs...`）。未有实际 24-epoch 运行产物；报告按 **14** 记录。
- 中断性质：两份 console 日志都在进度条中途戛然而止；无 Traceback / Error / KeyboardInterrupt / early stopping / Results saved。目录创建于 19:28:48/19:28:51，最后写入 19:32:46/45；恢复时（19:42）无 heat/train 相关进程。外部 DSH 崩溃是工作解释，日志本身无异常栈。
- 原 `--stage report --overwrite` 报 `FileNotFoundError: no eval summaries; run --stage eval first`，原因正是没有 A/B 训练产出的 `eval_A.json`/`eval_B.json`；r745 未重跑 report_stage，改为按证据写本部分报告。
- 缺失交付：`runs/A_heat_core/results.csv`、`runs/A_heat_core/weights/*.pt`、`runs/B_heat_core_plus_chemeq25/results.csv`、`runs/B_heat_core_plus_chemeq25/weights/*.pt`、`train_A.json`/`train_B.json`、`eval_A.json`/`eval_B.json`、`weights/heat_specialist_A_best.pt`。

## 4. 已完成的 1-epoch bench（config A；yolo11s / yolo11n）

| run | 初始化权重 | epochs | wall | 内部 val（P / R / mAP50 / mAP50-95） | val cls_loss / dfl_loss | 权重 `best.pt` |
|---|---|---:|---:|---|---|---|
| bench_A yolo11s | `tmp\coco_yolo11s.pt` | 1 | 276.2s | 0.0 / 0.0 / **0.0** / 0.0 | 8.60573e+06 / 2697.3 | `runs/bench_A/weights/best.pt`（19,147,482 B） |
| bench_n_A yolo11n | `models\yolo11n.pt` | 1 | 138.9s | 0.00038 / 0.10526 / **6e-05** / 2e-05 | 800010 / 28277.8 | `runs/bench_n_A/weights/best.pt`（5,478,810 B） |

- 这两个 bench 是在真实 A/B 训练前跑的 **1-epoch wall-clock / sanity 探针**（`bench_A.log`、`bench_n_A.log`、`results.csv` 齐全）；**不是**最终 14-epoch 结果，也不是有效热源检测器。内部 val 已经近零（s mAP50=0.0；n mAP50=6e-05，R=0.10526 但 P=0.00038），val cls/dfl loss 数值极大，呈退化。
- 两份 bench summary 的 `best_pt_stable_copy` 都指向 `tmp\heat_specialist_r744\weights\heat_specialist_A_best.pt`，但 `weights/` 目前为空（该 stable copy 不存在）；真实权重只在 `runs/bench_A/weights/best.pt` 与 `runs/bench_n_A/weights/best.pt`，r745 复评用的就是这两份。

## 5. r745 在 A3 43 图上的快速复评（仅 1-epoch bench 权重）

- 设置：43 张 A3 数值图（8 正 / 35 零，GT 合计 10）；count-level 指标，无 heat bbox IoU GT；`imgsz=640`，单次 `predict(conf=0.01, iou=0.7, max_det=300)` 后按阈值扫 `{0.10,0.15,0.20,0.25,0.30,0.40,0.50}`；CPU，threads=12。目标：**TP≥5/10 且零热源 FP 图≤1**。
- 运行：项目 `.venv\Scripts\python.exe`（torch 2.15.0+cpu / ultralytics 8.4.226；DSH bundled python 无 torch）；只有 eval，无训练。两次耗时：yolo11s **4.3s**（日志 19:48:03→07），yolo11n **2.2s**（19:48:01→03）。
- 结果落盘：`eval_bench_A.json` / `eval_bench_A_raw_predictions.json`、`eval_bench_n_A.json` / `eval_bench_n_A_raw_predictions.json`，日志 `eval_bench_A_r745.log`、`eval_bench_n_A_r745.log`。eval_stage 默认写 `eval_A.json`（克隆用），r745 每次立即另存为 `eval_bench_*` 后**已删除通用 `eval_A.json`/备份**，避免它被下游/`--stage report` 误当作“最终 config A 的 eval”（最终 A/B 训练并无权重与 eval）。
- 既有 `eval_bench_n_A.log`（19:30:52–19:31:01）曾记录 `best_f1=0.007485@0.5`、`target_met=False`、`wall=8.6s`，与 r745 复跑一致（wall 2.2s，冷启动/线程差异）；当时未留下 eval json，r745 已重跑并补落盘。

### 5.1 conf sweep 明细

| 权重 | conf | TP | FP | FN | P | R | F1 | anyhit/8 | 零热源 FP 图/35 | 零热源 FP 框 | 达标 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| yolo11s bench_A | 0.10 | 10 | 12890 | 0 | 0.000775 | 1.000 | **0.001549** | 8/8 | **35/35** | 10500 | 否 |
| yolo11s bench_A | 0.15 | 10 | 12890 | 0 | 0.000775 | 1.000 | **0.001549** | 8/8 | **35/35** | 10500 | 否 |
| yolo11s bench_A | 0.20 | 10 | 12890 | 0 | 0.000775 | 1.000 | **0.001549** | 8/8 | **35/35** | 10500 | 否 |
| yolo11s bench_A | 0.25 | 10 | 12890 | 0 | 0.000775 | 1.000 | **0.001549** | 8/8 | **35/35** | 10500 | 否 |
| yolo11s bench_A | 0.30 | 10 | 12890 | 0 | 0.000775 | 1.000 | **0.001549** | 8/8 | **35/35** | 10500 | 否 |
| yolo11s bench_A | 0.40 | 10 | 12890 | 0 | 0.000775 | 1.000 | **0.001549** | 8/8 | **35/35** | 10500 | 否 |
| yolo11s bench_A | 0.50 | 10 | 12890 | 0 | 0.000775 | 1.000 | **0.001549** | 8/8 | **35/35** | 10500 | 否 |
| yolo11n bench_n_A | 0.10 | 10 | 2657 | 0 | 0.003750 | 1.000 | **0.007471** | 8/8 | **35/35** | 2166 | 否 |
| yolo11n bench_n_A | 0.15 | 10 | 2656 | 0 | 0.003751 | 1.000 | **0.007474** | 8/8 | **35/35** | 2165 | 否 |
| yolo11n bench_n_A | 0.20 | 10 | 2656 | 0 | 0.003751 | 1.000 | **0.007474** | 8/8 | **35/35** | 2165 | 否 |
| yolo11n bench_n_A | 0.25 | 10 | 2656 | 0 | 0.003751 | 1.000 | **0.007474** | 8/8 | **35/35** | 2165 | 否 |
| yolo11n bench_n_A | 0.30 | 10 | 2656 | 0 | 0.003751 | 1.000 | **0.007474** | 8/8 | **35/35** | 2165 | 否 |
| yolo11n bench_n_A | 0.40 | 10 | 2654 | 0 | 0.003754 | 1.000 | **0.007479** | 8/8 | **35/35** | 2163 | 否 |
| yolo11n bench_n_A | 0.50 | 10 | 2652 | 0 | 0.003757 | 1.000 | **0.007485** | 8/8 | **35/35** | 2163 | 否 |

### 5.2 为什么这是“退化输出”，不是检测成功

- **yolo11s：** 43/43 张图每张恰输出 **300 框（max_det 上限打满）**；每张图的 max_conf 都是 **1.0**（阈值 0.10–0.50 全部保留 300 框）；conf≥0.01 总框数 12,900 = 300×43；零热源 35/35 图全部误报（10,500 框）；FP=12,890、P=0.000775、F1=0.001549，所有 7 个 conf 数值完全相同。
- **yolo11n：** 43/43 张图都有输出，每图 40–105 框（中位 61），conf≥0.01 共 2,678 框；每张图 max_conf 都是 **1.0**；conf≥0.50 仍保留 2,662 框；零热源 35/35 图全部误报（2,163 框）；FP=2,652、P=0.003757、F1=0.007485 @0.50；@0.10 时 FP=2,657、P=0.003750、F1=0.007471。
- **指标假象：** 脚本的 count 级定义 TP=Σmin(gt,pred)，所以“每图喷 ≥gt 个高置信框”必得 TP=10/10、R=1.0、anyhit 8/8，但 FP 同步爆炸、零热源 35/35 图全被误报。**TP=10、anyhit=8/8 不能读作检出 10 个热源/8 张全命中。**
- **达标情况：** 两权重在 7 个阈值下 `meets_target` 全为 False，`meets_target_confs=[]`，`target_met_any_conf=False`；最佳 F1 分别 0.001549（s @0.10）、0.007485（n @0.50）。→ **不是有效热源检测器，无改善证据；不采用。**
- 阈值扫描仅限预声明的 0.10–0.50；不在 A3 dev 上做阈值外的事后调参去凑指标。即使提高阈值，也需先有非退化的训练权重。

## 6. 最终判定（verdict）

| 项 | 值 |
|---|---|
| verdict code | **`INCOMPLETE_ABORTED_NO_VALID_HEAT_DETECTOR`** |
| 训练完成？ | **否**（A/B 均 0/14 epochs；中断于 epoch 1；无最终权重） |
| 有 A/B 最终权重 / A3 指标？ | **否** |
| 1-epoch bench 是有效检测器？ | **否**（退化饱和输出；35/35 零热源误报；0/7 阈值达标） |
| 热源改善证据？ | **无**（训练未完成，且仅有 1-epoch 退化 bench） |
| 推荐采用 / 改默认？ | **否**（`recommended_for_default=false`, `adopt=false`） |
| 改了 data / default / threshold / blind？ | **否** |
| git commit/push？ | **否** |
| 1-epoch bench 结论的边界 | 退化只说明 1 epoch 远未训练好；**既不能证明路线可行，也不能当作路线不可行的定论** |

> 对用户/决策者的一句话：**热源专项这次没跑完，不能采用，也不能声称变好；目前没有任何可用的热源权重或 A3 指标。** 若要继续，需要用户批准更长 CPU/GPU 训练。

## 7. 限制与注意

- Training was interrupted externally during epoch 1; logs contain no traceback. 0/14 epochs completed for A and B, so no final weights or final metrics exist. No claim is made that training completed.
- The interrupted A/B runs were configured for 14 epochs (args.yaml + log header); the script argparse default is 24. The brief's '24 epochs' does not match the actual artifacts; this report uses 14.
- A/B runs used yolo11n fallback (not yolo11s). GPU was not used; CPU threads=12; A train epoch 1 took ~3:52 and B was at 72% after 3:31.
- 1-epoch bench weights are not a test of the method's ceiling: they are underfit/degenerate and their internal val mAP50 is 0.0 (s) / 6e-05 (n). They cannot support either a positive or a negative conclusion about the heat specialist route.
- A3 metrics are count-level only (no bbox/IoU GT for heat), single-user labels, 43 numeric images (8 positive / GT 10, 35 zero), post-hoc dev, non-blind, not acceptance. 2 rows (#04/#15) are blank-count excluded.
- Both 1-epoch bench models emit boxes on every image at max-confidence 1.0; the yolo11s model hits max_det=300 on all 43 images at every sweep threshold 0.10–0.50. TP=10/anyhit=8/8 are artifacts of box-count saturation; 35/35 zero-heat images are falsely flagged at every threshold. The sweep only covers 0.10–0.50; no post-hoc threshold search beyond the pre-declared sweep was done (would not rescue precision ~0.1–0.4%).
- Data imbalance: v13 heat_core train is 191 boxes/140 images, with 154 alcohol_lamp boxes and only 37 boxes across the other 7 classes; B adds 133 alcohol_lamp only (287/324 boxes are alcohol_lamp). Pilot cannot claim robust rare-class heat detection. A3 positive #43 has gt=3; only 8 positive images.
- Leak check covers exact bytes, basename, and 64-bit dHash near-duplicates against the 21,599-image train pool (plus basename against all splits), and excludes A3 from train/val; it is not a guarantee against broader semantic/domain similarity. A3 zero-heat images were never used as negatives (400 negatives from v13 train pool).
- Both bench summaries claim a stable copy at weights/heat_specialist_A_best.pt that does not exist (weights/ is empty); real bench weights remain under runs/bench_A and runs/bench_n_A.
- r745 did not patch scripts/heat_specialist_pilot_r744.py and did not rerun training; report generated from artifacts via a tmp helper. No data/default/blind changes, no git commit/push.

## 8. 下一步（仅在用户批准更长 CPU/GPU 运行后执行；本轮不自动启动）

1. Only after explicit user approval for a longer CPU or GPU run: reuse the prepared datasets as-is (A_heat_core: 540 train/150 val; B_heat_core_plus_chemeq25: 673 train/150 val) and keep the A3 exclusion policy; no re-prepare needed.
2. Run the real training with an explicit optimizer instead of optimizer=auto ignoring lr0: e.g. --optimizer AdamW --lr0 0.001 (or SGD with explicit lr0), seed 0, imgsz 640, batch 8; prefer yolo11s (tmp\coco_yolo11s.pt) if GPU or a longer CPU budget is approved, otherwise yolo11n. Set a hard time/epoch budget below the approved limit (e.g. short pilot first: 6–10 epochs, then extend only if epoch-1 val is non-degenerate).
3. Make training crash-safe before relaunching: add per-epoch checkpoint saving/resume (or save_period) and a time cap to the train stage, run as a managed background job, and verify results.csv/weights after each epoch so a DSH crash cannot lose all progress again.
4. Sanity gate before trusting any metric: after epoch 1, check internal val mAP50/P/R and confidence distribution. Stop early if it stays ~0 with saturated all-image boxes; do not extend a degenerate run. After completion, run --stage eval --config A|B and require TP>=5/10, zero-heat FP images<=1, and sane precision/box volume (add a degenerate-output guard: e.g. reject if 35/35 zero images flagged or hundreds of boxes/image).
5. Only a completed, non-degenerate run evaluated on A3 supports a next decision; before any default promotion, pre-register an independent blind/holdout heat eval and add human bbox GT (or >=30 new positive images) to move from count-level pilot to IoU/mAP. Do not tune thresholds on the A3 43 dev images again.
6. Data follow-up if approved later: oversample/augment the 7 non-alcohol-lamp classes (37 boxes) or add real photos; audit ChemEq25 label quality before merging; ISFire-4 only as a separate flame/smoke specialist after format/license check (not trained here).
7. If the user does not approve a longer run: leave heat specialist as INCOMPLETE; do not adopt, do not change defaults/thresholds/blind, and do not claim heat improvement or a method-level negative result.

## 9. 产物与证据路径

| 产物 | 路径 |
|---|---|
| 本报告 JSON / MD | `reports/fusion/heat_specialist_pilot_r744.json` / `reports/fusion/heat_specialist_pilot_r744.md` |
| 数据准备 | `D:\XHHinfo\tmp\heat_specialist_r744\prepare.json`（56 KB，含 counts/leak/negatives） / `prepare.log` |
| 指纹 / 泄漏目检 | `fingerprints_a3.json`、`fingerprints_train_pool.json`（5.1 MB）、`leak_pair_34.png` |
| 训练日志 A/B（UTF-16） | `train_A_console.log`（30,302 B，19:32:46）、`train_B_console.log`（51,930 B，19:32:45） |
| 训练参数 | `runs/A_heat_core/args.yaml`、`runs/B_heat_core_plus_chemeq25/args.yaml` |
| 1-epoch bench 摘要/日志 | `bench_A_yolo11s_1epoch_summary.json`、`bench_n_A_yolo11n_1epoch_summary.json`、`bench_A.log`、`bench_n_A.log`、`runs/bench_{A,n_A}/results.csv` |
| 1-epoch bench 权重（实际可读） | `runs/bench_A/weights/best.pt`（19,147,482 B）、`runs/bench_n_A/weights/best.pt`（5,478,810 B） |
| A3 复评摘要 | `eval_bench_A.json`、`eval_bench_n_A.json`（含 per_image 明细）、`eval_bench_*_raw_predictions.json` |
| A3 复评日志 | `eval_bench_A_r745.log`、`eval_bench_n_A_r745.log`；旧记录 `eval_bench_n_A.log` |
| 原始脚本（未修改） | `scripts/heat_specialist_pilot_r744.py`（73,440 B） |

---

r745 合规声明：未改 data/default/blind；未改脚本；未 git commit/push；未重训（无 >2min CPU 训练）。仅新增上述报告与 tmp 复评产物。
task 归属备注：task-83 已由 Lead 改派给 `heat-recover-r745`（rev 3）；r745 已交付本报告并标记 complete。r745 最初在 rev 2 的 claim 曾被拒（当时 owner 为 `heat-specialist`），特此留痕。
