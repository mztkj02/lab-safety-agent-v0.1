#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""task-72 (r743): A4 normal30 normal-FP candidate semantic diagnosis + offline policy gates.

Zero-API, read-only replay.  For the archived raw outputs we recompute

    facts_v2_guard.guard_facts_response(raw, risk_types=RISK_TYPES)
      -> fact_candidate_gateway.gate_fact_candidates(guard, cfg={"enabled": True})
      -> abstention_confidence_gate.apply_confidence_and_abstention(guard, gateway,
                                                                      min_candidate_confidence=0.7)

then extract per-candidate features (risk_type, confidence, bound objects, labels, flags,
evidence cues, gateway decisions/reasons), compare normal30 against the 4 positive dev
references (A4 independent dev run = primary; GLM shadow run = sensitivity), and replay
a pre-declared grid of offline gates.

Outputs (only these two files are written):
    reports/fusion/a4_normal_candidate_policy_r743.json
    reports/fusion/a4_normal_candidate_policy_r743.md

Everything here is post-hoc, non-blind dev analysis on tiny n; the positive references are
source labels (not gold, not user-confirmed) and this is NOT acceptance.  No defaults,
data, blind sets, guard/gateway modules or git state are modified.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean as _mean, median as _median
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for _p in (SRC, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from prompt_ab_compact_bb_evidence_f_pilot import RISK_TYPES  # noqa: E402
from facts_v2_guard import guard_facts_response  # noqa: E402
from fact_candidate_gateway import gate_fact_candidates  # noqa: E402
from abstention_confidence_gate import apply_confidence_and_abstention  # noqa: E402

RISK_TYPES = [str(x) for x in RISK_TYPES]
CONF_THRESHOLD = 0.7
REAGENT = "reagent_management"
PPE = "ppe_missing"
SPILL = "spill_or_obstruction"

FUS = ROOT / "reports" / "fusion"
NORMAL_RAW = FUS / "a4_normal30_independent_probe_work" / "raw_responses.json"
NORMAL_REPLAY = FUS / "a4_normal30_gate_replay.json"
DEV_A4_RAW = FUS / "a4_independent_vision_dev_probe_work" / "raw_responses.json"
DEV_A4_REPORT = FUS / "a4_independent_vision_dev_probe.json"
DEV_SHADOW_RAW = FUS / "dev_prompt_guard_shadow_work" / "raw_responses.json"
DEV_SHADOW_REPORT = FUS / "dev_prompt_guard_shadow.json"
OUT_JSON = FUS / "a4_normal_candidate_policy_r743.json"
OUT_MD = FUS / "a4_normal_candidate_policy_r743.md"

TAGS = ["normal30", "pos_a4", "pos_sh", "norm_a4", "norm_sh"]
TAG_META = {
    "normal30": {
        "title": "A4 normal30 (Command Code DeepSeek V4.1 Flash, B1f prompt; user-confirmed normal, non-blind dev)",
        "denominator_frames": 28,
        "denominator_slots": 28,
    },
    "pos_a4": {
        "title": "dev positives / A4 independent (Command Code DeepSeek V4.1 Flash; 4 ehs_* source-reference positives, same prompt/model as normal30)",
        "denominator_frames": 4,
        "denominator_slots": 7,
    },
    "pos_sh": {
        "title": "dev positives / GLM shadow (GLM-4V-Flash B1f; 4 ehs_* source-reference positives; prior shadow, different model; sensitivity only)",
        "denominator_frames": 4,
        "denominator_slots": 3,
    },
    "norm_a4": {
        "title": "dev normals / A4 independent (commons_006/016/021/042; separate run, same model/prompt; overlapping images with normal30)",
        "denominator_frames": 4,
        "denominator_slots": 6,
    },
    "norm_sh": {
        "title": "dev normals / GLM shadow (commons_006/016/021/042; prior shadow run, different model; overlapping images with normal30)",
        "denominator_frames": 4,
        "denominator_slots": 4,
    },
}

LABEL_CUES = ("标签", "标贴", "字迹", "字样", "文字")
STRICT_LABEL_CUES = ("标签", "标贴", "字迹")
PPE_MISSING_CUES = ("未戴", "没戴", "未穿", "没穿", "未佩戴", "没有佩戴", "缺少", "未配备", "无防护", "未使用", "没有戴")
PPE_ITEM_CUES = ("手套", "护目镜", "口罩", "防护", "实验服", "白大褂")
LABEL_OBSERVED = ("illegible", "readable")
LABEL_NONEMPTY = ("illegible", "readable", "absent")


# --------------------------------------------------------------------------- #
# I/O helpers
# --------------------------------------------------------------------------- #
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- #
# Replay (zero API)
# --------------------------------------------------------------------------- #
def run_pipeline(entry: Mapping[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    raw = entry.get("raw") or ""
    finish = str(entry.get("finish_reason") or "stop")
    guard = guard_facts_response(raw, finish_reason=finish, risk_types=RISK_TYPES)
    gateway = gate_fact_candidates(guard, second_guard_result=None, cfg={"enabled": True})
    after = apply_confidence_and_abstention(guard, gateway, min_candidate_confidence=CONF_THRESHOLD)
    return guard, gateway, after


def replay_dataset(raw: Mapping[str, Any], dataset: str,
                   meta_by_sid: Optional[Mapping[str, Any]] = None) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    frames: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for sid, entry in raw.items():
        if not isinstance(entry, Mapping):
            skipped.append({"sample_id": str(sid), "reason": "entry_not_mapping"})
            continue
        status = entry.get("http_status", 200)
        if status != 200:
            skipped.append({"sample_id": str(sid), "http_status": status,
                            "http_error": entry.get("http_error")})
            continue
        guard, gateway, after = run_pipeline(entry)
        meta = (meta_by_sid or {}).get(sid, {})
        group = str(meta.get("group") or ("normal" if dataset == "normal30" else ""))
        ref_raw = [str(x) for x in (meta.get("reference") or [])]
        ref_risks = [x for x in ref_raw if x in RISK_TYPES]
        frames.append({
            "sample_id": str(sid),
            "dataset": dataset,
            "group": group,
            "reference_raw": ref_raw,
            "reference_risk_types": ref_risks,
            "guard": guard,
            "gateway": gateway,
            "after": after,
        })
    return frames, skipped


# --------------------------------------------------------------------------- #
# Candidate / frame features
# --------------------------------------------------------------------------- #
def _inventory(guard: Mapping[str, Any]) -> Dict[str, Mapping[str, Any]]:
    inv: Dict[str, Mapping[str, Any]] = {}
    for o in guard.get("inventory") or []:
        if isinstance(o, Mapping) and o.get("id") is not None:
            inv[str(o.get("id"))] = o
    return inv


def _bound_objects(frame: Mapping[str, Any], cand: Mapping[str, Any]) -> List[Mapping[str, Any]]:
    inv = _inventory(frame["guard"])
    return [inv.get(str(x), {}) for x in (cand.get("bound_object_ids") or [])]


def _ev_has(ev: Any, cues: Sequence[str]) -> bool:
    s = str(ev or "")
    return any(k in s for k in cues)


def _any_ev_has(objs: Sequence[Mapping[str, Any]], cues: Sequence[str]) -> bool:
    return any(_ev_has(o.get("evidence"), cues) for o in objs)


def _has_label(objs: Sequence[Mapping[str, Any]], allowed: Sequence[str]) -> bool:
    return any(str(o.get("label") or "") in allowed for o in objs)


def _has_cat_label(objs: Sequence[Mapping[str, Any]], cats: Sequence[str], allowed: Sequence[str]) -> bool:
    return any(str(o.get("category") or "") in cats and str(o.get("label") or "") in allowed for o in objs)


def _maxc(c: Mapping[str, Any]) -> float:
    v = c.get("max_confidence")
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else -1.0


def candidate_feature(frame: Mapping[str, Any], cand: Mapping[str, Any]) -> Dict[str, Any]:
    objs = _bound_objects(frame, cand)
    ids = [str(x) for x in (cand.get("bound_object_ids") or [])]
    cats = [str(o.get("category") or "") for o in objs]
    labs = [str(o.get("label") or "") for o in objs]
    flags = [str(x) for o in objs for x in (o.get("flags") or [])]
    evs = [str(o.get("evidence") or "") for o in objs]
    confs = cand.get("confidences") if isinstance(cand.get("confidences"), (list, tuple)) else []
    resolved = [c for c in confs if isinstance(c, (int, float)) and not isinstance(c, bool)]
    max_conf = cand.get("max_confidence")
    min_conf = cand.get("min_confidence")
    gateway_reasons = [str(x) for x in (cand.get("gateway_reasons") or [])]
    reasons = [str(x) for x in (cand.get("reasons") or [])]
    added_reasons = [x for x in reasons if x not in gateway_reasons]
    return {
        "tag": frame.get("tag"),
        "dataset": frame.get("dataset"),
        "sample_id": frame["sample_id"],
        "group": frame.get("group"),
        "reference_risk_types": list(frame.get("reference_risk_types") or []),
        "risk_type": str(cand.get("risk_type") or ""),
        "decision": str(cand.get("decision") or ""),
        "original_decision": str(cand.get("original_decision") or ""),
        "top_reason": str(cand.get("reason") or ""),
        "gateway_reasons": gateway_reasons,
        "gate_reasons_added": added_reasons,
        "all_reasons": reasons,
        "a4_status": str(cand.get("a4_status") or ""),
        "max_confidence": max_conf,
        "min_confidence": min_conf,
        "mean_confidence": round(float(_mean(resolved)), 4) if resolved else None,
        "confidences": list(confs),
        "n_bound_objects": len(ids),
        "bound_object_ids": ids,
        "bound_categories": sorted(set(cats)),
        "bound_category_counts": dict(Counter(cats)),
        "bound_labels": sorted(set(labs)),
        "bound_label_counts": dict(Counter(labs)),
        "bound_flags": sorted(set(flags)),
        "any_liq_flag": "liq" in flags,
        "any_comb_flag": "comb" in flags,
        "any_label_nonempty": any(x != "" for x in labs),
        "any_label_illegible": any(x == "illegible" for x in labs),
        "any_label_absent": any(x == "absent" for x in labs),
        "any_label_readable": any(x == "readable" for x in labs),
        "label_cue_in_evidence": _any_ev_has(objs, LABEL_CUES),
        "strict_label_cue_in_evidence": _any_ev_has(objs, STRICT_LABEL_CUES),
        "ppe_missing_cue_in_evidence": _any_ev_has(objs, PPE_MISSING_CUES),
        "ppe_item_cue_in_evidence": _any_ev_has(objs, PPE_ITEM_CUES),
        "any_bound_container_or_glassware": any(x in ("container", "glassware") for x in cats),
        "bound_evidence": evs,
    }


def frame_feature(frame: Mapping[str, Any]) -> Dict[str, Any]:
    after_cands = [c for c in (frame["after"].get("candidates") or []) if isinstance(c, Mapping)]
    before_cands = [c for c in (frame["gateway"].get("candidates") or []) if isinstance(c, Mapping)]
    rts_before = [str(c.get("risk_type") or "") for c in before_cands]
    rts_after = [str(c.get("risk_type") or "") for c in after_cands]
    ref = set(frame.get("reference_risk_types") or [])
    confs = [float(c.get("max_confidence")) for c in after_cands
             if isinstance(c.get("max_confidence"), (int, float)) and not isinstance(c.get("max_confidence"), bool)]
    return {
        "tag": frame.get("tag"),
        "dataset": frame.get("dataset"),
        "sample_id": frame["sample_id"],
        "group": frame.get("group"),
        "reference_raw": list(frame.get("reference_raw") or []),
        "reference_risk_types": list(frame.get("reference_risk_types") or []),
        "guard_status": frame["guard"].get("status"),
        "guard_risk_candidates": [str(x) for x in (frame["guard"].get("risk_candidates") or [])],
        "gateway_decision": frame["gateway"].get("decision"),
        "before_candidate_count": len(before_cands),
        "before_risk_types": rts_before,
        "after_candidate_count": len(after_cands),
        "after_risk_types": rts_after,
        "after_frame_decision": frame["after"].get("frame_decision"),
        "after_decision_counts": dict(Counter(str(c.get("decision") or "") for c in after_cands)),
        "frame_max_confidence": max(confs) if confs else None,
        "reference_hit_before": bool(ref & set(rts_before)),
        "reference_hit_after": bool(ref & set(rts_after)),
    }


def summarize_features(tag: str, frames: Sequence[Mapping[str, Any]], feats: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    tag_feats = [f for f in feats if f["tag"] == tag]
    tag_frames = [f for f in frames if f["tag"] == tag]
    cand_frames = [f for f in tag_frames if f["after_candidate_count"] > 0]
    confs = [float(f["max_confidence"]) for f in tag_feats if isinstance(f["max_confidence"], (int, float))]
    frame_max = [float(f["frame_max_confidence"]) for f in cand_frames if isinstance(f["frame_max_confidence"], (int, float))]
    added_reasons = Counter()
    for f in tag_feats:
        for r in f.get("gate_reasons_added") or []:
            added_reasons[str(r)] += 1
    return {
        "frames_total": len(tag_frames),
        "candidate_frames": len(cand_frames),
        "slots": len(tag_feats),
        "multi_candidate_frame_counts": dict(Counter(str(f["after_candidate_count"]) for f in cand_frames if f["after_candidate_count"] > 1)),
        "risk_type_slot_counts": dict(Counter(f["risk_type"] for f in tag_feats)),
        "risk_type_frame_counts": dict(Counter(rt for f in tag_frames for rt in set(f["after_risk_types"]))),
        "bound_label_counts": dict(Counter(l for f in tag_feats for l in f["bound_labels"] for _ in range(f["bound_label_counts"][l]))),
        "bound_category_counts": dict(Counter(c for f in tag_feats for c in f["bound_categories"] for _ in range(f["bound_category_counts"][c]))),
        "bound_flag_counts": dict(Counter(x for f in tag_feats for x in f["bound_flags"])),
        "max_confidence": {
            "min": min(confs) if confs else None,
            "median": _median(confs) if confs else None,
            "max": max(confs) if confs else None,
            "histogram": {f"{k:.1f}": v for k, v in sorted(Counter(round(float(x), 4) for x in confs).items())},
            "slots_lt_0.7": sum(1 for x in confs if x < 0.7),
            "slots_ge_0.7": sum(1 for x in confs if x >= 0.7),
            "slots_ge_0.8": sum(1 for x in confs if x >= 0.8),
            "slots_ge_0.9": sum(1 for x in confs if x >= 0.9),
        },
        "frame_max_confidence": {
            "min": min(frame_max) if frame_max else None,
            "median": _median(frame_max) if frame_max else None,
            "max": max(frame_max) if frame_max else None,
            "histogram": {f"{k:.1f}": v for k, v in sorted(Counter(round(float(x), 4) for x in frame_max).items())},
            "frames_ge_0.8": sum(1 for x in frame_max if x >= 0.8),
            "frames_ge_0.9": sum(1 for x in frame_max if x >= 0.9),
        },
        "slots_any_label_nonempty": sum(1 for f in tag_feats if f["any_label_nonempty"]),
        "slots_any_label_illegible": sum(1 for f in tag_feats if f["any_label_illegible"]),
        "slots_any_label_absent": sum(1 for f in tag_feats if f["any_label_absent"]),
        "slots_any_label_readable": sum(1 for f in tag_feats if f["any_label_readable"]),
        "slots_label_cue_in_evidence": sum(1 for f in tag_feats if f["label_cue_in_evidence"]),
        "slots_strict_label_cue_in_evidence": sum(1 for f in tag_feats if f["strict_label_cue_in_evidence"]),
        "slots_any_liq_flag": sum(1 for f in tag_feats if f["any_liq_flag"]),
        "slots_any_comb_flag": sum(1 for f in tag_feats if f["any_comb_flag"]),
        "slots_any_bound_container_or_glassware": sum(1 for f in tag_feats if f["any_bound_container_or_glassware"]),
        "after_decision_counts": dict(Counter(f["decision"] for f in tag_feats)),
        "original_decision_counts": dict(Counter(f["original_decision"] for f in tag_feats)),
        "gate_reasons_added_counts": dict(added_reasons),
        "gateway_candidate_reasons_nonempty_slots": sum(1 for f in tag_feats if f["gateway_reasons"]),
        "gateway_reason_counts": dict(Counter(r for f in tag_feats for r in f["gateway_reasons"])),
        "top_reason_counts": dict(Counter(f["top_reason"] for f in tag_feats)),
        "reference_hit_frames": sum(1 for f in tag_frames if f["reference_hit_after"]),
    }


# --------------------------------------------------------------------------- #
# Offline gates
# --------------------------------------------------------------------------- #
def _atom_keep(atom: str, frame: Mapping[str, Any], cand: Mapping[str, Any]) -> bool:
    rt = str(cand.get("risk_type") or "")
    objs = _bound_objects(frame, cand)
    labs = [str(o.get("label") or "") for o in objs]
    if atom.startswith("A_"):
        return _maxc(cand) >= float(atom[2:])
    if atom.startswith("B_reagent_"):
        return rt != REAGENT or _maxc(cand) >= float(atom[len("B_reagent_"):])
    if atom == "D_existing":
        return True
    if atom == "D_drop_low07":
        return _maxc(cand) >= 0.7
    if atom == "F_drop_ppe":
        return rt != PPE
    if atom == "F_drop_spill":
        return rt != SPILL
    if atom == "F_only_reagent":
        return rt == REAGENT
    if atom == "F_ppe_cue":
        if rt != PPE:
            return True
        return _any_ev_has(objs, PPE_MISSING_CUES) and _any_ev_has(objs, PPE_ITEM_CUES)
    if atom == "F_reagent_cue":
        return rt != REAGENT or _any_ev_has(objs, LABEL_CUES)
    if atom == "F_reagent_cue_strict":
        return rt != REAGENT or _any_ev_has(objs, STRICT_LABEL_CUES)
    if atom == "F_reagent_label_nonempty":
        return rt != REAGENT or any(x != "" for x in labs)
    if atom == "F_reagent_label_observed":
        return rt != REAGENT or _has_label(objs, LABEL_OBSERVED)
    if atom == "F_reagent_illegible":
        return rt != REAGENT or "illegible" in labs
    if atom == "F_reagent_illegible_or_absent":
        return rt != REAGENT or _has_label(objs, ("illegible", "absent"))
    if atom == "F_reagent_container_label_nonempty":
        return rt != REAGENT or _has_cat_label(objs, ("container", "glassware"), LABEL_NONEMPTY)
    if atom == "F_reagent_container_observed":
        return rt != REAGENT or _has_cat_label(objs, ("container", "glassware"), LABEL_OBSERVED)
    if atom == "F_reagent_cat_container":
        return rt != REAGENT or any(str(o.get("category") or "") in ("container", "glassware") for o in objs)
    if atom == "F_reagent_not_liq":
        return rt != REAGENT or "liq" not in [str(x) for o in objs for x in (o.get("flags") or [])]
    if atom == "G_reagent_basis_missing":
        gw_reasons = [str(x) for x in (cand.get("gateway_reasons") or [])]
        return not (rt == REAGENT and "candidate_basis_missing:reagent_label_risk_fact" in gw_reasons)
    if atom == "G_any_basis_missing":
        gw_reasons = [str(x) for x in (cand.get("gateway_reasons") or [])]
        return not any(x.startswith("candidate_basis_missing:") for x in gw_reasons)
    if atom == "G_guard_needs_human":
        gw_reasons = [str(x) for x in (cand.get("gateway_reasons") or [])]
        return "guard_needs_human_review" not in gw_reasons
    if atom == "G_reagent_basis_or_guard_human":
        gw_reasons = [str(x) for x in (cand.get("gateway_reasons") or [])]
        if rt == REAGENT and "candidate_basis_missing:reagent_label_risk_fact" in gw_reasons:
            return False
        return "guard_needs_human_review" not in gw_reasons
    raise KeyError(f"unknown atom: {atom}")


def apply_steps(frame: Mapping[str, Any], steps: Sequence[str]) -> List[Mapping[str, Any]]:
    """Return the surviving subset of frame['after']['candidates'] under the gate steps."""
    cands = [c for c in (frame["after"].get("candidates") or []) if isinstance(c, Mapping)]
    for atom in steps:
        if atom.startswith("E_frame_"):
            t = float(atom[len("E_frame_"):])
            if not any(_maxc(c) >= t for c in cands):
                cands = []
        elif atom == "C_cap1":
            if len(cands) > 1:
                # highest max_confidence; ties keep the earlier gateway/after order
                best_i = max(range(len(cands)), key=lambda i: (_maxc(cands[i]), -i))
                cands = [cands[best_i]]
        else:
            cands = [c for c in cands if _atom_keep(atom, frame, c)]
    return cands


def build_gate_defs() -> List[Tuple[str, str, str, List[str]]]:
    defs: List[Tuple[str, str, str, List[str]]] = []
    for t in (0.5, 0.6, 0.7, 0.8, 0.9):
        ts = f"{t:.1f}"
        defs.append((f"A_max_conf>={ts}", "A confidence threshold",
                     f"slot gate: keep candidate iff max_confidence >= {ts} (all risk types)", [f"A_{ts}"]))
    for t in (0.5, 0.6, 0.7, 0.8, 0.9):
        ts = f"{t:.1f}"
        defs.append((f"B_reagent_max_conf>={ts}", "B risk-specific confidence threshold",
                     f"slot gate: reagent_management kept iff max_confidence >= {ts}; other risk types unaffected", [f"B_reagent_{ts}"]))
    for t in (0.5, 0.6, 0.7, 0.8, 0.9):
        ts = f"{t:.1f}"
        defs.append((f"E_frame_any_conf>={ts}", "E frame-level high-confidence requirement",
                     f"frame gate: if no candidate has max_confidence >= {ts}, drop all candidates in the frame", [f"E_frame_{ts}"]))
    defs += [
        ("C_cap1", "C candidate cap", "frame gate: keep only the single highest-max_confidence candidate per frame (ties keep earlier order)", ["C_cap1"]),
        ("D_existing", "D existing gate", "identity baseline = existing guard/gateway + confidence/abstention gate after escalation (no candidate removed; 1 low-conf rule_reentry->human_review)", ["D_existing"]),
        ("D_drop_low07", "D drop low-conf only", "slot gate: drop candidates with max_confidence < 0.7 (existing gate only escalates these; this variant drops them)", ["D_drop_low07"]),
        ("F_drop_ppe", "F risk-type drop", "drop all ppe_missing candidates; other types unaffected (no ppe positive in dev refs -> recall untested)", ["F_drop_ppe"]),
        ("F_drop_spill", "F risk-type drop", "drop all spill_or_obstruction candidates; other types unaffected", ["F_drop_spill"]),
        ("F_only_reagent", "F risk-type drop", "keep only reagent_management candidates (drops ppe_missing + spill_or_obstruction)", ["F_only_reagent"]),
        ("F_ppe_cue", "F evidence-basis gate", "keep ppe_missing only if bound-object evidence has a missing-PPE cue AND a PPE item cue; other types unaffected", ["F_ppe_cue"]),
        ("F_reagent_cue", "F evidence-basis gate", "keep reagent_management only if bound-object evidence contains a label cue (标签/标贴/字迹/字样/文字); other types unaffected", ["F_reagent_cue"]),
        ("F_reagent_cue_strict", "F evidence-basis gate", "keep reagent_management only if bound-object evidence contains a strict label cue (标签/标贴/字迹); other types unaffected", ["F_reagent_cue_strict"]),
        ("F_reagent_label_nonempty", "F structured-label gate", "keep reagent_management only if >=1 bound object has a recorded label state (label != empty: illegible/readable/absent); other types unaffected", ["F_reagent_label_nonempty"]),
        ("F_reagent_label_observed", "F structured-label gate", "keep reagent_management only if >=1 bound object has label in {illegible, readable} (drops blank AND absent); other types unaffected", ["F_reagent_label_observed"]),
        ("F_reagent_illegible", "F structured-label gate", "keep reagent_management only if >=1 bound object has label == illegible; other types unaffected", ["F_reagent_illegible"]),
        ("F_reagent_illegible_or_absent", "F structured-label gate", "keep reagent_management only if >=1 bound object has label in {illegible, absent}; other types unaffected", ["F_reagent_illegible_or_absent"]),
        ("F_reagent_container_label_nonempty", "F structured-label gate", "keep reagent_management only if >=1 container/glassware bound object has a recorded label state; other types unaffected", ["F_reagent_container_label_nonempty"]),
        ("F_reagent_container_observed", "F structured-label gate", "keep reagent_management only if >=1 container/glassware bound object has label in {illegible, readable}; other types unaffected", ["F_reagent_container_observed"]),
        ("F_reagent_cat_container", "F category gate", "keep reagent_management only if >=1 bound object is container/glassware; other types unaffected", ["F_reagent_cat_container"]),
        ("F_reagent_not_liq", "F flag gate", "drop reagent_management if any bound object has liq flag; other types unaffected", ["F_reagent_not_liq"]),
        ("G_reagent_basis_missing", "G gateway reason gate", "drop reagent_management candidates whose gateway reasons include candidate_basis_missing:reagent_label_risk_fact (existing gateway semantic basis: no bound object label in {absent, illegible, back_or_occluded}); other types unaffected", ["G_reagent_basis_missing"]),
        ("G_any_basis_missing", "G gateway reason gate", "drop any candidate whose gateway reasons include any candidate_basis_missing:* reason (e.g. reagent + spill); other candidates unaffected", ["G_any_basis_missing"]),
        ("G_guard_needs_human", "G gateway reason gate", "drop any candidate whose gateway reasons include guard_needs_human_review; other candidates unaffected", ["G_guard_needs_human"]),
        ("G_reagent_basis_or_guard_human", "G gateway reason gate", "drop reagent candidates with the reagent basis-missing reason AND any candidate with guard_needs_human_review (union of G_reagent_basis_missing + G_guard_needs_human)", ["G_reagent_basis_or_guard_human"]),
    ]
    for base in ("F_reagent_cue", "F_reagent_cue_strict", "F_reagent_label_nonempty",
                 "F_reagent_label_observed", "F_reagent_illegible"):
        defs.append((base + "+C_cap1", "F+cap1 combo", f"{base} followed by C_cap1", [base, "C_cap1"]))
        defs.append((base + "+F_ppe_cue", "F+ppe combo", f"{base} AND F_ppe_cue", [base, "F_ppe_cue"]))
        defs.append((base + "+F_ppe_cue+C_cap1", "F+ppe+cap1 combo", f"{base} AND F_ppe_cue followed by C_cap1", [base, "F_ppe_cue", "C_cap1"]))
    return defs


def evaluate_steps(frames_by_tag: Mapping[str, Sequence[Mapping[str, Any]]],
                   steps: Sequence[str]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for tag in TAGS:
        fs = frames_by_tag[tag]
        before_candidate_frames = sum(1 for f in fs if f["after"].get("candidates"))
        before_slots = sum(len(f["after"].get("candidates") or []) for f in fs)
        before_refhit = sum(1 for f in fs if any(c["risk_type"] in (f.get("reference_risk_types") or [])
                                               for c in (f["after"].get("candidates") or [])))
        surviving: List[str] = []
        lost: List[str] = []
        suppressed_by_rt: Counter = Counter()
        slots_after = 0
        after_refhit = 0
        for f in fs:
            cands = apply_steps(f, steps)
            kept_ids = {id(c) for c in cands}
            slots_after += len(cands)
            if cands:
                surviving.append(f["sample_id"])
            elif f["after"].get("candidates"):
                lost.append(f["sample_id"])
            for c in (f["after"].get("candidates") or []):
                if id(c) not in kept_ids:
                    suppressed_by_rt[str(c.get("risk_type") or "")] += 1
            if any(c["risk_type"] in (f.get("reference_risk_types") or []) for c in cands):
                after_refhit += 1
        out[tag] = {
            "frames_total": len(fs),
            "candidate_frames_before": before_candidate_frames,
            "candidate_frames_after": len(surviving),
            "slots_before": before_slots,
            "slots_after": slots_after,
            "lost_frames": lost,
            "surviving_frames": surviving,
            "suppressed_slots_by_risk_type": dict(suppressed_by_rt),
            "refhit_frames_before": before_refhit,
            "refhit_frames_after": after_refhit,
        }
    return out


# --------------------------------------------------------------------------- #
# Markdown helpers
# --------------------------------------------------------------------------- #
def _fmt_counter(c: Mapping[str, Any], empty: str = "∅") -> str:
    if not c:
        return "—"
    parts = []
    for k in sorted(c, key=lambda x: (str(x) == "", -int(c[x]) if isinstance(c[x], (int, float)) else 0, str(x))):
        kk = empty if str(k) == "" else str(k)
        parts.append(f"{kk}:{c[k]}")
    return ", ".join(parts)


def _fmt_num_hist(h: Mapping[str, Any]) -> str:
    if not h:
        return "—"
    return ", ".join(f"{k}:{h[k]}" for k in sorted(h, key=lambda x: float(x)))


def _slot_brief(cf: Mapping[str, Any]) -> str:
    labels = _fmt_counter(cf.get("bound_label_counts") or {})
    return (f"{cf['risk_type']}(c={cf['max_confidence']}; lab=[{labels}]; cue={'Y' if cf['label_cue_in_evidence'] else 'N'}; "
            f"liq={'Y' if cf['any_liq_flag'] else 'N'})")


def _ids(xs: Sequence[str], limit: int = 40) -> str:
    if not xs:
        return "—"
    items = list(xs)
    if len(items) > limit:
        return ", ".join(f"`{x}`" for x in items[:limit]) + f" …(+{len(items) - limit})"
    return ", ".join(f"`{x}`" for x in items)


def _short_tag(tag: str) -> str:
    return {"normal30": "normal30", "pos_a4": "pos-A4(prior)", "pos_sh": "pos-shadow(GLM)",
            "norm_a4": "dev-norm-A4", "norm_sh": "dev-norm-shadow"}.get(tag, tag)


def _pos_guard_text(g: Mapping[str, Any]) -> str:
    return "PASS" if g["positive_guard_pass"] else "FAIL"


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> int:
    normal_raw = load_json(NORMAL_RAW)
    normal_replay = load_json(NORMAL_REPLAY)
    dev_a4_raw = load_json(DEV_A4_RAW)
    dev_a4_report = load_json(DEV_A4_REPORT)
    dev_shadow_raw = load_json(DEV_SHADOW_RAW)
    dev_shadow_report = load_json(DEV_SHADOW_REPORT)

    dev_ref = {str(s["sample_id"]): {"group": str(s.get("group") or ""),
                                     "reference": [str(x) for x in (s.get("reference") or [])]}
               for s in dev_a4_report["samples"]}
    # same 8 frame ids/reference provenance are reused for the GLM shadow raw archive
    shadow_ref = dict(dev_ref)

    normal_frames, normal_skipped = replay_dataset(normal_raw, "normal30")
    dev_a4_frames, dev_a4_skipped = replay_dataset(dev_a4_raw, "dev_a4", dev_ref)
    dev_shadow_frames, dev_shadow_skipped = replay_dataset(dev_shadow_raw, "dev_shadow", shadow_ref)

    frames_by_tag: Dict[str, List[Dict[str, Any]]] = {t: [] for t in TAGS}
    for f in normal_frames:
        f["tag"] = "normal30"
        frames_by_tag["normal30"].append(f)
    for f in dev_a4_frames:
        f["tag"] = "pos_a4" if f["group"] == "positive" else "norm_a4"
        frames_by_tag[f["tag"]].append(f)
    for f in dev_shadow_frames:
        f["tag"] = "pos_sh" if f["group"] == "positive" else "norm_sh"
        frames_by_tag[f["tag"]].append(f)

    feats: List[Dict[str, Any]] = []
    frame_rows: List[Dict[str, Any]] = []
    for tag in TAGS:
        for f in frames_by_tag[tag]:
            frame_rows.append(frame_feature(f))
            for c in f["after"].get("candidates") or []:
                if isinstance(c, Mapping):
                    feats.append(candidate_feature(f, c))
    feats_by_tag: Dict[str, List[Dict[str, Any]]] = {t: [f for f in feats if f["tag"] == t] for t in TAGS}

    # ---------------- cross-checks against stored archives ---------------- #
    replay_rows = {str(r["sample_id"]): r for r in normal_replay["rows"]}
    row_mismatch: List[Dict[str, Any]] = []
    for f in normal_frames:
        r = replay_rows.get(f["sample_id"])
        if r is None:
            row_mismatch.append({"sample_id": f["sample_id"], "reason": "missing_stored_row"})
            continue
        got = {
            "before_slots": len(f["gateway"].get("candidates") or []),
            "after_slots": len(f["after"].get("candidates") or []),
            "gateway_decision": f["gateway"].get("decision"),
            "after_frame_decision": f["after"].get("frame_decision"),
        }
        exp = {k: r.get(k) for k in got}
        if got != exp:
            row_mismatch.append({"sample_id": f["sample_id"], "got": got, "expected": exp})

    normal_sum_before = sum(len(f["gateway"].get("candidates") or []) for f in normal_frames)
    normal_sum_after = sum(len(f["after"].get("candidates") or []) for f in normal_frames)
    normal_cand_frames = sum(1 for f in normal_frames if f["after"].get("candidates"))
    normal_before_decision = Counter(str(c.get("decision") or "") for f in normal_frames for c in (f["gateway"].get("candidates") or []))
    normal_after_decision = Counter(str(c.get("decision") or "") for f in normal_frames for c in (f["after"].get("candidates") or []))
    normal_after_frame_dec = Counter(str(f["after"].get("frame_decision") or "") for f in normal_frames)
    expected_after_frame_dec = {str(k): int(v) for k, v in (normal_replay["summary"].get("after_frame_decisions") or {}).items()}
    expected_before_by_decision = {str(k): int(v) for k, v in (normal_replay["summary"].get("before_by_decision") or {}).items()}
    expected_after_by_decision = {str(k): int(v) for k, v in (normal_replay["summary"].get("after_by_decision") or {}).items()}
    normal_crosschecks = {
        "row_fields_checked": ["before_slots", "after_slots", "gateway_decision", "after_frame_decision"],
        "rows_compared": len(normal_frames),
        "row_mismatch_count": len(row_mismatch),
        "row_mismatches": row_mismatch,
        "stored_summary_valid_frames": normal_replay["summary"].get("valid_frames"),
        "recomputed_valid_frames": len(normal_frames),
        "stored_skipped": normal_replay["summary"].get("skipped"),
        "recomputed_skipped": [s["sample_id"] for s in normal_skipped],
        "before_slots_stored": normal_replay["summary"].get("before_slots"),
        "before_slots_recomputed": normal_sum_before,
        "after_slots_stored": normal_replay["summary"].get("after_slots"),
        "after_slots_recomputed": normal_sum_after,
        "candidate_frames_stored": normal_replay["summary"].get("before_candidate_frames"),
        "candidate_frames_recomputed": normal_cand_frames,
        "before_by_decision_stored": expected_before_by_decision,
        "before_by_decision_recomputed": dict(normal_before_decision),
        "after_by_decision_stored": expected_after_by_decision,
        "after_by_decision_recomputed": dict(normal_after_decision),
        "after_frame_decisions_stored": expected_after_frame_dec,
        "after_frame_decisions_recomputed": dict(normal_after_frame_dec),
        "all_count_crosschecks_match": bool(
            len(normal_frames) == normal_replay["summary"].get("valid_frames")
            and normal_sum_before == normal_replay["summary"].get("before_slots")
            and normal_sum_after == normal_replay["summary"].get("after_slots")
            and normal_cand_frames == normal_replay["summary"].get("before_candidate_frames")
            and dict(normal_before_decision) == expected_before_by_decision
            and dict(normal_after_decision) == expected_after_by_decision
            and dict(normal_after_frame_dec) == expected_after_frame_dec
            and len(row_mismatch) == 0
        ),
        "note": "Zero-candidate rows differ only in gateway.summary.by_decision formatting (stored replay row omits/no_candidate); candidate counts & frame decisions match all 28 rows. Recompute uses current modules with cfg={'enabled': True}, min_candidate_confidence=0.7.",
    }

    dev_a4_candidates_match = []
    for f in dev_a4_frames:
        stored = next((s for s in dev_a4_report["samples"] if str(s["sample_id"]) == f["sample_id"]), None)
        got = [str(c.get("risk_type") or "") for c in (f["gateway"].get("candidates") or [])]
        exp = [str(x) for x in ((stored or {}).get("risk_candidates") or [])]
        dev_a4_candidates_match.append({"sample_id": f["sample_id"], "recomputed": got, "stored": exp, "equal": got == exp})
    dev_a4_pos_hit = sum(1 for f in frames_by_tag["pos_a4"] if f["reference_hit_after"]) if "reference_hit_after" in frames_by_tag["pos_a4"][0] else sum(
        1 for f in frames_by_tag["pos_a4"] if any(c["risk_type"] in f["reference_risk_types"] for c in (f["after"].get("candidates") or [])))
    dev_a4_norm_cand_frames = sum(1 for f in frames_by_tag["norm_a4"] if f["after"].get("candidates"))
    dev_a4_crosschecks = {
        "samples_compared": len(dev_a4_candidates_match),
        "candidate_sets_equal": sum(1 for r in dev_a4_candidates_match if r["equal"]),
        "candidate_set_mismatches": [r for r in dev_a4_candidates_match if not r["equal"]],
        "stored_positive_hit_reference": dev_a4_report["summary"].get("positive_hit_reference"),
        "recomputed_positive_hit_reference": dev_a4_pos_hit,
        "stored_normal_candidate_frames": dev_a4_report["summary"].get("normal_candidate_frames"),
        "recomputed_normal_candidate_frames": dev_a4_norm_cand_frames,
        "stored_candidates_frames": dev_a4_report["summary"].get("candidates_frames"),
        "recomputed_candidate_frames": sum(1 for f in dev_a4_frames if f["after"].get("candidates")),
        "all_match": bool(len(dev_a4_candidates_match) == 8 and all(r["equal"] for r in dev_a4_candidates_match)
                          and dev_a4_pos_hit == dev_a4_report["summary"].get("positive_hit_reference")
                          and dev_a4_norm_cand_frames == dev_a4_report["summary"].get("normal_candidate_frames")),
    }

    sh_pos_hit = sum(1 for f in frames_by_tag["pos_sh"] if any(c["risk_type"] in f["reference_risk_types"] for c in (f["after"].get("candidates") or [])))
    sh_pos_with_cand = sum(1 for f in frames_by_tag["pos_sh"] if f["after"].get("candidates"))
    sh_norm_with_cand = sum(1 for f in frames_by_tag["norm_sh"] if f["after"].get("candidates"))
    sh_norm_slots = sum(len(f["after"].get("candidates") or []) for f in frames_by_tag["norm_sh"])
    shadow_crosschecks = {
        "stored_normal_with_candidates": (dev_shadow_report["summary"].get("normal_controls") or {}).get("with_candidates"),
        "recomputed_normal_with_candidates": sh_norm_with_cand,
        "stored_normal_candidates_total": (dev_shadow_report["summary"].get("normal_controls") or {}).get("candidates_total"),
        "recomputed_normal_candidates_total": sh_norm_slots,
        "stored_positive_hit_ref": (dev_shadow_report["summary"].get("positives") or {}).get("hit_ref"),
        "recomputed_positive_hit_ref": sh_pos_hit,
        "recomputed_positive_frames_with_candidate": sh_pos_with_cand,
        "all_match": bool(sh_norm_with_cand == (dev_shadow_report["summary"].get("normal_controls") or {}).get("with_candidates")
                          and sh_norm_slots == (dev_shadow_report["summary"].get("normal_controls") or {}).get("candidates_total")
                          and sh_pos_hit == (dev_shadow_report["summary"].get("positives") or {}).get("hit_ref")),
    }

    # ---------------- feature distributions ---------------- #
    features_summary = {tag: summarize_features(tag, frame_rows, feats) for tag in TAGS}

    # ---------------- gate evaluation ---------------- #
    gate_results: List[Dict[str, Any]] = []
    for name, family, desc, steps in build_gate_defs():
        res = evaluate_steps(frames_by_tag, steps)
        pa, ps = res["pos_a4"], res["pos_sh"]
        pos_pass = bool(
            pa["candidate_frames_after"] == pa["candidate_frames_before"]
            and pa["refhit_frames_after"] == pa["refhit_frames_before"]
            and ps["candidate_frames_after"] == ps["candidate_frames_before"]
            and ps["refhit_frames_after"] == ps["refhit_frames_before"]
        )
        gate_results.append({
            "name": name,
            "family": family,
            "description": desc,
            "steps": steps,
            "positive_guard_pass": pos_pass,
            "normal30": res["normal30"],
            "pos_a4": res["pos_a4"],
            "pos_sh": res["pos_sh"],
            "norm_a4": res["norm_a4"],
            "norm_sh": res["norm_sh"],
        })
    gate_by_name = {g["name"]: g for g in gate_results}

    passing_shortlist = sorted(
        [g for g in gate_results if g["positive_guard_pass"] and
         (g["normal30"]["candidate_frames_after"] < g["normal30"]["candidate_frames_before"]
          or g["normal30"]["slots_after"] < g["normal30"]["slots_before"])],
        key=lambda g: (g["normal30"]["candidate_frames_after"], g["normal30"]["slots_after"], g["name"]),
    )

    # ---------------- recommendations ---------------- #
    def brief(name: str) -> Dict[str, Any]:
        g = gate_by_name[name]
        return {
            "gate": name,
            "description": g["description"],
            "positive_guard_pass": g["positive_guard_pass"],
            "normal30": {
                "frames_after": f"{g['normal30']['candidate_frames_after']}/{g['normal30']['frames_total']}",
                "frames_delta": g["normal30"]["candidate_frames_after"] - g["normal30"]["candidate_frames_before"],
                "slots_after": f"{g['normal30']['slots_after']}/{g['normal30']['frames_total']}",
                "slots_delta": g["normal30"]["slots_after"] - g["normal30"]["slots_before"],
                "lost_frames": g["normal30"]["lost_frames"],
                "suppressed_slots_by_risk_type": g["normal30"]["suppressed_slots_by_risk_type"],
            },
            "pos_a4": {k: g["pos_a4"][k] for k in ("candidate_frames_before", "candidate_frames_after", "slots_before", "slots_after", "refhit_frames_before", "refhit_frames_after", "lost_frames")},
            "pos_sh": {k: g["pos_sh"][k] for k in ("candidate_frames_before", "candidate_frames_after", "slots_before", "slots_after", "refhit_frames_before", "refhit_frames_after", "lost_frames")},
            "norm_a4": {k: g["norm_a4"][k] for k in ("candidate_frames_after", "slots_after")},
            "norm_sh": {k: g["norm_sh"][k] for k in ("candidate_frames_after", "slots_after")},
        }

    recommendations = {
        "primary_for_next_preregistered_shadow_test_only": {
            "gate": "F_reagent_label_nonempty",
            "why": "conservative label-basis rule: no reagent_management candidate from bound objects with zero recorded label state; retains every positive candidate frame and every reference risk-type hit in BOTH positive references (A4 prior + GLM shadow); largest normal30 reduction among the conservative (non-drop-absent, non-drop-ppe) gates.",
            "numbers": brief("F_reagent_label_nonempty"),
        },
        "primary_plus_slot_cap": {
            "gate": "F_reagent_label_nonempty+C_cap1",
            "why": "primary gate + one-candidate-per-frame cap; same surviving frames, slots collapse to one per surviving frame; positive candidate frames & ref hits unchanged in both references.",
            "numbers": brief("F_reagent_label_nonempty+C_cap1"),
        },
        "softer_lexical_alternative": {
            "gate": "F_reagent_cue",
            "why": "keeps one extra normal30 frame (#068, evidence contains 字样) relative to strict/nonempty; same positive retention; use if broader cue recall is preferred.",
            "numbers": brief("F_reagent_cue"),
        },
        "slot_compression_only": {
            "gate": "C_cap1",
            "why": "does not reduce candidate frames, but cuts normal30 candidate slots 28->22 (-6) and positive A4 slots 7->4 while keeping all positive frames/ref hits (shadow unaffected); useful reviewer-load reduction, combine with primary.",
            "numbers": brief("C_cap1"),
        },
        "aggressive_stress_test_not_deploy": {
            "gate": "F_reagent_label_observed+F_ppe_cue",
            "why": "largest reduction while still passing both positive references on any-candidate & ref-hit (normal 10/28 frames); BUT drops label==absent reagent candidates and ppe candidates lacking explicit missing-PPE evidence; 0 ppe positives and 0 absent-label confirmed positives in dev refs, so recall risk is untested; shadow ehs_003 readable reagent survives this gate. Keep as tier-2 hypothesis only.",
            "numbers": brief("F_reagent_label_observed+F_ppe_cue"),
            "with_cap1": brief("F_reagent_label_observed+F_ppe_cue+C_cap1"),
        },
        "gateway_reason_signal_not_a_free_gate": {
            "observation": ("normal30 reagent slots: 9/22 already carry gateway reason candidate_basis_missing:reagent_label_risk_fact "
                            "(existing gateway semantic basis = no bound object label in {absent, illegible, back_or_occluded}: src/fact_candidate_gateway.py::_semantic_basis_reasons). "
                            "Those 9 slots are exactly 016/021/037/047/061/066/068/069/071 -- the same 9 reagent slots suppressed by R1 F_reagent_label_nonempty. "
                            "But the existing gateway only adds a reason and routes to human_review; it does not remove candidates. "
                            "Hard-filtering on that reason gives normal30 14/28 frames & 19 slots (like R1) and keeps Pos-A4 4/4 ref3, BUT it drops shadow ehs_003 (readable labels, 0.9) -- shadow goes 2/4 candidate frames / ref-hit 0/4 -> not robust across models. "
                            "R1 (structured label non-empty) keeps shadow ehs_003 while suppressing the same 9 normal30 reagent slots."),
            "G_reagent_basis_missing": brief("G_reagent_basis_missing"),
            "G_any_basis_missing": brief("G_any_basis_missing"),
            "G_guard_needs_human": brief("G_guard_needs_human"),
            "G_reagent_basis_or_guard_human": brief("G_reagent_basis_or_guard_human"),
        },
        "rejected_examples": [
            {"gate": "A_max_conf>=0.8", "why": "normal30 帧 22→12 但正例塌缩：Pos-A4 4→1（ref-hit 3→1）、Pos-shadow 3→1（ref-hit 1）；A4 prior 的 ehs_028/ehs_014/ehs_044 全部掉。"},
            {"gate": "A_max_conf>=0.9", "why": "normal30 22→11；Pos-A4 4→1、Pos-shadow 3→1；同样灾难性掉正例。"},
            {"gate": "E_frame_any_conf>=0.8", "why": "normal 22→12 但 Pos-A4 4→1、Pos-shadow 3→1。"},
            {"gate": "B_reagent_max_conf>=0.8", "why": "normal 22→13；Pos-A4 仍 3/4、ref-hit 3（ehs_028 的 reagent 0.5 本就不是参考命中），但 Pos-shadow 掉 2/3 候选正例（ehs_028 与 ehs_014 的 0.7）→ 1/4 帧；模型/prompt 敏感、不稳健。"},
            {"gate": "F_reagent_illegible", "why": "normal 22→11；Pos-A4 仍 4/4 ref3，但 Pos-shadow 的 ehs_003（全 readable、0.9）唯一候选被丢 → 2/4 帧 / ref-hit 0；杀掉 shadow 的一个来源参考 reagent 正例。"},
            {"gate": "F_reagent_not_liq", "why": "normal 22→11；Pos-shadow 全部 3 个候选正例都带 liq flag → 0/4；A4 prior 正例恰好无 liq flag，说明该 flag 用法随模型/prompt 变动 → reject。"},
            {"gate": "F_drop_spill", "why": "丢掉 ehs_044_bucea 唯一的 spill 候选（A4 prior 的 ref-hit spill）→ 帧 4→3、ref-hit 3→2；shadow 不受影响。"},
            {"gate": "F_only_reagent", "why": "丢掉 ehs_044 的 spill 参考命中与 ehs_014 的 food_or_drink 参考命中（只剩非参考的 reagent）→ A4 prior 帧 4→3、ref-hit 3→1。"},
            {"gate": "G_reagent_basis_missing", "why": "normal 22→14 帧 / 28→19 槽且 Pos-A4 4/4 ref3，但 shadow ehs_003 的 reagent 也被 gateway 标了 basis_missing（readable）→ shadow 只剩 2/4 候选帧、ref-hit 0/4；把现有 gateway reason 直接当硬门会杀 shadow 参考命中 → 不稳健。"},
            {"gate": "G_any_basis_missing", "why": "normal 22→14 帧 / 28→17 槽，但 Pos-A4 的 ehs_044 spill 候选也带 spill basis_missing → 丢唯一候选与 spill 参考命中（帧 4→3、ref-hit 3→2）→ reject。"},
        ],
    }

    next_test = {
        "status": "proposal only; not executed",
        "preregister_before_any_new_data": [
            "Freeze gate code/definitions and this script hash; do not retune cues/thresholds on the evaluation set.",
            "Primary hypotheses: (R1) reagent_management requires >=1 bound object with a recorded label state (F_reagent_label_nonempty), optionally + C_cap1; secondary (R1b) strict label-cue in bound evidence; exploratory only (R2) F_reagent_label_observed + F_ppe_cue.",
            "Primary endpoints: normal candidate-frame rate (frames with >=1 candidate / valid frames) and candidate slots per frame; positive any-candidate frame retention and reference-risk-type hit retention; report raw counts and Wilson 95% CIs.",
            "Non-inferiority guard: pre-set margin, e.g. retain all positive reference hits and >=90% of positive frames (any-candidate); with 4 positives the CI is too wide to establish non-inferiority, so n>=20-30 positives (>=2-3 per risk type) is required.",
            "Sample needed: fresh normal frames >=60-100 (not the normal30/dev8 images; include out-of-distribution normal labs, clean glassware, unlabeled glassware, people doing non-hazardous work) and positives covering reagent (incl. label-absent/unlabeled reagent bottles), ppe_missing (0 in current positive refs), spill/obstruction, flammable_near_heat, food_or_drink, packaging_damage, container_bulging; source-label confirmation for positives is a prerequisite (current positives are source labels only, not gold).",
            "Run blind or independently adjudicated; keep normal30/dev8 only as dev diagnostics; never report these numbers as acceptance.",
            "Shadow-only implementation: every suppressed candidate must emit a machine-readable suppression reason (e.g. reagent_no_label_basis / ppe_no_missing_cue) and remain in audit counts; do NOT silently convert a frame to no_candidate; existing guard/gateway fail-closed and abstention semantics unchanged; no default/config change without separate user approval.",
        ],
        "secondary_analyses": [
            "Compare A4-prior vs GLM-shadow sensitivity for every atom; reject any atom whose positive retention differs qualitatively across model prompts (observed for F_reagent_illegible, F_reagent_not_liq, B_reagent_max_conf>=0.8).",
            "Prompt-side follow-up: normal30 reagent candidates are mostly colored-liquid glassware or unlabeled equipment; clarify the reagent_management definition (missing/illegible labels on reagent containers vs all liquid containers) in a prompt A/B with frozen gate as held-out.",
            "If R1 passes, test R2 atoms (label_observed / ppe_cue) only as a separate preregistered round after adequate ppe-positive and absent-label-positive coverage.",
        ],
    }

    inputs_meta = {}
    for name, path in [("normal30_raw", NORMAL_RAW), ("normal30_gate_replay", NORMAL_REPLAY),
                       ("dev_a4_raw", DEV_A4_RAW), ("dev_a4_report", DEV_A4_REPORT),
                       ("dev_shadow_raw", DEV_SHADOW_RAW), ("dev_shadow_report", DEV_SHADOW_REPORT)]:
        inputs_meta[name] = {"path": str(path.relative_to(ROOT)).replace("\\", "/"),
                             "bytes": path.stat().st_size, "sha256": sha256_file(path)}

    datasets_overview = {}
    for tag in TAGS:
        fs = frames_by_tag[tag]
        datasets_overview[tag] = {
            "title": TAG_META[tag]["title"],
            "frames_total": len(fs),
            "candidate_frames_before": sum(1 for f in fs if f["after"].get("candidates")),
            "slots_before": sum(len(f["after"].get("candidates") or []) for f in fs),
            "reference_hit_frames_before": sum(1 for f in fs if any(c["risk_type"] in f["reference_risk_types"] for c in (f["after"].get("candidates") or []))),
            "after_decision_counts": dict(Counter(str(c.get("decision") or "") for f in fs for c in (f["after"].get("candidates") or []))),
        }
    datasets_overview["normal30"]["executed_frames"] = len(normal_raw)
    datasets_overview["normal30"]["skipped"] = normal_skipped
    datasets_overview["normal30"]["valid_frames"] = len(normal_frames)
    datasets_overview["dev_a4"] = {
        "executed_frames": len(dev_a4_raw), "skipped": dev_a4_skipped,
        "positive_group": {k: datasets_overview["pos_a4"][k] for k in ("frames_total", "candidate_frames_before", "slots_before", "reference_hit_frames_before")},
        "normal_group": {k: datasets_overview["norm_a4"][k] for k in ("frames_total", "candidate_frames_before", "slots_before")},
        "positive_hit_reference": dev_a4_pos_hit,
    }
    datasets_overview["dev_shadow"] = {
        "executed_frames": len(dev_shadow_raw), "skipped": dev_shadow_skipped,
        "positive_group": {k: datasets_overview["pos_sh"][k] for k in ("frames_total", "candidate_frames_before", "slots_before", "reference_hit_frames_before")},
        "normal_group": {k: datasets_overview["norm_sh"][k] for k in ("frames_total", "candidate_frames_before", "slots_before")},
        "positive_hit_reference": sh_pos_hit,
    }

    positive_references = {
        sid: {"group": v["group"], "source_reference": v["reference"]}
        for sid, v in dev_ref.items() if v["group"] == "positive"
    }
    positive_ref_note = ("positive labels are source-reference labels from the real_ehs dev set / a4_independent_vision_dev_probe.json; "
                         "per dev_prompt_guard_shadow.md provenance note they are not user-confirmed and not gold; only 4 frames, "
                         "covering source refs reagent_management(1), flammable_near_heat(1), food_or_drink(1), spill_or_obstruction(1); "
                         "predicted positives include 0 ppe_missing/missing-label-confirmed examples.")

    out_json = {
        "schema": "a4-normal-candidate-policy-r743.v1",
        "task": "task-72",
        "title": "A4 normal30 normal-FP candidate semantic diagnosis and post-hoc offline policy gates (r743)",
        "generated_at": _now(),
        "scope": "Zero-API post-hoc offline analysis of archived A4 normal30 raw outputs (28 valid of 30 executed; 2 HTTP400 skipped) and 8-frame non-blind dev archive (A4 independent + GLM shadow). Read-only replay through existing guard/gateway/abstention modules; candidate gates evaluated offline only. NOT blind, NOT acceptance, NOT deployment; defaults/modules/data/blind untouched; no git operations.",
        "status": {
            "blind": False,
            "acceptance": False,
            "post_hoc": True,
            "zero_api": True,
            "tiny_n": True,
            "default_change": False,
            "recommended_for_next_preregistered_test_only": "F_reagent_label_nonempty",
        },
        "replay_config": {
            "guard": "src/facts_v2_guard.guard_facts_response(raw, finish_reason=entry.finish_reason or 'stop', risk_types=prompt_ab_compact_bb_evidence_f_pilot.RISK_TYPES)",
            "gateway": "src/fact_candidate_gateway.gate_fact_candidates(guard, second_guard_result=None, cfg={'enabled': True})",
            "abstention_confidence_gate": "src/abstention_confidence_gate.apply_confidence_and_abstention(guard, gateway, min_candidate_confidence=0.7)",
            "risk_types": RISK_TYPES,
            "min_candidate_confidence": CONF_THRESHOLD,
            "note": "Normal30 replay reproduces stored a4_normal30_gate_replay.json counts exactly (see crosschecks). For A4 dev raw, finish_reason is 'stop' for all 8 frames (stored in a4_independent_vision_dev_probe.json samples); GLM shadow raw archives have no finish_reason and stored md says all stop -> 'stop'.",
        },
        "inputs": inputs_meta,
        "datasets": datasets_overview,
        "crosschecks": {
            "normal30_replay": normal_crosschecks,
            "dev_a4_report": dev_a4_crosschecks,
            "dev_shadow_report": shadow_crosschecks,
        },
        "positive_references": positive_references,
        "positive_reference_note": positive_ref_note,
        "feature_distributions": features_summary,
        "candidate_roster": feats,
        "frame_roster": frame_rows,
        "gates": gate_results,
        "positive_guard_definition": "PASS iff (pos_a4 candidate frames after == before == 4 AND pos_a4 ref-hit frames after == before == 3 AND pos_sh candidate frames after == before == 3 AND pos_sh ref-hit frames after == before == 1). pos_sh before has 3/4 candidate frames because ehs_044_bucea has no candidate in the GLM shadow run; ref-hit before = 1 (ehs_003 only).",
        "passing_shortlist_sorted_by_normal_frames": [g["name"] for g in passing_shortlist],
        "recommendations": recommendations,
        "next_preregistered_test": next_test,
        "caveats": [
            "normal30: 30 executed, 28 valid (commons_054/055 HTTP400 skipped); 22/28 valid frames have >=1 candidate; 28 slots = reagent_management 22 + ppe_missing 4 + spill_or_obstruction 2. These are user-confirmed normal (non-blind dev) from the project labels; candidate frames are relative to that user-confirmed normal status, not a blind FPR.",
            "Positive references: only 4 frames each (A4 prior / GLM shadow), source-reference labels only (not gold, not user-confirmed); A4 prior refs: ehs_003 reagent_management, ehs_028 flammable_near_heat, ehs_014 food_or_drink, ehs_044 spill_or_obstruction. No ppe_missing positive, no label-absent/unlabeled-reagent positive, no packaging_damage/container_bulging positive. Positive retention is therefore not recall.",
            "All gates were chosen after inspecting the same normal30/dev8 data: post-hoc, multiple comparisons, tiny n; no statistical significance / no CI-based non-inferiority claim. Do not report as acceptance or FPR improvement.",
            "Cue gates use hand-written Chinese cue lists (标签/标贴/字迹/字样/文字 etc.) that are prompt/language/model sensitive; GLM shadow vs A4 prior already shows label/flag distribution shifts (e.g. shadow ehs_003 reagent has all readable labels + liq flags; A4 prior same frame has illegible/readable with no liq flags).",
            "C_cap1 reduces slots only, not candidate-frame count; frame-level candidate presence remains 22/28 before any frame gate.",
            "Confidence thresholds alone (A/B/E): 0.5-0.7 do not reduce normal30 candidate frames because 27/28 slots are >=0.7 and all 22 frames retain >=1 high-confidence candidate; >=0.8/0.9 reduce normal but collapse positive dev candidates (A4 prior 4->1, shadow 3->1) -> rejected.",
            "F_reagent_label_nonempty drops 8 normal30 candidate frames (commons_021/037/047/061/066/068/069/071) where all bound objects had blank label state; same 14-frame count as strict cue gate. It relies on the structured label field, so a model that omits label fields but mentions labels in evidence would be suppressed; the less aggressive F_reagent_cue keeps #068 (字样 evidence) and gives 15 frames.",
            "Gate simulation only removes candidates; it does not construct new frame decisions/abstentions. Any shadow implementation must log suppressed candidates with reasons and preserve guard fail-closed/abstention behavior; no default change in this task.",
            "normal30 vs dev-norm A4 are different runs of the same 4 commons_006/016/021/042 images (prompt/model same, run variance changes candidate sets), so dev-norm counts are auxiliary only, not an independent test set.",
            "Gateway reasons already carry signal: 9/22 normal30 reagent slots carry candidate_basis_missing:reagent_label_risk_fact (existing gateway semantic basis = no bound object label in {absent, illegible, back_or_occluded}); those 9 slots are exactly the 9 reagent slots suppressed by F_reagent_label_nonempty. The gateway only adds a reason and routes to human_review; it does not remove candidates. Hard-filtering on that reason (G_reagent_basis_missing) gives normal30 14/28 frames but fails Pos-shadow ehs_003 (readable reagent, ref-hit) -> 2/4 frames / ref-hit 0; not robust across model prompts. 11/22 normal30 slots also include 2 spill basis_missing; 2 normal slots have guard_needs_human_review + confidence_offanchor (042, 066); after gate adds candidate_supported_only_by_low_confidence on 1 normal slot (011 reagent 0.5).",
            "No API calls, no changes to src/, default config, labels, blind sets, inputs or git; only the two declared report outputs + this script are written.",
        ],
    }

    OUT_JSON.write_text(json.dumps(out_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ======================= Markdown report ======================= #
    md: List[str] = []
    A = md.append
    A("# A4 normal30 正常 FP 候选语义诊断与离线门控回放（r743，零 API，post-hoc dev）")
    A("")
    A(f"- generated_at: `{out_json['generated_at']}`｜task-72｜schema `a4-normal-candidate-policy-r743.v1`")
    A("- 输入：A4 normal30 独立视觉 raw（30 执行→28 HTTP200 有效，`commons_054/055` HTTP400 跳过）＋ A4 independent dev8 raw（4 来源正例 + 4 正常，同模型/同 prompt）＋ GLM dev shadow raw（8 帧，prior shadow，不同模型，仅敏感性参考）")
    A("- 回放：`facts_v2_guard.guard_facts_response` → `fact_candidate_gateway.gate_fact_candidates(cfg={'enabled': True})` → `abstention_confidence_gate.apply_confidence_and_abstention(min_candidate_confidence=0.7)`；**全部离线零 API**，不写默认/数据/blind，不 commit。")
    A("- **口径红旗**：非盲 dev、post-hoc、n 极小（normal30=28 有效帧；正例参考各只有 4 帧；正例是来源参考标签、非用户确认/非金标；dev 参考只作方向）；**不是验收、不是 FPR 数字、不是召回率**。")
    A("")

    A("## 0. 一句话结论")
    A("")
    primary = brief("F_reagent_label_nonempty")
    p_plus = brief("F_reagent_label_nonempty+C_cap1")
    agg = brief("F_reagent_label_observed+F_ppe_cue")
    cap1 = brief("C_cap1")
    soft = brief("F_reagent_cue")
    A(f"- **置信阈值门（A/B/E）基本无效或伤正例**：normal30 的 28 个候选槽中 **27/28 的 max_confidence ≥0.7**，22 个候选帧每帧都有 ≥1 个高置信候选；0.5–0.7 阈值 normal30 候选帧 **22→22 不变**；0.8/0.9 虽把 normal30 压到 12/11 帧，但 A4 正例帧 4→1、shadow 正例 3→1，**不可接受**。")
    A(f"- **最佳保守门（推荐仅进入下一轮预注册 shadow 测试）**：`reagent_management` 需绑定对象至少有一个被记录的 label 状态（label 非空，即 illegible/readable/absent）`F_reagent_label_nonempty` → normal30 **候选帧 22/28→14/28（−8；50.0% 有效帧仍候选）**，**候选槽 28→19（−9）**；A4 正例 **4/4 帧、7/7 槽、ref-hit 3/4 均不变**；GLM shadow 正例 **3/4→3/4 候选帧（ehs_044 原本就 0 候选）、3/3 槽、ref-hit 1/4 不变**；dev 正常 A4 4→2 帧、shadow 4→1 帧。")
    A(f"- **保守门 + 每帧至多 1 候选（C_cap1）**：normal30 **14 帧 / 14 槽**（槽 28→14）；正例 A4 4/4 帧（7→4 槽，ref-hit 3/4）、shadow 3/4 帧（3→3 槽，ref-hit 1/4）均不变。")
    A(f"- **更软的证据词门 `F_reagent_cue`**（证据含 标签/标贴/字迹/字样/文字）：normal30 **22→15 帧（−7）、28→20 槽（−8）**；正例双参考全部保留（候选帧与 ref-hit 不变）。")
    A(f"- **纯槽压缩 `C_cap1`**：normal30 候选帧 22 不变、**槽 28→22（−6）**；A4 正例槽 7→4、帧 4/4 与 ref-hit 3/4 不变；shadow 不受影响。")
    A(f"- **最强但不可直接部署的压力测试门** `F_reagent_label_observed+F_ppe_cue`：normal30 **22→10 帧（−12）、28→12 槽（−16）**；双正例参考候选帧/ref-hit 均不变；但它丢弃 `label=absent` 的 reagent 候选（未标注试剂瓶真阳未覆盖）与缺少明确“未戴/未穿”证据的 ppe 候选（正例集中 **0 个 ppe 正例**，召回未验证）；只能作为下一轮假设。")
    A("- **被否决**：`A_max_conf>=0.8/0.9`、`E_frame_any_conf>=0.8/0.9`（杀正例）；`F_reagent_illegible`（杀 shadow ehs_003 全部 readable 的唯一候选 → 2/4 帧、ref-hit 0）；`F_reagent_not_liq`（杀 shadow 全部 3 个候选正例 → 0/4）；`F_drop_spill`/`F_only_reagent`（杀 ehs_044 的 spill 参考命中）。")
    A("- 注：normal30 的 22 个候选帧 **全部**含 `reagent_management`；因此唯一能实质降低 normal30 候选帧的语义门必须作用于 reagent_management；对 ppe/spill 的操作在这个 normal30 上只减槽不丢帧。")
    A("- **gateway reason 信号**：现有 gateway 已把 9/22 normal30 reagent 槽标为 `candidate_basis_missing:reagent_label_risk_fact`（与 R1 抑制的 9 个 reagent 槽完全重合），但 gateway 只路由 human_review、不删候选；把该 reason 直接当硬门（`G_reagent_basis_missing`）可把 normal30 压到 14 帧，却会误杀 shadow ehs_003（readable）→ shadow ref-hit 0/4，不稳健；R1 保留 readable 作为 label 依据，避开这一误杀。`G_guard_needs_human`（丢 guard 人审候选）双参考 PASS 但 normal 只 22→20 帧/26 槽。")
    A("")

    A("## 1. 输入、回放与交叉核验")
    A("")
    A("| 档案 | 路径（相对项目） | bytes | sha256 |")
    A("| --- | --- | ---: | --- |")
    for k, v in inputs_meta.items():
        A(f"| {k} | `{v['path']}` | {v['bytes']} | `{v['sha256'][:16]}…` |")
    A("")
    A(f"- 交叉核验 normal30 replay：`all_count_crosschecks_match={normal_crosschecks['all_count_crosschecks_match']}`；28 行逐行对比 `before_slots/after_slots/gateway_decision/after_frame_decision` mismatch = **{normal_crosschecks['row_mismatch_count']}**；重算 before_slots={normal_crosschecks['before_slots_recomputed']}、after_slots={normal_crosschecks['after_slots_recomputed']}、候选帧={normal_crosschecks['candidate_frames_recomputed']}、after frame decisions={normal_crosschecks['after_frame_decisions_recomputed']}，与存档 summary 一致。")
    A(f"- 交叉核验 A4 dev report：候选 risk_type 集合逐帧相等 **{dev_a4_crosschecks['candidate_sets_equal']}/{dev_a4_crosschecks['samples_compared']}**；positive_hit_reference 重算 {dev_a4_crosschecks['recomputed_positive_hit_reference']} vs 存档 {dev_a4_crosschecks['stored_positive_hit_reference']}；normal_candidate_frames 重算 {dev_a4_crosschecks['recomputed_normal_candidate_frames']} vs 存档 {dev_a4_crosschecks['stored_normal_candidate_frames']}；`all_match={dev_a4_crosschecks['all_match']}`。")
    A(f"- 交叉核验 GLM shadow report：normal with_candidates 重算 {shadow_crosschecks['recomputed_normal_with_candidates']} vs 存档 {shadow_crosschecks['stored_normal_with_candidates']}；normal candidates total 重算 {shadow_crosschecks['recomputed_normal_candidates_total']} vs 存档 {shadow_crosschecks['stored_normal_candidates_total']}；positive hit_ref 重算 {shadow_crosschecks['recomputed_positive_hit_ref']} vs 存档 {shadow_crosschecks['stored_positive_hit_ref']}；`all_match={shadow_crosschecks['all_match']}`。")
    A("- 存档 `a4_normal30_gate_replay.md` 里值得注意的 `after_slots=28 / after frame candidate 22` 与本次重算一致：现有置信门只把 1 个低置信槽从 rule_reentry 升级到 human_review，不删候选。")
    A("")
    A("### 1.1 数据集与参考标签（正例参考非金标）")
    A("")
    A("| tag | 说明 | 总帧 | 候选帧 before | 候选槽 before | ref-hit 帧 before |")
    A("| --- | --- | ---: | ---: | ---: | ---: |")
    for tag in TAGS:
        ov = datasets_overview[tag]
        A(f"| {_short_tag(tag)} | {TAG_META[tag]['title']} | {ov['frames_total']} | {ov['candidate_frames_before']} | {ov['slots_before']} | {ov['reference_hit_frames_before']} |")
    A("")
    A("- **normal30**：用户最终判定 30 张全为正常（normal30_secondopinion_labels.csv，非盲 dev）；有效 28 帧（`commons_054/055` HTTP400 失败跳过）。候选帧率口径统一为 **/28 有效帧**（正文若写 /30 需另注：22/30=73.3% 执行帧）。")
    A("- **正例参考（4 帧，来源标签、非用户确认/非金标）**：" + "；".join(f"`{sid}`→{refs}" for sid, refs in [(r["sample_id"], r["reference"]) for r in dev_a4_report["samples"] if r["group"] == "positive"]) + "。")
    A("- **ref-hit** 定义：存活候选里至少有一个 `risk_type` ∈ 该帧来源参考 risk_type 集合。A4 prior before=3/4（ehs_028 只出 reagent，参考是 flammable_near_heat → 不算 hit）；GLM shadow before=1/4（仅 ehs_003 命中；ehs_044 参考 spill 但 shadow 无候选）。")
    A("- dev 正常 4 帧（commons_006/016/021/042）与 normal30 图像重叠但是**另一次模型运行**，仅辅助看方向，不是独立测试集。")
    A("")

    A("## 2. 候选特征分布（槽级）")
    A("")
    A("### 2.1 risk_type / 置信度 / label 状态")
    A("")
    A("| tag | 槽 | risk_type | max_conf 分布(槽) | max_conf min/med/max | ≥0.7 | ≥0.8 | ≥0.9 | labels（绑定对象） |")
    A("| --- | ---: | --- | --- | --- | ---: | ---: | ---: | --- |")
    for tag in TAGS:
        s = features_summary[tag]
        mc = s["max_confidence"]
        A(f"| {_short_tag(tag)} | {s['slots']} | {_fmt_counter(s['risk_type_slot_counts'])} | {_fmt_num_hist(mc['histogram'])} | {mc['min']}/{mc['median']}/{mc['max']} | {mc['slots_ge_0.7']} | {mc['slots_ge_0.8']} | {mc['slots_ge_0.9']} | {_fmt_counter(s['bound_label_counts'], 'blank')} |")
    A("")
    A("### 2.2 label 依据 / flags / 多候选帧")
    A("")
    A("| tag | 槽 | label 非空槽 | illegible 槽 | absent 槽 | readable 槽 | 证据 label cue 槽 | 严格 cue 槽 | liq 槽 | comb 槽 | 多候选帧数（帧→槽数） | after 决策槽 |")
    A("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |")
    for tag in TAGS:
        s = features_summary[tag]
        multi = _fmt_counter({k: v for k, v in s["multi_candidate_frame_counts"].items()}) if s["multi_candidate_frame_counts"] else "0"
        A(f"| {_short_tag(tag)} | {s['slots']} | {s['slots_any_label_nonempty']} | {s['slots_any_label_illegible']} | {s['slots_any_label_absent']} | {s['slots_any_label_readable']} | {s['slots_label_cue_in_evidence']} | {s['slots_strict_label_cue_in_evidence']} | {s['slots_any_liq_flag']} | {s['slots_any_comb_flag']} | {multi} | {_fmt_counter(s['after_decision_counts'])} |")
    A("")
    A("- normal30 候选槽：`reagent_management` 22 + `ppe_missing` 4 + `spill_or_obstruction` 2 = 28；绑定对象类别：container 38、glassware 34、equipment 4、person 4、paper_textile 2、furniture 1（槽级按绑定对象计；详见 JSON `feature_distributions`）。")
    A("- **关键对比**：normal30 reagent 槽 22 个中：**9 槽含 illegible**（005/011/035/044/045/046/049/051/067）；**5 槽含 absent**（006/031/042/064 仅 absent，046 同时含 illegible）；**9 槽全 blank**（016/021/037/047/061/066/068/069/071）；label 非空槽 13/22（illegible 9 + 仅 absent 4）。证据含 label cue 的槽 14/22（严格 cue 13/22，差在 068 的“字样”）。A4 prior 正例 reagent 3 槽全部含 illegible/readable 且证据含 cue；shadow 正例 3 槽全部 label 非空且 cue（其中 ehs_003 全 readable + liq）。**confidence 几乎不可分**：normal30 槽 max_conf=0.7 有 15 个、0.9 有 11 个、0.8 有 1 个、0.5 有 1 个；正例 A4 槽 0.5/0.7/0.9 都有。")
    A("- normal30 的 4 个 ppe 候选槽证据：006「中央女生穿白大褂持试管」、016「一人坐于后方桌前」、011「右侧边缘可见人员躯干与裙装」、035「蓝衣人员未戴手套护目镜」；只有 035 含明确“未戴…手套/护目镜”缺失词。**正例参考里 0 个 ppe 正例**，任何 ppe 门都无法在本 dev 上验证召回。")
    A("- **gateway decision reasons 特征（重要）**：normal30 28 槽中 **12 槽** 带任意 gateway `reasons`：`candidate_basis_missing:reagent_label_risk_fact` 9（016/021/037/047/061/066/068/069/071，**恰好等于 R1 抑制的 9 个 reagent 槽**）、`candidate_basis_missing:spill_or_obstruction_fact` 2（016/011 的 spill）、`guard_needs_human_review` 2（042/066，066 已在 9 槽内）、`guard_violations:confidence_offanchor` 2（042/066）；其余 16 槽 gateway reasons 为空（其中 011 reagent 0.5 的 after 新增 `candidate_supported_only_by_low_confidence` 1 槽）。正例 A4 7 槽中仅 2 个 spill 槽带 spill basis_missing（ehs_014/ehs_044），3 个低置信槽 after 新增 low-confidence reason；shadow 正例 3 槽中 ehs_003（全 readable）带 reagent basis_missing 1 槽。gateway 语义依据见 `src/fact_candidate_gateway.py::_semantic_basis_reasons`（reagent 的 risk_labels={absent, illegible, back_or_occluded}）；现有 gateway 只把 basis_missing 候选路由到 human_review、不抑制，硬过滤该 reason 的 gate 回放见 §4.3。")
    A("- normal30 的 `after` 决策槽：rule_reentry_required 15、human_review 13（before 16/12）；`after` 新增 reason 仅 011 reagent 的 `candidate_supported_only_by_low_confidence`（rule→human）。逐槽决策/original decision/gateway reason 见 JSON `candidate_roster`。")
    A("")
    A("### 2.3 normal30 候选帧逐帧 brief（22 帧；完整证据文本见 JSON `candidate_roster`）")
    A("")
    A("| sample | after frame decision | candidates（risk_type; max_conf; bound labels; label cue; liq） |")
    A("| --- | --- | --- |")
    for fr in frame_rows:
        if fr["tag"] != "normal30" or fr["after_candidate_count"] == 0:
            continue
        briefs = []
        for cf in feats_by_tag["normal30"]:
            if cf["sample_id"] == fr["sample_id"]:
                briefs.append(_slot_brief(cf))
        A(f"| `{fr['sample_id']}` | {fr['after_frame_decision']} | " + "；".join(briefs) + " |")
    A("")
    A("### 2.4 正例候选槽 brief（A4 prior / GLM shadow）")
    A("")
    A("| tag | sample | 参考 risk_type | after decision | candidate brief |")
    A("| --- | --- | --- | --- | --- |")
    for tag in ("pos_a4", "pos_sh"):
        for cf in feats_by_tag[tag]:
            A(f"| {_short_tag(tag)} | `{cf['sample_id']}` | {cf['reference_risk_types']} | {cf['decision']} | {_slot_brief(cf)} |")
    A("")

    A("## 3. 门控定义（原子）")
    A("")
    A("| 原子 | 含义 |")
    A("| --- | --- |")
    atoms_desc = [
        ("A_t", "slot 级：保留 `max_confidence >= t` 的候选（所有 risk_type）"),
        ("B_reagent_t", "slot 级：`reagent_management` 仅当 `max_confidence >= t` 才保留；其他 risk_type 不受影响"),
        ("C_cap1", "frame 级：每帧只保留 `max_confidence` 最高的 1 个候选（并列保留原 gateway 顺序靠前者）"),
        ("D_existing", "identity 基线：现有 guard/gateway + confidence/abstention（只升级低置信候选，不删候选）"),
        ("D_drop_low07", "slot 级：丢弃 `max_confidence < 0.7` 候选（把现有“升级”改成“丢弃”的对照）"),
        ("E_frame_t", "frame 级：若帧内没有任何候选 `max_confidence >= t`，丢弃整帧候选"),
        ("F_ppe_cue", "`ppe_missing` 仅当绑定对象证据同时含“未戴/没戴/未穿/缺少/未配备…”缺失词 AND “手套/护目镜/口罩/防护/白大褂…”物品词"),
        ("F_reagent_cue", "`reagent_management` 仅当绑定对象证据含 label 词（标签/标贴/字迹/字样/文字）"),
        ("F_reagent_cue_strict", "上者严格版（标签/标贴/字迹）"),
        ("F_reagent_label_nonempty", "`reagent_management` 仅当 ≥1 绑定对象 `label != ''`（illegible/readable/absent 任一被记录）；**R1 推荐**"),
        ("F_reagent_label_observed", "`reagent_management` 仅当 ≥1 绑定对象 `label ∈ {illegible, readable}`（丢弃 absent 与 blank）"),
        ("F_reagent_illegible", "`reagent_management` 仅当 ≥1 绑定对象 `label == illegible`"),
        ("F_reagent_illegible_or_absent", "`reagent_management` 仅当 ≥1 绑定对象 `label ∈ {illegible, absent}`"),
        ("F_reagent_container_label_nonempty / _observed", "同 label_nonempty / label_observed，但限定绑定对象 category ∈ {container, glassware}"),
        ("F_reagent_cat_container", "`reagent_management` 仅当 ≥1 绑定对象 category ∈ {container, glassware}"),
        ("F_reagent_not_liq", "`reagent_management` 若任一绑定对象带 liq flag 则丢"),
        ("F_drop_ppe / F_drop_spill / F_only_reagent", "按 risk_type 整体丢弃：只丢 ppe / 只丢 spill / 只保留 reagent"),
        ("G_reagent_basis_missing", "`reagent_management` 若 gateway reasons 含 `candidate_basis_missing:reagent_label_risk_fact` 则丢（现有 gateway 语义依据：绑定对象无 label ∈ {absent, illegible, back_or_occluded}）"),
        ("G_any_basis_missing", "任一候选若 gateway reasons 含任意 `candidate_basis_missing:*` 则丢（reagent + spill 等）"),
        ("G_guard_needs_human", "任一候选若 gateway reasons 含 `guard_needs_human_review` 则丢"),
        ("G_reagent_basis_or_guard_human", "G_reagent_basis_missing ∪ G_guard_needs_human"),
    ]
    for a, d in atoms_desc:
        A(f"| `{a}` | {d} |")
    A("")
    A(f"- 组合：`atom+C_cap1` = 先按 atom 过滤再每帧留最高分 1 个；`atom+F_ppe_cue` = 同时应用两个 slot 门。全部 {len(gate_results)} 个 gate 的原子展开见 JSON `gates[].steps`。")
    A("")

    A("## 4. 离线回放结果（核心表）")
    A("")
    A("**表注**：before 基准 — normal30：候选帧 **22/28**、槽 **28**；Pos-A4：候选帧 **4/4**、槽 **7/7**、ref-hit **3/4**；Pos-shadow：候选帧 **3/4**（ehs_044 无候选）、槽 **3**、ref-hit **1/4**。`pos guard`=PASS 定义：Pos-A4 候选帧与 ref-hit 均不低于 before，且 Pos-shadow 候选帧与 ref-hit 均不低于 before。**PASS 只表示“在这 4+4 张 dev 正例上没有掉候选/掉参考命中”，不等于召回或验收。**")
    A("")

    def gate_row_md(g: Mapping[str, Any]) -> str:
        n = g["normal30"]; pa = g["pos_a4"]; ps = g["pos_sh"]
        return (f"| `{g['name']}` | {n['candidate_frames_after']}/28 ({n['candidate_frames_after'] - n['candidate_frames_before']:+d}) | "
                f"{n['slots_after']}/28 ({n['slots_after'] - n['slots_before']:+d}) | "
                f"{pa['candidate_frames_after']}/4 | {pa['slots_after']}/7 | {pa['refhit_frames_after']}/4 | "
                f"{ps['candidate_frames_after']}/4 | {ps['slots_after']}/3 | {ps['refhit_frames_after']}/4 | {_pos_guard_text(g)} |")

    def gate_header_md() -> None:
        A("| gate | normal30 候选帧 after (Δ) | normal30 槽 after (Δ) | Pos-A4 帧 /4 | Pos-A4 槽 /7 | Pos-A4 ref-hit /4 | Pos-sh 帧 /4 | Pos-sh 槽 /3 | Pos-sh ref-hit /4 | pos guard |")
        A("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |")

    A("### 4.1 A–E 置信/帧/槽/风险类型门（Lead 指定家族）")
    A("")
    gate_header_md()
    family_order_A = [
        "A_max_conf>=0.5", "A_max_conf>=0.6", "A_max_conf>=0.7", "A_max_conf>=0.8", "A_max_conf>=0.9",
        "B_reagent_max_conf>=0.5", "B_reagent_max_conf>=0.6", "B_reagent_max_conf>=0.7", "B_reagent_max_conf>=0.8", "B_reagent_max_conf>=0.9",
        "E_frame_any_conf>=0.5", "E_frame_any_conf>=0.6", "E_frame_any_conf>=0.7", "E_frame_any_conf>=0.8", "E_frame_any_conf>=0.9",
        "C_cap1", "D_existing", "D_drop_low07", "F_drop_ppe", "F_drop_spill", "F_only_reagent",
    ]
    for nm in family_order_A:
        A(gate_row_md(gate_by_name[nm]))
    A("")
    A("- **A 阈值**：`0.5/0.6/0.7` normal30 候选帧 22→22（0 减帧），仅 0.6/0.7 减 1 槽（011 reagent 0.5 被丢，但 011 仍由 ppe 0.7、spill 0.9 保住帧）；0.8 → 12 帧/12 槽但 Pos-A4 4→1、ref-hit 3→1，Pos-shadow 3→1。0.9 → normal 11 帧但同样杀正例。**不可用**。")
    A("- **B reagent 专用阈值**：0.5 无效；0.6/0.7 仅 normal 槽 28→27、帧 22 不变且 Pos-A4 掉 ehs_028 帧（4→3）、槽 7→5（仅 reagent 槽被丢，spill 0.5 保留）；0.8 → normal 22→13 帧，Pos-A4 仍 3/4 & ref-hit 3/4（因 ehs_028 的 reagent 0.5 本就不是参考命中），**但 Pos-shadow 只剩 1/4 帧**（ehs_028 0.7 & ehs_014 0.7 被丢；ehs_044 本来无候选）→ 模型敏感、不可靠；0.9 → normal 12 帧，shadow 1/4。")
    A("- **E 帧级高置信要求**：0.5–0.7 normal 无变化（22 帧全有 ≥0.7 候选）；0.8/0.9 normal 12/11 帧但 Pos-A4 4→1、Pos-shadow 3→1。**不可用**。")
    A("- **C_cap1**：normal 槽 28→22（−6）、帧 22 不变；Pos-A4 槽 7→4、帧 4/4、ref-hit 3/4 不变；shadow 3/4 帧/3 槽/ref-hit 1 不变；dev 正常 A4 4 帧 6→4 槽、shadow 不变。**只省槽不降帧，可安全叠加**（在这一小样本上）。")
    A("- **D_existing / D_drop_low07**：现有 gate 不删候选（slot 28/28）；把 <0.7 直接丢弃只减 1 个 normal 槽（011 reagent）且丢 ehs_028 唯一正例帧（4→3），与 A_0.7 等价。")
    A("- **按 risk_type 整体丢**：`drop_ppe` normal 槽 −4 但帧 0 降（4 个 ppe 帧都有 reagent/其他候选）；`drop_spill` 帧 0 降但杀 ehs_044 唯一候选（Pos-A4 4→3、ref-hit 3→2）；`only_reagent` normal 槽 −6 帧 0 降但 Pos-A4 4→3、ref-hit 3→1（ehs_014 的 food_or_drink 参考命中也被丢）。因此都不能单独用。")
    A("")

    A("### 4.2 语义/label-basis 门 F_* 与组合")
    A("")
    gate_header_md()
    singles = [
        "F_ppe_cue", "F_reagent_cue", "F_reagent_cue_strict", "F_reagent_label_nonempty",
        "F_reagent_label_observed", "F_reagent_illegible", "F_reagent_illegible_or_absent",
        "F_reagent_container_label_nonempty", "F_reagent_container_observed",
        "F_reagent_cat_container", "F_reagent_not_liq",
    ]
    for nm in singles:
        A(gate_row_md(gate_by_name[nm]))
    combos = [g["name"] for g in gate_results if "+" in g["name"]]
    for nm in combos:
        A(gate_row_md(gate_by_name[nm]))
    A("")
    A("- **label-basis 三档**（只作用 `reagent_management`，其他 risk_type 原样保留）：`F_reagent_cue`（15 帧/20 槽）→ `F_reagent_cue_strict` 与 `F_reagent_label_nonempty`（均 14 帧/19 槽）→ `F_reagent_label_observed`（11 帧/15 槽）→ `F_reagent_illegible`（11 帧/15 槽，但 shadow 掉 ehs_003，双参考不通过）。")
    A("- `F_reagent_label_nonempty` 丢弃的 8 个 normal30 帧：`commons_021/037/047/061/066/068/069/071`（全部绑定对象 label=blank；另 016 的 reagent 槽被丢但帧由 ppe/spill 保住）；存活 14 帧：`commons_006/016/005/011/031/035/042/044/045/046/049/051/064/067`。")
    A("- `F_reagent_cue` 额外保留 `commons_068`（证据“印300ml字样”含“字样”），故 15 帧。`F_reagent_label_observed` 在非空基础上又砍掉 absent-only 的 006/031/042/064（006 由 ppe 保住，其余 3 帧整帧丢失），normal 22→11。")
    A("- `F_reagent_illegible`：normal 帧 11/28；Pos-A4 仍 4/4 ref3（ehs_003/028/014 都含 illegible），但 **shadow ehs_003 全 readable → 唯一候选被丢 → shadow 2/4 帧、ref-hit 0/4** → 双参考不通过。")
    A("- `F_reagent_not_liq`：normal 22→11，但 **shadow 3 个候选正例全部带 liq flag → 0/4**；A4 prior 正例恰好无 liq flag → 特征本身受模型/prompt 影响大 → 不可用。")
    A("- `F_ppe_cue`：normal 槽 28→25（只留 035；006 的“穿白大褂”无缺失词、016/011 无缺失词被丢），帧 22 不变；正例不受影响（无 ppe 正例）；因 0 ppe 正例，召回未验证。")
    A("- `F_reagent_cat_container`：normal 只丢 016 reagent（furniture 绑定），帧不变（016 仍有 ppe/spill）；几乎无收益。")
    A("- 组合看：`F_reagent_label_observed+F_ppe_cue`（10 帧/12 槽）与 +`C_cap1`（10 帧/10 槽）是“双参考不杀正例”下 normal30 降幅最大的；但它砍 absent 与 ppe 缺证据槽，正例覆盖盲区大，只能 stress test。")
    A("")

    A("### 4.3 gateway reason 门回放（现有语义依据信号）")
    A("")
    gate_header_md()
    for nm in ("G_reagent_basis_missing", "G_any_basis_missing", "G_guard_needs_human", "G_reagent_basis_or_guard_human"):
        A(gate_row_md(gate_by_name[nm]))
    A("")
    A("- **现有 gateway 已经标出 9/22 normal30 reagent 槽** `candidate_basis_missing:reagent_label_risk_fact`（源：`_semantic_basis_reasons` 要求绑定对象 label ∈ {absent, illegible, back_or_occluded}）。这 9 槽与 R1 `F_reagent_label_nonempty` 抑制的 9 个 reagent 槽**完全一致**（016/021/037/047/061/066/068/069/071）。但 gateway 只把它路由到 human_review、**仍保留候选**（normal30 22 帧/28 槽不变，只是 rule→human），所以此前置信/abstention 回放看不到候选帧减少。")
    A("- 若把该 reason 直接当硬门 `G_reagent_basis_missing`：normal30 22→14 帧、28→19 槽，Pos-A4 4/4 帧、7/7 槽、ref-hit 3/4 不变；**但 Pos-shadow 的 ehs_003 reagent 全 readable，也被标 basis_missing → shadow 只剩 2/4 候选帧、ref-hit 0/4** → 双参考不通过、跨模型不稳健。本数据上它与 `F_reagent_illegible_or_absent` 结果一致（gateway 认 absent/illegible/back_or_occluded，后者只认 absent/illegible；本批无 back_or_occluded 绑定）。")
    A("- `G_any_basis_missing`：normal 14 帧/17 槽，但 Pos-A4 的 ehs_044 spill 候选带 spill basis_missing → 丢唯一候选与 spill 参考命中（4→3 帧、ref-hit 3→2；Pos-shadow 也 2/4 帧、ref-hit 0）→ 否决。")
    A("- `G_guard_needs_human`：normal **22→20 帧、28→26 槽**（只丢 042、066 两个 single-candidate 帧），Pos-A4 4/4 帧、7/7 槽、ref-hit 3/4 与 Pos-shadow 3/4 帧、3/3 槽、ref-hit 1/4 均不变（PASS）；降幅小，可作为“带轻微格式违规/guard 人审候选先人审或降优先级”的辅助门。`G_reagent_basis_or_guard_human`：normal 13 帧/18 槽，但 Pos-shadow 2/4、ref-hit 0 → 不通过。")
    A("- **教训**：现有 gateway reason 是强信号，但不能简单硬过滤；R1 的 `label != ''` 条件（多保留 readable 作为依据）恰好避开 shadow ehs_003 的误杀，同时仍压掉 normal30 的 9 个 basis_missing reagent 槽。")
    A("")

    A("### 4.4 PASS 门中的 Pareto 短名单（按 normal30 候选帧升序；均双参考正例不掉）")
    A("")
    A("| gate | normal30 帧 after/28 | normal30 槽 after/28 | Pos-A4 帧/槽/refhit | Pos-shadow 帧/槽/refhit | dev-norm A4 帧/槽 | dev-norm shadow 帧/槽 |")
    A("| --- | ---: | ---: | --- | --- | ---: | ---: |")
    for g in passing_shortlist[:16]:
        n = g["normal30"]; pa = g["pos_a4"]; ps = g["pos_sh"]
        A(f"| `{g['name']}` | {n['candidate_frames_after']} | {n['slots_after']} | {pa['candidate_frames_after']}/4 / {pa['slots_after']}/7 / {pa['refhit_frames_after']}/4 | {ps['candidate_frames_after']}/4 / {ps['slots_after']}/3 / {ps['refhit_frames_after']}/4 | {g['norm_a4']['candidate_frames_after']}/4 / {g['norm_a4']['slots_after']}/6 | {g['norm_sh']['candidate_frames_after']}/4 / {g['norm_sh']['slots_after']}/4 |")
    A("")
    A(f"- 共 {len(passing_shortlist)} 个非恒等门通过双参考正例 guard（含各类变为恒等的重复阈值）；上表前 16 个按 normal30 候选帧/槽排序。完整 {len(gate_results)} 门结果见 JSON `gates`。")
    A("")

    A("## 5. 推荐（仅作为下一轮预注册 shadow 假设；不部署、不改默认）")
    A("")
    A("### 5.1 主推荐 R1：`F_reagent_label_nonempty`（+ 可选 `C_cap1`）")
    A("")
    A("- 规则：`reagent_management` 候选必须至少绑定一个 guard `label != ''` 的对象（illegible/readable/absent 任一被记录）。不作用 ppe/spill。")
    A(f"- normal30：候选帧 **22/28→14/28（−8；50.0% 有效帧仍有候选；按执行 30 帧=14/30=46.7%）**，候选槽 **28→19（−9）**；抑制槽：reagent 9 个（016/021/037/047/061/066/068/069/071）；丢弃整帧 8 个（021/037/047/061/066/068/069/071）。")
    A("- 正例：Pos-A4 **候选帧 4/4→4/4、槽 7→7、ref-hit 3/4→3/4**；Pos-shadow **候选帧 3/4→3/4（before 也是 3/4）、槽 3→3、ref-hit 1/4→1/4**。dev 正常 A4 4→2 帧（006 靠 ppe、016 靠 spill 保住；021/042 被丢）；dev 正常 shadow 4→1 帧（仅 006 有 absent/illegible 标签存活）。")
    A(f"- 配 `C_cap1`：normal30 **14 帧 / 14 槽**；Pos-A4 4/4 帧（7→4 槽，ref-hit 3/4）、Pos-shadow 3/4 帧（3→3 槽，ref-hit 1/4）均不变；dev-norm A4 2 帧/2 槽、shadow 1 帧/1 槽。")
    A("- 为什么选它：它是**结构化字段**规则，不依赖中文关键词表；双参考正例没有掉任何候选帧/参考命中；在“不丢 absent、不丢 ppe”的保守门里降帧最多。")
    A("- 风险：如果模型输出了容器但没填 `label` 字段（即使证据里提到标签），会被误抑制；对真正“无标签试剂瓶”正例（label=absent）目前没有已确认正例可验证。")
    A("")
    A("### 5.2 软替代：`F_reagent_cue`（证据词门）")
    A("")
    A(f"- normal30 **22→15 帧（−7）、28→20 槽（−8）**；Pos-A4 4/4 帧、7/7 槽、ref-hit 3/4 不变；Pos-shadow 3/4 帧、3/3 槽、ref-hit 1/4 不变。")
    A("- 相比 R1 多保留 `commons_068`（“印300ml字样”含“字样”）；若担心结构化 label 字段漏填，可把宽 cue 词表作为更保守的替代，但关键词表对措辞更敏感。")
    A("")
    A("### 5.3 纯槽压缩：`C_cap1`（可叠加）")
    A("")
    A("- normal30 候选帧 **22 不变**、槽 **28→22（−6；每候选帧 1 槽）**；Pos-A4 帧 4/4、槽 7→4、ref-hit 3/4 不变；Pos-shadow 3/4 帧、3→3 槽、ref-hit 1/4 不变。")
    A("- 不解决“正常图有候选”，但降低每帧候选/复核槽数；在 R1 上叠加得到 14 帧/14 槽。")
    A("")
    A("### 5.4 压力测试（不推荐部署）：`F_reagent_label_observed+F_ppe_cue`")
    A("")
    A("- normal30 **22→10 帧（−12；10/28=35.7%）、28→12 槽（−16）**；+cap1 → 10 帧/10 槽。Pos-A4 4/4 帧、7→7 槽、ref-hit 3/4 不变；Pos-shadow 3/4 帧、3/3 槽、ref-hit 1/4 不变；dev-norm A4 4→1 帧、shadow 4→1 帧。")
    A("- 代价：丢弃 absent 标 label 的 reagent 槽（006/031/042/064）与 ppe 无缺失证据槽（006/016/011）；当前正例参考 0 个 ppe 正例、0 个 absent-label 确认正例 → **召回盲区大**，只能作为下一轮有足够 ppe/无标签正例后的候选假设。")
    A("")
    A("### 5.5 明确否决的 gate（表见 §4）")
    A("")
    for item in recommendations["rejected_examples"]:
        A(f"- `{item['gate']}`：{item['why']}")
    A("")

    A("## 6. 下一步预注册测试设计（建议，本次未执行）")
    A("")
    for i, s in enumerate(next_test["preregister_before_any_new_data"], 1):
        A(f"{i}. {s}")
    A("")
    A("**次级分析**：")
    for s in next_test["secondary_analyses"]:
        A(f"- {s}")
    A("")

    A("## 7. 限制与边界（必须读）")
    A("")
    for i, s in enumerate(out_json["caveats"], 1):
        A(f"{i}. {s}")
    A("")
    A("---")
    A(f"- 脚本：`scripts/a4_normal_candidate_policy_r743.py`（零 API；`python -X utf8 scripts/a4_normal_candidate_policy_r743.py` 可复现 JSON/MD；仅写本报告与 JSON）。")
    A(f"- JSON 字段：`datasets`, `crosschecks`, `feature_distributions`, `candidate_roster`（全部 {len(feats)} 个候选槽含证据文本）, `frame_roster`（{len(frame_rows)} 帧）, `gates`（{len(gate_results)} 个门逐数据集 before/after/lost/suppressed）, `recommendations`, `next_preregistered_test`, `caveats`。")
    A("")

    OUT_MD.write_text("\n".join(md), encoding="utf-8")

    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass
    print(f"wrote {OUT_JSON.relative_to(ROOT)} ({OUT_JSON.stat().st_size} bytes)")
    print(f"wrote {OUT_MD.relative_to(ROOT)} ({OUT_MD.stat().st_size} bytes)")
    print("normal30 crosscheck:", normal_crosschecks["all_count_crosschecks_match"],
          "| dev_a4 crosscheck:", dev_a4_crosschecks["all_match"],
          "| shadow crosscheck:", shadow_crosschecks["all_match"])
    print("normal30 before:", normal_sum_before, "slots,", normal_cand_frames, "frames")
    for nm in ("F_reagent_label_nonempty", "F_reagent_label_nonempty+C_cap1", "F_reagent_cue", "C_cap1", "F_reagent_label_observed+F_ppe_cue"):
        g = gate_by_name[nm]
        print(f"{nm}: N30 {g['normal30']['candidate_frames_after']}/{g['normal30']['frames_total']} frames, "
              f"{g['normal30']['slots_after']}/28 slots | posA4 {g['pos_a4']['candidate_frames_after']}/4 fr, {g['pos_a4']['slots_after']}/7 sl, ref {g['pos_a4']['refhit_frames_after']}/4 | "
              f"posSh {g['pos_sh']['candidate_frames_after']}/4 fr, {g['pos_sh']['slots_after']}/3 sl, ref {g['pos_sh']['refhit_frames_after']}/4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
