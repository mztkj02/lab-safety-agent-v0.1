# ChemEq25 v3 弱类分析与一周最小补数计划

## 结论

- 按 `test_nodup` 的 **mAP50 < 0.95** 严格筛选，25 类中只有 **2 类**：`conical_flask` 0.9384、`test_tube_holder` 0.9384。
- 两类在 val 上分别为 0.9621 / 0.9668，训练集分别有 327 / 195 个实例，**不是明显样本不足**，不需要大规模补数或重训。
- 主要问题是少量困难/混淆样本：锥形瓶被 `calorimeter` 覆盖，试管夹被 `glass_rod` 覆盖，另有少量纯背景误报。
- 阈值只能改善工作点，不能修复 AP50：`conical_flask` 阈值 0.39→0.60 在 val 与 test 诊断上均减少误报且不丢 TP；`test_tube_holder` 0.43→0.55 主要提升 val 精度，对 test 工作点无变化。
- 建议：**先等 lead 的 blind_v1 复现门控；若复现，再补 40 张定向困难样本**。不碰 test_nodup，不把 test 图加入训练。

## 复现口径

- 模型：`models/chemeq25_yolo11n.pt`（运行时 25 类名称）。
- 数据：`data/chemeq25_v3_clean`。
- test_nodup：445 张 test 中排除 `near_duplicate_audit.json` 列出的 49 张 dHash≤5 图片，剩 396 张 / 607 实例。
- 设置：imgsz=640，conf=0.001，NMS IoU=0.7，max_det=300。
- 复跑 test_nodup mAP50 = **0.98624095**，与 `metrics.json` 的 0.98625268 差 1.2e-5；val mAP50 = **0.98116829**。
- 本报告只做检测器逐类 AP、数据与阈值分析，不涉及 `risk_rules` / taxonomy 消费审计。

## 弱类清单

| 类别 | train 实例/图 | val 实例 | test_nodup 实例 | val AP50 | test AP50 | test AP50:95 | 当前阈值 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| conical_flask | 327 / 326 | 79 | 42 | 0.9621 | **0.9384** | 0.7023 | 0.39 |
| test_tube_holder | 195 / 176 | 39 | 22 | 0.9668 | **0.9384** | 0.7014 | 0.43 |

紧随其后的边界类：`glass_rod` 0.9554、`round_bottom_flask_2_neck` 0.9594、`calorimeter` 0.9629。建议观察，但暂不补数。

## 错误与阈值诊断

### conical_flask

当前阈值 0.39：

- val：TP/FP/FN = 69/6/10，P=0.9200，R=0.8734，F1=0.8961。
- test_nodup：TP/FP/FN = 38/2/4，P=0.9500，R=0.9048，F1=0.9268。
- FN 中 3 个与 `calorimeter` 的框 IoU≥0.5，1 个完全漏检；FP 均为背景。

val 选出的最佳阈值 0.60：

- val：TP/FP/FN = 69/2/10，P=0.9718，R=0.8734，F1=0.9200。
- test 诊断：TP/FP/FN = 38/1/4，P=0.9744，R=0.9048，F1=0.9383。

判断：**阈值上调到 0.55–0.60 是有依据的精度改进候选**，但 AP50 仍受 3 个 calorimeter 混淆和 1 个漏检限制，需要定向困难样本。

### test_tube_holder

当前阈值 0.43：

- val：TP/FP/FN = 38/3/1，P=0.9268，R=0.9744，F1=0.9500。
- test_nodup：TP/FP/FN = 20/2/2，P=0.9091，R=0.9091，F1=0.9091。
- FN 中 1 个与 `glass_rod` 的框 IoU≥0.5，1 个完全漏检；FP 均为背景。

val 选出的最佳阈值 0.55：

- val：TP/FP/FN = 37/1/2，P=0.9737，R=0.9487，F1=0.9610。
- test 诊断：TP/FP/FN = 20/2/2，工作点不变。

判断：**0.50–0.55 可作为精度优先的可选阈值**，但它不解决 AP50 混淆；补数应聚焦 holder vs glass_rod 与背景困难负样本。

## 一周最小执行计划

