import json, glob
for base, sids in [("reports/iter_baseline_1218/multi", ["synth_reagent_management_02","synth_reagent_management_04","synth_reagent_management_05"]), ("reports/iter_dev_baseline_1218/multi", ["synth_reagent_management_01","synth_reagent_management_03","synth_reagent_management_06","synth_confuse_01","synth_confuse_02","synth_confuse_08","synth_confuse_12"])]:
    for sid in sids:
        fs = glob.glob(f"{base}/*{sid}*_report.json")
        if not fs: continue
        d = json.load(open(fs[0], encoding="utf-8"))
        facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
        print("="*10, sid)
        print(" ITEMS:", json.dumps([{k: it.get(k) for k in ("id","name","kind","category","source","evidence","location")} for it in facts.get("items", []) if it.get("source")!="yolo"], ensure_ascii=False)[:1800])
        print(" CHECKS:", json.dumps([{k: c.get(k) for k in ("item_id","label_status","label_check_complete","ghs_visible","label_text","open","sealed","placement")} for c in (facts.get("reagent_checks") or [])], ensure_ascii=False)[:1200])
        rules = (d.get("config", {}).get("rule_findings") or [{}])[0].get("findings", [])
        print(" RULES:", [(r.get("rule_id"), r.get("status"), r.get("confidence"), r.get("item_id")) for r in rules if r.get("risk_type")=="reagent_management"])
