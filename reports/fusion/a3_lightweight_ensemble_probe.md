# 轻量容器ensemble（COCO-s + YOLO-World-s）与FPS可行性 — post-hoc dev

- 37容器GT图（GT241，7≈）；conf0.25/imgsz640/CPU；跨源/跨类贪心NMS IoU0.5；零API/训练/不碰blind/默认；post-hoc dev，无bbox GT，非验收。
- 延迟为纯predict估计（模型预加载；不含解码/guard/gateway/rules/IO）：COCO-n45.6ms、COCO-s78.9ms、YW-s(lab_terms)95.1ms；组合顺序相加。

| ensemble | TP/FP/FN | P | R | F1 | anyhit | 零GT图/框 | buckets 1-3/4-10/>10 | 估计延迟ms → FPS |
|---|---:|---:|---:|---:|---|---|---|---:|
| coco_s | 116/3/125 | 0.9748 | 48.13% | 0.6444 | 19/26 | 0图/0框 | 46.2/30.4/54.7% | 78.9 → 12.7 FPS |
| coco_s+yw_s_lab | 125/7/116 | 0.947 | 51.87% | 0.6702 | 19/26 | 1图/1框 | 50.0/37.5/57.2% | 174.0 → 5.7 FPS |
| coco_s+yw_s_both | 126/7/115 | 0.9474 | 52.28% | 0.6738 | 19/26 | 1图/1框 | 50.0/39.3/57.2% | — → — FPS |
| coco_n+s | 126/3/115 | 0.9767 | 52.28% | 0.6811 | 19/26 | 0图/0框 | 46.2/39.3/57.9% | 124.5 → 8.0 FPS |
| coco_n+s+yw_s_lab | 131/8/110 | 0.9424 | 54.36% | 0.6895 | 19/26 | 1图/1框 | 50.0/42.9/59.1% | 219.6 → 4.6 FPS |

- 单YOLO-World-s：lab_terms R26.56/P94.12/anyhit18/26/零GT1图1框；broad_bottle R24.9/P96.77/零GT0。
- **结论**：轻量COCO-n+s（2模型）R52.28/P97.67/**零GT0**、检测估124.5ms≈8FPS；加YW-s(lab_terms) R54.36/P94.24/零GT1图1框、估219.6ms≈4.55FPS。**明显优于现流式COCO nano代理R35.68**，且检测延迟有余量支持≥1FPS（全链流式待测）；但仍<60% R/4–10桶<50% Go线，无bbox GT、post-hoc dev→非验收；可作**流式影子候选**（先影子基准，不改默认）。
- 文件：`a3_lightweight_ensemble_probe.json`（summary+per_image_boxes for yw_s prompts）；建议下一步：将COCO-n+s(或+YW-s)作为影子容器lane跑现有streaming benchmark验证全链FPS，再决定是否替换/并行。
