# ChemEq25 v3 clean detector baseline

- Source: Mendeley ChemEq25 v3 (real chemistry laboratory equipment images)
- Clean split: train 3,179 / val 893 / test 445 after SHA256 deduplication
- Labels: mixed YOLO bbox and polygon annotations converted to YOLO detection bboxes; 0 label errors
- Model: YOLO11n, 25 classes, class names mapped to the runtime lab-item taxonomy
- Validation mAP@50: 0.977
- Independent test mAP@50: 0.9859
- Independent test mAP@50-95: 0.6856
- Independent test precision / recall: 0.949 / 0.963
- Runtime monitoring benchmark: 9.889 FPS, p95 15.38 ms, drop rate 1.7% (speed target PASS)
- Note: the streaming benchmark's event-validation check still fails because the PPE event is not triggered; this is separate from detector mAP and speed.
- Combined expert config `models/lab_items_yolo.expert_router_chemeq25.json` keeps base90 for person/PPE and adds ChemEq25 for clean equipment detection; real EHS smoke test returned detections from both branches.
