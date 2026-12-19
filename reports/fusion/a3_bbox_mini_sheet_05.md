# A3 对象级bbox人审小联系表 V2d 第五批（严格≤10框：#32/#40/#01/#39；高召回union；待发/Lead审核用）

- 图：`a3_bbox_mini_sheet_05.png`（1640×1360；SHA256 `D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\a3_bbox_mini_sheet_05.png` 如一致；bytes 1414109）；脚本 `scripts/make_bbox_sheet05_r743.py`；零API；V2 ∪ tiled full ∪ tiled tiles2x2，跨源贪心NMS IoU0.5；共12框。
- **选择**：排除12张已确认图后，非≈且≤10框的union图只有#32/#40/#01三张；第4张选近似图#39（7框、union无新增；表头已标≈）。主脚本原#16(22框)太密已改CHOSEN为严格≤10方案。
- **未确认前候选框不是GT**；#39为≈近似GT12；其余#32 GT2/#40 GT4/#01 GT8。

| 位置 | # | image | 你标GT | ≈? | V2/full/2x2原始框 | 合并后候选 |
|---|---|---|---:|---|---:|---:|
| TL | #32 | ehs_032_nefu_20250929_p05_019.jpeg | 2 | False | 1/0/0 | **1** |
| TR | #40 | ehs_040_nefu_20250429_p04_009.jpeg | 4 | False | 0/0/2 | **2** |
| BL | #01 | ehs_001_nefu_20240914_p03_000.jpeg | 8 | False | 2/2/2 | **2** |
| BR | #39 | ehs_039_nefu_20250429_p03_001.jpeg | 12 | True | 7/3/2 | **7** |

## 每框明细（原图像素xyxy；编号=图上绿框；来源标记V2/tiled）

### #32（ehs_032_nefu_20250929_p05_019.jpeg；GT=2；1框）
| box | class | conf | sources | xyxy | 说明 |
|---:|---|---:|---|---|---|
| 1 | bottle | 0.2599 | V2:m:broad_bottle | [88.1, 72.5, 160.0, 401.1] | V2 only |

### #40（ehs_040_nefu_20250429_p04_009.jpeg；GT=4；2框）
| box | class | conf | sources | xyxy | 说明 |
|---:|---|---:|---|---|---|
| 1 | bottle | 0.5975 | tiled:tiles2x2 | [392.2, 164.5, 439.2, 258.8] | tile边界截断提醒；tiled only |
| 2 | bottle | 0.3652 | tiled:tiles2x2 | [433.4, 164.5, 493.6, 251.7] | tile边界截断提醒；tiled only |

### #01（ehs_001_nefu_20240914_p03_000.jpeg；GT=8；2框）
| box | class | conf | sources | xyxy | 说明 |
|---:|---|---:|---|---|---|
| 1 | bottle | 0.9132 | V2:coco_s + tiled:full + tiled:tiles2x2 | [64.68, 22.85, 125.3, 147.99] | 双源命中 |
| 2 | bottle | 0.912 | V2:coco_s + tiled:full + tiled:tiles2x2 | [136.25, 35.31, 193.15, 151.42] | tile边界截断提醒；双源命中 |

### #39（ehs_039_nefu_20250429_p03_001.jpeg；GT=12≈；7框）
| box | class | conf | sources | xyxy | 说明 |
|---:|---|---:|---|---|---|
| 1 | bottle | 0.8519 | V2:coco + tiled:full + tiled:tiles2x2 | [186.2, 190.6, 226.2, 290.7] | 双源命中 |
| 2 | bottle | 0.7828 | V2:coco_m + tiled:full + tiled:tiles2x2 | [126.6, 242.3, 155.9, 297.6] | 双源命中 |
| 3 | cup | 0.5615 | V2:coco_m + tiled:full | [94.4, 228.1, 118.0, 260.6] | 双源命中 |
| 4 | storage bottle | 0.469 | V2:yw_l | [127.9, 0.0, 144.8, 28.0] | V2 only |
| 5 | cup | 0.4119 | V2:coco_m | [131.4, 174.9, 154.9, 206.1] | V2 only |
| 6 | bottle | 0.3897 | V2:l:broad_bottle | [47.0, 154.5, 60.8, 178.2] | V2 only |
| 7 | bottle | 0.3095 | V2:m:lab_terms | [156.9, 223.5, 183.3, 271.0] | V2 only |

## 使用方式（微信回）
- 每图回：`#32：1是/不是…；漏N`（只回是/不是容器+漏几个，不用描述物体；不必管类别名）；例：`#32：1不是；漏0`。
- #39为近似GT12且仅7个候选，请特别看是否还有明显容器没框到。
- 人工回复后由 `record_bbox_confirmations.py`/Lead手动核对并更新confirmations；不改CSV直到核对。
- 边界：特选非随机小表；仅用于对象框标注；非mAP/非验收；#32/#40/#01/#39均为CSV非≈/#39≈；不碰blind。
