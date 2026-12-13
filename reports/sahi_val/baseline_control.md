# 严格基线全图 640 复现

- 数据：`unified_v4_clean_strict_v2`，val 2,161 张 / 4,674 GT / 90 类。
- 权重：`lab_yolo26m_v4_strict_v2/weights/best.pt`，SHA256 `eb28433b…e4d878`。
- 管线：Ultralytics 原生 rect val validator，imgsz=640，batch=8，conf=0.001，NMS IoU=0.70，max_det=300。
- test 未运行；模型未下载。

| 指标 | 给定基线 | 本机复现 | 差值 |
| --- | ---: | ---: | ---: |
| mAP@50 | 0.5915860 | 0.5911860 | -0.0004000 |
| mAP@50:95 | 0.4855005 | 0.4851824 | -0.0003180 |
| Precision | 0.5994872 | 0.5996257 | +0.0001385 |
| Recall | 0.5800870 | 0.5797177 | -0.0003693 |
| fixed-0.25 Precision | 0.8172225 | 0.8175461 | +0.0003236 |
| fixed-0.25 Recall | 0.8284125 | 0.8254172 | -0.0029953 |

mAP@50 差值在预声明 0.001 控制容差内，后续候选均相对这套原生全图控制组计算。机器可读结果见 `baseline_control.json`。
