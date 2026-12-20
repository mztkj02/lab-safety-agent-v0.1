# 旧的大模型在用户确认bbox GT pilot r785上的探索性评估（非验收）

- GT：用户确认bbox pilot r785（15图，71容器框；Kimi预标注+用户“bbox可以”）。
- 类别映射：各模型容器类→container（class-agnostic合并，agnostic NMS；imgsz640；conf0.001）。

| 模型 | AP50 | preds | conf.25 P | conf.25 R |
|---|---:|---:|---:|---:|
| lab_items_yolo | 0.1556 | 578 | 0.4583 | 0.1549 |
| chemeq25_yolo11n | 0.0337 | 131 | 0.4286 | 0.0423 |
| yolo11n_coco | 0.3744 | 1442 | 0.5 | 0.2817 |

- 对照：pilot v6（17图训练）在同一个GT上 AP50=0.1873。
- 说明：旧大模型训练图多但类/标签弱；此表看它们在新来源pilot上的真实表现；仍非验收。
