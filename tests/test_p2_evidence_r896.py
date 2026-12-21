# -*- coding: utf-8 -*-
"""R896 P2 audit-evidence items: EV-02/03/05/06/07/08/10/11/12/13/14/15."""
import copy
import json
import math
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import active_evidence as ae
import extended_hazard_policy as ehp
import fact_candidate_gateway as gw
from fact_candidate_gateway import gate_fact_candidates
from facts_v2_guard import guard_facts_response
from facts_v2_rule_adapter import normalize_facts_input, run_rule_reentry_shadow

POLICY = ehp.load_policy()


def _row(**over):
    row = {"rule_id": "RR-REAGENT-LABEL-001", "risk_type": "reagent_management",
           "status": "uncertain", "severity": "uncertain", "confidence": 0.45,
           "uncertainty": "置信度不足", "bbox": [40, 60, 200, 260],
           "source_image": "sample_001.jpg"}
    row.update(over)
    return row


def _compact():
    return {"inv": [{"id": "o1", "region": "bottom_left", "category": "container",
                     "bb": [0.1, 0.4, 0.35, 0.75], "flags": "liq", "label": "illegible",
                     "ev": "棕色瓶盛液体，标签字迹模糊无法辨认", "conf": 0.9}],
            "cls": {"reagent_management": "candidate_objects:o1"}}


def _gate_guard(rt="reagent_management"):
    return {"status": "ok", "risk_candidates": [rt],
            "class_checks": {rt: {"state": "candidate_objects", "object_ids": ["o1"],
                                  "valid_object_ids": ["o1"], "dangling_object_ids": [],
                                  "binding_missing": False, "weak_evidence": False}},
            "inventory": [{"id": "o1", "region": "center", "category": "container",
                           "flags": ["liq"], "label": "illegible",
                           "evidence": "瓶身标签字迹模糊，瓶内有液体", "evidence_missing": False,
                           "unsupported_properties": [], "confidence": 0.9}],
            "violations": {}, "needs_human_review": False}


# ---------------- EV-02 ----------------

def test_ev02_context_fills_null_placeholder_but_does_not_override_explicit_value():
    ctx = {"visible_cable": True, "trip_hazard": True}
    r = ehp.evaluate_candidate(POLICY, {"risk_type": "cable_management", "visible_cable": None,
                                       "trip_hazard": None}, ctx)
    assert r["decision"] == ehp.RISK
    assert r["evidence_used"]["visible_cable"] is True and r["evidence_used"]["trip_hazard"] is True
    # explicit candidate False still wins over context True (partial false -> human since EV-01)
    r2 = ehp.evaluate_candidate(POLICY, {"risk_type": "cable_management", "trip_hazard": False}, ctx)
    assert r2["evidence_used"]["trip_hazard"] is False
    assert r2["decision"] == ehp.HUMAN


# ---------------- EV-03 ----------------

def test_ev03_save_policy_atomic_temp_replace(monkeypatch, tmp_path):
    target = tmp_path / "policy.json"
    policy = copy.deepcopy(POLICY)
    ehp.save_policy(policy, target)
    before = target.read_bytes()
    calls = {}

    def boom(src, dst):
        calls["src"], calls["dst"] = str(src), str(dst)
        raise OSError("simulated replace failure")

    monkeypatch.setattr(ehp.os, "replace", boom)
    with pytest.raises(OSError):
        ehp.save_policy(policy, target)
    assert calls, "save_policy must write a temp file and atomically os.replace() it"
    assert calls["dst"] == str(target)
    assert target.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["policy.json"]  # temp cleaned up


# ---------------- EV-05 ----------------

@pytest.mark.parametrize("bad_conf", [float("nan"), float("inf"), float("-inf"), -0.1, 1.2, "nan", "inf"])
def test_ev05_guard_invalid_confidence_never_enters_inventory(bad_conf):
    raw = {"inv": [{"id": "p1", "region": "center", "category": "person",
                    "ev": "人员未戴护目镜", "conf": bad_conf}],
           "cls": {"ppe_missing": "candidate_objects:p1"}}
    g = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["ppe_missing"])
    assert g["inventory"][0]["confidence"] == 0.0
    assert g["violations"].get("confidence_invalid", 0) == 1
    assert g["violations"].get("confidence_offanchor", 0) == 0
    assert g["needs_human_review"] is True
    assert math.isfinite(g["inventory"][0]["confidence"])


