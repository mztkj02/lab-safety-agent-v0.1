import json, glob, os, csv, sys
from pathlib import Path

def labels(path):
    rows = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rows[r["sample_id"]] = r
    return rows

for run, lab in [("reports/iter_baseline_1218/multi","data/web_labels_test.csv"),("reports/iter_dev_baseline_1218/multi","data/web_labels_dev.csv")]:
    L = labels(lab)
    out = []
    for f in sorted(glob.glob(os.path.join(run, "*_report.json"))):
        rep = json.load(open(f, encoding="utf-8"))
        sid = rep.get("sample_id")
        row = L.get(sid) or L.get("web_"+str(sid))
        truth = row["risk_type"] if row else "?"
        facts = (rep.get("config",{}).get("risk_facts") or [{}])[0].get("facts", {})
        ppe = facts.get("ppe_checks") or (facts.get("ppe_precheck") or {}).get("people") or []
        ppe_s = []
        for p in ppe:
            ppe_s.append({k: p.get(k) for k in ("id","visible","face_visible","hands_visible","body_visible","goggles","gloves","coat","activity","chemical_handling","source","confidence") if p.get(k) is not None})
        heat = []
        for it in facts.get("items", []):
            k = str(it.get("kind") or "")
            nm = str(it.get("name") or "")
            if any(x in k for x in ("heat","热源")) or any(x in nm for x in ("加热","本生","酒精灯","电热","热板")):
                heat.append({k2: it.get(k2) for k2 in ("id","name","kind","active","evidence") if it.get(k2) not in (None,"")})
        rels = facts.get("relations") or []
        out.append({"sid": sid, "truth": truth, "note": (row or {}).get("notes","")[:80], "ppe": ppe_s, "heat": heat, "rels": rels, "spills": facts.get("spills") or []})
    with open(os.path.join(run, "..", os.path.basename(os.path.dirname(run)) + "_ppe_heat.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("wrote", len(out))
