# A3 对象级bbox人审小联系表 01（待用户确认；非金标）

- 日期：2026-12-19 14:40 左右；联系人：lead；表图：`a3_bbox_mini_sheet_01.png`。
- 候选框来自框级ensemble（COCO proxy + lab_items容器 + YOLO-World v2 large lab_terms；conf0.25, CPU, 跨源NMS IoU0.5）；**未经人工确认前不是对象级GT**。
- 请用户按编号确认：哪些框是容器、哪些不是/重复同一物；若框数<你之前标的容器数就报漏几个（无需画框）。用户回复后记录到本文件/CSV，不能代猜。

| # | image | 你之前标容器数 | 候选框数 | 候选框来源 |
|---|---|---:|---:|---|
| #19 | ehs_019_nefu_20250708_p03_004.jpeg | 2 | 2 | 1=bottle(yw_l,0.6513); 2=bottle(yw_l,0.2789) |
| #28 | ehs_028_nefu_20250929_p03_003.jpeg | 3 | 3 | 1=beaker(lab_items,0.576); 2=bottle(yw_l,0.3387); 3=bottle(yw_l,0.2985) |
| #41 | ehs_041_nefu_20250429_p05_017.jpeg | 3 | 2 | 1=bottle(coco+yw_l,0.5161); 2=bottle(yw_l,0.2959) |
| #45 | ehs_045_upc_202510_p02_003.jpeg | 2 | 4 | 1=cup(coco,0.612); 2=bottle(coco+yw_l,0.6043); 3=beaker(coco+lab_items,0.4899); 4=weighing_bottle(lab_items,0.2919) |

- 框坐标见 `a3_bbox_proposals.json`；用户确认结果（尚未收到）将追加于此。
- 用途：对象级bbox标注起点，用于训练/评估；未确认缺口前不用于训练/不宣称mAP/IoU收益。
