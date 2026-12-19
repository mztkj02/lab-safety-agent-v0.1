"""Adversarial + regression boundary tests for the default-off A4 candidate union (task-56, zero API).

Scope: ``a4_candidate_union`` / ``_a4_divergence`` / ``_enforce`` / ``_merge_cfg``
in ``src/fact_candidate_gateway.py``.

The four review findings (BUG-1..4) were fixed after lead/user authorization; their
strict-xfail repros were converted to normal passing regression tests (no xfail/xpass
remain). The bug write-ups, fixes and rerun evidence are in
``reports/fusion/a4_union_adversarial_review.md``. No network/API calls and no
blind/default-config access: every guard result below is synthetic.
"""
from __future__ import annotations

import copy
import sys

import pytest

from fact_candidate_gateway import (
    D_ABSTAIN,
    D_BLOCKED,
    D_DISABLED,
    D_DONE,
    D_HUMAN,
    D_NO_CANDIDATE,
    D_REENTRY,
    _a4_divergence,
    _enforce,
    _merge_cfg,
    gate_fact_candidates,
)

ON = {"enabled": True}
UNION = {"enabled": True, "a4_candidate_union": True}
UNION_NO_A4 = {"enabled": True, "a4_enabled": False, "a4_candidate_union": True}
ALL_TYPES = (
    "ppe_missing",
    "reagent_management",
    "flammable_near_heat",
    "food_or_drink",
    "spill_or_obstruction",
    "packaging_damage",
    "container_bulging",
)
CANDIDATE_DECISIONS = {D_HUMAN, D_REENTRY, D_BLOCKED}


# ---------------------------------------------------------------------------
# Synthetic fixtures (same shapes as the normalised facts-v2 guard output)
# ---------------------------------------------------------------------------
def _obj(oid, **kw):
    base = {
        "id": oid,
        "region": "center",
        "category": "container",
        "flags": ["liq"],
        "label": "",
        "evidence": "液体残留",
        "confidence": 0.9,
        "bb": None,
        "evidence_missing": False,
        "unsupported_properties": [],
    }
    base.update(kw)
    return base


def _cell(rt, state="candidate_objects", **kw):
    c = {
        "state": state,
        "object_ids": [],
        "source_state": state,
        "reason": "",
        "binding_missing": False,
        "valid_object_ids": [],
        "dangling_object_ids": [],
        "weak_evidence": False,
    }
    c.update(kw)
    return c


def _guard(status="ok", inv=None, cls=None, rc=None, nhr=False, viol=None):
    return {
        "schema": "facts-v2-guard-v1",
        "status": status,
        "parse_ok": status == "ok",
        "complete": status == "ok",
        "accepted": status == "ok",
        "reason": "ok",
        "inventory": inv or [],
        "class_checks": cls or {},
        "risk_candidates": rc or [],
        "needs_human_review": nhr,
        "violations": viol or {},
    }


def _clean_reagent_guard():
    """Strong, clean primary: reagent_management with illegible-container-label facts."""
    inv = [
        _obj("o1", label="illegible", evidence="瓶身标签字迹模糊，瓶内有液体"),
        _obj("o2", label="illegible", evidence="白色标签字迹模糊，瓶内有液体"),
    ]
    cls = {rt: _cell(rt, state="checked_not_found") for rt in ALL_TYPES}
    cls["reagent_management"] = _cell("reagent_management", valid_object_ids=["o1", "o2"])
    return _guard(inv=inv, cls=cls, rc=["reagent_management"], nhr=False, viol={})


def _second_with_spill():
    """Second guard: agrees on reagent_management and adds one clean second-only spill."""
    g = _clean_reagent_guard()
    g["inventory"] = list(g["inventory"]) + [
        _obj(
            "spill1",
            category="spill_or_mark",
            flags=["liq"],
            label="",
            evidence="实验室地面有液体洒漏痕迹，边界可见",
        )
    ]
    g["class_checks"]["spill_or_obstruction"] = _cell(
        "spill_or_obstruction", valid_object_ids=["spill1"]
    )
    g["risk_candidates"] = ["reagent_management", "spill_or_obstruction"]
    return g


def _spill_obj(second):
    return next(o for o in second["inventory"] if o["id"] == "spill1")


# ---------------------------------------------------------------------------
# 1. Invalid / missing / empty second guard: ignored by A4, union adds nothing
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "second_kind",
    [
        "none",
        "empty_mapping",
        "empty_string",
        "number",
        "list",
        "missing_status",
        "parse_failed",
        "truncated",
        "empty_response",
        "invalid_schema",
        "invalid_status",
    ],
)
def test_invalid_missing_or_empty_second_is_ignored_for_a4_and_union(second_kind):
    primary = _clean_reagent_guard()
    if second_kind == "none":
        second = None
    elif second_kind == "empty_mapping":
        second = {}
    elif second_kind == "empty_string":
        second = ""
    elif second_kind == "number":
        second = 123
    elif second_kind == "list":
        second = []
    else:
        second = _second_with_spill()
        # Make the second look divergent on the primary candidate AND carry a
        # second-only candidate; neither may leak into the result while unused.
        second["class_checks"]["reagent_management"]["state"] = "checked_not_found"
        if second_kind == "missing_status":
            second.pop("status", None)
        else:
            second["status"] = second_kind
    before_primary, before_second = copy.deepcopy(primary), copy.deepcopy(second)

    r = gate_fact_candidates(primary, second, cfg=UNION)

    assert r["decision"] == D_DONE
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    cand = r["candidates"][0]
    assert cand["decision"] == D_REENTRY  # bad second must not manufacture divergence
    assert cand["a4_status"] == ""
    assert cand["reasons"] == []
    assert cand["candidate_origin"] == "primary"
    assert cand["source_guard"] == "primary"
    assert r["summary"]["candidates_total"] == 1
    assert r["summary"]["second_model_used"] is False
    assert r["summary"].get("union_second_only_candidates") == 0
    assert r["summary"]["by_decision"] == {D_REENTRY: 1}
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert r["invariants"]["inputs_modified"] is False
    assert all(c["confirmed"] is False for c in r["candidates"])
    assert "spill_or_obstruction" not in [c["risk_type"] for c in r["candidates"]]
    assert r["triage"]["queue"] == []
    if isinstance(second, dict) and second_kind not in {"none", "empty_string", "number", "list"}:
        # Every non-ok Mapping (including {}) mentions the skipped union.
        assert any("union skipped" in n for n in r["notes"]), r["notes"]
    assert primary == before_primary and second == before_second


@pytest.mark.parametrize(
    "second",
    [
        {"status": "ok"},
        _guard(status="ok", inv=[], cls={}, rc=[]),
    ],
    ids=["status-ok-only", "ok-empty-guard"],
)
def test_empty_ok_second_guard_is_ignored_for_a4(second):
    # BUG-2 fix: an ok guard with empty class_checks is not a substantive second
    # opinion -> ignored by A4 and union; the clean primary stays reentry.
    r = gate_fact_candidates(_clean_reagent_guard(), copy.deepcopy(second), cfg=UNION)
    assert r["decision"] == D_DONE
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    cand = r["candidates"][0]
    assert cand["decision"] == D_REENTRY
    assert cand["a4_status"] == ""
    assert cand["reasons"] == []
    assert r["summary"]["second_model_used"] is False
    assert r["summary"]["union_second_only_candidates"] == 0
    assert r["summary"]["confirmed_findings"] == 0
    assert r["summary"]["human_review"] == 0 and r["triage"]["queue"] == []
    assert r["invariants"]["confirmed_emitted"] is False
    assert r["invariants"]["confirmed_downgraded"] == 0
    assert any("A4 unavailable/empty" in n for n in r["notes"]), r["notes"]
    assert any("union skipped" in n for n in r["notes"]), r["notes"]


