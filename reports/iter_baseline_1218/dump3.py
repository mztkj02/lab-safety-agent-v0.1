import json, glob, os, csv
base = r"reports/iter_baseline_1218/multi"
rows = list(csv.DictReader(open("data/web_labels_test.csv", encoding="utf-8-sig")))
for r in rows:
    sid = r["sample_id"]
    if r["risk_type"] not in ("ppe_missing","spill_or_obstruction","flammable_near_heat"):
        continue
    files = glob.glob(os.path.join(base, f"*{sid}*_report.json"))
    if not files: continue
    d = json.load(open(files[0], encoding="utf-8-sig"))
    cfg = d.get("config", {})
    facts = (cfg.get("risk_facts") or [{}])[0].get("facts", {})
    print("="*15, sid, r["risk_type"], "|", r["evidence"][:60])
    if r["risk_type"] == "ppe_missing":
        print("  ppe:", json.dumps(facts.get("ppe_checks") or facts.get("ppe_precheck"), ensure_ascii=False)[:600])
    if r["risk_type"] == "spill_or_obstruction":
        print("  spills:", json.dumps(facts.get("spills"), ensure_ascii=False)[:500])
        print("  obstructions:", json.dumps(facts.get("obstructions"), ensure_ascii=False)[:400])
    if r["risk_type"] == "flammable_near_heat":
        print("  relations:", json.dumps(facts.get("relations"), ensure_ascii=False)[:600])
        for it in facts.get("items", []):
            if it.get("kind") in ("heat_source","flammable","combustible","flammable_or_combustible") or it.get("name") in ("卷纸","乙醇","塑料桶","纸张","抹布","量筒顶部火焰","黑色加热设备") or "火焰" in str(it.get("name","")) or "加热" in str(it.get("name","")):
                print("   ITEM:", json.dumps({k: it.get(k) for k in ("id","name","kind","category","source","confidence","active","hazard_class","material","evidence")}, ensure_ascii=False)[:400])


