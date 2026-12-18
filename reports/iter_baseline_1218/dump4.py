import json, glob, os
base = r"reports/iter_baseline_1218/multi"
for t in ["4031319","7230876","8442029","8531365","8851081","9243372","9243559","synth_confuse_07","synth_confuse_11","synth_reagent_management_02","synth_reagent_management_04","synth_reagent_management_05"]:
    files = glob.glob(os.path.join(base, f"*{t}*_report.json"))
    d = json.load(open(files[0], encoding="utf-8"))
    facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
    print("="*15, t)
    for it in facts.get("items", []):
        if it.get("name") == "未确认试剂" or it.get("is_reagent") or it.get("category") == "试剂" or "试剂" in str(it.get("category","")):
            print("  ", json.dumps({k: it.get(k) for k in ("id","name","source","confidence","evidence","location","label_status","label_check_complete","ghs_visible","open","sealed")}, ensure_ascii=False)[:420])