# ---------------------------------------------------------------------------
# 2. Invalid primary guard: still abstain even with a good second + union on
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "primary_kind",
    [
        "none",
        "empty_string",
        "number",
        "list",
        "empty_mapping",
        "missing_status",
        "truncated",
        "parse_failed",
        "empty_response",
        "invalid_schema",
        "invalid",
    ],
)
def test_invalid_primary_abstains_even_with_good_second_and_union_on(primary_kind):
    second = _second_with_spill()
    if primary_kind == "none":
        primary = None
    elif primary_kind == "empty_string":
        primary = ""
    elif primary_kind == "number":
        primary = 123
    elif primary_kind == "list":
        primary = []
    elif primary_kind == "empty_mapping":
        primary = {}
    elif primary_kind == "missing_status":
        primary = _clean_reagent_guard()
        primary.pop("status", None)
    else:
        primary = _guard(status=primary_kind)
    before_primary, before_second = copy.deepcopy(primary), copy.deepcopy(second)

    r = gate_fact_candidates(primary, second, cfg=UNION)

    assert r["decision"] == D_ABSTAIN
    assert r["guard_status"] != "ok"
    assert r["candidates"] == []
    assert r["summary"]["by_decision"] == {D_ABSTAIN: 1}
    assert r["summary"]["confirmed_findings"] == 0
    assert r["summary"]["second_model_used"] is False
    assert "union_second_only_candidates" not in r["summary"]
    assert "candidate_union" not in r
    assert r["triage"]["queue"] == [] and r["triage"]["enabled"] is False
    assert r["route"]["source"] == "off" and r["route"]["tiers"] == []
    assert r["invariants"] == {
        "confirmed_emitted": False,
        "confirmed_downgraded": 0,
        "inputs_modified": False,
    }
    assert primary == before_primary and second == before_second


# ---------------------------------------------------------------------------
# 3. Union off (default / explicit False / None / mode alias): no union
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "cfg",
    [
        ON,
        {"enabled": True, "a4_candidate_union": False},
        {"enabled": True, "a4_candidate_union": None},
        {"mode": "shadow"},
    ],
    ids=["default-absent", "explicit-false", "none-falls-back-to-default", "mode-shadow-default"],
)
def test_union_off_never_surfaces_second_only_candidates(cfg):
    primary, second = _clean_reagent_guard(), _second_with_spill()
    before_primary, before_second = copy.deepcopy(primary), copy.deepcopy(second)

    r = gate_fact_candidates(primary, second, cfg=cfg)

    assert r["enabled"] is True and r["decision"] == D_DONE
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    cand = r["candidates"][0]
    assert cand["decision"] == D_REENTRY
    assert cand["candidate_origin"] == "primary" and cand["source_guard"] == "primary"
    assert cand["a4_status"] == "agree"  # A4 still marks primary divergence when on
    assert "a4_candidate_union" not in r and "candidate_union" not in r
    assert "union_second_only_candidates" not in r["summary"]
    assert r["summary"]["candidates_total"] == 1
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert [q["risk_type"] for q in r["triage"]["queue"]] == []
    assert "spill_or_obstruction" not in r["summary"]["by_risk_type"]
    assert primary == before_primary and second == before_second


def test_union_on_with_no_second_only_types_adds_no_candidates():
    primary = _clean_reagent_guard()
    second = copy.deepcopy(primary)  # both guards agree on the same only candidate
    r = gate_fact_candidates(primary, second, cfg=UNION)

    assert r["decision"] == D_DONE and r.get("candidate_union") is True
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    cand = r["candidates"][0]
    assert cand["decision"] == D_REENTRY and cand["a4_status"] == "agree"
    assert cand["candidate_origin"] == "primary" and cand["source_guard"] == "primary"
    assert r["summary"]["union_second_only_candidates"] == 0
    assert r["summary"]["candidates_total"] == 1
    assert r["summary"]["second_model_used"] is True  # A4 ran, no union extra added
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert r["triage"]["queue"] == []


# ---------------------------------------------------------------------------
# 4. BUG-1 (fixed): string "false"/"0"/"off" config flags no longer enable features
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("flag", ["false", "0", "off", "no"])
def test_string_false_a4_candidate_union_stays_off(flag):
    r = gate_fact_candidates(
        _clean_reagent_guard(), _second_with_spill(), cfg={"enabled": True, "a4_candidate_union": flag}
    )
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    assert "candidate_union" not in r and "union_second_only_candidates" not in r["summary"]
    assert r["candidates"][0]["decision"] == D_REENTRY and r["candidates"][0]["a4_status"] == "agree"
    assert r["summary"]["confirmed_findings"] == 0
    assert r["triage"]["queue"] == []


@pytest.mark.parametrize("flag", ["false", "0", "off"])
def test_string_false_a4_enabled_does_not_run_a4(flag):
    primary = _clean_reagent_guard()
    second = copy.deepcopy(primary)
    second["class_checks"]["reagent_management"]["state"] = "checked_not_found"
    r = gate_fact_candidates(primary, second, cfg={"enabled": True, "a4_enabled": flag})
    cand = r["candidates"][0]
    assert cand["decision"] == D_REENTRY
    assert cand["a4_status"] == ""
    assert cand["reasons"] == []
    assert r["summary"]["second_model_used"] is False
    assert r["summary"]["human_review"] == 0 and r["triage"]["queue"] == []


def test_boolean_false_flags_disable_a4_and_union_as_documented():
    # Control for BUG-1: real booleans behave as documented.
    primary = _clean_reagent_guard()
    second = _second_with_spill()
    second["class_checks"]["reagent_management"]["state"] = "checked_not_found"
    r = gate_fact_candidates(primary, second, cfg={"enabled": True, "a4_enabled": False})
    cand = r["candidates"][0]
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    assert cand["decision"] == D_REENTRY and cand["a4_status"] == ""
    assert "a4_divergence" not in cand["reasons"]
    assert r["summary"]["second_model_used"] is False
    assert r["summary"]["confirmed_findings"] == 0


# ---------------------------------------------------------------------------
# 5. Second-only candidate safety: leak -> blocked; weak signals -> human_review
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("cfg", [UNION, UNION_NO_A4], ids=["a4-on", "a4-off"])
def test_union_second_only_with_conclusion_leak_is_blocked_not_queued(cfg):
    primary = _clean_reagent_guard()
    second = _second_with_spill()
    second["violations"] = {"conclusion_field_leak": 1}
    second["needs_human_review"] = True

    r = gate_fact_candidates(primary, second, cfg=cfg)
    by_type = {c["risk_type"]: c for c in r["candidates"]}

    # Primary is gated only by the primary guard: second's leaks do not taint it.
    prim = by_type["reagent_management"]
    assert prim["decision"] == D_REENTRY
    assert prim["guard_violations"] == [] and prim["confirmed"] is False

    spill = by_type["spill_or_obstruction"]
    assert spill["decision"] == D_BLOCKED
    assert spill["confirmed"] is False and spill["verification_required"] is True
    assert spill["tier_hint"] == "quarantine"
    assert spill["candidate_origin"] == "second_only"
    assert spill["source_guard"] == "second"
    assert "guard_violations:conclusion_field_leak" in spill["reasons"]
    assert spill["guard_violations"] == ["conclusion_field_leak"]
    assert "guard_needs_human_review" in spill["reasons"]
    assert r["summary"]["blocked"] == 1 and r["summary"]["human_review"] == 0
    assert r["summary"]["by_decision"] == {D_REENTRY: 1, D_BLOCKED: 1}
    assert r["summary"]["candidates_total"] == 2
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert r["invariants"]["inputs_modified"] is False
    assert all(c["confirmed"] is False for c in r["candidates"])
    # blocked candidates are quarantined, never placed in the human triage queue
    assert r["triage"]["queue"] == []


