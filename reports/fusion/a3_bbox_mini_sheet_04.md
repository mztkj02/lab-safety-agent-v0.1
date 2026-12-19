# A3 对象级bbox人审小联系表 V2c 第四批（#25/#37/#36/#22；预生成待 Lead 审核，**未发用户**）

- 生成：2026-12-19 17:44（Asia/Shanghai）；脚本：`scripts/make_bbox_sheet04_r741.py`（零API；仅读 `a3_bbox_proposals_v2.json`、当前 `a3_labeling_filled.csv`、原图与已有 confirmations 作排除校验）。
- 图：`a3_bbox_mini_sheet_04.png`（1640×1360，2×2，同 sheet03 风格：深底、藏青表头、msyh.ttc 22px、绿色 `#00FF9D` 5px 框、26×33 绿底深色编号牌）；阅读顺序 **TL→TR→BL→BR** = #25→#37→#36→#22。
- 候选框池：**V2 ensemble**（COCO n/s/m/l + YW l/m；NMS0.5；不含 lab_items）；绿色编号=候选容器框；**待用户确认，未确认前不是对象级GT**。本表未叠加 tiled/full 等其它来源。
- 表头“你标容器数”= **当前 `a3_labeling_filled.csv` 的 `container_count_gt`**；本表4张的 CSV 值与 V2 JSON `gtC` 一致，均为非≈（`single_user_wechat`、`approx=false`）。
- 旧GT变动提醒：#14/#18/#19/#28/#41/#42/#45 的旧GT在人审bbox后可能已更新（当前CSV： #14=3、#18=2、#19=1、#28=2、#41=4、#42=4、#45=5）；**sheet04 不含这8张已确认图**，四张所选图的“你标容器数”取当前CSV值（#25=2、#37=4、#36=7、#22=9）。本任务未改动任何已有 sheet / JSON / CSV / blind / 默认。

## 4图映射表（contact_index → 图）

| 位置 | contact_index | image | gtC（当前CSV 你标容器数） | 候选框数 | approx | 每框 class / conf / sources |
|---|---|---|---:|---:|---|---|
| TL | #25 | ehs_025_nefu_20250708_p04_022.jpeg | 2 | 7 | false | 1=bottle(0.8004,coco_l); 2=storage bottle(0.5879,m:lab_terms); 3=storage bottle(0.5622,m:lab_terms); 4=storage bottle(0.5575,m:lab_terms); 5=storage bottle(0.3441,m:lab_terms); 6=storage bottle(0.3185,m:lab_terms); 7=storage bottle(0.3080,yw_l) |
| TR | #37 | ehs_037_upc_mechatronic_2025_p02_008.jpeg | 4 | 1 | false | 1=storage bottle(0.2565,yw_l) |
| BL | #36 | ehs_036_shu_2023_06_p04_006.jpeg | 7 | 1 | false | 1=storage bottle(0.3203,yw_l) |
| BR | #22 | ehs_022_nefu_20250708_p04_015.jpeg | 9 | 5 | false | 1=bottle(0.8553,coco_s); 2=bottle(0.8045,coco_m); 3=bottle(0.7754,coco_s); 4=bottle(0.6726,coco_s); 5=bottle(0.3368,coco) |

合计：4 图，14 个候选框（7+1+1+5）；全部 non-≈；全部单图候选框数 ≤8；GT 覆盖 2 / 4 / 7 / 9（1–3桶1张、4–10桶3张）。

### 每框明细（原图像素坐标 xyxy；框号=图上绿色编号）

**TL #25 `ehs_025_nefu_20250708_p04_022.jpeg`（582×347；gtC=2；7框）**

