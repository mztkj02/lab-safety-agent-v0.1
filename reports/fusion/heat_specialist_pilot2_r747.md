# 热源专项第二轮 r747：单进程 yolo11n 配置A 短训练 + A3 评测 + Kimi 弱框诊断

- 任务：task-101（r744 被 DSH 崩溃中断后的重试；单训练进程，CPU threads≤8，workers=2）
- 生成时间：2026-12-19T21:15:21+08:00
- **结论 verdict：`negative`**

## 0. 结论摘要

- 训练：config A / init `models/yolo11n.pt` / 显式 `optimizer=AdamW lr0=0.001`；实际完成 **6/6 epochs**，wall **594.8s**，stop_reason=`completed_all_requested_epochs`。
- 内部 val mAP50 曲线：`0.4104, 0.2201, 0.3374, 0.6882, 0.8460, 0.7982`（max=0.8460，final=0.7982，判定阈值>0.1 → learned）。
- A3（43 numeric：8 pos/35 zero，gt_total=10）：目标（某 conf 上 TP≥5/10 且零热源 FP 图≤1/35）→ **未达成**；达标 conf=[]；best F1=0.000@0.10；best TP=0@0.10。
- A3 逐图最大置信度：8 张正图 max_conf=0.0347（最高 #08），35 张零热源图 max_conf=0.0656（最高 #38）；规定 sweep conf≥0.10 时 43 张图全部零预测（TP=0、FP=0 → clean-but-empty，不是“高精度命中”）。
- 补充低阈值诊断（**低于规定 sweep 的 post-hoc，非达标口径**）：conf 0.01 → TP 6/10、FP 85、零热源FP图 22/35；conf 0.02 → TP 1/10、零热源FP图 11/35；conf≥0.035 → TP 0；零热源FP图≤1 的 conf 里最高 TP=0 → 降低阈值同样没有同时满足 TP≥5 与零FP图≤1 的工作点。
- Kimi AI 弱框（10 个框/8 张 A3 正图，IoU≥0.5，**AI 弱 GT 非人工金标**）：best F1=0.000@0.10（TP=0, FP=0, FN=10）；best TP=0@0.10。
- 原因/判据：internal val max mAP50=0.8460 > 0.1 (learning signal on model-selection split)；A3 target NOT met at any conf in the required sweep [0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5]: best TP=0/10, zero-heat FP images=0/35 is clean-but-empty at conf>=0.10; all 43 images have max prediction confidence below 0.10 (positives max=0.0347 at #08, zero-heat max=0.0656 at #38)；supplementary low-conf diagnostic below the sweep also has no feasible operating point (conf 0.01: TP=6/10 with zero-heat FP images=22/35; conf>=0.035: TP=0; highest TP among low-confs with zero-heat FP images<=1 is 0)。
- 未改 default/blind/CSV/阈值；A3 图未进入训练；无 git commit/push。

## 1. 训练配置与实际生效参数

- 数据：`D:\XHHinfo\tmp\heat_specialist_r744\datasets\A_heat_core\data.yaml`；复核计数 `{"train": {"images": 540, "positive_images": 140, "negative_images": 400, "boxes": 191}, "val": {"images": 150, "positive_images": 30, "negative_images": 120, "boxes": 38}, "matches_expected_r744_prepare": true}`；与 r744 prepare 期望一致=True。
- 初始化权重：`D:\XHHinfo\projects\lab-safety-agent-v0.1\models\yolo11n.pt`（存在且加载；sha256=0ebbc80d4a7680d1…）；非 fallback。
- 关键改动 vs r744 默认：`optimizer=AdamW` 显式（Ultralytics `auto` 会忽略 lr0 并改写为 MuSGD/AdamW 自动 lr，r744 bench 即因此退化）；epochs=6；threads=8（上限）；close_mosaic=2（短 schedule 下保留前 4 epoch mosaic，脚本默认 5 会从 epoch2 就关闭）；warmup_epochs=1.0（沿用 r744 默认）；其余沿用 r744 argparse 默认 (lrf=0.01, patience=8, imgsz=640, batch=8, workers=2, seed=0, deterministic=True, amp=False)。

| 参数 | 请求值 | 实际 args.yaml |
|---|---|---|
| optimizer | AdamW | AdamW |
| lr0 | 0.001 | 0.001 |
| lrf | 0.01 | 0.01 |
| epochs | 6 | 6 |
| imgsz | 640 | 640 |
| batch | 8 | 8 |
| device | cpu | cpu |
| seed | 0 | 0 |
| workers | 2 | 2 |
| warmup_epochs | 1.0 | 1.0 |
| warmup_bias_lr | - | 0.1 |
| close_mosaic | 2 | 2 |
| mosaic | - | 1.0 |
| fliplr | - | 0.5 |
| patience | 8 | 8 |
| deterministic | True | True |
| amp | False | False |
| torch threads | 8（≤8） | - |
| max_train_seconds | 660.0 | - |

- 实际优化器（首个 epoch val 时回调读取）：class=`AdamW`，param_groups=3，各组 lr=[0.0009852941176470588, 0.0009852941176470588, 0.002455882352941169]，weight_decay=[0.0005, 0.0, 0.0]，betas=[[0.937, 0.999], [0.937, 0.999], [0.937, 0.999]]；训练结束各组 lr=[0.00017499999999999997, 0.00017499999999999997, 0.00017499999999999997]。
- 训练 wall=594.8s；epochs completed=6；stop_reason=`completed_all_requested_epochs`；train_exception=None；best_pt（可用权重副本）=`D:\XHHinfo\tmp\heat_specialist_r744\r747\weights\heat_specialist_A_r747_best.pt`；last_pt 副本=`D:\XHHinfo\tmp\heat_specialist_r744\r747\weights\heat_specialist_A_r747_last.pt`。

## 2. 每个 epoch 内部 val 曲线（150 图：30 pos/38 boxes + 120 zero）

| epoch | elapsed_s | mAP50 | mAP50-95 | P | R | fitness | lr/pg0 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 101.9 | 0.410410 | 0.249980 | 0.710370 | 0.289470 | 0.249980 | 0.000985 |
| 2 | 198.0 | 0.220080 | 0.140490 | 0.349130 | 0.315790 | 0.140490 | 0.000835 |
| 3 | 296.0 | 0.337360 | 0.247520 | 0.364010 | 0.447370 | 0.247520 | 0.000670 |
| 4 | 392.0 | 0.688180 | 0.476710 | 0.675930 | 0.605260 | 0.476710 | 0.000505 |
| 5 | 490.6 | 0.845960 | 0.606940 | 0.917790 | 0.710530 | 0.606940 | 0.000340 |
| 6 | 589.0 | 0.798160 | 0.573530 | 0.852780 | 0.736840 | 0.573530 | 0.000175 |

- 判定：epoch1 mAP50 < 0.05 → 退化早停；best mAP50 仍 <0.05 且 ≥2 epoch → 退化早停；否则继续到 epochs/时间预算。
- 实际：epochs_completed=6，epoch1 mAP50=0.410410，max mAP50=0.845960；stop_reason=`completed_all_requested_epochs`。
- Ultralytics `final_eval()` 对 best.pt 的复核：mAP50=0.846043，mAP50-95=0.605087，P=0.916103，R=0.710526（trainer.epoch=7，是训练后的 best 复核，不计入训练 epochs_completed）。
- 记录说明（事后修正，未重训）：运行中 on_fit_epoch_end 回调误读 `trainer.metrics['fitness']`（该键被 `trainer.validate()` pop，日志记成 0.0），且训练后 `final_eval()` 对 best.pt 的复核又触发一次 on_fit_epoch_end（trainer.epoch=epochs+1，曾被计为第 7 个 epoch）。事后按 results.csv 校正：epoch_events=6 个真实 epoch、epochs_completed=6、final_eval 移入 final_eval_best、fitness 以 mAP50-95 回填（Ultralytics 8.4.226 box fitness 权重 [0,0,0,1]；stopper.best_fitness=0.60694==epoch5 mAP50-95、best_epoch=5 佐证）。脚本回调已修复，未来重跑不会再出现。

## 3. A3 43 图数值评测（post-hoc dev，非盲测；A3 未用于训练）

- 权重：`D:\XHHinfo\tmp\heat_specialist_r744\r747\weights\heat_specialist_A_r747_best.pt`（sha=70804b6892d1e407…）；预测：imgsz=640、conf_predict=0.01、iou=0.7、max_det=300、CPU threads≤8；预测 wall=4.2s。
- 口径：TP=sum min(gt,pred)；FN=sum max(gt-pred,0)；FP=sum max(pred-gt,0)；anyhit=gt>0 且 pred≥1 的图数/8；零热源 FP 图/框=gt=0 且 pred≥1 的图/框（共35张零热源图）；目标：TP≥5/10 且零热源FP图≤1/35。
- 无泄漏/未用 A3 训练：r744 `prepare.json` 的 leak_check 显示 A3 43 图与训练池（v13 train 8346 + v3 train 13253 = 21599 图）basename 重叠 0、SHA256 重叠 0、dHash≤8 确认同场景 0，与 v13/v3 全 splits 的 basename 重叠也为 0；本次仅用 `A_heat_core/data.yaml`（train=540）训练。

| conf | TP/10 | FP | FN | P | R | F1 | anyhit/8 | 零热源FP图/35 | 零热源FP框 | 达标 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| 0.10 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0/35 | 0 | no |
| 0.15 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0/35 | 0 | no |
| 0.20 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0/35 | 0 | no |
| 0.25 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0/35 | 0 | no |
| 0.30 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0/35 | 0 | no |
| 0.40 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0/35 | 0 | no |
| 0.50 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0/35 | 0 | no |

- 达标 conf：[]；best_f1_conf=0.1 (F1=0.000)；best_tp_clean_conf=0.1 (TP=0)。

### 3.1 8 张 A3 正图逐图（gt 热源数 / 最大置信度 / 各 conf 预测框数）

| 图 | gt热源 | max_conf | pred@0.10 | pred@0.15 | pred@0.20 | pred@0.25 | pred@0.30 | pred@0.40 | pred@0.50 | top scores |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| #06 | 1 | 0.0151 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [0.0151, 0.0149, 0.0127] |
| #08 | 1 | 0.0347 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [0.0347, 0.0196, 0.0114] |
| #10 | 1 | 0.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [] |
| #33 | 1 | 0.0171 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [0.0171, 0.0143, 0.0115, 0.0103] |
| #34 | 1 | 0.0129 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [0.0129, 0.0103] |
| #35 | 1 | 0.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [] |
| #39 | 1 | 0.0198 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [0.0198, 0.0135, 0.0127] |
| #43 | 3 | 0.0107 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [0.0107] |

### 3.2 零热源 FP 明细（各 conf 触发 FP 的图；来自 gt=0 的 35 张）

| conf | 零热源FP图数/35 | 零热源FP框数 | 触发图 contact |
|---:|---:|---:|---|
| 0.10 | 0 | 0 | - |
| 0.15 | 0 | 0 | - |
| 0.20 | 0 | 0 | - |
| 0.25 | 0 | 0 | - |
| 0.30 | 0 | 0 | - |
| 0.40 | 0 | 0 | - |
| 0.50 | 0 | 0 | - |

### 3.3 8 张正图里各 conf 命中的 contact

| conf | 命中正图 | 未命中正图 |
|---:|---|---|
| 0.10 | - | #06, #08, #10, #33, #34, #35, #39, #43 |
| 0.15 | - | #06, #08, #10, #33, #34, #35, #39, #43 |
| 0.20 | - | #06, #08, #10, #33, #34, #35, #39, #43 |
| 0.25 | - | #06, #08, #10, #33, #34, #35, #39, #43 |
| 0.30 | - | #06, #08, #10, #33, #34, #35, #39, #43 |
| 0.40 | - | #06, #08, #10, #33, #34, #35, #39, #43 |
| 0.50 | - | #06, #08, #10, #33, #34, #35, #39, #43 |

### 3.4 补充：低于规定 sweep 的低阈值诊断（post-hoc，**非目标 sweep、非验收口径**）

目的：检查“是不是只是阈值太高”。conf=0.01~0.09 为规定 sweep 之外的事后补充，不改变达标判定。

| conf | TP/10 | FP | FN | P | R | F1 | anyhit/8 | 零热源FP图/35 | 零热源FP框 | 命中正图 | 零热源FP图 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 0.010 | 6 | 85 | 4 | 0.066 | 0.600 | 0.119 | 6/8 | 22/35 | 75 | #06, #08, #33, #34, #39, #43 | #01, #05, #09, #11, #12, #13, #14, #17, #18, #20, #22, #23, #24, #25, #28, #29, #30, #31, #37, #38, #42, #44 |
| 0.015 | 4 | 37 | 6 | 0.098 | 0.400 | 0.157 | 4/8 | 14/35 | 36 | #06, #08, #33, #39 | #05, #11, #13, #14, #17, #18, #20, #25, #28, #29, #31, #37, #38, #42 |
| 0.020 | 1 | 19 | 9 | 0.050 | 0.100 | 0.067 | 1/8 | 11/35 | 19 | #08 | #05, #11, #13, #17, #18, #25, #28, #31, #37, #38, #42 |
| 0.025 | 1 | 10 | 9 | 0.091 | 0.100 | 0.095 | 1/8 | 9/35 | 10 | #08 | #11, #13, #18, #25, #28, #31, #37, #38, #42 |
| 0.030 | 1 | 9 | 9 | 0.100 | 0.100 | 0.100 | 1/8 | 8/35 | 9 | #08 | #11, #13, #18, #25, #28, #31, #38, #42 |
| 0.035 | 0 | 9 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 8/35 | 9 | - | #11, #13, #18, #25, #28, #31, #38, #42 |
| 0.040 | 0 | 7 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 7/35 | 7 | - | #11, #13, #18, #25, #31, #38, #42 |
| 0.050 | 0 | 3 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 3/35 | 3 | - | #13, #18, #38 |
| 0.060 | 0 | 1 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 1/35 | 1 | - | #38 |
| 0.070 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0/35 | 0 | - | - |
| 0.080 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0/35 | 0 | - | - |
| 0.090 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0/35 | 0 | - | - |

- 低阈值结论：conf 0.01 时 TP=6/10 但 FP=85、零热源FP图 22/35（严重误报）；提高阈值到零FP可接受时 TP 已降为 0；满足零热源FP图≤1 的低阈值 conf 中最高 TP=0 < 5 → 无可行工作点。

## 4. Kimi AI 弱框对象级诊断（IoU≥0.5；**AI 估算弱标签，非人工 GT/验收**）

- 来源：`D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\kimi_heat_bboxes_r746.json`（reviewer=kimi-k3.1-pro）；10 个弱框分布在 8 张 A3 正图（#06,#08,#10,#33,#34,#35,#39,#43；#43 有 3 框）；35 张零热源图无 Kimi 框，零热源 FP 由 §3 计数指标覆盖。
- 匹配：对每个 conf，取原始 conf=0.01 预测中 score≥conf 的框，按 score 降序贪心一对一匹配，IoU≥0.5 记 TP；未匹配 pred=FP，未匹配弱框=FN。

| conf | TP/10 | FP | FN | P | R | F1 | anyhit/8 | 命中框平均IoU | pred框数 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0.000 | 0 |
| 0.15 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0.000 | 0 |
| 0.20 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0.000 | 0 |
| 0.25 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0.000 | 0 |
| 0.30 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0.000 | 0 |
| 0.40 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0.000 | 0 |
| 0.50 | 0 | 0 | 10 | 0.000 | 0.000 | 0.000 | 0/8 | 0.000 | 0 |

- best_f1: conf=0.10, TP=0, FP=0, FN=10, F1=0.000；best_tp_then_low_fp: conf=0.10, TP=0, FP=0, FN=10。

- 低阈值补充（**低于规定 sweep 的 post-hoc**）：conf 0.02: TP 0/10, FP 1, FN 10, anyhit 0/8, meanIoU 0.000；conf 0.03: TP 0/10, FP 1, FN 10, anyhit 0/8, meanIoU 0.000；conf 0.05: TP 0/10, FP 0, FN 10, anyhit 0/8, meanIoU 0.000。
- 低阈值下仅 1 张正图出现预测：#08 的 pred score=0.03466，与 Kimi 弱框最佳 IoU=0.4027（<0.5，按规则记 FP）；其余正图在 conf 0.02 仍无框 → 即使降阈值对象级也无命中。

### 4.1 best_f1 conf=0.10 逐图对象匹配（AI 弱 GT）

| 图 | 弱框数 | pred框数 | TP | FP | FN | 命中对(score→IoU, gt#) | 各弱框最佳IoU | pred top scores |
|---|---:|---:|---:|---:|---:|---|---|---|
| #06 | 1 | 0 | 0 | 0 | 1 | - | [0.0] | [] |
| #08 | 1 | 0 | 0 | 0 | 1 | - | [0.0] | [] |
| #10 | 1 | 0 | 0 | 0 | 1 | - | [0.0] | [] |
| #33 | 1 | 0 | 0 | 0 | 1 | - | [0.0] | [] |
| #34 | 1 | 0 | 0 | 0 | 1 | - | [0.0] | [] |
| #35 | 1 | 0 | 0 | 0 | 1 | - | [0.0] | [] |
| #39 | 1 | 0 | 0 | 0 | 1 | - | [0.0] | [] |
| #43 | 3 | 0 | 0 | 0 | 3 | - | [0.0, 0.0, 0.0] | [] |

## 5. 结论、限制与交付文件

- **verdict = `negative`**：internal val max mAP50=0.8460 > 0.1 (learning signal on model-selection split)；A3 target NOT met at any conf in the required sweep [0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5]: best TP=0/10, zero-heat FP images=0/35 is clean-but-empty at conf>=0.10; all 43 images have max prediction confidence below 0.10 (positives max=0.0347 at #08, zero-heat max=0.0656 at #38)；supplementary low-conf diagnostic below the sweep also has no feasible operating point (conf 0.01: TP=6/10 with zero-heat FP images=22/35; conf>=0.035: TP=0; highest TP among low-confs with zero-heat FP images<=1 is 0)。
- 限制与解读：(1) A3 为 post-hoc dev、count-level 无 bbox GT，非盲测验收；(2) 内部 val 用于选模、与训练同源（v13），非最终指标——本次内部 val mAP50 升至 0.846 但 A3 规定 sweep 全部零预测，说明该模型在 A3 数值图域上不迁移/过拟合内部 val 域（A3 最大置信度仅 0.0347，低于 0.10）；(3) Kimi 弱框为 AI 估算、仅覆盖 8 张正图；(4) 小样本单配置 CPU pilot，6/6 epochs 已完成（wall≈595s），无时间截断；(5) 低阈值补充仅为事后诊断，不改变负结论；(6) 未改 default/blind/CSV/threshold，未 commit/push。
- 交付文件：
  - script: `D:\XHHinfo\projects\lab-safety-agent-v0.1\scripts\heat_specialist_pilot2_r747.py`
  - report_json: `D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\heat_specialist_pilot2_r747.json`
  - report_md: `D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\heat_specialist_pilot2_r747.md`
  - train_json: `D:\XHHinfo\tmp\heat_specialist_r744\r747\train_A.json`
  - train_progress_jsonl: `D:\XHHinfo\tmp\heat_specialist_r744\r747\train_progress.jsonl`
  - eval_json: `D:\XHHinfo\tmp\heat_specialist_r744\r747\eval_A.json`
  - eval_raw_predictions: `D:\XHHinfo\tmp\heat_specialist_r744\r747\eval_A_raw_predictions.json`
  - kimi_weak_diag: `D:\XHHinfo\tmp\heat_specialist_r744\r747\kimi_weak_bbox_diag.json`
  - run_dir: `D:\XHHinfo\tmp\heat_specialist_r744\r747\runs\r747_A_yolo11n_adamw_lr0.001_e6`
  - best_weights: `D:\XHHinfo\tmp\heat_specialist_r744\r747\weights\heat_specialist_A_r747_best.pt`
