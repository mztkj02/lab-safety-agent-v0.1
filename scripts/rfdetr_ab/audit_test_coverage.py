from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "reports" / "rfdetr_ab" / "clean_router_test_once.json"
OUT = ROOT / "reports" / "rfdetr_ab" / "test_coverage_audit.json"
SAFETY_CLASSES = {"gloves", "goggles", "lab_coat", "face_shield", "respirator", "fire_extinguisher", "fire_blanket", "eyewash", "safety_shower", "first_aid_kit", "fume_hood", "sharps_container"}


def main() -> int:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    per_class = report["per_class"]
    zero = sorted(name for name, row in per_class.items() if row["gt_instances"] == 0)
    safety = {name: per_class[name]["gt_instances"] for name in sorted(SAFETY_CLASSES)}
    total_gt = sum(row["gt_instances"] for row in per_class.values())
    vessel_share = per_class.get("vessel", {}).get("gt_instances", 0) / total_gt
    audit = {
        "class_count": len(per_class),
        "classes_with_gt": len(per_class) - len(zero),
        "zero_gt_classes": zero,
        "zero_gt_count": len(zero),
        "safety_class_gt": safety,
        "safety_classes_with_gt": sum(value > 0 for value in safety.values()),
        "vessel_instance_share": vessel_share,
        "map_small": report["metrics"]["mAP_small"],
        "note": "Overall mAP is dominated by glassware; PPE and safety-facility coverage is absent or minimal.",
    }
    OUT.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(audit, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
