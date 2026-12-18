import csv
for p in ["data/web_labels_test.csv","data/web_labels_dev.csv"]:
    print("#####", p)
    for row in csv.DictReader(open(p, encoding="utf-8-sig")):
        sid = row.get("sample_id","")
        if any(k in sid for k in ["confuse","reagent","flammable","food","spill","ppe"]):
            print(sid, "|", row.get("risk_type"), "|", (row.get("note") or row.get("notes") or row.get("description") or "")[:160])
