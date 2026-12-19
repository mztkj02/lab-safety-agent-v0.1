# A3 人工标注 #01–#15 场景计数部分评估（本地lane补跑，零API）

- 日期：2026-12-19T04:43:30+00:00；标注：`a3_labeling_filled.csv`（用户微信，非盲dev，#01–#15，#16–#45空）；lane：lab_items_yolo / yolo11n COCO proxy / RapidOCR（同基线默认conf，不调阈值）；**部分评估 n小、非验收**。
- 选中含数值标签的图：13张；blocks=0：[]

## lab_items_yolo_container

- images_evaluated=7；TP=3 FP=0 FN=28；Precision=1.0 Recall=0.0968 F1=0.1765
- images_not_in_baseline=[]

| image | gt | pred | tp | fp | fn |
|---|---:|---:|---:|---:|---:|
| ehs_001_nefu_20240914_p03_000.jpeg | 8.0 | 0 | 0 | 0 | 8 |
| ehs_003_nefu_20240914_p03_004.jpeg | 16.0 | 3 | 3 | 0 | 13 |
| ehs_008_nefu_20240914_p04_012.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_009_nefu_20240914_p04_013.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_010_nefu_20240914_p04_014.jpeg | 3.0 | 0 | 0 | 0 | 3 |
| ehs_011_nefu_20240914_p04_015.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_014_nefu_20240914_p04_018.jpeg | 4.0 | 0 | 0 | 0 | 4 |

## lab_items_yolo_heat

- images_evaluated=13；TP=0 FP=0 FN=3；Precision=0.0 Recall=0.0 F1=0.0
- images_not_in_baseline=[]

| image | gt | pred | tp | fp | fn |
|---|---:|---:|---:|---:|---:|
| ehs_001_nefu_20240914_p03_000.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_002_nefu_20240914_p03_003.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_003_nefu_20240914_p03_004.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_005_nefu_20240914_p03_007.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_006_nefu_20240914_p03_009.jpeg | 1.0 | 0 | 0 | 0 | 1 |
| ehs_007_nefu_20240914_p03_010.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_008_nefu_20240914_p04_012.jpeg | 1.0 | 0 | 0 | 0 | 1 |
| ehs_009_nefu_20240914_p04_013.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_010_nefu_20240914_p04_014.jpeg | 1.0 | 0 | 0 | 0 | 1 |
| ehs_011_nefu_20240914_p04_015.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_012_nefu_20240914_p04_016.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_013_nefu_20240914_p04_017.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_014_nefu_20240914_p04_018.jpeg | 0.0 | 0 | 0 | 0 | 0 |

## coco_proxy_container

- images_evaluated=7；TP=18 FP=0 FN=13；Precision=1.0 Recall=0.5806 F1=0.7347
- images_not_in_baseline=[]

| image | gt | pred | tp | fp | fn |
|---|---:|---:|---:|---:|---:|
| ehs_001_nefu_20240914_p03_000.jpeg | 8.0 | 2 | 2 | 0 | 6 |
| ehs_003_nefu_20240914_p03_004.jpeg | 16.0 | 13 | 13 | 0 | 3 |
| ehs_008_nefu_20240914_p04_012.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_009_nefu_20240914_p04_013.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_010_nefu_20240914_p04_014.jpeg | 3.0 | 0 | 0 | 0 | 3 |
| ehs_011_nefu_20240914_p04_015.jpeg | 0.0 | 0 | 0 | 0 | 0 |
| ehs_014_nefu_20240914_p04_018.jpeg | 4.0 | 3 | 3 | 0 | 1 |

- **active_heat_visible**：not_evaluated: baseline has no active-heat prediction field; human labels only
## 边界
- 仅用户已标的#01–#15数值行：容器7行/热源13行；container unknown行、#04/#15未参与；不是整体A3验收；active heat基线无输出仍未评测。
- 不调阈值/不训练/不碰blind_v1；不把部分结果当整体召回。
