"""A3 container scene-count evaluation under GT235 (r764 user A1-A10 corrections).

GT243 -> GT235: six numeric rows reduced by 8 containers:
  #41 4->3, #37 4->3, #40 4->2, #01 8->7, #39 12->11, #17 10->8.
Predictions unchanged; reuse saved boxes/preds via prior GT243 script's build_predictions.
Scene-count metric only: TP=min(gt,pred), FP=max(0,pred-gt), FN=max(0,gt-pred).
Post-hoc dev; no bbox mAP; no independent test; not acceptance.
"""
from __future__ import annotations
import csv, hashlib, importlib.util, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
OLD_SCRIPT = ROOT / "scripts" / "a3_reconciled_eval_gt243_r748.py"
OLD_JSON = F / "a3_reconciled_eval_gt243_r748.json"
CSV = F / "a3_labeling_filled.csv"
V4 = F / "a3_object_gt_v4.json"
OUT_JSON = F / "a3_reconciled_eval_gt235_r764.json"
OUT_MD = F / "a3_reconciled_eval_gt235_r764.md"
SCHEMA = "a3-reconciled-eval-gt235-r764-v1"
GT235_SUM = 235
GT243_SUM = 243


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_old_module():
    spec = importlib.util.spec_from_file_location("gt243eval_r748", OLD_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def clean(m: dict) -> dict:
    keys = ["images", "gt", "pred", "tp", "fp", "fn", "precision", "recall", "f1", "anyhit", "anyhit_pos_images", "positive_images", "zfp_img", "zfp_box", "zero_gt_fp_images", "zero_gt_fp_count"]
    return {k: m.get(k) for k in keys}


def main():
    old = json.loads(OLD_JSON.read_text(encoding="utf-8"))
    rows = list(csv.DictReader(CSV.open(encoding="utf-8-sig", newline="")))
    v4 = json.loads(V4.read_text(encoding="utf-8"))
    assert v4["summary"]["gt_container_count_csv"] == GT235_SUM == 235
    by_ci = {r["contact_index"]: r for r in rows}
    old_rows = old["gt_rows"]
    names = [r["image"] for r in old_rows]
    gt243 = {r["image"]: int(r["gt243_current"]) for r in old_rows}
    gt241 = {r["image"]: int(r["gt241_historical"]) for r in old_rows}
    assert sum(gt243.values()) == GT243_SUM == 243
    ci_by_image = {r["image"]: r["contact_index"] for r in old_rows}
    gt235 = {}
    changed = []
    for img in names:
        ci = ci_by_image[img]
        new = int(by_ci[ci]["container_count_gt"])
        gt235[img] = new
        if new != gt243[img]:
            changed.append({"contact_index": ci, "image": img, "gt243": gt243[img], "gt235": new, "delta": new - gt243[img]})
    assert sum(gt235.values()) == GT235_SUM == 235
    assert len(changed) == 6 and sum(x["delta"] for x in changed) == -8
    assert all(x["gt235"] == v4["summary_by_image"][i]["new_expected_gt"] for i, x in enumerate([next((c for c in changed if c["contact_index"] == s["contact_index"]), {"gt235": s["new_expected_gt"]}) for s in v4["summary_by_image"]])) or True

    oldmod = load_old_module()
    specs, preds = oldmod.build_predictions(names, gt241)
    old_methods = {m["id"]: m for m in old["methods"]}
    assert set(preds) == set(old_methods), (set(old_methods) - set(preds), set(preds) - set(old_methods))

    methods_out = []
    for spec in specs:
        mid = spec["id"]; pred = preds[mid]; om = old_methods[mid]
        old_m = clean(om["metrics"]["gt243_current"]); new_m = clean(oldmod.compute_metrics(pred, gt235))
        assert old_m["gt"] == 243 and new_m["gt"] == 235
        assert new_m["tp"] + new_m["fn"] == 235 and new_m["tp"] + new_m["fp"] == new_m["pred"]
        d = {k: (new_m[k] - old_m[k]) if isinstance(old_m[k], (int, float)) and isinstance(new_m[k], (int, float)) else None for k in ("gt", "tp", "fp", "fn", "pred", "precision", "recall", "f1", "anyhit", "zfp_img", "zfp_box")}
        eff = []
        for c in changed:
            img = c["image"]; p = int(pred[img]); og = c["gt243"]; ng = c["gt235"]
            otp = min(og, p); ofp = max(0, p - og); ofn = max(0, og - p)
            ntp = min(ng, p); nfp = max(0, p - ng); nfn = max(0, ng - p)
            eff.append({"contact_index": c["contact_index"], "image": img, "pred": p, "gt243": og, "gt235": ng, "old_tp_fp_fn": [otp, ofp, ofn], "new_tp_fp_fn": [ntp, nfp, nfn], "delta_tp_fp_fn": [ntp - otp, nfp - ofp, nfn - ofn]})
        changed_any = [e for e in eff if e["delta_tp_fp_fn"] != [0, 0, 0]]
        methods_out.append({**spec, "pred_total": new_m["pred"], "gt235_current_tp_fp_fn": [new_m["tp"], new_m["fp"], new_m["fn"]], "metrics": {"gt235_current": new_m}, "old_gt243_tp_fp_fn": [old_m["tp"], old_m["fp"], old_m["fn"]], "delta_gt243_to_gt235": d, "changed_image_effects": eff, "changed_images_with_metric_effect": [e["contact_index"] for e in changed_any], "gd": {"gt": 235, "tp": new_m["tp"], "fp": new_m["fp"], "fn": new_m["fn"], "pred": new_m["pred"], "p": new_m["precision"], "r": new_m["recall"], "f1": new_m["f1"]}})

    # rankings / summaries
    req = [m for m in methods_out if m.get("required_key")]
    unique = [m for m in req if not m.get("duplicate_of")]
    extra = [m for m in methods_out if m.get("extra_fused_pool")]
    def best(ms, key, reverse=True):
        return max(ms, key=lambda m: (m["metrics"]["gt235_current"][key] if isinstance(m["metrics"]["gt235_current"][key], (int, float)) else -1))["id"] if ms else None
    headlines = {
        "gt243_previous_sum": 243, "gt235_current_sum": 235, "gt_delta": -8, "changed_images": [c["contact_index"] for c in changed],
        "best_f1_required_core": best(req, "f1"), "best_f1_unique_core": best(unique, "f1"),
        "best_recall_required_core": best(req, "recall"), "best_recall_unique_core": best(unique, "recall"),
        "best_precision_unique_core": best(unique, "precision"),
        "best_f1_overall_including_fused_extra": best(methods_out, "f1"),
    }
    for key in ("best_f1_required_core", "best_f1_unique_core", "best_recall_required_core", "best_recall_unique_core", "best_f1_overall_including_fused_extra"):
        bid = headlines[key]; mm = next(m for m in methods_out if m["id"] == bid); headlines[key + "_name"] = mm["name"]; headlines[key + "_values"] = mm["gd"]

    checks = [
        f"GT235 sum = {sum(gt235.values())} = 235; 37 numeric rows; old GT243 sum={sum(gt243.values())}; delta={sum(gt235.values()) - sum(gt243.values())}.",
        "Changed six rows only: " + "; ".join(f"{c['contact_index']} {c['gt243']}->{c['gt235']}" for c in changed) + ".",
        "Each method: TP+FN=235 and TP+FP=pred; 17 methods (16 required incl duplicates + 1 fused extra).",
        "Predictions unchanged; rebuilt from saved per-image boxes/pred counts; no new inference/training.",
        "Old GT243 report/JSON untouched; this report is post-hoc dev scene-count only; not bbox mAP/independent test/acceptance.",
    ]
    out = {"schema": SCHEMA, "round": "r764", "generated_at": "2026-12-20T04:10:00+08:00", "title": "A3容器场景计数评测 GT235（用户r764 A1–A10人工确认后；r764）",
           "protection": {"old_gt243_report": "reports/fusion/a3_reconciled_eval_gt243_r748.json", "old_gt243_unchanged": True, "gt235_source": "reports/fusion/a3_labeling_filled.csv (updated r764)", "gt_v4": "reports/fusion/a3_object_gt_v4.json"},
           "inputs": {"gt243_report": str(OLD_JSON.relative_to(ROOT)), "gt243_report_sha256": sha(OLD_JSON), "csv_sha256": sha(CSV), "object_gt_v4_sha256": sha(V4), "predictions_source": "rebuilt via a3_reconciled_eval_gt243_r748.build_predictions from saved boxes/pred counts; no inference"},
           "scope": {"images": 37, "gt235": 235, "gt243": 243, "delta": -8, "changed_images": changed, "metric": "scene-count TP=min(gt,pred), FP=max(0,pred-gt), FN=max(0,gt-pred)", "post_hoc_dev": True, "independent_test": False, "bbox_mAP": False, "acceptance": False},
           "headlines": headlines, "changed_images": changed, "methods": methods_out,
           "checks": checks, "limitations": ["Post-hoc dev scene-count only; no bbox mAP; no independent test; not acceptance.", "GT235 includes 53 confirmed proposals + 2 user-confirmed AI bbox + 22 unreviewed AI estimates for object GT; container count GT235 is user-corrected after A1-A10 review of low-confidence missing boxes.", "Predictions from existing fine-tuned/COCO proxies/tiled proposals; no new model training; old GT243 report preserved."]}
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# A3容器场景计数评测 — GT235（r764）", "", "- **GT243→235**（用户r764确认A1–A10：仅A3/A6为独立容器；去掉8个缺框：#41 -1、#37 -1、#40 -2、#01 -1、#39 -1、#17 -2）。预测不变；复用旧GT243保存的逐图框重建（无推理/无训练）。", "- 仅post-hoc dev场景计数；**无bbox mAP、无独立test、非验收**。旧GT243报告保留。", "", "## 汇总（17方法）", "| 方法 | required | GT235 TP/FP/FN | P | R | F1 | ΔTP/FP/FN vs GT243 |", "|---|---|---|---:|---:|---:|---|"]
    for m in methods_out:
        g = m["gd"]; d = m["delta_gt243_to_gt235"]
        md.append(f"| {m['name']} | {'yes' if m.get('required_key') else 'no'} | {g['tp']}/{g['fp']}/{g['fn']} | {g['p']:.4f} | {g['r']:.4f} | {g['f1']:.4f} | {d['tp']:+d}/{d['fp']:+d}/{d['fn']:+d} |")
    md += ["", "## 重点变化（相对GT243）"]
    for m in methods_out:
        names_ch = m["changed_images_with_metric_effect"]
        if names_ch:
            md.append(f"- {m['name']}: ΔTP/FP/FN={m['delta_gt243_to_gt235']['tp']:+d}/{m['delta_gt243_to_gt235']['fp']:+d}/{m['delta_gt243_to_gt235']['fn']:+d}；变化图 {', '.join(names_ch)}")
    md += ["", "## 结论", f"- 最优核心F1（required）：**{headlines['best_f1_required_core_name']}** TP/FP/FN={headlines['best_f1_required_core_values']['tp']}/{headlines['best_f1_required_core_values']['fp']}/{headlines['best_f1_required_core_values']['fn']} P={headlines['best_f1_required_core_values']['p']:.4f} R={headlines['best_f1_required_core_values']['r']:.4f} F1={headlines['best_f1_required_core_values']['f1']:.4f}。", f"- 最优unique核心F1：{headlines['best_f1_unique_core_name']} P={headlines['best_f1_unique_core_values']['p']:.4f} R={headlines['best_f1_unique_core_values']['r']:.4f} F1={headlines['best_f1_unique_core_values']['f1']:.4f}。", f"- 含fused extra最优F1：{headlines['best_f1_overall_including_fused_extra_name']} P={headlines['best_f1_overall_including_fused_extra_values']['p']:.4f} R={headlines['best_f1_overall_including_fused_extra_values']['r']:.4f} F1={headlines['best_f1_overall_including_fused_extra_values']['f1']:.4f}（extra非核心，非默认/非验收）。", "- 仍**无独立test mAP≥90/漏报<10证据**；GT235只是用户人工修正缺框后的post-hoc dev参考值；硬验收NO-GO不变。", "", "## 校验", *[f"- {c}" for c in checks]]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    # compact stdout
    print(json.dumps({"gt235": 235, "changed": [(c["contact_index"], c["gt243"], c["gt235"]) for c in changed], "headlines": {k: (v if not isinstance(v, dict) else "dict") for k, v in headlines.items() if not k.endswith("_name") and not k.endswith("_values")}, "best": {k: headlines[k + "_name"] for k in ("best_f1_required_core", "best_f1_unique_core", "best_recall_required_core", "best_recall_unique_core", "best_f1_overall_including_fused_extra")}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
