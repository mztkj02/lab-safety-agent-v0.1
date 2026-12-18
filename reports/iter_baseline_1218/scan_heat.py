import json, glob
def get(base, sid):
    fs = glob.glob(f"{base}/*{sid}*_report.json")
    d = json.load(open(fs[0], encoding="utf-8"))
    return d, (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
for base in ["reports/iter_baseline_1218/multi", "reports/iter_dev_baseline_1218/multi"]:
    for f in sorted(glob.glob(base+"/*_report.json")):
        d = json.load(open(f, encoding="utf-8"))
        facts = (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
        items = facts.get("items", [])
        heat = [it for it in items if it.get("kind")=="heat_source" or it.get("active") is True]
        if not heat: continue
        rels = facts.get("relations", [])
        print("="*8, d.get("sample_id"), base.split("/")[1], "truth:", d.get("sample",{}).get("label") or "")
        for h in heat:
            print("  HEAT:", h.get("id"), h.get("kind"), "active=", h.get("active"), "|", str(h.get("evidence"))[:90])
        for r in rels:
            print("  REL:", r.get("left_id"), "->", r.get("right_id"), "d=", r.get("distance_cm"), "dv=", r.get("distance_verified"), "same=", r.get("same_surface"), "bar=", r.get("protective_barrier"), "touch=", r.get("touching"), "adj=", r.get("directly_adjacent"), "conf=", r.get("confidence"))
