"""A4 prototype: two-model per-slot claim divergence -> uncertainty (default OFF).

Pure functions, no network/files/pipeline hook. Divergence is UNCERTAINTY evidence --
never a vote, never "keep the higher-confidence value": divergent slots are flagged
uncertain / needs_human_review with a priority; one-sided claims are NOT confirmed.
"""
import copy
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import urlparse

FEATURE_ENABLED = False  # pipeline integration stays off in this prototype

_ID_FIELDS = ("slot_id", "id", "risk_type", "object_id", "key")
_SEVERITY_MULT = {"low": 0.5, "medium": 1.0, "high": 2.0, "critical": 4.0}
_BASE_PRIORITY = {"differ": 3.0, "only_a": 2.0, "only_b": 2.0, "missing": 1.5}
_ABSENT = object()

DEFAULT_CFG: Dict[str, Any] = {
    "enabled": FEATURE_ENABLED,
    "id_fields": _ID_FIELDS,   # fields tried as slot id for claim objects
    "value_field": "value",    # field holding the claim value in a claim object
    "tolerance": None,         # numeric |diff| allowed; None = exact match
    "normalize": None,         # callable(value) -> value applied before compare
    "unordered": False,        # compare list-like values as multisets
    "weights": {},             # slot_id -> numeric weight (default 1.0)
    "default_weight": 1.0,
    "severity": {},            # slot_id -> low/medium/high/critical
    "top_k": 5,
}

def _merge_cfg(cfg: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    return {**DEFAULT_CFG, **(cfg or {})}

def _missing(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())

def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)

def _eq(a: Any, b: Any, c: Dict[str, Any]) -> bool:
    norm = c.get("normalize")
    if callable(norm):
        a, b = norm(a), norm(b)
    if _num(a) and _num(b):
        tol = c.get("tolerance")
        return abs(a - b) <= float(tol) if tol is not None else a == b
    if isinstance(a, Mapping) and isinstance(b, Mapping):
        return set(a) == set(b) and all(_eq(a[k], b[k], c) for k in a)
    if isinstance(a, (list, tuple, set, frozenset)) and isinstance(b, (list, tuple, set, frozenset)):
        xs, ys = list(a), list(b)
        if c.get("unordered"):
            return sorted(map(repr, xs)) == sorted(map(repr, ys))
        return len(xs) == len(ys) and all(_eq(x, y, c) for x, y in zip(xs, ys))
    return bool(a == b)

def _iter_entries(claims: Any, c: Dict[str, Any]) -> Tuple[List[Tuple[str, Any]], List[str]]:
    slots: List[Tuple[str, Any]] = []
    unparsed: List[str] = []
    if isinstance(claims, Mapping):
        return [(str(k), v) for k, v in claims.items()], unparsed
    if isinstance(claims, Sequence) and not isinstance(claims, (str, bytes)):
        for pos, row in enumerate(claims):
            if not isinstance(row, Mapping):
                slots.append((f"entry#{pos}", row))
                continue
            sid = next((str(row[f]).strip() for f in c["id_fields"]
                        if not _missing(row.get(f))), "")
            if not sid:
                unparsed.append(f"entry#{pos}")
                continue
            value = row[c["value_field"]] if c["value_field"] in row else {
                k: v for k, v in row.items() if k != sid and k not in c["id_fields"]}
            slots.append((sid, value))
        return slots, unparsed
    return slots, ["<unusable-claims-source>"]

