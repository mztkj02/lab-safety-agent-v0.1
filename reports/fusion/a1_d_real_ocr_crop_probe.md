# A1-D 真实 RapidOCR crop 可行性探针（零 API，非盲 dev 8 图）

- 日期：2026-12-19T04:22:57+00:00；裁图来源：A4 独立视觉 guard 的 risk-bound objects（原图归一化bb边界校验）；raw crop，无放大/无调阈值；本地 RapidOCR；**只验D原料是否可读，不是召回/准确率**。
- 汇总：**{'samples': 8, 'crops_attempted': 44, 'crops_with_readable_text': 1, 'accepted_lines': 2, 'elapsed_s': 54.98, 'object_status_counts': {'no_readable_ocr_text': 43, 'accepted_readable_text': 1}, 'risk_types': {'reagent_management': 35, 'spill_or_obstruction': 6, 'food_or_drink': 1, 'ppe_missing': 2}}**

| sample | 组 | 绑定对象候选 | 有可读文字 | 读出行 |
|---|---|---:|---:|---|
| ehs_003_nefu_20240914_p03_004 | positive | 12 | 1 | 2 |
| ehs_028_nefu_20250929_p03_003 | positive | 1 | 0 | 0 |
| ehs_014_nefu_20240914_p04_018 | positive | 3 | 0 | 0 |
| ehs_044_bucea_2025_p06_022 | positive | 3 | 0 | 0 |
| commons_006 | normal | 6 | 0 | 0 |
| commons_016 | normal | 2 | 0 | 0 |
| commons_021 | normal | 8 | 0 | 0 |
| commons_042 | normal | 9 | 0 | 0 |

## 有可读文字的 crop（若有）

- ehs_003_nefu_20240914_p03_004 / o6 / reagent_management / container / label_claimed=readable / evidence_claimed=手写碳酸钙CaCO3标签可读: 碳酸(0.9868586361408234); CaC(0.8391801317532858)

## 逐对象状态

