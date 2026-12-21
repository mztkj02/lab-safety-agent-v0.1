# ① 专用数据集 / 模型路线：CTG2.0 微调 YOLO11s（r817，2026-12-21 01:50）

> 范围：只写 `reports/fusion/resident_optimizer/special_model/`；未 commit。
> 任务：DSH 崩溃后续训 CTG2.0 单类容器检测（epoch 6→15），在 pilot15 GT（`data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json`，15 图 / 71 个 `container` 框）上评测。

## 0. 结论（TL;DR）

- **续训完成**：从 `last.pt`（epoch 5）resume，epoch 6→15 全部跑完，退出码 0；`resume_ctg2_yolo11s_640.log` 566,882 B。**best = epoch 15**（val mAP50 .8874 / mAP50-95 .7265）。
- **pilot15 容器 AP50（r805 协议）**：640 下 **epoch5 .1531 → epoch10 .1838 → epoch15/best .2517**（TP 47/71，preds 2242）。**标准 640 口径最佳 .2517**；放宽到 960 推理得 **.3078**（TP 48/71，preds 1947），仍**远低于** COCO YOLO26l .5210、GDINO-tiny .5334、COCO top5 融合 .5665。
- **判断：不作为多路融合的正式本地源**。单模型差距 21–27 AP 点；补漏探针仅 3/71 个 GT 是 COCO 26l 漏而 CTG2 命中的。仅 `ens_top5+CTG2(640) unionNMS55` 得 **.5733**（较 .5665 **+0.68pt**，TP 58→59，但 preds 981→1953 翻倍；同集选参、探索性），最多列为**可选低权重实验源**，不建议进默认融合。
- **原因判断（推断）**：CTG2.0 是透明玻璃器皿的细长**相界面**分割数据，转成单类包围框后只学到"玻璃容器"；pilot15 是真实 EHS 场景（不透明试剂瓶/杯子/杂物，15 图 71 框），域差大。其 val mAP50 .887 与 pilot15 .252 的反差即证据（非训练未收敛）。
- **License/作者基线**：数据 **AFL-3.0**（Zenodo 21451321）；官方 LGA-RCM-YOLO 权重/结果 Zenodo 21455503 为 **CC-BY-4.0**，代码仓库 LICENSE 为 GPLv3 文本而 README/Zenodo 称 AGPL-3.0（沿用旧笔记，复用源码前找作者确认）。论文称 CTG2.0 上 **84.4% AP@0.5 / 58.43% AP@0.5-0.95**（比 YOLO11m-seg 基线 +6.42 / +8.75）；作者 `results.csv` epoch200 实为 box mAP50 .86334 / .76405、mask mAP50 .85485 / .70085。作者 best.pt 零样本跑 pilot15 只有 vessels-only AP50 **.1434 @640 / .1729 @768**（全部类别并集 .1259 / .1510），与"专用数据集不迁移 pilot15"一致。

## 1. 数据与类别映射（已核对脚本 + stats）

- 源：`D:\XHHinfo\datasets\lab-yolo\raw\ctg2\CTG2.0`（train 3028 / val 729 图，无 test；30 类 YOLO 多边形分割标签）。
- 转换脚本：`build_ctg_det.py` → `D:\XHHinfo\datasets\ctg2_r813\det`。
  - **23 个玻璃器皿类 → class 0 `container`**（多边形顶点 min/max → 轴对齐框，clamp [0,1]）。
  - **排除 7 类**：`cork`(5)、5 个相界面 `gas_liquid_interface`(9)、`gas_solid_interface`(10)、`liquid_liquid_interface`(12)、`liquid_solid_interface`(13)、`solid_solid_interface`(23)、`label`(11)。
  - 无器皿框的图丢弃：train 23 张、val 5 张 → **train 3005 图 / 8798 框；val 724 图 / 2341 框**。`data.yaml` 仅 `0: container`。
- 论文口径是"23 glassware categories + five multiphase interfaces + cork/label = 30"；Zenodo 描述里的"22 types of glass containers ... four auxiliary categories"与逐 ID 统计略有出入，**以 `build_ctg_det.py` 的 30 类清单与实际标签为准**。

## 2. 续训过程与结果

