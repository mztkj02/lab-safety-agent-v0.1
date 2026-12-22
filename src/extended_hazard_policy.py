"""Executable, config-driven shadow gate for the r761 extended hazard policy.

SEPARATE FROM CORE 7. This module reads ``config/extended_hazards_r761.json`` only.
It never reads/modifies ``config/risk_policy_r746.json``, never touches the default
pipeline, never emits a confirmed finding (``confirmed_findings`` is always 0) and
never mutates the input policy / candidate / context. It is a pure decision function
for the 7 r761 extended risk categories plus the two explicitly special categories:

* 7 extended risk categories (``risk=true``): ``power_strip_or_plug``,
  ``cable_management``, ``chemical_container_storage``, ``oil_container_storage``,
  ``dirty_floor``, ``gas_cylinder_label_wear``, ``open_liquid_container``.
  hazard evidence -> ``risk_candidate`` (counts_as_risk=True); clear normal ->
  ``suppressed``; missing/ambiguous/conflicting/gray evidence -> ``human_review``.
* ``pure_obstruction``: ALWAYS non-risk observation (``decision='observation'``,
  counts_as_risk=False, observation_only=True,
  reason ``pure_obstruction_not_risk_per_user_r761``).
* ``clutter_or_housekeeping``: excluded by user r761 ("杂物除外"); always
  ``suppressed`` / non-risk (counts_as_risk=False,
  reason ``excluded_clutter_not_expanded_per_user_r761``).
* unknown/missing risk_type -> ``human_review`` (fail closed).

Public API
----------
load_policy(path=None) -> dict
validate_policy(policy) -> True
effective_policy_hash(policy) -> str
get_rule(policy, risk_type) -> dict
update_rule(policy, risk_type, overrides=None, *, updated_by=..., now=None, **kwargs) -> dict
set_param(policy, risk_type, param, value, *, updated_by=..., now=None) -> dict
set_rule_enabled(policy, risk_type, enabled, *, updated_by=..., now=None) -> dict
save_policy(policy, path) -> Path
evaluate_candidate(policy, candidate, context=None) -> dict
evaluate_candidates(policy, candidates, context=None) -> dict

Decisions: ``risk_candidate`` | ``human_review`` | ``suppressed`` | ``observation``.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import tempfile
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "extended-hazard-policy-v1"
GATE_SCHEMA = "extended-hazard-gate-v1"
VERSION = "r761"
STATUS = "user_confirmed_policy_not_acceptance"

DEFAULT_POLICY_PATH = Path(__file__).resolve().parent.parent / "config" / "extended_hazards_r761.json"

RISK = "risk_candidate"
HUMAN = "human_review"
SUPPRESSED = "suppressed"
OBSERVATION = "observation"
DECISIONS = (RISK, HUMAN, SUPPRESSED, OBSERVATION)

RISK_TYPES = (
    "power_strip_or_plug",
    "cable_management",
    "chemical_container_storage",
    "oil_container_storage",
    "dirty_floor",
    "gas_cylinder_label_wear",
    "open_liquid_container",
)
EXCLUDED_CATEGORIES = ("clutter_or_housekeeping",)
OBSERVATION_ONLY_CATEGORIES = ("pure_obstruction",)

PURE_OBSTRUCTION_REASON = "pure_obstruction_not_risk_per_user_r761"
EXCLUDED_CLUTTER_REASON = "excluded_clutter_not_expanded_per_user_r761"

USER_MODIFIED_BY = "user-wechat"
SOURCE_USER_R761 = "user_confirmed_2026-12-20_r761"

# user-approved category membership, not editable through params
FIXED_USER_DECISIONS = {
    "pure_obstruction": {
        "decision": OBSERVATION,
        "counts_as_risk": False,
        "observation_only": True,
        "reason": PURE_OBSTRUCTION_REASON,
    },
    "clutter_or_housekeeping": {
        "decision": SUPPRESSED,
        "counts_as_risk": False,
        "observation_only": False,
        "excluded": True,
        "reason": EXCLUDED_CLUTTER_REASON,
    },
}

TOP_LEVEL_KEYS = frozenset(
    {
        "schema",
        "version",
        "status",
        "created_at",
        "confirmed_at",
        "updated_at",
        "updated_by",
        "confirmed_by",
        "source_report",
        "user_decision",
        "all_user_tunable",
        "wired_into_default_pipeline",
        "separate_from_core7",
        "core7_policy_ref",
        "core7_policy_included",
        "revision",
        "user_modified",
        "notes",
        "input_semantics",
        "params_sources_note",
        "rules",
        "excluded_categories",
        "observation_only_categories",
    }
)
RULE_KEYS = frozenset(
    {
        "risk_type",
        "risk",
        "enabled",
        "category_source",
        "source",
        "user_editable",
        "summary",
        "params",
        "param_sources",
        "default_assumption_notes",
        "user_modified",
        "revision",
    }
)
PARAM_KEYS = (
    "presence_fields",
    "hazard_fields",
    "normal_fields",
    "gray_fields",
    "state_fields",
    "candidate_fields",
)
DECISION_PARAM_KEYS = PARAM_KEYS[:-1]  # candidate_fields is documentation only
RULE_FLAG_KEYS = ("risk", "enabled", "user_editable")
EXCLUDED_KEYS = frozenset(
    {"risk_type", "excluded", "counts_as_risk", "observation_only", "decision", "reason", "source", "user_editable", "summary"}
)
OBSERVATION_KEYS = frozenset(
    {"risk_type", "risk", "counts_as_risk", "observation_only", "decision", "reason", "source", "user_editable", "summary", "candidate_fields"}
)


class PolicyValidationError(ValueError):
    """Raised when an extended hazard policy is structurally invalid."""


# --------------------------------------------------------------------------- #
# validation
# --------------------------------------------------------------------------- #
def _err(path: str, message: str) -> None:
    raise PolicyValidationError(f"{path}: {message}")


def _is_bool(value: Any) -> bool:
    return isinstance(value, bool)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_bool(value: Any, path: str) -> bool:
    if not _is_bool(value):
        _err(path, f"must be a boolean, got {type(value).__name__}")
    return value


def _check_str(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        _err(path, f"must be a non-empty string, got {value!r}")
    return value


def _check_str_list(value: Any, path: str, *, allow_empty: bool = True) -> list[str]:
    if not isinstance(value, list):
        _err(path, f"must be a list of strings, got {type(value).__name__}")
    seen: set[str] = set()
    for i, item in enumerate(value):
        _check_str(item, f"{path}[{i}]")
        if item in seen:
            _err(path, f"duplicate entry {item!r}")
        seen.add(item)
    if not allow_empty and not value:
        _err(path, "must not be empty")
    return value


def _validate_candidate_fields(cf: Any, path: str) -> dict[str, dict[str, Any]]:
    if not isinstance(cf, Mapping):
        _err(path, f"must be an object documenting candidate fields, got {type(cf).__name__}")
    for field, doc in cf.items():
        _check_str(field, f"{path}.<field>")
        fp = f"{path}.{field}"
        if not isinstance(doc, Mapping):
            _err(fp, "documentation must be an object with type/description")
        _check_str(doc.get("description"), f"{fp}.description")
        typ = doc.get("type")
        if typ == "enum":
            values = doc.get("values")
            if not isinstance(values, list) or not values:
                _err(f"{fp}.values", "enum fields require a non-empty list of allowed string values")
            _check_str_list(values, f"{fp}.values", allow_empty=False)
        elif typ in {"bool", "string"}:
            if "values" in doc:
                _err(f"{fp}.values", f"only enum fields may declare values (type={typ})")
        else:
            _err(f"{fp}.type", f"must be one of 'bool', 'enum', 'string'; got {typ!r}")
    return dict(cf)


def _validate_rule(risk_type: str, rule: Any, path: str) -> None:
    if not isinstance(rule, Mapping):
        _err(path, f"rule must be an object, got {type(rule).__name__}")
    missing = sorted(RULE_KEYS - set(rule.keys()))
    extra = sorted(set(rule.keys()) - RULE_KEYS)
    if missing:
        _err(path, f"missing key(s): {', '.join(missing)}")
    if extra:
        _err(path, f"unknown key(s): {', '.join(extra)}")
    if rule["risk_type"] != risk_type:
        _err(f"{path}.risk_type", f"must equal its rule key {risk_type!r}")
    if rule["risk"] is not True:
        _err(f"{path}.risk", "extended risk rules must have risk=true (disable via enabled=false instead)")
    _check_bool(rule["enabled"], f"{path}.enabled")
    _check_bool(rule["user_editable"], f"{path}.user_editable")
    _check_str(rule["source"], f"{path}.source")
    _check_str(rule["category_source"], f"{path}.category_source")
    _check_str(rule["summary"], f"{path}.summary")
    _check_bool(rule["user_modified"], f"{path}.user_modified")
    if not _is_int(rule["revision"]) or rule["revision"] < 0:
        _err(f"{path}.revision", "must be a non-negative integer")
    if not isinstance(rule["default_assumption_notes"], Mapping):
        _err(f"{path}.default_assumption_notes", "must be an object")
    params = rule["params"]
    pp = f"{path}.params"
    if not isinstance(params, Mapping):
        _err(pp, f"must be an object, got {type(params).__name__}")
    missing_p = sorted(set(PARAM_KEYS) - set(params.keys()))
    extra_p = sorted(set(params.keys()) - set(PARAM_KEYS))
    if missing_p:
        _err(pp, f"missing param(s): {', '.join(missing_p)}")
    if extra_p:
        _err(pp, f"unknown param(s): {', '.join(extra_p)}; allowed: {', '.join(PARAM_KEYS)}")

    presence = _check_str_list(params["presence_fields"], f"{pp}.presence_fields")
    hazard = _check_str_list(params["hazard_fields"], f"{pp}.hazard_fields", allow_empty=False)
    normal = _check_str_list(params["normal_fields"], f"{pp}.normal_fields")
    gray = _check_str_list(params["gray_fields"], f"{pp}.gray_fields")
    bool_groups = {
        "presence_fields": set(presence),
        "hazard_fields": set(hazard),
        "normal_fields": set(normal),
        "gray_fields": set(gray),
    }
    names = list(bool_groups)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            overlap = sorted(bool_groups[a] & bool_groups[b])
            if overlap:
                _err(pp, f"field(s) {', '.join(overlap)} appear in both {a} and {b}")

    states = params["state_fields"]
    if not isinstance(states, Mapping):
        _err(f"{pp}.state_fields", f"must be an object mapping state fields to state sets, got {type(states).__name__}")
    state_keys: list[str] = []
    for sfield, spec in states.items():
        _check_str(sfield, f"{pp}.state_fields.<field>")
        sp = f"{pp}.state_fields.{sfield}"
        state_keys.append(sfield)
        if not isinstance(spec, Mapping):
            _err(sp, "must be an object with hazard_states/normal_states")
        allowed_keys = {"hazard_states", "normal_states", "gray_states"}
        extra_s = sorted(set(spec.keys()) - allowed_keys)
        if extra_s:
            _err(sp, f"unknown key(s): {', '.join(extra_s)}")
        hz = _check_str_list(spec.get("hazard_states"), f"{sp}.hazard_states", allow_empty=False)
        nm = _check_str_list(spec.get("normal_states"), f"{sp}.normal_states", allow_empty=False)
        gr = _check_str_list(spec.get("gray_states", []), f"{sp}.gray_states")
        if set(hz) & set(nm):
            _err(sp, "hazard_states and normal_states must be disjoint")
        if set(hz) & set(gr):
            _err(sp, "hazard_states and gray_states must be disjoint")
        if set(nm) & set(gr):
            _err(sp, "normal_states and gray_states must be disjoint")
    for group_name in names:
        overlap = sorted(bool_groups[group_name] & set(state_keys))
        if overlap:
            _err(pp, f"state field(s) {', '.join(overlap)} must not also appear in {group_name}")

    cf = _validate_candidate_fields(params["candidate_fields"], f"{pp}.candidate_fields")
    # If a decision field is documented, its declared type must match how it is read.
    for group, fields in (("presence_fields", presence), ("hazard_fields", hazard), ("normal_fields", normal), ("gray_fields", gray)):
        for f in fields:
            if f in cf and cf[f]["type"] != "bool":
                _err(f"{pp}.candidate_fields.{f}", f"documented type {cf[f]['type']!r} conflicts with use in {group} (expected 'bool')")
    for sfield, spec in states.items():
        if sfield in cf:
            doc = cf[sfield]
            if doc["type"] != "enum":
                _err(f"{pp}.candidate_fields.{sfield}", "documented type conflicts with use in state_fields (expected 'enum')")
            declared = set(doc["values"])
            used = set(spec.get("hazard_states", [])) | set(spec["normal_states"]) | set(spec.get("gray_states", []))
            undeclared = sorted(used - declared)
            if undeclared:
                _err(f"{pp}.candidate_fields.{sfield}.values", f"state value(s) not documented: {', '.join(undeclared)}")

    psv = rule["param_sources"]
    if not isinstance(psv, Mapping):
        _err(f"{path}.param_sources", "must be an object documenting param sources")
    for key in PARAM_KEYS:
        _check_str(psv.get(key), f"{path}.param_sources.{key}")


def _validate_excluded(excluded: Any, path: str) -> None:
    if not isinstance(excluded, Mapping) or not excluded:
        _err(path, "must be a non-empty object of excluded categories")
    for cat in EXCLUDED_CATEGORIES:
        if cat not in excluded:
            _err(path, f"required excluded category {cat!r} is missing")
    for cat, entry in excluded.items():
        ep = f"{path}.{cat}"
        if not isinstance(entry, Mapping):
            _err(ep, "must be an object")
        missing = sorted(EXCLUDED_KEYS - set(entry.keys()))
        if missing:
            _err(ep, f"missing key(s): {', '.join(missing)}")
        if entry["risk_type"] != cat:
            _err(f"{ep}.risk_type", f"must equal category key {cat!r}")
        if entry["excluded"] is not True:
            _err(f"{ep}.excluded", "must be true")
        if entry["counts_as_risk"] is not False:
            _err(f"{ep}.counts_as_risk", "must be false")
        if entry["observation_only"] is not False:
            _err(f"{ep}.observation_only", "must be false for an excluded category")
        if entry["decision"] != SUPPRESSED:
            _err(f"{ep}.decision", f"must be {SUPPRESSED!r}")
        if entry["user_editable"] is not False:
            _err(f"{ep}.user_editable", "must be false (a new user decision/version is required to change it)")
        _check_str(entry["reason"], f"{ep}.reason")
        _check_str(entry["source"], f"{ep}.source")
        _check_str(entry["summary"], f"{ep}.summary")
        if cat == "clutter_or_housekeeping" and entry["reason"] != EXCLUDED_CLUTTER_REASON:
            _err(f"{ep}.reason", f"must be {EXCLUDED_CLUTTER_REASON!r}")
        if cat in RISK_TYPES or cat in OBSERVATION_ONLY_CATEGORIES:
            _err(path, f"category {cat!r} must not also be an extended risk or observation-only rule")


def _validate_observation(observation: Any, path: str) -> None:
    if not isinstance(observation, Mapping) or not observation:
        _err(path, "must be a non-empty object of observation-only categories")
    for cat in OBSERVATION_ONLY_CATEGORIES:
        if cat not in observation:
            _err(path, f"required observation-only category {cat!r} is missing")
    for cat, entry in observation.items():
        ep = f"{path}.{cat}"
        if not isinstance(entry, Mapping):
            _err(ep, "must be an object")
        missing = sorted(OBSERVATION_KEYS - set(entry.keys()))
        if missing:
            _err(ep, f"missing key(s): {', '.join(missing)}")
        if entry["risk_type"] != cat:
            _err(f"{ep}.risk_type", f"must equal category key {cat!r}")
        if entry["risk"] is not False:
            _err(f"{ep}.risk", "must be false")
        if entry["counts_as_risk"] is not False:
            _err(f"{ep}.counts_as_risk", "must be false")
        if entry["observation_only"] is not True:
            _err(f"{ep}.observation_only", "must be true")
        if entry["decision"] != OBSERVATION:
            _err(f"{ep}.decision", f"must be {OBSERVATION!r}")
        if entry["user_editable"] is not False:
            _err(f"{ep}.user_editable", "must be false (a new user decision/version is required to change it)")
        _check_str(entry["reason"], f"{ep}.reason")
        _check_str(entry["source"], f"{ep}.source")
        _check_str(entry["summary"], f"{ep}.summary")
        _validate_candidate_fields(entry["candidate_fields"], f"{ep}.candidate_fields")
        if cat == "pure_obstruction" and entry["reason"] != PURE_OBSTRUCTION_REASON:
            _err(f"{ep}.reason", f"must be {PURE_OBSTRUCTION_REASON!r}")
        if cat in RISK_TYPES or cat in EXCLUDED_CATEGORIES:
            _err(path, f"category {cat!r} must not also be an extended risk or excluded rule")


def validate_policy(policy: Any) -> bool:
    """Structurally validate a policy object; raises PolicyValidationError on failure."""
    if not isinstance(policy, Mapping):
        _err("policy", f"must be a mapping, got {type(policy).__name__}")
    missing = sorted(TOP_LEVEL_KEYS - set(policy.keys()))
    if missing:
        _err("policy", f"missing top-level key(s): {', '.join(missing)}")
    if policy["schema"] != SCHEMA:
        _err("policy.schema", f"must be {SCHEMA!r}, got {policy['schema']!r}")
    if policy["version"] != VERSION:
        _err("policy.version", f"must be {VERSION!r}, got {policy['version']!r}")
    _check_str(policy["status"], "policy.status")
    for key in ("created_at", "confirmed_at", "updated_at", "updated_by", "confirmed_by", "source_report", "core7_policy_ref"):
        _check_str(policy[key], f"policy.{key}")
    if policy["all_user_tunable"] is not True:
        _err("policy.all_user_tunable", "must be true")
    if policy["wired_into_default_pipeline"] is not False:
        _err("policy.wired_into_default_pipeline", "must be false (separate shadow gate, not wired)")
    if policy["separate_from_core7"] is not True:
        _err("policy.separate_from_core7", "must be true")
    if policy["core7_policy_included"] is not False:
        _err("policy.core7_policy_included", "must be false")
    _check_bool(policy["user_modified"], "policy.user_modified")
    if not _is_int(policy["revision"]) or policy["revision"] < 0:
        _err("policy.revision", "must be a non-negative integer")
    _check_str_list(policy["notes"], "policy.notes", allow_empty=False)
    if not isinstance(policy["user_decision"], Mapping):
        _err("policy.user_decision", "must be an object referencing the user decision")
    _check_str(policy["user_decision"].get("ref"), "policy.user_decision.ref")
    _check_str(policy["input_semantics"].get("fields_note") if isinstance(policy["input_semantics"], Mapping) else None, "policy.input_semantics.fields_note")
    _check_str(policy["params_sources_note"], "policy.params_sources_note")

    rules = policy["rules"]
    if not isinstance(rules, Mapping):
        _err("policy.rules", "must be an object")
    unknown = sorted(set(rules.keys()) - set(RISK_TYPES))
    missing_rules = sorted(set(RISK_TYPES) - set(rules.keys()))
    if missing_rules:
        _err("policy.rules", f"missing rule(s): {', '.join(missing_rules)}")
    if unknown:
        _err("policy.rules", f"unknown risk type(s): {', '.join(unknown)}; allowed: {', '.join(RISK_TYPES)}")
    for rt in RISK_TYPES:
        _validate_rule(rt, rules[rt], f"policy.rules.{rt}")

    excluded = policy["excluded_categories"]
    observation = policy["observation_only_categories"]
    _validate_excluded(excluded, "policy.excluded_categories")
    _validate_observation(observation, "policy.observation_only_categories")
    overlap = sorted((set(rules) | set(excluded)) & set(observation))
    if overlap:
        _err("policy", f"categories must not appear in multiple sections: {', '.join(overlap)}")
    return True


# --------------------------------------------------------------------------- #
# loading / effective policy / hashing
# --------------------------------------------------------------------------- #
def _reject_non_finite_json_constant(token: str) -> None:
    raise PolicyValidationError(f"non-finite JSON number is not allowed in policy: {token}")


def load_policy(path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Load and validate the extended hazard policy (default: shipped r761 config)."""
    target = DEFAULT_POLICY_PATH if path is None else Path(path)
    text = target.read_text(encoding="utf-8")
    try:
        policy = json.loads(text, parse_constant=_reject_non_finite_json_constant)
    except json.JSONDecodeError as exc:
        raise PolicyValidationError(f"{target}: invalid JSON ({exc})") from exc
    validate_policy(policy)
    return policy  # type: ignore[return-value]


