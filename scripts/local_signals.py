"""本地检测信号表：不调用任何云 API，只用微调检测器 + 规则给出「本地能确定什么」。

用途：
1) 作为本地一级筛的输入（哪些图根本不用上云）；
2) 找特异性规则（本地信号能不能安全地否决某些误报）。

输出 tmp/local_signals.json：每张图的 person/goggles/heat/chem/spill 计数与 bbox 面积占比。
"""

import csv
import json
from pathlib import Path

from ultralytics import YOLO

PROJECT = Path(__file__).resolve().parents[1]
WEIGHTS = PROJECT / "models" / "lab_detector" / "lab_detector_v1.pt"
HEAT = {"bunsen burner", "heating mantle"}
CHEM = {"reagent bottle", "beaker", "flask"}


def signals(model, image_path: Path) -> dict:
    det = model(str(image_path), conf=0.3, verbose=False)[0]
    counts, areas = {}, {}
    total = float(det.orig_shape[0] * det.orig_shape[1])
    for box in det.boxes:
        name = det.names[int(box.cls)]
        counts[name] = counts.get(name, 0) + 1
        x1, y1, x2, y2 = (float(v) for v in box.xyxy[0])
        areas[name] = areas.get(name, 0.0) + (x2 - x1) * (y2 - y1) / total
    return {
        "person": counts.get("person", 0),
        "goggles": counts.get("goggles", 0),
        "gloves": counts.get("gloves", 0),
        "lab_coat": counts.get("lab coat", 0),
        "heat": sum(counts.get(n, 0) for n in HEAT),
        "chem": sum(counts.get(n, 0) for n in CHEM),
        "spill": counts.get("spill", 0),
        "person_area": round(areas.get("person", 0.0), 4),
    }


def main() -> None:
    model = YOLO(str(WEIGHTS))
    out = {}
    for split in ("dev", "test"):
        rows = list(csv.DictReader((PROJECT / f"data/web_labels_{split}.csv").open(encoding="utf-8-sig")))
        for row in rows:
            path = PROJECT / row["file_path"]
            if not path.exists():
                continue
            out[row["sample_id"].replace("web_", "")] = {
                "split": split, "truth": row["risk_type"], **signals(model, path),
            }
    dest = Path(r"D:\XHHinfo\tmp\local_signals.json")
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("写入", dest, len(out), "条")


if __name__ == "__main__":
    main()
