"""YOLO 本地信号用于「特异性优化」的离线评估（不调 API）。

候选规则（都只降级 ppe_missing，不动其它类）：
  R_goggles : 画面里检到护目镜 -> 降级（已上线）
  R_person0 : 检测器没检出人 -> 降级（没有人就不可能有 PPE 缺失）
  R_both    : 两条都上

评估口径：dev 上挑，test 上验；用 glm-5.4 两次运行 + 头部复核结果复算。
"""

import json
import sys
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(PROJECT / "scripts"))
sys.path.insert(0, str(PROJECT / "src"))

from tune_policy import RISK_TYPES, evaluate, load_labels, load_reports, vote  # noqa: E402

CASES = {
    "dev": {
        "runs": [r"D:\XHHinfo\tmp\dev-g54", r"D:\XHHinfo\tmp\dev-g54-2"],
        "labels": "data/web_labels_dev.csv",
        "zoom": r"D:\XHHinfo\tmp\ppe_zoom_dev_g54\verdicts.json",
    },
    "test": {
        "runs": [r"D:\XHHinfo\tmp\test-g54", r"D:\XHHinfo\tmp\test-g54-2"],
        "labels": "data/web_labels_test.csv",
        "zoom": r"D:\XHHinfo\tmp\ppe_zoom_test_g54\verdicts.json",
    },
}


def predict(runs, labels, zoom, signals, drop_goggles: bool, drop_person0: bool) -> dict:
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
        if chosen == "ppe_missing":
            sig = signals.get(sample) or {}
            if drop_goggles and sig.get("goggles"):
                chosen = "normal"
            elif drop_person0 and sig.get("person", 0) == 0:
                chosen = "normal"
        preds[sample] = chosen
    return preds


def main() -> None:
    signals = json.loads(Path(r"D:\XHHinfo\tmp\local_signals.json").read_text(encoding="utf-8"))
    variants = [("baseline", False, False), ("R_goggles", True, False),
                ("R_person0", False, True), ("R_both", True, True)]
    for split, cfg in CASES.items():
        runs = [load_reports(Path(p)) for p in cfg["runs"]]
        labels = load_labels(PROJECT / cfg["labels"])
        zoom = json.loads(Path(cfg["zoom"]).read_text(encoding="utf-8"))
        print(f"== {split}（{len(labels)} 张）")
        for name, g, p0 in variants:
            metrics = evaluate(labels, predict(runs, labels, zoom, signals, g, p0))
            print(f"  {name:10s} F1={metrics['macro_f1']:.3f} 误报={metrics['false_positive_rate']:.3f} "
                  f"漏报={metrics['miss_rate']:.3f} TP/FP/FN={metrics['tp']}/{metrics['fp']}/{metrics['fn']}")


if __name__ == "__main__":
    main()