### Day 1：复现门控与错误冻结

1. 在 lead 的 `blind_v1` 上只跑一次两类 AP50/P/R。
2. 若两类 AP50 均 ≥0.95 且 P/R 非劣，**停止补数**，仅保留当前阈值并观察。
3. 若复现 <0.95，冻结本报告的 6 个 conical 错误、4 个 holder 错误作为采集清单；test_nodup 图只用于诊断，禁止进入训练。

### Day 2–3：采集 40 张新图

| 类别 | 正样本 | 困难负样本 | 采集重点 |
| --- | ---: | ---: | --- |
| conical_flask | 16 | 8 | 8 张 conical vs calorimeter 同框/邻近；8 张遮挡、液面、俯视/侧视；8 张只有 calorimeter 或其他玻璃器皿 |
| test_tube_holder | 12 | 4 | 6 张 holder vs glass_rod 同框/邻近；6 张夹持试管、遮挡、角度；4 张只有 glass_rod 或试管 |
| **合计** | **28** | **12** | **40 张** |

要求：全新来源或新拍摄；SHA256 去重；与 train/val/test 做 dHash≤5 近重复检查；不要使用 test_nodup 原图做亮度/裁剪增强后回灌。

### Day 4：标注与质检

- 双人复核 40 张；重点核对 conical/calorimeter、holder/glass_rod 的类别边界。
- 40 张全部加入 train；保持现有 val 与 test_nodup 不变。
- 若 blind_v1 未覆盖这两类，不新建同名测试集；只标记“待独立确认”。

### Day 5：最小微调实验

- 从当前 `best.pt` 微调 20–30 epoch，低学习率；两类 2× 采样，其余类别保持原分布。
- 只比较“当前模型”与“当前模型+40 张定向数据”，不做大规模架构/超参搜索。

### Day 6：val 选参并冻结

- 仅用 val 选择阈值：conical 候选 0.55/0.60；holder 候选 0.50/0.55。
- 通过条件：两类 val AP50 不下降、F1 提升，其他类 AP50 最大回退 ≤0.005。
- 冻结模型、阈值和提示/配置；不因 test 结果再调参。

### Day 7：独立确认

- 若 blind_v1 已可用且两类各 ≥20 个实例，跑一次确认：目标两类 AP50≥0.95、P/R 非劣、其他类无显著回退。
- 若 blind_v1 样本不足或未覆盖，结论写“smoke 通过/待确认”，不重复使用 test_nodup 做最终验收。

## 额外观察（不纳入本次最小补数）

- 整体 mAP50:95 仅 0.6816，说明“能检出”但框还不够准。最低为 `weighing_bottle` 0.5762、`glass_rod` 0.5939、`burette_stand` 0.5971、`pipette` 0.6155、`test_tube` 0.6229。
- 若产品考核 mAP50:95 或空间关系，应另开“框体质检/困难定位”任务；本周最小计划不扩项。

## 风险与边界

- test_nodup 两类只有 42 / 22 个实例，1–2 个框变化即可明显影响 AP50；0.9384 与 0.95 的差距不宜过度解读。
- 本报告用 test_nodup 选弱类，因此它不再是独立确认集；最终确认应使用 blind_v1 或未来全新留出集。
- 阈值调整只改变 P/R 工作点，不会提升模型排序与定位能力。
- 不与 DS-B 的 ChemEq25→risk_rules 消费审计重复；本报告不改主代码、规则、taxonomy、权重或阈值文件。

## 证据文件

- `reports/chemeq25_v3/test_nodup/metrics.json`
- `reports/chemeq25_v3/test_nodup/per_class_metrics.csv`
- `reports/chemeq25_v3/test_nodup/weak_classes.csv`
- `reports/chemeq25_v3/test_nodup/class_data_counts.csv`
- `reports/chemeq25_v3/test_nodup/per_class_metrics.json`
- `reports/chemeq25_v3/test_nodup/val_predictions.pkl`
- `reports/chemeq25_v3/test_nodup/test_predictions.pkl`
- 复现脚本：`reports/chemeq25_v3/analyze_weak_classes.py`
