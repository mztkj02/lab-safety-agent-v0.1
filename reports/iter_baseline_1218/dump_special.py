import json, glob
for pat in ["*8851786*", "*flammable_near_heat_03*"]:
    fs = glob.glob("reports/iter_baseline_1218/multi/"+pat+"_report.json")
    if not fs: print(pat, "not in test"); continue
    d = json.load(open(fs[0], encoding="utf-8"))
    print("="*20, fs[0])
    facts = (d.get("config",{}).get("risk_facts") or [{}])[0].get("facts", {})
    print("PPE:", json.dumps(facts.get("ppe_checks"), ensure_ascii=False)[:2000])
    print("REAGENT_CHECKS:", json.dumps(facts.get("reagent_checks"), ensure_ascii=False)[:2000])
    for it in facts.get("items", []):
        print("  ITEM", it.get("id"), "|", it.get("kind"), "|", it.get("source"), "|", str(it.get("evidence"))[:100])
    print("SUMMARY:", json.dumps(d.get("summary"), ensure_ascii=False)[:400])
    print("TOP FINDINGS:", json.dumps([{k:f.get(k) for k in ("risk_type","status","severity","evidence","rule_ids")} for f in d.get("findings",[])], ensure_ascii=False)[:800])
