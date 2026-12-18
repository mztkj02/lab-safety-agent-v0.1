import csv, glob, json, os, sys
sys.stdout.reconfigure(encoding="utf-8")
run = sys.argv[1] if len(sys.argv) > 1 else "reports/iter_baseline_1218/multi"
labels = {r["sample_id"]: r for r in csv.DictReader(open("data/web_labels_test.csv", encoding="utf-8-sig"))}
for p in sorted(glob.glob(f"{run}/*_report.json")):
    sid = os.path.basename(p).replace("_report.json", "")
    d = json.load(open(p, encoding="utf-8"))
    gt = labels.get(sid, {}).get("risk_type", "?")
    facts = (d["config"].get("risk_facts") or [{}])[0].get("facts", {})
    print(f"\n==== {sid} gt={gt}")
    print("  zones:", json.dumps(facts.get("zones"), ensure_ascii=False), "scene_zone:", facts.get("scene_zone"))
    for it in facts.get("items") or []:
        if any(k in str(it.get("category", "")) + str(it.get("kind", "")) + str(it.get("name", "")) for k in ("食品", "饮料", "杯", "food", "drink", "beverage", "保温", "咖啡", "奶茶")):
            print("  FOOD?:", json.dumps({k: it.get(k) for k in ("id", "name", "category", "kind", "is_food", "zone", "location", "confidence", "source", "non_consumable") if it.get(k) not in (None, "")}, ensure_ascii=False))
    for it in facts.get("items") or []:
        if it.get("category") == "试剂" or "reagent" in str(it.get("kind", "")) or "未确认" in str(it.get("name", "")):
            print("  REAG?:", json.dumps({k: it.get(k) for k in ("id", "name", "category", "kind", "source", "location", "evidence", "label_text", "confidence") if it.get(k) not in (None, "")}, ensure_ascii=False)[:600])