| 框号 | class | conf | sources | xyxy(orig px) |
|---:|---|---:|---|---|
| 1 | bottle | 0.8004 | coco_l | [148.4, 225.0, 184.8, 318.7] |
| 2 | storage bottle | 0.5879 | m:lab_terms | [358.7, 141.6, 388.5, 195.9] |
| 3 | storage bottle | 0.5622 | m:lab_terms | [280.2, 252.0, 294.2, 304.2] |
| 4 | storage bottle | 0.5575 | m:lab_terms | [477.9, 213.0, 503.1, 253.5] |
| 5 | storage bottle | 0.3441 | m:lab_terms | [460.5, 223.8, 484.2, 257.1] |
| 6 | storage bottle | 0.3185 | m:lab_terms | [369.8, 238.0, 391.5, 270.0] |
| 7 | storage bottle | 0.3080 | yw_l | [360.8, 72.4, 377.2, 114.5] |

**TR #37 `ehs_037_upc_mechatronic_2025_p02_008.jpeg`（394×257；gtC=4；1框）**

| 框号 | class | conf | sources | xyxy(orig px) |
|---:|---|---:|---|---|
| 1 | storage bottle | 0.2565 | yw_l | [266.8, 55.5, 314.3, 108.4] |

**BL #36 `ehs_036_shu_2023_06_p04_006.jpeg`（693×520；gtC=7；1框）**

| 框号 | class | conf | sources | xyxy(orig px) |
|---:|---|---:|---|---|
| 1 | storage bottle | 0.3203 | yw_l | [573.5, 105.7, 631.4, 282.6] |

**BR #22 `ehs_022_nefu_20250708_p04_015.jpeg`（554×347；gtC=9；5框）**

| 框号 | class | conf | sources | xyxy(orig px) |
|---:|---|---:|---|---|
| 1 | bottle | 0.8553 | coco_s | [156.9, 78.4, 244.6, 247.6] |
| 2 | bottle | 0.8045 | coco_m | [220.4, 112.3, 313.8, 260.2] |
| 3 | bottle | 0.7754 | coco_s | [80.5, 73.1, 175.7, 235.8] |
| 4 | bottle | 0.6726 | coco_s | [294.0, 130.8, 371.1, 266.4] |
| 5 | bottle | 0.3368 | coco | [366.4, 134.0, 450.0, 274.6] |

## Shortlist（排除8张已确认 + 8张非numeric/unknown后，数值GT且有候选框的15张）

排除依据：已确认8张 `#14,#19,#28,#42,#18,#34,#41,#45`；非数值/unknown 8张 `#02,#04,#05,#06,#07,#12,#13,#15`；numeric 但 0 候选框 14张 `#08,#09,#10,#11,#20,#21,#27,#29,#30,#31,#38,#40,#43,#44`（0框图不可用于框级确认，未选）。

| contact_index | image | gtC(当前CSV) | approx | n_after_nms=候选框数 | 结果 |
|---|---|---:|---|---:|---|
| #01 | ehs_001_nefu_20240914_p03_000.jpeg | 8 | false | 2 | 备选；2框均 bottle(coco_s) |
| #03 | ehs_003_nefu_20240914_p03_004.jpeg | 16 | false | 15 | 未选：>8框 |
| #16 | ehs_016_nefu_20240914_p04_020.jpeg | 12 | false | 11 | 未选：>8框（高GT备选，见下） |
| #17 | ehs_017_nefu_20250708_p03_001.jpeg | 10 | true≈ | 6 | 未选：≈ |
| #22 | ehs_022_nefu_20250708_p04_015.jpeg | 9 | false | 5 | **选中 BR** |
| #23 | ehs_023_nefu_20250708_p04_016.jpeg | 37 | true≈ | 30 | 未选：≈且30框 |
| #24 | ehs_024_nefu_20250708_p04_018.jpeg | 12 | false | 15 | 未选：>8框 |
| #25 | ehs_025_nefu_20250708_p04_022.jpeg | 2 | false | 7 | **选中 TL** |
| #26 | ehs_026_nefu_20250708_p04_023.jpeg | 5 | true≈ | 11 | 未选：≈且>8框 |
| #32 | ehs_032_nefu_20250929_p05_019.jpeg | 2 | false | 1 | 备选；与#25同GT桶，1框仅 bottle |
| #33 | ehs_033_shu_2023_06_p02_002.jpeg | 15 | true≈ | 16 | 未选：≈且>8框 |
| #35 | ehs_035_shu_2023_06_p04_005.jpeg | 55 | true≈ | 16 | 未选：≈且>8框 |
| #36 | ehs_036_shu_2023_06_p04_006.jpeg | 7 | false | 1 | **选中 BL** |
| #37 | ehs_037_upc_mechatronic_2025_p02_008.jpeg | 4 | false | 1 | **选中 TR** |
| #39 | ehs_039_nefu_20250429_p03_001.jpeg | 12 | true≈ | 7 | 未选：≈（高GT低框备选，见下） |

