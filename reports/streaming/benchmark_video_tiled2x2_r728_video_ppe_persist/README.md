# Streaming benchmark

- Generated: 2026-12-19T07:26:56.084723+00:00
- Overall: **passed** (includes source/detector/tracker/slow-path and synthetic ground-truth checks)
- Pacing: **realtime**
- Fast latency is capture-to-fast-result; slow tasks are asynchronous and reported separately.
- Project-video events use real local YOLO. Synthetic events/sensors validate orchestration only.
- video_ppe_persist uses benchmark ground-truth PPE labels; YOLO only supplies person boxes.

| Case | Detector | Frames | Analysis FPS | p50 ms | p95 ms | Queue max | Drop rate | Events | RSS peak MiB | GPU peak MiB | ≥1 FPS |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| video_ppe_persist | real ultralytics YOLO (coco_yolo11s.pt) + benchmark GT PPE labels | 26 | 2.777 | 486.39 | 555.26 | 2 | 71.1% | 2 | 613.5 | n/a | PASS |

## Slow-path scheduling

| Case | Scheduled | Completed | Rejected | Cooldown skipped | Slow p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| video_ppe_persist | 12 | 12 | 0 | 27 | 40.54 |

## Raw artifacts

- `video_ppe_persist.json`
