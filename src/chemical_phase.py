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
        return self.weights.exists()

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


def merge_frame_states(frame_results) -> List[Dict[str, Any]]:
    merged: Dict[str, Dict[str, Any]] = {}
    for frame_name, detections in frame_results:
        for det in detections:
            phase = str(det.get("phase") or "").strip()
            if not phase:
                continue
            if phase not in merged:
                merged[phase] = {**det, "source_images": [frame_name], "frames_seen": 1}
                continue
            row = merged[phase]
            row["confidence"] = max(float(row.get("confidence") or 0), float(det.get("confidence") or 0))
            row["frames_seen"] = int(row.get("frames_seen") or 0) + 1
            if frame_name not in row["source_images"]:
                row["source_images"].append(frame_name)
    return sorted(merged.values(), key=lambda x: -float(x.get("confidence") or 0))


def render_prompt_block(states: List[Dict[str, Any]]) -> str:
    if not states:
        return "【容器内状态】未识别到明确化学相/过程状态。"
    parts = [f"{x.get('phase')}({float(x.get('confidence') or 0):.2f})" for x in states]
    return "【容器内状态（不是试剂名称）】" + "、".join(parts) + "。"
