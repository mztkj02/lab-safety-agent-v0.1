# 切块COCO-s (full+2×2) 全链真实视频影子（round728）

- `scripts/benchmark_streaming_tiled.py`（只包装detector，未改主benchmark/默认）：每帧全图+2×2 tiles(重叠10%)→回映+NMS0.5→同一条ByteTrack+rules+fusion+slow链；`--max-frames 90` real-time；sensor fusion unavailable、slow模拟、不测精度。

| video | processed/90 | dropped | drop% | analysis_fps | p50 ms | p95 ms | validation | passed | events |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| video_spill_persist | 25 | 65 | 72.2% | **2.66** | 489.3 | 572.3 | all=True | True | 0 |
| video_ppe_persist | 26 | 64 | 71.1% | **2.78** | 486.4 | 555.3 | all=True | True | 2 |

## 结论
- 两视频均 **≥1FPS（2.66/2.78）、validation全true、benchmark_passed、ppe事件2**；但per-frame p50≈488ms → processed25/26/90，**drop71–72%**远差于COCO-s@640（processed84–85/drop~6%/9.3FPS）与@960（processed49–53/drop41–46%/5.3–5.8FPS）。
- 切块full+2×2的dev精度R66.8%/P83.42%/零GT0（容器Go三项满足）但**高掉帧→不能作流式默认**；定位：**离线/低采样/异步高精度候选或慢路径**；流式操作最佳仍COCO-s@640；@960低帧率折中。
- 全部均非验收/未改默认/无bbox validity；进程产物 `benchmark_video_tiled2x2_r728_{spill,ppe}/`+logs；包装 `scripts/benchmark_streaming_tiled.py`（TILED_MODE=full+2x2；默认UNSET）。
