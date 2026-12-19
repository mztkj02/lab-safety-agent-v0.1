#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""task-91 (r745): preregistered evaluator for A4 R1 candidate gate.

Protocol: reports/fusion/a4_r1_preregistration_r745.md
Gate (frozen from scripts/a4_normal_candidate_policy_r743.py):
    R1  = F_reagent_label_nonempty: keep a reagent_management candidate iff at
          least one bound object has a recorded non-empty label state
          (illegible / readable / absent); other risk types untouched.
    R1+C_cap1 = R1 then at most one candidate per frame (highest
          max_confidence; ties keep the earlier order), i.e. C_cap1.
    Baseline D_existing = facts_v2_guard -> fact_candidate_gateway ->
          abstention_confidence_gate (min_candidate_confidence=0.7), exactly
          the pipeline replayed by a4_normal_candidate_policy_r743.py.

Inputs (zero API, read-only):
  --normal-jsonl PATH      normal frames
  --positive-jsonl PATH    positive frames (with reference label risk types)
  --positive-refs PATH     optional JSON mapping/archive supplying refs
  --normal-tag TAG         policy-JSON tag for normal (default normal30)
  --positive-tag TAG       policy-JSON tag for positive (default pos_a4)

PATH may be JSONL (one JSON object per line) or a JSON archive:
  * dict sample_id -> record, or list of records, or {"records"|"samples"|"frames":[...]}
  * an r743 policy JSON (candidate_roster + frame_roster): adapted using tags.

Per-frame record (either form; raw takes precedence when non-empty):
  raw form:
    {"sample_id": "x", "raw": "<model response text>", "http_status": 200,
     "finish_reason": "stop", "reference_risk_types": ["..."],
     "coverage_tags": ["ppe"]}
  candidate feature form (after baseline guard/gateway/abstention):
    {"sample_id": "x", "http_status": 200,
     "reference_risk_types": ["..."], "coverage_tags": ["..."],
     "candidates": [
        {"risk_type": "reagent_management", "max_confidence": 0.7,
         "bound_labels": ["", "illegible"]},
        {"risk_type": "ppe_missing", "max_confidence": 0.9,
         "bound_labels": [""]}
     ]}
  Raw entries without "http_status" default to 200; without "finish_reason"
  default to "stop" (same defaults as r743 replay).  Positive reference risk
  types come from the row field reference_risk_types / reference, else from
  --positive-refs (mapping sid -> list, or a probe report with samples or
  positive_references).  Positive rows require coverage_tags for the
  preregistered coverage gate; the required strata are ppe,
  absent_label_reagent and spill, >=3 frames each.

Output: JSON on stdout (or --output PATH).  This script writes nothing unless
--output is given; it never edits data/default/blind.  The verdict is one of
PASS / FAIL / NOT_VALIDATED.  --dry-run forces NOT_VALIDATED (a post-hoc
replay is never validation), and sample/coverage/quality gates also force
NOT_VALIDATED automatically.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "src", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from a4_normal_candidate_policy_r743 import (  # noqa: E402
    CONF_THRESHOLD,
    LABEL_NONEMPTY,
    REAGENT,
    RISK_TYPES,
    run_pipeline,
)

RISK_TYPES = [str(x) for x in RISK_TYPES]
ALLOWED_LABELS = ("",) + tuple(str(x) for x in LABEL_NONEMPTY)
ARMS = ["baseline", "r1", "r1_cap1"]
ARM_LABEL = {
    "baseline": "D_existing (guard->gateway->confidence>=0.7)",
    "r1": "R1 F_reagent_label_nonempty",
    "r1_cap1": "R1 + C_cap1",
}
SCHEMA = "a4-r1-prereg-eval-v1"
SEED = 20261219
BOOT_DEFAULT = 5000
ALPHA = 0.05
NORMAL_MIN = 60
POSITIVE_MIN = 20
REQUIRED_COVERAGE = {"ppe": 3, "absent_label_reagent": 3, "spill": 3}

# Pre-registered thresholds (frozen; see protocol section 5).
THRESH = {
    "normal_frame_relative_reduction_min": 0.30,
    "normal_slot_relative_reduction_min_h1": 0.20,
    "normal_slot_relative_reduction_min_h2": 0.40,
    "positive_refhit_frame_drop_max_pp": 5.0,
    "positive_refhit_slot_drop_max_pp": 5.0,
    "positive_anycandidate_frame_drop_max_pp": 5.0,
    "positive_miskill_rate_increase_max_pp": 5.0,
    "unavailable_rate_max": 0.10,
    "baseline_normal_candidate_frame_rate_min": 0.30,
    "baseline_positive_refhit_rate_min": 0.50,
    "alpha_one_sided": ALPHA,
}


# --------------------------------------------------------------------------- #
# Small utilities
# --------------------------------------------------------------------------- #
def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _r(x: Any, nd: int = 6) -> Any:
    if isinstance(x, bool) or x is None:
        return x
    if isinstance(x, (int, float)):
        if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
            return None
        return round(float(x), nd)
    return x


def _isnum(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


def _json_dump(obj: Any, indent: int = 2) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=indent, allow_nan=False)


def _wilson(k: int, n: int, z: float = 1.959963984540054) -> Optional[List[float]]:
    if n <= 0:
        return None
    p = k / n
    den = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, center - half), min(1.0, center + half)]


