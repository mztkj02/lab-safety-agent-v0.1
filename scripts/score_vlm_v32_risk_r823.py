"""r823: score VLM risk prompt v3.2 blind predictions (3 parts) on r785, paired vs v3.1 (hard gate) and v3."""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/fusion/resident_optimizer/risk_recall"
sys.path.insert(0, str(ROOT / "scripts"))
import evaluate_holdout_r777 as H  # noqa: E402
import score_vlm_v31_risk_r817 as S31  # noqa: E402


def main():
    items = []
    for i in (1, 2, 3):
        d = json.loads((OUT / f"v32_part{i}.json").read_text(encoding="utf-8")); items.extend(d["items"])
    assert len(items) == 71 and len({x["sample_id"] for x in items}) == 71, (len(items), len({x["sample_id"] for x in items}))
    csvp = OUT / "v32_predictions_r785.csv"
    with csvp.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["sample_id", "predicted_risk_types", "auto_decision_allowed", "prediction_status"])
        for x in items:
            w.writerow([x["sample_id"], ";".join([t for t in x.get("predicted_risk_types", []) if t]), "true" if bool(x.get("auto_decision_allowed", True)) else "false", x.get("prediction_status", "")])
    gold = H.load_gold(ROOT / "data/real_ehs_independent_holdout_r785/manifest.json")
    preds = H.load_predictions(csvp); rep = H.score(gold, preds)
    v31 = H.load_predictions(OUT / "v31_predictions_r785.csv"); v3 = H.load_predictions(OUT / "v3_predictions_r785.csv"); v2 = H.load_predictions(ROOT / "reports/fusion/vlm_mainpath_v2_r788/ds_predictions_r785.csv")
    t3132 = S31.transitions(gold, v31, preds); t332 = S31.transitions(gold, v3, preds); t232 = S31.transitions(gold, v2, preds)
    rep["paired_v31_v32"] = t3132; rep["paired_v3_v32"] = t332; rep["paired_v2_v32"] = t232
    rep["hard_gate_v31_hit_to_miss_n"] = t3132["hit_to_miss"]["n"]
    rep["vlm_baseline"] = {"reviewer": "DeepSeek-V4.1-Flash (CommandCode latest)", "items": 71, "pipeline": "VLM direct risk judgment prompt v3.2; blind; retro debug on r785 (not independent acceptance)"}
    (OUT / "v32_score_r785.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    ov = rep["overall"]
    md = ["# VLM主路 v3.2 盲评（r823，回溯调试，非独立验收）", "",
          f"- 71张 r785；prompt v3.2；reviewer=CommandCode DeepSeek V4.1 Flash latest",
          f"- **保守漏报 {ov['misses_conservative']}/{ov['positives_total']} = {ov['miss_rate_conservative']}**（v2 .3871→v3 .1613→v3.1 .1290→v3.2）",
          f"- 命中 {ov['hits_conservative']}；阳性abstain {ov['abstain_positives']}；阴性自动FP {ov['auto_false_positive_samples']}/{ov['negatives_total']}（v3.1 9/40）；负abstain {ov['abstain_negatives']}；gap违规 {len(rep['gap_type_auto_violations'])}",
          "", "## 配对转移 v3.1 → v3.2（硬门槛）",
          f"- hit→hit {t3132['hit_to_hit']['n']} | **hit→miss {t3132['hit_to_miss']['n']}** {t3132['hit_to_miss']['ids']} | **miss→hit {t3132['miss_to_hit']['n']}** {t3132['miss_to_hit']['ids']} | miss→miss {t3132['miss_to_miss']['n']}",
          f"- 阴性: fp→fp {t3132['neg_fp_to_fp']['n']} | fp→clean {t3132['neg_fp_to_clean']['n']} | clean→fp {t3132['neg_clean_to_fp']['n']} | clean→clean {t3132['neg_clean_to_clean']['n']}",
          "", "## 配对转移 v3 → v3.2",
          f"- hit→hit {t332['hit_to_hit']['n']} | hit→miss {t332['hit_to_miss']['n']} {t332['hit_to_miss']['ids']} | miss→hit {t332['miss_to_hit']['n']} {t332['miss_to_hit']['ids']} | miss→miss {t332['miss_to_miss']['n']}",
          "", "| 类型 | 支持 | TP | FN | FP | recall | precision |", "|---|---:|---:|---:|---:|---:|---:|"]
    for t, m in rep["per_type"].items():
        md.append(f"| {t} | {m['support_total']} | {m['tp']} | {m['fn']} | {m['fp']} | {m['recall_broad']} | {m['precision_broad']} |")
    md += ["", "- r785 已参与 v3.x 设计 → 只算回溯调试；独立验收需 fresh blind holdout。"]
    (OUT / "v32_score_r785.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"overall": {k: ov[k] for k in ("misses_conservative", "positives_total", "miss_rate_conservative", "hits_conservative", "auto_false_positive_samples", "negatives_total", "abstain_positives", "abstain_negatives")},
                      "v31_hit_to_miss": t3132["hit_to_miss"], "v31_miss_to_hit": t3132["miss_to_hit"], "fp_to_clean": t3132["neg_fp_to_clean"]["n"], "clean_to_fp": t3132["neg_clean_to_fp"]["n"], "gap_ok": rep["gap_type_guard_ok"], "gap_viol": len(rep["gap_type_auto_violations"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
