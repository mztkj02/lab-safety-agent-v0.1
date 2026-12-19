# 真实项目视频 × 真实YOLO 流式影子benchmark（round723；COCO-s vs yolo11n）

- 输入：`data/web_video/video_spill_persist.mp4`（真实项目短视频）；`scripts/benchmark_streaming.py --video ... --detector yolo --weights <本地绝对路径> --max-frames 90 --out ...`；real-time pacing；真实Ultralytics YOLO + ByteTrack + rules + sensor fusion(available) + slow path模拟；`max-frames 90`。
- 限制：仅1段视频/90帧；sensor fusion unavailable（无sensor provider）；slow VLM/OCR/chemical是模拟sleep，不测真实慢链/准确率；benchmark不测检测精度（精度另见A3 COCO-s：R48.13/P97.48/零GT0）。

| 检测权重 | processed/90 | dropped | drop% | analysis_fps | p50 ms | p95 ms | max ms | validation | benchmark_passed |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| yolo11n (baseline) | 78 | 12 | 13.33% | **8.72** | 33.2 | 42.8 | 1437.8 | all=True {'source_ok': True, 'frames_nonzero': True, 'detector_ok': True, 'tracking_ok': True, 'target_1fps': True, 'slow_path_ok': True} | True |
| COCO-s (candidate) | 83 | 7 | 7.78% | **9.24** | 77.1 | 131.4 | 914.3 | all=True {'source_ok': True, 'frames_nonzero': True, 'detector_ok': True, 'tracking_ok': True, 'target_1fps': True, 'slow_path_ok': True} | True |

## 结论
- 两者全链均 **≥1FPS（~9×余量）且 benchmark_passed**，detector/tracking/slow_path/source/frames/target1fps validation全true；COCO-s p50 77.1ms/p95 131.4ms（比nano慢）但本run processed83 vs78、drop7.8% vs13.3%、analysis9.24 vs8.72（短run/调度抖动，不代表普遍更快）。
- A3 dev同模型COCO-s容器R48.13%/P97.48/零GT0/anyhit19，远好于nano R35.68%；→**COCO-s可作流式容器proxy替换/并行候选，先影子**；仍<60% R/4–10桶30.4%及无bbox验证→不宣称验收；本轮未改默认权重/配置。
- 注意：`benchmark_streaming.py --synthetic --detector yolo` 的synthetic分支在脚本内只认synthetic_detector/None，会忽略--detector yolo（产出detector=unavailable/benchmark失败，非FPS问题）；因此真实YOLO基准须用`--video`项目视频路径（本次）。该发现记录但不改主脚本。
- 报告JSON：`reports/streaming/benchmark_video_nano_r723/`、`benchmark_video_coco_s_r723/`（各summary/synthetic?/video JSON+log）。
- 下一步可选：在另两段项目视频与全量测试上重复COCO-s影子验证；再考虑配置候选（默认仍nano），并检查证据链/回滚/测试；sensor fuse仍unavailable是既有边界。
