import csv
for p in ["data/web_labels_test.csv","data/web_labels_dev.csv"]:
    print("#####", p)
    for row in csv.DictReader(open(p, encoding="utf-8-sig")):
        print(row.get("sample_id"), "|", row.get("risk_type"), "|", (row.get("evidence") or "")[:110], "|", (row.get("notes") or "")[:90])
