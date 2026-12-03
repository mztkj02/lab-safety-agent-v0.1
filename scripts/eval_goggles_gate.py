"""评估「检测器看到护目镜就不再判 PPE 缺失」这条保守规则在 dev/test 上的影响。

规则来源：9243751 里有人把护目镜推到额头上，模型判「没戴」，检测器却能检到 goggles；
用检测结果做一道否决闸门压误报。要求 dev 上仍满足 误报<10% 且 漏报<10% 才采纳。
"""

import csv
import json
import sys
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(PROJECT / "scripts"))
sys.path.insert(0, str(PROJECT / "src"))

from tune_policy import RISK_TYPES, evaluate, load_labels, load_reports, vote  # noqa: E402


def detector_goggles(labels_csv: Path) -> dict[str, bool]:
    from ultralytics import YOLO

    model = YOLO(str(PROJECT / "models" / "lab_detector" / "lab_detector_v1.pt"))
    result = {}
    for row in csv.DictReader(labels_csv.open(encoding="utf-8-sig")):
        path = PROJECT / row["file_path"]
        if not path.exists():
            continue
        det = model(str(path), conf=0.25, verbose=False)[0]
        names = [det.names[int(box.cls)] for box in det.boxes]
        result[row["sample_id"].replace("web_", "")] = "goggles" in names
    return result


def main() -> None:
    cases = [
        ("dev", [r"D:\XHHinfo\tmp\dev-g54", r"D:\XHHinfo\tmp\dev-g54-2"],
         "data/web_labels_dev.csv", r"D:\XHHinfo\tmp\ppe_zoom_dev_g54\verdicts.json"),
        ("test", [r"D:\XHHinfo\tmp\test-g54", r"D:\XHHinfo\tmp\test-g54-2"],
         "data/web_labels_test.csv", r"D:\XHHinfo\tmp\ppe_zoom_test_g54\verdicts.json"),
    ]
    summary = {}
    for tag, runs_paths, labels_path, zoom_path in cases:
        runs = [load_reports(Path(p)) for p in runs_paths]
        labels = load_labels(PROJECT / labels_path)
        zoom = json.loads(Path(zoom_path).read_text(encoding="utf-8"))
        goggles = detector_goggles(PROJECT / labels_path)
        for use_gate in (False, True):
            preds = {}
            for sample in labels:
                chosen = "normal"
                for risk_type in RISK_TYPES:
                    if vote(runs, sample, risk_type, 0.0, False) >= 1:
                        chosen = risk_type
                        break
                if chosen == "normal":
                    verdict = zoom.get(sample) or zoom.get("web_" + sample) or {}
                    if verdict.get("any_without_goggles"):
                        chosen = "ppe_missing"
                # 检测器看到护目镜 → 否决 PPE 结论（包括模型自己报的）
                if use_gate and chosen == "ppe_missing" and goggles.get(sample):
                    chosen = "normal"
                preds[sample] = chosen
            metrics = evaluate(labels, preds)
            key = f"{tag}{'_gate' if use_gate else ''}"
            summary[key] = metrics
            print(key, json.dumps(metrics, ensure_ascii=False))

    Path(r"D:\XHHinfo\tmp\goggles_gate.json").write_text(json.dumps(summary, ensure_ascii=False,
                                                                   indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
