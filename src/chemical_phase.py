"""HeinSight4.0 化学相过程状态识别（可选模块）。

类别：Homo / Hetero / Residue / Empty / Solid。
这些是容器内物质状态，不是试剂名称，也不是仪器类别。
"""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any, Dict, List


class ChemicalPhaseDetector:
    def __init__(self, weights: Path, conf: float = 0.25):
        self.weights = Path(weights)
        self.conf = max(0.05, min(0.95, float(conf)))
        self._model = None
        self._lock = threading.Lock()
        self._error = ""

    @property
    def available(self) -> bool:
        if not self.weights.exists() or self._error:
            return False
        if self._model is not None:
            return True
        try:
            import importlib.util
            return importlib.util.find_spec("ultralytics") is not None
        except Exception:  # noqa: BLE001
            return False

    @property
    def error(self) -> str:
        return self._error

    def _load(self):
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                from ultralytics import YOLO  # type: ignore
                self._model = YOLO(str(self.weights))
            except Exception as exc:  # noqa: BLE001
                self._error = f"化学相模型加载失败：{exc}"
                raise
        return self._model

    def detect(self, image_path: Path) -> List[Dict[str, Any]]:
        if not self.available:
            return []
        try:
            model = self._load()
            results = model.predict(str(image_path), conf=self.conf, verbose=False)
        except Exception as exc:  # noqa: BLE001
            self._error = f"化学相识别失败：{exc}"
            return []
        detections: List[Dict[str, Any]] = []
        for result in results:
            names = getattr(result, "names", {}) or {}
            for box in getattr(result, "boxes", []) or []:
                try:
                    cls_id = int(box.cls[0])
                    conf = float(box.conf[0])
                    xyxy = [float(v) for v in box.xyxy[0].tolist()]
                except Exception:  # noqa: BLE001
                    continue
                detections.append({
                    "phase": names.get(cls_id, str(cls_id)),
                    "confidence": round(conf, 3),
                    "bbox_xyxy": [round(v, 1) for v in xyxy],
                    "source": "heinsight_chemical",
                })
        return detections


def default_weights(project_root: Path) -> Path:
    env = os.getenv("SAFETY_CHEM_PHASE_WEIGHTS")
    if env:
        return Path(env)
    return Path(project_root) / "models" / "heinsight_chemical.pt"


def _bbox_iou(a: Any, b: Any) -> float:
    try:
        ax1, ay1, ax2, ay2 = (float(v) for v in a)
        bx1, by1, bx2, by2 = (float(v) for v in b)
    except (TypeError, ValueError):
        return 0.0
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    area_a = max(0.0, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(0.0, (bx2 - bx1) * (by2 - by1))
    return inter / max(1e-9, area_a + area_b - inter)


def merge_frame_states(frame_results) -> List[Dict[str, Any]]:
    """Merge per-container phase states across frames.

    Same-frame detections are distinct containers: never merge two detections
    from the same frame. Across frames, match the same phase only when their
    bbox overlaps (or neither has a bbox); otherwise keep a new instance.
    `frames_seen` is the number of unique source frames, not detection count.
    """
    merged: List[Dict[str, Any]] = []
    for frame_name, detections in frame_results:
        # R2-SRC-LAB-01：每个检测保留全部候选行（按分数降序全局贪心分配），
        # 最佳行被占用时要能退到次优行，不能直接新建实例。
        candidates: List[Tuple[float, int, int]] = []
        dets: List[Dict[str, Any]] = []
        for det in detections:
            phase = str(det.get("phase") or "").strip()
            if not phase:
                continue
            det = {**det, "phase": phase}
            det_index = len(dets)
            dets.append(det)
            bbox = det.get("bbox_xyxy")
            for row_index, row in enumerate(merged):
                if row.get("phase") != phase:
                    continue
                row_bbox = row.get("bbox_xyxy")
                if bbox and row_bbox:
                    score = _bbox_iou(bbox, row_bbox)
                    if score <= 0:
                        continue
                elif not bbox and not row_bbox:
                    score = 0.0
                else:
                    continue
                candidates.append((score, det_index, row_index))

        # R7-A-08：Kuhn 增广路求最大匹配（贪心只是极大匹配，不是最大）。邻接表按分数降序。
        adjacency: List[List[int]] = [[] for _ in dets]
        for _score, det_index, row_index in sorted(candidates, key=lambda item: -item[0]):
            adjacency[det_index].append(row_index)
        match_row: Dict[int, int] = {}

        def _augment(det_index: int, seen: set) -> bool:
            for row_index in adjacency[det_index]:
                if row_index in seen:
                    continue
                seen.add(row_index)
                other = match_row.get(row_index)
                if other is None or _augment(other, seen):
                    match_row[row_index] = det_index
                    return True
            return False

        for det_index in range(len(dets)):
            _augment(det_index, set())

        assigned = set()
        for row_index, det_index in match_row.items():
            assigned.add(det_index)
            det = dets[det_index]
            row = merged[row_index]
            row["confidence"] = max(float(row.get("confidence") or 0), float(det.get("confidence") or 0))
            images = row.setdefault("source_images", [])
            if frame_name not in images:
                images.append(frame_name)
            row["frames_seen"] = len(images)
        for det_index, det in enumerate(dets):
            if det_index not in assigned:
                merged.append({**det, "source_images": [frame_name], "frames_seen": 1})
    return sorted(merged, key=lambda x: -float(x.get("confidence") or 0))


def render_prompt_block(states: List[Dict[str, Any]]) -> str:
    if not states:
        return "【容器内状态】未识别到明确化学相/过程状态。"
    parts = [f"{x.get('phase')}({float(x.get('confidence') or 0):.2f})" for x in states]
    return "【容器内状态（不是试剂名称）】" + "、".join(parts) + "。"
