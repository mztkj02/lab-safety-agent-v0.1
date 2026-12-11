"""轻量微调实验室 YOLO，并在固定独立 test 上执行晋升闸门。

用法：
    python scripts/finetune_lab_yolo.py --data data/yolo_corrections/data.yaml \
        --weights models/lab_items_yolo.pt --test-data data/lab_yolo_test.yaml \
        --epochs 10 --batch 8 --freeze 10 --out models/lab_yolo_candidate

安全边界：
- 默认 CPU；本脚本只是骨架，不在导入时训练。
- 旧权重只读，候选权重写到 --out；指标不下降才写 PROMOTED 和 promoted.pt。
- 任一关键指标下降或缺失，写 rejected.json，保留 --weights 作为回滚版本。
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[1]
METRIC_KEYS = ("map50_95", "map50", "precision", "recall")


def _yaml_value(text: str, key: str) -> str:
    match = re.search(rf"(?m)^{re.escape(key)}\s*:\s*(.+?)\s*$", text)
    return match.group(1).strip().strip("'\"") if match else ""


def _resolve_split(data_yaml: Path, split: str) -> Optional[Path]:
    text = data_yaml.read_text(encoding="utf-8")
    value = _yaml_value(text, split)
    if not value:
        return None
    root_value = _yaml_value(text, "path") or "."
    root = Path(root_value)
    if not root.is_absolute():
        root = data_yaml.parent / root
    path = Path(value)
    return path if path.is_absolute() else root / path


def resolve_test_data(data_yaml: Path, test_data: Optional[Path] = None) -> Path:
    """返回供 ``YOLO.val(split="test")`` 使用的 YAML，并校验 test 目录独立。"""
    data_yaml = Path(data_yaml)
    if not data_yaml.is_file():
        raise FileNotFoundError(f"训练数据 YAML 不存在：{data_yaml}")
    eval_yaml = Path(test_data) if test_data is not None else data_yaml
    if not eval_yaml.is_file():
        raise FileNotFoundError(f"独立 test YAML 不存在：{eval_yaml}")
    test_split = _resolve_split(eval_yaml, "test")
    if test_split is None:
        raise ValueError(f"独立 test YAML 必须设置 test:：{eval_yaml}")
    if not test_split.exists():
        raise FileNotFoundError(f"独立 test 不存在：{test_split}")
    test_resolved = test_split.resolve()
    for split in ("train", "val"):
        path = _resolve_split(data_yaml, split)
        if path is not None and path.resolve() == test_resolved:
            raise ValueError(f"独立 test 不能与 {split} 使用同一路径：{test_split}")
    return eval_yaml


def extract_metrics(results: Any) -> Dict[str, Optional[float]]:
    box = getattr(results, "box", None)
    result_dict = getattr(results, "results_dict", {}) or {}

    def read(attr: str, keys: Sequence[str]) -> Optional[float]:
        value = getattr(box, attr, None) if box is not None else None
        if value is None:
            for key in keys:
                if key in result_dict:
                    value = result_dict[key]
                    break
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    return {
        "map50_95": read("map", ("metrics/mAP50-95(B)",)),
        "map50": read("map50", ("metrics/mAP50(B)",)),
        "precision": read("mp", ("metrics/precision(B)",)),
        "recall": read("mr", ("metrics/recall(B)",)),
    }


def metrics_not_declined(
    before: Mapping[str, Optional[float]],
    after: Mapping[str, Optional[float]],
    tolerance: float = 1e-9,
) -> Tuple[bool, str]:
    """mAP、precision、recall 任一下降或缺失都拒绝晋升。"""
    for key in METRIC_KEYS:
        old = before.get(key)
        new = after.get(key)
        if old is None or new is None:
            return False, f"指标缺失：{key}"
        if float(new) + tolerance < float(old):
            return False, f"{key} 下降：{float(old):.6f} -> {float(new):.6f}"
    return True, "关键指标均未下降"


def evaluate_model(weights: Path, test_data: Path, device: str, imgsz: int) -> Dict[str, Optional[float]]:
    from ultralytics import YOLO  # type: ignore

    results = YOLO(str(weights)).val(
        data=str(test_data),
        split="test",
        device=device,
        imgsz=imgsz,
        plots=False,
        verbose=False,
    )
    return extract_metrics(results)


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def run_finetune(args: argparse.Namespace) -> Dict[str, Any]:
    data = Path(args.data)
    weights = Path(args.weights)
    out = Path(args.out)
    if not data.is_file():
        raise FileNotFoundError(f"训练数据 YAML 不存在：{data}")
    if not weights.is_file():
        raise FileNotFoundError(f"旧权重不存在：{weights}")
    if args.epochs <= 0 or args.batch <= 0 or args.freeze < 0:
        raise ValueError("epochs/batch 必须为正数，freeze 不能为负数")

    test_data = resolve_test_data(data, Path(args.test_data) if args.test_data else None)
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "PROMOTED"
    for stale in (marker, out / "promoted.pt", out / "promoted.json", out / "rejected.json"):
        stale.unlink(missing_ok=True)

    from ultralytics import YOLO  # type: ignore

    baseline = evaluate_model(weights, test_data, args.device, args.imgsz)
    candidate_root = out / "candidate"
    model = YOLO(str(weights))
    results = model.train(
        data=str(data),
        epochs=args.epochs,
        batch=args.batch,
        freeze=args.freeze,
        imgsz=args.imgsz,
        device=args.device,
        project=str(candidate_root),
        name="run",
        exist_ok=True,
        workers=args.workers,
        plots=False,
        verbose=True,
    )
    save_dir = Path(getattr(results, "save_dir", candidate_root / "run"))
    candidate_weights = save_dir / "weights" / "best.pt"
    if not candidate_weights.is_file():
        raise FileNotFoundError(f"训练未产生 best.pt：{candidate_weights}")

    candidate = evaluate_model(candidate_weights, test_data, args.device, args.imgsz)
    accepted, reason = metrics_not_declined(baseline, candidate)
    report: Dict[str, Any] = {
        "status": "promoted" if accepted else "rejected",
        "accepted": accepted,
        "reason": reason,
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "old_weights": str(weights),
        "candidate_weights": str(candidate_weights),
        "test_data": str(test_data),
        "data": str(data),
        "config": {
            "epochs": args.epochs,
            "batch": args.batch,
            "freeze": args.freeze,
            "device": args.device,
            "imgsz": args.imgsz,
        },
        "baseline": baseline,
        "candidate": candidate,
        "delta": {
            key: (candidate[key] - baseline[key])
            if candidate[key] is not None and baseline[key] is not None else None
            for key in METRIC_KEYS
        },
    }
    if accepted:
        promoted_weights = out / "promoted.pt"
        shutil.copy2(candidate_weights, promoted_weights)
        marker.write_text(f"{promoted_weights}\n", encoding="utf-8")
        report["promoted_weights"] = str(promoted_weights)
        _write_json(out / "promoted.json", report)
    else:
        _write_json(out / "rejected.json", report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="轻量微调实验室 YOLO，并通过独立 test 闸门")
    parser.add_argument("--data", type=Path, required=True, help="训练数据 YAML")
    parser.add_argument("--weights", type=Path, required=True, help="旧权重（只读，用于回滚）")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--freeze", type=int, default=10)
    parser.add_argument("--out", type=Path, required=True, help="候选产物目录")
    parser.add_argument("--test-data", type=Path, default=None,
                        help="固定独立 test YAML；默认读取 data YAML 的 test:")
    parser.add_argument("--device", default="cpu", help="默认 CPU，避免意外使用 GPU")
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--workers", type=int, default=0)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = run_finetune(args)
    except (ValueError, FileNotFoundError, RuntimeError, ImportError) as exc:
        print(f"微调中止：{exc}", file=sys.stderr)
        return 2
    print(f"闸门结果：{report['status']}｜{report['reason']}")
    print(f"报告：{args.out / ('promoted.json' if report['accepted'] else 'rejected.json')}")
    return 0 if report["accepted"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