- 崩溃时状态：`runs/ctg2_yolo11s_640/` 已到 epoch 5（results.csv 5 行；`last.pt`/`best.pt` 均为 01:17:08 的 epoch5 权重），resume 日志在"Starting training for 15 epochs"后中断。
- 续训：`D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe resume_ctg2_det.py`（ultralytics `model.train(resume=True)`，从 `runs/.../weights/last.pt` 自动接 epoch 6→15），输出 `resume_ctg2_yolo11s_640.log`；结束后进程退出码 **0**。
- 训练配置（resume 沿用）：imgsz 640、batch 16、AdamW（resume 后 lr0 .002 起余弦衰减）、mosaic 1.0/close_mosaic 3、seed 0、workers 0、val 724 图；RTX 5070 Laptop 8G。
- 同时用 `watch_snapshot.py` 在 epoch 10 / 15 完成时拷了 `last.pt`：`snapshots/ep10_last.pt`、`snapshots/ep15_last.pt`（后者 SHA256 与最终 `last.pt` 一致）。

### 2.1 CTG2.0 自有 val（逐 epoch，`runs/ctg2_yolo11s_640/results.csv`）

| epoch | P | R | mAP50 | mAP50-95 | 备注 |
|---:|---:|---:|---:|---:|---|
| 5 | .7767 | .5882 | .6878 | .4683 | 崩溃前最后一轮（`snapshots/best_ep5.pt`） |
| 6 | .8005 | .6720 | .7661 | .5431 | 续训首轮（time 从 0 重计） |
| 10 | .8561 | .7881 | .8605 | .6650 | `snapshots/ep10_last.pt` |
| 15 | .8846 | .8197 | **.8874** | **.7265** | 最终 / **best**（epoch 14 .8845 次之） |

### 2.2 pilot15 GT 评测（同一 r805 协议：conf≥.001、NMS IoU .7、max_det 300、类无关贪心 IoU≥.5、全点 AP50）

`eval_ctg2_finetune.py`，GT = 15 图 / 71 个 container，单类预测全部记 `container`：

| 权重 / 设置 | imgsz | TTA | AP50 | TP/71 | preds | 文件 |
|---|---:|---|---:|---:|---:|---|
| epoch 5 (`snapshots/best_ep5.pt`) | 640 | – | .1531 | 46 | 3783 | `results/ft_ep5_640.json`（早先已跑） |
| epoch 10 (`snapshots/ep10_last.pt`) | 640 | – | .1838 | 46 | 3229 | `results/ft_ep10_640.json` |
| **epoch 15 / best** (`runs/.../weights/best.pt`) | **640** | – | **.2517** | **47** | 2242 | `results/ft_best_ep15_640.json` |
| epoch 15 / last (`snapshots/ep15_last.pt`) | 640 | – | .2517 | 47 | 2242 | `results/ft_ep15_640.json`（与 best 一致） |
| best | 960 | – | **.3078** | 48 | 1947 | `results/ft_best_ep15_960.json` |
| best | 1280 | – | .2644 | 44 | 2167 | `results/ft_best_ep15_1280.json` |
| best | 640 | ✓ | .2721 | 50 | 3126 | `results/ft_best_ep15_640_tta.json` |
| best | 960 | ✓ | .2922 | 53 | 3001 | `results/ft_best_ep15_960_tta.json` |

- **按与基线一致的 640 口径报 `.2517`**；全扫描里最好的 `.3078`（960 推理），也没到基线一半。
- 阈值观察（best@640）：conf≥.25 时 P .4419 / R .2676（43 preds）；conf≥.5 时 P .6667 / R .1972（21 preds）；低分框极多（conf≥.001 时 2242 框，P .0210），排序质量差。
- 参考（同 GT / 同协议）：`coco_yolo26l_core5_640` AP50 **.5210**（TP 55，preds 777）；`gdino_tiny_short_800` **.5334**（TP 60，preds 4415）；`ens_top5_WBF_max_iou50` **.5665**（TP 58，preds 981）。

### 2.3 补漏 / 融合探针（`fusion_probe_ctg2.py` → `results/ctg2_fusion_probe.json`）

只读现成 preds，无重新推理；全部为 pilot15 同集探索性结果（未在独立集验证）：

- CTG2 独有补漏：best@640 TP 47 中，**3 个** GT 是 COCO26l 漏的（`commons_092:12`, `extheat_013:0`, `extheat_015:0`）；相对 `ens_top5` 只多 **1 个**。960 版本同为 3 / 1。
- `COCO26l + CTG2(640)` union-NMS：最好 **.5551**（iou .50，CTG2 权重 0.5；TP 55，preds 1473）——比 COCO26l 单模型 .5210 高，但仍低于 `ens_top5` .5665，且 preds 近翻倍。
- `ens_top5 + CTG2(640)` union-NMS(iou .55) = **.5733**（TP 59，preds 1953），较 .5665 **+0.68pt**；`ens_top5 + CTG2(960)` .5658（无增益）。WBF 组合大多数**掉点**（最好 ens+ctg960 WBF_avg_iou60 .5414）。
- 结论：不能作为主源；只保留"可选、低权重、实验性补漏源"的资格，且 +0.68pt 来自同一 pilot15 上的网格挑选、preds 翻倍，**不足以写进默认融合**。

