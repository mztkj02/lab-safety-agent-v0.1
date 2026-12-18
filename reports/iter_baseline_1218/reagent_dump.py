import json, glob, os
from pathlib import Path

for run in ["reports/iter_baseline_1218/multi", "reports/iter_dev_baseline_1218/multi"]:
    print("="*20, run)
    for f in sorted(glob.glob(os.path.join(run, "*_report.json"))):
        rep = json.load(open(f, encoding="utf-8"))
        sid = rep.get("sample_id")
        facts = (rep.get("config",{}).get("risk_facts") or [{}])[0].get("facts", {})
        rows = []
        for it in facts.get("items", []):
            if it.get("is_reagent") or "试剂" in str(it.get("name","")):
                rows.append({k: it.get(k) for k in ("id","name","kind","source","label_status","label_check_complete","ghs_visible","open","sealed","label_text","reagent_check_source","label_check_source")})
        rf = []
        for fr in (rep.get("config",{}).get("rule_findings") or [{}])[0].get("findings", []):
            if str(fr.get("rule_id","")).startswith("RR-REAGENT"):
                rf.append((fr.get("rule_id"), fr.get("status"), fr.get("confidence"), (fr.get("evidence") or "")[:50]))
        print(sid, "|", json.dumps(rows, ensure_ascii=False)[:600])
        print("   RULES:", rf)