## 选择理由（为什么是这4张）

- 硬约束：排除已确认8张；只取 numeric（当前CSV `container_count_gt` 为整数）、非≈、候选框 1–8 个的图。15张候选中**非≈且≤8框的只有6张**：`#01(8/2)、#22(9/5)、#25(2/7)、#32(2/1)、#36(7/1)、#37(4/1)`；从中取4张。
- **#25（TL；gt2/7框）**：覆盖最低 GT 桶（1–3）；7框中 6框为低阈值 storage bottle（m:lab_terms/yw_l，0.31–0.59）+1框 coco_l bottle；小目标多、有窄框（#3仅19px宽）；用来检验“候选偏多/是否重复/是否容器”的边界。非≈。
- **#37（TR；gt4/1框）**：覆盖 4–10 GT 桶；仅1框 storage bottle(yw_l,0.2565)，是 V2 池极低召回/漏框案例（1框 vs GT4），用于确认“漏几个”。非≈。
- **#36（BL；gt7/1框）**：与#37同属低框数，但场景为白色大桶货架；仅1框 storage bottle(yw_l,0.3203)，GT7，覆盖中高 GT 且低框数；与#37的1框/不同图像尺度形成对照。非≈。
- **#22（BR；gt9/5框）**：GT 最高的一张（4–10桶上限）；5框全为 coco bottle（0.8553/0.8045/0.7754/0.6726/0.3368），class 多样性与#25/#37/#36的 storage bottle 互补；5框 vs GT9，可同时确认框质量与漏框数。非≈。
- 4张合计14框（与 sheet03 相同），人工负担可控；GT 2/4/7/9 与候选框 7/1/1/5 均拉开梯度。
- **取舍说明（高GT>10未覆盖）**：在“非≈且≤8框”下没有 >10 GT 的图可选（#01=8、#22=9已是上限）；高GT的 #16(gt12/11框) / #24(gt12/15框) 超8框，#23/#33/#35 为≈且16–30框，#39(gt12≈/7框) 虽≤8框但为≈。若 Lead 同意放宽（>8框或接受≈），高GT首选换入 **#39(≈，gt12/7框)** 或 **#16(非≈，gt12/11框)**，可替 #36 或 #25。
- 备选未选：#01(gt8/2框，全 bottle coco_s)、#32(gt2/1框，与#25 GT桶重复) 均非≈≤8框，若 Lead 想换更轻的图可替换。

## 待办 / 边界

- **未发用户**：等 Lead 审核 sheet04 后再发微信；用户回复前所有绿框只是候选，不是对象GT；未写确认 JSON、未改CSV、未改默认/blind/training。
- 本表只陈述候选框类别/置信度/来源与当前GT，不宣称 bbox IoU/mAP 或验收；V2 仍是 post-hoc dev、非独立holdout。
- 复现：`python scripts/make_bbox_sheet04_r741.py`（固定读取上述输入，只写 `a3_bbox_mini_sheet_04.png`；摘要打印到 stdout）。脚本校验：chosen 不在已确认记录、CSV gt 为整数、`n_after_nms==len(proposals)>0`、CSV/JSON approx 一致、图存在且尺寸一致、标题不溢出、PNG 可重开且1640×1360。
