"""在独立 test 上固定比较默认 0.25 与当前逐类阈值的运行时表现。

本脚本不扫描、不推荐、不调整阈值；只做一次闸门评估：
- 运行时微平均 F1 必须提升；
- 运行时微平均 Recall 下降不得超过 1pp。

传 ``--apply-gate`` 时，闸门失败会把 thresholds.json 回滚为默认 0.25。
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
for _path in (PROJECT_ROOT / "scripts", PROJECT_ROOT / "src"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import calibrate_yolo_thresholds as cal  # noqa: E402
from lab_yolo import LabYoloDetector  # noqa: E402

DEFAULT_THRESHOLD = 0.25
MIN_CONF = 0.05
NMS_IOU = 0.7
RUNTIME_NMS_IOU = 0.5
MATCH_IOU = 0.5
IMGSZ = 640
RECALL_DROP_LIMIT = 0.01


def resolve_test_dataset(data_yaml: Path) -> Dict[str, Any]:
    dataset = cal.resolve_dataset_paths(data_yaml)
    test = dataset["test"]
    if test is None or not test.is_dir():
        raise FileNotFoundError(f"test 目录不存在：{test}")
    for split in ("train", "val"):
        other = dataset[split]
        if other is not None and other.resolve() == test.resolve():
            raise ValueError(f"test 不能与 {split} 使用同一路径：{test}")
    if test.parent.name == "images":
        labels = test.parent.parent / "labels" / test.name
    else:
        labels = data_yaml.parent / "labels" / test.name
    return {**dataset, "labels": labels}


def _percentile(values: Sequence[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def _sync_cuda(device: str) -> None:
    import torch

    if str(device).lower() != "cpu" and torch.cuda.is_available():
        torch.cuda.synchronize()


def collect_test_records(args: argparse.Namespace, dataset: Mapping[str, Any]) -> Tuple[List[cal.ImageRecord], Dict[str, Any]]:
    from ultralytics import YOLO

    images = cal.list_images(dataset["test"])
    if not images:
        raise ValueError("test 没有图像")

    model = YOLO(str(args.weights))
    names = dataset["names"]
    model_names = {int(key): str(value) for key, value in model.names.items()}
    if model_names != dict(enumerate(names)):
        raise ValueError("权重类别与 data.yaml names 不一致")

    predict_kwargs = {
        "imgsz": IMGSZ,
        "conf": MIN_CONF,
        "iou": NMS_IOU,
        "device": args.device,
        "verbose": False,
    }
    _sync_cuda(args.device)
    model.predict([str(path) for path in images[:min(4, len(images))]], **predict_kwargs)
    _sync_cuda(args.device)

    records: List[cal.ImageRecord] = []
    batch_ms: List[float] = []
    for offset in range(0, len(images), args.batch):
        batch = images[offset:offset + args.batch]
        _sync_cuda(args.device)
        started = time.perf_counter()
        results = model.predict([str(path) for path in batch], **predict_kwargs)
        _sync_cuda(args.device)
        batch_ms.append((time.perf_counter() - started) * 1000)
        if len(results) != len(batch):
            raise RuntimeError(f"预测数量不匹配：{len(results)} != {len(batch)}")
        for image, result in zip(batch, results):
            shape = (int(result.orig_shape[0]), int(result.orig_shape[1]))
            targets = cal.load_targets(dataset["labels"] / f"{image.stem}.txt", shape, len(names))
            predictions = cal._result_predictions(result, len(names))
            records.append(cal.ImageRecord(image, shape, targets, predictions))
        print(f"test 推理 {min(offset + args.batch, len(images))}/{len(images)}", file=sys.stderr)

    try:
        import torch
        import ultralytics

        gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() and str(args.device).lower() != "cpu" else None
        versions = {"torch": torch.__version__, "ultralytics": ultralytics.__version__}
    except ImportError:
        gpu_name = None
        versions = {}
    total_ms = sum(batch_ms)
    latency = {
        "device": args.device,
        "gpu": gpu_name,
        "versions": versions,
        "imgsz": IMGSZ,
        "batch_size": args.batch,
        "image_count": len(images),
        "total_inference_ms": round(total_ms, 3),
        "avg_inference_ms_per_image": round(total_ms / len(images), 3),
        "batch_ms_p50": round(_percentile(batch_ms, 0.50), 3),
        "batch_ms_p95": round(_percentile(batch_ms, 0.95), 3),
        "throughput_images_per_s": round(len(images) / (total_ms / 1000), 3),
        "note": "耗时包含 CUDA 同步，仅覆盖 YOLO 推理，不含阈值后处理。",
    }
    return records, latency


def runtime_metrics(
    records: Sequence[cal.ImageRecord],
    names: Sequence[str],
    weights: Path,
    thresholds_path: Path,
) -> Dict[str, Any]:
    detector = LabYoloDetector(
        weights,
        conf=DEFAULT_THRESHOLD,
        thresholds_path=thresholds_path,
        overrides={},
        review_queue=False,
        nms=True,
        nms_iou=RUNTIME_NMS_IOU,
    )
    name_to_id = {name: index for index, name in enumerate(names)}
    runtime_records: List[cal.ImageRecord] = []
    for record in records:
        detections = [
            {
                "label": names[prediction.cls_id],
                "confidence": prediction.confidence,
                "bbox_xyxy": list(prediction.bbox),
                "source": "yolo",
            }
            for prediction in record.predictions
        ]
        final = detector._postprocess(detections, record.path)
        predictions = [
            cal.Prediction(name_to_id[row["label"]], float(row["confidence"]), tuple(row["bbox_xyxy"]))
            for row in final
        ]
        runtime_records.append(cal.ImageRecord(record.path, record.shape, record.targets, predictions))
    matched, gt_counts = cal.match_predictions(runtime_records)
    metrics = cal.evaluate_thresholds(matched, gt_counts, names, {}, default=0.0)
    return {"metrics": metrics, "gt_counts": gt_counts}


def _delta(before: Any, after: Any) -> Optional[float]:
    if before is None or after is None:
        return None
    return round(float(after) - float(before), 6)


def per_class_rows(
    names: Sequence[str],
    gt_counts: Mapping[int, int],
    baseline: Mapping[str, Any],
    candidate: Mapping[str, Any],
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for cls_id, name in enumerate(names):
        before = baseline["per_class"][name]
        after = candidate["per_class"][name]
        rows.append({
            "class": name,
            "gt_count": int(gt_counts.get(cls_id, 0)),
            "baseline_pred_count": before["tp"] + before["fp"],
            "candidate_pred_count": after["tp"] + after["fp"],
            "baseline": before,
            "candidate": after,
            "delta": {
                key: _delta(before.get(key), after.get(key))
                for key in ("precision", "recall", "f1", "ap50")
            },
        })
    return rows


def gate_decision(baseline: Mapping[str, Any], candidate: Mapping[str, Any]) -> Dict[str, Any]:
    f1_gain = float(candidate["f1"]) - float(baseline["f1"])
    recall_delta = float(candidate["recall"]) - float(baseline["recall"])
    passed = f1_gain > 1e-12 and recall_delta + 1e-12 >= -RECALL_DROP_LIMIT
    if passed:
        reason = f"test F1 提升 {f1_gain:.6f}，Recall 变化 {recall_delta:+.6f}，闸门通过"
    else:
        reason = (
            f"test F1 变化 {f1_gain:+.6f}，Recall 变化 {recall_delta:+.6f}；"
            f"要求 F1 提升且 Recall 下降≤{RECALL_DROP_LIMIT:.2f}"
        )
    return {
        "passed": passed,
        "f1_gain": round(f1_gain, 6),
        "recall_delta": round(recall_delta, 6),
        "recall_drop_limit": RECALL_DROP_LIMIT,
        "reason": reason,
    }


def _read_candidate(path: Path) -> Dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("阈值文件必须是 JSON 对象")
    if float(payload.get("default", DEFAULT_THRESHOLD)) != DEFAULT_THRESHOLD:
        raise ValueError("当前阈值文件 default 不是 0.25，拒绝在 test 上比较")
    if not isinstance(payload.get("classes"), dict):
        raise ValueError("当前阈值文件缺少 classes 对象")
    return payload


def run(args: argparse.Namespace) -> Dict[str, Any]:
    if args.batch <= 0:
        raise ValueError("batch 必须为正数")
    weights = Path(args.weights)
    thresholds_path = Path(args.thresholds)
    if not weights.is_file():
        raise FileNotFoundError(f"权重不存在：{weights}")
    candidate_payload = _read_candidate(thresholds_path)
    dataset = resolve_test_dataset(Path(args.data))
    names: Sequence[str] = dataset["names"]

    records, latency = collect_test_records(args, dataset)
    with tempfile.TemporaryDirectory() as temporary:
        baseline_path = Path(temporary) / "baseline.thresholds.json"
        baseline_path.write_text(
            json.dumps({"default": DEFAULT_THRESHOLD, "classes": {}}),
            encoding="utf-8",
        )
        baseline_result = runtime_metrics(records, names, weights, baseline_path)
        candidate_result = runtime_metrics(records, names, weights, thresholds_path)

    baseline = baseline_result["metrics"]
    candidate = candidate_result["metrics"]
    gate = gate_decision(baseline, candidate)
    action = "kept"
    if not gate["passed"] and args.apply_gate:
        cal._write_thresholds(thresholds_path, {})
        action = "rolled_back"
    elif not gate["passed"]:
        action = "would_rollback"

    report: Dict[str, Any] = {
        "status": action,
        "gate": gate,
        "action": action,
        "test_used_for_tuning": False,
        "dataset": {
            "data": str(Path(args.data).resolve()),
            "test": str(dataset["test"].resolve()),
            "labels": str(dataset["labels"].resolve()),
            "image_count": len(records),
            "ground_truth_count": sum(baseline_result["gt_counts"].values()),
            "classes_with_gt": len(baseline_result["gt_counts"]),
        },
        "config": {
            "weights": str(weights.resolve()),
            "thresholds": str(thresholds_path.resolve()),
            "default_threshold": DEFAULT_THRESHOLD,
            "runtime_nms_iou": RUNTIME_NMS_IOU,
            "match_iou": MATCH_IOU,
            "hard_overrides": {},
            "review_queue": False,
            "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        },
        "candidate_thresholds_before_gate": candidate_payload,
        "baseline": {key: value for key, value in baseline.items() if key != "per_class"},
        "candidate": {key: value for key, value in candidate.items() if key != "per_class"},
        "delta": {
            key: _delta(baseline.get(key), candidate.get(key))
            for key in ("precision", "recall", "f1", "map50", "macro_f1")
        },
        "latency": latency,
        "per_class": per_class_rows(names, baseline_result["gt_counts"], baseline, candidate),
        "notes": [
            "默认组固定为 0.25；候选组固定为读取时的 thresholds.json，没有扫描或调参。",
            "两组使用同一批 conf>=0.05 的 YOLO 预测，再分别应用 LabYoloDetector 运行时后处理。",
            "AP@50 在运行时最终检测上计算，可能受同类 NMS 与 generic vessel 抑制影响。",
        ],
    }
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="独立 test 上固定比较 YOLO 阈值，不调参")
    parser.add_argument("--data", type=Path, required=True, help="数据集 data.yaml")
    parser.add_argument("--weights", type=Path, default=PROJECT_ROOT / "models" / "lab_items_yolo.pt")
    parser.add_argument("--thresholds", type=Path, default=PROJECT_ROOT / "models" / "lab_items_yolo.thresholds.json")
    parser.add_argument("--device", default="0", help="默认 GPU 0；无 GPU 时显式传 cpu")
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--report", type=Path, default=None, help="可选 JSON 报告路径")
    parser.add_argument("--apply-gate", action="store_true", help="闸门失败时回滚 thresholds.json")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = run(args)
    except (ValueError, FileNotFoundError, RuntimeError, ImportError) as exc:
        print(f"test 评估中止：{exc}", file=sys.stderr)
        return 2
    output = json.dumps(report, ensure_ascii=False, indent=2)
    print(output)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(output + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