@pytest.mark.parametrize(
    "case,expected",
    [
        ("weak_evidence", ("weak_evidence",)),
        ("unsupported_properties", ("unsupported_properties", "weak_evidence")),
        ("evidence_missing", ("evidence_missing", "weak_evidence")),
        ("binding_missing", ("binding_missing",)),
        ("state_unable", ("state_unable_to_check",)),
        ("basis_missing", ("candidate_basis_missing:spill_or_obstruction_fact",)),
        ("guard_violations", ("guard_violations:evidence_missing",)),
        ("guard_needs_human_review", ("guard_needs_human_review",)),
        ("weak_and_violations", ("weak_evidence", "guard_violations:candidate_weak_evidence")),
    ],
)
def test_union_second_only_weak_signals_route_to_human_review_with_own_guard(case, expected):
    primary = _clean_reagent_guard()
    second = _second_with_spill()
    spill_obj = _spill_obj(second)
    spill_cell = second["class_checks"]["spill_or_obstruction"]
    if case == "weak_evidence":
        spill_cell["weak_evidence"] = True
        spill_cell["object_ids"] = ["spill1"]
        second["needs_human_review"] = True
    elif case == "unsupported_properties":
        spill_obj["unsupported_properties"] = ["flag:liq"]
        spill_cell["weak_evidence"] = True
        spill_cell["object_ids"] = ["spill1"]
        second["needs_human_review"] = True
    elif case == "evidence_missing":
        spill_obj["evidence_missing"] = True
        spill_cell["weak_evidence"] = True
        spill_cell["object_ids"] = ["spill1"]
        second["needs_human_review"] = True
    elif case == "binding_missing":
        second["class_checks"]["spill_or_obstruction"] = _cell(
            "spill_or_obstruction", binding_missing=True, valid_object_ids=[]
        )
        second["needs_human_review"] = True
    elif case == "state_unable":
        second["class_checks"]["spill_or_obstruction"] = _cell(
            "spill_or_obstruction", state="unable_to_check", valid_object_ids=[]
        )
        second["needs_human_review"] = True
    elif case == "basis_missing":
        spill_obj.update(flags=[], category="glassware", evidence="实验台上有透明器皿")
    elif case == "guard_violations":
        second["violations"] = {"evidence_missing": 2}
        second["needs_human_review"] = True
    elif case == "guard_needs_human_review":
        second["needs_human_review"] = True
    elif case == "weak_and_violations":
        spill_cell["weak_evidence"] = True
        spill_cell["object_ids"] = ["spill1"]
        second["violations"] = {"candidate_weak_evidence": 1}
        second["needs_human_review"] = True
    else:  # pragma: no cover - guards against typo in parametrization
        raise AssertionError(f"unknown case {case}")
    before_primary, before_second = copy.deepcopy(primary), copy.deepcopy(second)

    r = gate_fact_candidates(primary, second, cfg=UNION)
    by_type = {c["risk_type"]: c for c in r["candidates"]}

    assert by_type["reagent_management"]["decision"] == D_REENTRY
    spill = by_type["spill_or_obstruction"]
    assert spill["decision"] == D_HUMAN, (case, spill)
    assert spill["confirmed"] is False and spill["verification_required"] is True
    assert spill["tier_hint"] == "tier3"
    assert spill["candidate_origin"] == "second_only"
    assert spill["source_guard"] == "second"
    for reason in expected:
        assert reason in spill["reasons"], (case, reason, spill["reasons"])
    # origin signal must always be present: A4 divergence (differ/only_b) or unverified
    assert any(x in spill["reasons"] for x in ("a4_divergence", "second_source_only_unverified"))
    # The second-only candidate is in triage, flagged for human review, never confirmed.
    queued = {q["risk_type"]: q for q in r["triage"]["queue"]}
    assert "spill_or_obstruction" in queued, (case, r["triage"])
    assert queued["spill_or_obstruction"]["needs_human_review"] is True
    assert r["summary"]["human_review"] == 1
    assert r["summary"]["rule_reentry_required"] == 1
    assert r["summary"]["candidates_total"] == 2
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert all(c["confirmed"] is False for c in r["candidates"])
    assert primary == before_primary and second == before_second


def test_union_second_only_clean_strong_would_humanize_even_when_a4_agrees():
    # Adversarial: primary class_checks already says spill candidate_objects but
    # primary risk_candidates omits spill (inconsistent guard); second-only spill
    # has a clean strong basis. A4 sees "agree" yet union still may not reenter it.
    primary = _clean_reagent_guard()
    primary["class_checks"]["spill_or_obstruction"] = _cell(
        "spill_or_obstruction", valid_object_ids=["o1"]
    )
    second = _second_with_spill()
    assert _a4_divergence(primary, second).get("spill_or_obstruction") == "agree"

    r = gate_fact_candidates(primary, second, cfg=UNION)
    spill = next(c for c in r["candidates"] if c["risk_type"] == "spill_or_obstruction")

    assert spill["decision"] == D_HUMAN
    assert spill["a4_status"] == "agree"
    assert "a4_divergence" not in spill["reasons"]
    assert "second_source_only_unverified" in spill["reasons"]
    assert spill["candidate_origin"] == "second_only" and spill["source_guard"] == "second"
    assert spill["confirmed"] is False
    assert "spill_or_obstruction" in [q["risk_type"] for q in r["triage"]["queue"]]
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    # the agreeing primary candidate itself remains a non-confirmed reentry candidate
    prim = next(c for c in r["candidates"] if c["risk_type"] == "reagent_management")
    assert prim["decision"] == D_REENTRY and prim["confirmed"] is False


def test_union_second_only_with_a4_disabled_is_human_unverified_never_reentry():
    primary = _clean_reagent_guard()
    second = _second_with_spill()

    r = gate_fact_candidates(primary, second, cfg=UNION_NO_A4)
    by_type = {c["risk_type"]: c for c in r["candidates"]}

    prim = by_type["reagent_management"]
    assert prim["decision"] == D_REENTRY
    assert prim["a4_status"] == "" and prim["reasons"] == []

    spill = by_type["spill_or_obstruction"]
    assert spill["decision"] == D_HUMAN
    assert spill["a4_status"] == ""
    assert "a4_divergence" not in spill["reasons"]
    assert "second_source_only_unverified" in spill["reasons"]
    assert spill["candidate_origin"] == "second_only" and spill["source_guard"] == "second"
    assert spill["confirmed"] is False and spill["tier_hint"] == "tier3"
    assert [c["risk_type"] for c in r["candidates"]] == [
        "reagent_management",
        "spill_or_obstruction",
    ]
    assert r["summary"]["union_second_only_candidates"] == 1
    assert r["summary"]["second_model_used"] is True  # union surfaced it without A4
    assert r["summary"]["human_review"] == 1 and r["summary"]["rule_reentry_required"] == 1
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert [q["risk_type"] for q in r["triage"]["queue"]] == ["spill_or_obstruction"]
    assert r["triage"]["ranks"] == [1]
    assert r["triage"]["source"] == "a8" and r["triage"]["enabled"] is True


def test_union_second_only_with_a4_unavailable_import_stays_human_unverified(monkeypatch):
    monkeypatch.setitem(sys.modules, "claim_disagreement", None)
    r = gate_fact_candidates(_clean_reagent_guard(), _second_with_spill(), cfg=UNION)
    by_type = {c["risk_type"]: c for c in r["candidates"]}

    prim = by_type["reagent_management"]
    assert prim["decision"] == D_REENTRY and prim["a4_status"] == ""
    spill = by_type["spill_or_obstruction"]
    assert spill["decision"] == D_HUMAN
    assert spill["a4_status"] == ""
    assert "second_source_only_unverified" in spill["reasons"]
    assert "a4_divergence" not in spill["reasons"]
    assert spill["confirmed"] is False
    assert "spill_or_obstruction" in [q["risk_type"] for q in r["triage"]["queue"]]
    assert any("A4 unavailable/empty" in n for n in r["notes"]), r["notes"]
    assert r["summary"]["second_model_used"] is True  # union extra did use second guard
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False


def test_a4_exception_degrades_to_no_signal_and_second_only_stays_human(monkeypatch):
    import claim_disagreement

    monkeypatch.setattr(
        claim_disagreement, "from_facts_v2", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("a4 boom"))
    )
    r = gate_fact_candidates(_clean_reagent_guard(), _second_with_spill(), cfg=UNION)
    by_type = {c["risk_type"]: c for c in r["candidates"]}

    assert by_type["reagent_management"]["decision"] == D_REENTRY
    spill = by_type["spill_or_obstruction"]
    assert spill["decision"] == D_HUMAN
    assert spill["a4_status"] == ""
    assert "second_source_only_unverified" in spill["reasons"]
    assert spill["confirmed"] is False
    assert any("A4 unavailable/empty" in n for n in r["notes"]), r["notes"]
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert "spill_or_obstruction" in [q["risk_type"] for q in r["triage"]["queue"]]


# ---------------------------------------------------------------------------
# 6. A4 enabled/disabled semantics on primary candidates; union off hides extras
# ---------------------------------------------------------------------------
def test_a4_enabled_false_ignores_second_divergence_on_primary_candidate():
    primary = _clean_reagent_guard()
    second = copy.deepcopy(primary)
    second["class_checks"]["reagent_management"]["state"] = "checked_not_found"

    off = gate_fact_candidates(primary, second, cfg={"enabled": True, "a4_enabled": False})
    cand = off["candidates"][0]
    assert cand["decision"] == D_REENTRY
    assert cand["a4_status"] == ""
    assert "a4_divergence" not in cand["reasons"]
    assert off["summary"]["second_model_used"] is False
    assert off["summary"]["confirmed_findings"] == 0

    on = gate_fact_candidates(primary, second, cfg=ON)
    cand_on = on["candidates"][0]
    assert cand_on["decision"] == D_HUMAN
    assert cand_on["a4_status"] in {"differ", "only_a", "only_b", "missing"}
    assert "a4_divergence" in cand_on["reasons"]


