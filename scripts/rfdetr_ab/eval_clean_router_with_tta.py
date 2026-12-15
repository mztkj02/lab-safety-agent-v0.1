from __future__ import annotations

import json
import pickle
import sys
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from coco_metrics import coco_eval  # noqa: E402

COCO = Path(r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco\valid")
GT_PATH = COCO / "_annotations.coco.json"
METRIC_FILES = {
    "yolo": "baseline_yolo_coco_protocol.json",
    "yolo_tta": "yolo_tta_coco_protocol.json",
    "v7clean": "v7clean_coco_protocol.json",
    "v7clean_tta": "v7clean_tta_coco_protocol.json",
    "v12clean": "v12clean_coco_protocol.json",
    "v12clean_tta": "v12clean_tta_coco_protocol.json",
    "yolol": "yolol_coco_protocol.json",
    "rf640": "eval_rfdetr_nano_640_e10_best.json",
    "rf704": "eval_rfdetr_nano_704_eval.json",
    "small": "eval_rfdetr_small_640_e5_best.json",
    "medium": "eval_rfdetr_medium_640_e5_best.json",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe-yolol-tta", action="store_true")
    args = parser.parse_args()
    out = ROOT / "reports" / "rfdetr_ab" / ("clean_router_with_tta_yolol_probe.json" if args.probe_yolol_tta else "clean_router_with_tta.json")
    metric_files = dict(METRIC_FILES)
    cache_branches = ["v7clean", "v12clean", "yolo_tta", "v7clean_tta", "v12clean_tta"]
    if args.probe_yolol_tta:
        metric_files["yolol_tta"] = "yolol_tta_coco_protocol.json"
        cache_branches.append("yolol_tta")
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    with (ROOT / "reports" / "rfdetr_ab" / "val_branch_predictions_all.pkl").open("rb") as handle:
        all_branches = pickle.load(handle)
    branches = {name: preds for name, preds in all_branches.items() if name in metric_files}
    for branch in cache_branches:
        with (ROOT / "reports" / "rfdetr_ab" / f"val_{branch}_predictions.pkl").open("rb") as handle:
            branches[branch] = pickle.load(handle)
    pcs = {}
    for name, filename in metric_files.items():
        data = json.loads((ROOT / "reports" / "rfdetr_ab" / filename).read_text(encoding="utf-8"))
        pcs[name] = data["per_class"] if "per_class" in data else data["overall"]["per_class"]
    report = {"protocol": "pycocotools bbox maxDets=[1,10,100], val only", "variants": {}}
    for metric, tag in (("AP50", "clean_router_ap50"), ("AP50_95", "clean_router_ap5095")):
        chosen = {name_to_id[name]: max((pc.get(name, {}).get(metric, 0.0), branch) for branch, pc in pcs.items())[1] for name in names}
        preds = [p for branch, branch_preds in branches.items() for p in branch_preds if chosen.get(p["category_id"]) == branch]
        metrics = coco_eval(str(GT_PATH), preds)
        report["variants"][tag] = {k: v for k, v in metrics.items() if k != "per_class"}
        print(tag, json.dumps(report["variants"][tag]), flush=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
