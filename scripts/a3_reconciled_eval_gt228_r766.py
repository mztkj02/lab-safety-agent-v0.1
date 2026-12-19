"""A3 container scene-count evaluation under GT228 (r766 Batch B corrections; user r766/r767)."""
from __future__ import annotations
import csv, hashlib, importlib.util, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; F = ROOT / "reports" / "fusion"
OLD_SCRIPT = ROOT / "scripts" / "a3_reconciled_eval_gt243_r748.py"
OLD_JSON = F / "a3_reconciled_eval_gt235_r764.json"
GT243_JSON = F / "a3_reconciled_eval_gt243_r748.json"
CSV = F / "a3_labeling_filled.csv"; BACKUP = F / "a3_labeling_filled_r765_backup.csv"; V5 = F / "a3_object_gt_v5.json"
OUT_JSON = F / "a3_reconciled_eval_gt228_r766.json"; OUT_MD = F / "a3_reconciled_eval_gt228_r766.md"
SCHEMA = "a3-reconciled-eval-gt228-r766-v1"


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def clean(m):
    keys = ["images", "gt", "pred", "tp", "fp", "fn", "precision", "recall", "f1", "anyhit", "anyhit_pos_images", "positive_images", "zfp_img", "zfp_box", "zero_gt_fp_images", "zero_gt_fp_count"]
    return {k: m.get(k) for k in keys}


