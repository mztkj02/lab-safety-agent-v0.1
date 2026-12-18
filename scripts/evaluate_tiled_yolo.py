#!/usr/bin/env python3
"""Compare original YOLO, overlapping tiles, and high-confidence ROI re-detection.

Protocol:
  * val is the only split used to select a strategy;
  * a strategy must improve overall mAP/Recall without regressing weak classes,
    small-object recall, or either deterministic val half;
  * test is optional (``--run-test``) and is refused unless the val gate passes;
  * weights must already exist locally; this script never downloads a model.

Example:
    python scripts/evaluate_tiled_yolo.py --device 0
    python scripts/evaluate_tiled_yolo.py --device 0 --run-test
"""

from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import json
import pickle
import platform
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

import cv2
import numpy as np
import torch
import ultralytics
from PIL import Image
from torchvision.ops import nms as torchvision_nms
from ultralytics.nn.autobackend import AutoBackend
from ultralytics.utils import nms

from evaluate_yolo_ensemble import (
    FIXED_CONF,
    FIXED_NMS_IOU,
    compact,
    empty_pred,
    evaluate_records,
    match_tp,
    names_list,
    normalized_device,
    resolve_dataset,
    sha256_file,
    write_json,
)

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v3\data.yaml")
DEFAULT_WEIGHTS = PROJECT / "models" / "lab_items_yolo.pt"
DEFAULT_OUT = PROJECT / "reports" / "tiled_yolo"
IMAGE_SUFFIXES = {".bmp", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
WEAK_CLASSES = (
    "sand_core_funnel",
    "narrow_mouth_bottle",
    "spatula",
    "pear_shaped_separatory_funnel",
    "centrifuge_tube",
    "culture_dish",
    "dropper",
)
VARIANTS = ("original", "tile2", "tile3", "roi")
VARIANT_LABELS = {
    "original": "原图 YOLO",
    "tile2": "2x2 重叠切块",
    "tile3": "3x3 重叠切块",
    "roi": "高置信框外扩 ROI 二次检测",
}
SMALL_AREA = 32 * 32
CACHE_VERSION = 3


def concat_preds(preds: Iterable[dict[str, np.ndarray]]) -> dict[str, np.ndarray]:
    items = [pred for pred in preds if len(pred["conf"])]
    if not items:
        return empty_pred()
    return {key: np.concatenate([item[key] for item in items], axis=0) for key in ("bboxes", "conf", "cls")}


def tile_boxes(width: int, height: int, grid: int, overlap: float) -> list[tuple[int, int, int, int]]:
    """Return grid x grid tiles whose union covers the image with symmetric overlap."""
    denominator = grid - overlap * (grid - 1)
    tile_w = width / denominator
    tile_h = height / denominator
    stride_x = tile_w * (1.0 - overlap)
    stride_y = tile_h * (1.0 - overlap)
    boxes: list[tuple[int, int, int, int]] = []
    for row in range(grid):
        for col in range(grid):
            x0 = int(round(col * stride_x))
            y0 = int(round(row * stride_y))
            x1 = int(round(x0 + tile_w))
            y1 = int(round(y0 + tile_h))
            if col == grid - 1:
                x1 = width
                x0 = width - int(round(tile_w))
            if row == grid - 1:
                y1 = height
                y0 = height - int(round(tile_h))
            boxes.append((max(0, x0), max(0, y0), min(width, x1), min(height, y1)))
    return boxes


def expand_rois(
    pred: dict[str, np.ndarray],
    width: int,
    height: int,
    conf_threshold: float,
    expand: float,
    max_rois: int,
) -> tuple[list[tuple[int, int, int, int]], int]:
    """Expand top high-confidence boxes around their centres and clip to the image."""
    indices = np.flatnonzero(pred["conf"] >= conf_threshold)
    indices = indices[np.argsort(-pred["conf"][indices], kind="stable")]
    seed_count = len(indices)
    rois: list[tuple[int, int, int, int]] = []
    for idx in indices[:max_rois]:
        x1, y1, x2, y2 = (float(v) for v in pred["bboxes"][idx])
        cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        half_w = (x2 - x1) * expand / 2.0
        half_h = (y2 - y1) * expand / 2.0
        rx1 = max(0, int(round(cx - half_w)))
        ry1 = max(0, int(round(cy - half_h)))
        rx2 = min(width, int(round(cx + half_w)))
        ry2 = min(height, int(round(cy + half_h)))
        if rx2 > rx1 and ry2 > ry1:
            rois.append((rx1, ry1, rx2, ry2))
    return rois, seed_count


def letterbox_batch(images: list[np.ndarray], imgsz: int, device: torch.device) -> tuple[torch.Tensor, list[dict[str, float]]]:
    tensors: list[np.ndarray] = []
    metadata: list[dict[str, float]] = []
    for image in images:
        height, width = image.shape[:2]
        scale = min(imgsz / height, imgsz / width)
        new_w, new_h = int(round(width * scale)), int(round(height * scale))
        resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        canvas = np.full((imgsz, imgsz, 3), 114, dtype=np.uint8)
        left, top = (imgsz - new_w) // 2, (imgsz - new_h) // 2
        canvas[top:top + new_h, left:left + new_w] = resized
        tensors.append(canvas.transpose(2, 0, 1))
        metadata.append({"scale": scale, "left": float(left), "top": float(top)})
    batch = torch.from_numpy(np.stack(tensors)).to(device).float().div_(255.0)
    return batch, metadata


def map_prediction(
    prediction: torch.Tensor,
    meta: dict[str, float],
    offset: tuple[int, int],
    crop_shape: tuple[int, int],
) -> dict[str, np.ndarray]:
    if prediction is None or len(prediction) == 0:
        return empty_pred()
    array = prediction.detach().float().cpu().numpy()
    scale = float(meta["scale"])
    left, top = float(meta["left"]), float(meta["top"])
    x0, y0 = offset
    crop_h, crop_w = crop_shape
    array[:, 0:4:2] = (array[:, 0:4:2] - left) / scale + x0
    array[:, 1:4:2] = (array[:, 1:4:2] - top) / scale + y0
    array[:, [0, 2]] = np.clip(array[:, [0, 2]], x0, x0 + crop_w)
    array[:, [1, 3]] = np.clip(array[:, [1, 3]], y0, y0 + crop_h)
    keep = (array[:, 2] > array[:, 0]) & (array[:, 3] > array[:, 1])
    array = array[keep]
    return {
        "bboxes": array[:, :4].astype(np.float32),
        "conf": array[:, 4].astype(np.float32),
        "cls": array[:, 5].astype(np.int64),
    }


def infer_crops(
    backend: AutoBackend,
    device: torch.device,
    crops: list[tuple[np.ndarray, tuple[int, int]]],
    args: argparse.Namespace,
) -> dict[str, np.ndarray]:
    if not crops:
        return empty_pred()
    outputs: list[dict[str, np.ndarray]] = []
    with torch.inference_mode():
        for start in range(0, len(crops), args.infer_batch):
            group = crops[start:start + args.infer_batch]
            images = [item[0] for item in group]
            batch, metadata = letterbox_batch(images, args.imgsz, device)
            raw = backend(batch)
            predictions = nms.non_max_suppression(
                raw,
                conf_thres=args.conf,
                iou_thres=args.base_iou,
                classes=None,
                agnostic=False,
                multi_label=True,
                max_det=args.max_det,
                nc=0,
                end2end=backend.end2end,
            )
            for prediction, meta, (image, offset) in zip(predictions, metadata, group):
                outputs.append(map_prediction(prediction, meta, offset, image.shape[:2]))
    return concat_preds(outputs)


def fast_nms(pred: dict[str, np.ndarray], conf: float, iou_threshold: float) -> dict[str, np.ndarray]:
    """Class-aware NMS for already-decoded boxes, using torchvision's CPU/GPU kernels."""
    keep = pred["conf"] >= conf
    pred = {key: value[keep] for key, value in pred.items()}
    if not len(pred["conf"]):
        return empty_pred()
    order = np.argsort(-pred["conf"], kind="stable")
    pred = {key: value[order] for key, value in pred.items()}
    boxes = torch.from_numpy(pred["bboxes"])
    scores = torch.from_numpy(pred["conf"])
    classes = torch.from_numpy(pred["cls"])
    selected: list[int] = []
    for cls in torch.unique(classes).tolist():
        indices = torch.nonzero(classes == cls, as_tuple=False).flatten()
        selected.extend(indices[torchvision_nms(boxes[indices], scores[indices], iou_threshold)].tolist())
    selected = sorted(selected, key=lambda index: (-float(pred["conf"][index]), index))
    return {key: value[selected] for key, value in pred.items()}


def merge_prediction(raw: dict[str, np.ndarray], args: argparse.Namespace) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    raw_count = len(raw["conf"])
    suppressed = fast_nms(raw, args.conf, args.global_nms_iou)
    nms_count = len(suppressed["conf"])
    merged = {key: value[:args.max_det] for key, value in suppressed.items()}
    stats = {
        "raw_boxes": raw_count,
        "nms_boxes": nms_count,
        "merged_boxes": len(merged["conf"]),
        "suppressed_duplicates": raw_count - nms_count,
        "duplicate_rate": (raw_count - nms_count) / raw_count if raw_count else 0.0,
        "raw_boxes_conf025": int(np.count_nonzero(raw["conf"] >= FIXED_CONF)),
        "nms_boxes_conf025": int(np.count_nonzero(suppressed["conf"] >= FIXED_CONF)),
        "max_det_dropped": max(0, nms_count - len(merged["conf"])),
    }
    operating_raw = stats["raw_boxes_conf025"]
    stats["suppressed_duplicates_conf025"] = operating_raw - stats["nms_boxes_conf025"]
    stats["duplicate_rate_conf025"] = (
        stats["suppressed_duplicates_conf025"] / operating_raw if operating_raw else 0.0
    )
    return merged, stats


def infer_variant(
    variant: str,
    image: np.ndarray,
    original_raw: dict[str, np.ndarray] | None,
    backend: AutoBackend,
    device: torch.device,
    args: argparse.Namespace,
) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    height, width = image.shape[:2]
    if variant == "original":
        raw = infer_crops(backend, device, [(image, (0, 0))], args)
        return raw, {"roi_seed_count": 0, "roi_crop_count": 0}
    if variant in ("tile2", "tile3"):
        grid = 2 if variant == "tile2" else 3
        boxes = tile_boxes(width, height, grid, args.tile_overlap)
        crops = [(image[y0:y1, x0:x1], (x0, y0)) for x0, y0, x1, y1 in boxes]
        raw = infer_crops(backend, device, crops, args)
        return raw, {"roi_seed_count": 0, "roi_crop_count": 0}
    if variant == "roi":
        if original_raw is None:
            raise ValueError("ROI inference requires original predictions")
        rois, seed_count = expand_rois(
            original_raw, width, height, args.roi_conf, args.roi_expand, args.roi_max
        )
        crops = [(image[y0:y1, x0:x1], (x0, y0)) for x0, y0, x1, y1 in rois]
        second = infer_crops(backend, device, crops, args)
        return concat_preds((original_raw, second)), {
            "roi_seed_count": seed_count,
            "roi_crop_count": len(rois),
        }
    raise ValueError(f"Unknown variant: {variant}")


def image_paths(data: dict[str, Any], split: str, limit: int = 0) -> list[Path]:
    paths = sorted(
        path for path in Path(data[split]).iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )
    return paths[:limit] if limit > 0 else paths


def load_image(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def load_target(path: Path, width: int, height: int, class_count: int) -> dict[str, np.ndarray]:
    label_path = Path(data_label_path(path))
    if not label_path.is_file():
        return {"bboxes": np.empty((0, 4), dtype=np.float32), "cls": np.empty((0,), dtype=np.int64)}
    boxes: list[list[float]] = []
    classes: list[int] = []
    for line in label_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) < 5:
            raise ValueError(f"Invalid YOLO label: {label_path}")
        cls = int(float(fields[0]))
        if not 0 <= cls < class_count:
            raise ValueError(f"Class {cls} out of range in {label_path}")
        cx, cy, bw, bh = (float(value) for value in fields[1:5])
        boxes.append([
            (cx - bw / 2.0) * width,
            (cy - bh / 2.0) * height,
            (cx + bw / 2.0) * width,
            (cy + bh / 2.0) * height,
        ])
        classes.append(cls)
    if not boxes:
        return {"bboxes": np.empty((0, 4), dtype=np.float32), "cls": np.empty((0,), dtype=np.int64)}
    return {
        "bboxes": np.asarray(boxes, dtype=np.float32),
        "cls": np.asarray(classes, dtype=np.int64),
    }


def data_label_path(image_path: Path) -> Path:
    parts = list(image_path.parts)
    for index in range(len(parts) - 1, -1, -1):
        if parts[index] == "images":
            parts[index] = "labels"
            break
    path = Path(*parts)
    return path.with_suffix(".txt")


def fold_for(relpath: str) -> int:
    return int(hashlib.sha256(relpath.encode("utf-8")).hexdigest()[:8], 16) % 2


def inference_signature(args: argparse.Namespace, data: dict[str, Any], weights_hash: str) -> str:
    payload = {
        "cache_version": CACHE_VERSION,
        "data_yaml": data["yaml_file"],
        "data_yaml_sha256": sha256_file(Path(data["yaml_file"])),
        "weights_sha256": weights_hash,
        "imgsz": args.imgsz,
        "conf": args.conf,
        "base_iou": args.base_iou,
        "global_nms_iou": args.global_nms_iou,
        "max_det": args.max_det,
        "infer_batch": args.infer_batch,
        "max_images": args.max_images,
        "tile_overlap": args.tile_overlap,
        "roi_conf": args.roi_conf,
        "roi_expand": args.roi_expand,
        "roi_max": args.roi_max,
        "device": args.device,
        "ultralytics": ultralytics.__version__,
        "torch": torch.__version__,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def save_cache(path: Path, payload: dict[str, Any]) -> None:
    tmp_path = path.with_name(path.name + ".tmp")
    with tmp_path.open("wb") as handle:
        pickle.dump(payload, handle, protocol=pickle.HIGHEST_PROTOCOL)
    tmp_path.replace(path)


def load_cache(path: Path, signature: str, variants: tuple[str, ...]) -> list[dict[str, Any]] | None:
    if not path.is_file():
        return None
    with path.open("rb") as handle:
        payload = pickle.load(handle)
    metadata = payload.get("metadata", {})
    if metadata.get("inference_signature") != signature or tuple(metadata.get("variants", ())) != variants:
        return None
    return payload["records"]


def predict_split(
    split: str,
    data: dict[str, Any],
    variants: tuple[str, ...],
    backend: AutoBackend,
    device: torch.device,
    args: argparse.Namespace,
    signature: str,
    out_dir: Path,
) -> list[dict[str, Any]]:
    cache_path = out_dir / f"{split}_predictions.pkl"
    cached = load_cache(cache_path, signature, variants)
    if cached is not None:
        print(f"[cache] {split}: {len(cached)} images", flush=True)
        return cached

    paths = image_paths(data, split, args.max_images)
    print(f"[predict] {split}: {len(paths)} images, variants={variants}", flush=True)
    records: list[dict[str, Any]] = []
    stats = {variant: {"raw_boxes": 0, "nms_boxes": 0, "merged_boxes": 0,
                       "suppressed_duplicates": 0, "max_det_dropped": 0,
                       "raw_boxes_conf025": 0, "nms_boxes_conf025": 0,
                       "suppressed_duplicates_conf025": 0,
                       "roi_seed_count": 0, "roi_crop_count": 0, "images_with_roi": 0}
             for variant in variants}
    started = time.perf_counter()
    for index, path in enumerate(paths):
        image = load_image(path)
        height, width = image.shape[:2]
        relpath = path.resolve().relative_to(Path(data["path"]).resolve()).as_posix()
        record: dict[str, Any] = {
            "path": str(path),
            "relpath": relpath,
            "shape": (height, width),
            "fold": fold_for(relpath),
            "target": load_target(path, width, height, len(data["names"])),
        }
        original_raw: dict[str, np.ndarray] | None = None
        for variant in variants:
            if variant == "roi" and original_raw is None:
                original_raw, _ = infer_variant("original", image, None, backend, device, args)
            raw, extra = infer_variant(variant, image, original_raw, backend, device, args)
            merged, merge_stats = merge_prediction(raw, args)
            record[variant] = merged
            for key in ("raw_boxes", "nms_boxes", "merged_boxes", "suppressed_duplicates", "max_det_dropped",
                        "raw_boxes_conf025", "nms_boxes_conf025", "suppressed_duplicates_conf025"):
                stats[variant][key] += merge_stats[key]
            for key in ("roi_seed_count", "roi_crop_count"):
                stats[variant][key] += extra[key]
            stats[variant]["images_with_roi"] += int(extra["roi_crop_count"] > 0)
        records.append(record)
        if (index + 1) % 100 == 0 or index + 1 == len(paths):
            elapsed = time.perf_counter() - started
            print(f"[predict] {split}: {index + 1} images, {elapsed:.1f}s", flush=True)

    for variant in variants:
        item = stats[variant]
        raw_count = item["raw_boxes"]
        item["duplicate_rate"] = item["suppressed_duplicates"] / raw_count if raw_count else 0.0
        operating_raw = item["raw_boxes_conf025"]
        item["duplicate_rate_conf025"] = (
            item["suppressed_duplicates_conf025"] / operating_raw if operating_raw else 0.0
        )
        item["images_with_roi_rate"] = item["images_with_roi"] / len(records) if records else 0.0
    payload = {
        "metadata": {
            "inference_signature": signature,
            "split": split,
            "images": len(records),
            "variants": variants,
            "stats": stats,
        },
        "records": records,
    }
    save_cache(cache_path, payload)
    return records


def small_target_metrics(records: list[dict[str, Any]], variant: str) -> dict[str, Any]:
    tp = fn = 0
    for record in records:
        target = record["target"]
        areas = (target["bboxes"][:, 2] - target["bboxes"][:, 0]) * (target["bboxes"][:, 3] - target["bboxes"][:, 1])
        keep = areas <= SMALL_AREA
        small_target = {key: value[keep] for key, value in target.items()}
        matches = match_tp(record[variant], small_target, np.array([0.50]))
        tp += int(matches.sum())
        fn += int(len(small_target["cls"]) - matches.sum())
    return {"area_threshold_px2": SMALL_AREA, "tp": tp, "fn": fn, "recall": tp / (tp + fn) if tp + fn else 0.0}


def focus_with_names(records: list[dict[str, Any]], variant: str, names: list[str]) -> dict[str, Any]:
    per_class = evaluate_records(records, variant, names)["per_class"]
    weak = {name: per_class[name] for name in WEAK_CLASSES}
    macro = {
        key: float(np.mean([weak[name][key] for name in WEAK_CLASSES]))
        for key in ("ap50", "ap5095", "precision", "recall")
    }
    macro["instances"] = int(sum(weak[name]["instances"] for name in WEAK_CLASSES))
    return {"weak_classes": weak, "weak_macro": macro, "small_targets": small_target_metrics(records, variant)}


def stability_check(
    candidate: dict[str, Any],
    baseline: dict[str, Any],
    candidate_halves: dict[str, Any],
    baseline_halves: dict[str, Any],
    candidate_focus: dict[str, Any],
    baseline_focus: dict[str, Any],
) -> tuple[bool, dict[str, float]]:
    delta = {
        "map50": candidate["map50"] - baseline["map50"],
        "map5095": candidate["map5095"] - baseline["map5095"],
        "precision": candidate["precision"] - baseline["precision"],
        "recall": candidate["recall"] - baseline["recall"],
        "fixed_recall": candidate["micro_recall_conf025"] - baseline["micro_recall_conf025"],
        "weak_macro_ap50": candidate_focus["weak_macro"]["ap50"] - baseline_focus["weak_macro"]["ap50"],
        "small_recall": candidate_focus["small_targets"]["recall"] - baseline_focus["small_targets"]["recall"],
    }
    for half in ("half0", "half1"):
        for key in ("map50", "recall", "micro_recall_conf025"):
            delta[f"{half}_{key}"] = candidate_halves[half][key] - baseline_halves[half][key]
    stable = (
        delta["map50"] >= 0.002
        and delta["recall"] >= 0.002
        and delta["precision"] >= -0.005
        and delta["map5095"] >= -0.005
        and delta["fixed_recall"] >= 0.0
        and delta["weak_macro_ap50"] >= 0.0
        and delta["small_recall"] >= 0.0
        and all(delta[f"{half}_{key}"] >= 0.0 for half in ("half0", "half1")
                for key in ("map50", "recall", "micro_recall_conf025"))
    )
    return stable, delta


def benchmark(
    variant: str,
    data: dict[str, Any],
    backend: AutoBackend,
    device: torch.device,
    args: argparse.Namespace,
) -> dict[str, Any]:
    paths = image_paths(data, "val")[:args.runtime_images]
    images = [load_image(path) for path in paths]
    times: list[float] = []
    warmup = min(5, len(images) // 5)
    cuda = device.type == "cuda"
    if cuda:
        torch.cuda.reset_peak_memory_stats()
    for index, image in enumerate(images):
        started = time.perf_counter()
        original_raw = None
        if variant == "roi":
            original_raw, _ = infer_variant("original", image, None, backend, device, args)
        raw, _ = infer_variant(variant, image, original_raw, backend, device, args)
        merge_prediction(raw, args)
        if cuda:
            torch.cuda.synchronize()
        elapsed = (time.perf_counter() - started) * 1000.0
        if index >= warmup:
            times.append(elapsed)
    return {
        "label": variant,
        "images": len(times),
        "device": str(device),
        "pipeline_ms_p50": float(np.median(times)) if times else None,
        "pipeline_ms_p95": float(np.percentile(times, 95)) if times else None,
        "pipeline_ms_mean": float(np.mean(times)) if times else None,
        "peak_allocated_mib": torch.cuda.max_memory_allocated() / 1024**2 if cuda else None,
        "peak_reserved_mib": torch.cuda.max_memory_reserved() / 1024**2 if cuda else None,
        "note": "Includes crop, preprocess, inference, model NMS, coordinate merge and global NMS; excludes image decode",
    }


def fmt(value: float | None, digits: int = 4) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_per_class_csv(path: Path, names: list[str], variants: dict[str, dict[str, Any]]) -> None:
    rows: list[dict[str, Any]] = []
    for name in names:
        row: dict[str, Any] = {"class": name}
        for variant in VARIANTS:
            per_class = variants[variant]["per_class"][name]
            for key in ("ap50", "ap5095", "precision", "recall", "instances"):
                row[f"{variant}_{key}"] = per_class[key]
        row["tile2_minus_original_ap50"] = variants["tile2"]["per_class"][name]["ap50"] - variants["original"]["per_class"][name]["ap50"]
        row["tile3_minus_original_ap50"] = variants["tile3"]["per_class"][name]["ap50"] - variants["original"]["per_class"][name]["ap50"]
        row["roi_minus_original_ap50"] = variants["roi"]["per_class"][name]["ap50"] - variants["original"]["per_class"][name]["ap50"]
        rows.append(row)
    write_csv(path, rows)


def write_val_markdown(
    path: Path,
    variants: dict[str, dict[str, Any]],
    focus: dict[str, dict[str, Any]],
    runtime: dict[str, dict[str, Any]],
    prediction_stats: dict[str, dict[str, Any]],
    stability: dict[str, dict[str, Any]],
    selected: str,
    stable: bool,
) -> None:
    lines = [
        "# Tiled YOLO — val 结果",
        "",
        "主表为 90 类。Precision/Recall 是 Ultralytics 最大 F1 工作点；fixed-0.25 是 conf≥0.25、"
        "同类全局 NMS IoU=0.5 的微平均指标。切块重叠率 20%；ROI 由首轮 conf≥0.50 框外扩 1.5 倍，"
        "每图最多 32 个 ROI。重复框率@0.25 是 conf≥0.25 原始框中被全局同类 NMS 抑制的比例；"
        "全置信度版本见 JSON。所有方案共用单图 640×640 letterbox、模型 NMS IoU=0.7、"
        "全局同类 NMS IoU=0.5；原图基线只用于本报告内部对比。",
        "",
        "## 主结果",
        "",
        "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 P | fixed-0.25 R | 重复框率@0.25 | 原始→合并框数 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for variant in VARIANTS:
        item = variants[variant]
        stats = prediction_stats[variant]
        lines.append(
            f"| {VARIANT_LABELS[variant]} | {fmt(item['map50'])} | {fmt(item['map5095'])} "
            f"| {fmt(item['precision'])} | {fmt(item['recall'])} | {fmt(item['micro_precision_conf025'])} "
            f"| {fmt(item['micro_recall_conf025'])} | {fmt(stats['duplicate_rate_conf025'])} "
            f"| {stats['raw_boxes']}→{stats['merged_boxes']} |"
        )
    lines += [
        "",
        "## 弱类重点（mAP@50 / Precision / Recall）",
        "",
        "| 类别 | val 实例 | 原图 AP/P/R | 2x2 AP/P/R | 3x3 AP/P/R | ROI AP/P/R |",
        "| --- | ---: | --- | --- | --- | --- |",
    ]
    for name in WEAK_CLASSES:
        cells = []
        for variant in VARIANTS:
            item = focus[variant]["weak_classes"][name]
            cells.append(f"{fmt(item['ap50'])}/{fmt(item['precision'])}/{fmt(item['recall'])}")
        lines.append(f"| {name} | {focus['original']['weak_classes'][name]['instances']} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "弱类宏平均与小于 32x32 像素目标：",
        "",
        "| 方案 | 弱类宏 AP50 | 弱类宏 Recall | 小目标 TP/FN | 小目标 Recall@0.5 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for variant in VARIANTS:
        item = focus[variant]
        small = item["small_targets"]
        lines.append(
            f"| {VARIANT_LABELS[variant]} | {fmt(item['weak_macro']['ap50'])} | {fmt(item['weak_macro']['recall'])} "
            f"| {small['tp']}/{small['fn']} | {fmt(small['recall'])} |"
        )
    lines += [
        "",
        "小目标 Recall 只检查 GT 框面积≤1024 的目标是否被命中，不把大目标预测计入小目标误报；"
        "它用于诊断漏检，不等同于小目标 AP。仓库没有遮挡标签，遮挡类以指定弱类作为代理。",
        "",
        "## 延迟与显存（val 固定前 100 图，warmup 5 图）",
        "",
        "| 方案 | p50 ms | p95 ms | 平均 ms | peak allocated MiB | peak reserved MiB |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for variant in VARIANTS:
        item = runtime[variant]
        lines.append(
            f"| {VARIANT_LABELS[variant]} | {fmt(item['pipeline_ms_p50'], 2)} | {fmt(item['pipeline_ms_p95'], 2)} "
            f"| {fmt(item['pipeline_ms_mean'], 2)} | {fmt(item['peak_allocated_mib'], 1)} | {fmt(item['peak_reserved_mib'], 1)} |"
        )
    lines += [
        "",
        "## val 稳定门控",
        "",
        "要求 ΔmAP@50≥0.002、ΔRecall≥0.002、ΔPrecision≥-0.005、ΔmAP@50:95≥-0.005、"
        "fixed-0.25 ΔRecall≥0、弱类宏 AP50 不退、小目标 Recall 不退，且两个按路径哈希固定的 val 半集"
        "ΔmAP@50、ΔRecall、fixed-0.25 ΔRecall 均不为负。",
        "",
        "| 候选 | ΔmAP50 | ΔRecall | ΔPrecision | 弱类宏 ΔAP50 | 小目标 ΔR | 半集0 ΔR | 半集1 ΔR | 通过 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for variant in ("tile2", "tile3", "roi"):
        item = stability[variant]
        delta = item["delta"]
        lines.append(
            f"| {VARIANT_LABELS[variant]} | {delta['map50']:+.4f} | {delta['recall']:+.4f} "
            f"| {delta['precision']:+.4f} | {delta['weak_macro_ap50']:+.4f} | {delta['small_recall']:+.4f} "
            f"| {delta['half0_recall']:+.4f} | {delta['half1_recall']:+.4f} | {'是' if item['stable'] else '否'} |"
        )
    lines += [
        "",
        f"当前选择：**{VARIANT_LABELS[selected]}**；val 稳定门控：**{'通过' if stable else '未通过'}**。",
        "",
        "每类 AP/Precision/Recall 完整表见 `val_per_class.csv`。",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_summary(
    path: Path,
    variants: dict[str, dict[str, Any]],
    focus: dict[str, dict[str, Any]],
    runtime: dict[str, dict[str, Any]],
    prediction_stats: dict[str, dict[str, Any]],
    stability: dict[str, dict[str, Any]],
    selected: str,
    stable: bool,
    test_status: str,
    test_confirmed: bool | None,
) -> None:
    if stable and test_confirmed:
        conclusion = f"值得接入：val 稳定门控和一次性 test 确认均通过，推荐 {VARIANT_LABELS[selected]}。"
    elif stable and test_status == "ran":
        conclusion = f"暂不值得接入：{VARIANT_LABELS[selected]} 通过 val 门控，但一次性 test 确认未通过。"
    elif stable:
        conclusion = f"val 显示稳定收益，推荐 {VARIANT_LABELS[selected]}，但 test 尚未确认，暂不接入。"
    else:
        conclusion = "不值得接入：val 没有方案通过预声明稳定门控，test 不运行。"
    lines = [
        "# Tiled YOLO 评估结论",
        "",
        f"**{conclusion}**",
        "",
        "口径：所有方案共用单图 640×640 letterbox、模型 NMS IoU=0.7、全局同类 NMS IoU=0.5；"
        "本报告原图基线只用于内部对比，不与历史 rect-batch 指标混用。",
        "",
        "## val 主结果",
        "",
        "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | 弱类宏 AP50 | 小目标 R@0.5 | 重复框率@0.25 | p50 ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for variant in VARIANTS:
        item = variants[variant]
        lines.append(
            f"| {VARIANT_LABELS[variant]} | {fmt(item['map50'])} | {fmt(item['map5095'])} "
            f"| {fmt(item['precision'])} | {fmt(item['recall'])} | {fmt(focus[variant]['weak_macro']['ap50'])} "
            f"| {fmt(focus[variant]['small_targets']['recall'])} | {fmt(prediction_stats[variant]['duplicate_rate_conf025'])} "
            f"| {fmt(runtime[variant]['pipeline_ms_p50'], 2)} |"
        )
    lines += [
        "",
        "## 推荐切块策略",
        "",
    ]
    stable_variants = [variant for variant in ("tile2", "tile3", "roi") if stability[variant]["stable"]]
    if "tile2" in stable_variants:
        lines.append("优先 2x2、20% 重叠：在收益与 4 次推理成本之间最平衡。")
    elif "tile3" in stable_variants:
        lines.append("只有 3x3、20% 重叠通过；仅当 9 次推理的延迟和显存可接受时采用。")
    elif "roi" in stable_variants:
        lines.append("采用高置信框外扩 1.5 倍 ROI 二次检测；保留原图结果并做全局同类 NMS。")
    else:
        lines.append("不采用切块或 ROI 作为默认路径；优先补弱类、遮挡和极小目标数据。")
    for variant in ("tile2", "tile3", "roi"):
        improved = sum(
            variants[variant]["per_class"][name]["ap50"] > variants["original"]["per_class"][name]["ap50"] + 1e-9
            for name in variants["original"]["per_class"]
        )
        regressed = sum(
            variants[variant]["per_class"][name]["ap50"] < variants["original"]["per_class"][name]["ap50"] - 1e-9
            for name in variants["original"]["per_class"]
        )
        lines.append(
            f"- {VARIANT_LABELS[variant]}：90 类中 AP50 提升 {improved} 类、退化 {regressed} 类；"
            f"弱类宏 AP50 Δ={stability[variant]['delta']['weak_macro_ap50']:+.4f}。"
        )
    lines += [
        "",
        f"选中方案：{VARIANT_LABELS[selected]}；test 状态：{test_status}。",
        "",
        "## 风险",
        "",
        "- ROI 只能复核首轮已看见的高置信目标，无法救回完全漏掉的小目标；每图 32 个 ROI 上限也可能截断密集场景。",
        "- 切块会把跨边界目标切成局部框，重叠区产生重复框；全局 NMS IoU=0.5 对宽高比变化仍可能误杀或漏杀。",
        "- 小块上采样会改变置信度分布，现有逐类阈值不能直接照搬；接入前需重新校准并回归端到端风险漏报。",
        "- 仓库没有遮挡标注，本报告用指定弱类代理遮挡难例；小目标 Recall 也不等于小目标 AP。",
        "- val 选参有过拟合风险；test 只在 val 门控通过后运行一次。本机 GPU 数据不能直接替代部署设备。",
        "",
        "## 复现",
        "",
        "```bash",
        f"python scripts/evaluate_tiled_yolo.py --device 0 --data \"{DEFAULT_DATA}\" --weights \"{DEFAULT_WEIGHTS}\" --out \"{DEFAULT_OUT}\"",
        "python scripts/evaluate_tiled_yolo.py --device 0 --data \"" + str(DEFAULT_DATA) + "\" --weights \"" + str(DEFAULT_WEIGHTS) + "\" --out \"" + str(DEFAULT_OUT) + "\" --run-test",
        "```",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_test_markdown(path: Path, payload: dict[str, Any]) -> None:
    if payload.get("status") != "ran":
        path.write_text("# test 确认\n\n**未运行。** " + payload.get("reason", "") + "\n", encoding="utf-8")
        return
    lines = [
        "# Tiled YOLO — test 一次性确认",
        "",
        f"选中方案：{VARIANT_LABELS[payload['selected']]}；test 未参与选参。",
        "",
        "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | 弱类宏 AP50 | 小目标 R@0.5 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for variant, item in payload["variants"].items():
        focus = payload["focused"][variant]
        lines.append(
            f"| {VARIANT_LABELS[variant]} | {fmt(item['map50'])} | {fmt(item['map5095'])} "
            f"| {fmt(item['precision'])} | {fmt(item['recall'])} | {fmt(focus['weak_macro']['ap50'])} "
            f"| {fmt(focus['small_targets']['recall'])} |"
        )
    lines += ["", "Δ（选中 - 原图）：" + json.dumps(payload["delta_minus_original"], ensure_ascii=False), "",
              f"确认规则：{'通过' if payload['test_confirmed'] else '未通过'}。", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def verify_model_names(weights: Path, names: list[str]) -> None:
    checkpoint = torch.load(weights, map_location="cpu", weights_only=False)
    model = checkpoint.get("ema") or checkpoint.get("model")
    if model is None:
        raise RuntimeError(f"Checkpoint has no model/EMA: {weights}")
    model_names = {int(key): str(value) for key, value in model.names.items()}
    if names_list(model_names) != names:
        raise ValueError("Checkpoint classes do not exactly match data.yaml")
    del checkpoint, model
    gc.collect()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--device", default="0")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.001)
    parser.add_argument("--base-iou", type=float, default=0.70)
    parser.add_argument("--global-nms-iou", type=float, default=0.50)
    parser.add_argument("--max-det", type=int, default=300)
    parser.add_argument("--infer-batch", type=int, default=16)
    parser.add_argument("--tile-overlap", type=float, default=0.20)
    parser.add_argument("--roi-conf", type=float, default=0.50)
    parser.add_argument("--roi-expand", type=float, default=1.50)
    parser.add_argument("--roi-max", type=int, default=32)
    parser.add_argument("--runtime-images", type=int, default=100)
    parser.add_argument("--max-images", type=int, default=0, help="0 uses the full split; intended for smoke tests")
    parser.add_argument("--skip-runtime", action="store_true")
    parser.add_argument("--run-test", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    return parser.parse_args()


def self_test() -> None:
    boxes = tile_boxes(640, 480, 2, 0.2)
    assert len(boxes) == 4
    assert min(x0 for x0, _, _, _ in boxes) == 0 and min(y0 for _, y0, _, _ in boxes) == 0
    assert max(x1 for _, _, x1, _ in boxes) == 640 and max(y1 for _, _, _, y1 in boxes) == 480
    assert any(boxes[i][2] > boxes[i + 1][0] for i in (0, 2))
    pred = {"bboxes": np.array([[10, 10, 20, 20], [10, 10, 20, 20], [30, 30, 40, 40]], dtype=np.float32),
            "conf": np.array([0.9, 0.8, 0.7], dtype=np.float32),
            "cls": np.array([0, 0, 1], dtype=np.int64)}
    args = argparse.Namespace(conf=0.001, global_nms_iou=0.5, max_det=300)
    merged, stats = merge_prediction(pred, args)
    assert len(merged["conf"]) == 2 and stats["suppressed_duplicates"] == 1
    rois, seeds = expand_rois(pred, 640, 480, 0.85, 1.5, 32)
    assert seeds == 1 and rois == [(8, 8, 22, 22)]
    print("self-test: OK")


def main() -> None:
    args = parse_args()
    if args.self_test:
        self_test()
        return
    for path in (args.data, args.weights):
        if not path.is_file():
            raise FileNotFoundError(path)
    if not 0.0 < args.conf < 1.0 or not 0.0 < args.base_iou < 1.0 or not 0.0 < args.global_nms_iou < 1.0:
        raise ValueError("conf and IoU thresholds must be in (0, 1)")
    if not 0.0 <= args.tile_overlap < 1.0 or args.roi_expand < 1.0 or args.roi_max <= 0 or args.max_images < 0:
        raise ValueError("Invalid tile/ROI configuration")
    if str(args.device).isdigit() and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but unavailable; use --device cpu")

    args.out = args.out.resolve()
    args.data = args.data.resolve()
    args.weights = args.weights.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    data = resolve_dataset(args.data)
    names = names_list(data["names"])
    if not set(WEAK_CLASSES).issubset(names):
        raise ValueError("Dataset is missing one or more focused weak classes")
    verify_model_names(args.weights, names)
    weights_hash = sha256_file(args.weights)
    signature = inference_signature(args, data, weights_hash)
    device = normalized_device(args.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA device requested but unavailable")

    metadata = {
        "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "python": sys.version,
        "platform": platform.platform(),
        "torch": torch.__version__,
        "torch_cuda": torch.version.cuda,
        "ultralytics": ultralytics.__version__,
        "device_requested": args.device,
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "data_yaml": str(args.data),
        "data_yaml_sha256": sha256_file(args.data),
        "dataset_root": str(data["path"]),
        "dataset_note": "unified_v3_balanced was removed; balance_dataset.py copied val/test unchanged from unified_v3",
        "weights": str(args.weights),
        "weights_sha256": weights_hash,
        "classes": len(names),
        "imgsz": args.imgsz,
        "conf": args.conf,
        "base_iou": args.base_iou,
        "global_nms_iou": args.global_nms_iou,
        "max_det": args.max_det,
        "infer_batch": args.infer_batch,
        "max_images": args.max_images,
        "tile_overlap": args.tile_overlap,
        "roi_conf": args.roi_conf,
        "roi_expand": args.roi_expand,
        "roi_max": args.roi_max,
        "fixed_conf": FIXED_CONF,
        "fixed_nms_iou": FIXED_NMS_IOU,
        "small_area_px2": SMALL_AREA,
        "weak_classes": list(WEAK_CLASSES),
        "inference_signature": signature,
        "protocol": "val selects; test runs once only after stable val gain",
    }
    write_json(args.out / "run_metadata.json", metadata)

    print("[model] loading local checkpoint", flush=True)
    backend = AutoBackend(str(args.weights), device=device, fp16=False, verbose=False)
    backend.warmup()
    val_records = predict_split("val", data, VARIANTS, backend, device, args, signature, args.out)
    val_variants = {variant: evaluate_records(val_records, variant, names) for variant in VARIANTS}
    val_focus = {variant: focus_with_names(val_records, variant, names) for variant in VARIANTS}
    baseline_halves = {
        half: compact(evaluate_records([record for record in val_records if record["fold"] == int(half[-1])], "original", names))
        for half in ("half0", "half1")
    }
    stability: dict[str, dict[str, Any]] = {}
    for variant in ("tile2", "tile3", "roi"):
        halves = {
            half: compact(evaluate_records([record for record in val_records if record["fold"] == int(half[-1])], variant, names))
            for half in ("half0", "half1")
        }
        stable, delta = stability_check(
            val_variants[variant], val_variants["original"], halves, baseline_halves,
            val_focus[variant], val_focus["original"],
        )
        stability[variant] = {"stable": stable, "delta": delta, "halves": halves}
    stable_variants = [variant for variant in ("tile2", "tile3", "roi") if stability[variant]["stable"]]
    pool = stable_variants or ["tile2", "tile3", "roi"]
    selected = max(
        pool,
        key=lambda variant: (
            val_focus[variant]["weak_macro"]["ap50"],
            val_variants[variant]["map5095"],
            val_variants[variant]["map50"],
            val_variants[variant]["recall"],
        ),
    )
    stable = bool(stable_variants)
    selection_fingerprint = hashlib.sha256(
        json.dumps({"signature": signature, "selected": selected, "stable": stable}, sort_keys=True).encode("utf-8")
    ).hexdigest()

    if args.skip_runtime:
        runtime = {variant: {
            "pipeline_ms_p50": None, "pipeline_ms_p95": None, "pipeline_ms_mean": None,
            "peak_allocated_mib": None, "peak_reserved_mib": None,
        } for variant in VARIANTS}
    else:
        runtime = {variant: benchmark(variant, data, backend, device, args) for variant in VARIANTS}
    write_json(args.out / "runtime.json", runtime)

    with (args.out / "val_predictions.pkl").open("rb") as handle:
        prediction_stats = pickle.load(handle)["metadata"]["stats"]
    write_json(args.out / "val_results.json", {
        "split": "val",
        "images": len(val_records),
        "inference_signature": signature,
        "variants": val_variants,
        "focused": val_focus,
        "baseline_halves": baseline_halves,
        "stability": stability,
        "selected": selected,
        "stable_val_gain": stable,
        "selection_fingerprint": selection_fingerprint,
        "runtime": runtime,
        "prediction_stats": prediction_stats,
    })
    write_per_class_csv(args.out / "val_per_class.csv", names, val_variants)
    write_csv(args.out / "val_results.csv", [
        {"variant": variant, **compact(val_variants[variant]), **{f"runtime_{key}": value for key, value in runtime[variant].items()}}
        for variant in VARIANTS
    ])
    write_val_markdown(
        args.out / "val_results.md", val_variants, val_focus, runtime, prediction_stats,
        stability, selected, stable,
    )

    test_path = args.out / "test_results.json"
    test_confirmed: bool | None = None
    test_payload: dict[str, Any] | None = None
    if test_path.is_file():
        previous = json.loads(test_path.read_text(encoding="utf-8"))
        if previous.get("status") == "ran" and previous.get("selection_fingerprint") != selection_fingerprint:
            raise RuntimeError("Refusing to reuse test after the val-selected configuration changed")
        if previous.get("status") == "ran" and previous.get("selection_fingerprint") == selection_fingerprint:
            test_confirmed = previous.get("test_confirmed")
            test_payload = previous
    if not stable:
        test_payload = {
            "split": "test", "status": "not_run",
            "reason": "val did not meet the pre-declared stability gate; test was not touched",
            "selection_fingerprint": selection_fingerprint,
        }
        write_json(test_path, test_payload)
    elif args.run_test and (test_payload is None or test_payload.get("status") != "ran"):
        print("[test] stable val gate passed; running the single confirmation", flush=True)
        test_records = predict_split("test", data, ("original", selected), backend, device, args, signature, args.out)
        test_variants = {
            variant: evaluate_records(test_records, variant, names)
            for variant in ("original", selected)
        }
        test_focus = {variant: focus_with_names(test_records, variant, names) for variant in ("original", selected)}
        delta = {
            key: test_variants[selected][key] - test_variants["original"][key]
            for key in ("map50", "map5095", "precision", "recall", "micro_recall_conf025")
        }
        delta["weak_macro_ap50"] = test_focus[selected]["weak_macro"]["ap50"] - test_focus["original"]["weak_macro"]["ap50"]
        delta["small_recall"] = test_focus[selected]["small_targets"]["recall"] - test_focus["original"]["small_targets"]["recall"]
        test_confirmed = (
            delta["map50"] >= 0.0 and delta["recall"] >= 0.0 and delta["precision"] >= -0.01
            and delta["map5095"] >= -0.005 and delta["micro_recall_conf025"] >= 0.0
            and delta["weak_macro_ap50"] >= 0.0 and delta["small_recall"] >= 0.0
        )
        test_payload = {
            "split": "test", "status": "ran", "images": len(test_records),
            "selection_fingerprint": selection_fingerprint, "selected": selected,
            "variants": test_variants, "focused": test_focus,
            "delta_minus_original": delta, "test_confirmed": test_confirmed,
            "runtime_reference": "val runtime.json; test was not used for timing selection",
        }
        write_json(test_path, test_payload)
    elif test_payload is None:
        if test_path.is_file():
            test_payload = json.loads(test_path.read_text(encoding="utf-8"))
        else:
            test_payload = {
                "split": "test", "status": "not_run",
                "reason": "val-only run; use --run-test after the val gate passes",
                "selection_fingerprint": selection_fingerprint,
            }
            write_json(test_path, test_payload)

    write_test_markdown(args.out / "test_results.md", test_payload)
    test_status = test_payload.get("status", "not_run")
    write_summary(
        args.out / "summary.md", val_variants, val_focus, runtime, prediction_stats,
        stability, selected, stable, test_status, test_confirmed,
    )
    metadata["finished_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    metadata["selected"] = selected
    metadata["stable_val_gain"] = stable
    metadata["selection_fingerprint"] = selection_fingerprint
    metadata["test_status"] = test_status
    metadata["test_confirmed"] = test_confirmed
    metadata["worth_integrating"] = bool(stable and test_confirmed)
    write_json(args.out / "run_metadata.json", metadata)
    del backend
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    print(f"[done] selected={selected}, stable_val_gain={stable}, test={test_status}", flush=True)
    print(f"[done] results: {args.out}", flush=True)


if __name__ == "__main__":
    main()
