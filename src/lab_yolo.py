"""本地实验室 YOLO 检测封装。

权重由统一数据集训练得到；只负责仪器/设施/试剂容器检测，
试剂具体名称仍由 OCR + 人工登记表确认。

运行时优化：人工硬覆盖、逐类阈值、重复框抑制、低置信度复核队列。
"""
from __future__ import annotations

import json
import math
import os
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Union

from continuous_learning import (
    CorrectionStore,
    HardOverrideMap,
    apply_override,
    load_hard_overrides,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_THRESHOLDS_PATH = PROJECT_ROOT / "models" / "lab_items_yolo.thresholds.json"
DEFAULT_REVIEW_QUEUE_PATH = PROJECT_ROOT / "reports" / "review_queue.jsonl"
DEFAULT_EXPERT_CONFIG_PATH = PROJECT_ROOT / "models" / "lab_items_yolo.expert_router.json"
DEFAULT_EXPERT_CPU_CONFIG_PATH = PROJECT_ROOT / "models" / "lab_items_yolo.expert_router_cpu.json"
GENERIC_VESSEL_LABELS = {"vessel", "generic vessel", "generic_vessel"}


def _norm_label(value: Any) -> str:
    return " ".join(str(value or "").split()).casefold()


def _clamp_conf(value: Any, default: float = 0.25) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return max(0.05, min(0.95, number))


def _bbox_iou(a: List[float], b: List[float]) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


class LabYoloDetector:
    def __init__(
        self,
        weights: Path,
        conf: Optional[float] = None,
        correction_store: Optional[CorrectionStore] = None,
        overrides: Optional[Union[HardOverrideMap, Mapping[str, str]]] = None,
        thresholds: Optional[Mapping[str, float]] = None,
        thresholds_path: Optional[Path] = None,
        nms: bool = True,
        nms_iou: float = 0.5,
        review_queue: bool = True,
        review_queue_path: Optional[Path] = None,
        review_queue_max_bytes: int = 1_000_000,
    ):
        self.weights = Path(weights)
        self._threshold_error = ""
        default_conf, file_thresholds = self._load_thresholds(thresholds_path)
        if conf is None:
            conf = os.getenv("SAFETY_LAB_YOLO_CONF") or default_conf
        self.conf = _clamp_conf(conf, default_conf)
        self.thresholds: Dict[str, float] = dict(file_thresholds)
        for label, value in (thresholds or {}).items():
            key = _norm_label(label)
            if key:
                self.thresholds[key] = _clamp_conf(value, self.conf)

        self.correction_store = correction_store or CorrectionStore()
        if overrides is not None and not isinstance(overrides, HardOverrideMap):
            overrides = HardOverrideMap({
                _norm_label(key): str(value)
                for key, value in overrides.items()
            })
        self._overrides = overrides
        self._override_error = ""
        self.nms = bool(nms)
        self.nms_iou = max(0.1, min(0.95, float(nms_iou)))

        queue_env = (os.getenv("SAFETY_LAB_YOLO_REVIEW_QUEUE") or "").strip().lower()
        if queue_env in {"0", "false", "off", "no"}:
            review_queue = False
        if review_queue_path is None:
            review_queue_path = os.getenv("SAFETY_LAB_YOLO_REVIEW_QUEUE_PATH") or DEFAULT_REVIEW_QUEUE_PATH
        self.review_queue_path = Path(review_queue_path)
        max_env = os.getenv("SAFETY_LAB_YOLO_REVIEW_QUEUE_MAX_BYTES")
        if max_env:
            try:
                review_queue_max_bytes = int(max_env)
            except ValueError:
                pass
        self.review_queue_max_bytes = max(0, int(review_queue_max_bytes))
        self.review_queue = bool(review_queue) and self.review_queue_max_bytes > 0
        self._review_queue_error = ""
        self._review_lock = threading.Lock()
        self._review_seen: set[str] = set()

        self._model = None
        self._expert_models = None
        self._expert_errors: Dict[str, str] = {}
        self._lock = threading.Lock()
        self._error = ""
        self._fallback_reason = ""

    @property
    def available(self) -> bool:
        return self.weights.exists()

    @property
    def error(self) -> str:
        return self._error

    @property
    def fallback_reason(self) -> str:
        """单模型回退成功时不再污染 error，回退原因放这里。"""
        return self._fallback_reason

    @property
    def override_error(self) -> str:
        return self._override_error

    @property
    def threshold_error(self) -> str:
        return self._threshold_error

    @property
    def review_queue_error(self) -> str:
        return self._review_queue_error

    def _load_thresholds(self, thresholds_path: Optional[Path]) -> tuple[float, Dict[str, float]]:
        source: Union[str, Path, None] = thresholds_path
        env_source = os.getenv("SAFETY_LAB_YOLO_THRESHOLDS")
        if source is None and env_source:
            source = env_source
        if source is None:
            source = DEFAULT_THRESHOLDS_PATH
        try:
            if isinstance(source, str) and source.lstrip().startswith("{"):
                payload = json.loads(source)
            else:
                path = Path(source)
                if not path.exists():
                    if thresholds_path is not None or env_source:
                        self._threshold_error = f"类别阈值文件不存在：{path}"
                    return 0.25, {}
                payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, TypeError) as exc:
            self._threshold_error = f"类别阈值文件加载失败，使用默认值：{exc}"
            return 0.25, {}
        if not isinstance(payload, dict):
            self._threshold_error = "类别阈值文件必须是 JSON 对象，使用默认值"
            return 0.25, {}
        default_conf = _clamp_conf(payload.get("default", 0.25), 0.25)
        rows = payload.get("classes", payload)
        if not isinstance(rows, dict):
            self._threshold_error = "classes 必须是 JSON 对象，使用默认值"
            return default_conf, {}
        thresholds: Dict[str, float] = {}
        for label, value in rows.items():
            key = _norm_label(label)
            if key and key != "default":
                thresholds[key] = _clamp_conf(value, default_conf)
        return default_conf, thresholds

    def _load_overrides(self) -> HardOverrideMap:
        if self._overrides is not None:
            return self._overrides
        try:
            overrides = load_hard_overrides(self.correction_store)
            self._override_error = ""
            return overrides
        except Exception as exc:  # noqa: BLE001 - 纠错文件损坏不应阻断检测
            self._override_error = f"实验室 YOLO 硬覆盖加载失败：{exc}"
            return HardOverrideMap({})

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
                self._error = f"实验室 YOLO 加载失败：{exc}"
                raise
        return self._model

    def _threshold_for(self, label: str) -> float:
        return self.thresholds.get(_norm_label(label), self.conf)

    def _expert_enabled(self) -> bool:
        return (os.getenv("SAFETY_LAB_YOLO_EXPERT_ROUTER") or "").strip().lower() in {"1", "true", "on", "yes"}

    def _load_expert(self):
        if self._expert_models is not None:
            return self._expert_models
        with self._lock:
            if self._expert_models is not None:
                return self._expert_models
            import torch

            default_config = DEFAULT_EXPERT_CONFIG_PATH if torch.cuda.is_available() else DEFAULT_EXPERT_CPU_CONFIG_PATH
            config_path = Path(os.getenv("SAFETY_LAB_YOLO_EXPERT_CONFIG") or default_config)
            config = json.loads(config_path.read_text(encoding="utf-8"))
            models = {}
            expert_errors: Dict[str, str] = {}
            for name, spec in (config.get("branches") or {}).items():
                classes = {_norm_label(value) for value in spec.get("classes") or []}
                if not classes:
                    continue
                try:
                    # r864: expert-router weight paths in models/*.expert_router*.json are
                    # repo-relative (portable).  Resolve them against the project root,
                    # not the process CWD, so the GUI / CLI / tests behave the same.
                    weights = Path(spec["weights"]).expanduser()
                    if not weights.is_absolute():
                        weights = PROJECT_ROOT / weights
                    if spec.get("kind") == "rfdetr":
                        from rfdetr import RFDETRMedium, RFDETRNano, RFDETRSmall

                        cls = {"rf640": RFDETRNano, "rf704": RFDETRNano, "small": RFDETRSmall, "medium": RFDETRMedium}[name]
                        model = cls(num_classes=90, device="cuda", resolution=int(spec.get("resolution") or 640), pretrain_weights=str(weights))
                    else:
                        from ultralytics import YOLO

                        model = YOLO(str(weights))
                except Exception as exc:  # noqa: BLE001 - 一个坏分支不应拖垮其它专家
                    expert_errors[name] = f"{type(exc).__name__}: {exc}"
                    continue
                models[name] = (spec.get("kind") or "yolo", model, classes, bool(spec.get("augment")), int(spec.get("resolution") or 640))
            self._expert_errors = expert_errors
            if not models:
                detail = "；".join(f"{name}={message}" for name, message in expert_errors.items())
                raise RuntimeError(f"专家路由没有可用分支：{detail or '配置文件无有效 branches'}")
            self._expert_models = models
            return models

    def _detect_expert(self, image_path: Path) -> List[Dict[str, Any]]:
        models = self._load_expert()
        class_names = self._load().names
        overrides = self._load_overrides()
        detections: List[Dict[str, Any]] = []
        for branch, (kind, model, classes, augment, resolution) in models.items():
            if kind == "rfdetr":
                result = model.predict([str(image_path)], threshold=0.05, include_source_image=False)[0]
                rows = ((float(score), int(cls_id), [float(v) for v in box]) for box, score, cls_id in zip(result.xyxy, result.confidence, result.class_id))
            else:
                result = model.predict(str(image_path), conf=0.05, augment=augment, imgsz=resolution, verbose=False)[0]
                names = getattr(result, "names", {}) or {}
                rows = ((float(box.conf[0]), int(box.cls[0]), [float(v) for v in box.xyxy[0]]) for box in getattr(result, "boxes", []) or [])
            for confidence, cls_id, xyxy in rows:
                label = names.get(cls_id, str(cls_id)) if kind != "rfdetr" else class_names.get(cls_id, str(cls_id))
                if _norm_label(label) not in classes or len(xyxy) != 4 or not all(math.isfinite(v) for v in xyxy):
                    continue
                if xyxy[2] <= xyxy[0] or xyxy[3] <= xyxy[1]:
                    continue
                # 人工硬覆盖与单模型路径同一口径；先按原 label 做 classes 过滤，
                # 再做覆盖，避免覆盖后把原本不在本分支类表里的框带回来。
                label = apply_override(label, overrides)
                detections.append({"label": label, "confidence": confidence, "bbox_xyxy": xyxy, "source": f"expert:{branch}"})
        return self._postprocess(detections, image_path)

    def _queue_review(
        self,
        image_path: Path,
        detection: Dict[str, Any],
        reason: str,
        threshold: Optional[float] = None,
        suppressed_by: Optional[Dict[str, Any]] = None,
    ) -> None:
        if not self.review_queue:
            return
        entry = {
            "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
            "image_path": str(image_path),
            "label": detection.get("label"),
            "confidence": detection.get("confidence"),
            "bbox_xyxy": detection.get("bbox_xyxy"),
            "reason": reason,
        }
        if threshold is not None:
            entry["threshold"] = threshold
        if suppressed_by is not None:
            entry["suppressed_by"] = {
                "label": suppressed_by.get("label"),
                "confidence": suppressed_by.get("confidence"),
                "bbox_xyxy": suppressed_by.get("bbox_xyxy"),
            }
        line = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
        signature = json.dumps(
            {key: value for key, value in entry.items() if key != "timestamp"},
            ensure_ascii=False, sort_keys=True, default=str,
        )
        with self._review_lock:
            try:
                if signature in self._review_seen:
                    return
                self.review_queue_path.parent.mkdir(parents=True, exist_ok=True)
                size = self.review_queue_path.stat().st_size if self.review_queue_path.exists() else 0
                if len(line) > self.review_queue_max_bytes:
                    self._review_queue_error = (
                        f"单条复核记录 {len(line)} bytes 超过队列上限 {self.review_queue_max_bytes} bytes，跳过"
                    )
                    return
                if size + len(line) > self.review_queue_max_bytes and size > 0:
                    # 写满后轮转到 <queue>.1（只保留一份旧队列），当前文件重新开始；
                    # 不再永久停写，也不丢当前新条目。
                    backup = self.review_queue_path.with_name(self.review_queue_path.name + ".1")
                    if backup.exists():
                        backup.unlink()
                    self.review_queue_path.replace(backup)
                    size = 0
                with self.review_queue_path.open("ab") as handle:
                    handle.write(line)
                self._review_seen.add(signature)
                self._review_queue_error = ""
            except OSError as exc:
                self._review_queue_error = f"复核队列写入失败：{exc}"

    def _postprocess(self, detections: List[Dict[str, Any]], image_path: Path) -> List[Dict[str, Any]]:
        above: List[Dict[str, Any]] = []
        for detection in detections:
            threshold = self._threshold_for(detection["label"])
            if detection["confidence"] < threshold:
                self._queue_review(image_path, detection, "below_threshold", threshold=threshold)
            else:
                above.append(detection)

        if not self.nms:
            deduped = list(above)
        else:
            ordered = sorted(above, key=lambda row: row["confidence"], reverse=True)
            deduped = []
            for detection in ordered:
                duplicate = next((
                    kept for kept in deduped
                    if _norm_label(kept["label"]) == _norm_label(detection["label"])
                    and _bbox_iou(kept["bbox_xyxy"], detection["bbox_xyxy"]) >= self.nms_iou
                ), None)
                if duplicate is not None:
                    self._queue_review(
                        image_path, detection, "duplicate_suppressed",
                        threshold=self._threshold_for(detection["label"]), suppressed_by=duplicate,
                    )
                else:
                    deduped.append(detection)

        final: List[Dict[str, Any]] = []
        for detection in deduped:
            if _norm_label(detection["label"]) in GENERIC_VESSEL_LABELS:
                specific = next((
                    kept for kept in deduped
                    if kept is not detection
                    and _norm_label(kept["label"]) not in GENERIC_VESSEL_LABELS
                    and kept["confidence"] > detection["confidence"]
                    and _bbox_iou(kept["bbox_xyxy"], detection["bbox_xyxy"]) >= self.nms_iou
                ), None)
                if specific is not None:
                    self._queue_review(
                        image_path, detection, "generic_vessel_suppressed",
                        threshold=self._threshold_for(detection["label"]), suppressed_by=specific,
                    )
                    continue
            final.append(detection)
        return [self._format_detection(row) for row in final]

    @staticmethod
    def _format_detection(detection: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "label": detection["label"],
            "confidence": round(detection["confidence"], 3),
            "bbox_xyxy": [round(value, 1) for value in detection["bbox_xyxy"]],
            "source": detection.get("source", "yolo"),
        }

    def detect(self, image_path: Path) -> List[Dict[str, Any]]:
        self._error = ""
        self._fallback_reason = ""
        if not self.available:
            return []
        expert_error = ""
        if self._expert_enabled():
            try:
                return self._detect_expert(image_path)
            except Exception as exc:  # noqa: BLE001 - 专家路由失败时回退单模型
                expert_error = f"专家路由失败，已回退单模型：{exc}"
        try:
            model = self._load()
            # 逐类阈值最低为 0.05；用同一地板预测，才能把低于阈值的框送复核队列。
            results = model.predict(str(image_path), conf=0.05, verbose=False)
        except Exception as exc:  # noqa: BLE001
            self._fallback_reason = expert_error
            self._error = f"实验室 YOLO 检测失败：{exc}"
            return []

        overrides = self._load_overrides()
        detections: List[Dict[str, Any]] = []
        for result in results:
            names = getattr(result, "names", {}) or {}
            for box in getattr(result, "boxes", []) or []:
                try:
                    cls_id = int(box.cls[0])
                    confidence = float(box.conf[0])
                    xyxy = [float(value) for value in box.xyxy[0].tolist()]
                except Exception:  # noqa: BLE001
                    continue
                if len(xyxy) != 4 or not all(math.isfinite(value) for value in xyxy):
                    continue
                if xyxy[2] <= xyxy[0] or xyxy[3] <= xyxy[1]:
                    continue
                label = apply_override(names.get(cls_id, str(cls_id)), overrides)
                detections.append({
                    "label": label,
                    "confidence": confidence,
                    "bbox_xyxy": xyxy,
                    "source": "yolo",
                })
        self._fallback_reason = expert_error
        return self._postprocess(detections, image_path)


def default_weights(project_root: Path) -> Path:
    env = os.getenv("SAFETY_LAB_YOLO_WEIGHTS")
    if env:
        return Path(env)
    return Path(project_root) / "models" / "lab_items_yolo.pt"
