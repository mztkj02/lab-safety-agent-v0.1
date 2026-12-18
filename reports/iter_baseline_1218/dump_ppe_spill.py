import json, glob
for base in ["reports/iter_baseline_1218/multi", "reports/iter_dev_baseline_1218/multi"]:
    for f in sorted(glob.glob(base+"/*_report.json")):
        d = json.load(open(f, encoding="utf-8"))
        facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
        ppe = facts.get("ppe_precheck") or facts.get("ppe_checks") or []
        spills = facts.get("spills") or []
        if not ppe and not spills: continue
        print("="*8, d.get("sample_id"), base.split("/")[1])
        for p in ppe:
            print("  PPE:", json.dumps(p, ensure_ascii=False)[:400])
        for s in spills:
            print("  SPILL:", json.dumps(s, ensure_ascii=False)[:400])
