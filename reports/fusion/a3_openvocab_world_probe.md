# A3 开放词表 YOLO-World v2 small 全43图零样本试点（Lead直接跑，零API）

- 权重：`yolov8s-worldv2.pt` 25923032 bytes sha256 `9b2c17ab6124a913e9b3a5c170617920d91b0f01111a8479da69f00e2cf27792`（下载URL https://gh-proxy.com/https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8s-worldv2.pt）；ultralytics8.4.226；conf0.25/imgsz640/CPU；classes=['reagent bottle', 'glass bottle', 'chemical bottle', 'beaker', 'flask', 'test tube', 'graduated cylinder', 'alcohol lamp', 'hot plate', 'heating mantle', 'bunsen burner']；容器跨类框IoU≥0.5贪心NMS；未调阈值/未训练/不碰blind/默认。
- 时间：加载0.03s、43图总推理2.6s；范围：43数值图（37容器/43热源；7≈容器计入）。

## 结果（场景计数粗评，TP=min(pred,gt)，非bbox mAP/验收）

- 容器：TP **1** / FP 0 / FN 240（GT 241，pred 1）→ P 1.0 / **R 0.41%** / F1 0.0083；any-hit 1/26；零GT出框 0图/0框。
- 热源：TP **2** / FP 0 / FN 8（GT 10）→ R 20.00%；any-hit 2/8；零热源出框 0图/0框。
- 桶（容器）：0-0: n/a；1-3: 0/26.0=0.00%；4-10: 0/56.0=0.00%；11-+: 1/159.0=0.63%
- 原始检测类计数：{"hot plate": 1, "glass bottle": 2, "alcohol lamp": 1}

## 预注册 Go/No-Go（来自错误分析）

```json
{
  "container_recall>=0.60": false,
  "bucket_4_10_recall>=0.50": false,
  "heat_hits>=5_of_10": false,
  "zero_gt_container_fp<=1": true,
  "sampled_box_validity>=0.80": null
}
```
**NO-GO**（sampled_box_validity 无对象GT不可测→保守未通过）

## 边界
- Open-vocab prompt/class wording and model size sensitive; only yolov8s-worldv2 small tested; default conf0.25 no tuning; single run CPU.
- Scene-count coarse eval (TP=min(pred,gt)); no object-level GT boxes; no bbox IoU/mAP; 7 approximate container GT rows; non-blind dev single-label; not acceptance.
- No training; weights downloaded locally via gh-proxy; no model-service API; no blind_v1/v2; no defaults changed.

## 逐图摘要
| # | image | gtC | predC | gtH | predH |
|---|---|---:|---:|---:|---:|
| #01 | ehs_001_nefu_20240914_p03_000.jpeg | 8.0 | 0 | 0.0 | 0 |
| #02 | ehs_002_nefu_20240914_p03_003.jpeg | - | 0 | 0.0 | 0 |
| #03 | ehs_003_nefu_20240914_p03_004.jpeg | 16.0 | 0 | 0.0 | 0 |
| #05 | ehs_005_nefu_20240914_p03_007.jpeg | - | 0 | 0.0 | 0 |
| #06 | ehs_006_nefu_20240914_p03_009.jpeg | - | 0 | 1.0 | 1 |
| #07 | ehs_007_nefu_20240914_p03_010.jpeg | - | 1 | 0.0 | 0 |
| #08 | ehs_008_nefu_20240914_p04_012.jpeg | 0.0 | 0 | 1.0 | 0 |
| #09 | ehs_009_nefu_20240914_p04_013.jpeg | 0.0 | 0 | 0.0 | 0 |
| #10 | ehs_010_nefu_20240914_p04_014.jpeg | 3.0 | 0 | 1.0 | 0 |
| #11 | ehs_011_nefu_20240914_p04_015.jpeg | 0.0 | 0 | 0.0 | 0 |
| #12 | ehs_012_nefu_20240914_p04_016.jpeg | - | 0 | 0.0 | 0 |
| #13 | ehs_013_nefu_20240914_p04_017.jpeg | - | 0 | 0.0 | 0 |
| #14 | ehs_014_nefu_20240914_p04_018.jpeg | 4.0 | 0 | 0.0 | 0 |
| #16 | ehs_016_nefu_20240914_p04_020.jpeg | 12.0 | 0 | 0.0 | 0 |
| #17 | ehs_017_nefu_20250708_p03_001.jpeg | 10.0 | 0 | 0.0 | 0 |
| #18 | ehs_018_nefu_20250708_p03_002.jpeg | 3.0 | 0 | 0.0 | 0 |
| #19 | ehs_019_nefu_20250708_p03_004.jpeg | 2.0 | 0 | 0.0 | 0 |
| #20 | ehs_020_nefu_20250708_p04_011.jpeg | 0.0 | 0 | 0.0 | 0 |
| #21 | ehs_021_nefu_20250708_p04_014.jpeg | 0.0 | 0 | 0.0 | 0 |
| #22 | ehs_022_nefu_20250708_p04_015.jpeg | 9.0 | 0 | 0.0 | 0 |
| #23 | ehs_023_nefu_20250708_p04_016.jpeg | 37.0 | 0 | 0.0 | 0 |
| #24 | ehs_024_nefu_20250708_p04_018.jpeg | 12.0 | 0 | 0.0 | 0 |
| #25 | ehs_025_nefu_20250708_p04_022.jpeg | 2.0 | 0 | 0.0 | 0 |
| #26 | ehs_026_nefu_20250708_p04_023.jpeg | 5.0 | 0 | 0.0 | 0 |
| #27 | ehs_027_nefu_20250929_p03_002.jpeg | 0.0 | 0 | 0.0 | 0 |
| #28 | ehs_028_nefu_20250929_p03_003.jpeg | 3.0 | 0 | 0.0 | 0 |
| #29 | ehs_029_nefu_20250929_p04_011.jpeg | 0.0 | 0 | 0.0 | 0 |
| #30 | ehs_030_nefu_20250929_p04_013.jpeg | 0.0 | 0 | 0.0 | 0 |
| #31 | ehs_031_nefu_20250929_p05_018.jpeg | 0.0 | 0 | 0.0 | 0 |
| #32 | ehs_032_nefu_20250929_p05_019.jpeg | 2.0 | 0 | 0.0 | 0 |
| #33 | ehs_033_shu_2023_06_p02_002.jpeg | 15.0 | 0 | 1.0 | 0 |
| #34 | ehs_034_shu_2023_06_p03_003.jpeg | 3.0 | 0 | 1.0 | 0 |
| #35 | ehs_035_shu_2023_06_p04_005.jpeg | 55.0 | 0 | 1.0 | 0 |
| #36 | ehs_036_shu_2023_06_p04_006.jpeg | 7.0 | 0 | 0.0 | 0 |
| #37 | ehs_037_upc_mechatronic_2025_p02_0 | 4.0 | 0 | 0.0 | 0 |
| #38 | ehs_038_upc_mechatronic_2025_p03_0 | 0.0 | 0 | 0.0 | 0 |
| #39 | ehs_039_nefu_20250429_p03_001.jpeg | 12.0 | 1 | 1.0 | 1 |
| #40 | ehs_040_nefu_20250429_p04_009.jpeg | 4.0 | 0 | 0.0 | 0 |
| #41 | ehs_041_nefu_20250429_p05_017.jpeg | 3.0 | 0 | 0.0 | 0 |
| #42 | ehs_042_nefu_20250429_p05_020.jpeg | 5.0 | 0 | 0.0 | 0 |
| #43 | ehs_043_nefu_2021_p08_011.jpeg | 3.0 | 0 | 3.0 | 0 |
| #44 | ehs_044_bucea_2025_p06_022.jpeg | 0.0 | 0 | 0.0 | 0 |
| #45 | ehs_045_upc_202510_p02_003.jpeg | 2.0 | 0 | 0.0 | 0 |