def test_a4_divergence_with_union_off_still_humanizes_primary_only_and_hides_spill():
    primary = _clean_reagent_guard()
    second = _second_with_spill()
    second["class_checks"]["reagent_management"]["state"] = "checked_not_found"

    r = gate_fact_candidates(primary, second, cfg=ON)
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    cand = r["candidates"][0]
    assert cand["decision"] == D_HUMAN
    assert cand["a4_status"] == "differ"
    assert "a4_divergence" in cand["reasons"]
    assert cand["candidate_origin"] == "primary" and cand["source_guard"] == "primary"
    assert cand["confirmed"] is False
    assert "spill_or_obstruction" not in [q["risk_type"] for q in r["triage"]["queue"]]
    assert [q["risk_type"] for q in r["triage"]["queue"]] == ["reagent_management"]
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False


# ---------------------------------------------------------------------------
# 7. Inputs are never mutated; repeated calls are deterministic/pure
# ---------------------------------------------------------------------------
def test_inputs_are_never_modified_and_calls_are_stable():
    leak_second = _second_with_spill()
    leak_second["violations"] = {"conclusion_field_leak": 1}
    leak_second["needs_human_review"] = True
    weak_second = _second_with_spill()
    weak_second["class_checks"]["spill_or_obstruction"]["weak_evidence"] = True
    weak_second["needs_human_review"] = True
    divergent = _second_with_spill()
    divergent["class_checks"]["reagent_management"]["state"] = "checked_not_found"
    diverse = _second_with_spill()
    diverse["inventory"] = [
        _obj("s9", label="illegible", evidence="标签字迹模糊，瓶内有液体"),
        _obj("s10", label="absent", evidence="瓶身没有任何标签"),
    ] + [o for o in diverse["inventory"] if o["id"] == "spill1"]
    diverse["class_checks"]["reagent_management"] = _cell(
        "reagent_management", valid_object_ids=["s9", "s10"]
    )
    diverse["class_checks"]["spill_or_obstruction"] = _cell(
        "spill_or_obstruction", valid_object_ids=["spill1"]
    )
    cases = [
        ("union_agree", _clean_reagent_guard(), _second_with_spill(), UNION),
        ("union_leak", _clean_reagent_guard(), leak_second, UNION),
        ("union_weak", _clean_reagent_guard(), weak_second, UNION_NO_A4),
        ("union_divergent", _clean_reagent_guard(), divergent, UNION),
        ("union_off_divergent", _clean_reagent_guard(), divergent, ON),
        ("union_different_inventory", _clean_reagent_guard(), diverse, UNION),
        ("invalid_second", _clean_reagent_guard(), _guard(status="parse_failed"), UNION),
        ("invalid_primary", _guard(status="truncated"), _second_with_spill(), UNION),
    ]
    for name, primary, second, cfg in cases:
        p0, s0, c0 = copy.deepcopy(primary), copy.deepcopy(second), copy.deepcopy(cfg)
        r1 = gate_fact_candidates(primary, second, cfg=cfg)
        r2 = gate_fact_candidates(primary, second, cfg=cfg)
        assert primary == p0, name
        assert second == s0, name
        assert cfg == c0, name
        assert r1 == r2, name
        # Mutating the response must never reach back into either input guard.
        if r1["candidates"]:
            r1["candidates"][0]["reasons"].append("mutated-by-caller")
            r1["candidates"][0]["guard_violations"].append("mutated")
            r1["candidates"][0]["confirmed"] = True
            r1["candidates"][0]["decision"] = "confirmed"
        r1["summary"]["by_decision"]["bogus"] = 99
        r1["triage"]["queue"].append({"risk_type": "bogus"})
        r1["notes"].append("caller note")
        assert primary == p0 and second == s0, name
        assert gate_fact_candidates(primary, second, cfg=cfg) == r2, name


def test_a4_divergence_helper_is_pure_and_maps_only_cls_slots():
    primary = _clean_reagent_guard()
    second = _second_with_spill()
    second["class_checks"]["reagent_management"]["state"] = "checked_not_found"
    before_p, before_s = copy.deepcopy(primary), copy.deepcopy(second)

    d = _a4_divergence(primary, second)
    assert d.get("reagent_management") == "differ"
    assert d.get("spill_or_obstruction") in {"only_b", "differ"}
    assert all(not key.startswith("obj:") for key in d)
    assert set(d) <= set(ALL_TYPES)
    assert primary == before_p and second == before_s

    # Different inventory object ids must not create false divergence for a
    # primary candidate whose cls state is identical in both guards.
    twin = copy.deepcopy(primary)
    twin["inventory"] = [
        _obj("x1", label="illegible", evidence="标签模糊，瓶内有液体"),
        _obj("x2", label="illegible", evidence="标签模糊，瓶内有液体"),
    ]
    twin["class_checks"]["reagent_management"]["valid_object_ids"] = ["x1", "x2"]
    assert _a4_divergence(primary, twin).get("reagent_management") == "agree"

    for bad in (None, "", 123, [], "not-a-mapping"):
        assert _a4_divergence(primary, bad) == {}
        assert primary == before_p


# ---------------------------------------------------------------------------
# 8. Field contract: order, origin/source_guard/a4_status, summary, triage queue
# ---------------------------------------------------------------------------
def _multi_primary():
    inv = [
        _obj("o1", label="illegible", evidence="瓶身标签字迹模糊，瓶内有液体"),
        _obj("o2", label="illegible", evidence="标签字迹模糊，瓶内有液体"),
    ]
    cls = {rt: _cell(rt, state="checked_not_found") for rt in ALL_TYPES}
    cls["reagent_management"] = _cell("reagent_management", valid_object_ids=["o1", "o2"])
    # ppe_missing binds to liquid containers only -> basis missing (no person/PPE fact)
    cls["ppe_missing"] = _cell("ppe_missing", valid_object_ids=["o1"])
    return _guard(
        inv=inv,
        cls=cls,
        rc=["reagent_management", "ppe_missing"],
        nhr=False,
        viol={},
    )


def _multi_second():
    inv = [
        _obj("s1", label="illegible", evidence="瓶身标签字迹模糊，瓶内有液体"),
        _obj("s2", label="illegible", evidence="标签字迹模糊，瓶内有液体"),
        _obj("s3", category="person", flags=[], evidence="人物未戴护目镜和手套"),
        _obj("s4", category="food_drink", flags=[], evidence="实验台上放着饮料瓶"),
        _obj("s5", category="spill_or_mark", flags=["liq"], evidence="地面有液体洒漏痕迹"),
        _obj("s6", flags=["heat"], category="heat_source", evidence="点燃的火焰正在加热"),
        _obj("s7", flags=["comb"], category="paper_textile", evidence="旁边堆放纸巾可燃物"),
    ]
    cls = {
        "reagent_management": _cell("reagent_management", valid_object_ids=["s1", "s2"]),
        "ppe_missing": _cell("ppe_missing", valid_object_ids=["s3"]),
        "food_or_drink": _cell("food_or_drink", valid_object_ids=["s4"]),
        "spill_or_obstruction": _cell("spill_or_obstruction", valid_object_ids=["s5"]),
        "flammable_near_heat": _cell("flammable_near_heat", valid_object_ids=["s6", "s7"]),
        "packaging_damage": _cell("packaging_damage", state="checked_not_found"),
    }
    return _guard(
        inv=inv,
        cls=cls,
        # second order is deliberately not sorted and overlaps primary types
        rc=[
            "food_or_drink",
            "spill_or_obstruction",
            "reagent_management",
            "flammable_near_heat",
            "ppe_missing",
        ],
        nhr=False,
        viol={},
    )


