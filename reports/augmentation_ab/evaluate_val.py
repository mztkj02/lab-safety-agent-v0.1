#!/usr/bin/env python3
"""Evaluate one YOLO checkpoint and save per-class AP/P/R plus confusion counts.

Val is the default. Test requires the explicit --allow-test flag and must only be
used after the pre-declared stable-val gate in AB_PLAN.md has passed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import torch
from ultralytics.nn.autobackend import AutoBackend
from ultralytics.utils import ops

PROJECT = Path(__file__).resolve().parents[2]
for path in (PROJECT / "scripts", PROJECT / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from evaluate_yolo_ensemble import (  # noqa: E402
    build_validator,
    compact,
    evaluate_records,
    names_list,
    numpy_nms,
    pred_to_numpy,
    resolve_dataset,
    sha256_file,
    write_json,
)

SIMILAR_PAIRS = (
    ("sand_core_funnel", "buchner_funnel"),
    ("sand_core_funnel", "funnel"),
    ("sand_core_funnel", "vessel"),
    ("narrow_mouth_bottle", "reagent_bottle"),
    ("narrow_mouth_bottle", "dropper_bottle"),
    ("narrow_mouth_bottle", "vessel"),
    ("spatula", "glass_rod"),
    ("spatula", "vessel"),
    ("pear_shaped_separatory_funnel", "separatory_funnel"),
    ("pear_shaped_separatory_funnel", "vessel"),
    ("centrifuge_tube", "test_tube"),
    ("centrifuge_tube", "vessel"),
    ("culture_dish", "evaporating_dish"),
    ("culture_dish", "vessel"),
    ("dropper", "pipette"),
    ("dropper", "vessel"),
)


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def iou_matrix(boxes: np.ndarray, targets: np.ndarray) -> np.ndarray:
    if not len(boxes) or not len(targets):
        return np.zeros((len(boxes), len(targets)), dtype=np.float32)
    left = np.maximum(boxes[:, None, 0], targets[None, :, 0])
    top = np.maximum(boxes[:, None, 1], targets[None, :, 1])
    right = np.minimum(boxes[:, None, 2], targets[None, :, 2])
    bottom = np.minimum(boxes[:, None, 3], targets[None, :, 3])
    intersection = np.maximum(0, right - left) * np.maximum(0, bottom - top)
    box_area = np.maximum(0, boxes[:, 2] - boxes[:, 0]) * np.maximum(0, boxes[:, 3] - boxes[:, 1])
    target_area = np.maximum(0, targets[:, 2] - targets[:, 0]) * np.maximum(0, targets[:, 3] - targets[:, 1])
    union = box_area[:, None] + target_area[None, :] - intersection
    return np.where(union > 0, intersection / union, 0).astype(np.float32)


def predict_records(split: str, data: dict[str, Any], args: argparse.Namespace, out: Path) -> list[dict[str, Any]]:
    backend = AutoBackend(str(args.model), device=args.device, fp16=False, verbose=False)
    try:
        validator = build_validator(data, split, out / "_work" / split, args, backend.names, args.batch)
        records: list[dict[str, Any]] = []
        with torch.inference_mode():
            for batch in validator.dataloader:
                batch = validator.preprocess(batch)
                validator.end2end = getattr(backend, "end2end", False)
                outputs = validator.postprocess(backend(batch["img"]))
                for index, pred in enumerate(outputs):
                    info = validator._prepare_batch(index, batch)
                    target_boxes = info["bboxes"].clone()
                    if len(target_boxes):
                        target_boxes = ops.scale_boxes(info["imgsz"], target_boxes, info["ori_shape"], info["ratio_pad"])
                    image_path = Path(info["im_file"])
                    records.append({
                        "path": str(image_path),
                        "relpath": image_path.resolve().relative_to(data["path"].resolve()).as_posix(),
                        "shape": tuple(int(value) for value in info["ori_shape"]),
                        "target": {
                            "bboxes": target_boxes.detach().float().cpu().numpy(),
                            "cls": info["cls"].detach().long().cpu().numpy(),
                        },
                        "m": pred_to_numpy(validator.scale_preds(pred, info)),
                    })
        return records
    finally:
        del backend
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


def confusion_counts(records: list[dict[str, Any]], class_count: int, conf: float = 0.25, iou_threshold: float = 0.5) -> np.ndarray:
    matrix = np.zeros((class_count + 1, class_count + 1), dtype=np.int64)
    for record in records:
        pred = numpy_nms(record["m"], conf, 0.5)
        target_boxes = record["target"]["bboxes"]
        target_classes = record["target"]["cls"].astype(np.int64)
        used_targets: set[int] = set()
        used_predictions: set[int] = set()
        overlaps = iou_matrix(pred["bboxes"], target_boxes)
        for pred_index, pred_class in enumerate(pred["cls"].astype(np.int64)):
            candidates = [
                target_index
                for target_index, target_class in enumerate(target_classes)
                if target_index not in used_targets and target_class == pred_class and overlaps[pred_index, target_index] >= iou_threshold
            ]
            if candidates:
                target_index = max(candidates, key=lambda index: overlaps[pred_index, index])
                used_targets.add(target_index)
                used_predictions.add(pred_index)
                matrix[pred_class, pred_class] += 1
        for pred_index, pred_class in enumerate(pred["cls"].astype(np.int64)):
            if pred_index in used_predictions:
                continue
            candidates = [
                target_index
                for target_index in range(len(target_classes))
                if target_index not in used_targets and overlaps[pred_index, target_index] >= iou_threshold
            ]
            if candidates:
                target_index = max(candidates, key=lambda index: overlaps[pred_index, index])
                used_targets.add(target_index)
                matrix[target_classes[target_index], pred_class] += 1
            else:
                matrix[class_count, pred_class] += 1
        for target_index, target_class in enumerate(target_classes):
            if target_index not in used_targets:
                matrix[target_class, class_count] += 1
    return matrix


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--split", choices=("val", "test"), default="val")
    parser.add_argument("--allow-test", action="store_true", help="required only when --split test is explicitly requested")
    parser.add_argument("--device", default="0")
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--conf", type=float, default=0.001)
    parser.add_argument("--iou", type=float, default=0.7)
    parser.add_argument("--max-det", type=int, default=300)
    args = parser.parse_args()
    if args.split == "test" and not args.allow_test:
        parser.error("test evaluation requires --allow-test after the stable-val gate passes")
    if not args.model.is_file() or not args.data.is_file():
        parser.error("model and data must exist")

    args.out.mkdir(parents=True, exist_ok=True)
    data = resolve_dataset(args.data)
    names = names_list(data["names"])
    records = predict_records(args.split, data, args, args.out)
    metrics = evaluate_records(records, "m", names)
    write_json(args.out / f"{args.split}_metrics.json", metrics)
    fold_records: dict[int, list[dict[str, Any]]] = {0: [], 1: []}
    for record in records:
        fold = int(hashlib.sha256(record["relpath"].encode("utf-8")).hexdigest()[:8], 16) % 2
        fold_records[fold].append(record)
    stability = {
        "full": compact(metrics),
        "half0": compact(evaluate_records(fold_records[0], "m", names)),
        "half1": compact(evaluate_records(fold_records[1], "m", names)),
        "fold_rule": "int(SHA256(relative_path)[:8], 16) % 2",
    }
    write_json(args.out / f"{args.split}_stability.json", stability)
    per_class = []
    for name in names:
        row = {"class": name, **metrics["per_class"][name]}
        per_class.append(row)
    write_csv(args.out / f"{args.split}_per_class.csv", per_class, list(per_class[0]))

    matrix = confusion_counts(records, len(names))
    count_rows = []
    for target_index in range(len(names) + 1):
        for pred_index in range(len(names) + 1):
            count = int(matrix[target_index, pred_index])
            if count:
                count_rows.append({
                    "target_class": names[target_index] if target_index < len(names) else "background",
                    "predicted_class": names[pred_index] if pred_index < len(names) else "background",
                    "count": count,
                })
    write_csv(args.out / f"{args.split}_confusion_counts.csv", count_rows, ["target_class", "predicted_class", "count"])
    name_to_id = {name: index for index, name in enumerate(names)}
    similar_rows = []
    for left, right in SIMILAR_PAIRS:
        for target, predicted in ((left, right), (right, left)):
            if target not in name_to_id or predicted not in name_to_id:
                continue
            similar_rows.append({
                "target_class": target,
                "predicted_class": predicted,
                "count": int(matrix[name_to_id[target], name_to_id[predicted]]),
            })
    write_csv(args.out / f"{args.split}_similar_class_confusion.csv", similar_rows, ["target_class", "predicted_class", "count"])
    metadata = {
        "model": str(args.model.resolve()),
        "model_sha256": sha256_file(args.model),
        "data": str(args.data.resolve()),
        "data_sha256": sha256_file(args.data),
        "split": args.split,
        "images": len(records),
        "config": {
            "imgsz": args.imgsz,
            "batch": args.batch,
            "device": args.device,
            "workers": args.workers,
            "conf": args.conf,
            "iou": args.iou,
            "max_det": args.max_det,
            "operating_conf_for_confusion": 0.25,
            "operating_nms_iou_for_confusion": 0.5,
            "match_iou_for_confusion": 0.5,
        },
        "test_gate_acknowledged": args.allow_test,
        "training_started": False,
    }
    write_json(args.out / f"{args.split}_run_metadata.json", metadata)
    print(json.dumps({key: metrics[key] for key in ("images", "instances", "map50", "map5095", "precision", "recall")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