| sample | item | risk_types | category | claimed label | bb_px | crop | ms | status | raw rows | readable |
|---|---|---|---|---|---|---|---:|---|---:|---|
| ehs_003_nefu_20240914_p03_004 | o1 | reagent_management | container | illegible | [36, 69, 130, 216] | 94x147 | 3095 | no_readable_ocr_text | 0 | 0 |
| ehs_003_nefu_20240914_p03_004 | o2 | reagent_management | container | illegible | [32, 156, 102, 271] | 70x115 | 1368 | no_readable_ocr_text | 1 | 0 |
| ehs_003_nefu_20240914_p03_004 | o3 | reagent_management | container | illegible | [120, 145, 167, 236] | 47x91 | 1811 | no_readable_ocr_text | 0 | 0 |
| ehs_003_nefu_20240914_p03_004 | o4 | reagent_management | container | illegible | [170, 180, 218, 261] | 48x81 | 1052 | no_readable_ocr_text | 0 | 0 |
| ehs_003_nefu_20240914_p03_004 | o5 | reagent_management | container | illegible | [231, 138, 292, 261] | 61x123 | 2141 | no_readable_ocr_text | 0 | 0 |
| ehs_003_nefu_20240914_p03_004 | o6 | reagent_management | container | readable | [351, 124, 426, 243] | 75x119 | 1155 | accepted_readable_text | 2 | 2 |
| ehs_003_nefu_20240914_p03_004 | o7 | reagent_management | container | illegible | [415, 190, 462, 278] | 47x88 | 1818 | no_readable_ocr_text | 0 | 0 |
| ehs_003_nefu_20240914_p03_004 | o8 | reagent_management | container | illegible | [166, 76, 222, 191] | 56x115 | 1714 | no_readable_ocr_text | 0 | 0 |
| ehs_003_nefu_20240914_p03_004 | o9 | reagent_management | container | illegible | [221, 76, 278, 191] | 57x115 | 593 | no_readable_ocr_text | 0 | 0 |
| ehs_003_nefu_20240914_p03_004 | o10 | reagent_management | container | illegible | [332, 76, 393, 191] | 61x115 | 2056 | no_readable_ocr_text | 1 | 0 |
| ehs_003_nefu_20240914_p03_004 | o11 | reagent_management | container | illegible | [106, 69, 162, 174] | 56x105 | 956 | no_readable_ocr_text | 0 | 0 |
| ehs_003_nefu_20240914_p03_004 | o12 | spill_or_obstruction | spill_or_mark |  | [286, 277, 370, 330] | 84x53 | 1058 | no_readable_ocr_text | 0 | 0 |
| ehs_028_nefu_20250929_p03_003 | o4 | reagent_management | container | illegible | [0, 0, 65, 53] | 65x53 | 882 | no_readable_ocr_text | 0 | 0 |
| ehs_014_nefu_20240914_p04_018 | o2 | reagent_management | container | illegible | [117, 145, 148, 191] | 31x46 | 1703 | no_readable_ocr_text | 0 | 0 |
| ehs_014_nefu_20240914_p04_018 | o5 | food_or_drink | food_drink | illegible | [362, 156, 417, 261] | 55x105 | 3184 | no_readable_ocr_text | 0 | 0 |
| ehs_014_nefu_20240914_p04_018 | o10 | spill_or_obstruction | equipment |  | [210, 138, 274, 174] | 64x36 | 1475 | no_readable_ocr_text | 0 | 0 |
| ehs_044_bucea_2025_p06_022 | o1 | spill_or_obstruction | container | illegible | [0, 269, 79, 400] | 79x131 | 945 | no_readable_ocr_text | 0 | 0 |
| ehs_044_bucea_2025_p06_022 | o2 | spill_or_obstruction | container | illegible | [73, 238, 145, 339] | 72x101 | 1222 | no_readable_ocr_text | 0 | 0 |
| ehs_044_bucea_2025_p06_022 | o3 | spill_or_obstruction | container | illegible | [65, 303, 198, 426] | 133x123 | 596 | no_readable_ocr_text | 0 | 0 |
| commons_006 | o6 | ppe_missing | person |  | [100, 83, 275, 318] | 175x235 | 1425 | no_readable_ocr_text | 0 | 0 |
| commons_006 | o12 | ppe_missing | person |  | [425, 50, 500, 334] | 75x284 | 2181 | no_readable_ocr_text | 0 | 0 |
| commons_006 | o2 | reagent_management | container |  | [400, 50, 430, 107] | 30x57 | 1080 | no_readable_ocr_text | 0 | 0 |
| commons_006 | o3 | reagent_management | container |  | [420, 33, 470, 107] | 50x74 | 452 | no_readable_ocr_text | 0 | 0 |
| commons_006 | o4 | reagent_management | container |  | [440, 126, 490, 194] | 50x68 | 1026 | no_readable_ocr_text | 0 | 0 |
| commons_006 | o5 | reagent_management | container |  | [400, 133, 440, 194] | 40x61 | 1313 | no_readable_ocr_text | 0 | 0 |
| commons_016 | o2 | reagent_management | container | illegible | [330, 75, 490, 132] | 160x57 | 1601 | no_readable_ocr_text | 0 | 0 |
| commons_016 | o1 | spill_or_obstruction | container | illegible | [390, 176, 475, 237] | 85x61 | 1095 | no_readable_ocr_text | 0 | 0 |
| commons_021 | o3 | reagent_management | glassware |  | [165, 193, 180, 228] | 15x35 | 1153 | no_readable_ocr_text | 0 | 0 |
| commons_021 | o4 | reagent_management | glassware |  | [180, 193, 195, 228] | 15x35 | 411 | no_readable_ocr_text | 0 | 0 |
| commons_021 | o5 | reagent_management | glassware |  | [200, 193, 215, 228] | 15x35 | 341 | no_readable_ocr_text | 0 | 0 |
| commons_021 | o6 | reagent_management | glassware |  | [225, 193, 240, 228] | 15x35 | 256 | no_readable_ocr_text | 0 | 0 |
| commons_021 | o7 | reagent_management | glassware |  | [295, 105, 370, 206] | 75x101 | 168 | no_readable_ocr_text | 0 | 0 |
| commons_021 | o8 | reagent_management | glassware |  | [290, 188, 350, 257] | 60x69 | 462 | no_readable_ocr_text | 0 | 0 |
| commons_021 | o9 | reagent_management | glassware |  | [350, 156, 420, 228] | 70x72 | 814 | no_readable_ocr_text | 0 | 0 |
| commons_021 | o10 | reagent_management | glassware |  | [350, 213, 400, 271] | 50x58 | 1343 | no_readable_ocr_text | 0 | 0 |
| commons_042 | o2 | reagent_management | equipment |  | [165, 168, 295, 267] | 130x99 | 941 | no_readable_ocr_text | 0 | 0 |
| commons_042 | o3 | reagent_management | glassware |  | [175, 168, 190, 253] | 15x85 | 2544 | no_readable_ocr_text | 0 | 0 |
| commons_042 | o4 | reagent_management | glassware |  | [195, 168, 210, 253] | 15x85 | 880 | no_readable_ocr_text | 0 | 0 |
| commons_042 | o5 | reagent_management | glassware |  | [210, 168, 225, 253] | 15x85 | 803 | no_readable_ocr_text | 0 | 0 |
| commons_042 | o6 | reagent_management | glassware |  | [235, 168, 250, 253] | 15x85 | 793 | no_readable_ocr_text | 0 | 0 |
| commons_042 | o7 | reagent_management | glassware |  | [260, 168, 275, 253] | 15x85 | 765 | no_readable_ocr_text | 0 | 0 |
| commons_042 | o8 | reagent_management | glassware |  | [305, 118, 365, 267] | 60x149 | 866 | no_readable_ocr_text | 0 | 0 |
| commons_042 | o9 | reagent_management | glassware |  | [360, 162, 410, 267] | 50x105 | 1221 | no_readable_ocr_text | 0 | 0 |
| commons_042 | o10 | reagent_management | glassware |  | [400, 162, 430, 253] | 30x91 | 2150 | no_readable_ocr_text | 0 | 0 |

