# Chemist Eye 数据集评估（2026-12-14）

- 来源：https://zenodo.org/records/19206709
- 许可证：CC BY 4.0
- 下载包：`Datasets.zip`，400 张 JPG
- 目录：
  - `PPE_NOT_CLASSIFIED/0`：100 张
  - `PPE_NOT_CLASSIFIED/1`：100 张
  - `STANDING_NOT_CLASSIFIED/0`：100 张
  - `STANDING_NOT_CLASSIFIED/1`：100 张
- 与 strict_v2 test 933 张比对：SHA256 精确重复 0，dHash≤2 近重复 0
- 限制：包内没有 YOLO/COCO 边界框标签，只有图像目录与弱分组；不能直接混入检测训练集
- 观察：场景为真实实验室固定摄像头，包含多人、遮挡、站立/倒地，适合 person/PPE 领域预训练或弱监督预标注
- 建议：只作为候选池，用 YOLO+RF-DETR 预标注后人工复核；不要直接把 0/1 目录名当检测标签
