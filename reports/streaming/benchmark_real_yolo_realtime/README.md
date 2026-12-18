# Streaming benchmark

- Generated: 2026-12-18T01:25:31.751101+00:00
- Overall: **failed** (includes source/detector/tracker/slow-path and synthetic ground-truth checks)
- Pacing: **realtime**
- Fast latency is capture-to-fast-result; slow tasks are asynchronous and reported separately.
- Project-video events use real local YOLO. Synthetic events/sensors validate orchestration only.

| Case | Detector | Frames | Analysis FPS | p50 ms | p95 ms | Queue max | Drop rate | Events | RSS peak MiB | GPU peak MiB | ≥1 FPS |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| video_ppe_persist | real ultralytics YOLO (lab_items_yolo.pt) | 118 | 9.889 | 11.82 | 15.38 | 2 | 1.7% | 0 | 1777.4 | 158.1 | PASS |

## Slow-path scheduling

| Case | Scheduled | Completed | Rejected | Cooldown skipped | Slow p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| video_ppe_persist | 15 | 15 | 0 | 123 | 40.60 |

## Raw artifacts

- `video_ppe_persist.json`
