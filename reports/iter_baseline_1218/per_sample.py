import json, glob, os, sys
from pathlib import Path
sys.path.insert(0, "src")
from evaluate import load_labels

def pred_types(rep):
    ts = set()
    for f in rep.get("findings", []):
        st = str(f.get("status") or "").lower()
        if st in {"confirmed", "simulated", "analyzed"}:
            rt = f.get("risk_type") or f.get("type")
            if rt: ts.add(rt)
    return ts

for run, lab in [("reports/iter_baseline_1218/multi", "data/web_labels_test.csv"), ("reports/iter_dev_baseline_1218/multi", "data/web_labels_dev.csv")]:
    labels = load_labels(Path(lab))
    print("=====", run, len(labels))
    for sid, truth in labels.items():
        cands = glob.glob(os.path.join(run, "*" + sid + "*_report.json")) or glob.glob(os.path.join(run, "*" + sid.split("_")[-1] + "*_report.json"))
        if not cands:
            print(sid, "NO REPORT", truth); continue
        rep = json.load(open(cands[0], encoding="utf-8"))
        pt = pred_types(rep)
        if pt != truth:
            facts = (rep.get("config",{}).get("risk_facts") or [{}])[0].get("facts", {})
            rea = [(it.get("name"), (it.get("evidence") or "")[:60], it.get("label_status"), it.get("label_check_complete"), it.get("ghs_visible"), it.get("open"), it.get("source")) for it in facts.get("items", []) if it.get("is_reagent") or "试剂" in str(it.get("name",""))]
            print(sid, "truth=", sorted(truth), "pred=", sorted(pt), "| rea:", rea[:2])