def test_union_multi_type_order_origin_source_a4_status_and_triage_queue():
    primary, second = _multi_primary(), _multi_second()
    before_p, before_s = copy.deepcopy(primary), copy.deepcopy(second)

    r = gate_fact_candidates(primary, second, cfg=UNION)

    # primary order first, then second-only types in second order, no overlap dup
    assert [c["risk_type"] for c in r["candidates"]] == [
        "reagent_management",
        "ppe_missing",
        "food_or_drink",
        "spill_or_obstruction",
        "flammable_near_heat",
    ]
    by_type = {c["risk_type"]: c for c in r["candidates"]}

    prim_reagent = by_type["reagent_management"]
    assert prim_reagent["decision"] == D_REENTRY
    assert prim_reagent["candidate_origin"] == "primary"
    assert prim_reagent["source_guard"] == "primary"
    assert prim_reagent["a4_status"] == "agree"
    assert prim_reagent["reasons"] == []
    assert prim_reagent["tier_hint"] == "tier2"
    assert prim_reagent["confirmed"] is False and prim_reagent["verification_required"] is True
    assert prim_reagent["needs_human_review"] is False

    prim_ppe = by_type["ppe_missing"]
    assert prim_ppe["decision"] == D_HUMAN
    assert prim_ppe["candidate_origin"] == "primary"
    assert prim_ppe["source_guard"] == "primary"
    assert prim_ppe["a4_status"] == "agree"
    assert prim_ppe["reasons"] == ["candidate_basis_missing:ppe_person_or_ppe_fact"]
    assert prim_ppe["tier_hint"] == "tier3"
    assert prim_ppe["confirmed"] is False

    for rt in ("food_or_drink", "spill_or_obstruction", "flammable_near_heat"):
        extra = by_type[rt]
        assert extra["decision"] == D_HUMAN, (rt, extra)
        assert extra["candidate_origin"] == "second_only"
        assert extra["source_guard"] == "second"
        assert extra["a4_status"] == "differ"
        assert "a4_divergence" in extra["reasons"]
        assert extra["tier_hint"] == "tier3"
        assert extra["confirmed"] is False and extra["verification_required"] is True
        assert extra["guard_violations"] == []

    s = r["summary"]
    assert s["candidates_total"] == 5 == len(r["candidates"])
    assert s["union_second_only_candidates"] == 3
    assert s["second_model_used"] is True
    assert s["by_decision"] == {D_REENTRY: 1, D_HUMAN: 4}
    assert sum(s["by_decision"].values()) == s["candidates_total"]
    assert s["human_review"] == 4 and s["rule_reentry_required"] == 1 and s["blocked"] == 0
    assert s["by_risk_type"] == {
        "reagent_management": 1,
        "ppe_missing": 1,
        "food_or_drink": 1,
        "spill_or_obstruction": 1,
        "flammable_near_heat": 1,
    }
    assert s["by_reason"] == {
        "candidate_basis_missing:ppe_person_or_ppe_fact": 1,
        "a4_divergence": 3,
    }
    assert s["confirmed_findings"] == 0
    assert r["invariants"] == {
        "confirmed_emitted": False,
        "confirmed_downgraded": 0,
        "inputs_modified": False,
    }
    assert all(c["confirmed"] is False for c in r["candidates"])

    tri = r["triage"]
    assert tri["source"] == "a8" and tri["enabled"] is True
    assert tri["ranks"] == [1, 2, 3, 4]
    assert {q["risk_type"] for q in tri["queue"]} == {
        "ppe_missing",
        "food_or_drink",
        "spill_or_obstruction",
        "flammable_near_heat",
    }
    assert len(tri["queue"]) == 4
    assert all(q["needs_human_review"] is True for q in tri["queue"])
    assert all(q["status"] == "uncertain" for q in tri["queue"])
    assert "reagent_management" not in {q["risk_type"] for q in tri["queue"]}
    assert primary == before_p and second == before_s


def test_union_triage_off_or_route_off_keeps_decisions_safe():
    cfg = {"enabled": True, "a4_candidate_union": True, "a5_enabled": False, "a8_enabled": False}
    r = gate_fact_candidates(_clean_reagent_guard(), _second_with_spill(), cfg=cfg)
    by_type = {c["risk_type"]: c for c in r["candidates"]}
    assert by_type["reagent_management"]["decision"] == D_REENTRY
    assert by_type["spill_or_obstruction"]["decision"] == D_HUMAN
    assert r["triage"] == {"source": "off", "enabled": False, "queue": [], "ranks": []}
    assert r["route"] == {"source": "off", "tiers": [], "reason_codes": []}
    assert r["summary"]["human_review"] == 1
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False


# ---------------------------------------------------------------------------
# 9. Two guards disagreeing can never emit a confirmed finding
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "cfg",
    [
        ON,
        UNION,
        UNION_NO_A4,
        {
            "enabled": True,
            "a4_candidate_union": True,
            "a5_enabled": False,
            "a8_enabled": False,
        },
    ],
    ids=["union-off-a4-on", "union-on-a4-on", "union-on-a4-off", "union-on-a5-a8-off"],
)
def test_two_guards_disagree_confirmed_is_always_zero(cfg):
    primary = _clean_reagent_guard()
    second = _second_with_spill()
    second["class_checks"]["reagent_management"]["state"] = "checked_not_found"

    r = gate_fact_candidates(primary, second, cfg=cfg)

    assert r["decision"] == D_DONE
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert r["invariants"]["confirmed_downgraded"] == 0
    assert r["invariants"]["inputs_modified"] is False
    assert all(c["confirmed"] is False for c in r["candidates"])
    assert all(c["verification_required"] is True for c in r["candidates"])
    assert all(c["decision"] in CANDIDATE_DECISIONS for c in r["candidates"])
    assert all(c["decision"] != "confirmed" for c in r["candidates"])
    assert r["summary"]["candidates_total"] == len(r["candidates"])
    assert sum(r["summary"]["by_decision"].values()) == len(r["candidates"])
    assert r["summary"]["human_review"] >= 1
    assert r["summary"]["blocked"] == 0
    risk_types = [c["risk_type"] for c in r["candidates"]]
    assert risk_types[0] == "reagent_management"
    if cfg.get("a4_candidate_union") is True:
        assert "spill_or_obstruction" in risk_types
        spill = next(c for c in r["candidates"] if c["risk_type"] == "spill_or_obstruction")
        assert spill["decision"] == D_HUMAN and spill["candidate_origin"] == "second_only"
        assert spill["source_guard"] == "second"
    else:
        assert risk_types == ["reagent_management"]


def test_confirmed_zero_invariant_across_union_matrix():
    leak_second = _second_with_spill()
    leak_second["violations"] = {"conclusion_field_leak": 1}
    leak_second["needs_human_review"] = True
    weak_second = _second_with_spill()
    weak_second["class_checks"]["spill_or_obstruction"]["weak_evidence"] = True
    weak_second["needs_human_review"] = True
    bad_second = _second_with_spill()
    bad_second["status"] = "parse_failed"
    cases = [
        ("agree_union_on", _clean_reagent_guard(), _second_with_spill(), UNION),
        ("agree_union_off", _clean_reagent_guard(), copy.deepcopy(_clean_reagent_guard()), ON),
        ("weak_second_only_union", _clean_reagent_guard(), weak_second, UNION),
        ("weak_second_only_union_no_a4", _clean_reagent_guard(), weak_second, UNION_NO_A4),
        ("leak_second_only_union", _clean_reagent_guard(), leak_second, UNION),
        ("bad_second_union", _clean_reagent_guard(), bad_second, UNION),
        ("bad_primary_good_second_union", _guard(status="truncated"), _second_with_spill(), UNION),
        ("empty_primary_union", _guard(status="ok", rc=[]), _second_with_spill(), UNION),
    ]
    for name, primary, second, cfg in cases:
        r = gate_fact_candidates(copy.deepcopy(primary), copy.deepcopy(second), cfg=copy.deepcopy(cfg))
        assert r["summary"]["confirmed_findings"] == 0, name
        assert r["invariants"]["confirmed_emitted"] is False, name
        assert r["invariants"]["confirmed_downgraded"] == 0, name
        assert r["invariants"]["inputs_modified"] is False, name
        assert all(c["confirmed"] is False for c in r["candidates"]), name
        assert all(c["verification_required"] is True for c in r["candidates"]), name
        assert all(c["decision"] in CANDIDATE_DECISIONS for c in r["candidates"]), name
        assert all(c["decision"] != "confirmed" for c in r["candidates"]), name
        if r["candidates"]:
            assert sum(r["summary"]["by_decision"].values()) == len(r["candidates"]), name
            assert r["summary"]["candidates_total"] == len(r["candidates"]), name
        else:
            # Primary invalid -> abstain is counted in by_decision, but has no candidates.
            assert r["decision"] == D_ABSTAIN and r["summary"]["by_decision"] == {D_ABSTAIN: 1}, name
            assert r["summary"]["candidates_total"] == 0, name


