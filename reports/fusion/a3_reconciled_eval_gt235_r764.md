# A3容器场景计数评测 — GT235（r764）

- **GT243→235**（用户r764确认A1–A10：仅A3/A6为独立容器；去掉8个缺框：#41 -1、#37 -1、#40 -2、#01 -1、#39 -1、#17 -2）。预测不变；复用旧GT243保存的逐图框重建（无推理/无训练）。
- 仅post-hoc dev场景计数；**无bbox mAP、无独立test、非验收**。旧GT243报告保留。

## 汇总（17方法）
| 方法 | required | GT235 TP/FP/FN | P | R | F1 | ΔTP/FP/FN vs GT243 |
|---|---|---|---:|---:|---:|---|
| lab_items_yolo（container 组） | yes | 12/2/223 | 0.8571 | 0.0511 | 0.0964 | +0/+0/-8 |
| yolo11n COCO proxy（bottle/cup/wine glass） | yes | 87/0/148 | 1.0000 | 0.3702 | 0.5404 | +0/+0/-8 |
| COCO-s @640（单模型单尺度） | yes | 118/1/117 | 0.9916 | 0.5021 | 0.6667 | +0/+0/-8 |
| COCO-s @960（单模型单尺度） | yes | 137/2/98 | 0.9856 | 0.5830 | 0.7326 | +0/+0/-8 |
| COCO-s @1280（单模型单尺度） | yes | 125/3/110 | 0.9766 | 0.5319 | 0.6887 | +0/+0/-8 |
| V2 bbox proposals（n_after_nms） | yes | 157/13/78 | 0.9235 | 0.6681 | 0.7753 | -1/+1/-7 |
| tiled full | no | 118/1/117 | 0.9916 | 0.5021 | 0.6667 | +0/+0/-8 |
| tiled tiles2x2 | no | 149/26/86 | 0.8514 | 0.6340 | 0.7268 | +0/+0/-8 |
| tiled tiles3x3 | no | 161/33/74 | 0.8299 | 0.6851 | 0.7506 | +0/+0/-8 |
| tiled union full+tiles2x2 | yes | 163/30/72 | 0.8446 | 0.6936 | 0.7617 | +0/+0/-8 |
| tiled union full+tiles3x3 | yes | 188/38/47 | 0.8319 | 0.8000 | 0.8156 | +0/+0/-8 |
| tiled union tiles2x2+tiles3x3 | yes | 191/85/44 | 0.6920 | 0.8128 | 0.7476 | +0/+0/-8 |
| ms union 640+960 | no | 146/2/89 | 0.9865 | 0.6213 | 0.7624 | +0/+0/-8 |
| ms union 640+1280 | no | 146/3/89 | 0.9799 | 0.6213 | 0.7604 | +0/+0/-8 |
| ms union 960+1280 | no | 150/5/85 | 0.9677 | 0.6383 | 0.7692 | +0/+0/-8 |
| ms union 640+960+1280 | yes | 156/5/79 | 0.9689 | 0.6638 | 0.7879 | +0/+0/-8 |
| fused V2+tiles3x3 | no | 193/28/42 | 0.8733 | 0.8213 | 0.8465 | -1/+1/-7 |

## 重点变化（相对GT243）
- lab_items_yolo（container 组）: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- yolo11n COCO proxy（bottle/cup/wine glass）: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- COCO-s @640（单模型单尺度）: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- COCO-s @960（单模型单尺度）: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- COCO-s @1280（单模型单尺度）: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- V2 bbox proposals（n_after_nms）: ΔTP/FP/FN=-1/+1/-7；变化图 #01, #17, #37, #39, #40, #41
- tiled full: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- tiled tiles2x2: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- tiled tiles3x3: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- tiled union full+tiles2x2: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- tiled union full+tiles3x3: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- tiled union tiles2x2+tiles3x3: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- ms union 640+960: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- ms union 640+1280: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- ms union 960+1280: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- ms union 640+960+1280: ΔTP/FP/FN=+0/+0/-8；变化图 #01, #17, #37, #39, #40, #41
- fused V2+tiles3x3: ΔTP/FP/FN=-1/+1/-7；变化图 #01, #17, #37, #39, #40, #41

## 结论
- 最优核心F1（required）：**tiled union full+tiles3x3** TP/FP/FN=188/38/47 P=0.8319 R=0.8000 F1=0.8156。
- 最优unique核心F1：tiled union full+tiles3x3 P=0.8319 R=0.8000 F1=0.8156。
- 含fused extra最优F1：fused V2+tiles3x3 P=0.8733 R=0.8213 F1=0.8465（extra非核心，非默认/非验收）。
- 仍**无独立test mAP≥90/漏报<10证据**；GT235只是用户人工修正缺框后的post-hoc dev参考值；硬验收NO-GO不变。

## 校验
- GT235 sum = 235 = 235; 37 numeric rows; old GT243 sum=243; delta=-8.
- Changed six rows only: #01 8->7; #17 10->8; #37 4->3; #39 12->11; #40 4->2; #41 4->3.
- Each method: TP+FN=235 and TP+FP=pred; 17 methods (16 required incl duplicates + 1 fused extra).
- Predictions unchanged; rebuilt from saved per-image boxes/pred counts; no new inference/training.
- Old GT243 report/JSON untouched; this report is post-hoc dev scene-count only; not bbox mAP/independent test/acceptance.
