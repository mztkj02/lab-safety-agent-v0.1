import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
OUT = ROOT / "reports/real_ehs_blind_v2_adjudication"
first = list(csv.DictReader((ROOT / "reports/real_ehs_blind_v2_candidates/first_pass_labels.csv").open(encoding="utf-8-sig")))
second = {r["sample_id"]: r for r in csv.DictReader((OUT / "second_pass_labels.csv").open(encoding="utf-8-sig"))}
kimi = {json.loads(l)["sample_id"]: json.loads(l) for l in (OUT / "kimi_third_pass.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
assert len(first) == 147 and len(second) == 147 and len(kimi) == 105
prov = []
hard = []
for x in first:
    sid = x["sample_id"]
    fs = (x.get("visual_status") or "").strip().lower()
    ss = (second[sid].get("visual_status") or "").strip().lower()
    third = kimi.get(sid, {}).get("third", {})
    ks = (third.get("visual_status") or "").strip().lower()
    if fs == ss:
        status = fs
        basis = "first=second"
    else:
        status = ks
        basis = "kimi_third_pass"
        if ks and ks not in {fs, ss}:
            hard.append({"sample_id": sid, "first": fs, "second": ss, "kimi": ks,
                         "first_risk_type": x.get("risk_type", ""), "second_risk_type": second[sid].get("risk_type", ""),
                         "kimi_risk_type": third.get("risk_type", ""), "kimi_evidence": third.get("evidence_visual", ""),
                         "kimi_confidence": third.get("confidence", "")})
    prov.append({
        "sample_id": sid, "file_path": x["file_path"], "sha256": x["sha256"],
        "provisional_status": status, "basis": basis,
        "first_status": fs, "second_status": ss, "kimi_status": ks,
        "risk_type": third.get("risk_type", "") if ks else x.get("risk_type", ""),
        "provisional_risk_type": third.get("risk_type", "") if basis == "kimi_third_pass" else x.get("risk_type", ""),
        "kimi_evidence": third.get("evidence_visual", ""), "kimi_location": third.get("location", ""),
        "kimi_confidence": third.get("confidence", ""),
        "authorization_status": x.get("authorization_status", ""), "freeze_eligible": x.get("freeze_eligible", ""),
        "is_gold": "false", "note": "provisional only; human adjudication + authorization required",
    })
with (OUT / "provisional_labels_third_pass.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(prov[0].keys())); w.writeheader(); w.writerows(prov)
with (OUT / "kimi_hard_disagreements.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(hard[0].keys())); w.writeheader(); w.writerows(hard)
summary = {
    "samples": len(prov),
    "basis_counts": dict(Counter(r["basis"] for r in prov)),
    "provisional_status_counts": dict(Counter(r["provisional_status"] for r in prov)),
    "hard_disagreements_kimi_differs_from_both": len(hard),
    "gold": False, "freeze_allowed": False,
    "note": "Kimi third-pass is a model adjudicator, not human gold; authorization pending_permission, freeze_eligible false.",
}
(OUT / "provisional_labels_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=2))
