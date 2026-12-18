import csv, json
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
first_p = ROOT / "reports/real_ehs_blind_v2_candidates/first_pass_labels.csv"
second_p = ROOT / "reports/real_ehs_blind_v2_adjudication/second_pass_labels.csv"
outdir = ROOT / "reports/real_ehs_blind_v2_adjudication"

def read(p):
    return list(csv.DictReader(p.open(encoding="utf-8-sig")))

a, b = read(first_p), read(second_p)
assert len(a) == len(b) == 147
b_by = {r["sample_id"]: r for r in b}
assert len(b_by) == 147
assert {r["sample_id"] for r in a} == set(b_by)
assert all(r["sha256"] == b_by[r["sample_id"]]["sha256"] for r in a)

def norm(s):
    s = (s or "").strip().lower()
    if s in {"yes", "partial", "no"}:
        return s
    return s or "blank"

pairs = Counter((norm(x["visual_status"]), norm(b_by[x["sample_id"]]["visual_status"])) for x in a)
statuses = ["yes", "partial", "no"]
exact = sum(pairs[(s, s)] for s in statuses)
# binary: treat partial as positive? Report both.
binmap = {"yes": True, "partial": True, "no": False}
bin_agree = sum(1 for x in a if binmap.get(norm(x["visual_status"])) == binmap.get(norm(b_by[x["sample_id"]]["visual_status"])))
# positive type agreement where both first and second say yes/partial with a risk_type
both_positive = [x for x in a if norm(x["visual_status"]) in {"yes", "partial"} and norm(b_by[x["sample_id"]]["visual_status"]) in {"yes", "partial"}]
type_agree = sum(1 for x in both_positive if (x.get("risk_type") or "").strip() == (b_by[x["sample_id"]].get("risk_type") or "").strip())
summary = {
    "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    "samples": len(a),
    "exact_three_class_agreement": {"count": exact, "rate": round(exact / len(a), 4)},
    "binary_positive_agreement_treating_partial_as_positive": {"count": bin_agree, "rate": round(bin_agree / len(a), 4)},
    "both_positive": len(both_positive),
    "risk_type_exact_agreement_among_both_positive": {"count": type_agree, "rate": round(type_agree / len(both_positive), 4) if both_positive else None},
    "status_pair_counts": [{"first": k[0], "second": k[1], "count": v} for k, v in sorted(pairs.items())],
    "disagreements": len(a) - exact,
    "note": "Agreement only; no adjudication/freeze. Second-pass reader was exposed to aggregate first-pass statistics; see pre_annotation_audit.",
}
(outdir / "agreement_report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
conflict_rows = []
for x in a:
    y = b_by[x["sample_id"]]
    if norm(x["visual_status"]) != norm(y["visual_status"]):
        conflict_rows.append({
            "sample_id": x["sample_id"], "first_status": norm(x["visual_status"]), "second_status": norm(y["visual_status"]),
            "first_risk_type": x.get("risk_type", ""), "second_risk_type": y.get("risk_type", ""),
            "first_evidence": x.get("issue_description_visual", ""), "second_evidence": y.get("evidence_visual", ""),
            "authorization_status": x.get("authorization_status", ""), "freeze_eligible": x.get("freeze_eligible", ""),
        })
with (outdir / "disagreements.csv").open("w", encoding="utf-8-sig", newline="") as f:
    if conflict_rows:
        w = csv.DictWriter(f, fieldnames=list(conflict_rows[0].keys())); w.writeheader(); w.writerows(conflict_rows)
lines = ["# blind_v2 双标一致率报告（未仲裁）", "",
         f"- samples: {len(a)}",
         f"- three-class exact: {exact}/{len(a)} = {exact/len(a):.1%}",
         f"- binary positive (partial counted positive): {bin_agree}/{len(a)} = {bin_agree/len(a):.1%}",
         f"- both positive: {len(both_positive)}, risk_type exact among both positive: {type_agree}/{len(both_positive)} = {type_agree/len(both_positive):.1%}" if both_positive else "- both positive: 0",
         f"- disagreements: {len(conflict_rows)}",
         "", "## Status pair counts", "", "| first \\ second | yes | partial | no |", "|---|---:|---:|---:|"]
for fs in statuses:
    lines.append("| " + fs + " | " + " | ".join(str(pairs[(fs, ss)]) for ss in statuses) + " |")
lines += ["", "## Boundary", "",
          "- This is agreement only, not arbitration and not a freeze.",
          "- Second-pass annotator saw aggregate first-pass statistics before locking (see pre_annotation_audit.json); this limits independence.",
          "- Every source image is official-page public but has no open license: authorization_status = pending_permission, freeze_eligible = false.",
          "- No risk model has been run on this candidate set. Do not call it a blind test result yet."]
(outdir / "agreement_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=2))
