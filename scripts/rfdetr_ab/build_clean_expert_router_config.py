from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports" / "rfdetr_ab"
OUT = ROOT / "models" / "lab_items_yolo.expert_router.json"
CPU_OUT = ROOT / "models" / "lab_items_yolo.expert_router_cpu.json"
METRIC_FILES = {
    "yolo": "baseline_yolo_coco_protocol.json",
    "yolo_tta": "yolo_tta_coco_protocol.json",
    "yolo800": "yolo26m_800_coco_protocol.json",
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
WEIGHTS = {
    "yolo": r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v4_strict_v2\weights\best.pt",
    "yolo_tta": r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v4_strict_v2\weights\best.pt",
    "yolo800": r"D:\XHHinfo\datasets\lab-yolo\runs\yolo26m_v4_strict_v2_800_e5\weights\best.pt",
    "v7clean": r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v7_clean_targeted_e10\weights\best.pt",
    "v7clean_tta": r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v7_clean_targeted_e10\weights\best.pt",
    "v12clean": r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v12_clean_lowap_e10\weights\best.pt",
    "v12clean_tta": r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v12_clean_lowap_e10\weights\best.pt",
    "yolol": r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26l_v4_strict_v2_e30\weights\best.pt",
    "rf640": r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_nano_640_e3_probe\checkpoint_best_total.pth",
    "rf704": r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_nano_640_e3_probe\checkpoint_best_total.pth",
    "small": r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_small_640_e5_probe\checkpoint_best_total.pth",
    "medium": r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_medium_640_e5_probe\checkpoint_best_total.pth",
}
RESOLUTIONS = {"rf640": 640, "rf704": 704, "small": 640, "medium": 640}
RESOLUTIONS["yolo800"] = 800


def main() -> None:
    pcs = {}
    for branch, filename in METRIC_FILES.items():
        data = json.loads((REPORTS / filename).read_text(encoding="utf-8"))
        pcs[branch] = data["per_class"] if "per_class" in data else data["overall"]["per_class"]
    names = sorted(next(iter(pcs.values())).keys())
    assignments = {branch: [] for branch in METRIC_FILES}
    for name in names:
        branch = max((pc.get(name, {}).get("AP50", 0.0), branch) for branch, pc in pcs.items())[1]
        assignments[branch].append(name)
    config = {
        "schema_version": 2,
        "selection_metric": "COCO AP50 on strict_v2 val; duplicate-free branches only",
        "default_conf": 0.25,
        "branches": {
            branch: {
                "kind": "rfdetr" if branch in {"rf640", "rf704", "small", "medium"} else "yolo",
                "weights": WEIGHTS[branch],
                "resolution": RESOLUTIONS.get(branch, 640),
                "classes": sorted(classes),
                **({"augment": True} if branch.endswith("_tta") else {}),
            }
            for branch, classes in assignments.items()
        },
    }
    OUT.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    cpu_branches = {"yolo", "v7clean", "v12clean", "yolol"}
    cpu_assignments = {branch: [] for branch in cpu_branches}
    for name in names:
        branch = max((pcs[branch].get(name, {}).get("AP50", 0.0), branch) for branch in cpu_branches)[1]
        cpu_assignments[branch].append(name)
    cpu_config = {
        "schema_version": 2,
        "selection_metric": "COCO AP50 on strict_v2 val; duplicate-free YOLO-only CPU fallback",
        "default_conf": 0.25,
        "branches": {
            branch: {"kind": "yolo", "weights": WEIGHTS[branch], "resolution": 640, "classes": sorted(classes)}
            for branch, classes in cpu_assignments.items()
        },
    }
    CPU_OUT.write_text(json.dumps(cpu_config, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"counts": {k: len(v) for k, v in assignments.items()}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
