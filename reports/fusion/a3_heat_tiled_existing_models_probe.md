# 已有热源模型 × 2×2切块（lab_items / chemeq25）— post-hoc dev 热源

- 43热源GT10；conf.25/imgsz640/CPU；tiles2x2 overlap10%回映+NMS0.5；无训练/blind/默认；非验收。

| model | TP/GT | P | R | anyhit | 零热源FP图/框 | sec |
|---|---:|---:|---:|---|---|---:|
| lab_items_tiles2x2 | 0/10 | None | 0.0% | 0/8 | 0/35 / 0 | 30.7 |
| chemeq25_tiles2x2 | 0/10 | None | 0.0% | 0/8 | 0/35 / 0 | 6.2 |

- 若仍0–1/10→热源全部零样本/切块路线终止；需人工热源/active heat框+专项微调。