# ---------------- EV-06 ----------------

@pytest.mark.parametrize("bad_cell", [
    "candidate_objects:o1",
    {"state": "candidate_objects", "valid_object_ids": 7},
    {"state": "candidate_objects", "valid_object_ids": "o1"},
])
def test_ev06_gateway_malformed_primary_cell_fails_closed_without_crash(bad_cell):
    g = _gate_guard("reagent_management")
    g["class_checks"]["reagent_management"] = bad_cell
    g["needs_human_review"] = True
    out = gate_fact_candidates(g, cfg={"enabled": True})
    assert out["decision"] == "candidates_processed"
    assert out["candidates"][0]["decision"] == "human_review"
    assert out["candidates"][0]["confirmed"] is False


# ---------------- EV-07 ----------------

@pytest.mark.parametrize("rt", ["mystery_risk", "Reagent_Management", " reagent_management "])
def test_ev07_unknown_or_case_mismatched_risk_type_is_human(rt):
    g = _gate_guard(rt)
    # unknown type is not in the known list: make its label risk irrelevant to the check
    out = gate_fact_candidates(g, cfg={"enabled": True})
    cand = out["candidates"][0]
    assert cand["decision"] == "human_review"
    assert any(r.startswith("unknown_risk_type") for r in cand["reasons"]), cand["reasons"]


def test_ev07_known_lowercase_type_still_can_reentry():
    out = gate_fact_candidates(_gate_guard("reagent_management"), cfg={"enabled": True})
    assert out["candidates"][0]["decision"] == "rule_reentry_required"


# ---------------- EV-08 ----------------

def test_ev08_triage_fallback_honours_max_items(monkeypatch):
    monkeypatch.setitem(sys.modules, "human_triage", None)
    stubs = [{"risk_type": "rt%d" % i, "confidence": 0.5} for i in range(25)]
    tr = gw._triage(stubs, {"a8_enabled": True, "max_items": 3})
    assert tr["source"] == "degraded"
    assert len(tr["queue"]) == 3
    assert tr["ranks"] == [1, 2, 3]
    assert tr["truncated"] == 22


# ---------------- EV-10 ----------------

def test_ev10_conclusion_field_leak_blocks_adapter_before_evaluator():
    compact = _compact()
    compact["verdict"] = "confirmed"
    g = normalize_facts_input(compact)
    assert g["needs_human_review"] is True
    assert g["violations"]["conclusion_field_leak"] >= 1
    calls = []
    out = run_rule_reentry_shadow(_row(), {}, compact,
                                  evaluator=lambda f: calls.append(f) or [], allow_rule_upgrade=True)
    assert out["outcome"] == "guard_blocked_conclusion_field_leak"
    assert out["applied"] is False and out["patch_keys"] == [] and calls == []


# ---------------- EV-11 ----------------

def test_ev11_usage_total_replaces_prompt_precharge_not_adds_to_it():
    llm = lambda req: {"facts": {"label_readable": True},
                       "usage": {"prompt_tokens": 50, "completion_tokens": 10, "total_tokens": 60}}
    out = ae.run_active_evidence([_row()], (640, 480), llm=llm,
                                 cfg={"enabled": True, "max_retries_per_request": 0,
                                      "max_tokens": 100000, "max_calls": 4, "max_requests": 2})
    assert out["results"][0]["status"] == "adopted"
    assert out["results"][0]["tokens"] == 60
    assert out["budget"]["tokens"] == 60


# ---------------- EV-12 ----------------

def test_ev12_timeout_threads_are_bounded_and_release_slots():
    limit = ae._MAX_INFLIGHT_LLM_CALLS
    gate = threading.Event()

    def stuck():
        gate.wait(3)

    before = {t.ident for t in threading.enumerate()}
    errors = 0
    try:
        for _ in range(limit + 3):
            try:
                ae._call_with_timeout(stuck, 0.02)
            except TimeoutError:
                errors += 1
        new_threads = [t for t in threading.enumerate()
                       if t.name == "active-evidence-llm" and t.ident not in before]
        assert errors == limit + 3
        assert len(new_threads) <= limit
    finally:
        gate.set()
        for t in list(threading.enumerate()):
            if t.name == "active-evidence-llm" and t.ident not in before:
                t.join(2)
    assert not any(t.is_alive() for t in threading.enumerate()
                   if t.name == "active-evidence-llm" and t.ident not in before)


