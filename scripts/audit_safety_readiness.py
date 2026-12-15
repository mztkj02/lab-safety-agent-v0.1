from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "reports" / "safety_test" / "eval_labels_summary.json"
OUT = ROOT / "reports" / "safety_test" / "readiness_report.json"


def main() -> int:
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    counts = summary.get("counts", {})
    blockers = []
    if not summary.get("complete"):
        blockers.append(f"{summary.get('skipped', 0)} labeled rows are still pending")
    if counts.get("normal", 0) == 0:
        blockers.append("no normal negative samples")
    if counts.get("container_bulging", 0) == 0:
        blockers.append("no adjudicated container_bulging positive samples")
    if summary.get("uncovered", 0):
        blockers.append(f"{summary['uncovered']} uncovered other-risk labels")
    report = {
        "evaluation_ready": bool(summary.get("evaluation_ready")),
        "input_rows": summary.get("input_rows"),
        "valid_samples": summary.get("samples"),
        "counts": counts,
        "blockers": blockers,
        "resume_condition": "Complete pending labels, add normal negatives, adjudicate #9, and add container_bulging positives.",
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
