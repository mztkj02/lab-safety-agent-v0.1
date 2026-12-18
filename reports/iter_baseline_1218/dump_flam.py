import json, glob
def get(base, sid):
    fs = glob.glob(f"{base}/*{sid}*_report.json")
    d = json.load(open(fs[0], encoding="utf-8"))
    return d, (d.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
for sid in ["synth_flammable_near_heat_01","synth_flammable_near_heat_05","synth_flammable_near_heat_06","synth_flammable_near_heat_02"]:
    try:
        d, facts = get("reports/iter_dev_baseline_1218/multi", sid)
    except IndexError:
        d, facts = get("reports/iter_baseline_1218/multi", sid)
    print("="*10, sid)
    print(" items:", json.dumps([{k: it.get(k) for k in ("id","name","kind","category","hazard_class","material","active","evidence","location")} for it in facts.get("items", []) if it.get("kind") in ("heat_source","flammable","combustible","flammable_or_combustible") or "加热" in str(it.get("name")) or "纸" in str(it.get("name")) or "塑料" in str(it.get("name")) or "酒精" in str(it.get("name")) or "抹布" in str(it.get("name"))], ensure_ascii=False)[:1600])
    print(" rels:", json.dumps(facts.get("relations"), ensure_ascii=False)[:800])
    print(" zone:", facts.get("scene_zone"), facts.get("zones"))
    print(" rules:", [(f.get("rule_id"), f.get("status"), str(f.get("missing"))[:120], str(f.get("evidence"))[:80]) for f in (d.get("config", {}).get("rule_findings") or [{}])[0].get("findings", []) if f.get("risk_type")=="flammable_near_heat"])
