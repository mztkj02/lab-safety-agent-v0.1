import csv, glob, json, os, sys
sys.stdout.reconfigure(encoding="utf-8")
run = sys.argv[1] if len(sys.argv) > 1 else "reports/iter_baseline_1218/multi"
labels = {r["sample_id"]: r["risk_type"] for r in csv.DictReader(open("data/web_labels_test.csv", encoding="utf-8-sig"))}
for p in sorted(glob.glob(f"{run}/*_report.json")):
    sid = os.path.basename(p).replace("_report.json", "")
    d = json.load(open(p, encoding="utf-8"))
    rfs = d["config"].get("rule_findings") or []
    conf, unc = [], []
    for fr in rfs:
        for f in fr.get("findings") or []:
            tag = f["rule_id"].replace("RR-", "")
            if f.get("status") == "confirmed":
                conf.append(tag)
            elif f.get("status") == "uncertain":
                unc.append(tag)
    print(f"{sid:38s} gt={labels.get(sid, ''):22s} rule_conf={conf} rule_unc={unc}")
