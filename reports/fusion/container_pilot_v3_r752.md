# 容器微调 pilot v3（低内存诊断；r752）

- **状态：completed_diagnostic_only**；仅诊断，非独立/非人工GT/非验收；不采用/不改默认。
- train=human_only_12 图的**人工确认框** 36 框/12图；val=Kimi-reviewed 5 图的**Kimi AI复核确认框** 17 框/5图。
- 配置：{"model": "models/yolo11n.pt", "optimizer": "AdamW", "lr0": 0.001, "epochs": 20, "patience": 5, "batch": 2, "imgsz": 512, "device": "cpu", "workers": 0, "threads": 4, "seed": 0, "deterministic": true, "amp": false, "close_mosaic": 5}

## 结果（val=Kimi5 AI复核框，17框；非独立/非验收）

- mAP50=0.3473；mAP50-95=0.1662；P=0.1121；R=0.5882
- 训练epochs完成=11；耗时s=22.6；best权重=D:\XHHinfo\tmp\container_pilot_v3_r752\runs\v3_n512_b2\weights\best.pt

## 边界
- 训练图=12张小样本人工确认框（36）；val=5张Kimi AI复核接受的V2提案（17框，提案循环、非随机、非人工Gold）。
- 本轮唯一模型；结果仅表示该小样本配置的拟合/泛化信号；不能证明真实域mAP≥90%，不能当验收；负结果/不稳健则不采用、不改默认。
- 与旧pilot2（val20框 human、COCO-s .8942）不可直接比较；baseline未在本轮同val重跑（yolo11n COCO类不匹配），故不报不兼容baseline。
- 内存：启动前检查空闲RAM；batch2/imgsz512/workers0/threads4单进程；未并行其他训练。
