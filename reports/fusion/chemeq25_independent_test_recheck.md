# ChemEq25 独立 test 复算（用既有权重，只读）

- 日期：2026-12-18T23:14:27+00:00；权重 `models\chemeq25_yolo11n.pt`；`Read-only Ultralytics val on existing clean test splits; no training/tuning/split edits; CPU; not end-to-end risk acceptance.`

## full_clean_test

- data: `data\chemeq25_v3_clean\data.yaml` split=`test`；elapsed_s=15.54

| metric | value |
|---|---:|
| metrics/precision(B) | 0.9493088078185598 |
| metrics/recall(B) | 0.9634577252904046 |
| metrics/mAP50(B) | 0.9858518985840499 |
| metrics/mAP50-95(B) | 0.6855382240424649 |
| fitness | 0.6855382240424649 |

## nodup_test

- data: `data\chemeq25_v3_clean_test_nodup\data.yaml` split=`test`；elapsed_s=13.4

| metric | value |
|---|---:|
| metrics/precision(B) | 0.9491398748679053 |
| metrics/recall(B) | 0.9620702197747727 |
| metrics/mAP50(B) | 0.9862467530265318 |
| metrics/mAP50-95(B) | 0.6815245530148594 |
| fitness | 0.6815245530148594 |

## 口径与边界
- 只读复算，不改权重/数据划分/阈值；不是训练，不涉及 blind_v1；与原始 `reports/chemeq25_v3/SUMMARY.md` 对照，差异需以实际输出为准（CPU/Ultralytics版本/batch可能带来小数差）。
- 即使复现，也只是 **25类化学器材检测子目标**；不等于90类总体检测、风险规则、VLM、事件链或误报控制达标。
