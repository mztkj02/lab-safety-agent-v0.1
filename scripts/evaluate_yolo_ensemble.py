#!/usr/bin/env python3
"""Evaluate YOLO26m, YOLO26n and class-aware WBF on a fixed YOLO dataset.

Protocol:
  * val selects a small, pre-declared WBF grid and must show a stable gain;
  * test is touched once, only after that gate passes, and never selects parameters;
  * the nano model is remapped by class name into the medium model's namespace.

Example:
  python scripts/evaluate_yolo_ensemble.py --device 0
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
from typing import Any

import numpy as np
import torch
import ultralytics
import yaml
from ultralytics.models.yolo.detect.val import DetectionValidator
from ultralytics.nn.autobackend import AutoBackend
from ultralytics.utils import ops
from ultralytics.utils.metrics import DetMetrics, _match_iou, box_iou

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v3_balanced\data.yaml")
DEFAULT_M = PROJECT / "models" / "lab_items_yolo.pt"
DEFAULT_N = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26n\weights\best.pt")
DEFAULT_OUT = PROJECT / "reports" / "yolo_ensemble"
IMAGE_SUFFIXES = {".bmp", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
WBF_M_WEIGHTS = (0.65,)
WBF_MATCH_IOUS = (0.55,)
FIXED_CONF = 0.25
FIXED_NMS_IOU = 0.50
IOU_THRESHOLDS = np.linspace(0.50, 0.95, 10)
CACHE_VERSION = 1


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def normalized_device(device: str) -> torch.device:
    return torch.device(f"cuda:{device}" if str(device).isdigit() else device)


def resolve_dataset(data_yaml: Path) -> dict[str, Any]:
    raw = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    root = Path(raw.get("path") or data_yaml.parent)
    if not root.is_absolute():
        candidate = (data_yaml.parent / root).resolve()
        # This dataset repeats its own folder name in `path`; prefer the YAML directory in that case.
        root = candidate if candidate.is_dir() else data_yaml.parent.resolve()
    names = raw["names"]
    if isinstance(names, list):
        names = dict(enumerate(names))
    else:
        names = {int(k): str(v) for k, v in names.items()}
    data: dict[str, Any] = {
        "path": root,
        "names": names,
        "nc": len(names),
        "channels": 3,
        "yaml_file": str(data_yaml),
    }
    for split in ("train", "val", "test"):
        value = raw.get(split)
        if value:
            path = Path(value)
            if not path.is_absolute():
                path = root / path
            data[split] = str(path.resolve())
            if not path.is_dir():
                raise FileNotFoundError(f"{split} images not found: {path}")
    return data


def names_list(names: dict[int, str]) -> list[str]:
    return [names[i] for i in range(len(names))]


def remap_nano(nano_names: dict[int, str], unified_names: list[str]) -> dict[int, int]:
    mapping: dict[int, int] = {}
    for nano_idx, name in nano_names.items():
        if name not in unified_names:
            raise ValueError(f"Nano class {name!r} is absent from the unified dataset")
        mapping[int(nano_idx)] = unified_names.index(name)
    return mapping


def empty_pred() -> dict[str, np.ndarray]:
    return {
        "bboxes": np.empty((0, 4), dtype=np.float32),
        "conf": np.empty((0,), dtype=np.float32),
        "cls": np.empty((0,), dtype=np.int64),
    }


def pred_to_numpy(pred: dict[str, torch.Tensor]) -> dict[str, np.ndarray]:
    return {
        "bboxes": pred["bboxes"].detach().float().cpu().numpy(),
        "conf": pred["conf"].detach().float().cpu().numpy(),
        "cls": pred["cls"].detach().long().cpu().numpy(),
    }


def sort_pred(pred: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    if len(pred["conf"]) == 0:
        return pred
    order = np.argsort(-pred["conf"], kind="stable")
    return {key: value[order] for key, value in pred.items()}


def bbox_iou_one(a: np.ndarray, b: np.ndarray) -> float:
    left = max(float(a[0]), float(b[0]))
    top = max(float(a[1]), float(b[1]))
    right = min(float(a[2]), float(b[2]))
    bottom = min(float(a[3]), float(b[3]))
    inter = max(0.0, right - left) * max(0.0, bottom - top)
    area_a = max(0.0, float(a[2] - a[0])) * max(0.0, float(a[3] - a[1]))
    area_b = max(0.0, float(b[2] - b[0])) * max(0.0, float(b[3] - b[1]))
    return inter / (area_a + area_b - inter) if area_a + area_b - inter > 0 else 0.0


def wbf(
    medium: dict[str, np.ndarray],
    nano: dict[str, np.ndarray],
    m_weight: float,
    match_iou: float,
    max_det: int = 300,
) -> dict[str, np.ndarray]:
    """Class-aware weighted box fusion; each model contributes at most one box per cluster."""
    if not len(medium["conf"]) and not len(nano["conf"]):
        return empty_pred()
    model_weights = (m_weight, 1.0 - m_weight)
    entries: list[tuple[float, int, int, np.ndarray, int]] = []
    for model_idx, pred in enumerate((medium, nano)):
        for box, conf, cls in zip(pred["bboxes"], pred["conf"], pred["cls"]):
            entries.append((float(conf), model_idx, int(cls), box, len(entries)))
    entries.sort(key=lambda row: (-row[0], row[1], row[4]))

    clusters: list[dict[str, Any]] = []
    for conf, model_idx, cls, box, _ in entries:
        chosen = None
        for cluster in clusters:
            if cluster["cls"] != cls or model_idx in cluster["models"]:
                continue
            if any(bbox_iou_one(box, item[3]) >= match_iou for item in cluster["items"]):
                chosen = cluster
                break
        if chosen is None:
            clusters.append({"cls": cls, "models": {model_idx}, "items": [(conf, model_idx, cls, box)]})
        else:
            chosen["models"].add(model_idx)
            chosen["items"].append((conf, model_idx, cls, box))

    boxes, confidences, classes = [], [], []
    for cluster in clusters:
        items = cluster["items"]
        if len(items) == 1:
            conf, _, _, box = items[0]
            fused_conf = conf
        else:
            weights = np.array([model_weights[item[1]] * item[0] for item in items], dtype=np.float64)
            box = np.average(np.stack([item[3] for item in items]), axis=0, weights=weights)
            fused_conf = float(weights.sum() / sum(model_weights[item[1]] for item in items))
        boxes.append(box)
        confidences.append(fused_conf)
        classes.append(cluster["cls"])
    if not boxes:
        return empty_pred()
    result = sort_pred({
        "bboxes": np.asarray(boxes, dtype=np.float32),
        "conf": np.asarray(confidences, dtype=np.float32),
        "cls": np.asarray(classes, dtype=np.int64),
    })
    return {key: value[:max_det] for key, value in result.items()}


def numpy_nms(pred: dict[str, np.ndarray], conf: float, iou_threshold: float) -> dict[str, np.ndarray]:
    keep = pred["conf"] >= conf
    pred = {key: value[keep] for key, value in pred.items()}
    if not len(pred["conf"]):
        return empty_pred()
    order = np.argsort(-pred["conf"], kind="stable")
    pred = {key: value[order] for key, value in pred.items()}
    selected: list[int] = []
    for idx in range(len(pred["conf"])):
        duplicate = False
        for kept in selected:
            if pred["cls"][idx] != pred["cls"][kept]:
                continue
            if bbox_iou_one(pred["bboxes"][idx], pred["bboxes"][kept]) >= iou_threshold:
                duplicate = True
                break
        if not duplicate:
            selected.append(idx)
    return {key: value[selected] for key, value in pred.items()}


def build_validator(
    data: dict[str, Any],
    split: str,
    save_dir: Path,
    args: argparse.Namespace,
    names: dict[int, str],
    batch: int,
) -> DetectionValidator:
    validator = DetectionValidator(
        save_dir=save_dir,
        args={
            "data": str(data["yaml_file"]),
            "split": split,
            "imgsz": args.imgsz,
            "batch": batch,
            "conf": args.conf,
            "iou": args.iou,
            "max_det": args.max_det,
            "device": args.device,
            "workers": args.workers,
            "plots": False,
            "verbose": False,
            "rect": True,
            "save_json": False,
            "augment": False,
        },
    )
    validator.data = data
    validator.device = normalized_device(args.device)
    validator.training = False
    validator.stride = 32
    validator.names = names
    validator.nc = len(names)
    validator.end2end = False
    validator.args.quantize = None
    validator.dataloader = validator.get_dataloader(data[split], batch)
    return validator


def inference_signature(args: argparse.Namespace, data: dict[str, Any], m_hash: str, n_hash: str) -> str:
    payload = {
        "cache_version": CACHE_VERSION,
        "data_yaml": data["yaml_file"],
        "data_yaml_sha256": sha256_file(Path(data["yaml_file"])),
        "m_sha256": m_hash,
        "n_sha256": n_hash,
        "imgsz": args.imgsz,
        "conf": args.conf,
        "iou": args.iou,
        "max_det": args.max_det,
        "device": args.device,
        "ultralytics": ultralytics.__version__,
        "torch": torch.__version__,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def predict_split(
    split: str,
    data: dict[str, Any],
    args: argparse.Namespace,
    out_dir: Path,
    signature: str,
    nano_to_unified: dict[int, int],
) -> list[dict[str, Any]]:
    cache_path = out_dir / f"{split}_predictions.pkl"
    if cache_path.exists():
        with cache_path.open("rb") as handle:
            cached = pickle.load(handle)
        if cached.get("metadata", {}).get("inference_signature") == signature:
            print(f"[cache] {split}: {len(cached['records'])} images", flush=True)
            return cached["records"]

    print(f"[predict] {split}: loading both models", flush=True)
    medium_backend = AutoBackend(str(args.m), device=args.device, fp16=False, verbose=False)
    nano_backend = AutoBackend(str(args.n), device=args.device, fp16=False, verbose=False)
    validator = build_validator(data, split, out_dir / "_work" / split, args, medium_backend.names, args.batch)
    remap_array = np.zeros(len(nano_backend.names), dtype=np.int64)
    for old, new in nano_to_unified.items():
        remap_array[old] = new

    records: list[dict[str, Any]] = []
    started = time.perf_counter()
    with torch.inference_mode():
        for batch_idx, batch in enumerate(validator.dataloader):
            batch = validator.preprocess(batch)
            batch_records: list[dict[str, Any]] = []
            for model_key, backend in (("m", medium_backend), ("n", nano_backend)):
                validator.end2end = getattr(backend, "end2end", False)
                outputs = validator.postprocess(backend(batch["img"]))
                for si, pred in enumerate(outputs):
                    info = validator._prepare_batch(si, batch)
                    if model_key == "m":
                        target_boxes = info["bboxes"].clone()
                        if len(target_boxes):
                            target_boxes = ops.scale_boxes(
                                info["imgsz"], target_boxes, info["ori_shape"], info["ratio_pad"]
                            )
                        image_path = Path(info["im_file"])
                        relpath = image_path.resolve().relative_to(data["path"].resolve()).as_posix()
                        fold = int(hashlib.sha256(relpath.encode("utf-8")).hexdigest()[:8], 16) % 2
                        batch_records.append({
                            "path": str(image_path),
                            "relpath": relpath,
                            "shape": tuple(int(x) for x in info["ori_shape"]),
                            "fold": fold,
                            "target": {
                                "bboxes": target_boxes.detach().float().cpu().numpy(),
                                "cls": info["cls"].detach().long().cpu().numpy(),
                            },
                        })
                    pred_np = pred_to_numpy(validator.scale_preds(pred, info))
                    if model_key == "n":
                        pred_np["cls"] = remap_array[pred_np["cls"]]
                    batch_records[si][model_key] = pred_np
            records.extend(batch_records)
            if batch_idx % 20 == 0 or batch_idx + 1 == len(validator.dataloader):
                elapsed = time.perf_counter() - started
                print(f"[predict] {split}: {len(records)} images, {elapsed:.1f}s", flush=True)

    payload = {
        "metadata": {
            "inference_signature": signature,
            "split": split,
            "images": len(records),
            "nano_to_unified": nano_to_unified,
        },
        "records": records,
    }
    tmp_path = cache_path.with_suffix(".tmp")
    with tmp_path.open("wb") as handle:
        pickle.dump(payload, handle, protocol=pickle.HIGHEST_PROTOCOL)
    tmp_path.replace(cache_path)
    del validator, medium_backend, nano_backend
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return records


def match_tp(pred: dict[str, np.ndarray], target: dict[str, np.ndarray], thresholds: np.ndarray) -> np.ndarray:
    if not len(pred["cls"]) or not len(target["cls"]):
        return np.zeros((len(pred["cls"]), len(thresholds)), dtype=bool)
    iou = box_iou(torch.from_numpy(target["bboxes"]), torch.from_numpy(pred["bboxes"]))
    iou = (iou * (torch.from_numpy(target["cls"])[:, None] == torch.from_numpy(pred["cls"]))).numpy()
    return _match_iou(iou, thresholds)


def evaluate_records(
    records: list[dict[str, Any]],
    pred_key: str,
    names: list[str],
    remap: dict[int, int] | None = None,
) -> dict[str, Any]:
    metrics = DetMetrics(names={i: name for i, name in enumerate(names)})
    fixed_tp = fixed_preds = fixed_targets = 0
    for record in records:
        pred = sort_pred({key: value.copy() for key, value in record[pred_key].items()})
        target = {key: value.copy() for key, value in record["target"].items()}
        if remap is not None:
            pred_keep = np.isin(pred["cls"], list(remap))
            target_keep = np.isin(target["cls"], list(remap))
            pred = {key: value[pred_keep] for key, value in pred.items()}
            target = {key: value[target_keep] for key, value in target.items()}
            pred["cls"] = np.array([remap[int(cls)] for cls in pred["cls"]], dtype=np.int64)
            target["cls"] = np.array([remap[int(cls)] for cls in target["cls"]], dtype=np.int64)
        tp = match_tp(pred, target, IOU_THRESHOLDS)
        metrics.update_stats({
            "tp": tp,
            "conf": pred["conf"],
            "pred_cls": pred["cls"],
            "target_cls": target["cls"],
            "target_img": np.unique(target["cls"]),
            "im_name": record["relpath"],
        })
        operating_pred = numpy_nms(pred, FIXED_CONF, FIXED_NMS_IOU)
        fixed_tp += int(match_tp(operating_pred, target, np.array([0.50])).sum())
        fixed_preds += len(operating_pred["cls"])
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
        per_class[name] = {
            "precision": cp,
            "recall": cr,
            "ap50": cap50,
            "ap5095": cap5095,
            "instances": int(metrics.nt_per_class[cls_idx]),
            "images": int(metrics.nt_per_image[cls_idx]),
        }
    return {
        "precision": precision,
        "recall": recall,
        "map50": map50,
        "map5095": map5095,
        "micro_precision_conf025": fixed_tp / fixed_preds if fixed_preds else 0.0,
        "micro_recall_conf025": fixed_tp / fixed_targets if fixed_targets else 0.0,
        "fixed_tp": fixed_tp,
        "fixed_fp": fixed_preds - fixed_tp,
        "fixed_fn": fixed_targets - fixed_tp,
        "images": len(records),
        "instances": int(metrics.nt_per_class.sum()),
        "classes": len(names),
        "per_class": per_class,
    }


def compact(metrics: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in metrics.items() if key != "per_class"}


def fused_records(
    records: list[dict[str, Any]], m_weight: float, match_iou: float
) -> list[dict[str, Any]]:
    return [
        {**record, "fused": wbf(record["m"], record["n"], m_weight, match_iou, max_det=300)}
        for record in records
    ]


def stable_gain(candidate: dict[str, Any], baseline: dict[str, Any]) -> tuple[bool, dict[str, float]]:
    full = candidate["full"]
    delta = {
        "map50": full["map50"] - baseline["full"]["map50"],
        "map5095": full["map5095"] - baseline["full"]["map5095"],
        "precision": full["precision"] - baseline["full"]["precision"],
        "recall": full["recall"] - baseline["full"]["recall"],
        "half0_map50": candidate["half0"]["map50"] - baseline["half0"]["map50"],
        "half1_map50": candidate["half1"]["map50"] - baseline["half1"]["map50"],
        "half0_recall": candidate["half0"]["recall"] - baseline["half0"]["recall"],
        "half1_recall": candidate["half1"]["recall"] - baseline["half1"]["recall"],
        "fixed_recall": full["micro_recall_conf025"] - baseline["full"]["micro_recall_conf025"],
        "half0_fixed_recall": candidate["half0"]["micro_recall_conf025"] - baseline["half0"]["micro_recall_conf025"],
        "half1_fixed_recall": candidate["half1"]["micro_recall_conf025"] - baseline["half1"]["micro_recall_conf025"],
    }
    stable = (
        delta["map50"] >= 0.002
        and delta["recall"] >= 0.002
        and delta["precision"] >= -0.005
        and delta["half0_map50"] >= 0.0
        and delta["half1_map50"] >= 0.0
        and delta["half0_recall"] >= 0.0
        and delta["half1_recall"] >= 0.0
        and delta["fixed_recall"] >= 0.0
        and delta["half0_fixed_recall"] >= 0.0
        and delta["half1_fixed_recall"] >= 0.0
    )
    return stable, delta


def rank_candidate(candidate: dict[str, Any]) -> tuple[float, float, float, float]:
    full = candidate["full"]
    return full["map5095"], full["map50"], full["recall"], full["precision"]


def benchmark(
    label: str,
    weight_paths: list[Path],
    data: dict[str, Any],
    args: argparse.Namespace,
    out_dir: Path,
    ensemble_params: dict[str, float] | None,
) -> dict[str, Any]:
    print(f"[benchmark] {label}", flush=True)
    validator = build_validator(data, "val", out_dir / "_work" / f"benchmark_{label}", args,
                                dict(enumerate(data["names"].values())), 1)
    # The benchmark dataloader must retain all 90 classes; model names are only metadata.
    backends = [AutoBackend(str(path), device=args.device, fp16=False, verbose=False) for path in weight_paths]
    cuda = validator.device.type == "cuda"
    if cuda:
        torch.cuda.reset_peak_memory_stats()

    def run_batch(batch: dict[str, Any]) -> float:
        batch = validator.preprocess(batch)
        predictions: list[dict[str, np.ndarray]] = []
        events: list[tuple[torch.cuda.Event, torch.cuda.Event]] = []
        for backend in backends:
            validator.end2end = getattr(backend, "end2end", False)
            if cuda:
                start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
                start.record()
            raw = backend(batch["img"])
            if cuda:
                end.record()
                events.append((start, end))
            outputs = validator.postprocess(raw)
            if ensemble_params is not None:
                predictions.append(pred_to_numpy(outputs[0]))
        if ensemble_params is not None:
            wbf(predictions[0], predictions[1], ensemble_params["m_weight"],
                ensemble_params["match_iou"], max_det=args.max_det)
        if cuda:
            torch.cuda.synchronize()
            return float(sum(start.elapsed_time(end) for start, end in events))
        return 0.0

    iterator = iter(validator.dataloader)
    for _ in range(min(10, len(validator.dataloader))):
        run_batch(next(iterator))
    if cuda:
        torch.cuda.reset_peak_memory_stats()
    gpu_times: list[float] = []
    pipeline_times: list[float] = []
    for _ in range(min(args.runtime_images, len(validator.dataloader))):
        batch = next(iterator)
        began = time.perf_counter()
        gpu_ms = run_batch(batch)
        pipeline_times.append((time.perf_counter() - began) * 1000.0)
        gpu_times.append(gpu_ms)

    result = {
        "label": label,
        "images": len(pipeline_times),
        "device": str(validator.device),
        "gpu_inference_ms_p50": float(np.median(gpu_times)) if cuda else None,
        "gpu_inference_ms_p95": float(np.percentile(gpu_times, 95)) if cuda else None,
        "pipeline_ms_p50": float(np.median(pipeline_times)),
        "pipeline_ms_p95": float(np.percentile(pipeline_times, 95)),
        "pipeline_ms_mean": float(np.mean(pipeline_times)),
        "peak_allocated_mib": torch.cuda.max_memory_allocated() / 1024**2 if cuda else None,
        "peak_reserved_mib": torch.cuda.max_memory_reserved() / 1024**2 if cuda else None,
        "note": "pipeline includes preprocess, inference, NMS and WBF when applicable; image decode is excluded",
    }
    del iterator, validator, backends
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return result


def fmt(value: float | None, digits: int = 4) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def runtime_columns(runtime: dict[str, Any]) -> str:
    return (
        f"| {fmt(runtime['gpu_inference_ms_p50'], 2)} | {fmt(runtime['gpu_inference_ms_p95'], 2)} "
        f"| {fmt(runtime['pipeline_ms_p50'], 2)} | {fmt(runtime['pipeline_ms_p95'], 2)} "
        f"| {fmt(runtime['peak_allocated_mib'], 1)} |"
    )


def metric_row(name: str, metrics: dict[str, Any]) -> list[str]:
    return [
        name,
        fmt(metrics["map50"]),
        fmt(metrics["map5095"]),
        fmt(metrics["precision"]),
        fmt(metrics["recall"]),
        fmt(metrics["micro_precision_conf025"]),
        fmt(metrics["micro_recall_conf025"]),
    ]


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_per_class_csv(path: Path, names: list[str], variants: dict[str, dict[str, Any]]) -> None:
    rows = []
    for name in names:
        row = {"class": name}
        for variant, metrics in variants.items():
            per_class = metrics["per_class"][name]
            row[f"{variant}_ap50"] = per_class["ap50"]
            row[f"{variant}_ap5095"] = per_class["ap5095"]
            row[f"{variant}_instances"] = per_class["instances"]
        row["wbf_minus_m_ap50"] = variants["wbf"]["per_class"][name]["ap50"] - variants["m"]["per_class"][name]["ap50"]
        rows.append(row)
    write_csv(path, rows)


def write_split_markdown(
    path: Path,
    split: str,
    variants: dict[str, dict[str, Any]],
    nano_subset: dict[str, Any] | None,
    candidates: list[dict[str, Any]] | None,
    selected: dict[str, Any] | None,
    stable: bool | None,
    stability_delta: dict[str, float] | None,
    runtime: dict[str, dict[str, Any]],
) -> None:
    lines = [
        f"# YOLO26m / YOLO26n WBF — {split} 结果",
        "",
        "主表统一为 90 类；n 不支持的 53 类 AP 记 0。Precision/Recall 为 Ultralytics 最大 F1 工作点；",
        "fixed-0.25 为 conf≥0.25、同类 NMS IoU=0.5 的微平均 P/R，更贴近当前部署阈值。",
        "",
        "## 90 类主结果",
        "",
        "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 P | fixed-0.25 R |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, label in (("m", "YOLO26m"), ("n", "YOLO26n（完整90类）"), ("wbf", "WBF（选中参数）")):
        lines.append("| " + " | ".join(metric_row(label, variants[key])) + " |")
    if nano_subset is not None:
        lines += [
            "",
            "## n 的 37 类支持子集（诊断口径，不与 90 类主表直接比较）",
            "",
            "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 P | fixed-0.25 R |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            "| " + " | ".join(metric_row("YOLO26n（37类）", nano_subset)) + " |",
        ]
    lines += [
        "",
        "## GPU 延迟与显存（val 固定 100 图基准）",
        "",
        "| 方案 | GPU 推理 p50 ms | GPU 推理 p95 ms | 管线 p50 ms | 管线 p95 ms | peak allocated MiB |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, label in (("m", "YOLO26m"), ("n", "YOLO26n"), ("wbf", "WBF")):
        lines.append(f"| {label} " + runtime_columns(runtime[key]))
    lines += ["", "管线含预处理、推理、NMS、WBF，不含图片解码。", ""]
    if candidates is not None:
        lines += [
            "## val WBF 候选（参数只在 val 选择）",
            "",
            "| m 权重 | 匹配 IoU | mAP@50 | mAP@50:95 | Precision | Recall | 半集0 ΔR | 半集1 ΔR | 稳定 |",
            "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
        for candidate in candidates:
            full = candidate["full"]
            delta = candidate["stability_delta"]
            lines.append(
                f"| {candidate['m_weight']:.2f} | {candidate['match_iou']:.2f} | {fmt(full['map50'])} "
                f"| {fmt(full['map5095'])} | {fmt(full['precision'])} | {fmt(full['recall'])} "
                f"| {fmt(delta['half0_recall'])} | {fmt(delta['half1_recall'])} "
                f"| {'是' if candidate['stable'] else '否'} |"
            )
        lines += [
            "",
            f"稳定门控：{'通过' if stable else '未通过'}。要求 ΔmAP@50≥0.002、ΔRecall≥0.002、"
            "ΔPrecision≥-0.005，且两个按路径哈希固定的 val 半集 ΔmAP@50、ΔRecall、fixed-0.25 ΔRecall 均不为负；"
            "整体 fixed-0.25 ΔRecall 也不为负。",
        ]
        if stability_delta is not None:
            lines.append(
                f"选中参数 m={selected['m_weight']:.2f}, IoU={selected['match_iou']:.2f}；"
                f"ΔmAP@50={stability_delta['map50']:+.4f}，ΔRecall={stability_delta['recall']:+.4f}，"
                f"ΔPrecision={stability_delta['precision']:+.4f}，fixed-0.25 ΔRecall={stability_delta['fixed_recall']:+.4f}。"
            )
    lines += [
        "",
        "## 每类 AP",
        "",
        "| 类别 | m AP50 | n AP50 | WBF AP50 | m AP50:95 | n AP50:95 | WBF AP50:95 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in variants["m"]["per_class"]:
        m = variants["m"]["per_class"][name]
        n = variants["n"]["per_class"][name]
        w = variants["wbf"]["per_class"][name]
        lines.append(
            f"| {name} | {fmt(m['ap50'])} | {fmt(n['ap50'])} | {fmt(w['ap50'])} "
            f"| {fmt(m['ap5095'])} | {fmt(n['ap5095'])} | {fmt(w['ap5095'])} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def self_test() -> None:
    a = {"bboxes": np.array([[0, 0, 10, 10]], dtype=np.float32),
         "conf": np.array([0.9], dtype=np.float32), "cls": np.array([0], dtype=np.int64)}
    b = {"bboxes": np.array([[0, 0, 10, 10]], dtype=np.float32),
         "conf": np.array([0.8], dtype=np.float32), "cls": np.array([0], dtype=np.int64)}
    fused = wbf(a, b, 0.7, 0.5)
    assert np.allclose(fused["bboxes"], [[0, 0, 10, 10]])
    assert abs(float(fused["conf"][0]) - 0.87) < 1e-6
    b["cls"] = np.array([1])
    assert len(wbf(a, b, 0.7, 0.5)["conf"]) == 2
    assert remap_nano({0: "beaker", 1: "pipette"}, ["beaker", "pipette"]) == {0: 0, 1: 1}
    assert np.allclose(numpy_nms(a, 0.25, 0.5)["conf"], [0.9])
    toy = [{"relpath": "toy.jpg", "m": a, "target": {
        "bboxes": np.array([[0, 0, 10, 10]], dtype=np.float32),
        "cls": np.array([0], dtype=np.int64),
    }}]
    toy_metrics = evaluate_records(toy, "m", ["beaker"])
    assert abs(toy_metrics["map50"] - 1.0) < 1e-6
    assert abs(toy_metrics["recall"] - 1.0) < 1e-6
    print("self-test: OK")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--m", type=Path, default=DEFAULT_M)
    parser.add_argument("--n", type=Path, default=DEFAULT_N)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--device", default="0")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--conf", type=float, default=0.001)
    parser.add_argument("--iou", type=float, default=0.7)
    parser.add_argument("--max-det", type=int, default=300)
    parser.add_argument("--runtime-images", type=int, default=100)
    parser.add_argument("--skip-runtime", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.self_test:
        self_test()
        return
    for path in (args.data, args.m, args.n):
        if not path.is_file():
            raise FileNotFoundError(path)
    if not 0.0 < args.conf < 1.0 or not 0.0 < args.iou < 1.0:
        raise ValueError("conf and iou must be in (0, 1)")
    if str(args.device).isdigit() and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is unavailable; use a CUDA-enabled Torch environment")

    args.out = args.out.resolve()
    args.data = args.data.resolve()
    args.m = args.m.resolve()
    args.n = args.n.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    data = resolve_dataset(args.data)
    unified_names = names_list(data["names"])
    m_hash, n_hash = sha256_file(args.m), sha256_file(args.n)
    signature = inference_signature(args, data, m_hash, n_hash)

    print("[metadata] loading checkpoints for class mapping", flush=True)
    m_checkpoint = torch.load(args.m, map_location="cpu", weights_only=False)
    n_checkpoint = torch.load(args.n, map_location="cpu", weights_only=False)
    m_model = m_checkpoint.get("ema") or m_checkpoint.get("model")
    n_model = n_checkpoint.get("ema") or n_checkpoint.get("model")
    if m_model is None or n_model is None:
        raise RuntimeError("Could not find EMA/model in checkpoint")
    m_names = {int(k): str(v) for k, v in m_model.names.items()}
    n_names = {int(k): str(v) for k, v in n_model.names.items()}
    if names_list(m_names) != unified_names:
        raise ValueError("Medium checkpoint classes do not exactly match data.yaml")
    nano_to_unified = remap_nano(n_names, unified_names)
    unified_to_nano = {new: old for old, new in nano_to_unified.items()}
    del m_checkpoint, n_checkpoint, m_model, n_model
    gc.collect()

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
        "m_weights": str(args.m),
        "m_sha256": m_hash,
        "n_weights": str(args.n),
        "n_sha256": n_hash,
        "m_classes": len(m_names),
        "n_classes": len(n_names),
        "nano_to_unified": nano_to_unified,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "workers": args.workers,
        "conf": args.conf,
        "base_nms_iou": args.iou,
        "max_det": args.max_det,
        "fixed_conf": FIXED_CONF,
        "fixed_nms_iou": FIXED_NMS_IOU,
        "wbf_grid": {"m_weights": WBF_M_WEIGHTS, "match_ious": WBF_MATCH_IOUS},
        "inference_signature": signature,
        "protocol": "val selects parameters; test runs once only after stable val gain",
    }
    write_json(args.out / "run_metadata.json", metadata)

    val_records = predict_split("val", data, args, args.out, signature, nano_to_unified)
    baseline_halves = {
        "half0": evaluate_records([r for r in val_records if r["fold"] == 0], "m", unified_names),
        "half1": evaluate_records([r for r in val_records if r["fold"] == 1], "m", unified_names),
    }
    variants = {
        "m": evaluate_records(val_records, "m", unified_names),
        "n": evaluate_records(val_records, "n", unified_names),
    }
    nano_subset = evaluate_records(val_records, "n", names_list(n_names), unified_to_nano)
    candidates: list[dict[str, Any]] = []
    for m_weight in WBF_M_WEIGHTS:
        for match_iou in WBF_MATCH_IOUS:
            print(f"[val] WBF m={m_weight:.2f} IoU={match_iou:.2f}", flush=True)
            records = fused_records(val_records, m_weight, match_iou)
            candidate = {
                "m_weight": m_weight,
                "match_iou": match_iou,
                "full": evaluate_records(records, "fused", unified_names),
                "half0": evaluate_records([r for r in records if r["fold"] == 0], "fused", unified_names),
                "half1": evaluate_records([r for r in records if r["fold"] == 1], "fused", unified_names),
            }
            candidate["stable"], candidate["stability_delta"] = stable_gain(candidate, baseline_halves | {"full": variants["m"]})
            candidates.append(candidate)

    stable_candidates = [candidate for candidate in candidates if candidate["stable"]]
    eligible = [
        candidate for candidate in candidates
        if candidate["full"]["recall"] >= variants["m"]["recall"] + 0.001
        and candidate["full"]["micro_recall_conf025"] >= variants["m"]["micro_recall_conf025"]
        and candidate["full"]["precision"] >= variants["m"]["precision"] - 0.005
    ]
    pool = stable_candidates or eligible or candidates
    selected = max(pool, key=rank_candidate)
    stable = bool(stable_candidates)
    selected_records = fused_records(val_records, selected["m_weight"], selected["match_iou"])
    variants["wbf"] = evaluate_records(selected_records, "fused", unified_names)
    baseline_halves["full"] = variants["m"]
    _, stability_delta = stable_gain(selected, baseline_halves)

    shared_names = names_list(n_names)
    shared_variants = {
        "m": evaluate_records(val_records, "m", shared_names, unified_to_nano),
        "wbf": evaluate_records(selected_records, "fused", shared_names, unified_to_nano),
    }
    ap_deltas = [
        {"class": name, "delta": shared_variants["wbf"]["per_class"][name]["ap50"] - shared_variants["m"]["per_class"][name]["ap50"]}
        for name in shared_names
    ]
    shared_payload = {
        "scope": "37 classes supported by the nano model; diagnostic slice of the same val predictions",
        "m": compact(shared_variants["m"]),
        "wbf": compact(shared_variants["wbf"]),
        "wbf_minus_m": {
            key: shared_variants["wbf"][key] - shared_variants["m"][key]
            for key in ("map50", "map5095", "precision", "recall", "micro_precision_conf025",
                        "micro_recall_conf025", "fixed_tp", "fixed_fp", "fixed_fn")
        },
        "per_class_ap50_delta_counts": {
            "improved": sum(row["delta"] > 1e-9 for row in ap_deltas),
            "regressed": sum(row["delta"] < -1e-9 for row in ap_deltas),
            "unchanged": sum(abs(row["delta"]) <= 1e-9 for row in ap_deltas),
        },
        "top_ap50_improvements": sorted(ap_deltas, key=lambda row: row["delta"], reverse=True)[:5],
        "top_ap50_regressions": sorted(ap_deltas, key=lambda row: row["delta"])[:8],
    }
    write_json(args.out / "shared_class_analysis.json", shared_payload)

    selection = {
        "selected": {"m_weight": selected["m_weight"], "match_iou": selected["match_iou"]},
        "stable_val_gain": stable,
        "selection_rule": "prefer stable candidates, then max mAP50:95; eligibility requires recall gain and precision non-inferiority",
        "stability_delta_vs_m": stability_delta,
        "test_confirmation_rule": {
            "delta_map50_min": 0.0,
            "delta_recall_min": 0.0,
            "delta_precision_min": -0.01,
            "delta_map5095_min": -0.005,
        },
        "inference_signature": signature,
        "selected_val_metrics": compact(variants["wbf"]),
    }
    selection["selection_fingerprint"] = hashlib.sha256(
        json.dumps(selection, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    write_json(args.out / "val_selection.json", selection)

    runtime: dict[str, dict[str, Any]] = {}
    if not args.skip_runtime:
        runtime["m"] = benchmark("m", [args.m], data, args, args.out, None)
        runtime["n"] = benchmark("n", [args.n], data, args, args.out, None)
        runtime["wbf"] = benchmark(
            "wbf", [args.m, args.n], data, args, args.out,
            {"m_weight": selected["m_weight"], "match_iou": selected["match_iou"]},
        )
        write_json(args.out / "runtime.json", runtime)
    else:
        runtime = {key: {
            "gpu_inference_ms_p50": None, "gpu_inference_ms_p95": None,
            "pipeline_ms_p50": None, "pipeline_ms_p95": None, "peak_allocated_mib": None,
        } for key in ("m", "n", "wbf")}

    val_candidates_json = []
    for candidate in candidates:
        val_candidates_json.append({
            "m_weight": candidate["m_weight"],
            "match_iou": candidate["match_iou"],
            "stable": candidate["stable"],
            "stability_delta": candidate["stability_delta"],
            "full": compact(candidate["full"]),
            "half0": compact(candidate["half0"]),
            "half1": compact(candidate["half1"]),
        })
    write_json(args.out / "val_results.json", {
        "split": "val",
        "images": len(val_records),
        "variants": {"m": variants["m"], "n": variants["n"], "wbf": variants["wbf"]},
        "nano_supported_subset": nano_subset,
        "m_halves": {"half0": compact(baseline_halves["half0"]), "half1": compact(baseline_halves["half1"])},
        "candidates": val_candidates_json,
        "selected": selection["selected"],
        "stable_val_gain": stable,
        "stability_delta_vs_m": stability_delta,
        "shared_class_diagnostic": shared_payload,
        "runtime": runtime,
    })
    write_split_markdown(
        args.out / "val_results.md", "val", variants, nano_subset, val_candidates_json,
        selected, stable, stability_delta, runtime,
    )
    write_per_class_csv(args.out / "val_per_class.csv", unified_names, variants)
    write_csv(args.out / "val_results.csv", [
        {"variant": key, **compact(metrics), **{f"runtime_{k}": v for k, v in runtime[key].items()}}
        for key, metrics in variants.items()
    ])

    test_path = args.out / "test_results.json"
    if not stable:
        reason = "val did not meet the pre-declared stability gate; test was not touched"
        write_json(test_path, {"split": "test", "status": "not_run", "reason": reason,
                               "selection_fingerprint": selection["selection_fingerprint"]})
        (args.out / "test_results.md").write_text(
            "# test 确认\n\n**未运行。** " + reason + "。test 不用于补救或重新选择融合参数。\n",
            encoding="utf-8",
        )
        test_confirmed = None
    else:
        if test_path.exists():
            previous = json.loads(test_path.read_text(encoding="utf-8"))
            if previous.get("status") == "ran" and previous.get("selection_fingerprint") != selection["selection_fingerprint"]:
                raise RuntimeError("Refusing to reuse test after the val-selected configuration changed")
        print("[test] stable val gate passed; running the single confirmation", flush=True)
        test_records = predict_split("test", data, args, args.out, signature, nano_to_unified)
        test_variants = {
            "m": evaluate_records(test_records, "m", unified_names),
            "n": evaluate_records(test_records, "n", unified_names),
        }
        test_nano_subset = evaluate_records(test_records, "n", names_list(n_names), unified_to_nano)
        test_fused = fused_records(test_records, selected["m_weight"], selected["match_iou"])
        test_variants["wbf"] = evaluate_records(test_fused, "fused", unified_names)
        rule = selection["test_confirmation_rule"]
        delta = {
            "map50": test_variants["wbf"]["map50"] - test_variants["m"]["map50"],
            "map5095": test_variants["wbf"]["map5095"] - test_variants["m"]["map5095"],
            "precision": test_variants["wbf"]["precision"] - test_variants["m"]["precision"],
            "recall": test_variants["wbf"]["recall"] - test_variants["m"]["recall"],
        }
        test_confirmed = (
            delta["map50"] >= rule["delta_map50_min"]
            and delta["recall"] >= rule["delta_recall_min"]
            and delta["precision"] >= rule["delta_precision_min"]
            and delta["map5095"] >= rule["delta_map5095_min"]
        )
        write_json(test_path, {
            "split": "test",
            "status": "ran",
            "images": len(test_records),
            "selection_fingerprint": selection["selection_fingerprint"],
            "selected": selection["selected"],
            "variants": test_variants,
            "nano_supported_subset": test_nano_subset,
            "delta_wbf_minus_m": delta,
            "test_confirmed": test_confirmed,
            "runtime_reference": "val benchmark; test was not used for timing parameter selection",
        })
        write_split_markdown(
            args.out / "test_results.md", "test", test_variants, test_nano_subset,
            None, selected, stable, stability_delta, runtime,
        )
        write_per_class_csv(args.out / "test_per_class.csv", unified_names, test_variants)
        write_csv(args.out / "test_results.csv", [
            {"variant": key, **compact(metrics)} for key, metrics in test_variants.items()
        ])

    worth = bool(stable and test_confirmed)
    if worth:
        conclusion = "值得接入，但仅作为 m 主模型之上的受限 WBF 增强；n 只覆盖 37 个共有类。"
    elif stable:
        conclusion = "暂不值得接入：val 有稳定收益，但一次性 test 确认未达到预设非劣/增益条件。"
    else:
        conclusion = "不值得接入：val 未显示稳定收益，按协议未运行 test。"
    summary = [
        "# YOLO26m + YOLO26n 集成评估结论",
        "",
        f"**{conclusion}**",
        "",
        "## val 主结果（90 类）",
        "",
        "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 R |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, label in (("m", "YOLO26m"), ("n", "YOLO26n"), ("wbf", "WBF")):
        metrics = variants[key]
        summary.append(
            f"| {label} | {fmt(metrics['map50'])} | {fmt(metrics['map5095'])} | {fmt(metrics['precision'])} "
            f"| {fmt(metrics['recall'])} | {fmt(metrics['micro_recall_conf025'])} |"
        )
    summary += [
        "",
        f"fixed-0.25 漏检/误报：m TP/FP/FN={variants['m']['fixed_tp']}/{variants['m']['fixed_fp']}/{variants['m']['fixed_fn']}；"
        f"WBF={variants['wbf']['fixed_tp']}/{variants['wbf']['fixed_fp']}/{variants['wbf']['fixed_fn']}。"
        f"WBF 少漏 {variants['m']['fixed_fn'] - variants['wbf']['fixed_fn']} 个，但多误报 {variants['wbf']['fixed_fp'] - variants['m']['fixed_fp']} 个。",
        f"37 类共有子集上，WBF mAP@50={shared_variants['wbf']['map50']:.4f}（m={shared_variants['m']['map50']:.4f}），"
        f"fixed-0.25 Recall={shared_variants['wbf']['micro_recall_conf025']:.4f}（m={shared_variants['m']['micro_recall_conf025']:.4f}），"
        f"但 fixed-0.25 Precision={shared_variants['wbf']['micro_precision_conf025']:.4f}（m={shared_variants['m']['micro_precision_conf025']:.4f}）。",
        "",
        f"WBF 参数：m 权重 {selected['m_weight']:.2f}，匹配 IoU {selected['match_iou']:.2f}；"
        f"val 稳定性门控={'通过' if stable else '未通过'}。",
        "",
        "## test 确认",
        "",
    ]
    if stable:
        summary += [
            "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 R |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
        for key, label in (("m", "YOLO26m"), ("n", "YOLO26n"), ("wbf", "WBF")):
            metrics = test_variants[key]
            summary.append(
                f"| {label} | {fmt(metrics['map50'])} | {fmt(metrics['map5095'])} | {fmt(metrics['precision'])} "
                f"| {fmt(metrics['recall'])} | {fmt(metrics['micro_recall_conf025'])} |"
            )
        summary.append("")
        summary.append(f"test 预设确认规则：{'通过' if test_confirmed else '未通过'}。test 未参与参数选择。")
    else:
        summary.append("未运行；val 未通过稳定收益门控，遵守 test 不参与选参的协议。")
    summary += [
        "",
        "## GPU 延迟与显存（val 基准）",
        "",
        "| 方案 | GPU p50 ms | GPU p95 ms | 管线 p50 ms | peak allocated MiB |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for key, label in (("m", "YOLO26m"), ("n", "YOLO26n"), ("wbf", "WBF")):
        item = runtime[key]
        summary.append(
            f"| {label} | {fmt(item['gpu_inference_ms_p50'], 2)} | {fmt(item['gpu_inference_ms_p95'], 2)} "
            f"| {fmt(item['pipeline_ms_p50'], 2)} | {fmt(item['peak_allocated_mib'], 1)} |"
        )
    summary += ["", "## 接入建议", ""]
    if worth:
        summary += [
            "1. 保留 m 为 90 类主检测器；n 仅作为 37 个共有类的第二意见，按类别名映射，禁止按索引直接合并。",
            "2. 使用本次 val 冻结的 WBF 参数；每模型先做同类 NMS，融合后按置信度保留最多 300 框。",
            "3. 保留现有逐类阈值和复核队列，但 WBF 置信度分布会变化，需在业务阈值下重新检查误报/漏报。",
            "4. 增加 n 失败时的 m 单模型回退；持续监控 37 类共有类的召回和 53 类 m 独有类的回归。",
        ]
    else:
        summary += [
            "1. 继续使用 m 单模型，不把 n/WBF 接入生产路径。",
            "2. 若仍要降低漏检，优先补 m 的弱类与长尾数据；n 是旧 37 类模型，不能补齐 53 个缺失类别。",
            "3. 只有在新的 val 实验预先声明参数并再次通过稳定门控后，才考虑新的独立 test 确认。",
        ]
    summary += [
        "",
        "## 风险",
        "",
        f"- n 权重只有 {len(n_names)}/{len(unified_names)} 类，且训练于旧数据版本；其余类别完全依赖 m。",
        "- WBF 增加第二次推理、显存和 CPU 融合开销；本机 RTX 5070 Laptop 数据不能直接替代部署设备。",
        "- val 选参存在过拟合风险；test 只做一次确认，增益仍有抽样不确定性。",
        "- Precision/Recall 是最大 F1 工作点，不等同于当前逐类阈值；fixed-0.25 微平均指标用于补充判断。",
        "- 当前评估是检测级 mAP/Recall，不等于端到端风险漏报率；接入前仍需跑风险规则回归。",
        "",
        "## 复现",
        "",
        "```bash",
        f"python scripts/evaluate_yolo_ensemble.py --device 0 --data \"{args.data}\" "
        f"--m \"{args.m}\" --n \"{args.n}\" --out \"{args.out}\"",
        "```",
        "",
    ]
    (args.out / "summary.md").write_text("\n".join(summary), encoding="utf-8")
    metadata["finished_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    metadata["stable_val_gain"] = stable
    metadata["test_status"] = "not_run" if not stable else ("passed" if test_confirmed else "failed")
    metadata["worth_integrating"] = worth
    write_json(args.out / "run_metadata.json", metadata)
    print("\n".join(summary[:12]), flush=True)
    print(f"[done] results: {args.out}", flush=True)


if __name__ == "__main__":
    main()
