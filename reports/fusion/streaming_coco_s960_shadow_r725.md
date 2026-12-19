# COCO-s @ imgsz960 全链真实视频影子（round725）

- `scripts/benchmark_streaming.py --video data/web_video/<v>.mp4 --detector yolo --weights D:\XHHinfo\tmp\coco_yolo11s.pt --imgsz 960 --max-frames 90` real-time；其余同round723/724（sensor fusion unavailable、slow模拟、不测精度）。

| video | processed/90 | dropped | drop% | analysis_fps | p50 ms | p95 ms | max ms | validation | passed | events |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| video_spill_persist | 49 | 41 | 45.6% | **5.31** | 306.7 | 352.4 | 1325.6 | all=True | True | 0 |
| video_ppe_persist | 53 | 37 | 41.1% | **5.82** | 306.1 | 372.3 | 873.2 | all=True | True | 1 |

## 结论/取舍
- **仍 benchmark_passed、validation全true、≥1FPS（5.31/5.82）**；但processed49/53（drop41/37=45.6/41.1%）远差于COCO-s@640（processed84/85，drop~6%，9.3FPS）。单帧p50≈306ms跟不上源15fps，latest_wins丢帧严重→不适合作为监控流默认；可作**离线/低采样/异步高精度候选**（A3容器R56.02/P97.12/零GT0 vs640 R48.13）。
- 操作结论：流式最佳轻量候选仍是**COCO-s@640**（3视频~9.3FPS、drop~6–7%、validation/passed、A3 R48.13）；960仅在能接受掉帧/异步时使用；二者均未达到Go/验收，不改默认。
- 产物：`reports/streaming/benchmark_video_coco_s960_r725_{spill,ppe}/`+logs；`a3_coco_s_imgsz_probe.json/.md`。
