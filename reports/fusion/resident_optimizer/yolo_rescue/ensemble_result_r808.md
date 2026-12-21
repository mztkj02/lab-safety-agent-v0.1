# 多现成YOLO融合 pilot15 结果（r808，00:08，本地跑，无API成本）

脚本：`ensemble_offtheshelf.py`（用 r805 已存 preds，不重推理；union+NMS / WBF，全局统一参数，未逐图调参）。GT=用户确认 pilot15（71 container）。
- 单模型最好：`coco_yolo26l_core5_640` **AP50 .5210**（TP55/71，preds777）
- **多模型融合最好：ens_top5_WBF_max_iou50 → AP50 .5665**（TP58/71，preds981）
  - 成员：coco_yolo26l_core5_640, yolo26m_core5_640, yolo26x_core5_640, yolo11x_core5_640, yolo11l_core5_640（WBF, conf_type=max, IoU thr .50）
- 其它：top2 WBF .5601；top3 .5551；all13 WBF .5198；unionNMS top3 .5531
- 结论：多现成YOLO融合把.521抬到**.5665**（+4.55pt），仍远低于80%；仅作辅路/与VLM融合候选。下一步可试 VLM(v3/ensemble)+YOLO ens 跨family融合（未做）。
- 文件：results/ensemble_best.json、results/r805_rows.json（含 ensemble 行）、preds/ens_*.json
