import json, glob
f = glob.glob("reports/iter_baseline_1218/multi/*synth_flammable_near_heat_03*_report.json")[0]
d = json.load(open(f, encoding="utf-8"))
facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
print("ITEMS:")
for it in facts.get("items", []):
    print(" ", json.dumps({k: it.get(k) for k in ("id","name","kind","category","material","hazard_class","active","source","evidence")}, ensure_ascii=False)[:260])
print("RELS:", json.dumps(facts.get("relations"), ensure_ascii=False))
print("ZONES:", facts.get("zones"), facts.get("scene_zone"))
print("RULE_FINDINGS:")
for r in (d.get("config", {}).get("rule_findings") or [{}])[0].get("findings", []):
    print(" ", r.get("rule_id"), r.get("status"), r.get("severity"), r.get("confidence"), "|", str(r.get("uncertainty"))[:140])
