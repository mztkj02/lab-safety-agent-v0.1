from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lab_yolo import LabYoloDetector  # noqa: E402

POOL = ROOT / "reports" / "safety_test" / "candidate_pool.json"
OUT = ROOT / "reports" / "safety_test" / "container_candidates.json"
WEIGHTS = ROOT / "models" / "lab_items_yolo.pt"
CONTAINER_LABELS = {
    "reagent_bottle", "narrow_mouth_bottle", "wide_mouth_bottle", "wash_bottle",
    "screw_top_glass_bottle", "weighing_bottle", "dropper_bottle", "nessler_reagent_bottle",
    "vessel", "beaker", "conical_flask", "round_bottom_flask", "test_tube",
}


def main() -> int:
    os.environ["SAFETY_LAB_YOLO_EXPERT_ROUTER"] = "0"
    detector = LabYoloDetector(WEIGHTS, review_queue=False)
    rows = json.loads(POOL.read_text(encoding="utf-8"))["candidates"]
    selected = []
    for idx, row in enumerate(rows, 1):
        detections = detector.detect(ROOT / row["file"])
        labels = sorted({str(item.get("label") or "") for item in detections})
        if CONTAINER_LABELS & set(labels):
            selected.append({**row, "yolo_container_labels": labels})
        if idx % 50 == 0:
            print(idx, len(rows), len(selected), flush=True)
    OUT.write_text(json.dumps({"candidate_count": len(selected), "candidates": selected}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"candidate_count": len(selected), "out": str(OUT)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
