import json, glob, os
base = r"reports/iter_baseline_1218/multi"
targets = ["synth_confuse_07","synth_confuse_10","synth_confuse_11","8531365","9243751","8851786","synth_reagent_management_04","synth_flammable_near_heat_02","synth_food_or_drink_05"]
for t in targets:
    files = glob.glob(os.path.join(base, f"*{t}*_report.json"))
    if not files:
        print("MISSING", t); continue
    d = json.load(open(files[0], encoding="utf-8"))
    cfg = d.get("config", {})
    facts = (cfg.get("risk_facts") or [{}])[0].get("facts", {})
    print("="*20, t)
    print("scene_zone:", facts.get("scene_zone"), "zones:", facts.get("zones"))
    print("ppe:", json.dumps(facts.get("ppe_checks") or facts.get("ppe_precheck"), ensure_ascii=False)[:700])
    print("reagent_checks:", json.dumps(facts.get("reagent_checks"), ensure_ascii=False)[:900])
    items = facts.get("items", [])
    for it in items:
        if it.get("name") == "未确认试剂" or it.get("is_reagent") or "试剂" in str(it.get("category","")):
            print("  ITEM:", json.dumps({k: it.get(k) for k in ("id","name","category","kind","source","confidence","evidence","location","label_status","label_check_complete","ghs_visible","label_text","open","sealed")}, ensure_ascii=False)[:500])
