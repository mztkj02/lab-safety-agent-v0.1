import json, glob, csv
for csvp, base, tag in [("data/web_labels_dev.csv", "reports/iter_dev_baseline_1218/multi", "DEV"), ("data/web_labels_test.csv", "reports/iter_baseline_1218/multi", "TEST")]:
    print("#"*20, tag)
    for r in csv.DictReader(open(csvp, encoding="utf-8-sig")):
        if r["risk_type"] not in ("ppe_missing","normal"): continue
        sid = r["sample_id"].replace("web_","")
        fs = glob.glob(f"{base}/*{sid}*_report.json")
        if not fs: continue
        d = json.load(open(fs[0], encoding="utf-8"))
        facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
        ppe = facts.get("ppe_checks") or []
        yolo = [(x.get("name"), x.get("confidence")) for x in (d.get("lab_items") or []) if x.get("name") in ("护目镜","实验手套","实验服","防护面罩","防毒面具")]
        if not ppe and r["risk_type"] == "normal": continue
        print("="*8, sid, r["risk_type"], "|", r["evidence"][:70])
        print("   ppe:", json.dumps(ppe, ensure_ascii=False)[:400])
        print("   yolo_ppe:", yolo)