## 3. License / 作者基线（沿用 `D:\XHHinfo\datasets\lab-yolo\notes\ctg_heinsight.md` + Zenodo/论文核对）

- **CTG2.0 数据**：Zenodo [21451321](https://zenodo.org/records/21451321)，v1.0，2026-07-20，**Academic Free License v3.0 (AFL-3.0)**；作者 Mingyue Li（重庆理工大学化学化工学院）。归档 3,757 图、30 类、无 test、无 data.yaml；4 条标注异常（3 条坐标越界、1 条框式标注混入）。AFL-3.0 允许商用/再分发但含署名与专利授权等条款，再分发需保留声明。
- **官方模型/结果**：Zenodo [21455503](https://zenodo.org/records/21455503)，**CC-BY-4.0**；源码仓库 `lanshanlana/LGA-RCM-YOLO`，README/Zenodo 标 AGPL-3.0、仓库 LICENSE 文件实为 GPLv3 文本（文档不一致）。本路线未使用官方源码/权重做训练，只把官方 `best.pt` 当对照（隔离的 8.3.227 环境）。
- **论文基线**：arXiv 2603.10782 "Phase-Interface Instance Segmentation as a Visual Sensor for Laboratory Process Monitoring"（Mingyue Li, Xin Yang, …, Hao Zhang）：LGA-RCM-YOLO 在 CTG2.0 上 **84.4% AP@0.5 / 58.43% AP@0.5-0.95**，较 YOLO11m-seg +6.42 / +8.75 AP，13.67 FPS（RTX 3060）。
- **作者 `results.csv`（200 epoch）**：box P .91759 / R .79522 / mAP50 .86334 / mAP50-95 .76405；mask P .91427 / R .79263 / mAP50 .85485 / mAP50-95 .70085。
- **作者 best.pt 零样本到 pilot15**（`eval_ctg2_author.py`，类无关、按器皿类过滤）：vessels-only AP50 **.1434 @640**（TP 14，preds 53）、**.1729 @768**（TP 14，preds 46）；全部类别并集 .1259 / .1510。→ 专用域模型直接迁移同样很差。

## 4. 产物 / 复现

本目录关键文件（权重均已校验可加载并完成推理）：

- **`snapshots/best_ep15.pt`**（= `runs/ctg2_yolo11s_640/weights/best.pt`，19,149,402 B，SHA256 `579F3E5883EFDEBE…`）← 若引用"最佳 CTG2 权重"用这个稳定副本。
- `runs/ctg2_yolo11s_640/weights/{best,last}.pt`；`snapshots/{best_ep5.pt, ep10_last.pt, ep15_last.pt}`；`snapshots/results_ep1-5.csv`。
- `resume_ctg2_det.py`、`resume_ctg2_yolo11s_640.log`、`watch_snapshot.py`、`runs/ctg2_yolo11s_640/results.csv`。
- `eval_ctg2_finetune.py`；`results/ft_{ep5,ep10,ep15,best_ep15}_640*.json`、`ft_best_ep15_{960,1280,960_tta}.json`；`preds/` 同名。
- `fusion_probe_ctg2.py` → `results/ctg2_fusion_probe.json`。

复现命令（cwd=本目录）：
```powershell
D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe resume_ctg2_det.py
D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe eval_ctg2_finetune.py --weights runs\ctg2_yolo11s_640\weights\best.pt --imgsz 640 --tag ft_best_ep15_640
D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe eval_ctg2_finetune.py --weights runs\ctg2_yolo11s_640\weights\best.pt --imgsz 960 --tag ft_best_ep15_960
D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe fusion_probe_ctg2.py
```

## 5. 边界与建议

- pilot15 仅 15 图 / 71 框，所有 AP50 都是小样本探索性数字，不能当验收；未做逐图调参，但融合探针的多组阈值/权重是在同一 pilot15 上挑的，+0.68pt 需独立集复核。
- 若后续仍想用 CTG2.0：建议保留"细长界面分割"用途（非 pilot15 的容器框任务），或把 CTG2 合成进更大规模的真实域预训练/蒸馏；当前单类 bbox 微调路线**已证伪**（在 pilot15 上）。
- 给网关/注册表的建议：`ctg2_yolo11s` **不进默认多路融合**；若保留条目则 `enabled=false`（或 experimental 标志）、`tested_accuracy_ref={pilot15_container_ap50: .2517@640, .3078@960, note:'exploratory, 15 imgs; not recommended'}`。主路继续 COCO YOLO 集成（.5665）+ GDINO（.5334）。
