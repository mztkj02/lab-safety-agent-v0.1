# 真实项目视频 × 真实YOLO 流式影子benchmark：3视频复验（nano vs COCO-s；round724）

- 3段项目真实视频：`video_spill_persist`（round723）＋`video_food_transient`、`video_ppe_persist`（round724）；`scripts/benchmark_streaming.py --video ... --detector yolo --weights <abs> --max-frames 90` real-time；真实Ultralytics detector + ByteTrack + rules + fusion(available) + slow模拟；每视频nano/COCO-s各一run。
- 限制：3 short videos 90 frames each；sensor provider unavailable（sensor fusion未注入）；slow VLM/OCR/chemical为模拟sleep；benchmark不测检测精度（A3 COCO-s R48.13/P97.48/零GT0 vs nano35.68另见）。

| video | detector | processed/90 | dropped | drop% | analysis_fps | p50 ms | p95 ms | max ms | validation | passed | events |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| video_food_transient | nano | 85 | 5 | 5.6% | **9.50** | 36.1 | 46.8 | 768.6 | all=True | True | 0 |
| video_food_transient | coco_s | 84 | 6 | 6.7% | **9.35** | 72.5 | 113.7 | 799.5 | all=True | True | 0 |
| video_ppe_persist | nano | 85 | 5 | 5.6% | **9.49** | 34.6 | 46.7 | 747.7 | all=True | True | 1 |
| video_ppe_persist | coco_s | 84 | 6 | 6.7% | **9.34** | 68.1 | 96.0 | 826.3 | all=True | True | 1 |
| video_spill_persist | nano | 78 | 12 | 13.3% | **8.72** | 33.2 | 42.8 | 1437.8 | all=True | True | 0 |
| video_spill_persist | coco_s | 83 | 7 | 7.8% | **9.24** | 77.1 | 131.4 | 914.3 | all=True | True | 0 |

## 汇总/结论
- 3视频共270帧：nano处理248/掉22；COCO-s处理251/掉19；COCO-s FPS 9.24–9.35、nano8.72–9.50；两者均全链≥1FPS（~9×余量）且validation/passed全true。
- COCO-s单帧p50约68–77ms/p95 96–131ms（nano33–36/43–47ms，约2×）但余量足够；本3短run处理/掉帧还略优，**不宣称普遍更快/更少掉帧**（调度/短run抖动）。
- ppe视频：两者均project_ground_truth_events=true、各出1事件；spill/food 0事件。事件数不是检测准确率。
- **候选结论**：COCO-s已过3真实视频全链影子（≥1FPS、validation、passed）＋A3容器R48.13/P97.48/零GT0，远好于现nano R35.68；可作**流式容器proxy替换候选**（可选经CLI `--weights D:\XHHinfo\tmp\coco_yolo11s.pt` 影子；**本轮未改默认/未宣称验收**）。仍<60% R/4–10桶30.4%、无bbox验证；sensor fusion边界未变。
- 报告JSON：`streaming_coco_s_shadow_r724.json`；benchmark产物在`reports/streaming/benchmark_video_*_r724_*` + logs；spill见round723目录。
