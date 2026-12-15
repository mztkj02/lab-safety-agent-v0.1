from __future__ import annotations

import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from coco_metrics import coco_eval  # noqa: E402

COCO = Path(r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco\valid")
GT_PATH = COCO / "_annotations.coco.json"
OUT = ROOT / "reports" / "rfdetr_ab" / "coarse_soft_router.json"
GROUPS = {
    "glassware": "beaker buchner_funnel burette chromatography_column colorimetric_tube conical_flask crucible crystallizing_dish culture_dish dropper evaporating_dish filter_flask funnel measuring_cup measuring_cylinder mortar_pestle pear_shaped_separatory_funnel pipette powder_funnel round_bottom_flask round_bottom_flask_2_neck round_bottom_flask_3_neck sand_core_funnel separatory_funnel test_tube three_neck_flask two_neck_flask vessel volumetric_flask volumetric_pipette",
    "bottles": "dropper_bottle narrow_mouth_bottle nessler_reagent_bottle reagent_bottle screw_top_glass_bottle wash_bottle weighing_bottle wide_mouth_bottle",
    "tools": "burette_stand crucible_tongs glass_rod inoculating_loop lab_jack retort_stand rubber_suction_bulb spatula test_tube_brush test_tube_holder",
    "equipment": "alcohol_lamp analytical_balance autoclave biosafety_cabinet bunsen_burner calorimeter centrifuge clean_bench desiccator fume_hood heating_mantle hot_plate magnetic_stirrer mechanical_balance microscope muffle_furnace oven ph_meter precision_balance rotary_evaporator shaker spectrophotometer thermometer timer ultrasonic_cleaner uv_lamp vacuum_oven vacuum_pump vortex_mixer water_bath",
    "ppe": "face_shield gloves goggles lab_coat respirator",
    "safety": "eyewash fire_blanket fire_extinguisher first_aid_kit safety_shower sharps_container",
}


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    class_group = {name_to_id[name]: group for group, values in GROUPS.items() for name in values.split()}
    config = json.loads((ROOT / "models" / "lab_items_yolo.expert_router.json").read_text(encoding="utf-8"))
    assigned = {name_to_id[name]: branch for branch, spec in config["branches"].items() for name in spec["classes"]}
    with (ROOT / "reports" / "rfdetr_ab" / "val_branch_predictions_all.pkl").open("rb") as handle:
        all_branches = pickle.load(handle)
    branches = {k: v for k, v in all_branches.items() if k in config["branches"]}
    for branch in ("v7clean", "v12clean"):
        with (ROOT / "reports" / "rfdetr_ab" / f"val_{branch}_predictions.pkl").open("rb") as handle:
            branches[branch] = pickle.load(handle)
    report = {"protocol": "pycocotools bbox maxDets=[1,10,100], val only", "variants": {}}
    for topk in (1, 2, 3):
        for conf in (0.05, 0.1, 0.2):
            scores = defaultdict(lambda: defaultdict(float))
            for p in branches["yolo"]:
                if p["score"] >= conf:
                    group = class_group.get(p["category_id"])
                    if group:
                        scores[p["image_id"]][group] += p["score"]
            selected = {im["id"]: {g for g, _ in sorted(scores[im["id"]].items(), key=lambda x: -x[1])[:topk]} for im in gt["images"]}
            preds = []
            for branch, branch_preds in branches.items():
                for p in branch_preds:
                    cid = p["category_id"]
                    group = class_group.get(cid)
                    if group in selected.get(p["image_id"], set()):
                        if assigned.get(cid) == branch:
                            preds.append(p)
                    elif branch == "yolo":
                        preds.append(p)
            metrics = coco_eval(str(GT_PATH), preds)
            tag = f"top{topk}_conf{conf}"
            report["variants"][tag] = {k: v for k, v in metrics.items() if k != "per_class"}
            print(tag, json.dumps(report["variants"][tag]), flush=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
