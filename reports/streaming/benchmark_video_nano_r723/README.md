# Streaming benchmark

- Generated: 2026-12-19T07:03:54.470271+00:00
- Overall: **passed** (includes source/detector/tracker/slow-path and synthetic ground-truth checks)
- Pacing: **realtime**
- Fast latency is capture-to-fast-result; slow tasks are asynchronous and reported separately.
- Project-video events use real local YOLO. Synthetic events/sensors validate orchestration only.
- video_ppe_persist uses benchmark ground-truth PPE labels; YOLO only supplies person boxes.

| Case | Detector | Frames | Analysis FPS | p50 ms | p95 ms | Queue max | Drop rate | Events | RSS peak MiB | GPU peak MiB | ≥1 FPS |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| video_spill_persist | real ultralytics YOLO (yolo11n.pt) | 78 | 8.717 | 33.19 | 42.78 | 2 | 13.3% | 0 | 519.6 | n/a | PASS |

## Slow-path scheduling

| Case | Scheduled | Completed | Rejected | Cooldown skipped | Slow p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| video_spill_persist | 12 | 12 | 0 | 81 | 40.86 |

## Raw artifacts

- `video_spill_persist.json`
