import json, glob, csv
rows = {r["sample_id"].replace("web_",""): r for r in csv.DictReader(open("data/web_labels_dev.csv", encoding="utf-8-sig"))}
for sid in ["10187132","38093862","8442649","9243558","9629701","15831822","8532848","12285817","9574397"]:
    fs = glob.glob(f"reports/iter_dev_baseline_1218/multi/*{sid}*_report.json")
    d = json.load(open(fs[0], encoding="utf-8"))
    facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
    print("="*12, sid, "|", rows[sid]["evidence"][:70])
    print("   yolo:", [(x.get("name"), x.get("confidence")) for x in (d.get("lab_items") or [])][:22])
    items = {it.get("id"): it for it in facts.get("items", [])}
    for c in (facts.get("reagent_checks") or []):
        it = items.get(c.get("item_id"), {})
        print("   CHK:", c.get("item_id"), c.get("label_status"), "complete=", c.get("label_check_complete"), "ghs=", c.get("ghs_visible"), "open=", c.get("open"), "sealed=", c.get("sealed"), "conf=", c.get("confidence"))
        print("        item src=", it.get("source"), "kind=", it.get("kind"), "cat=", it.get("category"), "| ev=", str(it.get("evidence"))[:150])
    if "ppe_missing" in str([f.get("risk_type") for f in d.get("findings") or []]):
        print("   PPE:", json.dumps(facts.get("ppe_checks"), ensure_ascii=False)[:600])
