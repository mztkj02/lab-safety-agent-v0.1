# strict_v2 vs aug236 A/B 方案

本方案只定义后续实验，**本次未启动训练、未运行 val/test 评测**。两组必须从同一份本地 YOLO26m 权重重新训练，不能拿不同数据集、不同轮数或不同分辨率的 checkpoint 比较。

## 固定条件

| 项目 | 固定值 |
| --- | --- |
| 初始权重 | `D:\XHHinfo\relate-sandbox\weights\yolo26m.pt` |
| 模型 | YOLO26m，90 类 |
| epochs | 60 |
| batch | 8 |
| imgsz | 640 |
| device / workers | `0` / `2` |
| optimizer | AdamW |
| seed / deterministic | `0` / `true` |
| patience / save_period | `30` / `10` |
| cache / amp | `disk` / `true` |
| cos_lr / close_mosaic | `true` / `10` |
| fraction / rect / multi_scale | `1.0` / `false` / `0.0` |
| 评估 conf / IoU / max_det | `0.001` / `0.7` / `300` |
| 运行固定工作点 | conf `0.25`，NMS IoU `0.5`，匹配 IoU `0.5` |

基线数据：`D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2\data.yaml`
候选数据：`D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_aug236\data.yaml`（strict_v2 + quarantine 后 236 张；不重分配配额）

## 1. 训练命令（PowerShell，后续执行）

```powershell
$PY = "D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe"
$YOLO = "D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\yolo.exe"
$WEIGHTS = "D:\XHHinfo\relate-sandbox\weights\yolo26m.pt"
$RUNS = "D:\XHHinfo\datasets\lab-yolo\runs"
$STRICT_DATA = "D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2\data.yaml"
$AUG_DATA = "D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_aug236\data.yaml"

$common = @(
  "model=$WEIGHTS",
  "epochs=60",
  "batch=8",
  "imgsz=640",
  "device=0",
  "workers=2",
  "optimizer=AdamW",
  "seed=0",
  "deterministic=true",
  "cache=disk",
  "patience=30",
  "save_period=10",
  "cos_lr=true",
  "close_mosaic=10",
  "amp=true",
  "fraction=1.0",
  "pretrained=true",
  "rect=false",
  "multi_scale=0.0",
  "plots=true",
  "val=true",
  "exist_ok=false"
)

# Baseline: strict_v2
& $YOLO train @common "data=$STRICT_DATA" "project=$RUNS" "name=lab_yolo26m_v4_strict_v2_ab"

# Candidate: strict_v2 + accepted augmentations after quarantine (236)
& $YOLO train @common "data=$AUG_DATA" "project=$RUNS" "name=lab_yolo26m_v4_strict_v2_aug236_ab"
```

两组 `args.yaml` 应逐项一致，唯一允许不同的是 `data` 和 `name`。训练前后记录初始权重 SHA256，确保没有替换权重。

## 2. Val 评测命令（只读 val）

```powershell
$PROJECT = "D:\XHHinfo\projects\lab-safety-agent-v0.1"
$EVAL = "$PROJECT\reports\augmentation_ab\evaluate_val.py"

& $PY $EVAL `
  --model "$RUNS\lab_yolo26m_v4_strict_v2_ab\weights\best.pt" `
  --data $STRICT_DATA `
  --out "$PROJECT\reports\augmentation_ab\val_strict_v2" `
  --split val

& $PY $EVAL `
  --model "$RUNS\lab_yolo26m_v4_strict_v2_aug236_ab\weights\best.pt" `
  --data $AUG_DATA `
  --out "$PROJECT\reports\augmentation_ab\val_aug236" `
  --split val
```

每个目录会生成：

- `val_metrics.json`：整体 mAP@50、mAP@50:95、Precision、Recall 及 90 类指标；
- `val_per_class.csv`：逐类 AP/P/R；
- `val_stability.json`：全量 + 两个按路径 SHA256 固定的 val 半集；
- `val_confusion_counts.csv`：固定工作点下的完整混淆计数；
- `val_similar_class_confusion.csv`：弱类与 `buchner_funnel`、`funnel`、`reagent_bottle`、`dropper_bottle`、`glass_rod`、`separatory_funnel`、`test_tube`、`evaporating_dish`、`pipette`、`vessel` 的双向混淆计数。

## 3. 预先声明的 Val 稳定收益闸门

```powershell
& $PY "$PROJECT\reports\augmentation_ab\compare_val.py" `
  --baseline "$PROJECT\reports\augmentation_ab\val_strict_v2" `
  --candidate "$PROJECT\reports\augmentation_ab\val_aug236" `
  --out "$PROJECT\reports\augmentation_ab\val_comparison"
```

必须同时满足：

1. 整体 `ΔmAP@50 >= 0.002`；
2. 整体 `ΔmAP@50:95 >= 0`；
3. 整体 `ΔRecall >= 0.002`；
4. 整体 `ΔPrecision >= -0.005`；
5. 两个固定 val 半集的 `ΔmAP@50 >= 0`、`ΔRecall >= 0`；
6. 全量及两个半集的 fixed-0.25 Recall 均不下降；
7. 7 个弱类宏平均 `ΔmAP@50 > 0`，且至少 5/7 类 `ΔmAP@50` 不下降；
8. 人工复核相似类混淆，不得把弱类提升解释为把 `vessel`、`separatory_funnel`、`test_tube`、`pipette` 等混淆进一步恶化。

重点报告 7 类：`sand_core_funnel`、`narrow_mouth_bottle`、`spatula`、`pear_shaped_separatory_funnel`、`centrifuge_tube`、`culture_dish`、`dropper`。

## 4. Test 命令（仅在闸门通过后执行一次）

**闸门未通过时不要运行以下命令。** Test 只用于最终确认，不用于选权重、调阈值或改方案。

```powershell
# ONLY AFTER val_comparison/comparison.json 中 gate_passed=true
& $PY $EVAL `
  --model "$RUNS\lab_yolo26m_v4_strict_v2_ab\weights\best.pt" `
  --data $STRICT_DATA `
  --out "$PROJECT\reports\augmentation_ab\test_strict_v2" `
  --split test --allow-test

& $PY $EVAL `
  --model "$RUNS\lab_yolo26m_v4_strict_v2_aug236_ab\weights\best.pt" `
  --data $AUG_DATA `
  --out "$PROJECT\reports\augmentation_ab\test_aug236" `
  --split test --allow-test
```

## 5. 结果解释

- 主指标看 7 类 mAP@50、mAP@50:95、Precision、Recall，同时看整体指标防止其他类退化。
- 相似类混淆按计数差比较，不只比较归一化百分比；计数暴增必须结合 Precision/Recall 解释。
- 若 val 不稳定或闸门失败，结论为“aug236 不晋升”，不跑 test。
- 若 val 通过，再跑一次 test；test 任一项关键指标明显下降都保留 strict_v2，不晋升 aug236。