# ---------------------------------------------------------------------------
# 10. _enforce (defence-in-depth invariant) direct boundary tests (BUG-4 fixed)
# ---------------------------------------------------------------------------
def _enforce_out():
    return {
        "candidates": [
            {
                "risk_type": "reagent_management",
                "decision": "confirmed",
                "confirmed": True,
                "reasons": [],
                "tier_hint": "tier2",
                "verification_required": True,
            },
            {
                "risk_type": "spill_or_obstruction",
                "decision": D_REENTRY,
                "confirmed": True,
                "reasons": [],
                "tier_hint": "tier2",
                "verification_required": True,
            },
        ],
        "summary": {
            "confirmed_findings": 2,
            "by_decision": {"confirmed": 1, D_REENTRY: 1},
            "human_review": 0,
            "rule_reentry_required": 1,
            "blocked": 0,
            "candidates_total": 2,
        },
        "invariants": {"confirmed_emitted": False, "inputs_modified": False},
        "triage": {"source": "a8", "enabled": True, "queue": [], "ranks": []},
        "route": {"source": "a5", "tiers": [], "reason_codes": []},
    }


def _single_candidate_out(**overrides):
    cand = {
        "risk_type": "spill_or_obstruction",
        "decision": D_REENTRY,
        "confirmed": False,
        "reasons": [],
        "tier_hint": "tier2",
        "verification_required": True,
    }
    cand.update(overrides)
    return {
        "candidates": [cand],
        "summary": {
            "confirmed_findings": 0,
            "by_decision": {cand.get("decision"): 1},
            "human_review": 0,
            "rule_reentry_required": 1,
            "blocked": 0,
            "candidates_total": 1,
        },
        "invariants": {"confirmed_emitted": False, "inputs_modified": False},
        "triage": {"source": "a8", "enabled": True, "queue": [], "ranks": []},
        "route": {"source": "a5", "tiers": [], "reason_codes": []},
    }


def test_enforce_downgrades_forbidden_decision_and_literal_true_confirmed():
    out = _enforce_out()
    _enforce(out)
    for cand in out["candidates"]:
        assert cand["decision"] == D_HUMAN
        assert cand["confirmed"] is False
        assert "confirmed_blocked_by_invariant" in cand["reasons"]
        assert cand["tier_hint"] == "tier3"
        assert cand["needs_human_review"] is True
        assert cand["verification_required"] is True
    assert out["summary"]["confirmed_findings"] == 0
    assert all(c["confirmed"] is False for c in out["candidates"])
    assert "confirmed" not in {c["decision"] for c in out["candidates"]}
    assert out["invariants"]["confirmed_emitted"] is False
    assert out["invariants"]["confirmed_downgraded"] == 2
    assert out["invariants"]["inputs_modified"] is False
    assert out["summary"]["confirmed_findings"] == 0
    # BUG-4b fix: summary accounting is rebuilt from the final candidates.
    s = out["summary"]
    assert s["by_decision"] == {D_HUMAN: 2}
    assert s["human_review"] == 2 and s["rule_reentry_required"] == 0 and s["blocked"] == 0
    assert s["candidates_total"] == 2
    assert s["by_risk_type"] == {"reagent_management": 1, "spill_or_obstruction": 1}
    assert s["by_reason"] == {"confirmed_blocked_by_invariant": 2}


def test_enforce_is_idempotent_and_accumulates_downgraded_only_once():
    out = _enforce_out()
    _enforce(out)
    after_first = copy.deepcopy(out)
    assert out["invariants"]["confirmed_downgraded"] == 2
    assert out["invariants"]["confirmed_emitted"] is False
    assert all(c["reasons"].count("confirmed_blocked_by_invariant") == 1 for c in out["candidates"])

    _enforce(out)
    assert out == after_first  # second call: no duplicate reason, no counter drift
    assert out["invariants"]["confirmed_downgraded"] == 2
    assert out["invariants"]["confirmed_emitted"] is False

    _enforce(out)
    assert out == after_first
    assert all(c["reasons"].count("confirmed_blocked_by_invariant") == 1 for c in out["candidates"])

    # Also idempotent when the out dict already carries a previous downgrade count.
    out2 = _enforce_out()
    out2["invariants"]["confirmed_downgraded"] = 5
    _enforce(out2)
    assert out2["invariants"]["confirmed_downgraded"] == 7
    after2 = copy.deepcopy(out2)
    _enforce(out2)
    assert out2 == after2 and out2["invariants"]["confirmed_downgraded"] == 7


def test_enforce_downgrades_truthy_confirmed_and_strips_forbidden_fields():
    out = _single_candidate_out(
        decision=D_REENTRY, confirmed=1, verdict="confirmed", reasons=[]
    )
    _enforce(out)
    cand = out["candidates"][0]
    assert cand["decision"] == D_HUMAN
    assert cand["confirmed"] is False
    assert "verdict" not in cand
    assert "confirmed_blocked_by_invariant" in cand["reasons"]
    assert cand["tier_hint"] == "tier3" and cand["needs_human_review"] is True
    assert out["summary"]["confirmed_findings"] == 0
    assert out["summary"]["by_decision"] == {D_HUMAN: 1}
    assert out["summary"]["human_review"] == 1
    assert out["summary"]["rule_reentry_required"] == 0
    assert out["invariants"]["confirmed_emitted"] is False
    assert out["invariants"]["confirmed_downgraded"] == 1
    # The "confirmed" key must remain literal False (not truthy), and calling
    # enforcement again must not change anything.
    assert "confirmed" in cand and cand["confirmed"] is False
    after = copy.deepcopy(out)
    _enforce(out)
    assert out == after
    assert out["invariants"]["confirmed_downgraded"] == 1


@pytest.mark.parametrize(
    "bad_value",
    [True, 1, 0, "false", "true", None, "confirmed"],
    ids=["true", "int1", "int0", "str-false", "str-true", "none", "confirmed"],
)
def test_enforce_downgrades_any_non_false_confirmed_value(bad_value):
    out = _single_candidate_out(confirmed=bad_value)
    _enforce(out)
    cand = out["candidates"][0]
    assert cand["decision"] == D_HUMAN
    assert cand["confirmed"] is False
    assert "confirmed_blocked_by_invariant" in cand["reasons"]
    assert out["invariants"]["confirmed_emitted"] is False
    assert out["invariants"]["confirmed_downgraded"] == 1
    assert out["summary"]["confirmed_findings"] == 0
    assert out["summary"]["by_decision"] == {D_HUMAN: 1}
    assert out["summary"]["human_review"] == 1
    assert out["summary"]["rule_reentry_required"] == 0


@pytest.mark.parametrize(
    "field,value",
    [
        ("verdict", "confirmed"),
        ("verdict", True),
        ("verdict", None),
        ("confirm", True),
        ("confirm", False),
        ("is_risk", True),
        ("is_risk", 0),
        ("Confirm", False),
    ],
    ids=["verdict-str", "verdict-true", "verdict-none", "confirm-true", "confirm-false", "is_risk-true", "is_risk-0", "Confirm-alias"],
)
def test_enforce_strips_forbidden_conclusion_fields(field, value):
    out = _single_candidate_out(**{field: value})
    _enforce(out)
    cand = out["candidates"][0]
    assert cand["decision"] == D_HUMAN
    assert cand["confirmed"] is False
    assert field not in cand
    assert "confirmed_blocked_by_invariant" in cand["reasons"]
    assert out["invariants"]["confirmed_emitted"] is False
    assert out["invariants"]["confirmed_downgraded"] == 1
    assert out["summary"]["by_decision"] == {D_HUMAN: 1}
    assert out["summary"]["human_review"] == 1


@pytest.mark.parametrize(
    "decision", ["confirmed", "confirm", "is_risk", "verdict", "bogus", None]
)
def test_enforce_downgrades_forbidden_or_unknown_decision_value(decision):
    out = _single_candidate_out(decision=decision)
    _enforce(out)
    cand = out["candidates"][0]
    assert cand["decision"] == D_HUMAN
    assert cand["confirmed"] is False
    assert "confirmed_blocked_by_invariant" in cand["reasons"]
    assert out["invariants"]["confirmed_downgraded"] == 1
    assert out["summary"]["by_decision"] == {D_HUMAN: 1}
    assert out["summary"]["human_review"] == 1
    assert out["summary"]["confirmed_findings"] == 0


