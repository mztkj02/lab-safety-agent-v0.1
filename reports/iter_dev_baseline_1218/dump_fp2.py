import json, glob
for sid in ["10187132","12285817","15831822","38093862","8442649","8532848","9243558","9574397","9629701"]:
    fs = glob.glob(f"reports/iter_dev_baseline_1218/multi/*{sid}*_report.json")
    d = json.load(open(fs[0], encoding="utf-8"))
    print("="*10, sid)
    for f in d.get("findings") or []:
        print("  F:", f.get("risk_type"), f.get("status"), f.get("severity"), f.get("confidence"), "|", str(f.get("evidence"))[:70], "| rule:", f.get("rule_id"), "| review:", f.get("review_verdict"))
