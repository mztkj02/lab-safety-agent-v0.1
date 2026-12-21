# 56张独立集 跨家族融合（r808，00:10，本地零API成本）

GT：merged_boxes_r786（56图，439 container AI框，未用户确认）。预测：VLM v3（56张容器专项） + COCO YOLO top5（26l/m/x + 11x/l，core5映射，640，union-NMS）。
- 单YOLO on56：yolo26x .2794 / yolo26m .2744 / yolo26l .2737 / yolo11l .2559 / yolo11x .2621
- **YOLO ens union5：.2802**（TP241/439，preds3457）
- **VLM v3：.3366**（TP180/439）
- **VLM v3 + YOLO ens（w=.7 去重并集）：.3673**（TP250/439）← 56张最好
  - w=1.0 .3451；w=.5 .3663；w=.3 .3660
- 结论：跨家族融合在56也涨（.3366→.3673，TP+70），但仍远低于80；与pilot15趋势一致（.692→.723）。
- 说明：56张GT是AI预标未确认；数字只是诊断，不是验收。
