#!/usr/bin/env python3
"""Full-chain streaming shadow benchmark for tiled COCO-s detector (full+2x2 tiles), via monkeypatching benchmark_streaming.RealYoloDetector.
Does NOT edit main benchmark/default/config; outputs separate reports."""
from __future__ import annotations
import os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "scripts"))
import benchmark_streaming as bs  # noqa: E402
MODE = os.environ.get("TILED_MODE", "full+2x2")

def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3]); inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0

class TiledYoloDetector(bs.RealYoloDetector):
    def __init__(self, weights: Path, imgsz: int = 640, conf: float = 0.25):
        super().__init__(weights, imgsz=imgsz, conf=conf)
        self.tile_calls = 0
    def _rows(self, frame):
        import numpy as np
        results = self.model.predict(frame, imgsz=self.imgsz, conf=self.conf, verbose=False)
        rows = []
        for result in results:
            names = getattr(result, "names", {}) or {}
            for box in getattr(result, "boxes", []) or []:
                try:
                    cid = int(box.cls[0])
                    rows.append({"class_name": names.get(cid, self.class_names.get(cid, str(cid))), "bbox": [float(v) for v in box.xyxy[0].tolist()], "confidence": float(box.conf[0])})
                except Exception:
                    continue
        return rows
    def __call__(self, frame_bgr):
        H, W = frame_bgr.shape[:2]
        rows = []
        if MODE in ("full+2x2", "full"):
            rows.extend(self._rows(frame_bgr))
        if MODE in ("full+2x2", "2x2"):
            tw, th = W / (2 - .1), H / (2 - .1)  # overlap 10% of tile
            xs = [0, int(round(W - tw))]; ys = [0, int(round(H - th))]
            for y in ys:
                for x in xs:
                    x2 = min(W, int(round(x + tw))); y2 = min(H, int(round(y + th)))
                    sub = frame_bgr[y:y2, x:x2]
                    self.tile_calls += 1
                    for r in self._rows(sub):
                        b = r["bbox"]; rows.append({"class_name": r["class_name"], "bbox": [b[0] + x, b[1] + y, b[2] + x, b[3] + y], "confidence": r["confidence"]})
        # cross-class greedy NMS IoU0.5
        kept = []
        for r in sorted(rows, key=lambda d: -d["confidence"]):
            if all(iou(r["bbox"], k["bbox"]) < 0.5 for k in kept): kept.append(r)
        return kept

bs.RealYoloDetector = TiledYoloDetector

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("--video", required=True); ap.add_argument("--out", required=True); ap.add_argument("--max-frames", type=int, default=90); ap.add_argument("--imgsz", type=int, default=640)
    a = ap.parse_args()
    argv = ["--video", a.video, "--detector", "yolo", "--weights", r"D:\XHHinfo\tmp\coco_yolo11s.pt", "--imgsz", str(a.imgsz), "--max-frames", str(a.max_frames), "--out", a.out]
    raise SystemExit(bs.main(argv))
