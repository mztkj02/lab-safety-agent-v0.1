# A3 YOLO-World large 热源专项prompt敏感性（post-hoc dev诊断，零API）

- 权重同 l (yolov8l-worldv2); 43热源数值图GT10；conf0.25/imgsz640/CPU/跨类NMS0.5；无训练/不碰blind/默认。**post-hoc dev标签选prompt，非预注册/非验收**。

## H1_broad — TP1/10 R10.0% anyhit 1/8；零热源误出框 0/35图/0框；推理11.5s
- classes: ["alcohol lamp", "spirit lamp", "burner", "flame", "fire", "hot plate", "heating mantle"]
- raw: {"hot plate": 1}
- 命中: #06(gt1,pred1:['hot plate'])

## H2_specific — TP1/10 R10.0% anyhit 1/8；零热源误出框 0/35图/0框；推理11.8s
- classes: ["lit alcohol lamp", "blue flame", "bunsen burner flame", "hot plate", "heating mantle", "fire", "alcohol burner"]
- raw: {"hot plate": 1}
- 命中: #06(gt1,pred1:['hot plate'])

## H3_lab — TP1/10 R10.0% anyhit 1/8；零热源误出框 0/35图/0框；推理12.2s
- classes: ["alcohol lamp", "alcohol burner", "spirit burner", "hot plate", "heating plate", "water bath", "flame"]
- raw: {"hot plate": 1}
- 命中: #06(gt1,pred1:['hot plate'])

## H4_objects — TP1/10 R10.0% anyhit 1/8；零热源误出框 0/35图/0框；推理12.5s
- classes: ["alcohol lamp", "alcohol stove", "spirit lamp", "burner", "hot plate", "heating mantle", "heating plate", "water bath", "bunsen burner", "flame"]
- raw: {"hot plate": 1}
- 命中: #06(gt1,pred1:['hot plate'])

- 结论：仅看热源专项prompt是否能达到≥5/10 Go线；若远低→热源零样本也停，转热源专项标注/微调。
