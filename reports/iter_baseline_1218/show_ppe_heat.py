import json
for run in ["reports/iter_baseline_1218/iter_baseline_1218_ppe_heat.json", "reports/iter_dev_baseline_1218/iter_dev_baseline_1218_ppe_heat.json"]:
    print("="*30, run)
    for r in json.load(open(run, encoding="utf-8")):
        if r["truth"] in ("ppe_missing","normal") or r["heat"] or r["spills"]:
            print("--", r["sid"], "|", r["truth"], "|", r["note"][:50])
            for p in r["ppe"]:
                print("   PPE:", json.dumps(p, ensure_ascii=False)[:230])
            for h in r["heat"]:
                print("   HEAT:", h.get("id"), "active=", h.get("active"), "|", str(h.get("evidence"))[:90])
            for s in r["spills"]:
                print("   SPILL:", json.dumps({k:s.get(k) for k in ("id","location","liquid_visible","bounded","reflection_only","in_walkway","evidence")}, ensure_ascii=False)[:260])
