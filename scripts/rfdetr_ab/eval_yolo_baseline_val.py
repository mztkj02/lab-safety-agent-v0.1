#!/usr/bin/env python
"""Score the current YOLO strict_v2 baseline with the *same* COCO/pycocotools protocol.

The YOLO run reports mAP50=0.5916 / mAP50:95=0.4855 from ultralytics' own val loop, which uses
its own AP integration and its own class-wise averaging. RF-DETR reports through
pycocotools. To compare like with like, this script re-scores the YOLO checkpoint with
pycocotools on the same val GT json the RF-DETR side uses.

val only.
"""

from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coco_metrics import best_f1_point, coco_eval, pr_at_threshold  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", default=r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v4_strict_v2\weights\best.pt")
    ap.add_argument("--coco", default=r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--conf", type=float, default=0.001)
    ap.add_argument("--max-det", type=int, default=300)
    ap.add_argument("--latency-n", type=int, default=60)
    ap.add_argument("--tag", default="baseline_yolo_coco_protocol")
    ap.add_argument("--out-dir", default=r"D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\rfdetr_ab")
    args = ap.parse_args()

    from ultralytics import YOLO

    valid_dir = Path(args.coco) / "valid"
    gt_path = valid_dir / "_annotations.coco.json"
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    images = gt["images"]
    paths = [str(valid_dir / im["file_name"]) for im in images]

    model = YOLO(args.weights)
    names = model.names  # 0-based dict
    print(f"[yolo] {args.weights} classes={len(names)} imgsz={args.imgsz} images={len(images)}", flush=True)

    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
    preds: list[dict] = []
    failed: list[str] = []
    t0 = time.perf_counter()
    # Per-image inference: a single batched stream over 2161 paths OOMs on this 8 GB laptop
    # GPU (one oversized source image drives a huge temporary). One image at a time is stable.
    for i, (im, p) in enumerate(zip(images, paths)):
        try:
            res = model.predict(
                source=p,
                imgsz=args.imgsz,
                conf=args.conf,
                max_det=args.max_det,
                verbose=False,
                device=0,
            )[0]
        except torch.OutOfMemoryError:
            torch.cuda.empty_cache()
            failed.append(p)
            continue
        boxes = res.boxes
        if boxes is None or len(boxes) == 0:
            continue
        xyxy = boxes.xyxy.cpu().numpy()
        conf = boxes.conf.cpu().numpy()
        cls = boxes.cls.cpu().numpy().astype(int)
        for (x1, y1, x2, y2), s, c in zip(xyxy, conf, cls):
            w, h = float(x2 - x1), float(y2 - y1)
            if w <= 0 or h <= 0:
                continue
            preds.append(
                {
                    "image_id": im["id"],
                    "category_id": int(c) + 1,  # ultralytics 0-based -> COCO 1-based
                    "bbox": [float(x1), float(y1), w, h],
                    "score": float(s),
                }
            )
        if i % 250 == 0:
            print(f"  {i}/{len(images)} {time.perf_counter() - t0:.0f}s", flush=True)
    infer_s = time.perf_counter() - t0
    peak_gb = torch.cuda.max_memory_allocated() / 1e9
    print(f"[yolo] inference {infer_s:.1f}s ({infer_s / len(images) * 1000:.0f} ms/img), peak VRAM {peak_gb:.2f} GB", flush=True)

    metrics = {
        "model": "yolo26m (lab_yolo26m_v4_strict_v2 best.pt)",
        "weights": args.weights,
        "imgsz": args.imgsz,
        "split": "val",
        "coco_protocol": "pycocotools bbox, maxDets=[1,10,100]",
        "overall": coco_eval(gt_path, preds),
        "best_f1": best_f1_point(gt_path, preds),
        "pr_at_0.25": pr_at_threshold(gt_path, preds, conf=0.25),
        "latency_ms_per_img_stream": round(infer_s / len(images) * 1000, 2),
        "failed_images": failed,
        "peak_vram_gb": round(peak_gb, 3),
        "num_val_images": len(images),
        "test_evaluated": False,
    }

    n_lat = min(args.latency_n, len(paths))
    if n_lat:
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        for p in paths[:n_lat]:
            model.predict(source=p, imgsz=args.imgsz, conf=0.25, verbose=False, device=0)
        torch.cuda.synchronize()
        metrics["latency_ms_per_img_bs1"] = round((time.perf_counter() - t0) / n_lat * 1000, 2)

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"val_{args.tag}_predictions.pkl").write_bytes(pickle.dumps(preds, protocol=pickle.HIGHEST_PROTOCOL))
    (out / f"{args.tag}.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if k != "overall"}, ensure_ascii=False, indent=2))
    print("overall:", json.dumps({k: v for k, v in metrics["overall"].items() if k != "per_class"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
