import json, glob, os
targets = ["flammable_near_heat_01","flammable_near_heat_05","flammable_near_heat_06","food_or_drink_01","food_or_drink_02","food_or_drink_06","reagent_management_01","reagent_management_03","reagent_management_06","confuse_03","confuse_09"]
for run in ["reports/iter_dev_baseline_1218/multi"]:
    for t in targets:
        fs = glob.glob(os.path.join(run, "*"+t+"*_report.json"))
        if not fs: print(t, "NO"); continue
        d = json.load(open(fs[0], encoding="utf-8"))
        facts = (d.get("config",{}).get("risk_facts") or [{}])[0].get("facts", {})
        print("="*10, t)
        print("ITEMS:", json.dumps([{k:it.get(k) for k in ("id","name","kind","material","hazard_class","active","source","evidence")} for it in facts.get("items",[])], ensure_ascii=False)[:1800])
        print("RELS:", json.dumps(facts.get("relations"), ensure_ascii=False)[:900])
        print("ZONES:", facts.get("zones"), "| scene:", facts.get("scene_zone"))
        print("SPILLS:", json.dumps(facts.get("spills"), ensure_ascii=False)[:400])
        for fr in (d.get("config",{}).get("rule_findings") or [{}])[0].get("findings", []):
            if fr.get("rule_id","").startswith(("RR-FLAMMABLE","RR-FOOD","RR-REAGENT")):
                print("  RULE", fr.get("rule_id"), fr.get("status"), fr.get("confidence"), "|", (fr.get("evidence") or "")[:60], "|", (fr.get("uncertainty") or "")[:120])
