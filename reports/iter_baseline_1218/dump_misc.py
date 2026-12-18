import json, glob, csv
def get(base, sid):
    fs = glob.glob(f"{base}/*{sid}*_report.json")
    d = json.load(open(fs[0], encoding="utf-8"))
    return d, (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
for base, sid in [("reports/iter_baseline_1218/multi","synth_confuse_10"),("reports/iter_baseline_1218/multi","synth_confuse_17"),("reports/iter_dev_baseline_1218/multi","synth_confuse_17"),("reports/iter_dev_baseline_1218/multi","synth_confuse_02"),("reports/iter_dev_baseline_1218/multi","synth_confuse_06"),("reports/iter_dev_baseline_1218/multi","synth_confuse_03"),("reports/iter_dev_baseline_1218/multi","synth_reagent_management_03"),("reports/iter_baseline_1218/multi","synth_confuse_14")]:
    try:
        d, facts = get(base, sid)
    except IndexError:
        continue
    print("="*12, sid, base.split("/")[1])
    if sid == "synth_confuse_10":
        print("  spills:", json.dumps(facts.get("spills"), ensure_ascii=False))
        print("  scene:", facts.get("scene_zone"))
    if sid == "synth_confuse_17":
        print("  items:", json.dumps([{k: it.get(k) for k in ("id","name","kind","category","source","evidence","location")} for it in facts.get("items", [])], ensure_ascii=False)[:900])
        print("  checks:", json.dumps(facts.get("reagent_checks"), ensure_ascii=False)[:500])
    if sid in ("synth_confuse_02","synth_confuse_06"):
        print("  items:", json.dumps([{k: it.get(k) for k in ("id","name","kind","category","source","evidence","location","label_status","ghs_visible")} for it in facts.get("items", [])], ensure_ascii=False)[:1000])
        print("  checks:", json.dumps(facts.get("reagent_checks"), ensure_ascii=False)[:500])
    if sid == "synth_confuse_03":
        print("  items:", json.dumps([{k: it.get(k) for k in ("id","name","kind","category","source","evidence","active")} for it in facts.get("items", [])], ensure_ascii=False)[:900])
        print("  relations:", json.dumps(facts.get("relations"), ensure_ascii=False)[:500])
    if sid == "synth_reagent_management_03":
        for frame in (d.get("config", {}).get("rule_findings") or []):
            for f in frame.get("findings") or []:
                if f.get("risk_type") == "reagent_management":
                    print("  RULE:", f.get("rule_id"), f.get("status"), f.get("confidence"), "|", str(f.get("evidence"))[:80])
        print("  findings:", [(f.get("risk_type"), f.get("status"), f.get("confidence")) for f in d.get("findings") or []])
    if sid == "synth_confuse_14":
        print("  items:", json.dumps([{k: it.get(k) for k in ("id","name","kind","category","source","evidence","location")} for it in facts.get("items", [])], ensure_ascii=False)[:800])
        print("  checks:", json.dumps(facts.get("reagent_checks"), ensure_ascii=False)[:400])
