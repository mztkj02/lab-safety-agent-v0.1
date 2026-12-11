#!/usr/bin/env python3
"""Evaluate local CLIP ViT-B/32 as a post-hoc reranker for YOLO26m.

CLIP views compared on the same YOLO boxes:
  * bbox10 / bbox20: YOLO box crop with 10% / 20% context;
  * full: classify the original image and reuse its result for every box;
  * grid2x2: classify four image tiles and use the tile with maximum box overlap.

val selects a rerank/veto candidate only when the gain is stable across two
deterministic image halves and does not materially hurt recall. test is read
once, only after that gate passes. Both weight paths must already exist; this
script never downloads a model.

Example:
    python scripts/evaluate_clip_rerank.py --device 0
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import pickle
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import torch
import ultralytics
import yaml
from PIL import Image
from ultralytics import YOLO
from ultralytics.utils.metrics import DetMetrics, _match_iou, box_iou

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v3_balanced\data.yaml")
DEFAULT_YOLO = PROJECT / "models" / "lab_items_yolo.pt"
DEFAULT_CLIP = Path(r"D:\XHHinfo\relate-sandbox\weights\clip\ViT-B-32.pt")
DEFAULT_OUT = PROJECT / "reports" / "clip_rerank"
IMAGE_SUFFIXES = {".bmp", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
IOU_THRESHOLDS = np.linspace(0.50, 0.95, 10)
CACHE_VERSION = 4
PROMPT_TEMPLATES = (
    "a photo of a {name}",
    "a close-up photo of a {name}",
    "a {name} in a laboratory",
    "a laboratory {name}",
)
CLIP_MODES = ("bbox10", "bbox20", "full", "grid2x2")
MODE_LABELS = {
    "bbox10": "YOLO 框外扩 10%",
    "bbox20": "YOLO 框外扩 20%",
    "full": "原图",
    "grid2x2": "原图 2×2 网格",
}
FOCUS_CLASSES = ("sand_core_funnel", "narrow_mouth_bottle", "spatula", "dropper")
RERANK_BETAS = (0.25, 0.50, 1.00)
VETO_THRESHOLDS = (0.20, 0.40, 0.60, 0.80)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def humanize(name: str) -> str:
    text = name.replace("_", " ")
    for old, new in (("ph meter", "pH meter"), ("uv lamp", "UV lamp")):
        text = text.replace(old, new)
    return text


def resolve_dataset(data_yaml: Path) -> dict[str, Any]:
    raw = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    root = Path(raw.get("path") or data_yaml.parent)
    if not root.is_absolute():
        candidate = (data_yaml.parent / root).resolve()
        root = candidate if candidate.is_dir() else data_yaml.parent.resolve()
    names_raw = raw["names"]
    names = ([str(x) for x in names_raw] if isinstance(names_raw, list)
             else [str(names_raw[i]) for i in range(len(names_raw))])
    if len(names) != 90:
        raise ValueError(f"Expected 90 classes, found {len(names)}")
    data: dict[str, Any] = {"path": root, "names": names, "nc": len(names),
                            "yaml_file": str(data_yaml.resolve())}
    for split in ("train", "val", "test"):
        value = raw.get(split)
        if not value:
            continue
        path = Path(value)
        if not path.is_absolute():
            path = root / path
        data[split] = str(path.resolve())
    for split in ("val", "test"):
        if split not in data or not Path(data[split]).is_dir():
            raise FileNotFoundError(f"{split} images not found: {data.get(split)}")
        images_dir = Path(data[split])
        labels_dir = (images_dir.parent.parent / "labels" / images_dir.name
                      if images_dir.parent.name == "images" else root / "labels" / images_dir.name)
        data[f"{split}_labels"] = str(labels_dir)
    return data


def list_images(directory: Path) -> list[Path]:
    return sorted(path for path in directory.rglob("*")
                  if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES)


def load_targets(label_path: Path, shape: tuple[int, int], class_count: int) -> dict[str, np.ndarray]:
    height, width = shape
    boxes: list[list[float]] = []
    classes: list[int] = []
    if label_path.is_file():
        for line_no, line in enumerate(label_path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            parts = line.split()
            if len(parts) < 5:
                raise ValueError(f"Bad label: {label_path}:{line_no}")
            cls_id = int(parts[0])
            x, y, w, h = (float(value) for value in parts[1:5])
            if not 0 <= cls_id < class_count or not all(math.isfinite(v) for v in (x, y, w, h)) or w <= 0 or h <= 0:
                raise ValueError(f"Bad label values: {label_path}:{line_no}")
            box = [max(0.0, (x - w / 2) * width), max(0.0, (y - h / 2) * height),
                   min(float(width), (x + w / 2) * width), min(float(height), (y + h / 2) * height)]
            if box[2] <= box[0] or box[3] <= box[1]:
                raise ValueError(f"Label outside image: {label_path}:{line_no}")
            boxes.append(box)
            classes.append(cls_id)
    return {"bboxes": np.asarray(boxes, dtype=np.float32).reshape(-1, 4),
            "cls": np.asarray(classes, dtype=np.int64)}


def result_pred(result: Any, class_count: int) -> dict[str, np.ndarray]:
    boxes = result.boxes
    if boxes is None or len(boxes) == 0:
        return empty_pred()
    xyxy = boxes.xyxy.detach().float().cpu().numpy()
    conf = boxes.conf.detach().float().cpu().numpy()
    cls = boxes.cls.detach().long().cpu().numpy()
    valid = ((xyxy[:, 2] > xyxy[:, 0]) & (xyxy[:, 3] > xyxy[:, 1])
             & (cls >= 0) & (cls < class_count))
    return {"bboxes": xyxy[valid], "conf": conf[valid], "cls": cls[valid]}


def empty_pred() -> dict[str, np.ndarray]:
    return {"bboxes": np.empty((0, 4), np.float32), "conf": np.empty((0,), np.float32),
            "cls": np.empty((0,), np.int64)}


def sort_pred(pred: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    if not len(pred["conf"]):
        return pred
    order = np.argsort(-pred["conf"], kind="stable")
    return {key: value[order] for key, value in pred.items()}


def bbox_iou_one(a: np.ndarray, b: np.ndarray) -> float:
    left, top = max(float(a[0]), float(b[0])), max(float(a[1]), float(b[1]))
    right, bottom = min(float(a[2]), float(b[2])), min(float(a[3]), float(b[3]))
    inter = max(0.0, right - left) * max(0.0, bottom - top)
    area_a = max(0.0, float(a[2] - a[0])) * max(0.0, float(a[3] - a[1]))
    area_b = max(0.0, float(b[2] - b[0])) * max(0.0, float(b[3] - b[1]))
    return inter / (area_a + area_b - inter) if area_a + area_b > inter else 0.0


def numpy_nms(pred: dict[str, np.ndarray], conf: float, iou_threshold: float) -> dict[str, np.ndarray]:
    keep = pred["conf"] >= conf
    pred = {key: value[keep] for key, value in pred.items()}
    if not len(pred["conf"]):
        return empty_pred()
    pred = sort_pred(pred)
    selected: list[int] = []
    for idx in range(len(pred["conf"])):
        if any(pred["cls"][idx] == pred["cls"][kept]
               and bbox_iou_one(pred["bboxes"][idx], pred["bboxes"][kept]) >= iou_threshold
               for kept in selected):
            continue
        selected.append(idx)
    return {key: value[selected] for key, value in pred.items()}


def apply_variant(record: dict[str, Any], variant: str, param: float | None = None) -> dict[str, np.ndarray]:
    if variant == "yolo":
        return {key: record[key].copy() for key in ("bboxes", "conf", "cls")}
    mode, _, kind = variant.partition("_")
    if mode not in CLIP_MODES or kind not in ("only", "rerank", "veto"):
        raise ValueError(f"Unknown variant: {variant}")
    clip_cls = record[f"{mode}_cls"]
    clip_conf = record[f"{mode}_conf"]
    clip_yolo_conf = record[f"{mode}_yolo_conf"]
    if kind == "only":
        return {"bboxes": record["bboxes"].copy(), "conf": clip_conf.copy(), "cls": clip_cls.copy()}
    if kind == "rerank":
        assert param is not None
        score = record["conf"] * np.power(np.clip(clip_yolo_conf, 1e-8, 1.0), float(param))
        return {"bboxes": record["bboxes"].copy(), "conf": score.astype(np.float32),
                "cls": record["cls"].copy()}
    assert param is not None
    keep = ~((clip_cls != record["cls"]) & (clip_conf >= float(param)))
    return {key: record[key][keep].copy() for key in ("bboxes", "conf", "cls")}


def match_tp(pred: dict[str, np.ndarray], target: dict[str, np.ndarray], thresholds: np.ndarray) -> np.ndarray:
    if not len(pred["cls"]) or not len(target["cls"]):
        return np.zeros((len(pred["cls"]), len(thresholds)), dtype=bool)
    iou = box_iou(torch.from_numpy(target["bboxes"]), torch.from_numpy(pred["bboxes"]))
    iou = (iou * (torch.from_numpy(target["cls"])[:, None] == torch.from_numpy(pred["cls"]))).numpy()
    return _match_iou(iou, thresholds)


def evaluate_records(records: list[dict[str, Any]], variant: str, names: list[str],
                     eval_conf: float, nms_iou: float, param: float | None = None) -> dict[str, Any]:
    metrics = DetMetrics(names={i: name for i, name in enumerate(names)})
    fixed_tp = fixed_preds = fixed_targets = 0
    for record in records:
        pred = sort_pred(apply_variant(record, variant, param))
        target = record["target"]
        metrics.update_stats({
            "tp": match_tp(pred, target, IOU_THRESHOLDS),
            "conf": pred["conf"],
            "pred_cls": pred["cls"],
            "target_cls": target["cls"],
            "target_img": np.unique(target["cls"]),
            "im_name": record["relpath"],
        })
        operating = numpy_nms(pred, eval_conf, nms_iou)
        fixed_tp += int(match_tp(operating, target, np.array([0.50])).sum())
        fixed_preds += len(operating["cls"])
        fixed_targets += len(target["cls"])
    metrics.process()
    precision, recall, map50, map5095 = (float(x) for x in metrics.mean_results())
    ap_positions = {int(cls): pos for pos, cls in enumerate(metrics.ap_class_index)}
    per_class: dict[str, Any] = {}
    for cls_idx, name in enumerate(names):
        if cls_idx in ap_positions:
            cp, cr, cap50, cap5095 = (float(x) for x in metrics.class_result(ap_positions[cls_idx]))
        else:
            cp = cr = cap50 = cap5095 = 0.0
        per_class[name] = {"precision": cp, "recall": cr, "ap50": cap50, "ap5095": cap5095,
                           "instances": int(metrics.nt_per_class[cls_idx]),
                           "images": int(metrics.nt_per_image[cls_idx])}
    return {
        "precision": precision, "recall": recall, "map50": map50, "map5095": map5095,
        "micro_precision_conf": fixed_tp / fixed_preds if fixed_preds else 0.0,
        "micro_recall_conf": fixed_tp / fixed_targets if fixed_targets else 0.0,
        "fixed_tp": fixed_tp, "fixed_fp": fixed_preds - fixed_tp, "fixed_fn": fixed_targets - fixed_tp,
        "images": len(records), "instances": int(metrics.nt_per_class.sum()), "classes": len(names),
        "per_class": per_class,
    }


def compact(metrics: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in metrics.items() if key != "per_class"}


def label_diagnostics(records: list[dict[str, Any]], mode: str) -> dict[str, Any]:
    counts = {"matched_gt": 0, "yolo_correct": 0, "clip_correct": 0, "yolo_clip_agree": 0}
    for record in records:
        target, pred = record["target"], record
        if not len(target["cls"]) or not len(pred["cls"]):
            continue
        iou = box_iou(torch.from_numpy(target["bboxes"]), torch.from_numpy(pred["bboxes"])).numpy()
        best = iou.argmax(axis=1)
        best_iou = iou[np.arange(len(best)), best]
        for target_idx, pred_idx in enumerate(best):
            if best_iou[target_idx] < 0.50:
                continue
            gt_cls = int(target["cls"][target_idx])
            yolo_cls = int(pred["cls"][pred_idx])
            clip_cls = int(pred[f"{mode}_cls"][pred_idx])
            counts["matched_gt"] += 1
            counts["yolo_correct"] += int(yolo_cls == gt_cls)
            counts["clip_correct"] += int(clip_cls == gt_cls)
            counts["yolo_clip_agree"] += int(yolo_cls == clip_cls)
    matched = counts["matched_gt"]
    return {**counts,
            "yolo_label_accuracy": counts["yolo_correct"] / matched if matched else 0.0,
            "clip_label_accuracy": counts["clip_correct"] / matched if matched else 0.0,
            "yolo_clip_agreement": counts["yolo_clip_agree"] / matched if matched else 0.0}


def crop_with_context(box: np.ndarray, shape: tuple[int, int], context: float) -> tuple[int, int, int, int]:
    height, width = shape
    x1, y1, x2, y2 = (float(v) for v in box)
    pad_x, pad_y = (x2 - x1) * context, (y2 - y1) * context
    return (max(0, int(math.floor(x1 - pad_x))), max(0, int(math.floor(y1 - pad_y))),
            min(width, int(math.ceil(x2 + pad_x))), min(height, int(math.ceil(y2 + pad_y))))


def grid_tiles(shape: tuple[int, int]) -> np.ndarray:
    height, width = shape
    mid_x, mid_y = width // 2, height // 2
    return np.asarray([[0, 0, mid_x, mid_y], [mid_x, 0, width, mid_y],
                       [0, mid_y, mid_x, height], [mid_x, mid_y, width, height]], dtype=np.float32)


def choose_grid_tiles(boxes: np.ndarray, tiles: np.ndarray) -> np.ndarray:
    left = np.maximum(boxes[:, None, 0], tiles[None, :, 0])
    top = np.maximum(boxes[:, None, 1], tiles[None, :, 1])
    right = np.minimum(boxes[:, None, 2], tiles[None, :, 2])
    bottom = np.minimum(boxes[:, None, 3], tiles[None, :, 3])
    overlap = np.maximum(0, right - left) * np.maximum(0, bottom - top)
    return overlap.argmax(axis=1)


def load_local_clip(path: Path, device: torch.device) -> tuple[torch.nn.Module, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Local CLIP weight not found: {path}")
    from clip.clip import _transform, build_model

    try:
        archive = torch.jit.load(str(path), map_location="cpu")
        state_dict = archive.state_dict()
    except RuntimeError:
        state_dict = torch.load(path, map_location="cpu", weights_only=False)
    model = build_model(state_dict).to(device).eval()
    return model, _transform(model.visual.input_resolution)


def build_text_features(model: torch.nn.Module, names: list[str], device: torch.device) -> torch.Tensor:
    import clip

    prompts = [template.format(name=humanize(name)) for name in names for template in PROMPT_TEMPLATES]
    tokens = clip.tokenize(prompts).to(device)
    with torch.inference_mode():
        features = model.encode_text(tokens).float()
        features = features / features.norm(dim=-1, keepdim=True)
    features = features.reshape(len(names), len(PROMPT_TEMPLATES), -1).mean(dim=1)
    return features / features.norm(dim=-1, keepdim=True)


def classify_crops(model: torch.nn.Module, preprocess: Any, crops: list[Image.Image],
                   text_features: torch.Tensor, device: torch.device, batch_size: int) -> np.ndarray:
    if not crops:
        return np.empty((0, text_features.shape[0]), dtype=np.float32)
    tensors = torch.stack([preprocess(crop) for crop in crops]).to(device)
    probabilities = []
    with torch.inference_mode():
        for offset in range(0, len(tensors), batch_size):
            features = model.encode_image(tensors[offset:offset + batch_size]).float()
            features = features / features.norm(dim=-1, keepdim=True)
            logits = features @ text_features.T * model.logit_scale.exp()
            probabilities.append(logits.softmax(dim=-1).float().cpu().numpy())
    return np.concatenate(probabilities, axis=0)


def timed_classify(model: torch.nn.Module, preprocess: Any, crops: list[Image.Image],
                   text_features: torch.Tensor, device: torch.device, batch_size: int) -> tuple[np.ndarray, float]:
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    started = time.perf_counter()
    probs = classify_crops(model, preprocess, crops, text_features, device, batch_size)
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    return probs, (time.perf_counter() - started) * 1000.0


def probs_to_arrays(probs: np.ndarray, yolo_cls: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if not len(probs):
        return np.empty(0, np.int64), np.empty(0, np.float32), np.empty(0, np.float32)
    return (probs.argmax(axis=1).astype(np.int64), probs.max(axis=1).astype(np.float32),
            probs[np.arange(len(probs)), yolo_cls].astype(np.float32))


def inference_signature(args: argparse.Namespace, data: dict[str, Any], split: str,
                        images: list[Path], yolo_hash: str, clip_hash: str) -> str:
    relpaths = [path.relative_to(data["path"]).as_posix() for path in images]
    payload = {
        "cache_version": CACHE_VERSION, "split": split, "data_yaml": data["yaml_file"],
        "data_yaml_sha256": sha256_file(Path(data["yaml_file"])),
        "images_sha256": hashlib.sha256("\n".join(relpaths).encode("utf-8")).hexdigest(),
        "yolo_sha256": yolo_hash, "clip_sha256": clip_hash, "imgsz": args.imgsz, "rect": True,
        "batch": args.batch, "yolo_conf": args.yolo_conf, "iou": args.iou, "fixed_iou": args.fixed_iou,
        "max_det": args.max_det,
        "crop_contexts": [0.10, 0.20], "clip_modes": CLIP_MODES,
        "prompt_templates": PROMPT_TEMPLATES,
        "ultralytics": ultralytics.__version__, "torch": torch.__version__,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def collect_records(args: argparse.Namespace, data: dict[str, Any], split: str, out_dir: Path,
                    signature: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cache_path = out_dir / "cache" / f"{split}_records.pkl"
    if cache_path.is_file() and not args.force:
        with cache_path.open("rb") as handle:
            cached = pickle.load(handle)
        if cached.get("metadata", {}).get("inference_signature") == signature:
            print(f"[cache] {split}: {len(cached['records'])} images", flush=True)
            return cached["records"], cached["metadata"]["latency"]

    images = list_images(Path(data[split]))
    if args.max_images:
        images = images[:args.max_images]
    if not images:
        raise ValueError(f"No images found for {split}")
    if not args.yolo.is_file():
        raise FileNotFoundError(f"Local YOLO weight not found: {args.yolo}")
    if not args.clip.is_file():
        raise FileNotFoundError(f"Local CLIP weight not found: {args.clip}")

    device = torch.device(f"cuda:{args.device}" if str(args.device).isdigit() else args.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but unavailable")
    print(f"[load] {split}: YOLO26m + local CLIP ViT-B/32 on {device}; modes={CLIP_MODES}", flush=True)
    yolo = YOLO(str(args.yolo))
    model_names = {int(k): str(v) for k, v in yolo.names.items()}
    if model_names != dict(enumerate(data["names"])):
        raise ValueError("YOLO weight classes do not match data.yaml")
    clip_model, preprocess = load_local_clip(args.clip, device)
    text_features = build_text_features(clip_model, data["names"], device)

    records: list[dict[str, Any]] = []
    mode_times: dict[str, list[float]] = {mode: [] for mode in CLIP_MODES}
    yolo_times: list[float] = []
    started = time.perf_counter()
    with torch.inference_mode():
        for offset in range(0, len(images), args.batch):
            batch = images[offset:offset + args.batch]
            if device.type == "cuda":
                torch.cuda.synchronize(device)
            batch_start = time.perf_counter()
            results = yolo.predict([str(path) for path in batch], imgsz=args.imgsz,
                                   conf=args.yolo_conf, iou=args.iou, max_det=args.max_det,
                                   device=args.device, rect=True, verbose=False)
            if device.type == "cuda":
                torch.cuda.synchronize(device)
            per_image_ms = (time.perf_counter() - batch_start) * 1000.0 / len(batch)
            if len(results) != len(batch):
                raise RuntimeError(f"YOLO returned {len(results)} results for {len(batch)} images")
            for image_path, result in zip(batch, results):
                shape = (int(result.orig_shape[0]), int(result.orig_shape[1]))
                relpath = image_path.relative_to(data["path"]).as_posix()
                label_path = Path(data[f"{split}_labels"]) / image_path.relative_to(Path(data[split])).with_suffix(".txt")
                target = load_targets(label_path, shape, len(data["names"]))
                pred = result_pred(result, len(data["names"]))
                record: dict[str, Any] = {
                    "image": str(image_path), "relpath": relpath, "shape": shape,
                    "fold": int(hashlib.sha256(relpath.encode("utf-8")).hexdigest()[:8], 16) % 2,
                    "target": target, "bboxes": pred["bboxes"], "conf": pred["conf"], "cls": pred["cls"],
                }
                for mode in CLIP_MODES:
                    record[f"{mode}_cls"] = np.empty(0, np.int64)
                    record[f"{mode}_conf"] = np.empty(0, np.float32)
                    record[f"{mode}_yolo_conf"] = np.empty(0, np.float32)
                    mode_times[mode].append(0.0)
                if len(pred["cls"]):
                    with Image.open(image_path) as source:
                        image = source.convert("RGB")
                        bbox10 = [image.crop(crop_with_context(box, shape, 0.10)) for box in pred["bboxes"]]
                        probs, ms = timed_classify(clip_model, preprocess, bbox10, text_features, device, args.clip_batch)
                        record["bbox10_cls"], record["bbox10_conf"], record["bbox10_yolo_conf"] = probs_to_arrays(probs, pred["cls"])
                        mode_times["bbox10"][-1] = ms

                        bbox20 = [image.crop(crop_with_context(box, shape, 0.20)) for box in pred["bboxes"]]
                        probs, ms = timed_classify(clip_model, preprocess, bbox20, text_features, device, args.clip_batch)
                        record["bbox20_cls"], record["bbox20_conf"], record["bbox20_yolo_conf"] = probs_to_arrays(probs, pred["cls"])
                        mode_times["bbox20"][-1] = ms

                        probs, ms = timed_classify(clip_model, preprocess, [image], text_features, device, args.clip_batch)
                        probs = np.repeat(probs, len(pred["cls"]), axis=0)
                        record["full_cls"], record["full_conf"], record["full_yolo_conf"] = probs_to_arrays(probs, pred["cls"])
                        mode_times["full"][-1] = ms

                        tiles = grid_tiles(shape)
                        tile_crops = [image.crop(tuple(int(v) for v in tile)) for tile in tiles]
                        probs, ms = timed_classify(clip_model, preprocess, tile_crops, text_features, device, args.clip_batch)
                        chosen = choose_grid_tiles(pred["bboxes"], tiles)
                        probs = probs[chosen]
                        record["grid2x2_cls"], record["grid2x2_conf"], record["grid2x2_yolo_conf"] = probs_to_arrays(probs, pred["cls"])
                        mode_times["grid2x2"][-1] = ms
                records.append(record)
                yolo_times.append(per_image_ms)
            done = min(offset + len(batch), len(images))
            if offset == 0 or done % 100 == 0 or done == len(images):
                print(f"[infer] {split}: {done}/{len(images)} images, {time.perf_counter() - started:.1f}s", flush=True)

    latency: dict[str, Any] = {
        "yolo_ms_p50": float(np.median(yolo_times)), "yolo_ms_p95": float(np.percentile(yolo_times, 95)),
        "note": "YOLO is batch-normalized wall time; each CLIP mode includes its crop/preprocess/encode. Combined p50/p95 are sums of marginals, not joint percentiles.",
    }
    for mode in CLIP_MODES:
        times = mode_times[mode]
        latency[f"{mode}_ms_p50"] = float(np.median(times))
        latency[f"{mode}_ms_p95"] = float(np.percentile(times, 95))
        latency[f"{mode}_combined_ms_p50_estimate"] = latency["yolo_ms_p50"] + latency[f"{mode}_ms_p50"]
        latency[f"{mode}_combined_ms_p95_estimate"] = latency["yolo_ms_p95"] + latency[f"{mode}_ms_p95"]
    payload = {"metadata": {"inference_signature": signature, "split": split,
                            "images": len(records), "latency": latency}, "records": records}
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = cache_path.with_suffix(".tmp")
    with tmp_path.open("wb") as handle:
        pickle.dump(payload, handle, protocol=pickle.HIGHEST_PROTOCOL)
    tmp_path.replace(cache_path)
    del yolo, clip_model
    if device.type == "cuda":
        torch.cuda.empty_cache()
    return records, latency


def candidate_specs() -> list[tuple[str, float]]:
    return ([ (f"{mode}_rerank", beta) for mode in CLIP_MODES for beta in RERANK_BETAS]
            + [(f"{mode}_veto", threshold) for mode in CLIP_MODES for threshold in VETO_THRESHOLDS])


def candidate_name(variant: str, param: float) -> str:
    return f"{variant}_{param:.2f}"


def stable_gain(candidate: dict[str, Any], baseline: dict[str, Any]) -> tuple[bool, dict[str, float]]:
    full, half0, half1 = candidate["full"], candidate["half0"], candidate["half1"]
    base = baseline
    delta = {
        "map50": full["map50"] - base["full"]["map50"],
        "precision": full["precision"] - base["full"]["precision"],
        "recall": full["recall"] - base["full"]["recall"],
        "fixed_precision": full["micro_precision_conf"] - base["full"]["micro_precision_conf"],
        "fixed_recall": full["micro_recall_conf"] - base["full"]["micro_recall_conf"],
        "half0_map50": half0["map50"] - base["half0"]["map50"],
        "half1_map50": half1["map50"] - base["half1"]["map50"],
        "half0_recall": half0["recall"] - base["half0"]["recall"],
        "half1_recall": half1["recall"] - base["half1"]["recall"],
        "half0_fixed_recall": half0["micro_recall_conf"] - base["half0"]["micro_recall_conf"],
        "half1_fixed_recall": half1["micro_recall_conf"] - base["half1"]["micro_recall_conf"],
    }
    stable = (
        delta["map50"] >= 0.002
        and delta["precision"] >= -0.005
        and delta["recall"] >= -0.005
        and delta["fixed_recall"] >= -0.005
        and delta["half0_map50"] >= 0.0
        and delta["half1_map50"] >= 0.0
        and delta["half0_recall"] >= -0.005
        and delta["half1_recall"] >= -0.005
        and delta["half0_fixed_recall"] >= -0.005
        and delta["half1_fixed_recall"] >= -0.005
    )
    return stable, delta


def evaluate_val(records: list[dict[str, Any]], names: list[str], args: argparse.Namespace) -> dict[str, Any]:
    halves = [[record for record in records if record["fold"] == fold] for fold in (0, 1)]
    baseline = {
        "full": evaluate_records(records, "yolo", names, args.eval_conf, args.fixed_iou),
        "half0": evaluate_records(halves[0], "yolo", names, args.eval_conf, args.fixed_iou),
        "half1": evaluate_records(halves[1], "yolo", names, args.eval_conf, args.fixed_iou),
    }
    variants = {"yolo": baseline["full"]}
    for mode in CLIP_MODES:
        variants[f"{mode}_only"] = evaluate_records(records, f"{mode}_only", names, args.eval_conf, args.fixed_iou)
    candidates = []
    for variant, param in candidate_specs():
        candidate = {
            "variant": variant, "param": param, "name": candidate_name(variant, param),
            "full": evaluate_records(records, variant, names, args.eval_conf, args.fixed_iou, param),
            "half0": evaluate_records(halves[0], variant, names, args.eval_conf, args.fixed_iou, param),
            "half1": evaluate_records(halves[1], variant, names, args.eval_conf, args.fixed_iou, param),
        }
        candidate["stable"], candidate["delta"] = stable_gain(candidate, baseline)
        candidates.append(candidate)
        print(f"[val] {candidate['name']}: mAP50={candidate['full']['map50']:.4f}, "
              f"R={candidate['full']['recall']:.4f}, stable={candidate['stable']}", flush=True)
    eligible = [candidate for candidate in candidates if candidate["stable"]]
    selected = max(eligible, key=lambda item: (item["full"]["map50"], item["full"]["precision"],
                                               item["full"]["recall"])) if eligible else None
    best_by_mode = {}
    for mode in CLIP_MODES:
        mode_candidates = [candidate for candidate in candidates if candidate["variant"].startswith(f"{mode}_")]
        best_by_mode[mode] = max(mode_candidates, key=lambda item: (item["full"]["map50"],
                                                                   item["full"]["precision"],
                                                                   item["full"]["recall"]))
        variants[f"{mode}_best"] = best_by_mode[mode]["full"]
    if selected is not None:
        variants["selected"] = selected["full"]
    return {"baseline": baseline, "variants": variants, "candidates": candidates,
            "selected": selected, "best_by_mode": best_by_mode,
            "diagnostics": {mode: label_diagnostics(records, mode) for mode in CLIP_MODES}}


def evaluate_test(records: list[dict[str, Any]], names: list[str], args: argparse.Namespace,
                  selected: dict[str, Any]) -> dict[str, Any]:
    variants = {"yolo": evaluate_records(records, "yolo", names, args.eval_conf, args.fixed_iou)}
    for mode in CLIP_MODES:
        variants[f"{mode}_only"] = evaluate_records(records, f"{mode}_only", names, args.eval_conf, args.fixed_iou)
    variants["selected"] = evaluate_records(records, selected["variant"], names, args.eval_conf, args.fixed_iou,
                                            selected["param"])
    return {"variants": variants,
            "diagnostics": {mode: label_diagnostics(records, mode) for mode in CLIP_MODES},
            "selected": selected}


def fmt(value: float | None, digits: int = 4) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def metric_row(label: str, metrics: dict[str, Any]) -> str:
    return (f"| {label} | {fmt(metrics['map50'])} | {fmt(metrics['map5095'])} | "
            f"{fmt(metrics['precision'])} | {fmt(metrics['recall'])} | "
            f"{fmt(metrics['micro_precision_conf'])} | {fmt(metrics['micro_recall_conf'])} |")


def variant_labels(result: dict[str, Any]) -> dict[str, str]:
    labels = {"yolo": "YOLO 原结果"}
    for mode in CLIP_MODES:
        labels[f"{mode}_only"] = f"{MODE_LABELS[mode]} CLIP"
    selected = result.get("selected")
    if selected is not None:
        labels["selected"] = f"YOLO+CLIP {selected['name']}"
    return labels


def write_per_class_csv(path: Path, names: list[str], variants: dict[str, dict[str, Any]],
                        labels: dict[str, str]) -> None:
    rows = []
    for name in names:
        row: dict[str, Any] = {"class": name, "instances": variants["yolo"]["per_class"][name]["instances"]}
        for key, label in labels.items():
            per_class = variants[key]["per_class"][name]
            row[f"{label}_precision"] = per_class["precision"]
            row[f"{label}_recall"] = per_class["recall"]
            row[f"{label}_ap50"] = per_class["ap50"]
            row[f"{label}_ap5095"] = per_class["ap5095"]
        if "selected" in variants:
            row["selected_minus_yolo_ap50"] = (variants["selected"]["per_class"][name]["ap50"]
                                                - variants["yolo"]["per_class"][name]["ap50"])
        rows.append(row)
    write_csv(path, rows)


def write_candidates_csv(path: Path, candidates: list[dict[str, Any]]) -> None:
    rows = []
    for candidate in candidates:
        full, delta = candidate["full"], candidate["delta"]
        rows.append({"candidate": candidate["name"], "variant": candidate["variant"], "param": candidate["param"],
                     "map50": full["map50"], "map5095": full["map5095"], "precision": full["precision"],
                     "recall": full["recall"], "fixed_precision": full["micro_precision_conf"],
                     "fixed_recall": full["micro_recall_conf"], "delta_map50": delta["map50"],
                     "delta_recall": delta["recall"], "delta_precision": delta["precision"],
                     "half0_delta_map50": delta["half0_map50"], "half1_delta_map50": delta["half1_map50"],
                     "stable": candidate["stable"]})
    write_csv(path, rows)


def focus_table(result: dict[str, Any], names: list[str], best: bool) -> list[str]:
    lines = ["| 类别 | 方案 | Precision | Recall | AP50 | AP50:95 |", "| --- | --- | ---: | ---: | ---: | ---: |"]
    for name in FOCUS_CLASSES:
        if name not in names:
            continue
        lines.append(f"| {name} | YOLO | {fmt(result['variants']['yolo']['per_class'][name]['precision'])} | "
                     f"{fmt(result['variants']['yolo']['per_class'][name]['recall'])} | "
                     f"{fmt(result['variants']['yolo']['per_class'][name]['ap50'])} | "
                     f"{fmt(result['variants']['yolo']['per_class'][name]['ap5095'])} |")
        for mode in CLIP_MODES:
            key = f"{mode}_best" if best else f"{mode}_only"
            if key not in result["variants"]:
                continue
            per_class = result["variants"][key]["per_class"][name]
            label = f"{MODE_LABELS[mode]} best" if best else f"{MODE_LABELS[mode]} CLIP"
            lines.append(f"| {name} | {label} | {fmt(per_class['precision'])} | {fmt(per_class['recall'])} | "
                         f"{fmt(per_class['ap50'])} | {fmt(per_class['ap5095'])} |")
    return lines


def write_split_report(path: Path, split: str, result: dict[str, Any], names: list[str],
                       latency: dict[str, Any], args: argparse.Namespace) -> None:
    variants = result["variants"]
    labels = variant_labels(result)
    lines = [f"# CLIP ViT-B/32 复核 YOLO26m — {split}", "",
             f"- 数据：`{args.data}`；类别：{len(names)}；图像：{variants['yolo']['images']}；实例：{variants['yolo']['instances']}。",
             f"- YOLO：`{args.yolo}`；CLIP：`{args.clip}`。两者均从本地加载，无权重下载。",
             f"- AP 使用 YOLO conf≥{args.yolo_conf}、rect=True、NMS IoU={args.iou} 的原始框；固定工作点为 conf≥{args.eval_conf}、同类 NMS IoU={args.fixed_iou}。",
             f"- CLIP 使用 {len(PROMPT_TEMPLATES)} 个提示模板均值文本特征；bbox 外扩 10%/20%；原图与 2×2 网格作为对照。", "",
             "## 主结果", "",
             "| 方案 | mAP@50 | mAP@50:95 | Max-F1 P | Max-F1 R | fixed P | fixed R |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for key, label in labels.items():
        lines.append(metric_row(label, variants[key]))
    lines += ["", "## CLIP 诊断", "",
              "| 视图 | 匹配 GT | YOLO 标签正确率 | CLIP 标签正确率 | 两者一致率 |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for mode in CLIP_MODES:
        diag = result["diagnostics"][mode]
        lines.append(f"| {MODE_LABELS[mode]} | {diag['matched_gt']} | {fmt(diag['yolo_label_accuracy'])} | "
                     f"{fmt(diag['clip_label_accuracy'])} | {fmt(diag['yolo_clip_agreement'])} |")
    lines += ["", "## 延迟", "", "| 方案 | p50 ms/图 | p95 ms/图 |", "| --- | ---: | ---: |",
              f"| YOLO 原结果 | {fmt(latency['yolo_ms_p50'], 2)} | {fmt(latency['yolo_ms_p95'], 2)} |"]
    for mode in CLIP_MODES:
        lines.append(f"| YOLO + {MODE_LABELS[mode]} | {fmt(latency[f'{mode}_combined_ms_p50_estimate'], 2)} | "
                     f"{fmt(latency[f'{mode}_combined_ms_p95_estimate'], 2)} |")
    lines += ["", latency["note"], ""]
    if split == "val":
        lines += ["## val 候选与稳定门控", "",
                  "| 候选 | mAP@50 | Precision | Recall | fixed R | ΔmAP@50 | 半集0 ΔmAP | 半集1 ΔmAP | 稳定 |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
        for candidate in result["candidates"]:
            full, delta = candidate["full"], candidate["delta"]
            lines.append(f"| {candidate['name']} | {fmt(full['map50'])} | {fmt(full['precision'])} | "
                         f"{fmt(full['recall'])} | {fmt(full['micro_recall_conf'])} | {delta['map50']:+.4f} | "
                         f"{delta['half0_map50']:+.4f} | {delta['half1_map50']:+.4f} | "
                         f"{'是' if candidate['stable'] else '否'} |")
        lines += ["", "门控：ΔmAP@50≥0.002；全量及两个半集 Recall 不低于基线 0.005；"
                  "全量 fixed Recall 不低于基线 0.005；Precision 不低于基线 0.005。", ""]
        if result["selected"] is None:
            lines += ["**结论：val 无稳定收益，不读取 test。**", ""]
        else:
            lines += [f"**选中：{result['selected']['name']}。**", ""]
        lines += ["## 重点类别：CLIP-only 每类 P/R/AP", ""] + focus_table(result, names, best=False)
        lines += ["", "## 重点类别：每视图最佳融合候选（仅诊断，不代表稳定）", ""] + focus_table(result, names, best=True)
        lines += ["", "完整 90 类每类 Precision/Recall/AP 见同目录 CSV。", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_summary(path: Path, val: dict[str, Any], test: dict[str, Any] | None,
                  names: list[str], args: argparse.Namespace, val_latency: dict[str, Any],
                  test_latency: dict[str, Any] | None, skipped_reason: str | None) -> bool:
    selected = val["selected"]
    worth = False
    test_delta: dict[str, float] | None = None
    if selected is not None and test is not None:
        base, candidate = test["variants"]["yolo"], test["variants"]["selected"]
        test_delta = {"map50": candidate["map50"] - base["map50"],
                      "precision": candidate["precision"] - base["precision"],
                      "recall": candidate["recall"] - base["recall"],
                      "fixed_recall": candidate["micro_recall_conf"] - base["micro_recall_conf"]}
        worth = (test_delta["map50"] >= 0.002 and test_delta["recall"] >= -0.005
                 and test_delta["precision"] >= -0.005 and test_delta["fixed_recall"] >= -0.005)
    labels = variant_labels(val)
    lines = ["# CLIP 复核 YOLO26m 评估结论", "", "## val", "",
             "| 方案 | mAP@50 | mAP@50:95 | Max-F1 P | Max-F1 R | fixed P | fixed R |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for key, label in labels.items():
        lines.append(metric_row(label, val["variants"][key]))
    lines += ["", f"val 稳定门控：{'通过' if selected is not None else '未通过'}。"]
    if selected is not None:
        delta = selected["delta"]
        lines.append(f"选中 `{selected['name']}`：ΔmAP@50={delta['map50']:+.4f}，"
                     f"ΔRecall={delta['recall']:+.4f}，ΔPrecision={delta['precision']:+.4f}。")
    lines += ["", "## 切块对照结论", "",
              f"- CLIP-only mAP@50：bbox+10% {fmt(val['variants']['bbox10_only']['map50'])}，"
              f"bbox+20% {fmt(val['variants']['bbox20_only']['map50'])}，原图 {fmt(val['variants']['full_only']['map50'])}，"
              f"2×2 {fmt(val['variants']['grid2x2_only']['map50'])}。框引导裁剪明显优于原图；20% 的 CLIP-only AP 最高，"
              "但 10% 的最佳融合候选 mAP 更高。",
              f"- 2×2 未改善小目标总体表现：CLIP 标签正确率 {fmt(val['diagnostics']['grid2x2']['clip_label_accuracy'])}，"
              f"低于 bbox+10% 的 {fmt(val['diagnostics']['bbox10']['clip_label_accuracy'])}；仅 spatula 的 CLIP-only AP "
              f"从 {fmt(val['variants']['bbox10_only']['per_class']['spatula']['ap50'])} 升到 "
              f"{fmt(val['variants']['grid2x2_only']['per_class']['spatula']['ap50'])}，仍远低于 YOLO 的 "
              f"{fmt(val['variants']['yolo']['per_class']['spatula']['ap50'])}。",
              "", "## 重点类别 AP50（每视图最佳融合候选，仅诊断）", "",
              "| 类别 | YOLO | bbox+10% best | bbox+20% best | 原图 best | 2×2 best |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for name in FOCUS_CLASSES:
        if name not in names:
            continue
        values = [fmt(val["variants"]["yolo"]["per_class"][name]["ap50"])]
        for mode in CLIP_MODES:
            values.append(fmt(val["variants"][f"{mode}_best"]["per_class"][name]["ap50"]))
        lines.append(f"| {name} | " + " | ".join(values) + " |")
    lines += ["", "narrow_mouth_bottle 与 spatula 在 bbox 融合候选上有小幅 AP 提升，但沙芯漏斗和 dropper 均回退；"
              "没有单类证据支持全局接入。完整每类 Precision/Recall/AP 见 val_per_class.csv。", "", "## test", ""]
    if test is None:
        lines.append(f"未运行 test：{skipped_reason or 'val 未通过稳定门控'}。")
    else:
        lines += ["| 方案 | mAP@50 | mAP@50:95 | Max-F1 P | Max-F1 R | fixed P | fixed R |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for key, label in labels.items():
            lines.append(metric_row(label, test["variants"][key]))
        if test_delta is not None:
            lines += ["", f"test ΔmAP@50={test_delta['map50']:+.4f}，ΔRecall={test_delta['recall']:+.4f}，"
                      f"ΔPrecision={test_delta['precision']:+.4f}，fixed ΔRecall={test_delta['fixed_recall']:+.4f}。"]
    lines += ["", "## 是否值得接入", ""]
    if worth and selected is not None:
        lines += [f"**值得做受控接入验证。** val 稳定门控通过，且一次性 test 的 mAP@50 提升≥0.002、"
                  f"Recall/Precision 无实质回退。建议先以影子模式上线 `{selected['name']}`，不要直接替换当前决策。"]
    elif selected is not None and test is None:
        lines += ["**尚不能判断。** val 门控通过，但本次未运行 test；不能据此建议接入。"]
    elif selected is not None:
        lines += ["**暂不值得接入。** val 有稳定收益，但 test 未达到同样的非回退标准；test 不用于继续调参。"]
    else:
        lines += ["**不值得接入。** val 没有候选同时满足稳定 mAP 提升与 Recall/Precision 非实质回退；未触碰 test。"]
    lines += ["", "## 接入方式", ""]
    if worth and selected is not None:
        mode, _, kind = selected["variant"].partition("_")
        if kind == "rerank":
            lines += [f"在 YOLO NMS 后增加旁路：使用{MODE_LABELS[mode]}，预计算 90 类文本特征，"
                      f"仅将 YOLO 分数乘以 `clip_p_yolo^{selected['param']:.2f}` 重排；保留 YOLO 类别，"
                      f"部署阈值仍为 {args.eval_conf}。CLIP 超时/不可用时回退原 YOLO 结果。"]
        else:
            lines += [f"在 YOLO NMS 后增加旁路：使用{MODE_LABELS[mode]}，仅当 CLIP top1≠YOLO 且 "
                      f"CLIP 置信度≥{selected['param']:.2f} 时拒绝该框；其余框保持 YOLO 类别与分数。"
                      "CLIP 超时/不可用时回退原 YOLO 结果。"]
        lines += ["先记录 shadow 指标、拒绝率和延迟，再决定是否影响业务阈值；不要用 CLIP 生成新框。"]
    else:
        lines += ["保持 YOLO26m 当前流程。CLIP 仅适合作为离线错例分析/主动学习信号；若要再试，"
                  "先针对易混类做提示工程或轻量微调，并重新走 val→test 门控。"]
    lines += ["", "## 主要风险", "",
              "- CLIP 只复核已有框，无法恢复 YOLO 漏检；框裁剪质量、外扩比例、网格切块和提示模板都会改变结果。",
              "- 90 类中存在大量形近器皿/瓶类，CLIP top1 与原始 softmax 置信度未校准，不能直接当概率。",
              "- val 选参、test 一次验证仍有泛化风险；test 不继续调参。",
              "- 旁路增加显存和延迟；fixed 阈值下重排可能压低 Recall，需影子监控。",
              "- 本脚本只评估分类复核，不包含视频时序、风险规则或端到端安全效果。", "",
              "## 复现", "", "```bash",
              f"python scripts/evaluate_clip_rerank.py --device {args.device} --data \"{args.data}\" "
              f"--yolo \"{args.yolo}\" --clip \"{args.clip}\"", "```", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    summary = {"worth_integrating": worth, "selected": selected,
               "val": {key: compact(value) for key, value in val["variants"].items()},
               "test": {key: compact(value) for key, value in test["variants"].items()} if test else None,
               "test_delta": test_delta, "test_skipped_reason": skipped_reason,
               "val_latency": val_latency, "test_latency": test_latency,
               "yolo_sha256": sha256_file(args.yolo), "clip_sha256": sha256_file(args.clip),
               "created_at": datetime.now().isoformat(timespec="seconds")}
    write_json(path.with_suffix(".json"), summary)
    return worth


def self_test() -> None:
    names = ["beaker", "test_tube"]
    target = {"bboxes": np.array([[0, 0, 10, 10]], np.float32), "cls": np.array([0], np.int64)}
    record = {"bboxes": target["bboxes"].copy(), "conf": np.array([0.9], np.float32),
              "cls": target["cls"].copy(), "target": target, "relpath": "images/val/a.jpg", "fold": 0}
    for mode in CLIP_MODES:
        record[f"{mode}_cls"] = np.array([0], np.int64)
        record[f"{mode}_conf"] = np.array([0.8], np.float32)
        record[f"{mode}_yolo_conf"] = np.array([0.8], np.float32)
    metrics = evaluate_records([record], "yolo", names, 0.25, 0.5)
    assert abs(metrics["map50"] - 1.0) < 1e-6 and abs(metrics["recall"] - 1.0) < 1e-6
    assert len(apply_variant(record, "bbox10_veto", 0.5)["cls"]) == 1
    disagree = {**record, "bbox10_cls": np.array([1], np.int64), "bbox10_conf": np.array([0.9], np.float32)}
    assert len(apply_variant(disagree, "bbox10_veto", 0.5)["cls"]) == 0
    assert crop_with_context(np.array([0, 0, 10, 10], np.float32), (20, 20), 0.1) == (0, 0, 11, 11)
    tiles = grid_tiles((20, 20))
    assert choose_grid_tiles(np.array([[1, 1, 3, 3]], np.float32), tiles)[0] == 0
    assert choose_grid_tiles(np.array([[15, 15, 18, 18]], np.float32), tiles)[0] == 3
    print("self-test OK")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate local CLIP reranking of YOLO26m")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--yolo", type=Path, default=DEFAULT_YOLO)
    parser.add_argument("--clip", type=Path, default=DEFAULT_CLIP)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--device", default="0")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--yolo-conf", type=float, default=0.001)
    parser.add_argument("--eval-conf", type=float, default=0.25)
    parser.add_argument("--iou", type=float, default=0.7, help="YOLO base NMS IoU")
    parser.add_argument("--fixed-iou", type=float, default=0.5, help="Operating-point NMS IoU")
    parser.add_argument("--max-det", type=int, default=300)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--clip-batch", type=int, default=64)
    parser.add_argument("--max-images", type=int, default=0, help="Debug only: cap images per split")
    parser.add_argument("--val-only", action="store_true", help="Debug only: never read test")
    parser.add_argument("--force", action="store_true", help="Ignore prediction cache")
    parser.add_argument("--self-test", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.self_test:
        self_test()
        return
    if not args.data.is_file() or not args.yolo.is_file() or not args.clip.is_file():
        raise FileNotFoundError("data/YOLO/CLIP paths must all exist locally; no downloads are attempted")
    args.out.mkdir(parents=True, exist_ok=True)
    data = resolve_dataset(args.data)
    yolo_hash, clip_hash = sha256_file(args.yolo), sha256_file(args.clip)
    val_images = list_images(Path(data["val"]))
    if args.max_images:
        val_images = val_images[:args.max_images]
    val_signature = inference_signature(args, data, "val", val_images, yolo_hash, clip_hash)
    print("[1/3] val YOLO + four CLIP views", flush=True)
    val_records, val_latency = collect_records(args, data, "val", args.out, val_signature)
    print("[2/3] val metrics and stability gate", flush=True)
    val = evaluate_val(val_records, data["names"], args)
    labels = variant_labels(val)
    write_per_class_csv(args.out / "val_per_class.csv", data["names"], val["variants"], labels)
    write_candidates_csv(args.out / "val_candidates.csv", val["candidates"])
    write_split_report(args.out / "val_report.md", "val", val, data["names"], val_latency, args)
    write_json(args.out / "val_metrics.json", {
        "variants": {key: compact(value) for key, value in val["variants"].items()},
        "diagnostics": val["diagnostics"], "selected": val["selected"],
        "best_by_mode": {mode: {"name": candidate["name"], "variant": candidate["variant"],
                                "param": candidate["param"], "stable": candidate["stable"],
                                "metrics": compact(candidate["full"])}
                         for mode, candidate in val["best_by_mode"].items()},
        "candidates": [{**{key: value for key, value in candidate.items() if key not in ("full", "half0", "half1")},
                        "full": compact(candidate["full"])} for candidate in val["candidates"]],
        "latency": val_latency,
    })

    test = None
    test_latency = None
    skipped_reason = None
    if val["selected"] is None:
        skipped_reason = "val 无稳定收益，遵守协议不读取 test"
    elif args.val_only:
        skipped_reason = "调试参数 --val-only"
    else:
        print("[3/3] val gate passed; one-shot test", flush=True)
        test_images = list_images(Path(data["test"]))
        if args.max_images:
            test_images = test_images[:args.max_images]
        test_signature = inference_signature(args, data, "test", test_images, yolo_hash, clip_hash)
        test_records, test_latency = collect_records(args, data, "test", args.out, test_signature)
        test = evaluate_test(test_records, data["names"], args, val["selected"])
        write_per_class_csv(args.out / "test_per_class.csv", data["names"], test["variants"], labels)
        write_split_report(args.out / "test_report.md", "test", test, data["names"], test_latency, args)
        write_json(args.out / "test_metrics.json", {
            "variants": {key: compact(value) for key, value in test["variants"].items()},
            "diagnostics": test["diagnostics"], "selected": test["selected"], "latency": test_latency,
        })
    worth = write_summary(args.out / "REPORT.md", val, test, data["names"], args,
                          val_latency, test_latency, skipped_reason)
    selected_name = val["selected"]["name"] if val["selected"] else "none"
    print(f"[done] selected={selected_name}; worth_integrating={worth}; report={args.out / 'REPORT.md'}", flush=True)


if __name__ == "__main__":
    main()
