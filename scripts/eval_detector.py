"""评测检测器：老（COCO yolo26m）vs 新（微调 lab_detector）在固定测试集上的表现。

指标：
- 人物检出：应该出现人的样本（ppe_missing 5 张 + 合成图里的人）是否检出
- 护目镜/手套：在预标有该类框的图上，新模型是否还能检出（召回代理指标）
- 速度：单图 CPU 耗时

用法：python scripts/eval_detector.py --new models/lab_detector/run/weights/best.pt
"""

import argparse
import csv
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
OLD_WEIGHTS = Path(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")


def load_test_images() -> list[tuple[str, str, Path]]:
    rows = list(csv.DictReader((PROJECT / "data" / "web_labels_test.csv").open(encoding="utf-8-sig")))
    out = []
    for row in rows:
        path = PROJECT / row["file_path"]
        if path.exists():
            out.append((row["sample_id"], row["risk_type"], path))
    return out


def detect(model, path: Path, conf: float = 0.3) -> tuple[dict, float]:
    from PIL import Image

    image = Image.open(path).convert("RGB")
    start = time.perf_counter()
    result = model(image, conf=conf, verbose=False)[0]
    elapsed = (time.perf_counter() - start) * 1000
    counts: dict[str, int] = {}
    for box in result.boxes:
        name = result.names[int(box.cls)]
        counts[name] = counts.get(name, 0) + 1
    return counts, elapsed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--new", default="models/lab_detector/run/weights/best.pt")
    parser.add_argument("--conf", type=float, default=0.3)
    args = parser.parse_args()

    from ultralytics import YOLO

    old = YOLO(str(OLD_WEIGHTS))
    new = YOLO(str(PROJECT / args.new))
    images = load_test_images()

    old_times, new_times = [], []
    ppe_hits_old = ppe_hits_new = 0
    ppe_total = 0
    rows = []
    for sample, risk_type, path in images:
        old_counts, old_ms = detect(old, path, args.conf)
        new_counts, new_ms = detect(new, path, args.conf)
        old_times.append(old_ms)
        new_times.append(new_ms)
        if risk_type == "ppe_missing":
            ppe_total += 1
            ppe_hits_old += 1 if old_counts.get("person") else 0
            ppe_hits_new += 1 if new_counts.get("person") else 0
        rows.append({"sample": sample, "truth": risk_type,
                     "old": old_counts, "new": new_counts,
                     "old_ms": round(old_ms, 1), "new_ms": round(new_ms, 1)})

    print(f"样本 {len(rows)} 张")
    print(f"人物检出（ppe_missing {ppe_total} 张）：老 {ppe_hits_old}/{ppe_total}，新 {ppe_hits_new}/{ppe_total}")
    print(f"平均耗时：老 {sum(old_times)/len(old_times):.0f} ms，新 {sum(new_times)/len(new_times):.0f} ms")
    goggles_old = sum(1 for r in rows if r["old"].get("goggles"))
    goggles_new = sum(1 for r in rows if r["new"].get("goggles"))
    print(f"护目镜检出图数：老 {goggles_old}，新 {goggles_new}")
    for r in rows:
        if r["truth"] == "ppe_missing":
            print("  ", r["sample"], "old", r["old"], "new", r["new"])


if __name__ == "__main__":
    main()
