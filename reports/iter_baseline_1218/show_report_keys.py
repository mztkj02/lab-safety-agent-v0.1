import json, glob
f = glob.glob("reports/iter_baseline_1218/multi/*synth_confuse_10*_report.json")[0]
d = json.load(open(f, encoding="utf-8"))
print("TOP:", list(d.keys()))
print("config keys:", list(d.get("config", {}).keys()))
print("finding sample:", json.dumps(d["findings"][0], ensure_ascii=False)[:900])
print("risk_findings:", json.dumps(d.get("risk_findings"), ensure_ascii=False)[:300])
print("lab_items sample:", json.dumps((d.get("lab_items") or [])[:2], ensure_ascii=False)[:400])
print("sample:", json.dumps(d.get("sample"), ensure_ascii=False)[:300])
print("summary:", json.dumps(d.get("summary"), ensure_ascii=False)[:300])