def test_enforce_leaves_clean_candidate_and_reentry_untouched_with_zero_counts():
    out = _single_candidate_out()
    before_cand = copy.deepcopy(out["candidates"][0])
    _enforce(out)
    assert out["candidates"][0] == before_cand
    assert out["invariants"]["confirmed_emitted"] is False
    assert out["invariants"]["confirmed_downgraded"] == 0
    assert out["invariants"]["inputs_modified"] is False
    assert out["summary"]["by_decision"] == {D_REENTRY: 1}
    assert out["summary"]["rule_reentry_required"] == 1
    assert out["summary"]["human_review"] == 0 and out["summary"]["blocked"] == 0
    assert out["summary"]["by_risk_type"] == {"spill_or_obstruction": 1}
    assert out["summary"]["by_reason"] == {}


def test_enforce_no_candidates_preserves_non_candidate_summary_and_is_idempotent():
    out = {
        "candidates": [],
        "summary": {
            "confirmed_findings": 0,
            "by_decision": {D_ABSTAIN: 1},
            "human_review": 0,
            "rule_reentry_required": 0,
            "blocked": 0,
            "candidates_total": 0,
        },
        "invariants": {
            "confirmed_emitted": True,
            "confirmed_downgraded": 0,
            "inputs_modified": False,
        },
    }
    _enforce(out)
    assert out["summary"]["by_decision"] == {D_ABSTAIN: 1}
    assert out["summary"]["confirmed_findings"] == 0
    assert out["invariants"]["confirmed_emitted"] is False
    assert out["invariants"]["confirmed_downgraded"] == 0
    after = copy.deepcopy(out)
    _enforce(out)
    assert out == after


def test_public_flow_enforces_before_route_triage_and_rebuilds_human_stubs(monkeypatch):
    # Simulate an upstream bug that smuggles a forbidden confirmed candidate into
    # the public path; the gateway must downgrade it BEFORE building stubs/route/
    # triage, so summary + A8 queue + A5 route all reflect both final human candidates.
    import fact_candidate_gateway as gateway_module

    original_enforce = gateway_module._enforce

    def injecting_enforce(out):
        target = next(c for c in out["candidates"] if c["risk_type"] == "reagent_management")
        target["decision"] = "confirmed"
        target["confirmed"] = True
        original_enforce(out)

    monkeypatch.setattr(gateway_module, "_enforce", injecting_enforce)
    r = gate_fact_candidates(_clean_reagent_guard(), _second_with_spill(), cfg=UNION)

    assert r["decision"] == D_DONE
    by_type = {c["risk_type"]: c for c in r["candidates"]}
    prim = by_type["reagent_management"]
    assert prim["decision"] == D_HUMAN and prim["confirmed"] is False
    assert "confirmed_blocked_by_invariant" in prim["reasons"]
    assert prim["tier_hint"] == "tier3"
    assert by_type["spill_or_obstruction"]["decision"] == D_HUMAN
    s = r["summary"]
    assert s["by_decision"] == {D_HUMAN: 2}
    assert s["human_review"] == 2 and s["rule_reentry_required"] == 0 and s["blocked"] == 0
    assert s["candidates_total"] == 2
    assert s["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert r["invariants"]["confirmed_downgraded"] == 1
    assert r["invariants"]["inputs_modified"] is False
    assert all(c["confirmed"] is False for c in r["candidates"])
    tri = r["triage"]
    assert tri["enabled"] is True and tri["source"] == "a8"
    assert tri["ranks"] == [1, 2]
    assert {q["risk_type"] for q in tri["queue"]} == {
        "reagent_management",
        "spill_or_obstruction",
    }
    assert all(q["needs_human_review"] is True for q in tri["queue"])
    assert r["route"]["source"] == "a5"
    assert r["route"]["human_review"] is True
    assert "tier3" in r["route"]["tiers"]


# ---------------------------------------------------------------------------
# 11. BUG-3 (fixed): malformed / duplicate risk_candidates are validated & deduped
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "bad",
    [
        "reagent_management",
        {"reagent_management": 1},
        {"reagent_management"},
        123,
        None,
        ["reagent_management", 123],
        ["reagent_management", None],
        ["reagent_management", "   "],
        ("reagent_management", {}),
    ],
    ids=[
        "string",
        "dict",
        "set",
        "int",
        "none",
        "list-int",
        "list-none",
        "list-blank",
        "tuple-dict",
    ],
)
def test_malformed_primary_risk_candidates_fails_closed(bad):
    primary = _clean_reagent_guard()
    primary["risk_candidates"] = bad
    second = _second_with_spill()
    before_primary = copy.deepcopy(primary)
    r = gate_fact_candidates(primary, second, cfg=UNION)
    assert r["decision"] == D_ABSTAIN
    assert r["guard_status"] == "ok"
    assert r["candidates"] == []
    assert r["summary"]["by_decision"] == {D_ABSTAIN: 1}
    assert r["summary"]["candidates_total"] == 0
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert r["invariants"]["confirmed_downgraded"] == 0
    assert r["triage"] == {"source": "off", "enabled": False, "queue": [], "ranks": []}
    assert r["route"] == {"source": "off", "tiers": [], "reason_codes": []}
    assert any("risk_candidates malformed" in n for n in r["notes"]), r["notes"]
    assert primary == before_primary


def test_valid_tuple_risk_candidates_accepted_and_deduped_in_order():
    primary = _clean_reagent_guard()
    primary["risk_candidates"] = ("reagent_management", "reagent_management")
    r = gate_fact_candidates(primary, cfg=ON)
    assert r["decision"] == D_DONE
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    assert r["candidates"][0]["decision"] == D_REENTRY
    assert r["summary"]["candidates_total"] == 1
    assert r["summary"]["by_decision"] == {D_REENTRY: 1}
    assert r["summary"]["rule_reentry_required"] == 1
    assert r["invariants"]["confirmed_emitted"] is False
    assert r["invariants"]["confirmed_downgraded"] == 0


@pytest.mark.parametrize(
    "bad",
    [
        "spill_or_obstruction",
        {"spill_or_obstruction": 1},
        123,
        None,
        ["spill_or_obstruction", 123],
        ["spill_or_obstruction", None],
        ["spill_or_obstruction", "  "],
        ("spill_or_obstruction", {}),
    ],
    ids=[
        "string",
        "dict",
        "int",
        "none",
        "list-int",
        "list-none",
        "list-blank",
        "tuple-dict",
    ],
)
def test_malformed_second_risk_candidates_is_ignored_for_a4_and_union(bad):
    second = _second_with_spill()
    second["risk_candidates"] = bad
    # Make the malformed second look maximally divergent on the primary candidate:
    # if it were (wrongly) used by A4, reagent_management would become human_review.
    second["class_checks"]["reagent_management"]["state"] = "checked_not_found"
    r = gate_fact_candidates(_clean_reagent_guard(), second, cfg=UNION)
    assert r["decision"] == D_DONE
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    cand = r["candidates"][0]
    assert cand["decision"] == D_REENTRY
    assert cand["a4_status"] == "" and cand["reasons"] == []
    assert r["summary"]["second_model_used"] is False
    assert r["summary"]["union_second_only_candidates"] == 0
    assert r["summary"]["candidates_total"] == 1
    assert r["summary"]["confirmed_findings"] == 0
    assert r["triage"]["queue"] == []
    assert any("union skipped" in n for n in r["notes"]), r["notes"]
    assert any("A4 unavailable/empty" in n for n in r["notes"]), r["notes"]


@pytest.mark.parametrize(
    "bad_cls",
    [
        {},
        None,
        {"reagent_management": "candidate_objects"},
        {"reagent_management": {}},
        {"reagent_management": {"state": "bogus"}},
        {"": {"state": "candidate_objects"}},
        {
            "reagent_management": _cell(
                "reagent_management", valid_object_ids=["o1", "o2"]
            ),
            "bad": "x",
        },
    ],
    ids=[
        "empty",
        "none",
        "string-cell",
        "no-state",
        "bad-state",
        "empty-key",
        "mixed-invalid",
    ],
)
def test_ok_second_with_empty_or_invalid_class_checks_is_ignored(bad_cls):
    second = _second_with_spill()
    second["class_checks"] = bad_cls
    second["needs_human_review"] = True
    r = gate_fact_candidates(_clean_reagent_guard(), second, cfg=UNION)
    assert r["decision"] == D_DONE
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    cand = r["candidates"][0]
    assert cand["decision"] == D_REENTRY
    assert cand["a4_status"] == "" and cand["reasons"] == []
    assert r["summary"]["second_model_used"] is False
    assert r["summary"]["union_second_only_candidates"] == 0
    assert r["summary"]["candidates_total"] == 1
    assert r["triage"]["queue"] == []
    assert any("union skipped" in n for n in r["notes"]), r["notes"]
    assert any("A4 unavailable/empty" in n for n in r["notes"]), r["notes"]


