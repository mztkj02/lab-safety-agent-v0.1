"""Fail-closed parser/guard for compact facts-v2-style VLM outputs (shadow helper).

Never treats a truncated (finish_reason=length) or unparsable answer as "no risk".
Normalises B1c compact schema (inv/cls) and fuller facts-v2 (inventory/class_checks),
flags weak evidence/dangling ids/invalid bboxes, and forces empty-inventory
checked_not_found -> unable_to_check. Does not call models or alter pipeline.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

from llm import extract_json

STATES = {"candidate_objects", "checked_not_found", "unable_to_check"}
REGIONS = set(
    "top_left top_center top_right middle_left center middle_right bottom_left bottom_center bottom_right".split()
)
CATEGORIES = set(
    "container glassware equipment heat_source paper_textile food_drink spill_or_mark furniture person other".split()
)
LABELS = {"readable", "illegible", "absent", "back_or_occluded"}
CONF_ANCHORS = {0.9, 0.7, 0.5, 0.3}
LEAK_KEYS = {"status", "severity", "risk_type", "risk_level", "confirmed", "findings", "is_risk", "verdict"}
CUES = {
    "label_absent": ("标签", "标贴", "字迹", "字样", "无字", "空白", "脱落", "缺失", "没有标"),
    "label_illegible": ("标签", "标贴", "字迹", "字样", "文字", "模糊", "看不清", "无法辨", "读不出", "空白"),
    "label_back": ("背", "反", "遮挡", "朝外", "侧"),
    "heat": ("火焰", "明火", "燃烧", "烧", "发热", "发红", "加热", "热源", "高温", "ON", "开启", "通电"),
    "comb": ("纸", "纸巾", "毛巾", "织物", "布", "木", "塑料", "可燃", "包装", "橡胶", "棉", "纤维"),
    "liq": ("液", "水", "洒", "漏", "滴", "潮", "润", "泡沫", "反光"),
}


def _unsupported_properties(obj: Mapping[str, Any]) -> List[str]:
    """Check whether ev actually mentions the visible basis for declared flags/label."""
    ev = str(obj.get("evidence") or "")
    if not ev:
        return []
    ev_lower = ev.lower()
    missing: List[str] = []
    label = str(obj.get("label") or "")
    label_key = {"absent": "label_absent", "illegible": "label_illegible", "back_or_occluded": "label_back"}.get(label)
    if label_key and not any(cue.lower() in ev_lower for cue in CUES[label_key]):
        missing.append("label:" + label)
    for flag in obj.get("flags") or []:
        cues = CUES.get(flag)
        if cues and not any(cue.lower() in ev_lower for cue in cues):
            missing.append("flag:" + flag)
    return missing


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _valid_bb(v: Any) -> Optional[List[float]]:
    if not isinstance(v, (list, tuple)) or len(v) != 4 or not all(_num(x) for x in v):
        return None
    try:  # R3-FACT-02：超大整数 float() 会 OverflowError
        x1, y1, x2, y2 = [float(x) for x in v]
    except (OverflowError, ValueError, TypeError):
        return None
    if 0.0 <= x1 < x2 <= 1.0 and 0.0 <= y1 < y2 <= 1.0:
        return [round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4)]
    return None


def _flags_of(row: Mapping[str, Any], violations: Dict[str, int]) -> List[str]:
    flags: List[str] = []
    raw = row.get("flags")
    if isinstance(raw, str):
        parts = [p.strip().lower() for p in raw.replace("，", ",").split(",") if p.strip()]
        bad = [p for p in parts if p not in {"liq", "heat", "comb"}]
        if bad:
            violations["flags_offlist"] += 1
        flags.extend(p for p in parts if p in {"liq", "heat", "comb"})
    elif isinstance(raw, (list, tuple)):
        parts = [str(p).strip().lower() for p in raw]
        if any(p not in {"liq", "heat", "comb"} for p in parts):
            violations["flags_offlist"] += 1
        flags.extend(p for p in parts if p in {"liq", "heat", "comb"})
    elif raw is not None:
        # R3-FACT-07：flags 写成对象/数字等非法类型 → 记 violation（之前静默丢）
        violations["flags_bad_type"] += 1
    attrs = row.get("attrs") if isinstance(row.get("attrs"), Mapping) else {}
    for key, code in (("contains_liquid", "liq"), ("is_active_heat", "heat"), ("material_combustible", "comb")):
        cell = attrs.get(key) if isinstance(attrs, Mapping) else None
        val = cell.get("value") if isinstance(cell, Mapping) else cell
        if val is True and code not in flags:
            flags.append(code)
    return flags


def _label_of(row: Mapping[str, Any], violations: Optional[Dict[str, int]] = None) -> str:
    raw = row.get("label")
    if isinstance(raw, Mapping):
        raw = raw.get("status")
    if raw is None and isinstance(row.get("attrs"), Mapping) and isinstance(row["attrs"].get("label"), Mapping):
        raw = row["attrs"]["label"].get("status")
    text = str(raw or "").strip().lower()
    if text in LABELS:
        return text
    if text and violations is not None:
        violations["label_offlist"] += 1  # R3-FACT-07：表外 label 不能静默清空
    return ""


def _evidence_of(row: Mapping[str, Any]) -> str:
    for key in ("ev", "evidence", "basis"):
        val = row.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _parse_inventory(raw_obj: Mapping[str, Any], violations: Dict[str, int]) -> List[Dict[str, Any]]:
    raw = raw_obj.get("inv") if "inv" in raw_obj else raw_obj.get("inventory")
    if raw is None:
        return []
    if not isinstance(raw, list):
        violations["inventory_not_list"] += 1
        return []
    out: List[Dict[str, Any]] = []
    seen = set()
    for row in raw:
        if not isinstance(row, Mapping):
            violations["inventory_row_not_object"] += 1
            continue
        oid = str(row.get("id") or "").strip()
        if not oid or oid in seen:
            violations["inventory_bad_or_duplicate_id"] += 1
            continue
        seen.add(oid)
        region = str(row.get("region") or "").strip()
        if region not in REGIONS:
            violations["region_offlist"] += 1
            region = "unknown"
        category = str(row.get("category") or "").strip()
        if category not in CATEGORIES:
            violations["category_offlist"] += 1
            category = "other"
        conf_raw = row.get("conf", row.get("confidence", 0.5))
        try:
            conf = float(conf_raw)
            conf_valid = math.isfinite(conf) and 0.0 <= conf <= 1.0
        except (TypeError, ValueError, OverflowError):  # R3-FACT-02：超大整数
            conf, conf_valid = 0.0, False
        if not conf_valid:
            # NaN/Inf/out-of-range/invalid strings must never leak into normalized inventory
            # (max()/round()/comparisons and strict JSON consumers choke on them).
            conf = 0.0
            violations["confidence_invalid"] += 1
        elif not any(abs(conf - a) < 1e-6 for a in CONF_ANCHORS):
            violations["confidence_offanchor"] += 1
        flags = _flags_of(row, violations)
        label = _label_of(row, violations)
        ev = _evidence_of(row)
        bb_raw = row.get("bb", row.get("approx_bbox", row.get("bbox_norm_xyxy")))
        bb = None
        if bb_raw is not None:
            bb = _valid_bb(bb_raw)
            if bb is None:
                violations["invalid_bbox"] += 1
        # Every inventory object needs a visible basis, even when it declares no flags/label:
        # a candidate_objects binding to a bare object (e.g. category=person with no ev) must
        # become weak evidence instead of a clean, strong rule_reentry candidate.
        evidence_missing = not ev
        if evidence_missing:
            violations["evidence_missing"] += 1
        unsupported = _unsupported_properties(
            {"evidence": ev, "label": label, "flags": flags}
        ) if ev else []
        if unsupported:
            violations["evidence_property_mismatch"] += 1
            for prop in unsupported:
                if prop.startswith("label:"):
                    label = ""
                elif prop.startswith("flag:") and prop[5:] in flags:
                    flags.remove(prop[5:])
        obj = {
            "id": oid, "region": region, "category": category,
            "flags": flags, "label": label, "evidence": ev, "confidence": conf,
            "bb": bb, "evidence_missing": evidence_missing, "unsupported_properties": unsupported,
            # R3-FACT-01：这里只是记录 claimed_flags，不能再对普通 dict 累加 violation → KeyError
            "claimed_flags": _flags_of(row, defaultdict(int)), "claimed_label": _label_of(row),
        }
        if row.get("name"):
            obj["name"] = str(row["name"])[:80]
        out.append(obj)
    return out


def _parse_class_checks(raw_obj: Mapping[str, Any], expected: Sequence[str], violations: Dict[str, int]) -> Dict[str, Dict[str, Any]]:
    raw = raw_obj.get("cls") if "cls" in raw_obj else raw_obj.get("class_checks")
    table: Dict[str, Any] = {}
    if isinstance(raw, Mapping):
        table = {str(k): v for k, v in raw.items()}
    elif isinstance(raw, list):
        for row in raw:
            if isinstance(row, Mapping) and row.get("risk_type"):
                _rt_key = str(row["risk_type"])
                if _rt_key in table:
                    violations["duplicate_class_check"] += 1  # R3-FACT-03：重复不能静默 last-wins
                table[_rt_key] = row
            else:
                violations["class_checks_bad_shape"] += 1  # R3-FACT-03：坏行不能静默忽略
    elif raw is not None:
        violations["class_checks_bad_shape"] += 1
    result: Dict[str, Dict[str, Any]] = {}
    types = list(expected) or sorted(table)
    for rt in types:
        if rt not in table:
            violations["missing_class_check"] += 1
            result[rt] = {"state": "unable_to_check", "object_ids": [], "source_state": "", "reason": "missing_class_check"}
            continue
        val = table[rt]
        ids: List[str] = []
        if isinstance(val, Mapping):
            state = str(val.get("state") or val.get("value") or "").strip()
            raw_ids = val.get("object_ids") or val.get("ids") or []
            ids = [str(x).strip() for x in raw_ids] if isinstance(raw_ids, (list, tuple)) else []
        else:
            text = str(val or "").strip()
            if ":" in text:
                state, rest = text.split(":", 1)
                state = state.strip()
                ids = [x.strip() for x in rest.replace("，", ",").split(",") if x.strip()]
            else:
                state = text
        if state not in STATES:
            violations["state_offlist"] += 1
            result[rt] = {"state": "unable_to_check", "object_ids": [], "source_state": state, "reason": "invalid_state"}
            continue
        result[rt] = {"state": state, "object_ids": ids, "source_state": state, "reason": ""}
    for rt in table:
        if rt not in result:
            violations["extra_class_check"] += 1
    return result


def guard_facts_response(content: Any, *, finish_reason: str = "stop", risk_types: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """Parse + guard one VLM response. Never treats truncation/failure as a clean empty result."""
    violations: Dict[str, int] = defaultdict(int)
    base = {
        "schema": "facts-v2-guard-v1", "parse_ok": False, "complete": False, "accepted": False,
        "status": "invalid", "reason": "", "inventory": [], "class_checks": {},
        "risk_candidates": [], "needs_human_review": True, "violations": violations,
    }
    if str(finish_reason or "").strip().lower() in {"length", "max_tokens", "truncated"}:
        base.update(status="truncated", complete=False, reason="completion_truncated: never default to normal")
        return base
    if not isinstance(content, str) or not content.strip():
        base.update(status="empty_response", reason="empty_response")
        return base
    try:
        obj = extract_json(content)
    except Exception:
        base.update(status="parse_failed", reason="invalid_json")
        return base
    if not isinstance(obj, Mapping):
        base.update(status="invalid_schema", reason="top_level_not_object")
        return base
    leaks = sorted(k for k in obj if k in LEAK_KEYS)
    if leaks:
        violations["conclusion_field_leak"] = len(leaks)
    inv = _parse_inventory(obj, violations)
    expected = list(risk_types or [])
    cls = _parse_class_checks(obj, expected, violations)
    ids = {o["id"] for o in inv}
    by_id = {o["id"]: o for o in inv}
    risk_candidates: List[str] = []
    needs_human = bool(leaks) or bool(violations)
    for rt, cell in cls.items():
        state = cell["state"]
        if state == "candidate_objects":
            refs = cell.get("object_ids") or []
            if not refs:
                cell.update(binding_missing=True, valid_object_ids=[], dangling_object_ids=[], weak_evidence=False)
                needs_human = True
                risk_candidates.append(rt)
                continue
            valid = [x for x in refs if x in ids]
            dangling = [x for x in refs if x not in ids]
            if dangling:
                violations["dangling_object_ids"] = violations.get("dangling_object_ids", 0) + len(dangling)
            cell.update(binding_missing=False, valid_object_ids=valid, dangling_object_ids=dangling,
                        weak_evidence=any(by_id[x]["evidence_missing"] or by_id[x].get("unsupported_properties") for x in valid))
            if not valid:
                cell["state"] = "unable_to_check"
                cell["reason"] = "no_valid_object_reference"
                needs_human = True
                continue
            if cell["weak_evidence"]:
                violations["candidate_weak_evidence"] = violations.get("candidate_weak_evidence", 0) + 1
                needs_human = True
            risk_candidates.append(rt)
        elif state == "checked_not_found" and not inv:
            cell["state"] = "unable_to_check"
            cell["reason"] = "empty_inventory_cannot_be_checked_not_found"
            violations["empty_inventory_checked_not_found"] = violations.get("empty_inventory_checked_not_found", 0) + 1
            needs_human = True
    if any(violations.values()):
        needs_human = True
    base.update(parse_ok=True, complete=True, accepted=True, status="ok", inventory=inv, class_checks=cls,
                risk_candidates=risk_candidates, needs_human_review=needs_human,
                reason="ok" if not needs_human else "ok_with_flags")
    return base


__all__ = ["STATES", "guard_facts_response"]