def get_rule(policy: Mapping[str, Any], risk_type: str) -> dict[str, Any]:
    """Return a deep copy of one of the 7 extended risk rules; unknown type raises."""
    validate_policy(policy)
    if risk_type not in RISK_TYPES:
        raise PolicyValidationError(f"risk_type: unknown extended risk type {risk_type!r}; allowed: {', '.join(RISK_TYPES)}")
    return copy.deepcopy(dict(policy["rules"][risk_type]))


def to_effective_rules(policy: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Effective decision-affecting projection of all 7 rules (no docs/audit metadata)."""
    validate_policy(policy)
    return {
        rt: {
            "risk": policy["rules"][rt]["risk"],
            "enabled": policy["rules"][rt]["enabled"],
            "user_editable": policy["rules"][rt]["user_editable"],
            "params": {k: copy.deepcopy(policy["rules"][rt]["params"][k]) for k in DECISION_PARAM_KEYS},
        }
        for rt in RISK_TYPES
    }


def effective_policy(policy: Mapping[str, Any]) -> dict[str, Any]:
    """Projection used for hashing: schema/version/all_user_tunable + effective rules
    (risk/enabled/user_editable + five decision params) + excluded/observation-only
    category semantics. Excludes timestamps, updated_by, revision, user_modified,
    notes, summaries and candidate_fields documentation."""
    validate_policy(policy)
    excluded = policy["excluded_categories"]
    observation = policy["observation_only_categories"]
    return {
        "schema": policy["schema"],
        "version": policy["version"],
        "all_user_tunable": policy["all_user_tunable"],
        "rules": to_effective_rules(policy),
        "excluded_categories": {
            name: {
                "excluded": excluded[name]["excluded"],
                "counts_as_risk": excluded[name]["counts_as_risk"],
                "decision": excluded[name]["decision"],
                "reason": excluded[name]["reason"],
            }
            for name in sorted(excluded.keys())
        },
        "observation_only_categories": {
            name: {
                "risk": observation[name]["risk"],
                "decision": observation[name]["decision"],
                "counts_as_risk": observation[name]["counts_as_risk"],
                "observation_only": observation[name]["observation_only"],
                "reason": observation[name]["reason"],
            }
            for name in sorted(observation.keys())
        },
    }


def effective_policy_hash(policy: Mapping[str, Any]) -> str:
    """Deterministic sha256 hex of canonical effective policy JSON."""
    canonical = json.dumps(
        effective_policy(policy),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def save_policy(policy: Mapping[str, Any], path: str | os.PathLike[str]) -> Path:
    """Validate then atomically write UTF-8 JSON (2-space indent, trailing newline); returns path."""
    validate_policy(policy)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(policy, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    # Write to a unique sibling temp file, fsync, then replace: a crash/disk-full/concurrent
    # save can never leave the previously valid policy truncated in place.
    fd, tmp_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


# --------------------------------------------------------------------------- #
# immutable overrides (return new validated policy; inputs never modified)
# --------------------------------------------------------------------------- #
def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _bump(policy: dict[str, Any], risk_type: str, *, updated_by: str, now: str | None) -> None:
    rule = policy["rules"][risk_type]
    rule["user_modified"] = True
    rule["revision"] = int(rule["revision"]) + 1
    policy["revision"] = sum(int(r["revision"]) for r in policy["rules"].values())
    policy["user_modified"] = True
    policy["updated_by"] = updated_by
    policy["updated_at"] = _utc_now() if now is None else now


def update_rule(
    policy: Mapping[str, Any],
    risk_type: str,
    overrides: Mapping[str, Any] | None = None,
    *,
    updated_by: str = USER_MODIFIED_BY,
    now: str | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Override one or more params of an extended risk rule; returns a NEW policy.

    Only the existing param names in ``PARAM_KEYS`` are accepted. On success the rule
    gets user_modified=true and revision+1, the top-level revision becomes the sum of
    rule revisions, updated_at/updated_by are updated, and the new policy is
    validated. Input policy is never mutated.
    """
    validate_policy(policy)
    if risk_type not in RISK_TYPES:
        raise PolicyValidationError(f"risk_type: unknown extended risk type {risk_type!r}; allowed: {', '.join(RISK_TYPES)}")
    payload: dict[str, Any] = {}
    if overrides is not None:
        if not isinstance(overrides, Mapping):
            _err("overrides", f"must be a mapping of {{param: value}}, got {type(overrides).__name__}")
        payload.update(overrides)
    payload.update(kwargs)
    if not payload:
        raise PolicyValidationError("overrides: at least one parameter override is required")
    unknown = sorted(str(k) for k in payload if k not in PARAM_KEYS)
    if unknown:
        raise PolicyValidationError(
            f"policy.rules.{risk_type}.params: unknown parameter(s): {', '.join(unknown)}; allowed: {', '.join(PARAM_KEYS)}"
        )
    new_policy = copy.deepcopy(dict(policy))
    for key, value in payload.items():
        new_policy["rules"][risk_type]["params"][key] = copy.deepcopy(value)
    validate_policy(new_policy)
    _bump(new_policy, risk_type, updated_by=updated_by, now=now)
    validate_policy(new_policy)
    return new_policy


def set_param(
    policy: Mapping[str, Any],
    risk_type: str,
    param: str,
    value: Any,
    *,
    updated_by: str = USER_MODIFIED_BY,
    now: str | None = None,
) -> dict[str, Any]:
    """Override a single param; equivalent to ``update_rule(policy, risk_type, {param: value})``."""
    if not isinstance(param, str):
        _err("param", f"must be a string, got {type(param).__name__}")
    return update_rule(policy, risk_type, {param: value}, updated_by=updated_by, now=now)


def set_rule_enabled(
    policy: Mapping[str, Any],
    risk_type: str,
    enabled: bool,
    *,
    updated_by: str = USER_MODIFIED_BY,
    now: str | None = None,
) -> dict[str, Any]:
    """Enable/disable one extended risk rule; returns a NEW validated policy."""
    validate_policy(policy)
    if risk_type not in RISK_TYPES:
        raise PolicyValidationError(f"risk_type: unknown extended risk type {risk_type!r}; allowed: {', '.join(RISK_TYPES)}")
    if not _is_bool(enabled):
        _err("enabled", "must be a boolean")
    new_policy = copy.deepcopy(dict(policy))
    new_policy["rules"][risk_type]["enabled"] = enabled
    _bump(new_policy, risk_type, updated_by=updated_by, now=now)
    validate_policy(new_policy)
    return new_policy


# --------------------------------------------------------------------------- #
# evaluation
# --------------------------------------------------------------------------- #
def _result(
    risk_type: str,
    decision: str,
    reasons: Sequence[str],
    evidence_used: Mapping[str, Any],
    policy_hash: str,
    *,
    policy_version: Any = None,
    policy_revision: Any = None,
    missing_fields: Sequence[str] | None = None,
    excluded_category: bool = False,
    audit: Sequence[str] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    if decision not in DECISIONS:
        raise ValueError(f"invalid decision {decision!r}")
    counts_as_risk = decision == RISK
    observation_only = decision == OBSERVATION
    out: dict[str, Any] = {
        "schema": GATE_SCHEMA,
        "risk_type": risk_type,
        "routed_risk_type": risk_type,
        "decision": decision,
        "counts_as_risk": counts_as_risk,
        "observation_only": observation_only,
        "reasons": list(reasons),
        "evidence_used": dict(evidence_used),
        "missing_fields": list(missing_fields or []),
        "policy_hash": policy_hash,
        "policy_version": policy_version,
        "policy_revision": policy_revision,
        "excluded_category": bool(excluded_category),
        "audit": list(audit or []),
        "shadow_only": True,
        "extended_only": True,
        "separate_from_core7": True,
        "in_core7_metrics": False,
        "auto_confirm_allowed": False,
        "confirmed": False,
        "confirmed_findings": 0,
    }
    if error:
        out["error"] = error
    return out


def _tri_bool(source: Mapping[str, Any], name: str, values: dict[str, bool | None], malformed: list[str]) -> bool | None:
    """Read a boolean evidence field: missing/null -> None (unobserved); non-bool -> malformed."""
    if name not in source or source.get(name) is None:
        values[name] = None
        return None
    value = source.get(name)
    if isinstance(value, bool):
        values[name] = value
        return value
    values[name] = None
    malformed.append(name)
    return None


def _eval_rule(
    rt: str,
    merged: Mapping[str, Any],
    params: Mapping[str, Any],
    ph: str,
    audit: Sequence[str],
    policy_version: Any,
    policy_revision: Any,
) -> dict[str, Any]:
    presence = list(params.get("presence_fields", []))
    hazard = list(params.get("hazard_fields", []))
    normal = list(params.get("normal_fields", []))
    gray = list(params.get("gray_fields", []))
    state_fields: Mapping[str, Mapping[str, Any]] = params.get("state_fields", {}) or {}

    malformed: list[str] = []
    values: dict[str, bool | None] = {}
    state_values: dict[str, str | None] = {}

    for field in presence + hazard + normal + gray:
        _tri_bool(merged, field, values, malformed)
    for field, spec in state_fields.items():
        raw = merged.get(field)
        if raw is None:
            state_values[field] = None
        elif isinstance(raw, str):
            state_values[field] = raw
        else:
            state_values[field] = None
            malformed.append(field)

    evidence_used = dict(merged)
    missing_fields = [f for f in hazard + normal if values.get(f) is None]
    for field in state_fields:
        if state_values.get(field) is None:
            missing_fields.append(field)

    if malformed:
        return _result(
            rt,
            HUMAN,
            ["malformed_evidence_field_type_fail_closed", "malformed_fields:" + ",".join(sorted(set(malformed)))],
            evidence_used,
            ph,
            policy_version=policy_version,
            policy_revision=policy_revision,
            missing_fields=missing_fields,
            audit=audit,
        )

    presence_true = [f for f in presence if values.get(f) is True]
    presence_false = [f for f in presence if values.get(f) is False]
    hazard_hits: list[str] = [f for f in hazard if values.get(f) is True]
    normal_hits: list[str] = [f for f in normal if values.get(f) is True]
    gray_hits: list[str] = [f for f in gray if values.get(f) is True]
    hazard_false: list[str] = [f for f in hazard if values.get(f) is False]

    for field, spec in state_fields.items():
        state = state_values.get(field)
        if state is None:
            continue
        if state in set(spec.get("hazard_states", [])):
            hazard_hits.append(f"{field}={state}")
        elif state in set(spec.get("normal_states", [])):
            normal_hits.append(f"{field}={state}")
        else:
            # gray_states or any other unknown/unlisted value -> grey human review
            gray_hits.append(f"{field}={state}")

    def human(reasons: Sequence[str], **kw: Any) -> dict[str, Any]:
        return _result(
            rt, HUMAN, reasons, evidence_used, ph,
            policy_version=policy_version, policy_revision=policy_revision,
            missing_fields=missing_fields, audit=audit, **kw,
        )

    def suppressed(reasons: Sequence[str]) -> dict[str, Any]:
        return _result(
            rt, SUPPRESSED, reasons, evidence_used, ph,
            policy_version=policy_version, policy_revision=policy_revision,
            missing_fields=missing_fields, audit=audit,
        )

    # 1) hazard + normal conflict -> human
    if hazard_hits and normal_hits:
        return human(["conflicting_hazard_and_normal_evidence"])
    # 2) presence explicitly false conflicts with hazard/normal evidence -> human
    if presence_false and (hazard_hits or normal_hits):
        return human(["conflicting_presence_and_condition_evidence"])
    # 3) hazard + gray/unclear -> human (conservative: never auto-risk on unclear evidence)
    if hazard_hits and gray_hits:
        return human(["hazard_evidence_with_unclear_or_gray_evidence"])
    # 4) hazard -> risk_candidate
    if hazard_hits:
        return _result(
            rt, RISK, ["hazard_evidence_observed:" + ",".join(hazard_hits)], evidence_used, ph,
            policy_version=policy_version, policy_revision=policy_revision,
            missing_fields=missing_fields, audit=audit,
        )
    # 5) gray/unclear -> human
    if gray_hits:
        return human(["gray_or_unclear_evidence_requires_human_review:" + ",".join(gray_hits)])
    # 6) clear normal -> suppressed
    if normal_hits:
        return suppressed(["clear_normal_evidence:" + ",".join(normal_hits)])
    # 7) target object explicitly absent -> suppressed
    if presence_false and not presence_true:
        return suppressed(["target_object_not_visible"])
    # 8) only when EVERY hazard field was explicitly observed false -> observed no hazard.
    # A single false (e.g. overloaded=false) must not clear the other unobserved hazard
    # fields (damaged / daisy_chained / overheating); those stay fail-closed human_review.
    if hazard and all(values.get(field) is False for field in hazard):
        return suppressed(["explicit_no_hazard_observed:" + ",".join(hazard_false)])
    # 9) everything else = missing/ambiguous evidence -> human (fail closed)
    reasons = ["missing_or_ambiguous_evidence_fail_closed"]
    if missing_fields:
        reasons.append("missing_fields:" + ",".join(missing_fields))
    return human(reasons)


def evaluate_candidate(
    policy: Mapping[str, Any],
    candidate: Mapping[str, Any],
    context: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate one candidate against the r761 extended hazard policy (shadow only).

    Never mutates policy/candidate/context. Unknown categories and malformed input
    fail closed to ``human_review``. ``pure_obstruction`` is always observation-only
    non-risk and ``clutter_or_housekeeping`` is always excluded/suppressed per r761.
    """
    rt = str(candidate.get("risk_type", "")).strip() if isinstance(candidate, Mapping) else ""
    audit = ["shadow_only=true", "extended_only=true", "separate_from_core7=true", "in_core7_metrics=false", "confirmed_findings=0"]
    try:
        if not isinstance(policy, Mapping) or not isinstance(candidate, Mapping):
            raise TypeError("policy and candidate must be mappings")
        validate_policy(policy)
        ph = effective_policy_hash(policy)
        pv = policy.get("version")
        pr = policy.get("revision")
        merged: dict[str, Any] = {k: copy.deepcopy(v) for k, v in candidate.items() if k != "risk_type"}
        if context is not None:
            if not isinstance(context, Mapping):
                raise TypeError("context must be a mapping")
            for k, v in context.items():
                if k == "risk_type":
                    continue
                # A null placeholder in the candidate means "not observed" (same as missing);
                # let context fill it, while explicit True/False candidate values still win.
                if k not in merged or merged[k] is None:
                    merged[k] = copy.deepcopy(v)

        # pure_obstruction: always non-risk observation per user r761 (decision 1)
        observation = policy["observation_only_categories"]
        if rt in observation:
            entry = observation[rt]
            return _result(
                rt, OBSERVATION, [entry["reason"]], merged, ph,
                policy_version=pv, policy_revision=pr, audit=audit + [f"observation_only_category:{rt}"],
            )

        # clutter_or_housekeeping: always excluded/suppressed per user r761 (decision 2)
        excluded = policy["excluded_categories"]
        if rt in excluded:
            entry = excluded[rt]
            return _result(
                rt, SUPPRESSED, [entry["reason"]], merged, ph,
                policy_version=pv, policy_revision=pr, excluded_category=True,
                audit=audit + [f"excluded_category:{rt}"],
            )

        rules = policy["rules"]
        if rt not in rules:
            return _result(
                rt or "unknown", HUMAN, ["unknown_or_missing_risk_type_fail_closed"],
                {"risk_type": rt or "unknown"}, ph,
                policy_version=pv, policy_revision=pr, audit=audit + ["fail_closed:unknown_risk_type"],
            )

        rule = rules[rt]
        if _is_bool(rule.get("enabled")) and rule.get("enabled") is False:
            return _result(
                rt, SUPPRESSED, ["rule_disabled_by_policy"], merged, ph,
                policy_version=pv, policy_revision=pr, audit=audit + [f"rule_disabled:{rt}"],
            )
        if _is_bool(rule.get("user_editable")) and rule.get("user_editable") is False:
            return _result(
                rt, HUMAN, ["rule_not_user_editable_fail_closed"], {"rule": rt}, ph,
                policy_version=pv, policy_revision=pr, audit=audit + ["fail_closed:rule_not_user_editable"],
            )
        res = _eval_rule(rt, merged, rule["params"], ph, audit, pv, pr)
        return res
    except Exception as exc:  # fail closed: never auto-risk/auto-confirm on malformed input
        try:
            ph = effective_policy_hash(policy) if isinstance(policy, Mapping) else "invalid_policy"
        except Exception:
            ph = "invalid_policy"
        pv = policy.get("version") if isinstance(policy, Mapping) else None
        pr = policy.get("revision") if isinstance(policy, Mapping) else None
        return _result(
            rt or "unknown", HUMAN, ["gate_exception_fail_closed"], {"error": type(exc).__name__}, ph,
            policy_version=pv, policy_revision=pr,
            audit=audit + ["fail_closed:exception"], error=str(exc)[:200],
        )


def evaluate_candidates(
    policy: Mapping[str, Any],
    candidates: Sequence[Mapping[str, Any]],
    context: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate a sequence of candidates; never mutates inputs, always confirmed_findings=0."""
    candidate_list = list(candidates) if isinstance(candidates, (list, tuple)) else candidates
    results = [evaluate_candidate(policy, c, context) for c in candidate_list]
    try:
        ph = effective_policy_hash(policy)
    except Exception:
        ph = "invalid_policy"
    summary = {decision: sum(1 for r in results if r["decision"] == decision) for decision in DECISIONS}
    summary["n_candidates"] = len(results)
    summary["counts_as_risk"] = sum(1 for r in results if r["counts_as_risk"])
    summary["observation_only"] = sum(1 for r in results if r["observation_only"])
    summary["excluded_category"] = sum(1 for r in results if r["excluded_category"])
    summary["auto_confirm_allowed"] = False
    return {
        "schema": GATE_SCHEMA + "-batch",
        "policy_hash": ph,
        "policy_version": policy.get("version") if isinstance(policy, Mapping) else None,
        "policy_revision": policy.get("revision") if isinstance(policy, Mapping) else None,
        "n_candidates": len(results),
        "summary": summary,
        "results": results,
        "confirmed_findings": 0,
        "confirmed": False,
        "auto_confirm_allowed": False,
        "shadow_only": True,
        "extended_only": True,
        "separate_from_core7": True,
        "in_core7_metrics": False,
    }


def main(argv: Sequence[str] | None = None) -> int:  # tiny CLI for interactive checks
    import argparse

    parser = argparse.ArgumentParser(description="Shadow extended hazard gate: evaluate candidate JSON against the r761 extended policy.")
    parser.add_argument("--policy", default=None)
    parser.add_argument("--candidate-json", default=None, help="JSON object or list of candidate objects")
    parser.add_argument("--show-policy-hash", action="store_true")
    args = parser.parse_args(argv)
    policy = load_policy(args.policy) if args.policy else load_policy()
    if args.show_policy_hash:
        print(effective_policy_hash(policy))
        return 0
    if args.candidate_json is None:  # R2-SRC-RULES-08：--show-policy-hash 不应强制 --candidate-json
        parser.error("--candidate-json is required unless --show-policy-hash is given")
    payload = json.loads(args.candidate_json)
    out = evaluate_candidates(policy, payload) if isinstance(payload, list) else evaluate_candidate(policy, payload)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
