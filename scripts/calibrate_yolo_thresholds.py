"""在 YOLO 验证集上校准逐类置信度阈值，绝不读取 test 标注或图像。

用法：
    python scripts/calibrate_yolo_thresholds.py \
        --data D:/XHHinfo/datasets/lab-yolo/unified_v3_balanced/data.yaml \
        --weights models/lab_items_yolo.pt --apply

默认只打印 JSON；传 ``--apply`` 且 val 指标明确改善时才更新阈值文件。
AP@50 由 conf>=0.05 的原始 YOLO 预测计算，阈值扫描只改变 Precision/Recall/F1。
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import math
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_THRESHOLD = 0.25
MIN_CONF = 0.05
MAX_CONF = 0.95
MATCH_IOU = 0.5
MIN_GT_FOR_CALIBRATION = 10
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

BBox = Tuple[float, float, float, float]


@dataclass(frozen=True)
class Target:
    cls_id: int
    bbox: BBox


@dataclass(frozen=True)
class Prediction:
    cls_id: int
    confidence: float
    bbox: BBox


@dataclass
class ImageRecord:
    path: Path
    shape: Tuple[int, int]
    targets: List[Target]
    predictions: List[Prediction]


@dataclass(frozen=True)
class ClassMetrics:
    tp: int
    fp: int
    fn: int
    precision: float
    recall: Optional[float]
    f1: Optional[float]

    def as_dict(self, threshold: float) -> Dict[str, Any]:
        return {
            "threshold": threshold,
            "tp": self.tp,
            "fp": self.fp,
            "fn": self.fn,
            "precision": round(self.precision, 6),
            "recall": None if self.recall is None else round(self.recall, 6),
            "f1": None if self.f1 is None else round(self.f1, 6),
        }


def bbox_iou(a: BBox, b: BBox) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _load_yaml(path: Path) -> Dict[str, Any]:
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - Ultralytics 安装时自带 PyYAML
        raise RuntimeError("需要 PyYAML 读取 data.yaml") from exc
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"data.yaml 必须是对象：{path}")
    return payload


def _split_path(value: Any, roots: Sequence[Path]) -> Optional[Path]:
    if not value:
        return None
    path = Path(str(value))
    if path.is_absolute():
        return path
    for root in roots:
        candidate = root / path
        if candidate.is_dir():
            return candidate
    return roots[0] / path


def resolve_dataset_paths(data_yaml: Path) -> Dict[str, Any]:
    """解析 val/train/test 路径，并拒绝 val 与 train/test 共用目录。"""
    data_yaml = Path(data_yaml)
    if not data_yaml.is_file():
        raise FileNotFoundError(f"data.yaml 不存在：{data_yaml}")
    data = _load_yaml(data_yaml)
    names = data.get("names")
    if not isinstance(names, list) or not names:
        raise ValueError("data.yaml 必须包含非空 names 列表")
    names = [str(name) for name in names]

    root = Path(str(data.get("path") or "."))
    if root.is_absolute():
        roots = [root]
    else:
        # 兼容 path: unified_v3_balanced 且 YAML 已位于同名目录内的情况。
        roots = [data_yaml.parent / root, data_yaml.parent, Path.cwd() / root]
    paths = {
        split: _split_path(data.get(split), roots)
        for split in ("train", "val", "test")
    }
    val = paths["val"]
    if val is None or not val.is_dir():
        raise FileNotFoundError(f"val 目录不存在：{val}")
    for split in ("train", "test"):
        other = paths[split]
        if other is not None and other.resolve() == val.resolve():
            raise ValueError(f"val 不能与 {split} 使用同一路径：{val}")

    if val.parent.name == "images":
        labels = val.parent.parent / "labels" / val.name
    else:
        labels = data_yaml.parent / "labels" / val.name
    return {"names": names, "val": val, "labels": labels, "train": paths["train"], "test": paths["test"]}


def list_images(directory: Path) -> List[Path]:
    return sorted(
        path for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )


def load_targets(label_path: Path, shape: Tuple[int, int], class_count: int) -> List[Target]:
    if not label_path.is_file():
        return []
    height, width = shape
    targets: List[Target] = []
    for line_no, line in enumerate(label_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) < 5:
            raise ValueError(f"标注格式错误：{label_path}:{line_no}")
        cls_id = int(parts[0])
        if not 0 <= cls_id < class_count:
            raise ValueError(f"标注类别越界：{label_path}:{line_no} cls={cls_id}")
        x, y, w, h = (float(value) for value in parts[1:5])
        if not all(math.isfinite(value) for value in (x, y, w, h)) or w <= 0 or h <= 0:
            raise ValueError(f"标注框无效：{label_path}:{line_no}")
        bbox = (
            max(0.0, (x - w / 2) * width),
            max(0.0, (y - h / 2) * height),
            min(float(width), (x + w / 2) * width),
            min(float(height), (y + h / 2) * height),
        )
        if bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
            raise ValueError(f"标注框超出图像：{label_path}:{line_no}")
        targets.append(Target(cls_id, bbox))
    return targets


def _result_predictions(result: Any, class_count: int) -> List[Prediction]:
    predictions: List[Prediction] = []
    for box in getattr(result, "boxes", []) or []:
        cls_id = int(box.cls[0])
        confidence = float(box.conf[0])
        xyxy = tuple(float(value) for value in box.xyxy[0].tolist())
        if not 0 <= cls_id < class_count:
            raise ValueError(f"预测类别越界：cls={cls_id}")
        if len(xyxy) != 4 or not all(math.isfinite(value) for value in xyxy):
            continue
        if xyxy[2] <= xyxy[0] or xyxy[3] <= xyxy[1]:
            continue
        predictions.append(Prediction(cls_id, confidence, xyxy))  # type: ignore[arg-type]
    return predictions


def _cache_key(args: argparse.Namespace, val_dir: Path, images: Sequence[Path], weights: Path) -> Dict[str, Any]:
    digest = hashlib.sha256("\n".join(path.name for path in images).encode("utf-8")).hexdigest()
    stat = weights.stat()
    return {
        "weights": str(weights.resolve()),
        "weights_size": stat.st_size,
        "weights_mtime_ns": stat.st_mtime_ns,
        "val": str(val_dir.resolve()),
        "images_sha256": digest,
        "imgsz": args.imgsz,
        "min_conf": args.min_conf,
        "nms_iou": args.iou,
    }


def _records_to_cache(records: Sequence[ImageRecord]) -> List[Dict[str, Any]]:
    return [
        {
            "image": str(record.path),
            "shape": list(record.shape),
            "predictions": [
                [row.cls_id, row.confidence, list(row.bbox)]
                for row in record.predictions
            ],
        }
        for record in records
    ]


def _load_cache(path: Path, key: Mapping[str, Any], names: Sequence[str], labels: Path) -> Optional[List[ImageRecord]]:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("key") != dict(key):
            return None
        records: List[ImageRecord] = []
        for row in payload["records"]:
            image = Path(row["image"])
            shape = (int(row["shape"][0]), int(row["shape"][1]))
            predictions = [
                Prediction(int(item[0]), float(item[1]), tuple(float(v) for v in item[2]))
                for item in row["predictions"]
            ]
            targets = load_targets(labels / f"{image.stem}.txt", shape, len(names))
            records.append(ImageRecord(image, shape, targets, predictions))
        return records
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None


def _save_cache(path: Path, key: Mapping[str, Any], records: Sequence[ImageRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"key": dict(key), "records": _records_to_cache(records)}
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def collect_records(args: argparse.Namespace, dataset: Mapping[str, Any], images: Sequence[Path], weights: Path) -> List[ImageRecord]:
    names = dataset["names"]
    labels = dataset["labels"]
    key = _cache_key(args, dataset["val"], images, weights)
    if args.cache:
        cached = _load_cache(Path(args.cache), key, names, labels)
        if cached is not None:
            print(f"使用预测缓存：{args.cache}", file=sys.stderr)
            return cached

    from ultralytics import YOLO

    model = YOLO(str(weights))
    model_names = {int(key): str(value) for key, value in model.names.items()}
    if model_names != dict(enumerate(names)):
        raise ValueError("权重类别与 data.yaml names 不一致")

    records: List[ImageRecord] = []
    started = time.perf_counter()
    for offset in range(0, len(images), args.batch):
        batch = images[offset:offset + args.batch]
        results = model.predict(
            [str(path) for path in batch],
            imgsz=args.imgsz,
            conf=args.min_conf,
            iou=args.iou,
            device=args.device,
            verbose=False,
        )
        if len(results) != len(batch):
            raise RuntimeError(f"预测数量不匹配：{len(results)} != {len(batch)}")
        for image, result in zip(batch, results):
            shape = (int(result.orig_shape[0]), int(result.orig_shape[1]))
            targets = load_targets(labels / f"{image.stem}.txt", shape, len(names))
            predictions = _result_predictions(result, len(names))
            records.append(ImageRecord(image, shape, targets, predictions))
        done = min(offset + args.batch, len(images))
        print(f"推理 {done}/{len(images)}，耗时 {time.perf_counter() - started:.1f}s", file=sys.stderr)

    if args.cache:
        _save_cache(Path(args.cache), key, records)
    return records


def match_predictions(records: Iterable[ImageRecord]) -> Tuple[Dict[int, List[Tuple[float, bool]]], Counter]:
    """按置信度贪心匹配同类别 GT，返回每类 (conf, is_tp) 与 GT 数。"""
    matched: Dict[int, List[Tuple[float, bool]]] = {}
    gt_counts: Counter = Counter()
    for record in records:
        by_class: Dict[int, List[Target]] = {}
        for target in record.targets:
            by_class.setdefault(target.cls_id, []).append(target)
            gt_counts[target.cls_id] += 1
        remaining = {cls_id: list(rows) for cls_id, rows in by_class.items()}
        for prediction in sorted(record.predictions, key=lambda row: row.confidence, reverse=True):
            candidates = remaining.get(prediction.cls_id, [])
            best_index: Optional[int] = None
            best_iou = 0.0
            for index, target in enumerate(candidates):
                iou = bbox_iou(prediction.bbox, target.bbox)
                if iou > best_iou:
                    best_iou = iou
                    best_index = index
            is_tp = best_index is not None and best_iou >= MATCH_IOU
            if is_tp:
                candidates.pop(best_index)  # type: ignore[arg-type]
            matched.setdefault(prediction.cls_id, []).append((prediction.confidence, is_tp))
    for rows in matched.values():
        rows.sort(key=lambda row: row[0], reverse=True)
    return matched, gt_counts


def average_precision(predictions: Sequence[Tuple[float, bool]], gt_count: int) -> Optional[float]:
    """COCO 101-point AP@50；无 GT 时返回 None。"""
    if gt_count <= 0:
        return None
    if not predictions:
        return 0.0
    predictions = sorted(predictions, key=lambda row: row[0], reverse=True)
    recalls: List[float] = []
    precisions: List[float] = []
    tp = 0
    for rank, (_, correct) in enumerate(predictions, 1):
        tp += int(correct)
        recalls.append(tp / gt_count)
        precisions.append(tp / rank)
    envelope = [1.0] + precisions + [0.0, 0.0]
    for index in range(len(envelope) - 2, -1, -1):
        envelope[index] = max(envelope[index], envelope[index + 1])
    ap = sum(
        envelope[1 + bisect.bisect_left(recalls, threshold / 100)]
        for threshold in range(101)
    )
    return ap / 101


def metrics_at(predictions: Sequence[Tuple[float, bool]], gt_count: int, threshold: float) -> ClassMetrics:
    selected = [correct for confidence, correct in predictions if confidence >= threshold]
    tp = sum(int(correct) for correct in selected)
    fp = len(selected) - tp
    fn = max(0, gt_count - tp)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall: Optional[float] = tp / gt_count if gt_count else None
    f1: Optional[float] = None
    if recall is not None and precision + recall > 0:
        f1 = 2 * precision * recall / (precision + recall)
    elif recall is not None:
        f1 = 0.0
    return ClassMetrics(tp, fp, fn, precision, recall, f1)


def threshold_grid() -> List[float]:
    return [round(MIN_CONF + index * 0.01, 2) for index in range(91)]


def recommend_threshold(
    predictions: Sequence[Tuple[float, bool]],
    gt_count: int,
    default: float = DEFAULT_THRESHOLD,
    min_f1_gain: float = 0.01,
    max_precision_drop: float = 0.02,
    max_recall_drop: float = 0.01,
    min_gt: int = MIN_GT_FOR_CALIBRATION,
) -> Dict[str, Any]:
    baseline = metrics_at(predictions, gt_count, default)
    if gt_count < min_gt:
        return {"threshold": default, "metrics": baseline, "eligible": False,
                "reason": f"val GT 数 {gt_count} < {min_gt}，样本不足"}
    if baseline.f1 is None or not predictions:
        return {"threshold": default, "metrics": baseline, "eligible": False,
                "reason": "val 无可用预测"}

    best: Optional[Tuple[Tuple[float, float, float, float], float, ClassMetrics]] = None
    for threshold in threshold_grid():
        metrics = metrics_at(predictions, gt_count, threshold)
        if metrics.f1 is None or metrics.recall is None:
            continue
        if metrics.f1 + 1e-12 < baseline.f1 + min_f1_gain:
            continue
        if metrics.precision + 1e-12 < baseline.precision - max_precision_drop:
            continue
        if metrics.recall + 1e-12 < baseline.recall - max_recall_drop:
            continue
        rank = (metrics.f1, metrics.precision, metrics.recall, -abs(threshold - default))
        if best is None or rank > best[0]:
            best = (rank, threshold, metrics)
    if best is None:
        return {"threshold": default, "metrics": baseline, "eligible": False,
                "reason": "没有阈值同时满足 F1 增益与 Precision/Recall 约束"}
    _, threshold, metrics = best
    reason = (
        f"F1 {baseline.f1:.4f}->{metrics.f1:.4f}，"
        f"Precision {baseline.precision:.4f}->{metrics.precision:.4f}，"
        f"Recall {baseline.recall:.4f}->{metrics.recall:.4f}"
    )
    return {"threshold": threshold, "metrics": metrics, "eligible": True, "reason": reason}


def evaluate_thresholds(
    matched: Mapping[int, Sequence[Tuple[float, bool]]],
    gt_counts: Mapping[int, int],
    names: Sequence[str],
    thresholds: Mapping[str, float],
    default: float = DEFAULT_THRESHOLD,
) -> Dict[str, Any]:
    per_class: Dict[str, Dict[str, Any]] = {}
    total_tp = total_fp = total_fn = 0
    aps: List[float] = []
    f1s: List[float] = []
    for cls_id, name in enumerate(names):
        predictions = matched.get(cls_id, [])
        gt_count = int(gt_counts.get(cls_id, 0))
        threshold = float(thresholds.get(name, default))
        metrics = metrics_at(predictions, gt_count, threshold)
        ap = average_precision(predictions, gt_count)
        per_class[name] = {**metrics.as_dict(threshold), "ap50": None if ap is None else round(ap, 6)}
        total_tp += metrics.tp
        total_fp += metrics.fp
        total_fn += metrics.fn
        if ap is not None:
            aps.append(ap)
        if metrics.f1 is not None:
            f1s.append(metrics.f1)
    precision = total_tp / (total_tp + total_fp) if total_tp + total_fp else 0.0
    recall = total_tp / (total_tp + total_fn) if total_tp + total_fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
        "map50": round(sum(aps) / len(aps), 6) if aps else None,
        "macro_f1": round(sum(f1s) / len(f1s), 6) if f1s else None,
        "tp": total_tp,
        "fp": total_fp,
        "fn": total_fn,
        "per_class": per_class,
    }


def decide_update(
    baseline: Mapping[str, Any],
    candidate: Mapping[str, Any],
    candidate_thresholds: Mapping[str, float],
    min_aggregate_f1_gain: float = 0.002,
    max_precision_drop: float = 0.02,
    max_recall_drop: float = 0.01,
) -> Tuple[bool, str]:
    if not candidate_thresholds:
        return False, "没有类别达到逐类校准条件，保留默认 0.25"
    f1_gain = float(candidate["f1"]) - float(baseline["f1"])
    if f1_gain + 1e-12 < min_aggregate_f1_gain:
        return False, f"val 微平均 F1 仅提升 {f1_gain:.6f}，未达到 {min_aggregate_f1_gain:.6f}"
    if float(candidate["precision"]) + 1e-12 < float(baseline["precision"]) - max_precision_drop:
        return False, "val 微平均 Precision 下降超过允许幅度"
    if float(candidate["recall"]) + 1e-12 < float(baseline["recall"]) - max_recall_drop:
        return False, "val 微平均 Recall 下降超过允许幅度"
    return True, f"val 微平均 F1 提升 {f1_gain:.6f}，且 Precision/Recall 未超限"


def _write_thresholds(path: Path, classes: Mapping[str, float]) -> None:
    payload = {"default": DEFAULT_THRESHOLD, "classes": dict(classes)}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="仅在 val 上校准 YOLO 逐类置信度阈值")
    parser.add_argument("--data", type=Path, required=True, help="数据集 data.yaml")
    parser.add_argument("--weights", type=Path, default=PROJECT_ROOT / "models" / "lab_items_yolo.pt")
    parser.add_argument("--thresholds", type=Path, default=PROJECT_ROOT / "models" / "lab_items_yolo.thresholds.json")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--min-conf", type=float, default=MIN_CONF)
    parser.add_argument("--iou", type=float, default=0.7, help="YOLO NMS IoU")
    parser.add_argument("--cache", type=Path, default=None, help="可选预测缓存，避免重复推理")
    parser.add_argument("--report", type=Path, default=None, help="可选 JSON 报告路径")
    parser.add_argument("--apply", action="store_true", help="val 明确改善时才写阈值文件")
    parser.add_argument("--limit", type=int, default=None, help="仅用于烟雾测试的前 N 张 val 图像")
    parser.add_argument("--min-f1-gain", type=float, default=0.01)
    parser.add_argument("--max-precision-drop", type=float, default=0.02)
    parser.add_argument("--max-recall-drop", type=float, default=0.01)
    parser.add_argument("--min-aggregate-f1-gain", type=float, default=0.002)
    return parser


def run(args: argparse.Namespace) -> Dict[str, Any]:
    if args.batch <= 0 or args.imgsz <= 0:
        raise ValueError("batch/imgsz 必须为正数")
    if not MIN_CONF <= args.min_conf <= DEFAULT_THRESHOLD:
        raise ValueError("min-conf 必须在 0.05 到 0.25 之间")
    if not 0.1 <= args.iou <= 0.95:
        raise ValueError("iou 必须在 0.1 到 0.95 之间")
    if args.limit is not None and args.limit <= 0:
        raise ValueError("limit 必须为正数")
    if min(args.min_f1_gain, args.max_precision_drop, args.max_recall_drop,
           args.min_aggregate_f1_gain) < 0:
        raise ValueError("校准约束不能为负数")
    weights = Path(args.weights)
    if not weights.is_file():
        raise FileNotFoundError(f"权重不存在：{weights}")

    dataset = resolve_dataset_paths(Path(args.data))
    images = list_images(dataset["val"])
    if args.limit is not None:
        images = images[:args.limit]
    if not images:
        raise ValueError("val 没有图像")

    records = collect_records(args, dataset, images, weights)
    matched, gt_counts = match_predictions(records)
    names: Sequence[str] = dataset["names"]
    baseline = evaluate_thresholds(matched, gt_counts, names, {})

    rows: List[Dict[str, Any]] = []
    candidate_thresholds: Dict[str, float] = {}
    for cls_id, name in enumerate(names):
        predictions = matched.get(cls_id, [])
        gt_count = int(gt_counts.get(cls_id, 0))
        recommendation = recommend_threshold(
            predictions,
            gt_count,
            min_f1_gain=args.min_f1_gain,
            max_precision_drop=args.max_precision_drop,
            max_recall_drop=args.max_recall_drop,
        )
        threshold = float(recommendation["threshold"])
        metrics: ClassMetrics = recommendation["metrics"]
        if recommendation["eligible"] and threshold != DEFAULT_THRESHOLD:
            candidate_thresholds[name] = threshold
        rows.append({
            "class": name,
            "gt_count": gt_count,
            "pred_count": len(predictions),
            "ap50": baseline["per_class"][name]["ap50"],
            "baseline": baseline["per_class"][name],
            "recommended": metrics.as_dict(threshold),
            "eligible": bool(recommendation["eligible"]),
            "reason": recommendation["reason"],
        })

    candidate = evaluate_thresholds(matched, gt_counts, names, candidate_thresholds)
    accepted, reason = decide_update(
        baseline,
        candidate,
        candidate_thresholds,
        min_aggregate_f1_gain=args.min_aggregate_f1_gain,
        max_precision_drop=args.max_precision_drop,
        max_recall_drop=args.max_recall_drop,
    )
    updated = bool(accepted and args.apply)
    if updated:
        _write_thresholds(Path(args.thresholds), candidate_thresholds)
    elif accepted:
        reason += "；未传 --apply，仅报告不写文件"

    final_thresholds = dict(candidate_thresholds) if updated else {}
    report: Dict[str, Any] = {
        "status": "updated" if updated else ("candidate_not_applied" if accepted else "kept_default"),
        "decision": {"accepted": accepted, "updated": updated, "reason": reason},
        "dataset": {
            "data": str(Path(args.data).resolve()),
            "val": str(dataset["val"].resolve()),
            "labels": str(dataset["labels"].resolve()),
            "image_count": len(images),
            "ground_truth_count": sum(gt_counts.values()),
            "classes_with_gt": len(gt_counts),
            "classes_without_gt": [name for cls_id, name in enumerate(names) if cls_id not in gt_counts],
            "test_used": False,
        },
        "config": {
            "weights": str(weights.resolve()),
            "device": args.device,
            "imgsz": args.imgsz,
            "batch": args.batch,
            "min_conf": args.min_conf,
            "nms_iou": args.iou,
            "match_iou": MATCH_IOU,
            "threshold_grid": [MIN_CONF, MAX_CONF, 0.01],
            "min_gt_for_calibration": MIN_GT_FOR_CALIBRATION,
            "min_f1_gain": args.min_f1_gain,
            "max_precision_drop": args.max_precision_drop,
            "max_recall_drop": args.max_recall_drop,
            "min_aggregate_f1_gain": args.min_aggregate_f1_gain,
            "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        },
        "baseline": {key: value for key, value in baseline.items() if key != "per_class"},
        "candidate": {key: value for key, value in candidate.items() if key != "per_class"},
        "delta": {
            key: round(float(candidate[key]) - float(baseline[key]), 6)
            for key in ("precision", "recall", "f1")
        },
        "candidate_thresholds": candidate_thresholds,
        "final_thresholds": {"default": DEFAULT_THRESHOLD, "classes": final_thresholds},
        "per_class": rows,
        "notes": [
            "AP@50 使用 conf>=min_conf 的全部预测计算，不随置信度阈值改变。",
            "指标为 YOLO val 预测在 IoU=0.5 下的微平均 Precision/Recall/F1；未建模人工硬覆盖和 generic vessel 抑制。",
            "test 拆分既不推理也不读取；脚本显式拒绝 val 与 train/test 同路径。",
        ],
    }
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = run(args)
    except (ValueError, FileNotFoundError, RuntimeError, ImportError) as exc:
        print(f"校准中止：{exc}", file=sys.stderr)
        return 2
    output = json.dumps(report, ensure_ascii=False, indent=2)
    print(output)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(output + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
