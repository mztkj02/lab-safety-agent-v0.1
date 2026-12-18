import json, glob
f = glob.glob("reports/iter_baseline_1218/multi/*4031319*_report.json")[0]
d = json.load(open(f, encoding="utf-8"))
facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
print("ITEMS:")
for it in facts.get("items", []):
    print(" ", json.dumps({k: it.get(k) for k in ("id","name","kind","category","source","is_reagent","label_status","label_check_complete","ghs_visible","label_text","open","sealed","label_check_source","reagent_check_source","label_check_confidence","confidence")}, ensure_ascii=False))
print("REAGENT_CHECKS:", json.dumps(facts.get("reagent_checks") or facts.get("reagent_precheck"), ensure_ascii=False)[:1500])
print("RULE_FINDINGS:")
for r in (d.get("config", {}).get("rule_findings") or [{}])[0].get("findings", []):
    print(" ", json.dumps({k: r.get(k) for k in ("rule_id","status","severity","confidence","evidence","item_id")}, ensure_ascii=False)[:400])
