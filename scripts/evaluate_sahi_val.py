#!/usr/bin/env python3
"""Val-only SAHI/tiling/ROI evaluation for the strict_v2 YOLO baseline.

Compares full-image 640, 2x2 and 3x3 overlapping tiles, and expanded-ROI
re-detection. It never reads test images and never downloads model weights.
The existing tiling and metric helpers are reused; this file only orchestrates
the strict_v2 val run and writes reports/sahi_val.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import csv
import hashlib
import json
import pickle
import platform
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import torch
import ultralytics
from ultralytics.nn.autobackend import AutoBackend
from ultralytics.utils import nms as ultralytics_nms
from ultralytics.utils import ops

import evaluate_tiled_yolo as tiled
from evaluate_yolo_ensemble import (
    FIXED_CONF,
    FIXED_NMS_IOU,
    build_validator,
    compact,
    evaluate_records,
    names_list,
    normalized_device,
    pred_to_numpy,
    resolve_dataset,
    sha256_file,
    write_json,
)

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2\data.yaml")
DEFAULT_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v4_strict_v2\weights\best.pt")
DEFAULT_OUT = PROJECT / "reports" / "sahi_val"
BASELINE_REFERENCE_MAP50 = 0.5915859927021326
VARIANTS = ("original", "tile2", "tile3", "roi")
VARIANT_LABELS = {
    "original": "全图 640",
    "tile2": "2x2 重叠切块",
    "tile3": "3x3 重叠切块",
    "roi": "YOLO 框外扩 ROI 二次检测",
}
CACHE_VERSION = 6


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
    parser.add_argument("--batch", type=int, default=8, help="Native val validator batch size")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--infer-batch", type=int, default=16)
    parser.add_argument("--tile-overlap", type=float, default=0.20)
    parser.add_argument("--roi-conf", type=float, default=0.50)
    parser.add_argument("--roi-expand", type=float, default=1.50)
    parser.add_argument("--roi-max", type=int, default=32)
    parser.add_argument("--runtime-images", type=int, default=100)
    parser.add_argument("--limit", type=int, default=0, help="Optional smoke-test image cap; 0 uses all val images")
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=list(VARIANTS))
    parser.add_argument("--skip-runtime", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    return parser.parse_args()


def inference_signature(args: argparse.Namespace, data: dict[str, Any], weights_hash: str) -> str:
    """Signature for the native full-image control, independent of crop batching."""
    payload = {
        "cache_version": CACHE_VERSION,
        "data_yaml": data["yaml_file"],
        "data_yaml_sha256": sha256_file(Path(data["yaml_file"])),
        "weights_sha256": weights_hash,
        "imgsz": args.imgsz,
        "conf": args.conf,
        "base_iou": args.base_iou,
        "max_det": args.max_det,
        "batch": args.batch,
        "device": args.device,
        "limit": args.limit,
        "original_policy": "Ultralytics native rect val validator; NMS IoU=base_iou; no second global NMS",
        "ultralytics": ultralytics.__version__,
        "torch": torch.__version__,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def crop_signature(args: argparse.Namespace, data: dict[str, Any], weights_hash: str) -> str:
    payload = {
        "native_signature": inference_signature(args, data, weights_hash),
        "global_nms_iou": args.global_nms_iou,
        "infer_batch": args.infer_batch,
        "tile_overlap": args.tile_overlap,
        "roi_conf": args.roi_conf,
        "roi_expand": args.roi_expand,
        "roi_max": args.roi_max,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def new_stats() -> dict[str, Any]:
    return {
        "raw_boxes": 0,
        "nms_boxes": 0,
        "merged_boxes": 0,
        "suppressed_duplicates": 0,
        "max_det_dropped": 0,
        "roi_seed_count": 0,
        "roi_crop_count": 0,
        "images_with_roi": 0,
    }


def infer_crops(
    backend: AutoBackend,
    device: torch.device,
    crops: list[tuple[np.ndarray, tuple[int, int]]],
    args: argparse.Namespace,
) -> dict[str, np.ndarray]:
    """Infer crops with the same single-label NMS behavior as DetectionValidator."""
    if not crops:
        return tiled.empty_pred()
    outputs: list[dict[str, np.ndarray]] = []
    with torch.inference_mode():
        for start in range(0, len(crops), args.infer_batch):
            group = crops[start:start + args.infer_batch]
            images = [item[0] for item in group]
            batch, metadata = tiled.letterbox_batch(images, args.imgsz, device)
            raw = backend(batch)
            predictions = ultralytics_nms.non_max_suppression(
                raw,
                conf_thres=args.conf,
                iou_thres=args.base_iou,
                classes=None,
                agnostic=False,
                multi_label=False,
                max_det=args.max_det,
                nc=0,
                end2end=getattr(backend, "end2end", False),
            )
            for prediction, meta, (image, offset) in zip(predictions, metadata, group):
                outputs.append(tiled.map_prediction(prediction, meta, offset, image.shape[:2]))
    return tiled.concat_preds(outputs)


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
        return infer_crops(backend, device, [(image, (0, 0))], args), {
            "roi_seed_count": 0, "roi_crop_count": 0,
        }
    if variant in ("tile2", "tile3"):
        grid = 2 if variant == "tile2" else 3
        boxes = tiled.tile_boxes(width, height, grid, args.tile_overlap)
        crops = [(image[y0:y1, x0:x1], (x0, y0)) for x0, y0, x1, y1 in boxes]
        return infer_crops(backend, device, crops, args), {"roi_seed_count": 0, "roi_crop_count": 0}
    if variant == "roi":
        if original_raw is None:
            raise ValueError("ROI inference requires original predictions")
        rois, seed_count = tiled.expand_rois(
            original_raw, width, height, args.roi_conf, args.roi_expand, args.roi_max
        )
        crops = [(image[y0:y1, x0:x1], (x0, y0)) for x0, y0, x1, y1 in rois]
        second = infer_crops(backend, device, crops, args)
        return tiled.concat_preds((original_raw, second)), {
            "roi_seed_count": seed_count, "roi_crop_count": len(rois),
        }
    raise ValueError(f"Unknown variant: {variant}")


def infer_and_merge(
    variant: str,
    image: np.ndarray,
    original_raw: dict[str, np.ndarray] | None,
    backend: AutoBackend,
    device: torch.device,
    args: argparse.Namespace,
) -> tuple[dict[str, np.ndarray], dict[str, Any], dict[str, Any]]:
    raw, extra = infer_variant(variant, image, original_raw, backend, device, args)
    if variant == "original":
        # Preserve the strict baseline's native NMS exactly. Tile/ROI outputs are
        # concatenated across crops and therefore need an additional class-aware NMS.
        merged = raw
        stats = {
            "raw_boxes": len(raw["conf"]),
            "nms_boxes": len(raw["conf"]),
            "merged_boxes": len(raw["conf"]),
            "suppressed_duplicates": 0,
            "duplicate_rate": 0.0,
            "max_det_dropped": 0,
        }
    else:
        merged, stats = tiled.merge_prediction(raw, args)
    return merged, stats, extra


def predict_original(
    data: dict[str, Any],
    backend: AutoBackend,
    device: torch.device,
    args: argparse.Namespace,
    validator: Any,
    paths: list[Path],
) -> list[dict[str, Any]]:
    """Reproduce the strict baseline with Ultralytics' native rect val dataloader."""
    print(f"[predict] native val control: {len(paths)} images, batch={args.batch}", flush=True)
    records: list[dict[str, Any]] = []
    validator.end2end = getattr(backend, "end2end", False)
    with torch.inference_mode():
        for batch in validator.dataloader:
            batch = validator.preprocess(batch)
            outputs = validator.postprocess(backend(batch["img"]))
            for si, prediction in enumerate(outputs):
                if args.limit and len(records) >= args.limit:
                    break
                info = validator._prepare_batch(si, batch)
                target_boxes = info["bboxes"].clone()
                if len(target_boxes):
                    target_boxes = ops.scale_boxes(
                        info["imgsz"], target_boxes, info["ori_shape"], info["ratio_pad"]
                    )
                path = Path(info["im_file"])
                relpath = path.resolve().relative_to(Path(data["path"]).resolve()).as_posix()
                records.append({
                    "path": str(path),
                    "relpath": relpath,
                    "shape": tuple(int(value) for value in info["ori_shape"]),
                    "fold": tiled.fold_for(relpath),
                    "target": {
                        "bboxes": target_boxes.detach().float().cpu().numpy(),
                        "cls": info["cls"].detach().long().cpu().numpy(),
                    },
                    "original": pred_to_numpy(validator.scale_preds(prediction, info)),
                })
            if args.limit and len(records) >= args.limit:
                break
            if len(records) % 200 == 0:
                print(f"[predict] native val control: {len(records)} images", flush=True)
    records.sort(key=lambda record: record["path"])
    if len(records) != len(paths):
        raise RuntimeError(f"Native val control returned {len(records)} records for {len(paths)} paths")
    return records