def main():
    old = json.loads(OLD_JSON.read_text(encoding="utf-8"))
    gt243 = json.loads(GT243_JSON.read_text(encoding="utf-8")); v5 = json.loads(V5.read_text(encoding="utf-8"))
    names = [r["image"] for r in gt243["gt_rows"]]
    rows_old = list(csv.DictReader(BACKUP.open(encoding="utf-8-sig", newline="")))
    rows_new = list(csv.DictReader(CSV.open(encoding="utf-8-sig", newline="")))
    v5map = {x["image"]: x["expected_gt"] for x in v5["per_image"]}
    # GT235 from backup: use old gt235 current names/values via compute from CSV backup + v4 images? build from old gt235 report's gt? simpler: use backup CSV with contact->image map from gt243 rows
    ci2img = {r["contact_index"]: r["image"] for r in gt243["gt_rows"]}
    gt235 = {ci2img[r["contact_index"]]: int(r["container_count_gt"]) for r in rows_old if r["contact_index"] in ci2img and r["container_count_gt"].strip().isdigit()}
    gt228 = {ci2img[r["contact_index"]]: int(r["container_count_gt"]) for r in rows_new if r["contact_index"] in ci2img and r["container_count_gt"].strip().isdigit()}
    assert len(gt228) == 37 and sum(gt235.values()) == 235 and sum(gt228.values()) == 228
    changed = [{"contact_index": ci, "image": ci2img[ci], "gt235": gt235[ci2img[ci]], "gt228": gt228[ci2img[ci]], "delta": gt228[ci2img[ci]] - gt235[ci2img[ci]]} for ci in sorted(ci2img) if gt235[ci2img[ci]] != gt228[ci2img[ci]]]
    assert len(changed) == 5 and sum(c["delta"] for c in changed) == -7
    assert all(v5map[ci2img[ci]] == gt228[ci2img[ci]] for ci in ci2img if ci2img[ci] in v5map)

    spec = importlib.util.spec_from_file_location("gt243eval_r748", OLD_SCRIPT); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    gt241 = {r["image"]: int(r["gt241_historical"]) for r in gt243["gt_rows"]}
    specs, preds = mod.build_predictions(names, gt241)
    oldm = {m["id"]: m for m in old["methods"]}
    methods = []
    for sp in specs:
        mid = sp["id"]; pred = preds[mid]; om = clean(oldm[mid]["metrics"]["gt235_current"]); nm = clean(mod.compute_metrics(pred, gt228))
        assert om["gt"] == 235 and nm["gt"] == 228 and nm["tp"] + nm["fn"] == 228 and nm["tp"] + nm["fp"] == nm["pred"]
        d = {k: nm[k] - om[k] for k in ("gt", "tp", "fp", "fn", "pred", "precision", "recall", "f1", "anyhit", "zfp_img", "zfp_box") if isinstance(om[k], (int, float)) and isinstance(nm[k], (int, float))}
        eff = []
        for c in changed:
            img = c["image"]; p = int(pred[img]); og = c["gt235"]; ng = c["gt228"]
            otp, ofp, ofn = min(og, p), max(0, p - og), max(0, og - p); ntp, nfp, nfn = min(ng, p), max(0, p - ng), max(0, ng - p)
            eff.append({"contact_index": c["contact_index"], "pred": p, "gt235": og, "gt228": ng, "old_tp_fp_fn": [otp, ofp, ofn], "new_tp_fp_fn": [ntp, nfp, nfn], "delta": [ntp - otp, nfp - ofp, nfn - ofn]})
        methods.append({**sp, "pred_total": nm["pred"], "gt228_current_tp_fp_fn": [nm["tp"], nm["fp"], nm["fn"]], "metrics": {"gt228_current": nm}, "old_gt235_tp_fp_fn": [om["tp"], om["fp"], om["fn"]], "delta_gt235_to_gt228": d, "changed_image_effects": eff, "changed_images_with_metric_effect": [e["contact_index"] for e in eff if e["delta"] != [0, 0, 0]], "gd": {"gt": 228, "tp": nm["tp"], "fp": nm["fp"], "fn": nm["fn"], "pred": nm["pred"], "p": nm["precision"], "r": nm["recall"], "f1": nm["f1"]}})
    req = [m for m in methods if m.get("required_key")]; uniq = [m for m in req if not m.get("duplicate_of")]; extra = [m for m in methods if m.get("extra_fused_pool")]
    def best(ms, key): return max(ms, key=lambda m: (m["metrics"]["gt228_current"][key] if isinstance(m["metrics"]["gt228_current"][key], (int, float)) else -1))
    hl = {"gt235_previous": 235, "gt228_current": 228, "delta": -7, "changed": [c["contact_index"] for c in changed]}
    for label, ms, key in (("best_f1_required_core", req, "f1"), ("best_f1_unique_core", uniq, "f1"), ("best_recall_required_core", req, "recall"), ("best_recall_unique_core", uniq, "recall"), ("best_precision_unique_core", uniq, "precision"), ("best_f1_overall_including_fused_extra", methods, "f1")):
        mm = best(ms, key); hl[label] = {"id": mm["id"], "name": mm["name"], **mm["gd"]}
    checks = [f"GT228 sum = {sum(gt228.values())} = 228; previous GT235 sum={sum(gt235.values())}; delta=-7; 17 methods TP+FN=228 & TP+FP=pred.",
              "Changed 5 rows: " + "; ".join(f"{c['contact_index']} {c['gt235']}->{c['gt228']}" for c in changed) + ".",
              "Predictions unchanged; rebuilt from saved boxes/pred counts via gt243 eval module; no new inference/training; old GT235/GT243 reports kept."]
    out = {"schema": SCHEMA, "round": "r766", "generated_at": "2026-12-20T05:30:00+08:00", "title": "A3容器场景计数评测 GT228（Batch B 15留7删后；r766）", "protection": {"old_gt235_report": str(OLD_JSON.relative_to(ROOT)), "old_gt243_report": str(GT243_JSON.relative_to(ROOT)), "old_reports_unchanged": True, "csv": "a3_labeling_filled.csv", "csv_backup_gt235": BACKUP.name},
           "inputs": {"gt235_report_sha256": sha(OLD_JSON), "csv_sha256": sha(CSV), "backup_sha256": sha(BACKUP), "object_gt_v5_sha256": sha(V5)},
           "scope": {"images": 37, "gt228": 228, "gt235": 235, "delta": -7, "changed": changed, "post_hoc_dev": True, "independent_test": False, "bbox_mAP": False, "acceptance": False},
           "headlines": hl, "changed": changed, "methods": methods, "checks": checks,
           "limitations": ["Post-hoc dev scene-count only; no bbox mAP; no independent test; not acceptance.", "GT228 after user Batch B human corrections (15 keep/7 remove); predictions unchanged; old GT235/GT243 kept.", "GT228 still includes 36 human-drawn boxes + AI-estimated bbox coordinates for 34 human-confirmed boxes; object GT v5=70 all human-confirmed independence but bbox provenance mixed."]}
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# A3容器场景计数评测 GT228（r766）", "", "- GT235→**GT228**（用户Batch B：15留7删；#37 3→2、#22 9→8、#01 7→6、#39 11→9、#17 8→6）；预测不变；复用保存逐图预测；post-hoc dev；无bbox mAP/无独立test/非验收；旧GT235/GT243保留。", "", "| 方法 | GT228 TP/FP/FN | P | R | F1 | ΔTP/FP/FN vs GT235 |", "|---|---|---|---:|---:|---:|---|"]
    for m in methods:
        g = m["gd"]; d = m["delta_gt235_to_gt228"]; md.append(f"| {m['name']} | {g['tp']}/{g['fp']}/{g['fn']} | {g['p']:.4f} | {g['r']:.4f} | {g['f1']:.4f} | {d['tp']:+d}/{d['fp']:+d}/{d['fn']:+d} |")
    md += ["", "## 重点", f"- 最优核心F1：**{hl['best_f1_required_core']['name']}** TP/FP/FN={hl['best_f1_required_core']['tp']}/{hl['best_f1_required_core']['fp']}/{hl['best_f1_required_core']['fn']} P={hl['best_f1_required_core']['p']:.4f} R={hl['best_f1_required_core']['r']:.4f} F1={hl['best_f1_required_core']['f1']:.4f}。", f"- 最优unique核心F1：{hl['best_f1_unique_core']['name']} P={hl['best_f1_unique_core']['p']:.4f} R={hl['best_f1_unique_core']['r']:.4f} F1={hl['best_f1_unique_core']['f1']:.4f}。", f"- 含fused extra最优F1：{hl['best_f1_overall_including_fused_extra']['name']} P={hl['best_f1_overall_including_fused_extra']['p']:.4f} R={hl['best_f1_overall_including_fused_extra']['r']:.4f} F1={hl['best_f1_overall_including_fused_extra']['f1']:.4f}（extra非核心）。", "- 仍无独立test mAP≥90/漏报<10证据；NO-GO不变。"]
    if any(m["changed_images_with_metric_effect"] for m in methods):
        md += ["", "## 有指标变化的图"] + [f"- {m['name']}: ΔTP/FP/FN={m['delta_gt235_to_gt228']['tp']:+d}/{m['delta_gt235_to_gt228']['fp']:+d}/{m['delta_gt235_to_gt228']['fn']:+d}；{m['changed_images_with_metric_effect']}" for m in methods if m["changed_images_with_metric_effect"]]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"gt": 228, "delta": -7, "changed": [(c["contact_index"], c["gt235"], c["gt228"]) for c in changed], "best_core": hl["best_f1_required_core"], "best_unique": hl["best_f1_unique_core"], "fused_extra": hl["best_f1_overall_including_fused_extra"], "v2": next(m["gd"] for m in methods if m["id"] == "v2.bbox_proposals"), "v2_delta": next(m["delta_gt235_to_gt228"] for m in methods if m["id"] == "v2.bbox_proposals")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
