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
OUT = ROOT / "reports" / "rfdetr_ab" / "proposal_gated_router.json"


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    with (ROOT / "reports" / "rfdetr_ab" / "val_branch_predictions_all.pkl").open("rb") as handle:
        branches = pickle.load(handle)
    metric_files = {
        "yolo": "baseline_yolo_coco_protocol.json",
        "v7": "v7_coco_protocol.json",
        "v9": "v9_coco_protocol.json",
        "v8": "v8_coco_protocol.json",
        "yolol": "yolol_coco_protocol.json",
        "rf640": "eval_rfdetr_nano_640_e10_best.json",
        "rf704": "eval_rfdetr_nano_704_eval.json",
        "small": "eval_rfdetr_small_640_e5_best.json",
        "medium": "eval_rfdetr_medium_640_e5_best.json",
    }
    pcs = {name: json.loads((ROOT / "reports" / "rfdetr_ab" / filename).read_text(encoding="utf-8"))["overall"]["per_class"] for name, filename in metric_files.items()}
    report = {"protocol": "pycocotools bbox maxDets=[1,10,100], val only", "variants": {}}
    for metric, tag in (("AP50", "router_all_ap50"), ("AP50_95", "router_all_ap5095")):
        chosen = {}
        for name in names:
            candidates = [(pc.get(name, {}).get(metric, 0.0), branch) for branch, pc in pcs.items()]
            chosen[name_to_id[name]] = max(candidates)[1]
        for proposal_conf in (0.01, 0.02, 0.05):
            proposed = {}
            for branch in ("yolo", "v7"):
                for p in branches[branch]:
                    if p["score"] >= proposal_conf:
                        proposed.setdefault(p["image_id"], set()).add(p["category_id"])
            preds = []
            for branch, branch_preds in branches.items():
                for p in branch_preds:
                    cid = p["category_id"]
                    if cid in proposed.get(p["image_id"], set()):
                        if chosen.get(cid) == branch:
                            preds.append(p)
                    elif branch == "yolo":
                        preds.append(p)
            metrics = coco_eval(str(GT_PATH), preds)
            report["variants"][f"{tag}_proposal_{proposal_conf}"] = {k: v for k, v in metrics.items() if k != "per_class"}
            print(f"{tag}_proposal_{proposal_conf}", json.dumps(report["variants"][f"{tag}_proposal_{proposal_conf}"]), flush=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
