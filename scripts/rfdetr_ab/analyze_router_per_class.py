from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from coco_metrics import coco_eval  # noqa: E402

COCO = Path(r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco\valid")
GT_PATH = COCO / "_annotations.coco.json"
OUT = ROOT / "reports" / "rfdetr_ab" / "router_per_class_analysis.json"


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    with (ROOT / "reports" / "rfdetr_ab" / "val_branch_predictions_all.pkl").open("rb") as handle:
        branches = pickle.load(handle)
    clean_names = {"yolo", "yolol", "rf640", "rf704", "small", "medium"}
    branches = {name: preds for name, preds in branches.items() if name in clean_names}
    for branch in ("v7clean", "v12clean"):
        with (ROOT / "reports" / "rfdetr_ab" / f"val_{branch}_predictions.pkl").open("rb") as handle:
            branches[branch] = pickle.load(handle)
    metric_files = {
        "yolo": "baseline_yolo_coco_protocol.json",
        "v7clean": "v7clean_coco_protocol.json",
        "v12clean": "v12clean_coco_protocol.json",
        "yolol": "yolol_coco_protocol.json",
        "rf640": "eval_rfdetr_nano_640_e10_best.json",
        "rf704": "eval_rfdetr_nano_704_eval.json",
        "small": "eval_rfdetr_small_640_e5_best.json",
        "medium": "eval_rfdetr_medium_640_e5_best.json",
    }
    pcs = {name: json.loads((ROOT / "reports" / "rfdetr_ab" / filename).read_text(encoding="utf-8"))["overall"]["per_class"] for name, filename in metric_files.items()}
    report = {}
    for metric, tag in (("AP50", "router_all_ap50"), ("AP50_95", "router_all_ap5095")):
        chosen = {name_to_id[name]: max((pc.get(name, {}).get(metric, 0.0), branch) for branch, pc in pcs.items())[1] for name in names}
        preds = [p for branch, branch_preds in branches.items() for p in branch_preds if chosen.get(p["category_id"]) == branch]
        metrics = coco_eval(str(GT_PATH), preds)
        report[tag] = {"overall": {k: v for k, v in metrics.items() if k != "per_class"}, "per_class": metrics["per_class"], "chosen": chosen}
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    rows = []
    for name, pc in report["router_all_ap50"]["per_class"].items():
        if pc["gt_instances"] > 0:
            rows.append((pc["AP50"], name, pc["gt_instances"], report["router_all_ap50"]["chosen"][name_to_id[name]]))
    for ap, name, support, branch in sorted(rows)[:30]:
        print(f"{name}: AP50={ap:.3f} gt={support} branch={branch}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