## 结论边界
- 这是**A4独立模型候选区域**的 crop OCR，不等于最优标签区域 crop；若读不出，D用这些box无料；可尝试让第二意见专门给标签bbox或更高清原图，但不能把读不出当标签缺失。
- 不修改任何配置/默认/规则/权重；未碰blind_v1；不是准确率验收。


## 结论（Lead 读后）

- 扫描 **A4独立模型8张非盲dev的全部绑定候选对象44个 crop**：仅 **1/44 crop 有可读文字**（`ehs_003` o6：`碳酸` 0.987 / `CaC` 0.839；75×119px），其余 **43/44 无可读文字**；总耗时约55s（约1.25s/crop，RapidOCR已加载）。
- **那唯一的可读crop并非OCR新发现**：A4 VLM原claim已是 `label=readable, evidence=手写碳酸钙CaCO3标签可读`；RapidOCR读出“碳酸/CaC”与VLM一致（可能截断CaCO3）。**没有任何“VLM说不可读/缺失→OCR读出文字”的反证，也没有给规则新增 `ocr_label` 身份/hazard事实**。
- 因此：**A1-D 在“A4独立模型给的候选框”上没有真实原料/收益证据**（43个无字+1个已知可读）；不能证明D可改善召回/FPR，不建议扩。若继续D，需要更高清原图或由第二意见**专门给标签region的高倍 zoom crop**（不是整瓶 bb）；否则D停在原型即可。
- 这是零API/非盲dev探测；未做真实规则重算/不改主流程/不碰blind_v1；不是准确率验收。
