# A3 对象级bbox人审小联系表 V2（4图；待用户确认，非金标）

- 图：`a3_bbox_mini_sheet_02_v2.png`；候选框来自V2 ensemble（COCO n/s/m/l + YW l/m；NMS0.5；排除lab_items）；绿色编号框=候选容器；**未确认前不是对象级GT**。
- 取代上一张版本（若上一张已查看/回复仍有效，按你已回复的也收）。

| # | image | 你之前标容器数 | 候选框数 | 框来源 |
|---|---|---:|---:|---|
| #14 | ehs_014_nefu_20240914_p04_018.jpeg | 4 | 4 | 1=bottle(coco_l,0.6637); 2=storage bottle(yw_l,0.6631); 3=bottle(coco_s,0.4705); 4=bottle(coco_l,0.3446) |
| #19 | ehs_019_nefu_20250708_p03_004.jpeg | 2 | 2 | 1=bottle(yw_l,0.6513); 2=bottle(yw_l,0.2789) |
| #28 | ehs_028_nefu_20250929_p03_003.jpeg | 3 | 2 | 1=bottle(coco_l,0.7106); 2=bottle(coco_l,0.6696) |
| #42 | ehs_042_nefu_20250429_p05_020.jpeg | 5 | 4 | 1=cup(coco_l,0.5582); 2=cup(coco_m,0.5145); 3=storage bottle(yw_l,0.4428); 4=bottle(l:broad_bottle,0.2571) |

- 回复示例：“#14：1是、2是、3不是、4是”；“#19：1、2是”；“#28：1、2是，漏1个”；“#42：1、2、3是，4不是/漏1个”。不是容器/重复/漏几个请指出；不用画框。
- 坐标见 `a3_bbox_proposals_v2.json`；收到回复后记录人工确认框，才可当对象级标签用于微调/评估。
