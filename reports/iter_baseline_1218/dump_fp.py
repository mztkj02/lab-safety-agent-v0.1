import json, glob, os, csv
def load(csvp, base):
    rows = list(csv.DictReader(open(csvp, encoding="utf-8-sig")))
    out = []
    for r in rows:
        sid = r["sample_id"]
        fs = glob.glob(os.path.join(base, f"*{sid}*_report.json"))
        if not fs: continue
        d = json.load(open(fs[0], encoding="utf-8"))
        facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
        out.append((sid, r, d, facts))
    return out
for csvp, base, tag in [("data/web_labels_dev.csv", "reports/iter_dev_baseline_1218/multi", "DEV"), ("data/web_labels_test.csv", "reports/iter_baseline_1218/multi", "TEST")]:
    print("#"*25, tag)
    for sid, r, d, facts in load(csvp, base):
        truth = r["risk_type"]
        rf = (d.get("config", {}).get("rule_findings") or [])
        conf = []
        for frame in rf:
            for f in frame.get("findings") or []:
                if f.get("status") == "confirmed":
                    conf.append((f.get("risk_type"), f.get("rule_id"), f.get("evidence","")[:40]))
        rtypes = sorted({c[0] for c in conf})
        if truth != "normal": continue
        if not rtypes: continue
        print("="*8, sid, "| confirmed:", rtypes, "|", r["evidence"][:55])
        items = {it.get("id"): it for it in facts.get("items", [])}
        for c in (facts.get("reagent_checks") or []):
            if c.get("label_status") in ("missing","detached","illegible","unreadable") and c.get("label_check_complete"):
                it = items.get(c.get("item_id"), {})
                print("   CHK:", c.get("item_id"), c.get("label_status"), "ghs=", c.get("ghs_visible"), "open=", c.get("open"), "| src=", it.get("source"), "kind=", it.get("kind"), "| ev=", str(it.get("evidence"))[:100])
        if "ppe_missing" in rtypes:
            print("   PPE:", json.dumps(facts.get("ppe_checks"), ensure_ascii=False)[:500])
        if "spill_or_obstruction" in rtypes:
            print("   SPILLS:", json.dumps(facts.get("spills"), ensure_ascii=False)[:350])
