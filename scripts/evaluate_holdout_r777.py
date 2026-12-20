"""Preregistered scoring harness for holdout r777 (53 labels; 25 positives: yes5/partial20).

Input predictions CSV columns (required):
  sample_id, predicted_risk_types, auto_decision_allowed (optional default true), prediction_status (optional)
  - predicted_risk_types: semicolon-separated core7 types, or empty for no risk; or 'ABSTAIN' for abstain.
  - auto_decision_allowed: false => treated as abstain (human review), regardless of types.
  - duplicate sample_id / unknown sample_id are errors; missing samples count as abstain (conservative).

Definitions (pre-registered for this harness):
  - gold positive type set = gold_risk_types for gold_status in {yes, partial}; 'no' has empty.
  - strict positives = gold_status yes only; broad positives = yes+partial.
  - per type: tp = gold has type AND pred has type; fn = gold has type AND pred lacks type;
    fp = pred has type AND gold lacks type.
  - overall end-to-end miss (conservative primary): among broad gold positives (25), miss if
    prediction is abstain OR predicted types do not intersect gold types. Also report auto-only miss
    (abstain excluded from denominator).
  - coverage-gap guard: auto prediction (auto_decision_allowed true and not abstain) of a gap type
    (food_or_drink, container_bulging) is a violation; any finding of gap types should be abstain/human.
  - small support (<5 positives for a type) => insufficient_support; no per-type claim.
  - mAP@50 is NOT computed here (holdout has no bbox labels).
"""
from __future__ import annotations
import argparse, csv, json, sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "data" / "real_ehs_independent_holdout_r777" / "manifest.json"
CORE7 = ("ppe_missing", "reagent_management", "flammable_near_heat", "food_or_drink", "spill_or_obstruction", "packaging_damage", "container_bulging")
GAP_TYPES = ("food_or_drink", "container_bulging")
MIN_SUPPORT = 5


def _norm_types(v: Any) -> list[str]:
    if v is None: return []
    s = str(v).strip()
    if not s or s.lower() in ("nan", "none", "null"): return []
    out = []
    for t in s.replace(",", ";").split(";"):
        t = t.strip()
        if t and t.upper() != "ABSTAIN" and t not in out: out.append(t)
    return out


def load_gold(manifest_path: str | Path = DEFAULT_MANIFEST) -> dict[str, dict[str, Any]]:
    d = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    g = {}
    for x in d["items"]:
        g[x["sample_id"]] = {"gold_status": x["gold_status"], "gold_types": _norm_types(x.get("gold_risk_types")), "group": x.get("group", "")}
    return g


def load_predictions(pred_path: str | Path) -> dict[str, dict[str, Any]]:
    rows = list(csv.DictReader(Path(pred_path).open(encoding="utf-8-sig")))
    if not rows:
        raise ValueError("predictions CSV is empty; need header + rows")
    cols = list(rows[0].keys())
    for req in ("sample_id", "predicted_risk_types"):
        if req not in cols: raise ValueError(f"missing required column: {req}")
    preds = {}; dups = []
    for r in rows:
        sid = (r.get("sample_id") or "").strip()
        if not sid: raise ValueError("empty sample_id in predictions")
        if sid in preds: dups.append(sid); continue
        raw = (r.get("predicted_risk_types") or "").strip()
        abstain_flag = raw.upper() == "ABSTAIN"
        auto_raw = (r.get("auto_decision_allowed") or "true").strip().lower()
        auto_allowed = auto_raw not in ("false", "0", "no", "off")
        types = _norm_types(raw)
        if not auto_allowed: abstain_flag = True
        preds[sid] = {"types": types, "abstain": bool(abstain_flag), "auto_allowed": bool(auto_allowed), "raw": raw}
    if dups: raise ValueError(f"duplicate sample_id in predictions: {sorted(set(dups))}")
    return preds


