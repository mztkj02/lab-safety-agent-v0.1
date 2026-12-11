# Streaming benchmark

- Generated: 2026-12-11T08:44:56.250025+00:00
- Overall: **passed** (includes source/detector/tracker/slow-path and synthetic ground-truth checks)
- Pacing: **realtime**
- Fast latency is capture-to-fast-result; slow tasks are asynchronous and reported separately.
- Project-video events use real local YOLO. Synthetic events/sensors validate orchestration only.

| Case | Detector | Frames | Analysis FPS | p50 ms | p95 ms | Queue max | Drop rate | Events | RSS peak MiB | GPU peak MiB | ≥1 FPS |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| video_food_transient | real ultralytics YOLO (yolov8n.pt) | 119 | 9.972 | 22.31 | 26.72 | 2 | 0.8% | 0 | 515.2 | n/a | PASS |
| video_ppe_persist | real ultralytics YOLO (yolov8n.pt) | 120 | 10.061 | 22.65 | 26.05 | 1 | 0.0% | 0 | 517.9 | n/a | PASS |
| video_spill_persist | real ultralytics YOLO (yolov8n.pt) | 120 | 10.053 | 22.07 | 24.18 | 1 | 0.0% | 0 | 519.4 | n/a | PASS |
| synthetic_stream | synthetic color segmentation (not real accuracy) | 180 | 15.065 | 2.64 | 3.86 | 1 | 0.0% | 7 | 487.9 | n/a | PASS |

## Slow-path scheduling

| Case | Scheduled | Completed | Rejected | Cooldown skipped | Slow p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| video_food_transient | 15 | 15 | 0 | 126 | 40.55 |
| video_ppe_persist | 15 | 15 | 0 | 129 | 40.77 |
| video_spill_persist | 15 | 15 | 0 | 129 | 40.58 |
| synthetic_stream | 12 | 12 | 0 | 174 | 40.47 |

## Raw artifacts

- `video_food_transient.json`
- `video_ppe_persist.json`
- `video_spill_persist.json`
- `synthetic_stream.json`