def _compare_slot_maps(a: Dict[str, Any], b: Dict[str, Any],
                       unparsed: Sequence[str], c: Dict[str, Any]) -> Dict[str, Any]:
    weights: Mapping[str, Any] = c.get("weights") or {}
    severities: Mapping[str, Any] = c.get("severity") or {}
    slots: Dict[str, Dict[str, Any]] = {}
    counts = {"agree": 0, "differ": 0, "only_a": 0, "only_b": 0, "missing": 0}
    for sid in sorted(set(a) | set(b)):
        va, vb = a.get(sid, _ABSENT), b.get(sid, _ABSENT)
        if va is _ABSENT:
            status = "only_b"
        elif vb is _ABSENT:
            status = "only_a"
        elif _missing(va) or _missing(vb):
            status = "missing"
        else:
            status = "agree" if _eq(va, vb, c) else "differ"
        counts[status] += 1
        try:
            weight = float(weights.get(sid, c["default_weight"]))
        except (TypeError, ValueError):
            weight = float(c["default_weight"])
        sev = str(severities.get(sid, "")).strip().lower()
        notes = {
            "only_a": "declared by model A only; presence is NOT confirmation",
            "only_b": "declared by model B only; presence is NOT confirmation",
            "missing": "slot declared but value missing/empty on at least one side",
            "differ": "values diverge; no vote, no high-confidence pick",
        }
        slots[sid] = {
            "status": status,
            "value_a": None if va is _ABSENT else copy.deepcopy(va),
            "value_b": None if vb is _ABSENT else copy.deepcopy(vb),
            "uncertain": status != "agree",
            "needs_human_review": status != "agree",
            "priority": round(_BASE_PRIORITY.get(status, 0.0) * weight
                              * _SEVERITY_MULT.get(sev, 1.0), 4),
            "weight": weight,
            "severity": sev,
            "note": notes.get(status, ""),
        }
    total = len(slots)
    divergent = counts["differ"] + counts["only_a"] + counts["only_b"]
    ranked = sorted((s for s, r in slots.items() if r["uncertain"]),
                    key=lambda s: (-slots[s]["priority"], s))
    k = int(c.get("top_k") or 0)
    summary = {
        "total_slots": total,
        **counts,
        "unmatched": [s for s, r in slots.items() if r["status"] in ("only_a", "only_b")],
        "unmatched_count": counts["only_a"] + counts["only_b"],
        "unparsed": list(unparsed),
        "unparsed_count": len(unparsed),
        "disagreement_rate": round(divergent / total, 4) if total else None,
        "uncertain_rate": round((total - counts["agree"]) / total, 4) if total else None,
        "insufficient_evidence": total == 0,
    }
    return {
        "method": "a4_slot_divergence",
        "resolution": "none",  # deliberately: divergence raises uncertainty, never picks
        # R2-CLAIM-01：有 unparsed / duplicate-slot 行时不能因其余槽位一致就判 agree。
        "needs_human_review": bool(ranked) or total == 0 or bool(unparsed),
        "slots": slots,
        "summary": summary,
        "high_priority": ranked[:k] if k > 0 else ranked,
    }