# ---------------- EV-13 ----------------

def test_ev13_shared_budget_survives_multiple_run_calls():
    calls = []
    budget = ae.EvidenceBudget(max_requests=1, max_calls=1, max_tokens=100000,
                               timeout_s=1.0, max_retries_per_request=0)
    cfg = {"enabled": True, "max_requests": 1, "max_calls": 1, "max_tokens": 100000,
           "max_retries_per_request": 0}

    def llm(req):
        calls.append(1)
        return {"facts": {"label_readable": True}}

    o1 = ae.run_active_evidence([_row()], (640, 480), llm=llm, cfg=cfg, budget=budget)
    o2 = ae.run_active_evidence([_row()], (640, 480), llm=llm, cfg=cfg, budget=budget)
    assert len(calls) == 1
    assert o1["budget"]["requests"] == 1 and o2["budget"]["requests"] == 1
    assert o2["results"][0]["status"] == "skipped"
    assert o2["results"][0]["reason_code"] == "max_requests"


# ---------------- EV-14 ----------------

@pytest.mark.parametrize("rt,category,evidence", [
    ("ppe_missing", "person", "一名人员站在实验台前"),
    ("food_or_drink", "food_drink", "一个透明物体放在实验台上"),
    ("packaging_damage", "container", "一个干净的塑料盒放在台面"),
    ("container_bulging", "container", "一个形状正常的白色容器放在台面"),
])
def test_ev14_category_alone_is_not_a_risk_fact(rt, category, evidence):
    g = _gate_guard(rt)
    g["inventory"][0].update(category=category, flags=[], label="", evidence=evidence)
    out = gate_fact_candidates(g, cfg={"enabled": True})
    cand = out["candidates"][0]
    assert cand["decision"] == "human_review", cand
    assert any(r.startswith("candidate_basis_missing:") for r in cand["reasons"]), cand["reasons"]


def test_ev14_ppe_missing_evidence_still_passes_basis():
    g = _gate_guard("ppe_missing")
    g["inventory"][0].update(category="person", flags=[], label="",
                             evidence="人物未戴护目镜和手套")
    out = gate_fact_candidates(g, cfg={"enabled": True})
    assert out["candidates"][0]["decision"] == "rule_reentry_required"


# ---------------- EV-15 ----------------

def test_ev15_apply_rule_reentry_rejects_downgrades_and_cross_rule():
    base = {"rule_id": "RR-REAGENT-LABEL-001", "risk_type": "reagent_management",
            "status": "confirmed", "severity": "high", "confidence": 0.92}
    ev = lambda result: {"rule_authoritative": True, "result": result}
    for bad in (
        {"status": "rejected", "severity": "uncertain", "confidence": 0.0},
        {"status": "warning", "severity": "high", "confidence": 0.92},
        {"status": "confirmed", "severity": "medium", "confidence": 0.92},
        {"status": "confirmed", "severity": "high", "confidence": 0.90},
        {"status": "confirmed", "severity": "high", "confidence": 0.95,
         "rule_id": "RR-PPE-MISSING-001", "risk_type": "reagent_management"},
        {"status": "confirmed", "severity": "high", "confidence": 0.95,
         "rule_id": "RR-REAGENT-LABEL-001", "risk_type": "ppe_missing"},
    ):
        with pytest.raises(ValueError):
            ae.apply_rule_reentry(base, ev(bad))


def test_ev15_downgrade_attempt_via_run_is_invalid_rule_result_and_unchanged():
    rows = [_row(status="uncertain", severity="high", confidence=0.92)]
    orig = copy.deepcopy(rows)
    out = ae.run_active_evidence(rows, (640, 480), llm=lambda r: {"facts": {"label_readable": True}},
                                 evaluator=lambda f, p: {"rule_authoritative": True, "status": "rejected",
                                                          "severity": "uncertain", "confidence": 0.0},
                                 cfg={"enabled": True})
    assert out["changed"] is False and out["findings"] == orig
    assert out["results"][0]["reentry"] == "invalid_rule_result"
