import json, glob, os
for run in ["reports/iter_baseline_1218/multi", "reports/iter_dev_baseline_1218/multi"]:
    print("="*30, run)
    for f in sorted(glob.glob(os.path.join(run, "*_report.json"))):
        rep = json.load(open(f, encoding="utf-8"))
        sid = rep.get("sample_id")
        facts = (rep.get("config",{}).get("risk_facts") or [{}])[0].get("facts", {})
        rc = facts.get("reagent_checks") or []
        items = {it.get("id"): it for it in facts.get("items", [])}
        nh = [it.get("id") for it in facts.get("items", []) if it.get("near_heat") is True]
        if rc or nh:
            print("--", sid, "near_heat:", nh)
            for c in rc:
                it = items.get(c.get("item_id"), {})
                print("   CHK", c.get("item_id"), "| status=", c.get("label_status"), "complete=", c.get("label_check_complete"), "ghs=", c.get("ghs_visible"), "open=", c.get("open"), "sealed=", c.get("sealed"), "conf=", c.get("confidence"), "| name=", it.get("name"), "| ev=", str(it.get("evidence"))[:80])
