import json, glob
for base in ["reports/iter_baseline_1218/multi", "reports/iter_dev_baseline_1218/multi"]:
    for f in sorted(glob.glob(base+"/*_report.json")):
        d = json.load(open(f, encoding="utf-8"))
        facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
        items = facts.get("items", [])
        checks = facts.get("reagent_checks") or []
        unc = [it for it in items if it.get("source") == "vlm_unconfirmed" or it.get("name") == "未确认试剂" or "未确认" in str(it.get("name"))]
        if not unc: continue
        print("="*8, d.get("sample_id"), base.split("/")[1])
        for it in unc:
            print("  ITEM:", it.get("id"), "|", it.get("kind"), "|", str(it.get("evidence"))[:150], "| loc:", str(it.get("location"))[:60])
        for c in checks:
            if any(c.get("item_id")==it.get("id") for it in unc):
                print("  CHK:", json.dumps({k: c.get(k) for k in ("item_id","label_status","label_check_complete","ghs_visible","label_text","open","sealed","placement","confidence")}, ensure_ascii=False))
        rules = (d.get("config", {}).get("rule_findings") or [{}])[0].get("findings", [])
        print("  RULES:", [(r.get("rule_id"), r.get("status"), r.get("confidence")) for r in rules if r.get("risk_type")=="reagent_management"])
