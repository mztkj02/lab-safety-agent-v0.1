"""189-report dev shadow: old HEAD risk_rules vs new audit-enabled risk_rules."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
TMP = Path(r"D:\XHHinfo\tmp")
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

old_text = subprocess.run(["git", "show", "af36f39:src/risk_rules.py"], cwd=ROOT, capture_output=True, check=True).stdout
old_path = TMP / "risk_rules_head_before_audit.py"
old_path.write_bytes(old_text)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("risk_rules_head_before_audit", old_path)
new = load("risk_rules_after_audit", SRC / "risk_rules.py")

DECISION_KEYS = (
    "risk_type", "rule_id", "matched_rule_ids", "status", "severity", "confidence",
    "evidence", "location", "uncertainty", "recommendation", "source_image", "instance_id",
)


def project(rows):
    return [tuple((r.get(k) if not isinstance(r.get(k), (dict, list)) else json.dumps(r.get(k), ensure_ascii=False, sort_keys=True)) for k in DECISION_KEYS) for r in rows]


def audit_signature(rows):
    sig = []
    for r in rows:
        chain = r.get("evidence_chain") or []
        sig.append((
            r.get("fastpath", ""), r.get("label_check_complete"), r.get("human_review_reason", ""),
            r.get("human_review_prompt", ""), r.get("evidence_caveat", ""),
            r.get("needs_human_review"),
            tuple((e.get("fact"), e.get("source")) for e in chain if isinstance(e, dict)),
        ))
    return sig


GROUPS = [
    ("clean", ROOT / "reports/risk_parallel/clean_synthetic_dev_eval_final/multi", 140),
    ("normal", ROOT / "reports/risk_parallel/normal30_final2/multi", 30),
    ("real_ehs", ROOT / "reports/risk_parallel/real_ehs_clear_verified_final2/multi", 19),
]
report = {"groups": {}, "changed": []}
total = 0
for name, d, expected in GROUPS:
    files = sorted(d.glob("*_report.json"))
    dec_changed = []
    audit_changed = []
    confirmed_counts = {"old": 0, "new": 0}
    for p in files:
        total += 1
        data = json.loads(p.read_text(encoding="utf-8"))
        facts = (data.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
        old_rows = old.evaluate_risk(json.loads(json.dumps(facts)))
        new_rows = new.evaluate_risk(json.loads(json.dumps(facts)))
        confirmed_counts["old"] += sum(r.get("status") == "confirmed" for r in old_rows)
        confirmed_counts["new"] += sum(r.get("status") == "confirmed" for r in new_rows)
        if project(old_rows) != project(new_rows):
            dec_changed.append(data.get("sample_id") or p.stem)
        if audit_signature(old_rows) != audit_signature(new_rows):
            audit_changed.append(data.get("sample_id") or p.stem)
    report["groups"][name] = {
        "reports": len(files), "expected": expected, "decision_changed": dec_changed,
        "audit_changed": audit_changed, "confirmed_counts": confirmed_counts,
    }
    print(name, len(files), "decision_changed", len(dec_changed), "audit_changed", len(audit_changed), confirmed_counts)
    print(" audit changed ids:", audit_changed[:10])
print("total reports", total)
(ROOT / "reports/fusion/shelf_audit_implementation_shadow.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

