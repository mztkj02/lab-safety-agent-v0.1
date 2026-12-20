"""Merge 5 blind VLM (Kimi K3.1 Pro) part predictions r787 -> predictions CSV -> score with preregistered r785 harness."""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT / "reports" / "fusion" / "vlm_mainpath_baseline_r787"
SYS = ROOT / "scripts"; sys.path.insert(0, str(SYS))
import evaluate_holdout_r777 as H  # noqa: E402


def main():
    items = []; parts = {}
    for i in range(1, 6):
        p = OUT / f"part{i}_predictions.json"
        d = json.loads(p.read_text(encoding="utf-8")); its = d["items"]; parts[i] = len(its)
        items.extend(its)
    assert len(items) == 71 and len({x["sample_id"] for x in items}) == 71, (len(items), len({x["sample_id"] for x in items}))
    items.sort(key=lambda x: x["sample_id"])
    # predictions csv for preregistered harness
    pcsv = OUT / "predictions_r785.csv"
    with pcsv.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["sample_id", "predicted_risk_types", "auto_decision_allowed", "prediction_status"])
        for x in items:
            ty = [t for t in x.get("predicted_risk_types", []) if t]
            auto = bool(x.get("auto_decision_allowed", True))
            raw = ";".join(ty) if ty else ""
            if not auto: raw = raw  # harness treats auto_allowed false as abstain
            w.writerow([x["sample_id"], raw, "true" if auto else "false", x.get("prediction_status", "")])
    gold = H.load_gold(ROOT / "data/real_ehs_independent_holdout_r785/manifest.json")
    preds = H.load_predictions(pcsv)
    rep = H.score(gold, preds)
    rep["vlm_baseline"] = {"reviewer": "Kimi K3.1 Pro (Kimi Code)", "parts": parts, "items": len(items), "latency": "not measured (batch VLM calls)", "pipeline": "VLM direct risk judgment; no detector/rules; blind to gold", "source": "reports/fusion/vlm_mainpath_baseline_r787"}
    (OUT / "score_r785.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    ov = rep["overall"]; pt = rep["per_type"]
    md = ["# VLM(Kimi K3.1 Pro) 主路盲评 · holdout r785 首个基线", "", f"- 71张全量盲评（5路，只看图+口径）；**VLM直接风险判断**，无检测器/规则；非完整pipeline、非验收。", "", "## 总体", f"- 阳性(wide)=yes+partial：{ov['positives_total']}（yes {ov['positives_yes']} / partial {ov['positives_partial']}）；阴性 {ov['negatives_total']}", f"- **保守漏报 = {ov['misses_conservative']}/{ov['positives_total']} = {ov['miss_rate_conservative']}**（abstain算漏）", f"- auto-only漏报 = {ov['misses_auto_only']}/{ov['auto_positives']} = {ov['miss_rate_auto_only']}", f"- 命中(保守)= {ov['hits_conservative']}；阳性中abstain={ov['abstain_positives']}；阴性中自动误报={ov['auto_false_positive_samples']}/{ov['negatives_total']}；阴性abstain={ov['abstain_negatives']}", f"- gap违规={len(rep['gap_type_auto_violations'])}；gap guard ok={rep['gap_type_guard_ok']}", "", "## 分类型", "| type | support | tp | fn | fp | recall | precision |", "|---|---:|---:|---:|---:|---:|---:|"]
    for t, m in pt.items():
        md.append(f"| {t} | {m['support_total']} | {m['tp']} | {m['fn']} | {m['fp']} | {m['recall_broad']} | {m['precision_broad']} |")
    md += ["", "- 小支持(<5)类型只作探索；gap类型不计验收；仍非验收。"]
    (OUT / "score_r785.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"overall": ov, "gap_ok": rep["gap_type_guard_ok"], "viol": len(rep["gap_type_auto_violations"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
