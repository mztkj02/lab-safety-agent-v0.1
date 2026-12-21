"""在 CPU 上微调检测器（YOLO26n/s）。

强制训练门禁（2026-12-18）
--------------------------
训练只接受经 ``validate_prelabel_manifest.py`` 校验的**人工确认 GT** 数据集：

* ``--data-dir`` 必填，只读 ``<data-dir>/dataset.yaml`` + ``manifest.json``；
* 拒绝旧的 ``data/detect`` 与自动预标 ``data/prelabel_candidates`` 路径；
* 顶层与每行必须 ``annotation_status='human_confirmed'``、
  ``is_ground_truth is True``、``human_verified is True``；
* train/val 必须指向两个不同目录，组不能跨 split，且不得与 holdout 重叠；
* validator 在 ``from ultralytics import YOLO``、加载模型、创建运行目录之前运行，
  errors 非空立即 exit 1（不会启动训练）。

自动预标 candidate **不能**直接用于训练，只能作为人工复核候选。

用法：
  python scripts/train_detector.py --data-dir <confirmed_gt_dir> --epochs 30 --imgsz 416
  python scripts/train_detector.py --data-dir <confirmed_gt_dir> --gate-only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

# These trees are never valid training data, regardless of manifest content.
FORBIDDEN_TRAINING_DATA_DIRS = (
    PROJECT / "data" / "detect",
    PROJECT / "data" / "prelabel_candidates",
)


class GateError(RuntimeError):
    """Training data gate refused the dataset."""


def gate_training_data(data_dir: str | Path) -> tuple[Path, dict, str]:
    """Run the mandatory pre-training validator and return (dir, counts, manifest_sha).

    Raises ``GateError`` before any model import/load when the dataset is not
    human-confirmed GT, when train/val overlap, or when any validator check fails.
    """
    from validate_prelabel_manifest import (  # noqa: PLC0415
        build_default_holdout_index,
        validate_training_dataset,
    )

    path = Path(data_dir).expanduser().resolve()
    for forbidden in FORBIDDEN_TRAINING_DATA_DIRS:
        bad = forbidden.resolve(strict=False)
        if path == bad or bad in path.parents:
            raise GateError(
                f"refusing legacy/candidate-only dataset path for training: {path}. "
                "Use a separately reviewed human_confirmed GT dataset."
            )
    if not path.is_dir():
        raise GateError(f"training dataset directory does not exist: {path}")

    manifest_path = path / "manifest.json"
    yaml_path = path / "dataset.yaml"
    if not manifest_path.is_file():
        raise GateError(f"manifest.json missing in {path}; training requires a validated manifest")
    if not yaml_path.is_file():
        raise GateError(
            f"dataset.yaml missing in {path}; only <data-dir>/dataset.yaml is accepted "
            "(legacy dataset_split.yaml is not supported)"
        )
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GateError(f"cannot read manifest.json: {exc}") from exc

    project_root = Path(str(manifest.get("project_root", PROJECT)))
    if not project_root.is_absolute():
        project_root = PROJECT / project_root
    holdout_cfg = manifest.get("holdout")
    if not isinstance(holdout_cfg, dict):
        holdout_cfg = {}
    max_distance = int(holdout_cfg.get("max_dhash_hamming", 2))
    # strict_v2 根可配置：manifest.holdout.strict_v2_root > SAFETY_STRICT_V2_ROOT > 默认路径。
    strict_root = holdout_cfg.get("strict_v2_root") or os.environ.get("SAFETY_STRICT_V2_ROOT") or None
    try:
        holdout = build_default_holdout_index(
            project_root, max_distance=max_distance, strict_v2_root=strict_root)
    except Exception as exc:  # noqa: BLE001 - fail closed on any holdout lookup error
        raise GateError(
            f"cannot build holdout index (refusing to train): {exc}. "
            "修复：确认 web test CSV 与 reports/risk_parallel/clean_synthetic_dev*.csv 存在；"
            "strict_v2 根目录不可用时，设置环境变量 SAFETY_STRICT_V2_ROOT，或在 dataset manifest.json 的 "
            "holdout.strict_v2_root 写入含 image_manifest.csv 的 strict_v2 目录"
            "（仍 fail-closed，不会跳过 holdout）。"
        ) from exc

    errors, counts = validate_training_dataset(path, holdout=holdout, check_holdout=True)
    if errors:
        head = " | ".join(errors[:8])
        more = f" ... (+{len(errors) - 8} more)" if len(errors) > 8 else ""
        raise GateError(
            f"validator rejected training dataset ({len(errors)} error(s)): {head}{more}"
        )

    manifest_sha256 = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    return path, counts, manifest_sha256


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fine-tune lab detector. Training requires a validator-approved human_confirmed GT dataset."
    )
    parser.add_argument("--data-dir", required=True,
                        help="directory containing dataset.yaml + manifest.json with human_confirmed GT")
    parser.add_argument("--gate-only", action="store_true",
                        help="run the training data gate and exit without importing/loading any model")
    parser.add_argument("--model", default="yolo26n.pt")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()

    try:
        data_dir, counts, manifest_sha256 = gate_training_data(args.data_dir)
    except GateError as exc:
        print(f"[training-gate] REFUSED: {exc}", file=sys.stderr)
        return 1

    print(f"[training-gate] PASS: dir={data_dir} "
          f"train={counts.get('train_images')} val={counts.get('val_images')} "
          f"manifest_sha256={manifest_sha256}", flush=True)
    if args.gate_only:
        return 0

    # Only after the gate passes do we import ultralytics / load any model.
    from ultralytics import YOLO

    weights = Path(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")
    base = args.model
    project = PROJECT / "models" / "lab_detector"
    project.mkdir(parents=True, exist_ok=True)

    model = YOLO(base)
    start = time.time()
    results = model.train(
        data=str(data_dir / "dataset.yaml"),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=str(project),
        name="run",
        exist_ok=True,
        workers=8,
        patience=10,
        verbose=True,
    )
    elapsed = time.time() - start
    print(f"训练结束，用时 {elapsed/60:.1f} 分钟")
    print("best:", getattr(results, "save_dir", project / "run"))
    print(f"training dataset manifest sha256: {manifest_sha256}")
    _ = weights  # 备用的本地权重路径，避免 ultralytics 联网
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
