import json, glob, os
base = r"reports/iter_dev_baseline_1218/multi"
for t in ["synth_flammable_near_heat_01","synth_flammable_near_heat_05","synth_flammable_near_heat_06","synth_food_or_drink_01","synth_food_or_drink_02","synth_food_or_drink_06","synth_reagent_management_06"]:
    files = glob.glob(os.path.join(base, f"*{t}*_report.json"))
    d = json.load(open(files[0], encoding="utf-8"))
    facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
    print("="*15, t)
    print(" scene:", facts.get("scene_zone"), "zones:", json.dumps(facts.get("zones"), ensure_ascii=False)[:300])
    for it in facts.get("items", []):
        k = it.get("kind"); n = it.get("name")
        if k in ("heat_source","flammable","combustible","flammable_or_combustible","food","drink","beverage") or n == "未确认试剂" or any(x in str(n) for x in ("火焰","灯","加热","杯","咖啡","奶茶","纸","抹布","乙醇","溶剂","桶","保温")):
            print("   ITEM:", json.dumps({x: it.get(x) for x in ("id","name","kind","category","source","confidence","active","hazard_class","material","evidence","label_status","label_check_complete","ghs_visible","open","sealed")}, ensure_ascii=False)[:450])
    print(" relations:", json.dumps(facts.get("relations"), ensure_ascii=False)[:500])
    print(" reagent_checks:", json.dumps(facts.get("reagent_checks"), ensure_ascii=False)[:500])
