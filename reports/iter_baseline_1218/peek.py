import json, glob
d = json.load(open(glob.glob("reports/iter_baseline_1218/multi/*4031319*_report.json")[0], encoding="utf-8"))
print(list(d.keys()))
cfg = d.get("config", {})
print("cfg keys:", list(cfg.keys()))
rf = cfg.get("rule_findings")
print(type(rf), json.dumps(rf, ensure_ascii=False)[:800] if rf else rf)