def test_substantive_ok_second_with_no_candidates_is_still_a_second_opinion():
    primary = _clean_reagent_guard()
    second = copy.deepcopy(primary)
    second["risk_candidates"] = []  # valid list; only the class-check opinion differs
    second["class_checks"]["reagent_management"]["state"] = "checked_not_found"
    r = gate_fact_candidates(primary, second, cfg=ON)
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    cand = r["candidates"][0]
    assert cand["decision"] == D_HUMAN and "a4_divergence" in cand["reasons"]
    assert cand["a4_status"] == "differ"
    assert r["summary"]["second_model_used"] is True
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert "candidate_union" not in r


@pytest.mark.parametrize(
    "second_extra",
    [
        ["spill_or_obstruction", "spill_or_obstruction"],
        ["reagent_management", "spill_or_obstruction", "spill_or_obstruction"],
    ],
    ids=["only-second-dup", "primary-overlap-plus-dup"],
)
def test_duplicate_second_only_candidates_are_deduplicated(second_extra):
    second = _second_with_spill()
    second["risk_candidates"] = second_extra
    r = gate_fact_candidates(_clean_reagent_guard(), second, cfg=UNION)
    assert [c["risk_type"] for c in r["candidates"]] == [
        "reagent_management",
        "spill_or_obstruction",
    ]
    assert r["summary"]["candidates_total"] == 2
    assert r["summary"]["by_risk_type"] == {"reagent_management": 1, "spill_or_obstruction": 1}
    assert r["summary"]["by_decision"] == {D_REENTRY: 1, D_HUMAN: 1}
    assert r["summary"]["human_review"] == 1 and r["summary"]["rule_reentry_required"] == 1
    assert r["summary"]["union_second_only_candidates"] == 1
    assert len(r["triage"]["queue"]) == 1
    assert r["triage"]["ranks"] == [1]
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_downgraded"] == 0


def test_union_dedups_duplicates_preserving_primary_then_second_order():
    primary, second = _multi_primary(), _multi_second()
    primary["risk_candidates"] = ["reagent_management", "ppe_missing", "reagent_management"]
    second["risk_candidates"] = [
        "spill_or_obstruction",
        "food_or_drink",
        "spill_or_obstruction",
        "reagent_management",
        "flammable_near_heat",
        "food_or_drink",
        "ppe_missing",
    ]
    before_p, before_s = copy.deepcopy(primary), copy.deepcopy(second)
    r = gate_fact_candidates(primary, second, cfg=UNION)
    assert [c["risk_type"] for c in r["candidates"]] == [
        "reagent_management",
        "ppe_missing",
        "spill_or_obstruction",
        "food_or_drink",
        "flammable_near_heat",
    ]
    assert r["summary"]["union_second_only_candidates"] == 3
    assert r["summary"]["candidates_total"] == 5
    assert r["summary"]["by_risk_type"] == {
        "reagent_management": 1,
        "ppe_missing": 1,
        "spill_or_obstruction": 1,
        "food_or_drink": 1,
        "flammable_near_heat": 1,
    }
    assert r["summary"]["by_decision"] == {D_REENTRY: 1, D_HUMAN: 4}
    assert r["summary"]["human_review"] == 4
    by_type = {c["risk_type"]: c for c in r["candidates"]}
    for rt in ("reagent_management", "ppe_missing"):
        assert by_type[rt]["candidate_origin"] == "primary"
        assert by_type[rt]["source_guard"] == "primary"
    for rt in ("spill_or_obstruction", "food_or_drink", "flammable_near_heat"):
        assert by_type[rt]["candidate_origin"] == "second_only"
        assert by_type[rt]["source_guard"] == "second"
        assert by_type[rt]["decision"] == D_HUMAN
        assert by_type[rt]["a4_status"] == "differ"
        assert "a4_divergence" in by_type[rt]["reasons"]
    assert by_type["reagent_management"]["decision"] == D_REENTRY
    tri = r["triage"]
    assert tri["ranks"] == [1, 2, 3, 4]
    assert len(tri["queue"]) == 4
    assert {q["risk_type"] for q in tri["queue"]} == {
        "ppe_missing",
        "food_or_drink",
        "spill_or_obstruction",
        "flammable_near_heat",
    }
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert r["invariants"]["confirmed_downgraded"] == 0
    assert primary == before_p and second == before_s


# ---------------------------------------------------------------------------
# 12. BUG-1 (fixed): every boolean switch goes through _flag in _merge_cfg
# ---------------------------------------------------------------------------
BOOL_KEYS = ("enabled", "a4_enabled", "a4_candidate_union", "a5_enabled", "a8_enabled")
FALSE_LIKE = ["false", "0", "off", "no", "FALSE", " Off ", "", 0, 0.0, False]
TRUE_LIKE = [
    "true",
    "1",
    "on",
    "yes",
    "enabled",
    "shadow",
    "shadow_only",
    "TRUE",
    " On ",
    1,
    1.0,
    True,
]


@pytest.mark.parametrize("key", BOOL_KEYS)
@pytest.mark.parametrize("raw", FALSE_LIKE)
def test_merge_cfg_false_like_values_never_enable(key, raw):
    c = _merge_cfg({key: raw})
    assert c[key] is False


@pytest.mark.parametrize("key", BOOL_KEYS)
@pytest.mark.parametrize("raw", TRUE_LIKE)
def test_merge_cfg_truthy_values_enable(key, raw):
    c = _merge_cfg({key: raw})
    assert c[key] is True


@pytest.mark.parametrize("mode", ["shadow", "shadow_only", "on", "enabled", "SHADOW"])
def test_merge_cfg_mode_alias_enables_enabled_only(mode):
    c = _merge_cfg({"mode": mode})
    assert c["enabled"] is True
    assert c["a4_enabled"] is True
    assert c["a4_candidate_union"] is False
    assert c["a5_enabled"] is True and c["a8_enabled"] is True


@pytest.mark.parametrize("mode", ["off", "no", "disabled", ""])
def test_merge_cfg_false_like_mode_never_enables(mode):
    c = _merge_cfg({"mode": mode})
    assert c["enabled"] is False
    assert c["a4_candidate_union"] is False


@pytest.mark.parametrize("flag", ["false", "0", "off", "no"])
def test_string_false_enabled_keeps_gateway_disabled_noop(flag):
    r = gate_fact_candidates(
        _clean_reagent_guard(),
        _second_with_spill(),
        cfg={"enabled": flag, "a4_candidate_union": True},
    )
    assert r["enabled"] is False
    assert r["decision"] == D_DISABLED
    assert r["candidates"] == [] and r["triage"]["queue"] == []
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False
    assert r["invariants"]["confirmed_downgraded"] == 0


def test_string_false_a5_a8_disable_route_and_triage_but_keep_safe_decisions():
    cfg = {
        "enabled": True,
        "a4_candidate_union": True,
        "a5_enabled": "false",
        "a8_enabled": "false",
    }
    r = gate_fact_candidates(_clean_reagent_guard(), _second_with_spill(), cfg=cfg)
    by_type = {c["risk_type"]: c for c in r["candidates"]}
    assert by_type["reagent_management"]["decision"] == D_REENTRY
    assert by_type["spill_or_obstruction"]["decision"] == D_HUMAN
    assert r["triage"] == {"source": "off", "enabled": False, "queue": [], "ranks": []}
    assert r["route"] == {"source": "off", "tiers": [], "reason_codes": []}
    assert r["summary"]["human_review"] == 1
    assert r["summary"]["confirmed_findings"] == 0
    assert r["invariants"]["confirmed_emitted"] is False


def test_string_true_a5_a8_enable_route_and_triage():
    cfg = {"enabled": True, "a4_candidate_union": True, "a5_enabled": "true", "a8_enabled": "on"}
    r = gate_fact_candidates(_clean_reagent_guard(), _second_with_spill(), cfg=cfg)
    assert r["triage"]["enabled"] is True and r["triage"]["source"] == "a8"
    assert "spill_or_obstruction" in [q["risk_type"] for q in r["triage"]["queue"]]
    assert r["route"]["source"] in {"a5", "degraded"}
    assert r["summary"]["confirmed_findings"] == 0
