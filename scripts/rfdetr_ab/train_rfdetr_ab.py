#!/usr/bin/env python
"""Short-horizon RF-DETR fine-tune on the strict_v2 COCO export (val-only evaluation).

Constraints from the A/B brief:
  * <= 10 epochs, batch_size 1, num_workers 0, resolution <= 704 (laptop 8 GB VRAM)
  * Nano / Small pretrained weights only
  * the COCO export has no test split, and run_test is forced off here

The script prints a JSON summary with the resolved config, wall time, peak VRAM and the
path of the best checkpoint, so a run is reproducible from the log alone.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import torch


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--coco", default=r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco")
    ap.add_argument("--model", default="nano", choices=["nano", "small", "medium", "large"])
    ap.add_argument("--resolution", type=int, default=512, help="<=704, divisible by 32")
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--batch", type=int, default=1)
    ap.add_argument("--grad-accum", type=int, default=1)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--lr-encoder", type=float, default=1.5e-4)
    ap.add_argument("--out", default=r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab")
    ap.add_argument("--tag", default="rfdetr_nano_512_e5")
    ap.add_argument("--eval-interval", type=int, default=1)
    ap.add_argument("--probe", action="store_true", help="short probe run; expects to be killed")
    ap.add_argument("--resume", default=None, help="optional RF-DETR checkpoint to resume")
    args = ap.parse_args()

    coco = Path(args.coco)
    gt = json.loads((coco / "valid" / "_annotations.coco.json").read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]

    from rfdetr import RFDETRNano, RFDETRSmall, RFDETRMedium, RFDETRLarge

    cls = {"nano": RFDETRNano, "small": RFDETRSmall, "medium": RFDETRMedium, "large": RFDETRLarge}[args.model]
    model = cls(num_classes=len(names), device="cuda", resolution=args.resolution)

    out_dir = Path(args.out) / args.tag
    out_dir.mkdir(parents=True, exist_ok=True)

    cfg = dict(
        dataset_dir=str(coco),
        dataset_file="roboflow",
        epochs=args.epochs,
        batch_size=args.batch,
        grad_accum_steps=args.grad_accum,
        num_workers=args.workers,
        output_dir=str(out_dir),
        class_names=names,
        resolution=args.resolution,
        lr=args.lr,
        lr_encoder=args.lr_encoder,
        eval_interval=args.eval_interval,
        log_per_class_metrics=True,
        tensorboard=False,
        checkpoint_interval=1,
        eval_backend="faster_coco_eval",  # vernier/hotcoco are not installed here
        run_test=False,
        compute_test_loss=False,
        resume=args.resume,
        notes={
            "ab": "rfdetr vs yolo26m strict_v2",
            "dataset": "unified_v4_clean_strict_v2 (train/val only; test never exported)",
            "constraints": "epochs<=10, bs=1, workers=0, resolution<=704",
        },
    )
    print("[train] config:", json.dumps({k: v for k, v in cfg.items() if k != "class_names"}, ensure_ascii=False), flush=True)

    torch.cuda.reset_peak_memory_stats()
    t0 = time.perf_counter()
    status = "ok"
    try:
        model.train(**cfg)
    except KeyboardInterrupt:
        status = "interrupted"
    except Exception as exc:
        status = f"error: {type(exc).__name__}: {exc}"
        print(f"[train] FAILED {status}", flush=True)
        raise
    finally:
        wall = time.perf_counter() - t0
        peak = torch.cuda.max_memory_allocated() / 1e9
        summary = {
            "status": status,
            "tag": args.tag,
            "model": args.model,
            "resolution": args.resolution,
            "epochs": args.epochs,
            "batch_size": args.batch,
            "grad_accum_steps": args.grad_accum,
            "num_workers": args.workers,
            "lr": args.lr,
            "lr_encoder": args.lr_encoder,
            "train_images": len(json.loads((coco / "train" / "_annotations.coco.json").read_text(encoding="utf-8"))["images"]),
            "val_images": len(gt["images"]),
            "wall_seconds": round(wall, 1),
            "wall_human": f"{wall / 3600:.2f} h",
            "peak_vram_gb": round(peak, 3),
            "output_dir": str(out_dir),
            "test_evaluated": False,
        }
        (out_dir / "train_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print("[train] summary:", json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