## Post-hoc prompt敏感性诊断（仅诊断，不替换预注册NO-GO）

```json
{
  "broad_bottle": {
    "classes": [
      "bottle",
      "jar",
      "vial",
      "glass bottle",
      "plastic bottle",
      "beaker",
      "flask",
      "test tube",
      "cylinder",
      "alcohol lamp",
      "hot plate",
      "burner",
      "flame"
    ],
    "raw": {
      "bottle": 89,
      "hot plate": 1,
      "jar": 1,
      "alcohol lamp": 1
    },
    "container_tp": 60,
    "container_neg_pred": 62,
    "heat_tp": 2,
    "heat_pred": 2,
    "anyhit_container_images": 18,
    "anyhit_heat_images": 2
  },
  "lab_terms": {
    "classes": [
      "laboratory glassware",
      "chemical container",
      "reagent container",
      "storage bottle",
      "bottle",
      "jar",
      "beaker",
      "flask",
      "alcohol lamp",
      "hot plate"
    ],
    "raw": {
      "storage bottle": 39,
      "bottle": 76,
      "hot plate": 1,
      "jar": 1,
      "alcohol lamp": 1
    },
    "container_tp": 73,
    "container_neg_pred": 83,
    "heat_tp": 2,
    "heat_pred": 2,
    "anyhit_container_images": 19,
    "anyhit_heat_images": 2
  },
  "short_11": {
    "classes": [
      "bottle",
      "glass bottle",
      "reagent bottle",
      "beaker",
      "flask",
      "test tube",
      "cylinder",
      "alcohol lamp",
      "hot plate",
      "heating mantle",
      "burner"
    ],
    "raw": {
      "bottle": 88,
      "hot plate": 1,
      "alcohol lamp": 1
    },
    "container_tp": 59,
    "container_neg_pred": 61,
    "heat_tp": 2,
    "heat_pred": 2,
    "anyhit_container_images": 18,
    "anyhit_heat_images": 2
  }
}
```

## Post-hoc联合诊断（不替换预注册NO-GO）

- YOLO-World lab_terms容器 NMS：R26.56%，anyhit18/26。与既有lab_items、COCO proxy的每图预测做**乐观/保守联合**（COCO无bbox不能跨模型去重）：

```json
{
  "union_optimistic": {
    "tp": 130,
    "gt": 241,
    "recall": 0.5394
  },
  "union_conservative": {
    "tp": 92,
    "gt": 241,
    "recall": 0.3817
  }
}
```

- 乐观=min(gt,lab+coco+yw)（严重高估上限），保守=min(gt,max(lab,coco,yw))；两界均远低于Go线60%容器召回；热源仍2/10。仅post-hoc诊断；继续不作默认/不验收。
