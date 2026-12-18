"""Rank provisional-no blind_v2 samples for human miss review; never changes labels."""
import csv, json
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
OUT = ROOT / "reports/real_ehs_blind_v2_adjudication"
prov = list(csv.DictReader((OUT / "provisional_labels_third_pass.csv").open(encoding="utf-8-sig")))
first = {r["sample_id"]: r for r in csv.DictReader((ROOT / "reports/real_ehs_blind_v2_candidates/first_pass_labels.csv").open(encoding="utf-8-sig"))}
second = {r["sample_id"]: r for r in csv.DictReader((OUT / "second_pass_labels.csv").open(encoding="utf-8-sig"))}
rows = []
for row in prov:
    if row["provisional_status"] != "no":
        continue
    sid = row["sample_id"]
    a, b = first[sid], second[sid]
    types = [x for x in {a.get("risk_type", ""), b.get("risk_type", ""), row.get("provisional_risk_type", "")} if x]
    # Triage heuristic only: earlier yes/partial + safety-relevant risk types; not a probability.
    score = (4 if a["visual_status"] == "yes" else 2 if a["visual_status"] == "partial" else 0)
    score += (3 if b["visual_status"] == "yes" else 1 if b["visual_status"] == "partial" else 0)
    score += max((4 if t == "flammable_near_heat" else 2 if t == "reagent_management" else 1 for t in types), default=0)
    reasons = [f"首标={a['visual_status']} / 二标={b['visual_status']} / Kimi=no"]
    if types:
        reasons.append("候选类型=" + ",".join(types))
    rows.append({
        "sample_id": sid, "triage_score": score, "first_status": a["visual_status"], "second_status": b["visual_status"],
        "kimi_status": row["kimi_status"], "risk_types": types, "file_path": a["file_path"], "sha256": a["sha256"],
        "first_evidence": a.get("issue_description_visual", ""), "second_evidence": b.get("evidence_visual", ""),
        "kimi_evidence": row.get("kimi_evidence", ""), "triage_reason": "；".join(reasons),
        "human_visual_status": "", "human_risk_type": "", "human_evidence_visual": "", "reviewer": "", "reviewed_at": "",
    })
rows.sort(key=lambda x: (-x["triage_score"], x["sample_id"]))
for idx, row in enumerate(rows, 1):
    row["priority"] = "P1" if idx <= 10 else "P2"
report = {
    "kind": "provisional_no_miss_review", "count": len(rows), "priority_top10": len([r for r in rows if r["priority"] == "P1"]),
    "gold": False, "freeze_allowed": False,
    "note": "Heuristic triage only, not model evaluation or gold. Original labels/images unchanged. Authorization pending_permission.",
    "rows": rows,
}
(OUT / "no_label_risk_scan.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
fields = list(rows[0].keys())
with (OUT / "no_label_human_review.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
lines = ["# blind_v2 临时 no 漏报复核候选（非金标）", "", f"共 {len(rows)} 条，按人工复核启发式排序；前10为P1。模型no不等于真no，未改任何标签。", "", "| 优先级 | sample | 首标/二标/Kimi | 类型 | 理由 |", "|---|---|---|---|---|"]
for row in rows[:10]:
    lines.append(f"| {row['priority']} | {row['sample_id']} | {row['first_status']}/{row['second_status']}/{row['kimi_status']} | {','.join(row['risk_types'])} | {row['triage_reason']} |")
(ROOT / "reports/fusion/blind_v2_no_risk_scan.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(json.dumps({"count": len(rows), "top10": [r["sample_id"] for r in rows[:10]]}, ensure_ascii=False))
