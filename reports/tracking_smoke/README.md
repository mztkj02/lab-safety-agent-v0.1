# Real ByteTrack tracking smoke

- Status: **ok**
- Backend: Supervision 0.33.2 + Trackers 2.7.1
- Frames: 150 @ 30 FPS, 640x480
- Unique track IDs: [0]
- Track ID switches: 0
- Unassigned frames: 1
- restricted_area_entry events: 1 (deduplicated)
- zone_dwell events: 2
- Update latency mean/p50/p95/max: 0.282/0.232/0.623/0.972 ms

The smoke uses synthetic detector rows for one smooth person trajectory. It exercises the real Supervision Detections adapter and ByteTrack backend; it does not measure detector inference or video decoding latency.

Assertions:
- `backend_ready`: PASS
- `single_stable_track_id`: PASS
- `no_track_id_switches`: PASS
- `all_frames_after_warmup_assigned`: PASS
- `restricted_entry_observed`: PASS
- `entry_deduplicated`: PASS
- `zone_dwell_observed`: PASS

## Sequential video path

`run_video_path_smoke.py` decodes the generated MP4 frame by frame through
`src/video_tracking.py` with the real backend and an external synthetic detector.
Result: 150/150 frames processed, track_id `0`, 0 switches, 1 deduplicated
`restricted_area_entry`, 2 `zone_dwell` events. See `video_path_smoke.json`.