def _betacf(a: float, b: float, x: float) -> float:
    maxit, eps, fpmin = 300, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, maxit + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                   + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def _beta_ppf(p: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(120):
        mid = (lo + hi) / 2.0
        if _betainc(a, b, mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def _clopper_pearson(k: int, n: int, alpha: float = 0.05) -> Optional[List[float]]:
    if n <= 0:
        return None
    lo = 0.0 if k <= 0 else _beta_ppf(alpha / 2.0, float(k), float(n - k + 1))
    hi = 1.0 if k >= n else _beta_ppf(1.0 - alpha / 2.0, float(k + 1), float(n - k))
    return [max(0.0, lo), min(1.0, hi)]


def _rate_block(k: int, n: int) -> Dict[str, Any]:
    """Proportion with Wilson and exact Clopper-Pearson 95% intervals."""
    if n <= 0:
        return {"count": k, "n": n, "rate": None, "wilson95": None,
                "clopper_pearson95": None}
    return {
        "count": k, "n": n, "rate": _r(k / n),
        "wilson95": [_r(x) for x in _wilson(k, n)],
        "clopper_pearson95": [_r(x) for x in _clopper_pearson(k, n)],
    }


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        raise ValueError("empty")
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_vals[lo])
    w = pos - lo
    return float(sorted_vals[lo] * (1 - w) + sorted_vals[hi] * w)


def _ci_from_values(vals: Sequence[float], n_total: int) -> Dict[str, Any]:
    clean = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    if not clean:
        return {"ci95": None, "valid_resamples": 0, "requested_resamples": n_total}
    clean.sort()
    return {
        "ci95": [_r(_percentile(clean, 0.025), 6), _r(_percentile(clean, 0.975), 6)],
        "valid_resamples": len(clean),
        "requested_resamples": n_total,
    }


# --------------------------------------------------------------------------- #
# Exact paired tests
# --------------------------------------------------------------------------- #
def _mcnemar_exact(base: Sequence[int], arm: Sequence[int]) -> Dict[str, Any]:
    """Exact McNemar from paired binary vectors (1 = event present).

    n10 = base=1, arm=0; n01 = base=0, arm=1.  Under H0, n10 ~ Bin(n10+n01, .5).
    p_one_sided_greater = P(X >= n10): evidence that arm reduces the event
    (benefit for normal candidate frames; harm for positive ref-hit frames).
    """
    if len(base) != len(arm):
        raise ValueError("paired vectors length mismatch")
    n11 = sum(1 for b, a in zip(base, arm) if b and a)
    n10 = sum(1 for b, a in zip(base, arm) if b and not a)
    n01 = sum(1 for b, a in zip(base, arm) if (not b) and a)
    n00 = len(base) - n11 - n10 - n01
    nd = n10 + n01
    if nd == 0:
        p_greater = p_less = p_two = 1.0
    else:
        denom = 2 ** nd
        p_greater = sum(math.comb(nd, k) for k in range(n10, nd + 1)) / denom
        p_less = sum(math.comb(nd, k) for k in range(0, n10 + 1)) / denom
        thresh = abs(n10 - nd / 2.0)
        p_two = sum(math.comb(nd, k) for k in range(nd + 1)
                    if abs(k - nd / 2.0) >= thresh - 1e-12) / denom
    return {
        "n11": n11, "n10_base1_arm0": n10, "n01_base0_arm1": n01, "n00": n00,
        "discordant": nd,
        "p_one_sided_greater": _r(min(1.0, p_greater), 8),
        "p_one_sided_less": _r(min(1.0, p_less), 8),
        "p_two_sided_exact": _r(min(1.0, p_two), 8),
    }


# --------------------------------------------------------------------------- #
# Input loading and normalization
# --------------------------------------------------------------------------- #
def _read_json_or_jsonl(path: Path) -> Tuple[str, Any]:
    text = path.read_text(encoding="utf-8-sig")
    try:
        return "json", json.loads(text)
    except json.JSONDecodeError as exc:
        rows: List[Any] = []
        for lineno, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            if not s:
                continue
            try:
                rows.append(json.loads(s))
            except json.JSONDecodeError as exc2:
                raise ValueError(f"{path}:{lineno}: not valid JSON or JSONL: {exc2}") from exc2
        if not rows:
            raise ValueError(f"{path}: empty input: {exc}") from exc
        return "jsonl", rows


def _is_policy_root(root: Any) -> bool:
    return isinstance(root, dict) and isinstance(root.get("candidate_roster"), list) \
        and isinstance(root.get("frame_roster"), list)


def _filter_refs(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        return []
    return [str(x) for x in value if str(x) in RISK_TYPES]


def _load_refs_map(path: Path) -> Tuple[Dict[str, List[str]], str]:
    root = json.loads(path.read_text(encoding="utf-8-sig"))
    out: Dict[str, List[str]] = {}
    if isinstance(root, dict) and isinstance(root.get("samples"), list):
        for s in root["samples"]:
            if not isinstance(s, dict) or str(s.get("group") or "") != "positive":
                continue
            sid = str(s.get("sample_id") or "")
            refs = _filter_refs(s.get("reference_risk_types") or s.get("reference")
                                or s.get("source_reference"))
            if sid and refs:
                out[sid] = refs
        return out, "probe_report.samples[group=positive]"
    if isinstance(root, dict) and isinstance(root.get("positive_references"), dict):
        for sid, val in root["positive_references"].items():
            if isinstance(val, dict):
                refs = _filter_refs(val.get("reference_risk_types") or val.get("reference")
                                    or val.get("source_reference"))
            else:
                refs = _filter_refs(val)
            if refs:
                out[str(sid)] = refs
        return out, "policy_positive_references"
    if isinstance(root, dict):
        for sid, val in root.items():
            if isinstance(val, dict):
                refs = _filter_refs(val.get("reference_risk_types") or val.get("reference")
                                    or val.get("source_reference"))
            elif isinstance(val, (list, tuple, str)):
                refs = _filter_refs(val)
            else:
                refs = []
            if refs:
                out[str(sid)] = refs
        if out:
            return out, "mapping"
    raise ValueError(f"--positive-refs {path}: could not extract positive references")


def _records_from_policy(root: Mapping[str, Any], tag: str) -> List[Dict[str, Any]]:
    frames = [f for f in root["frame_roster"] if isinstance(f, Mapping) and str(f.get("tag")) == tag]
    cands = [c for c in root["candidate_roster"] if isinstance(c, Mapping) and str(c.get("tag")) == tag]
    by_sid: Dict[str, List[Mapping[str, Any]]] = {}
    for c in cands:
        by_sid.setdefault(str(c.get("sample_id")), []).append(c)
    rows: List[Dict[str, Any]] = []
    for f in frames:
        sid = str(f.get("sample_id") or "")
        rows.append({
            "sample_id": sid,
            "reference_risk_types": list(f.get("reference_risk_types") or []),
            "coverage_tags": f.get("coverage_tags"),
            "http_status": 200,
            "guard_status": "ok",
            "candidates": [
                {"risk_type": c.get("risk_type"),
                 "max_confidence": c.get("max_confidence"),
                 "bound_labels": list(c.get("bound_labels") or [])}
                for c in by_sid.get(sid, [])
            ],
        })
    return rows


def _rows_from_root(root: Any) -> Tuple[List[Dict[str, Any]], str]:
    if isinstance(root, list):
        rows = root
        shape = "json_list"
    elif isinstance(root, dict):
        picked = None
        for key in ("records", "samples", "frames", "data"):
            if isinstance(root.get(key), list):
                picked = root[key]
                shape = f"json.{key}"
                break
        if picked is not None:
            rows = picked
        else:
            rows = []
            for sid, entry in root.items():
                if isinstance(entry, dict):
                    r = dict(entry)
                    r.setdefault("sample_id", sid)
                    rows.append(r)
            shape = "json_mapping_sample_id_to_record"
    else:
        raise ValueError("input root must be a JSON object/array or JSONL")
    out: List[Dict[str, Any]] = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise ValueError(f"row {i}: expected object, got {type(r).__name__}")
        r = dict(r)
        if not r.get("sample_id"):
            r["sample_id"] = f"__row_{i}__"
        out.append(r)
    return out, shape


def _coverage_tags(row: Mapping[str, Any]) -> Optional[List[str]]:
    if "coverage_tags" in row:
        v = row.get("coverage_tags")
    elif "coverage" in row:
        v = row.get("coverage")
    else:
        return None
    if v is None:
        return None
    if isinstance(v, str):
        return [v]
    if isinstance(v, (list, tuple)):
        return [str(x) for x in v]
    return None


def _raw_candidates_from_after(guard: Mapping[str, Any], after: Mapping[str, Any]) -> List[Dict[str, Any]]:
    inv: Dict[str, Mapping[str, Any]] = {}
    for o in guard.get("inventory") or []:
        if isinstance(o, Mapping) and o.get("id") is not None:
            inv[str(o.get("id"))] = o
    out: List[Dict[str, Any]] = []
    for c in after.get("candidates") or []:
        if not isinstance(c, Mapping):
            continue
        objs = [inv.get(str(x), {}) for x in (c.get("bound_object_ids") or [])]
        labs = [str(o.get("label") or "") for o in objs]
        conf = c.get("max_confidence")
        if not _isnum(conf):
            raise ValueError(f"raw candidate without numeric max_confidence: {c.get('risk_type')}")
        out.append({
            "risk_type": str(c.get("risk_type") or ""),
            "max_confidence": float(conf),
            "bound_labels": labs,
        })
    return out


def _normalize_candidates(row: Mapping[str, Any], sid: str) -> List[Dict[str, Any]]:
    raw_cands = row.get("candidates")
    if raw_cands is None:
        raw_cands = row.get("candidate_features")
    if raw_cands is None:
        raw_cands = row.get("after_candidates")
    if not isinstance(raw_cands, list):
        raise ValueError(f"{sid}: candidate-level row requires 'candidates' list")
    out: List[Dict[str, Any]] = []
    for j, c in enumerate(raw_cands):
        if not isinstance(c, Mapping):
            raise ValueError(f"{sid}: candidate[{j}] must be an object")
        rt = str(c.get("risk_type") or "")
        if rt not in RISK_TYPES:
            raise ValueError(f"{sid}: candidate[{j}] unknown risk_type {rt!r}")
        conf = c.get("max_confidence", c.get("confidence"))
        if not _isnum(conf):
            raise ValueError(f"{sid}: candidate[{j}] numeric max_confidence required")
        conf = float(conf)
        if conf < 0 or conf > 1:
            raise ValueError(f"{sid}: candidate[{j}] max_confidence outside [0,1]")
        labs_v = c.get("bound_labels")
        if labs_v is None and isinstance(c.get("bound_objects"), list):
            labs_v = [str(o.get("label") or "") if isinstance(o, Mapping) else ""
                      for o in c["bound_objects"]]
        if labs_v is None and "any_label_nonempty" in c:
            labs_v = [""] if not c.get("any_label_nonempty") else ["readable"]
        if labs_v is None:
            raise ValueError(f"{sid}: candidate[{j}] requires bound_labels (or bound_objects)")
        if not isinstance(labs_v, (list, tuple)):
            raise ValueError(f"{sid}: candidate[{j}] bound_labels must be a list")
        labs = [str(x) if x is not None else "" for x in labs_v]
        bad = [x for x in labs if x not in ALLOWED_LABELS]
        if bad:
            raise ValueError(f"{sid}: candidate[{j}] unsupported bound label state(s) {bad}; "
                             f"allowed {ALLOWED_LABELS}")
        out.append({"risk_type": rt, "max_confidence": conf, "bound_labels": labs})
    return out


def _build_dataset(path: Path, role: str, refs_map: Mapping[str, List[str]],
                   policy_tag: str) -> Dict[str, Any]:
    kind, root = _read_json_or_jsonl(path)
    policy_mode = _is_policy_root(root)
    if policy_mode:
        rows = _records_from_policy(root, policy_tag)
        shape = f"r743_policy_json[tag={policy_tag}]"
    else:
        rows, shape = _rows_from_root(root)
    frames: List[Dict[str, Any]] = []
    unavailable: List[Dict[str, Any]] = []
    unreferenced: List[Dict[str, Any]] = []
    duplicates: List[str] = []
    seen: set = set()
    for row in rows:
        sid = str(row.get("sample_id") or "")
        if sid in seen:
            duplicates.append(sid)
            continue
        seen.add(sid)
        row_refs = _filter_refs(row.get("reference_risk_types")
                                if row.get("reference_risk_types") is not None
                                else row.get("reference"))
        if role == "positive":
            refs = row_refs or list(refs_map.get(sid, []))
            if not refs:
                unreferenced.append({"sample_id": sid})
                continue
        else:
            refs = []
        status = row.get("http_status", 200)
        if status != 200:
            unavailable.append({"sample_id": sid, "reason": f"http_status_{status}"})
            continue
        if str(row.get("guard_status") or "ok") not in ("ok", ""):
            unavailable.append({"sample_id": sid,
                                "reason": f"guard_status_{row.get('guard_status')}"})
            continue
        coverage = _coverage_tags(row)
        if role == "positive" and coverage is None and policy_mode:
            coverage = None
        raw_val = row.get("raw")
        has_raw = isinstance(raw_val, (str, dict)) and (len(raw_val) > 0 if isinstance(raw_val, str) else True)
        has_cands = any(k in row for k in ("candidates", "candidate_features", "after_candidates"))
        if has_raw:
            entry = {"raw": raw_val, "finish_reason": row.get("finish_reason") or "stop"}
            try:
                guard, gateway, after = run_pipeline(entry)
            except Exception as exc:  # fail-closed: count as unavailable, never as valid frame
                unavailable.append({"sample_id": sid, "reason": f"pipeline_error:{type(exc).__name__}:{exc}"})
                continue
            if str(guard.get("status") or "") != "ok":
                unavailable.append({"sample_id": sid,
                                    "reason": f"guard_status_{guard.get('status')}"})
                continue
            cands = _raw_candidates_from_after(guard, after)
            source = "raw"
        elif has_cands:
            try:
                cands = _normalize_candidates(row, sid)
            except ValueError as exc:
                unavailable.append({"sample_id": sid, "reason": f"invalid_candidate_features:{exc}"})
                continue
            source = "candidates"
        else:
            raise ValueError(
                f"{path}: row {sid!r} has neither a non-empty 'raw' nor candidate-level "
                f"'candidates'; row keys={sorted(row)[:20]}")
        frames.append({
            "sample_id": sid,
            "reference_risk_types": refs,
            "coverage_tags": coverage if role == "positive" else None,
            "candidates": cands,
            "source": source,
        })
    return {
        "path": str(path), "sha256": sha256_file(path), "input_kind": kind,
        "shape": shape, "policy_mode": policy_mode,
        "rows_in_file": len(rows), "attempted": len(frames) + len(unavailable),
        "valid": len(frames), "frames": frames,
        "unavailable": unavailable, "unreferenced": unreferenced,
        "duplicates": duplicates,
        "coverage_supplied": sum(1 for f in frames if f.get("coverage_tags") is not None),
    }


# --------------------------------------------------------------------------- #
# Gate application
# --------------------------------------------------------------------------- #
def apply_gate(cands: Sequence[Mapping[str, Any]], arm: str) -> List[Dict[str, Any]]:
    if arm == "baseline":
        return [dict(c) for c in cands]
    r1 = [dict(c) for c in cands
          if c["risk_type"] != REAGENT or any(lab != "" for lab in c["bound_labels"])]
    if arm == "r1":
        return r1
    if arm == "r1_cap1":
        if not r1:
            return []
        # highest max_confidence; ties keep the earlier order (same as r743 C_cap1)
        best = max(range(len(r1)), key=lambda i: (r1[i]["max_confidence"], -i))
        return [r1[best]]
    raise KeyError(arm)


def _frame_rows(normal: Mapping[str, Any], positive: Mapping[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    nrows: List[Dict[str, Any]] = []
    for f in normal["frames"]:
        nrows.append({
            "sample_id": f["sample_id"],
            "base": len(apply_gate(f["candidates"], "baseline")),
            "baseline": len(apply_gate(f["candidates"], "baseline")),
            "r1": len(apply_gate(f["candidates"], "r1")),
            "r1_cap1": len(apply_gate(f["candidates"], "r1_cap1")),
        })
    prows: List[Dict[str, Any]] = []
    for f in positive["frames"]:
        refs = set(f["reference_risk_types"])
        row: Dict[str, Any] = {"sample_id": f["sample_id"], "refs": sorted(refs)}
        for arm in ARMS:
            cs = apply_gate(f["candidates"], arm)
            rts = [c["risk_type"] for c in cs]
            row[arm] = {
                "n": len(cs),
                "hit": int(any(rt in refs for rt in rts)),
                "hit_slots": sum(1 for rt in rts if rt in refs),
            }
        row["base"] = row["baseline"]  # helper functions use this alias for positive rows
        prows.append(row)
    return nrows, prows


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
def _normal_arm_metrics(vals: Sequence[int], n: int) -> Dict[str, Any]:
    k = sum(1 for v in vals if v > 0)
    s = sum(int(v) for v in vals)
    return {
        "valid_frames": n,
        "candidate_frames": k,
        "candidate_frame_rate": _rate_block(k, n),
        "candidate_slots": s,
        "slots_per_frame": _r(s / n) if n else None,
        "slots_per_100_frames": _r(100.0 * s / n) if n else None,
    }


def _positive_arm_metrics(rows: Sequence[Mapping[str, Any]], arm: str, n: int,
                          base_candidate_frames: int) -> Dict[str, Any]:
    n_cand = sum(1 for r in rows if r[arm]["n"] > 0)
    slots = sum(r[arm]["n"] for r in rows)
    hit = sum(r[arm]["hit"] for r in rows)
    hit_slots = sum(r[arm]["hit_slots"] for r in rows)
    killed = sum(1 for r in rows if r["base"]["n"] > 0 and r[arm]["n"] == 0)
    mis_kill_rate = (killed / base_candidate_frames) if base_candidate_frames > 0 else None
    return {
        "valid_frames": n,
        "candidate_frames": n_cand,
        "candidate_frame_rate": _rate_block(n_cand, n),
        "candidate_slots": slots,
        "candidate_slots_per_frame": _r(slots / n) if n else None,
        "refhit_frames": hit,
        "refhit_frame_rate": _rate_block(hit, n),
        "refhit_slots": hit_slots,
        "refhit_slots_per_frame": _r(hit_slots / n) if n else None,
        "refhit_slots_per_100_frames": _r(100.0 * hit_slots / n) if n else None,
        "killed_frames": killed,
        "baseline_candidate_frames": base_candidate_frames,
        "mis_kill_rate": _r(mis_kill_rate) if mis_kill_rate is not None else None,
        "baseline_mis_kill_rate": 0.0 if base_candidate_frames > 0 else None,
    }


def _normal_comparison(nrows: Sequence[Mapping[str, Any]], arm: str) -> Dict[str, Any]:
    n = len(nrows)
    base_vals = [r["base"] for r in nrows]
    arm_vals = [r[arm] for r in nrows]
    b = [int(v > 0) for v in base_vals]
    a = [int(v > 0) for v in arm_vals]
    f0, f1 = sum(b), sum(a)
    s0, s1 = sum(base_vals), sum(arm_vals)
    p0, p1 = f0 / n, f1 / n
    srate0, srate1 = s0 / n, s1 / n
    frame_rel = 1.0 - (f1 / f0) if f0 > 0 else None
    slot_rel = 1.0 - (s1 / s0) if s0 > 0 else None
    return {
        "arm": arm,
        "candidate_frame_rate_baseline": _r(p0),
        "candidate_frame_rate_arm": _r(p1),
        "candidate_frame_rate_diff": _r(p1 - p0),
        "candidate_frame_relative_reduction": _r(frame_rel) if frame_rel is not None else None,
        "candidate_frame_relative_reduction_pct": _r(100.0 * frame_rel, 4) if frame_rel is not None else None,
        "candidate_frame_mcnemar": _mcnemar_exact(b, a),
        "candidate_slots_baseline": s0,
        "candidate_slots_arm": s1,
        "slots_per_frame_baseline": _r(srate0),
        "slots_per_frame_arm": _r(srate1),
        "slots_per_frame_diff": _r(srate1 - srate0),
        "slots_per_100_frames_baseline": _r(100.0 * srate0),
        "slots_per_100_frames_arm": _r(100.0 * srate1),
        "slots_per_100_frames_diff": _r(100.0 * (srate1 - srate0)),
        "slot_relative_reduction": _r(slot_rel) if slot_rel is not None else None,
        "slot_relative_reduction_pct": _r(100.0 * slot_rel, 4) if slot_rel is not None else None,
    }


def _positive_comparison(rows: Sequence[Mapping[str, Any]], arm: str) -> Dict[str, Any]:
    n = len(rows)
    bframes = [r["base"]["n"] for r in rows]
    aframes = [r[arm]["n"] for r in rows]
    b_hit = [r["base"]["hit"] for r in rows]
    a_hit = [r[arm]["hit"] for r in rows]
    b_any = [int(x > 0) for x in bframes]
    a_any = [int(x > 0) for x in aframes]
    b_hit_slots = sum(r["base"]["hit_slots"] for r in rows)
    a_hit_slots = sum(r[arm]["hit_slots"] for r in rows)
    b_slots = sum(bframes)
    a_slots = sum(aframes)
    base_cand_frames = sum(b_any)
    killed = sum(1 for x, y in zip(bframes, aframes) if x > 0 and y == 0)
    h0, h1 = sum(b_hit), sum(a_hit)
    a0, a1 = sum(b_any), sum(a_any)
    q0, q1 = h0 / n, h1 / n
    qs0, qs1 = b_hit_slots / n, a_hit_slots / n
    ca0, ca1 = a0 / n, a1 / n
    return {
        "arm": arm,
        "refhit_frames_baseline": h0, "refhit_frames_arm": h1,
        "refhit_frame_rate_baseline": _r(q0), "refhit_frame_rate_arm": _r(q1),
        "refhit_frame_rate_diff": _r(q1 - q0),
        "refhit_frame_drop_pp": _r(100.0 * (q0 - q1), 4),
        "refhit_frame_relative_drop": _r((q0 - q1) / q0) if q0 > 0 else None,
        "refhit_frame_mcnemar": _mcnemar_exact(b_hit, a_hit),
        "refhit_slots_baseline": b_hit_slots, "refhit_slots_arm": a_hit_slots,
        "refhit_slots_per_frame_baseline": _r(qs0), "refhit_slots_per_frame_arm": _r(qs1),
        "refhit_slots_per_frame_diff": _r(qs1 - qs0),
        "refhit_slots_per_100_frames_baseline": _r(100.0 * qs0),
        "refhit_slots_per_100_frames_arm": _r(100.0 * qs1),
        "refhit_slot_drop_pp": _r(100.0 * (qs0 - qs1), 4),
        "refhit_slot_relative_drop": _r((qs0 - qs1) / qs0) if qs0 > 0 else None,
        "anycandidate_frames_baseline": a0, "anycandidate_frames_arm": a1,
        "anycandidate_frame_rate_baseline": _r(ca0), "anycandidate_frame_rate_arm": _r(ca1),
        "anycandidate_frame_rate_diff": _r(ca1 - ca0),
        "anycandidate_frame_drop_pp": _r(100.0 * (ca0 - ca1), 4),
        "anycandidate_frame_mcnemar": _mcnemar_exact(b_any, a_any),
        "candidate_slots_baseline": b_slots, "candidate_slots_arm": a_slots,
        "candidate_slot_retention": _r(a_slots / b_slots) if b_slots > 0 else None,
        "killed_frames": killed,
        "baseline_candidate_frames": base_cand_frames,
        "mis_kill_rate_baseline": 0.0 if base_cand_frames > 0 else None,
        "mis_kill_rate_arm": _r(killed / base_cand_frames) if base_cand_frames > 0 else None,
        "mis_kill_rate_increase_pp": _r(100.0 * killed / base_cand_frames, 4) if base_cand_frames > 0 else None,
    }


# --------------------------------------------------------------------------- #
# Paired bootstrap
# --------------------------------------------------------------------------- #
def _bootstrap(nrows: Sequence[Mapping[str, Any]], prows: Sequence[Mapping[str, Any]],
               n_boot: int, seed: int) -> Dict[str, Any]:
    rng = random.Random(seed)
    nn, np = len(nrows), len(prows)
    norm: Dict[str, Dict[str, List[float]]] = {
        arm: {"candidate_frame_rate": [], "slots_per_frame": []} for arm in ARMS
    }
    norm_cmp: Dict[str, Dict[str, List[float]]] = {
        arm: {"candidate_frame_rate_diff": [], "candidate_frame_rel_reduction": [],
              "slots_per_frame_diff": [], "slot_relative_reduction": []}
        for arm in ("r1", "r1_cap1")
    }
    pos: Dict[str, Dict[str, List[float]]] = {
        arm: {"candidate_frame_rate": [], "refhit_frame_rate": [],
              "refhit_slots_per_frame": [], "candidate_slots_per_frame": [],
              "mis_kill_rate": []} for arm in ARMS
    }
    pos_cmp: Dict[str, Dict[str, List[float]]] = {
        arm: {"refhit_frame_drop_pp": [], "refhit_slot_drop_pp": [],
              "anycandidate_frame_drop_pp": [], "mis_kill_rate_increase_pp": [],
              "refhit_frame_rate_diff": []}
        for arm in ("r1", "r1_cap1")
    }
    for _ in range(n_boot):
        if nn:
            idx = [rng.randrange(nn) for _ in range(nn)]
            sub = [nrows[i] for i in idx]
            base_vals = [r["base"] for r in sub]
            p0 = sum(1 for v in base_vals if v > 0) / nn
            s0 = sum(base_vals) / nn
            for arm in ARMS:
                vals = [r[arm] for r in sub]
                pa = sum(1 for v in vals if v > 0) / nn
                sa = sum(vals) / nn
                norm[arm]["candidate_frame_rate"].append(pa)
                norm[arm]["slots_per_frame"].append(sa)
                if arm != "baseline":
                    norm_cmp[arm]["candidate_frame_rate_diff"].append(pa - p0)
                    norm_cmp[arm]["slots_per_frame_diff"].append(sa - s0)
                    norm_cmp[arm]["candidate_frame_rel_reduction"].append(1.0 - pa / p0 if p0 > 0 else None)
                    norm_cmp[arm]["slot_relative_reduction"].append(1.0 - sa / s0 if s0 > 0 else None)
        if np:
            idx = [rng.randrange(np) for _ in range(np)]
            sub = [prows[i] for i in idx]
            base_n = [r["base"]["n"] for r in sub]
            base_hit = [r["base"]["hit"] for r in sub]
            base_slots_hit = sum(r["base"]["hit_slots"] for r in sub)
            base_cand_frames = sum(1 for v in base_n if v > 0)
            p0 = base_cand_frames / np
            q0 = sum(base_hit) / np
            qs0 = base_slots_hit / np
            for arm in ARMS:
                n_arm = [r[arm]["n"] for r in sub]
                hit_arm = [r[arm]["hit"] for r in sub]
                slots_hit_arm = sum(r[arm]["hit_slots"] for r in sub)
                ca = sum(1 for v in n_arm if v > 0) / np
                qa = sum(hit_arm) / np
                qsa = slots_hit_arm / np
                killed = sum(1 for x, y in zip(base_n, n_arm) if x > 0 and y == 0)
                pos[arm]["candidate_frame_rate"].append(ca)
                pos[arm]["refhit_frame_rate"].append(qa)
                pos[arm]["refhit_slots_per_frame"].append(qsa)
                pos[arm]["candidate_slots_per_frame"].append(sum(n_arm) / np)
                pos[arm]["mis_kill_rate"].append(killed / base_cand_frames if base_cand_frames > 0 else None)
                if arm != "baseline":
                    pos_cmp[arm]["refhit_frame_rate_diff"].append(qa - q0)
                    pos_cmp[arm]["refhit_frame_drop_pp"].append(100.0 * (q0 - qa))
                    pos_cmp[arm]["refhit_slot_drop_pp"].append(100.0 * (qs0 - qsa))
                    pos_cmp[arm]["anycandidate_frame_drop_pp"].append(100.0 * (p0 - ca))
                    pos_cmp[arm]["mis_kill_rate_increase_pp"].append(
                        100.0 * killed / base_cand_frames if base_cand_frames > 0 else None)
    out: Dict[str, Any] = {
        "method": "paired frame-level percentile bootstrap (2.5th/97.5th), same resample indices for all arms",
        "n_resamples": n_boot, "seed": seed,
        "normal": {
            "arms": {arm: {m: _ci_from_values(vals, n_boot) for m, vals in norm[arm].items()}
                     for arm in ARMS},
            "comparisons": {arm: {m: _ci_from_values(vals, n_boot) for m, vals in norm_cmp[arm].items()}
                            for arm in ("r1", "r1_cap1")},
        },
        "positive": {
            "arms": {arm: {m: _ci_from_values(vals, n_boot) for m, vals in pos[arm].items()}
                     for arm in ARMS},
            "comparisons": {arm: {m: _ci_from_values(vals, n_boot) for m, vals in pos_cmp[arm].items()}
                            for arm in ("r1", "r1_cap1")},
        },
    }
    return out


# --------------------------------------------------------------------------- #
# Validity gates and success criteria
# --------------------------------------------------------------------------- #
def _validity_gates(normal: Mapping[str, Any], positive: Mapping[str, Any],
                    nrows: Sequence[Mapping[str, Any]], prows: Sequence[Mapping[str, Any]],
                    dry_run: bool) -> Dict[str, Any]:
    nn, np = len(nrows), len(prows)
    n_unav = len(normal["unavailable"])
    p_unav = len(positive["unavailable"])
    n_att, p_att = normal["attempted"], positive["attempted"]
    n_unav_rate = n_unav / n_att if n_att else None
    p_unav_rate = p_unav / p_att if p_att else None
    # baseline molarity / assay sensitivity
    n_base_frames = sum(1 for r in nrows if r["base"] > 0)
    p_base_hits = sum(r["base"]["hit"] for r in prows)
    n_base_rate = n_base_frames / nn if nn else None
    p_base_hit_rate = p_base_hits / np if np else None
    # coverage
    cov_counts: Counter = Counter()
    missing_cov: List[str] = []
    for f in positive["frames"]:
        tags = f.get("coverage_tags")
        if not tags:
            missing_cov.append(f["sample_id"])
            continue
        for t in tags:
            cov_counts[str(t)] += 1
    cov_ok = (not missing_cov) and all(cov_counts.get(k, 0) >= v for k, v in REQUIRED_COVERAGE.items())
    overlap = sorted({f["sample_id"] for f in normal["frames"]} &
                     {f["sample_id"] for f in positive["frames"]})
    gates: Dict[str, Any] = {
        "not_dry_run": {"pass": not dry_run,
                        "detail": "post-hoc dry-run is never validation" if dry_run else "ok"},
        "sample_size_normal_ge_60": {"pass": nn >= NORMAL_MIN, "observed": nn, "minimum": NORMAL_MIN},
        "sample_size_positive_ge_20": {"pass": np >= POSITIVE_MIN, "observed": np, "minimum": POSITIVE_MIN},
        "positive_reference_complete": {
            "pass": len(positive["unreferenced"]) == 0,
            "unreferenced_rows": len(positive["unreferenced"]),
            "sample_ids": [x.get("sample_id") for x in positive["unreferenced"]][:20],
        },
        "positive_coverage": {
            "pass": bool(cov_ok), "required_min_counts": dict(REQUIRED_COVERAGE),
            "observed_counts": dict(cov_counts),
            "rows_missing_coverage_tags": missing_cov[:20],
            "n_rows_missing_coverage_tags": len(missing_cov),
        },
        "no_normal_positive_overlap": {"pass": len(overlap) == 0, "overlap_sample_ids": overlap[:20]},
        "no_duplicate_sample_ids": {
            "pass": len(normal["duplicates"]) == 0 and len(positive["duplicates"]) == 0,
            "normal_duplicates": normal["duplicates"][:20],
            "positive_duplicates": positive["duplicates"][:20],
        },
        "unavailable_rate_normal_le_10pct": {
            "pass": n_unav_rate is not None and n_unav_rate <= THRESH["unavailable_rate_max"],
            "attempted": n_att, "unavailable": n_unav, "rate": _r(n_unav_rate),
            "unavailable_detail": normal["unavailable"][:20],
        },
        "unavailable_rate_positive_le_10pct": {
            "pass": p_unav_rate is not None and p_unav_rate <= THRESH["unavailable_rate_max"],
            "attempted": p_att, "unavailable": p_unav, "rate": _r(p_unav_rate),
            "unavailable_detail": positive["unavailable"][:20],
        },
        "baseline_assay_sensitivity_normal_candidate_frame_rate_ge_30pct": {
            "pass": n_base_rate is not None and n_base_rate >= THRESH["baseline_normal_candidate_frame_rate_min"],
            "observed": _r(n_base_rate), "minimum": THRESH["baseline_normal_candidate_frame_rate_min"],
        },
        "baseline_assay_sensitivity_positive_refhit_rate_ge_50pct": {
            "pass": p_base_hit_rate is not None and p_base_hit_rate >= THRESH["baseline_positive_refhit_rate_min"],
            "observed": _r(p_base_hit_rate), "minimum": THRESH["baseline_positive_refhit_rate_min"],
        },
    }
    reasons = [k for k, v in gates.items() if not v["pass"]]
    return {"gates": gates, "all_pass": not reasons, "failed_gates": reasons}


def _criteria_for_arm(arm: str, normal: Mapping[str, Any], positive: Mapping[str, Any],
                      ncmp: Mapping[str, Any], pcmp: Mapping[str, Any],
                      slot_min: float) -> Dict[str, Any]:
    fr = ncmp["candidate_frame_relative_reduction"]
    sr = ncmp["slot_relative_reduction"]
    p_frame_drop = pcmp["refhit_frame_drop_pp"]
    p_slot_drop = pcmp["refhit_slot_drop_pp"]
    p_any_drop = pcmp["anycandidate_frame_drop_pp"]
    p_kill_inc = pcmp["mis_kill_rate_increase_pp"]
    checks: Dict[str, Any] = {
        "normal_candidate_frame_relative_reduction_ge_30pct": {
            "pass": fr is not None and fr >= THRESH["normal_frame_relative_reduction_min"],
            "observed": _r(fr), "threshold": THRESH["normal_frame_relative_reduction_min"],
        },
        "normal_frame_reduction_mcnemar_one_sided_p_lt_0.05": {
            "pass": ncmp["candidate_frame_mcnemar"]["p_one_sided_greater"] < ALPHA,
            "observed": ncmp["candidate_frame_mcnemar"]["p_one_sided_greater"], "threshold": ALPHA,
        },
        f"normal_slot_relative_reduction_ge_{int(round(100 * slot_min))}pct": {
            "pass": sr is not None and sr >= slot_min,
            "observed": _r(sr), "threshold": slot_min,
        },
        "positive_refhit_frame_drop_le_5pp": {
            "pass": p_frame_drop is not None and p_frame_drop <= THRESH["positive_refhit_frame_drop_max_pp"],
            "observed": p_frame_drop, "threshold": THRESH["positive_refhit_frame_drop_max_pp"],
        },
        "positive_refhit_frame_harm_mcnemar_one_sided_p_gt_0.05": {
            "pass": pcmp["refhit_frame_mcnemar"]["p_one_sided_greater"] > ALPHA,
            "observed": pcmp["refhit_frame_mcnemar"]["p_one_sided_greater"], "threshold": ALPHA,
        },
        "positive_refhit_slot_drop_le_5pp_per_100_positive_frames": {
            "pass": p_slot_drop is not None and p_slot_drop <= THRESH["positive_refhit_slot_drop_max_pp"],
            "observed": p_slot_drop, "threshold": THRESH["positive_refhit_slot_drop_max_pp"],
        },
        "positive_anycandidate_frame_drop_le_5pp": {
            "pass": p_any_drop is not None and p_any_drop <= THRESH["positive_anycandidate_frame_drop_max_pp"],
            "observed": p_any_drop, "threshold": THRESH["positive_anycandidate_frame_drop_max_pp"],
        },
        "positive_anycandidate_frame_harm_mcnemar_one_sided_p_gt_0.05": {
            "pass": pcmp["anycandidate_frame_mcnemar"]["p_one_sided_greater"] > ALPHA,
            "observed": pcmp["anycandidate_frame_mcnemar"]["p_one_sided_greater"], "threshold": ALPHA,
        },
        "positive_miskill_rate_increase_le_5pp": {
            "pass": p_kill_inc is not None and p_kill_inc <= THRESH["positive_miskill_rate_increase_max_pp"],
            "observed": p_kill_inc, "threshold": THRESH["positive_miskill_rate_increase_max_pp"],
        },
    }
    failed = [k for k, v in checks.items() if not v["pass"]]
    return {"arm": arm, "checks": checks, "n_checks": len(checks),
            "all_effect_and_guard_checks_pass": len(failed) == 0,
            "failed_checks": failed}


# --------------------------------------------------------------------------- #
# Main evaluation
# --------------------------------------------------------------------------- #
def evaluate(normal_path: Path, positive_path: Path, positive_refs_path: Optional[Path],
             normal_tag: str, positive_tag: str, n_boot: int, seed: int,
             dry_run: bool) -> Dict[str, Any]:
    refs_map: Dict[str, List[str]] = {}
    refs_source = None
    if positive_refs_path is not None:
        refs_map, refs_source = _load_refs_map(positive_refs_path)
    normal = _build_dataset(normal_path, "normal", {}, normal_tag)
    positive = _build_dataset(positive_path, "positive", refs_map, positive_tag)
    nrows, prows = _frame_rows(normal, positive)
    nn, np = len(nrows), len(prows)

    normal_arms: Dict[str, Any] = {}
    for arm in ARMS:
        normal_arms[arm] = _normal_arm_metrics([r[arm] for r in nrows], nn)
    base_cand_frames = sum(1 for r in prows if r["base"]["n"] > 0)
    positive_arms: Dict[str, Any] = {}
    for arm in ARMS:
        positive_arms[arm] = _positive_arm_metrics(prows, arm, np, base_cand_frames)

    normal_cmp = {arm: _normal_comparison(nrows, arm) for arm in ("r1", "r1_cap1")}
    positive_cmp = {arm: _positive_comparison(prows, arm) for arm in ("r1", "r1_cap1")}
    boot = _bootstrap(nrows, prows, n_boot, seed)

    validity = _validity_gates(normal, positive, nrows, prows, dry_run)
    h1_crit = _criteria_for_arm("r1", normal, positive, normal_cmp["r1"], positive_cmp["r1"],
                                THRESH["normal_slot_relative_reduction_min_h1"])
    h2_crit = _criteria_for_arm("r1_cap1", normal, positive, normal_cmp["r1_cap1"],
                                positive_cmp["r1_cap1"],
                                THRESH["normal_slot_relative_reduction_min_h2"])
    if not validity["all_pass"]:
        h1_verdict = "NOT_VALIDATED"
        h2_verdict = "NOT_VALIDATED"
        h1_reason = "validity/data gates failed: " + ", ".join(validity["failed_gates"])
        h2_reason = "validity/data gates failed: " + ", ".join(validity["failed_gates"])
    else:
        h1_verdict = "PASS" if h1_crit["all_effect_and_guard_checks_pass"] else "FAIL"
        h1_reason = "all H1 criteria met" if h1_verdict == "PASS" else "failed: " + ", ".join(h1_crit["failed_checks"])
        if h1_verdict != "PASS":
            h2_verdict = "NOT_TESTED"
            h2_reason = "secondary H2 is only interpreted confirmatorily if primary H1 PASSes (hierarchical gatekeeping); H1 failed"
        else:
            h2_verdict = "PASS" if h2_crit["all_effect_and_guard_checks_pass"] else "FAIL"
            h2_reason = "all H2 criteria met" if h2_verdict == "PASS" else "failed: " + ", ".join(h2_crit["failed_checks"])
    verdict = h1_verdict
    verdict_reason = h1_reason
    if verdict == "NOT_VALIDATED" and dry_run and "not_dry_run" not in validity["failed_gates"]:
        verdict_reason += "; dry-run flag"
    if verdict == "NOT_VALIDATED" and not validity["all_pass"]:
        pass

    report: Dict[str, Any] = {
        "schema": SCHEMA,
        "generated_at": _now(),
        "mode": {
            "dry_run": bool(dry_run),
            "label": ("POST_HOC_DRY_RUN_NOT_VALIDATION" if dry_run
                      else "PREREGISTERED_EVALUATION_IF_ALL_VALIDITY_GATES_PASS"),
        },
        "study": {
            "title": "A4 R1 reagent-label-basis gate preregistered validation (r745)",
            "protocol": "reports/fusion/a4_r1_preregistration_r745.md",
            "gate_definition_file": "scripts/a4_normal_candidate_policy_r743.py",
            "gate_definition_sha256": sha256_file(ROOT / "scripts" / "a4_normal_candidate_policy_r743.py"),
            "evaluator_sha256": sha256_file(Path(__file__)),
            "baseline": "D_existing: facts_v2_guard -> fact_candidate_gateway(enabled) -> abstention_confidence_gate(min_candidate_confidence=0.7)",
            "arms": ARM_LABEL,
            "risk_types": RISK_TYPES,
            "confidence_threshold": CONF_THRESHOLD,
            "r1_rule": "reagent_management candidate kept iff >=1 bound object label != '' (recorded label state illegible/readable/absent); other risk types unchanged",
            "r1_cap1_rule": "R1 then at most one candidate per frame: highest max_confidence, ties keep earlier order",
            "independence_rule": "No frame in normal30/dev8; normal and positive IDs disjoint; one-time lock before unblinding; dev data is dry-run only",
        },
        "inputs": {
            "normal": {"path": normal["path"], "sha256": normal["sha256"], "input_kind": normal["input_kind"],
                       "shape": normal["shape"], "rows_in_file": normal["rows_in_file"],
                       "attempted": normal["attempted"], "valid_frames": normal["valid"],
                       "unavailable": normal["unavailable"], "duplicates": normal["duplicates"]},
            "positive": {"path": positive["path"], "sha256": positive["sha256"], "input_kind": positive["input_kind"],
                         "shape": positive["shape"], "rows_in_file": positive["rows_in_file"],
                         "attempted": positive["attempted"], "valid_frames": positive["valid"],
                         "unavailable": positive["unavailable"], "unreferenced_rows": positive["unreferenced"],
                         "duplicates": positive["duplicates"]},
            "positive_refs": {"path": str(positive_refs_path) if positive_refs_path else None,
                              "sha256": sha256_file(positive_refs_path) if positive_refs_path else None,
                              "source": refs_source,
                              "n_reference_ids": len(refs_map),
                              "reference_ids": sorted(refs_map.keys())[:100]},
        },
        "thresholds": {k: v for k, v in THRESH.items()},
        "thresholds_note": {
            "normal_frame_relative_reduction": "1 - candidate_frame_rate_arm / candidate_frame_rate_baseline",
            "normal_slot_relative_reduction": "1 - slots_per_frame_arm / slots_per_frame_baseline",
            "positive_refhit_frame_drop_pp": "100 * (refhit_frame_rate_baseline - refhit_frame_rate_arm)",
            "positive_refhit_slot_drop_pp": "100 * (refhit_slots_per_frame_baseline - refhit_slots_per_frame_arm)",
            "positive_anycandidate_frame_drop_pp": "100 * (anycandidate_frame_rate_baseline - anycandidate_frame_rate_arm)",
            "positive_miskill_rate_increase_pp": "100 * killed_frames / baseline_candidate_positive_frames (baseline = 0)",
            "p_one_sided_greater": "Exact McNemar upper-tail P(X >= n10 | Bin(n10+n01, 0.5)): reduction evidence for normal; harm evidence for positives when n10=baseline-only positive",
        },
        "validity_gates": validity,
        "normal": {
            "attempted": normal["attempted"], "valid_frames": nn,
            "unavailable": normal["unavailable"],
            "arms": normal_arms,
            "comparisons": normal_cmp,
            "bootstrap": boot["normal"],
            "bootstrap_method": boot["method"], "bootstrap_seed": seed, "bootstrap_n": n_boot,
        },
        "positive": {
            "attempted": positive["attempted"], "valid_frames": np,
            "unavailable": positive["unavailable"], "unreferenced_rows": positive["unreferenced"],
            "reference_labels": {r["sample_id"]: r["refs"] for r in prows},
            "coverage_counts": dict(Counter(t for f in positive["frames"]
                                            for t in (f.get("coverage_tags") or []))),
            "arms": positive_arms,
            "comparisons": positive_cmp,
            "bootstrap": boot["positive"],
            "bootstrap_method": boot["method"], "bootstrap_seed": seed, "bootstrap_n": n_boot,
        },
        "criteria": {
            "H1_primary_R1_vs_baseline": {
                "arm": "r1", "verdict": h1_verdict, "reason": h1_reason,
                "criteria_met_descriptively": h1_crit["all_effect_and_guard_checks_pass"],
                **h1_crit,
            },
            "H2_secondary_R1_C_cap1_vs_baseline": {
                "arm": "r1_cap1", "verdict": h2_verdict, "reason": h2_reason,
                "criteria_met_descriptively": h2_crit["all_effect_and_guard_checks_pass"],
                **h2_crit,
            },
        },
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "multiplicity": {
            "primary": "H1 R1 vs baseline, one-sided alpha=0.05 on normal-frame exact McNemar; positive guard must also hold",
            "secondary": "H2 R1+C_cap1 vs baseline; interpreted confirmatorily only if H1 PASS (hierarchical gatekeeping); no alpha split; otherwise NOT_TESTED/exploratory",
            "other_metrics": "slot rates, bootstrap CIs, guardrail rates are descriptive / co-primary criteria but no additional significance tests; no other gates tested",
        },
        "limitations": [
            "Offline candidate gate only: frame decisions, rule_reentry/human_review routing and abstention states after removal are NOT re-derived; human-review burden is proxied by surviving candidate slots; unable/abstain is measured at the system guard/HTTP level (pre-gate) and unchanged by the offline gate.",
            "Positive guard is a harm screen, not formal non-inferiority: with 20-30 positives a 5pp margin cannot be 'proven'; exact CI for 0/30 loss has upper bound ~11.6% (two-sided 95% CP). PASS means no observed ref-hit drop >5pp and nonsignificant exact McNemar harm.",
            "Bootstrap CIs are paired percentile intervals, descriptive; exact McNemar p-values are primary. No optional stopping; one locked analysis.",
            "Current dry-run uses post-hoc dev data (normal30, pos4) selected/analysed before registration; it is NOT validation and cannot PASS.",
        ],
    }
    return report


def _print_summary(report: Mapping[str, Any]) -> None:
    n = report["normal"]
    p = report["positive"]
    print(f"verdict={report['verdict']} mode={report['mode']['label']}")
    for arm in ("baseline", "r1", "r1_cap1"):
        a = n["arms"][arm]
        b = p["arms"][arm]
        print(f"  normal {arm}: frames {a['candidate_frames']}/{a['valid_frames']} slots {a['candidate_slots']} | "
              f"positive {arm}: cand_frames {b['candidate_frames']}/{b['valid_frames']} slots {b['candidate_slots']} "
              f"refhit {b['refhit_frames']}/{b['valid_frames']} hit_slots {b['refhit_slots']}")
    for key in ("H1_primary_R1_vs_baseline", "H2_secondary_R1_C_cap1_vs_baseline"):
        c = report["criteria"][key]
        print(f"  {key}: verdict={c['verdict']} checks_pass={c['all_effect_and_guard_checks_pass']} "
              f"failed={c['failed_checks']}")
    if report["verdict"] == "NOT_VALIDATED":
        print("  failed validity gates: " + ", ".join(report["validity_gates"]["failed_gates"]))


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="A4 R1 preregistered evaluator (zero API, read-only)")
    ap.add_argument("--normal-jsonl", required=True, help="normal frames: JSONL or JSON archive/policy JSON")
    ap.add_argument("--positive-jsonl", required=True, help="positive frames: JSONL or JSON archive/policy JSON")
    ap.add_argument("--positive-refs", default=None,
                    help="optional refs JSON: mapping sid->refs, probe report samples, or positive_references")
    ap.add_argument("--normal-tag", default="normal30", help="policy-JSON frame_roster tag for normal (default normal30)")
    ap.add_argument("--positive-tag", default="pos_a4", help="policy-JSON frame_roster tag for positive (default pos_a4)")
    ap.add_argument("--bootstrap", type=int, default=BOOT_DEFAULT, help="paired bootstrap resamples (default 5000)")
    ap.add_argument("--seed", type=int, default=SEED, help="bootstrap RNG seed (default 20261219)")
    ap.add_argument("--dry-run", action="store_true",
                    help="mark as post-hoc dry-run; forces verdict NOT_VALIDATED (never validation)")
    ap.add_argument("--output", default=None, help="optional path to write JSON result; stdout otherwise")
    ap.add_argument("--summary", action="store_true", help="print short text summary to stdout (JSON only if no --output)")
    args = ap.parse_args(argv)
    if args.bootstrap < 100:
        ap.error("--bootstrap must be >= 100")
    report = evaluate(Path(args.normal_jsonl), Path(args.positive_jsonl),
                      Path(args.positive_refs) if args.positive_refs else None,
                      args.normal_tag, args.positive_tag, args.bootstrap, args.seed,
                      bool(args.dry_run))
    text = _json_dump(report, indent=2)
    if args.output:
        out = Path(args.output)
        out.write_text(text + "\n", encoding="utf-8")
        if args.summary:
            _print_summary(report)
        else:
            print(f"wrote {out} ({len(text) + 1} chars); verdict={report['verdict']}")
    else:
        if args.summary:
            _print_summary(report)
        else:
            print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
