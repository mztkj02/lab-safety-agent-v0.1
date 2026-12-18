import json, glob
for sid in ["15831822","synth_confuse_17","10187132","38093862","8442649","9243558","9629701","synth_confuse_01"]:
    fs = glob.glob(f"reports/iter_dev_baseline_1218/multi/*{sid}*_report.json")
    d = json.load(open(fs[0], encoding="utf-8"))
    facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
    print("="*12, sid)
    for frame in (d.get("config", {}).get("rule_findings") or []):
        for f in frame.get("findings") or []:
            if f.get("status") != "confirmed": continue
            print("  RULE:", f.get("rule_id"), "|", str(f.get("evidence"))[:60], "| chain0:", json.dumps((f.get("evidence_chain") or [{}])[0], ensure_ascii=False)[:260])