def predict_val(
    data: dict[str, Any],
    variants: tuple[str, ...],
    backend: AutoBackend,
    device: torch.device,
    args: argparse.Namespace,
    validator: Any,
    signature: str,
    cropsig: str,
    out_dir: Path,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    cache_path = out_dir / "val_predictions.pkl"
    paths = tiled.image_paths(data, "val")
    if args.limit:
        paths = paths[:args.limit]
    if not paths:
        raise RuntimeError("No val images found")

    cached_payload: dict[str, Any] | None = None
    cached_variants: set[str] = set()
    if cache_path.is_file():
        with cache_path.open("rb") as handle:
            candidate_payload = pickle.load(handle)
        candidate_metadata = candidate_payload.get("metadata", {})
        candidate_variants = set(candidate_metadata.get("variants", ()))
        candidate_native = candidate_metadata.get("native_signature", candidate_metadata.get("inference_signature"))
        legacy_signature = None
        baseline_path = out_dir / "baseline_control.json"
        if baseline_path.is_file():
            legacy_signature = json.loads(baseline_path.read_text(encoding="utf-8")).get("inference_signature")
        legacy_original_only = (
            candidate_variants == {"original"}
            and candidate_metadata.get("inference_signature") == legacy_signature
        )
        if (
            (candidate_native == signature or legacy_original_only)
            and len(candidate_payload.get("records", [])) == len(paths)
            and "original" in candidate_variants
        ):
            cached_payload = candidate_payload
            if candidate_metadata.get("crop_signature") == cropsig:
                cached_variants = candidate_variants
            else:
                cached_variants = {"original"}
                print("[cache] crop batch/config changed; reuse native original only", flush=True)

    stats = {variant: new_stats() for variant in variants}
    if cached_payload is not None:
        if set(variants).issubset(cached_variants):
            print(f"[cache] val: {len(paths)} images", flush=True)
            return cached_payload["records"], {
                variant: cached_payload["metadata"]["stats"][variant] for variant in variants
            }
        records = cached_payload["records"]
        for variant in cached_variants:
            stats[variant] = dict(cached_payload["metadata"]["stats"][variant])
        for variant in variants:
            stats.setdefault(variant, new_stats())
        missing = [variant for variant in variants if variant not in cached_variants]
        print(f"[cache] reuse {sorted(cached_variants)}; compute {missing}", flush=True)
    else:
        records = predict_original(data, backend, device, args, validator, paths)
        cached_variants = {"original"}
        original_count = sum(len(record["original"]["conf"]) for record in records)
        stats["original"].update({
            "raw_boxes": original_count,
            "nms_boxes": original_count,
            "merged_boxes": original_count,
            "suppressed_duplicates": 0,
            "duplicate_rate": 0.0,
            "max_det_dropped": 0,
        })
        missing = [variant for variant in variants if variant != "original"]
        print(f"[predict] val crops: {len(records)} images, variants={missing}", flush=True)

    started = time.perf_counter()
    with torch.inference_mode():
        for index, record in enumerate(records):
            image = tiled.load_image(Path(record["path"]))
            original_raw: dict[str, np.ndarray] | None = record.get("original")
            for variant in missing:
                if variant == "roi" and original_raw is None:
                    raise RuntimeError("ROI requires the native original predictions")
                merged, merge_stats, extra = infer_and_merge(variant, image, original_raw, backend, device, args)
                record[variant] = merged
                for key in ("raw_boxes", "nms_boxes", "merged_boxes", "suppressed_duplicates", "max_det_dropped"):
                    stats[variant][key] += merge_stats[key]
                for key in ("roi_seed_count", "roi_crop_count"):
                    stats[variant][key] += extra[key]
                stats[variant]["images_with_roi"] += int(extra["roi_crop_count"] > 0)
            if (index + 1) % 50 == 0 or index + 1 == len(records):
                elapsed = time.perf_counter() - started
                print(f"[predict] val crops: {index + 1}/{len(records)} images, {elapsed:.1f}s", flush=True)

    for item in stats.values():
        raw_count = item["raw_boxes"]
        item["duplicate_rate"] = item["suppressed_duplicates"] / raw_count if raw_count else 0.0
        item["images_with_roi_rate"] = item["images_with_roi"] / len(records) if records else 0.0
    all_variants = cached_variants | set(variants)
    payload = {
        "metadata": {
            "inference_signature": signature,
            "native_signature": signature,
            "crop_signature": cropsig,
            "split": "val",
            "images": len(records),
            "variants": tuple(variant for variant in VARIANTS if variant in all_variants),
            "stats": stats,
        },
        "records": records,
    }
    tmp_path = cache_path.with_name(cache_path.name + ".tmp")
    with tmp_path.open("wb") as handle:
        pickle.dump(payload, handle, protocol=pickle.HIGHEST_PROTOCOL)
    tmp_path.replace(cache_path)
    return records, stats


def select_weak_classes(original: dict[str, Any], names: list[str]) -> list[str]:
    """Pre-declared diagnostic set: baseline AP50 < 0.60 with at least 2 GT boxes."""
    return [
        name for name in names
        if original["per_class"][name]["instances"] >= 2
        and original["per_class"][name]["ap50"] < 0.60
    ]


def focus_metrics(
    records: list[dict[str, Any]],
    variant: str,
    names: list[str],
    weak_classes: list[str],
) -> dict[str, Any]:
    metrics = evaluate_records(records, variant, names)
    weak = {name: metrics["per_class"][name] for name in weak_classes}
    macro = {
        key: float(np.mean([weak[name][key] for name in weak_classes])) if weak_classes else 0.0
        for key in ("ap50", "ap5095", "precision", "recall")
    }
    macro["instances"] = int(sum(weak[name]["instances"] for name in weak_classes))
    supported = [name for name in weak_classes if metrics["per_class"][name]["instances"] >= 5]
    supported_macro = {
        key: float(np.mean([metrics["per_class"][name][key] for name in supported])) if supported else 0.0
        for key in ("ap50", "precision", "recall")
    }
    supported_macro["instances"] = int(sum(metrics["per_class"][name]["instances"] for name in supported))
    return {
        "metrics": metrics,
        "weak_classes": weak,
        "weak_macro": macro,
        "supported_weak_classes": supported,
        "supported_weak_macro": supported_macro,
        "small_targets": tiled.small_target_metrics(records, variant),
        "classes_without_gt": [name for name in names if metrics["per_class"][name]["instances"] == 0],
        "low_sample_classes": [
            name for name in names if 0 < metrics["per_class"][name]["instances"] < 5
        ],
    }


def benchmark(
    variant: str,
    data: dict[str, Any],
    backend: AutoBackend,
    device: torch.device,
    args: argparse.Namespace,
) -> dict[str, Any]:
    paths = tiled.image_paths(data, "val")[:args.runtime_images]
    images = [tiled.load_image(path) for path in paths]
    times: list[float] = []
    cuda = device.type == "cuda"
    if cuda:
        torch.cuda.reset_peak_memory_stats()
    with torch.inference_mode():
        for index, image in enumerate(images):
            started = time.perf_counter()
            original_raw = None
            if variant == "roi":
                original_raw, _ = tiled.infer_variant("original", image, None, backend, device, args)
            infer_and_merge(variant, image, original_raw, backend, device, args)
            if cuda:
                torch.cuda.synchronize()
            elapsed = (time.perf_counter() - started) * 1000.0
            if index >= min(5, len(images)):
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
        "note": "Includes crop, letterbox, inference, coordinate restore and final NMS; excludes image decode",
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fmt(value: float | None, digits: int = 4) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def write_reports(
    out_dir: Path,
    args: argparse.Namespace,
    records: list[dict[str, Any]],
    variants: dict[str, dict[str, Any]],
    focused: dict[str, dict[str, Any]],
    runtime: dict[str, dict[str, Any]],
    prediction_stats: dict[str, dict[str, Any]],
    stability: dict[str, dict[str, Any]],
    weak_classes: list[str],
    selected: str,
    best_observed: str,
    worth_integrating: bool,
    control_delta: float,
) -> None:
    baseline = variants["original"]
    baseline_focus = focused["original"]
    baseline_runtime = runtime["original"]
    rows: list[dict[str, Any]] = []
    for variant in VARIANTS:
        item = variants[variant]
        focus = focused[variant]
        stats = prediction_stats[variant]
        timing = runtime[variant]
        delta = stability.get(variant, {}).get("delta", {})
        rows.append({
            "variant": variant,
            "label": VARIANT_LABELS[variant],
            "map50": item["map50"],
            "map5095": item["map5095"],
            "precision": item["precision"],
            "recall": item["recall"],
            "fixed025_precision": item["micro_precision_conf025"],
            "fixed025_recall": item["micro_recall_conf025"],
            "weak_macro_ap50": focus["weak_macro"]["ap50"],
            "weak_macro_recall": focus["weak_macro"]["recall"],
            "small_recall_iou05": focus["small_targets"]["recall"],
            "duplicate_rate": stats["duplicate_rate"],
            "raw_boxes": stats["raw_boxes"],
            "merged_boxes": stats["merged_boxes"],
            "p50_ms": timing["pipeline_ms_p50"],
            "p95_ms": timing["pipeline_ms_p95"],
            "mean_ms": timing["pipeline_ms_mean"],
            "latency_vs_original": (
                timing["pipeline_ms_p50"] / baseline_runtime["pipeline_ms_p50"]
                if timing["pipeline_ms_p50"] and baseline_runtime["pipeline_ms_p50"] else None
            ),
            "delta_map50": delta.get("map50"),
            "stable_val_gain": stability.get(variant, {}).get("stable"),
        })
    write_csv(out_dir / "val_results.csv", rows)
    tiled.write_per_class_csv(out_dir / "val_per_class.csv", list(variants["original"]["per_class"]), variants)

    weak_sorted = sorted(weak_classes, key=lambda name: baseline["per_class"][name]["ap50"])
    lines = [
        "# SAHI / 切块 / ROI — strict_v2 val 评估",
        "",
        f"- 数据：`{args.data}`；权重：`{args.weights}`。",
        f"- 仅使用 val：{len(records)} 张、{baseline['instances']} 个 GT、{baseline['classes']} 类；test 未读取、未运行。",
        f"- 用户给定严格基线 mAP@50={BASELINE_REFERENCE_MAP50:.7f}；本脚本全图控制组 mAP@50={baseline['map50']:.7f}，"
        f"差值={control_delta:+.7f}。",
        "- 全图控制组保留原生同类 NMS IoU=0.70；切块/ROI 在坐标还原后做同类全局 NMS IoU=0.50。"
        "所有方案 conf=0.001、max_det=300、90 类完全一致。",
        "- 切块为 20% 重叠、坐标还原后去重；ROI 由首轮 conf≥0.50 框外扩 1.50 倍、每图最多 32 个。",
        "",
        "## 主结果",
        "",
        "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 P/R | 弱类宏 AP50 | 小目标 R@0.5 | 重复框率 | p50 ms |",
        "| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for variant in VARIANTS:
        item = variants[variant]
        focus = focused[variant]
        stats = prediction_stats[variant]
        timing = runtime[variant]
        lines.append(
            f"| {VARIANT_LABELS[variant]} | {fmt(item['map50'])} | {fmt(item['map5095'])} "
            f"| {fmt(item['precision'])} | {fmt(item['recall'])} | "
            f"{fmt(item['micro_precision_conf025'])}/{fmt(item['micro_recall_conf025'])} | "
            f"{fmt(focus['weak_macro']['ap50'])} | {fmt(focus['small_targets']['recall'])} | "
            f"{fmt(stats['duplicate_rate'])} | {fmt(timing['pipeline_ms_p50'], 2)} |"
        )
    lines += [
        "",
        "Precision/Recall 为 Ultralytics 最大 F1 工作点；fixed-0.25 是 conf≥0.25、同类 NMS IoU=0.50 的微平均工作点。"
        "重复框率 = 跨 crop 原始框中被最终全局 NMS 抑制的比例；全图控制组已完成原生 NMS，因此记为 0。",
        "",
        "## 弱类重点",
        "",
        f"弱类口径：全图控制组 AP50<0.60 且 GT≥2，共 {len(weak_classes)} 类；下表按基线 AP50 升序展示前 12 类。",
        "",
        "| 类别 | GT | 全图 AP/P/R | 2x2 AP/P/R | 3x3 AP/P/R | ROI AP/P/R |",
        "| --- | ---: | --- | --- | --- | --- |",
    ]
    for name in weak_sorted[:12]:
        cells = []
        for variant in VARIANTS:
            item = focused[variant]["weak_classes"][name]
            cells.append(f"{fmt(item['ap50'])}/{fmt(item['precision'])}/{fmt(item['recall'])}")
        lines.append(f"| {name} | {baseline['per_class'][name]['instances']} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "| 方案 | 弱类宏 AP50 | 弱类宏 Recall | GT≥5 弱类宏 AP50 | 小目标 TP/FN | 小目标 Recall@0.5 |",
        "| --- | ---: | ---: | ---: | --- | ---: |",
    ]
    for variant in VARIANTS:
        focus = focused[variant]
        small = focus["small_targets"]
        lines.append(
            f"| {VARIANT_LABELS[variant]} | {fmt(focus['weak_macro']['ap50'])} | "
            f"{fmt(focus['weak_macro']['recall'])} | {fmt(focus['supported_weak_macro']['ap50'])} | "
            f"{small['tp']}/{small['fn']} | {fmt(small['recall'])} |"
        )
    lines += [
        "",
        "小目标定义为 GT 框面积≤32×32 像素；Recall@0.5 只检查小 GT 是否被命中，不等同于小目标 AP。"
        f"val 中 {len(baseline_focus['classes_without_gt'])} 类没有 GT，{len(baseline_focus['low_sample_classes'])} 类 GT<5，"
        "这些类的 AP/P/R 波动不能当作稳定证据。",
        "",
        "## 延迟与显存",
        "",
        f"val 前 {args.runtime_images} 图，warmup 5 图；包含裁剪、letterbox、推理、坐标还原和最终 NMS，不含图片解码。",
        "",
        "| 方案 | p50 ms | p95 ms | 平均 ms | 相对全图 | peak allocated MiB | peak reserved MiB |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for variant in VARIANTS:
        timing = runtime[variant]
        multiplier = (
            timing["pipeline_ms_p50"] / baseline_runtime["pipeline_ms_p50"]
            if timing["pipeline_ms_p50"] and baseline_runtime["pipeline_ms_p50"] else None
        )
        lines.append(
            f"| {VARIANT_LABELS[variant]} | {fmt(timing['pipeline_ms_p50'], 2)} | {fmt(timing['pipeline_ms_p95'], 2)} | "
            f"{fmt(timing['pipeline_ms_mean'], 2)} | {fmt(multiplier, 2)}x | "
            f"{fmt(timing['peak_allocated_mib'], 1)} | {fmt(timing['peak_reserved_mib'], 1)} |"
        )
    lines += [
        "",
        "## val 稳定门控",
        "",
        "候选需同时满足：ΔmAP50≥0.002、ΔRecall≥0.002、ΔPrecision≥-0.005、ΔmAP50:95≥-0.005、"
        "fixed-0.25 ΔRecall≥0、弱类宏 ΔAP50≥0、小目标 ΔRecall≥0，且两个按路径哈希固定的 val 半集"
        "ΔmAP50、ΔRecall、fixed-0.25 ΔRecall 均不为负。",
        "",
        "| 候选 | ΔmAP50 | ΔRecall | ΔPrecision | ΔmAP50:95 | 弱类宏 ΔAP50 | 小目标 ΔR | 半集0 ΔmAP50 | 半集1 ΔmAP50 | 通过 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for variant in ("tile2", "tile3", "roi"):
        item = stability[variant]
        delta = item["delta"]
        lines.append(
            f"| {VARIANT_LABELS[variant]} | {delta['map50']:+.4f} | {delta['recall']:+.4f} | "
            f"{delta['precision']:+.4f} | {delta['map5095']:+.4f} | {delta['weak_macro_ap50']:+.4f} | "
            f"{delta['small_recall']:+.4f} | {delta['half0_map50']:+.4f} | {delta['half1_map50']:+.4f} | "
            f"{'是' if item['stable'] else '否'} |"
        )
    lines += [
        "",
        "## 结论",
        "",
    ]
    if worth_integrating:
        gain = variants[selected]["map50"] - baseline["map50"]
        multiplier = (
            runtime[selected]["pipeline_ms_p50"] / baseline_runtime["pipeline_ms_p50"]
            if runtime[selected]["pipeline_ms_p50"] and baseline_runtime["pipeline_ms_p50"] else None
        )
        lines.append(
            f"**val 层面值得接入：{VARIANT_LABELS[selected]} 通过严格门控，ΔmAP50={gain:+.4f}，"
            f"p50 延迟约为全图的 {fmt(multiplier, 2)}x。**"
        )
    else:
        lines.append(
            f"**不值得接入：三个候选都没有通过严格 val 门控；保留全图 640。** "
            f"观察到的最高 mAP50 方案为 {VARIANT_LABELS[best_observed]}，但不能作为默认配置。"
        )
    lines += [
        "",
        f"选中方案：{VARIANT_LABELS[selected]}；最佳观察方案：{VARIANT_LABELS[best_observed]}。",
        "",
        "完整 90 类 AP/P/R 见 `val_per_class.csv`；机器可读结果见 `val_results.json`。",
        "",
        "## 风险",
        "",
        "- ROI 只能复核首轮已看见的高置信目标，无法救回完全漏掉的小目标；32 个 ROI 上限可能截断密集场景。",
        "- 切块会改变目标尺度和置信度分布，跨边界目标可能产生局部框；现有逐类阈值不能直接照搬。",
        "- 本机 RTX 5070 Laptop GPU 的延迟不能直接替代部署设备；val 选参仍有过拟合风险。",
        "- 未运行 test；这里只给 val 接入建议，不把 test 当作选参依据。",
        "",
    ]
    (out_dir / "val_results.md").write_text("\n".join(lines), encoding="utf-8")

    summary = [
        "# SAHI val 结论",
        "",
        ("**值得接入（val 稳定门控通过）。**" if worth_integrating else "**不值得接入；保留全图 640。**"),
        "",
        f"- 选中：{VARIANT_LABELS[selected]}；最佳观察：{VARIANT_LABELS[best_observed]}。",
        f"- 全图控制组 mAP50={baseline['map50']:.7f}，给定基线={BASELINE_REFERENCE_MAP50:.7f}，差值={control_delta:+.7f}。",
        f"- 弱类宏 AP50：全图 {baseline_focus['weak_macro']['ap50']:.4f} → {focused[selected]['weak_macro']['ap50']:.4f}。",
        f"- 小目标 Recall@0.5：全图 {baseline_focus['small_targets']['recall']:.4f} → {focused[selected]['small_targets']['recall']:.4f}。",
        f"- p50：全图 {fmt(baseline_runtime['pipeline_ms_p50'], 2)} ms → {fmt(runtime[selected]['pipeline_ms_p50'], 2)} ms。",
        "- test 未运行；完整证据见 `val_results.md`、`val_results.csv`、`val_per_class.csv`。",
        "",
    ]
    (out_dir / "summary.md").write_text("\n".join(summary), encoding="utf-8")


def self_test() -> None:
    tiled.self_test()
    prediction = torch.tensor([[100.0, 200.0, 200.0, 300.0, 0.9, 0.0]])
    mapped = tiled.map_prediction(
        prediction,
        {"scale": 3.2, "left": 0.0, "top": 160.0},
        (10, 20),
        (100, 200),
    )
    expected = np.array([41.25, 32.5, 72.5, 63.75], dtype=np.float32)
    assert np.allclose(mapped["bboxes"][0], expected), mapped["bboxes"]
    pred = {
        "bboxes": np.array([[0, 0, 10, 10], [0, 0, 10, 10], [20, 20, 30, 30]], dtype=np.float32),
        "conf": np.array([0.9, 0.8, 0.7], dtype=np.float32),
        "cls": np.array([0, 0, 1], dtype=np.int64),
    }
    merged = tiled.fast_nms(pred, 0.001, 0.5)
    assert len(merged["conf"]) == 2
    print("sahi self-test: OK")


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
    if not 0.0 <= args.tile_overlap < 1.0 or args.roi_expand < 1.0 or args.roi_max <= 0:
        raise ValueError("Invalid tile/ROI configuration")
    if args.limit < 0 or args.runtime_images <= 0 or args.infer_batch <= 0 or args.batch <= 0 or args.workers < 0:
        raise ValueError("limit must be >=0; sizes must be positive and workers must be >=0")
    if str(args.device).isdigit() and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but unavailable; use --device cpu")

    args.out = args.out.resolve()
    args.data = args.data.resolve()
    args.weights = args.weights.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    args.variants = tuple(dict.fromkeys(args.variants))
    args.iou = args.base_iou
    data = resolve_dataset(args.data)
    names = names_list(data["names"])
    if len(names) != 90:
        raise ValueError(f"Expected the unified 90-class namespace, got {len(names)}")
    tiled.verify_model_names(args.weights, names)
    weights_hash = sha256_file(args.weights)
    signature = inference_signature(args, data, weights_hash)
    cropsig = crop_signature(args, data, weights_hash)
    device = normalized_device(args.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA device requested but unavailable")

    metadata: dict[str, Any] = {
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
        "weights": str(args.weights),
        "weights_sha256": weights_hash,
        "classes": len(names),
        "split": "val",
        "test_used": False,
        "images_requested": args.limit or "all",
        "variants": args.variants,
        "imgsz": args.imgsz,
        "conf": args.conf,
        "base_iou": args.base_iou,
        "global_nms_iou": args.global_nms_iou,
        "original_policy": "Ultralytics native rect val validator; NMS IoU=base_iou; no second global NMS",
        "max_det": args.max_det,
        "batch": args.batch,
        "infer_batch": args.infer_batch,
        "tile_overlap": args.tile_overlap,
        "roi_conf": args.roi_conf,
        "roi_expand": args.roi_expand,
        "roi_max": args.roi_max,
        "fixed_conf": FIXED_CONF,
        "fixed_nms_iou": FIXED_NMS_IOU,
        "small_area_px2": tiled.SMALL_AREA,
        "baseline_reference_map50": BASELINE_REFERENCE_MAP50,
        "inference_signature": signature,
        "crop_signature": cropsig,
        "model_download": "disabled; weights must exist locally",
    }
    write_json(args.out / "run_metadata.json", metadata)

    print("[model] loading local checkpoint", flush=True)
    backend = AutoBackend(str(args.weights), device=device, fp16=False, verbose=False)
    backend.warmup()
    validator = build_validator(
        data, "val", args.out / "_work" / "val", args,
        dict(enumerate(names)), args.batch,
    )
    validator.device = device
    records, prediction_stats = predict_val(
        data, args.variants, backend, device, args, validator, signature, cropsig, args.out
    )
    variants = {variant: evaluate_records(records, variant, names) for variant in VARIANTS if variant in args.variants}
    if "original" not in variants:
        raise RuntimeError("The full-image original control is required")
    weak_classes = select_weak_classes(variants["original"], names)
    focused = {
        variant: focus_metrics(records, variant, names, weak_classes)
        for variant in VARIANTS if variant in args.variants
    }
    metadata["weak_classes"] = weak_classes
    metadata["weak_class_rule"] = "original AP50 < 0.60 and instances >= 2"

    baseline_halves = {
        half: compact(evaluate_records([record for record in records if record["fold"] == int(half[-1])], "original", names))
        for half in ("half0", "half1")
    }
    stability: dict[str, dict[str, Any]] = {}
    for variant in ("tile2", "tile3", "roi"):
        if variant not in args.variants:
            continue
        halves = {
            half: compact(evaluate_records([record for record in records if record["fold"] == int(half[-1])], variant, names))
            for half in ("half0", "half1")
        }
        stable, delta = tiled.stability_check(
            variants[variant], variants["original"], halves, baseline_halves,
            focused[variant], focused["original"],
        )
        stability[variant] = {"stable": stable, "delta": delta, "halves": halves}
    stable_variants = [variant for variant in stability if stability[variant]["stable"]]
    candidates = [variant for variant in ("tile2", "tile3", "roi") if variant in variants]
    best_observed = max(candidates, key=lambda variant: variants[variant]["map50"]) if candidates else "original"

    if args.skip_runtime:
        runtime = {
            variant: {
                "pipeline_ms_p50": None, "pipeline_ms_p95": None, "pipeline_ms_mean": None,
                "peak_allocated_mib": None, "peak_reserved_mib": None,
            }
            for variant in VARIANTS if variant in args.variants
        }
    else:
        runtime = {variant: benchmark(variant, data, backend, device, args) for variant in args.variants}
    # Lower latency is only a final tie-break after the val metrics and focus gates.
    if stable_variants:
        selected = max(
            stable_variants,
            key=lambda variant: (
                variants[variant]["map50"],
                focused[variant]["weak_macro"]["ap50"],
                focused[variant]["small_targets"]["recall"],
                -(runtime[variant]["pipeline_ms_p50"] or 0.0),
            ),
        )
        best_observed = selected
    else:
        selected = "original"
    write_json(args.out / "runtime.json", runtime)

    control_delta = variants["original"]["map50"] - BASELINE_REFERENCE_MAP50
    worth_integrating = bool(stable_variants)
    result = {
        "split": "val",
        "test_used": False,
        "images": len(records),
        "inference_signature": signature,
        "baseline_reference_map50": BASELINE_REFERENCE_MAP50,
        "control_map50": variants["original"]["map50"],
        "control_delta_map50": control_delta,
        "control_matches_reference": abs(control_delta) <= 0.001,
        "variants": variants,
        "focused": focused,
        "baseline_halves": baseline_halves,
        "stability": stability,
        "selected": selected,
        "best_observed": best_observed,
        "stable_val_gain": worth_integrating,
        "worth_integrating": worth_integrating,
        "runtime": runtime,
        "prediction_stats": prediction_stats,
    }
    write_json(args.out / "val_results.json", result)
    if set(args.variants) == set(VARIANTS):
        write_reports(
            args.out, args, records, variants, focused, runtime, prediction_stats,
            stability, weak_classes, selected, best_observed, worth_integrating, control_delta,
        )
    else:
        print("[done] partial variant run; markdown report requires all four variants", flush=True)

    metadata.update({
        "finished_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "images": len(records),
        "selected": selected,
        "best_observed": best_observed,
        "stable_val_gain": worth_integrating,
        "worth_integrating": worth_integrating,
        "control_delta_map50": control_delta,
        "control_matches_reference": abs(control_delta) <= 0.001,
    })
    write_json(args.out / "run_metadata.json", metadata)
    del backend, validator
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    print(f"[done] selected={selected}, stable_val_gain={worth_integrating}, control_delta={control_delta:+.7f}", flush=True)
    print(f"[done] results: {args.out}", flush=True)


if __name__ == "__main__":
    main()
