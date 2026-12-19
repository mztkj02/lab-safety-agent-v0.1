# 容器微调 pilot v6（r767全70确认框诊断）

- **状态：completed_diagnostic_only**；仅诊断，非独立/非人工GT/非验收；不采用/不改默认。
- train=human_only_12 图全部确认框45（人工36+用户确认AI框9） 45 框/12图；val=Kimi-reviewed 5 图全部确认框25（Kimi复核17+用户确认AI框8；非独立/非人工全标）。
- 配置：{"model": "models/yolo11n.pt", "optimizer": "AdamW", "lr0": 0.001, "epochs": 20, "patience": 5, "batch": 2, "imgsz": 512, "device": "cpu", "workers": 0, "threads": 4, "seed": 0, "deterministic": true, "amp": false, "close_mosaic": 5}

## 结果（val=Kimi5 确认框25框；非独立/非验收）

- mAP50=0.306；mAP50-95=0.1863；P=0.077；R=0.5772
- 训练epochs完成=None；耗时s=21.1；best权重=D:\XHHinfo\tmp\container_pilot_v6_r767\runs\v6_n512_b2\weights\best.pt

## 边界
- 训练图=12张确认框45（人工36+用户确认AI框9）；val=5张确认框25（Kimi复核17+用户确认AI框8）；非随机/非独立/非人工全标gold。
- 本轮唯一模型；结果仅表示该小样本配置的拟合/泛化信号；不能证明真实域mAP≥90%，不能当验收；负结果/不稳健则不采用、不改默认。
- 与旧pilot2（val20框 human、COCO-s .8942）不可直接比较；baseline未在本轮同val重跑（yolo11n COCO类不匹配），故不报不兼容baseline。
- 内存：启动前检查空闲RAM；batch2/imgsz512/workers0/threads4单进程；未并行其他训练。
