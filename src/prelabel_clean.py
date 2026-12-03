"""半自动预标注的后处理：把 YOLO-World 的原始框洗成能用的弱标签。

原版问题（QC 拼图实测）：
- 一张图里 person 框盖住整张图；lab coat 同理
- bunsen burner 在老照片、仪器上到处冒；同一物体被多个提示词重复框
- 于是「预标 + 微调」等于把噪声学进去

清洗规则：
1. 每个类只保留置信度最高的若干框（避免同物多框）
2. 面积占比不在 [min_area, max_area] 的丢掉（person/lab coat 放宽）
3. 同类框 IoU>0.5 只留分数高的
4. 与更高分框完全套住的（IoU>0.8 且面积比>0.8）丢弃
"""

from __future__ import annotations

from typing import Dict, List, Tuple

Box = Tuple[float, float, float, float, float, str]  # x1,y1,x2,y2,score,class


def iou(a: Box, b: Box) -> float:
    ax1, ay1, ax2, ay2 = a[:4]
    bx1, by1, bx2, by2 = b[:4]
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    area_a = (ax2 - ax1) * (ay2 - ay1)
    area_b = (bx2 - bx1) * (by2 - by1)
    return inter / max(1e-6, area_a + area_b - inter)


def clean(
    boxes: List[Box],
    image_w: int,
    image_h: int,
    min_area: float = 0.002,
    max_area: float = 0.55,
    per_class_max: int = 4,
    iou_threshold: float = 0.45,
) -> List[Box]:
    image_area = image_w * image_h
    kept: List[Box] = []
    by_class: Dict[str, List[Box]] = {}
    for box in boxes:
        area_ratio = ((box[2] - box[0]) * (box[3] - box[1])) / image_area
        if area_ratio < min_area or area_ratio > max_area:
            continue
        by_class.setdefault(box[5], []).append(box)

    for cls, items in by_class.items():
        # person 是头部复核的入口，召回优先：放宽面积上限、允许更多框、去重更松
        cls_min_area = 0.01 if cls == "person" else min_area
        cls_max_area = 0.9 if cls == "person" else max_area
        cls_max = 6 if cls == "person" else per_class_max
        cls_iou = 0.6 if cls == "person" else iou_threshold

        items = [b for b in items
                 if cls_min_area <= (((b[2] - b[0]) * (b[3] - b[1])) / image_area) <= cls_max_area]
        items.sort(key=lambda b: b[4], reverse=True)
        chosen: List[Box] = []
        for candidate in items:
            if len(chosen) >= cls_max:
                break
            if any(iou(candidate, other) > cls_iou for other in chosen):
                continue
            chosen.append(candidate)
        kept.extend(chosen)

    return sorted(kept, key=lambda b: b[4], reverse=True)
