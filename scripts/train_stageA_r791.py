"""r791 Stage A: pretrain YOLO11n 2-class on curated base_ public sources (CALD/CTG/HeinSight/ChemEq25)."""
from __future__ import annotations
import json, time
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
WORK = Path(r"D:\XHHinfo\tmp\yolo_train_r791")
OUT = ROOT / "reports/fusion"


def main():
    from ultralytics import YOLO
    import torch
    torch.cuda.set_device(0)
    m = YOLO(str(ROOT / "models/yolo11n.pt"))
    t0 = time.time()
    m.train(data=str(WORK / "base/data.yaml"), epochs=10, imgsz=640, batch=8, device=0, workers=0,
            project=str(WORK / "runs"), name="stageA_base", exist_ok=True, patience=5, seed=0,
            deterministic=True, amp=True, cache=False, plots=False, verbose=True, cos_lr=True)
    best = WORK / "runs/stageA_base/weights/best.pt"
    res = {"schema": "train-stageA-base-r791-v1", "status": "stageA_done", "best": str(best) if best.exists() else None, "seconds": round(time.time() - t0, 1), "data": json.loads((WORK / "stats.json").read_text(encoding="utf-8"))["base"]}
    (OUT / "train_stageA_r791.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print("STAGE_A_DONE", json.dumps(res, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
