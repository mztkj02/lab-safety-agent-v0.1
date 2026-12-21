"""r817: score VLM risk prompt v3.1 blind predictions (3 parts) on holdout r785.
Harness unchanged (scripts/evaluate_holdout_r777.py). Paired transfers v3->v3.1 (hard gate) and v2->v3.1.
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/fusion/resident_optimizer/risk_recall"
sys.path.insert(0, str(ROOT / "scripts"))
import evaluate_holdout_r777 as H  # noqa: E402

V2CSV = ROOT / "reports/fusion/vlm_mainpath_v2_r788/ds_predictions_r785.csv"
V3CSV = OUT / "v3_predictions_r785.csv"


def transitions(gold, prev, cur):
    out = {"hit_to_hit": [], "hit_to_miss": [], "miss_to_hit": [], "miss_to_miss": [],
           "neg_fp_to_fp": [], "neg_fp_to_clean": [], "neg_clean_to_fp": [], "neg_clean_to_clean": []}
    for sid, g in gold.items():
        st = g["gold_status"]; gt = set(g["gold_types"])
        a = prev.get(sid, {"types": [], "abstain": True}); b = cur.get(sid, {"types": [], "abstain": True})
        if st in ("yes", "partial"):
            ha = (not a.get("abstain", False)) and bool(gt & set(a["types"]))
            hb = (not b.get("abstain", False)) and bool(gt & set(b["types"]))
            out[("hit" if ha else "miss") + "_to_" + ("hit" if hb else "miss")].append(sid)
        else:
            fa = (not a.get("abstain", False)) and bool(set(a["types"])); fb = (not b.get("abstain", False)) and bool(set(b["types"]))
            out[("neg_fp" if fa else "neg_clean") + "_to_" + ("fp" if fb else "clean")].append(sid)
    return {k: {"n": len(v), "ids": v} for k, v in out.items()}


def main():
    items = []
    for i in (1, 2, 3):
        d = json.loads((OUT / f"v31_part{i}.json").read_text(encoding="utf-8")); items.extend(d["items"])
    assert len(items) == 71 and len({x["sample_id"] for x in items}) == 71, (len(items), len({x["sample_id"] for x in items}))
    csvp = OUT / "v31_predictions_r785.csv"
    with csvp.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["sample_id", "predicted_risk_types", "auto_decision_allowed", "prediction_status"])
        for x in items:
            ty = [t for t in x.get("predicted_risk_types", []) if t]; auto = bool(x.get("auto_decision_allowed", True))
            w.writerow([x["sample_id"], ";".join(ty), "true" if auto else "false", x.get("prediction_status", "")])
    gold = H.load_gold(ROOT / "data/real_ehs_independent_holdout_r785/manifest.json")
    preds = H.load_predictions(csvp); rep = H.score(gold, preds)
    v3 = H.load_predictions(V3CSV); v2 = H.load_predictions(V2CSV)
    t33 = transitions(gold, v3, preds); t23 = transitions(gold, v2, preds)
    rep["paired_v3_v31"] = t33; rep["paired_v2_v31"] = t23
    rep["hard_gate_v3_hit_to_miss_n"] = t33["hit_to_miss"]["n"]
    rep["vlm_baseline"] = {"reviewer": "DeepSeek-V4.1-Flash (CommandCode latest)", "parts": 3, "items": 71,
                          "pipeline": "VLM direct risk judgment rubric v3.1 (prompt_v31_blind_only_r816.md); blind; retro debug on r785 (not independent acceptance)"}
    (OUT / "v31_score_r785.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    ov = rep["overall"]
    md = ["# VLM主路 v3.1 盲评（r817，回溯调试，非独立验收）", "",
          "- 71张 r785；prompt v3.1（只改prompt）；reviewer=CommandCode DeepSeek V4.1 Flash latest",
          f"- **保守漏报 {ov['misses_conservative']}/{ov['positives_total']} = {ov['miss_rate_conservative']}**（v2 .3871 → v3 .1613 → v3.1）",
          f"- 命中 {ov['hits_conservative']}；阳性abstain {ov['abstain_positives']}；阴性自动FP {ov['auto_false_positive_samples']}/{ov['negatives_total']}（v3 18/40）；负abstain {ov['abstain_negatives']}；gap违规 {len(rep['gap_type_auto_violations'])}",
          "", "## 配对转移 v3 → v3.1（gold阳性31）",
          f"- hit→hit {t33['hit_to_hit']['n']} | **hit→miss {t33['hit_to_miss']['n']}** {t33['hit_to_miss']['ids']} | **miss→hit {t33['miss_to_hit']['n']}** {t33['miss_to_hit']['ids']} | miss→miss {t33['miss_to_miss']['n']}",
          f"- 阴性: fp→fp {t33['neg_fp_to_fp']['n']} | fp→clean {t33['neg_fp_to_clean']['n']} | clean→fp {t33['neg_clean_to_fp']['n']} | clean→clean {t33['neg_clean_to_clean']['n']}",
          "", "## 配对转移 v2 → v3.1",
          f"- hit→hit {t23['hit_to_hit']['n']} | hit→miss {t23['hit_to_miss']['n']} {t23['hit_to_miss']['ids']} | miss→hit {t23['miss_to_hit']['n']} | miss→miss {t23['miss_to_miss']['n']}",
          "", "| 类型 | 支持 | TP | FN | FP | recall | precision |", "|---|---:|---:|---:|---:|---:|---:|"]
    for t, m in rep["per_type"].items():
        md.append(f"| {t} | {m['support_total']} | {m['tp']} | {m['fn']} | {m['fp']} | {m['recall_broad']} | {m['precision_broad']} |")
    md += ["", "## 限制", "- r785 已参与诊断与措辞设计 → 只算回溯调试；独立验收需 fresh blind holdout。"]
    (OUT / "v31_score_r785.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"overall": {k: ov[k] for k in ("misses_conservative", "positives_total", "miss_rate_conservative", "hits_conservative", "auto_false_positive_samples", "negatives_total", "abstain_positives", "abstain_negatives")},
                      "v3_hit_to_miss": t33["hit_to_miss"], "v3_miss_to_hit": t33["miss_to_hit"], "v3_fp_to_clean": t33["neg_fp_to_clean"]["n"], "v3_clean_to_fp": t33["neg_clean_to_fp"]["n"], "gap_ok": rep["gap_type_guard_ok"], "gap_viol": len(rep["gap_type_auto_violations"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