def compare_claims(model_a: Any, model_b: Any, *,
                   cfg: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Align two models' per-slot claims (slot dict or claim-object list) as uncertainty."""
    c = _merge_cfg(cfg)
    pairs_a, un_a = _iter_entries(copy.deepcopy(model_a), c)
    pairs_b, un_b = _iter_entries(copy.deepcopy(model_b), c)
    out = []
    for pairs, unparsed in ((pairs_a, un_a), (pairs_b, un_b)):
        store: Dict[str, Any] = {}
        for sid, value in pairs:
            if sid in store:
                unparsed.append(f"duplicate-slot:{sid}")
            else:
                store[sid] = value
        out.append(store)
    return _compare_slot_maps(out[0], out[1], un_a + un_b, c)

def _facts_slots(payload: Any, c: Dict[str, Any]) -> Dict[str, Any]:
    slots: Dict[str, Any] = {}
    if not isinstance(payload, Mapping):
        return slots
    inv = payload.get("inv") if "inv" in payload else payload.get("inventory")
    for row in inv if isinstance(inv, list) else []:
        if not isinstance(row, Mapping) or _missing(row.get("id")):
            continue
        oid = str(row["id"]).strip()
        slots[f"obj:{oid}:present"] = True
        for field in ("region", "category", "label"):
            raw = row.get(field)
            if isinstance(raw, Mapping):
                raw = raw.get("status")
            if not _missing(raw):
                slots[f"obj:{oid}:{field}"] = str(raw).strip().lower()
        flags = row.get("flags", row.get("flag"))
        for fl in flags if isinstance(flags, (list, tuple, set)) else []:
            if not _missing(fl):
                slots[f"obj:{oid}:flag:{str(fl).strip().lower()}"] = True
        if _num(row.get("confidence")):
            slots[f"obj:{oid}:confidence"] = float(row["confidence"])
    cls = payload.get("cls") if "cls" in payload else payload.get("class_checks")
    if isinstance(cls, Mapping):
        items: List[Tuple[Any, Any]] = list(cls.items())
    elif isinstance(cls, list):
        items = [(r.get("risk_type"), r) for r in cls
                 if isinstance(r, Mapping) and not _missing(r.get("risk_type"))]
    else:
        items = []
    for rt, val in items:
        state = (val.get("state", val.get("value")) if isinstance(val, Mapping)
                 else str(val or "").split(":", 1)[0])
        if not _missing(state):
            slots[f"cls:{str(rt).strip().lower()}"] = str(state).strip().lower()
    return slots

def from_facts_v2(payload_a: Any, payload_b: Any, *,
                  cfg: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Facts-v2 adapter; slots absent from one model are only_a/only_b -> uncertain."""
    c = _merge_cfg(cfg)
    return _compare_slot_maps(_facts_slots(copy.deepcopy(payload_a), c),
                              _facts_slots(copy.deepcopy(payload_b), c), [], c)

_IDENTITY_AXES = {
    "provider": ("provider",),
    "host": ("host", "endpoint_host", "base_url"),
    "family": ("family", "model_family"),
    "credential": ("credential", "credential_ref"),
}


def _identity_values(meta: Mapping[str, Any], axis: str) -> set[str]:
    values: set[str] = set()
    for field in _IDENTITY_AXES[axis]:
        raw = meta.get(field)
        if raw is None:
            continue
        value = str(raw).strip().casefold().rstrip(".")
        if not value:
            continue
        if axis == "host":
            candidate = value if "://" in value else "//" + value
            value = str(urlparse(candidate).hostname or "").strip().casefold().rstrip(".")
        if value:
            values.add(value)
    return values

def independence_note(meta_a: Any, meta_b: Any, *, use_model_roles: bool = False) -> Dict[str, Any]:
    """Fail-closed check: a shared factor or missing metadata => NOT independent evidence.
    use_model_roles=True delegates to model_roles.assess_independence (lazy, optional)."""
    if use_model_roles and isinstance(meta_a, Mapping) and isinstance(meta_b, Mapping):
        try:
            from model_roles import assess_independence  # type: ignore[import-not-found]
            return assess_independence(meta_a, meta_b)
        except Exception:
            pass
    if not isinstance(meta_a, Mapping) or not isinstance(meta_b, Mapping):
        return {"independent": False, "shared_factors": [],
                "missing_factors": sorted(_IDENTITY_AXES),
                "note": "metadata missing: cannot establish independence; NOT independent uncertainty evidence"}
    shared: List[str] = []
    missing: List[str] = []
    for axis in _IDENTITY_AXES:
        va = _identity_values(meta_a, axis)
        vb = _identity_values(meta_b, axis)
        if not va or not vb:
            missing.append(axis)
        elif va & vb:
            shared.append(axis)
    independent = not shared and not missing
    if independent:
        note = "divergence is uncertainty evidence"
    elif shared:
        note = ("same provider/host/family/credential: divergence is correlated, "
                "NOT independent uncertainty evidence")
    else:
        note = ("metadata missing for " + ",".join(missing) +
                ": cannot establish independence; NOT independent uncertainty evidence")
    return {"independent": independent, "shared_factors": sorted(shared),
            "missing_factors": sorted(missing), "note": note}

def pipeline_gate(cfg: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """The only pipeline-facing helper: stays off unless explicitly enabled."""
    raw = _merge_cfg(cfg)["enabled"]
    if isinstance(raw, bool):
        enabled = raw
    elif isinstance(raw, (int, float)):
        enabled = raw == 1
    elif isinstance(raw, str):
        enabled = raw.strip().lower() in {"1", "true", "on", "yes"}
    else:
        enabled = False
    return {"enabled": enabled, "action": "compare" if enabled else "skip",
            "reason": "A4 prototype off by default; divergence -> human review, never voting"}
