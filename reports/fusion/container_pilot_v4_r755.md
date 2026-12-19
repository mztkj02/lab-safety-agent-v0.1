# 容器微调 pilot v4（human12 + UPC21 AI弱框 → Kimi5 val；诊断；r755）

- **状态：completed_diagnostic_only**；仅诊断，非独立/非人工GT/非验收；不采用/不改默认。
- train：human_only_12 人工确认框 + real_ehs_upc_2025 中 `certainty=yes & confidence high/med` 的 Kimi AI容器框；val=Kimi5 Kimi复核确认框（同v3）。
- 数据：{"train_images": 32, "train_boxes": 136, "val_images": 5, "val_boxes": 17, "human_train_images": 12, "human_train_boxes": 36, "upc_ai_weak_images": 20, "upc_ai_weak_boxes": 100, "val_source": "Kimi5 Kimi-AI-reviewed confirmed boxes (17; same as v3; circular/non-independent)"}
- 配置：{"model": "models/yolo11n.pt", "optimizer": "AdamW", "lr0": 0.001, "epochs": 20, "patience": 5, "batch": 2, "imgsz": 512, "device": "cpu", "workers": 0, "threads": 4, "seed": 0, "deterministic": true, "amp": false, "close_mosaic": 5}

## 结果（val Kimi5 17框；诊断）

- **mAP50=0.2216 / mAP50-95=0.1389 / P=0.4806 / R=0.2941**
- elapsed_s=25.6；epochs=7；best=D:\XHHinfo\tmp\container_pilot_v4_r755\runs\v4_n512_b2\weights\best.pt

## 对照/边界
- 同配置v3（仅human12 36框）val：mAP50 .3473 / P.1121 / R.5882；v4增加20图100个Kimi AI弱框（高/中置信确定），看是否改善。
- val仍是Kimi5 AI复核/V2接受循环（17框），非独立/非人工GT；不能当验收；训练所用UPC框AI弱标签含误差/域差；单配置诊断。
- 负结果或不稳健不采用；不改默认/阈值/blind；需更多人工真实EHS对象框+独立test。