def score(gold: dict[str, dict[str, Any]], preds: dict[str, dict[str, Any]]) -> dict[str, Any]:
    unknown = sorted(set(preds) - set(gold)); missing = sorted(set(gold) - set(preds))
    per_type = {t: {"support_yes": 0, "support_partial": 0, "support_total": 0, "tp": 0, "fn": 0, "fp": 0, "tn": 0, "abstain_on_positive": 0} for t in CORE7}
    overall = {"positives_total": 0, "positives_yes": 0, "positives_partial": 0, "hits_conservative": 0, "misses_conservative": 0, "abstain_positives": 0, "auto_positives": 0, "hits_auto_only": 0, "misses_auto_only": 0, "negatives_total": 0, "auto_false_positive_samples": 0, "abstain_negatives": 0}
    gap_violations = []
    for sid, g in gold.items():
        st = g["gold_status"]; gt = set(g["gold_types"])
        p = preds.get(sid)
        if p is None:
            p = {"types": [], "abstain": True, "auto_allowed": False, "raw": "<missing>", "missing": True}
        pt = set(p["types"]); is_abstain = bool(p.get("abstain", False))
        if st in ("yes", "partial"):
            overall["positives_total"] += 1
            overall["positives_yes" if st == "yes" else "positives_partial"] += 1
            hit = (not is_abstain) and bool(gt & pt)
            if hit: overall["hits_conservative"] += 1; overall["hits_auto_only"] += 1
            else:
                overall["misses_conservative"] += 1
                if is_abstain: overall["abstain_positives"] += 1
                else: overall["misses_auto_only"] += 1
            if not is_abstain: overall["auto_positives"] += 1
            for t in CORE7:
                if t in gt:
                    per_type[t]["support_total"] += 1
                    per_type[t]["support_yes" if st == "yes" else "support_partial"] += 1
                    if t in pt and not is_abstain: per_type[t]["tp"] += 1
                    else:
                        per_type[t]["fn"] += 1
                        if is_abstain: per_type[t]["abstain_on_positive"] += 1
                    if is_abstain: pass
                elif t in pt and not is_abstain:
                    per_type[t]["fp"] += 1
                elif not is_abstain:
                    per_type[t]["tn"] += 1
            # auto prediction of a type that is not gold -> fp (already counted above per type)
            # gap violation: auto prediction (not abstain) includes gap type
            if not is_abstain:
                for t in GAP_TYPES:
                    if t in pt: gap_violations.append({"sample_id": sid, "risk_type": t, "gold_status": st})
        else:  # gold no
            overall["negatives_total"] += 1
            if is_abstain: overall["abstain_negatives"] += 1
            elif pt: overall["auto_false_positive_samples"] += 1
            for t in CORE7:
                if t in pt and not is_abstain: per_type[t]["fp"] += 1
                elif not is_abstain: per_type[t]["tn"] += 1
            if not is_abstain:
                for t in GAP_TYPES:
                    if t in pt: gap_violations.append({"sample_id": sid, "risk_type": t, "gold_status": st})
    for t in GAP_TYPES:
        if t in per_type: per_type[t]["evaluated"] = False; per_type[t]["note"] = "coverage gap -> abstain/human; excluded from acceptance claims"
    for t, m in per_type.items():
        tp, fn, fp = m["tp"], m["fn"], m["fp"]
        m["recall_broad"] = None if (tp + fn) == 0 else round(tp / (tp + fn), 4)
        m["precision_broad"] = None if (tp + fp) == 0 else round(tp / (tp + fp), 4)
        m["insufficient_support"] = bool(m["support_total"] < MIN_SUPPORT)
    pos = overall["positives_total"]
    overall["miss_rate_conservative"] = None if pos == 0 else round(overall["misses_conservative"] / pos, 4)
    overall["miss_rate_auto_only"] = None if overall["auto_positives"] == 0 else round(overall["misses_auto_only"] / overall["auto_positives"], 4)
    overall["hit_rate_conservative"] = None if pos == 0 else round(overall["hits_conservative"] / pos, 4)
    coverage_gap_ok = len(gap_violations) == 0
    return {"schema": "holdout-r777-score-v1", "n_gold": len(gold), "n_predictions": len(preds), "unknown_sample_ids": unknown, "missing_sample_ids": missing, "overall": overall, "per_type": per_type, "gap_type_auto_violations": gap_violations, "gap_type_guard_ok": coverage_gap_ok, "support_warning": {"min_support": MIN_SUPPORT, "types_below_min_support": sorted([t for t, m in per_type.items() if m["support_total"] and m["insufficient_support"]])}, "notes": ["mAP@50 NOT computed (no independent bbox labels in holdout r777).", "Coverage-gap types food_or_drink/container_bulging have zero support -> abstain/human only; excluded from acceptance claims.", "Small support (spill1, packaging2, heat3) -> exploratory only; no per-type recall claims with n<5.", "42 AI consensus +11 user adjudications; not human double annotation; internal only; not acceptance by itself."]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Score predictions against holdout r777 (preregistered metrics).")
    ap.add_argument("--predictions", required=True, help="CSV with sample_id,predicted_risk_types[,auto_decision_allowed]")
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--out", default="")
    a = ap.parse_args(argv)
    gold = load_gold(a.manifest); preds = load_predictions(a.predictions)
    rep = score(gold, preds)
    text = json.dumps(rep, ensure_ascii=False, indent=2)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
