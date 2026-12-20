"""Score DeepSeek VLM v2 blind predictions (3 parts) against holdout r785 with preregistered harness."""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT / "reports/fusion/vlm_mainpath_v2_r788"
sys.path.insert(0, str(ROOT / "scripts")); import evaluate_holdout_r777 as H  # noqa: E402


def main():
    items = []
    for i in (1, 2, 3):
        p = OUT / f"ds_part{i}_predictions_v2.json"
        d = json.loads(p.read_text(encoding="utf-8")); items.extend(d["items"])
    assert len(items) == 71 and len({x["sample_id"] for x in items}) == 71, (len(items), len({x["sample_id"] for x in items}))
    with (OUT / "ds_predictions_r785.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["sample_id", "predicted_risk_types", "auto_decision_allowed", "prediction_status"])
        for x in items:
            ty = [t for t in x.get("predicted_risk_types", []) if t]; auto = bool(x.get("auto_decision_allowed", True))
            w.writerow([x["sample_id"], ";".join(ty), "true" if auto else "false", x.get("prediction_status", "")])
    gold = H.load_gold(ROOT / "data/real_ehs_independent_holdout_r785/manifest.json"); preds = H.load_predictions(OUT / "ds_predictions_r785.csv"); rep = H.score(gold, preds)
    rep["vlm_baseline"] = {"reviewer": "DeepSeek-V4.1-Flash (account)", "parts": 3, "items": 71, "pipeline": "VLM direct risk judgment rubric v2; no detector/rules; blind", "source": "reports/fusion/vlm_mainpath_v2_r788/ds_*"}
    (OUT / "ds_score_r785.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    ov = rep["overall"]; md = ["# VLM主路 v2 · DeepSeek-V4.1-Flash 盲评基线（r792）", "", f"- 71张盲评；新口径（r783裁定+r746/r773/r778/r781）；无gold；非完整pipeline/非验收。", f"- **保守漏报 {ov['misses_conservative']}/{ov['positives_total']} = {ov['miss_rate_conservative']}**（abstain算漏）；auto-only {ov['misses_auto_only']}/{ov['auto_positives']} = {ov['miss_rate_auto_only']}", f"- 命中{ov['hits_conservative']}；阳性abstain {ov['abstain_positives']}；阴性自动误报 {ov['auto_false_positive_samples']}/{ov['negatives_total']}；negative abstain {ov['abstain_negatives']}；gap违规{len(rep['gap_type_auto_violations'])}", "", "| 类型 | 支持 | TP | FN | FP | recall | precision |", "|---|---:|---:|---:|---:|---:|---:|"]
    for t, m in rep["per_type"].items(): md.append(f"| {t} | {m['support_total']} | {m['tp']} | {m['fn']} | {m['fp']} | {m['recall_broad']} | {m['precision_broad']} |")
    (OUT / "ds_score_r785.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"overall": ov, "gap_ok": rep["gap_type_guard_ok"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
