"""r811: score DeepSeek VLM risk v3 blind predictions (3 parts) vs holdout r785, with paired v2->v3 transitions.
Harness: scripts/evaluate_holdout_r777.py (unchanged, same as v2 score).
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/fusion/resident_optimizer/risk_recall"
sys.path.insert(0, str(ROOT / "scripts"))
import evaluate_holdout_r777 as H  # noqa: E402

V2CSV = ROOT / "reports/fusion/vlm_mainpath_v2_r788/ds_predictions_r785.csv"


def main():
    items = []
    for i in (1, 2, 3):
        p = OUT / f"v3_part{i}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        items.extend(d["items"])
    assert len(items) == 71 and len({x["sample_id"] for x in items}) == 71, (len(items), len({x["sample_id"] for x in items}))
    csvp = OUT / "v3_predictions_r785.csv"
    with csvp.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["sample_id", "predicted_risk_types", "auto_decision_allowed", "prediction_status"])
        for x in items:
            ty = [t for t in x.get("predicted_risk_types", []) if t]
            auto = bool(x.get("auto_decision_allowed", True))
            w.writerow([x["sample_id"], ";".join(ty), "true" if auto else "false", x.get("prediction_status", "")])
    gold = H.load_gold(ROOT / "data/real_ehs_independent_holdout_r785/manifest.json")
    preds = H.load_predictions(csvp); rep = H.score(gold, preds)
    rep["vlm_baseline"] = {"reviewer": "DeepSeek-V4.1-Flash (CommandCode latest)", "parts": 3, "items": 71, "pipeline": "VLM direct risk judgment rubric v3 (prereg prompt_v3_prereg_r811.md); blind; retro debug on r785 (not independent acceptance)"}

    # paired v2 -> v3 transitions
    v2 = H.load_predictions(V2CSV)
    trans = {"hit_to_hit": [], "hit_to_miss": [], "miss_to_hit": [], "miss_to_miss": [],
             "neg_fp_to_fp": [], "neg_fp_to_clean": [], "neg_clean_to_fp": [], "neg_clean_to_clean": []}
    for sid, g in gold.items():
        st = g["gold_status"]; gt = set(g["gold_types"])
        p2 = v2.get(sid, {"types": [], "abstain": True}); p3 = preds.get(sid, {"types": [], "abstain": True})
        if st in ("yes", "partial"):
            h2 = (not p2.get("abstain", False)) and bool(gt & set(p2["types"]))
            h3 = (not p3.get("abstain", False)) and bool(gt & set(p3["types"]))
            k = ("hit" if h2 else "miss") + "_to_" + ("hit" if h3 else "miss")
            trans[k].append(sid)
        else:
            f2 = (not p2.get("abstain", False)) and bool(set(p2["types"])); f3 = (not p3.get("abstain", False)) and bool(set(p3["types"]))
            k = ("neg_fp" if f2 else "neg_clean") + "_to_" + ("fp" if f3 else "clean")
            trans[k].append(sid)
    rep["paired_v2_v3"] = {k: {"n": len(v), "ids": v} for k, v in trans.items()}
    ov = rep["overall"]
    rep["hard_gate_hit_to_miss_n"] = len(trans["hit_to_miss"])
    (OUT / "v3_score_r785.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# VLM主路 v3 盲评（r811，回溯调试，非独立验收）", "",
          f"- 71张 r785；prompt v3（prompt_v3_prereg_r811.md，只改prompt）；reviewer=CommandCode DeepSeek V4.1 Flash latest",
          f"- **保守漏报 {ov['misses_conservative']}/{ov['positives_total']} = {ov['miss_rate_conservative']}**（v2: 12/31=.3871）；命中 {ov['hits_conservative']}；阳性abstain {ov['abstain_positives']}",
          f"- 阴性自动误报 {ov['auto_false_positive_samples']}/{ov['negatives_total']}（v2: 18/40）；负abstain {ov['abstain_negatives']}；gap违规 {len(rep['gap_type_auto_violations'])}",
          "", "## 配对转移（v2→v3，gold阳性31）",
          f"- hit→hit: {len(trans['hit_to_hit'])}; **hit→miss: {len(trans['hit_to_miss'])}**; **miss→hit: {len(trans['miss_to_hit'])}**; miss→miss: {len(trans['miss_to_miss'])}",
          f"- hit→miss ids: {trans['hit_to_miss']}",
          f"- miss→hit ids: {trans['miss_to_hit']}",
          f"- 阴性: fp→fp {len(trans['neg_fp_to_fp'])}; fp→clean {len(trans['neg_fp_to_clean'])}; clean→fp {len(trans['neg_clean_to_fp'])}; clean→clean {len(trans['neg_clean_to_clean'])}",
          "", "| 类型 | 支持 | TP | FN | FP | recall | precision |", "|---|---:|---:|---:|---:|---:|---:|"]
    for t, m in rep["per_type"].items():
        md.append(f"| {t} | {m['support_total']} | {m['tp']} | {m['fn']} | {m['fp']} | {m['recall_broad']} | {m['precision_broad']} |")
    md += ["", "## 限制", "- r785 已参与诊断与措辞设计 → 本轮只算回溯调试；验收需 fresh blind holdout。", "- 硬门槛（不得把v2 hit变v3 miss）见上；如 hit→miss>0，不可宣称v3胜。"]
    (OUT / "v3_score_r785.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"overall": {k: ov[k] for k in ("misses_conservative", "positives_total", "miss_rate_conservative", "hits_conservative", "auto_false_positive_samples", "negatives_total", "abstain_positives", "abstain_negatives")},
                      "hit_to_miss": trans["hit_to_miss"], "miss_to_hit": trans["miss_to_hit"], "fp_to_clean": len(trans["neg_fp_to_clean"]), "clean_to_fp": len(trans["neg_clean_to_fp"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
