"""Tests for the fact candidate exit gateway (default off; never confirmed)."""
import copy

from fact_candidate_gateway import (
    D_ABSTAIN, D_BLOCKED, D_DONE, D_HUMAN, D_NO_CANDIDATE, D_REENTRY,
    gate_fact_candidates,
)

ON = {"enabled": True}
TYPES = ["ppe_missing", "reagent_management", "flammable_near_heat", "food_or_drink"]


def obj(oid, **kw):
    base = {"id": oid, "region": "center", "category": "container", "flags": ["liq"],
            "label": "", "evidence": "液体残留", "confidence": 0.9, "bb": None,
            "evidence_missing": False, "unsupported_properties": []}
    base.update(kw)
    return base


def cell(rt, state="candidate_objects", **kw):
    c = {"state": state, "object_ids": [], "source_state": state, "reason": "",
         "binding_missing": False, "valid_object_ids": [], "dangling_object_ids": [],
         "weak_evidence": False}
    c.update(kw)
    return c


def guard(status="ok", inv=None, cls=None, rc=None, nhr=False, viol=None):
    return {"schema": "facts-v2-guard-v1", "status": status, "parse_ok": status == "ok",
            "complete": status == "ok", "accepted": status == "ok", "reason": "ok",
            "inventory": inv or [], "class_checks": cls or {}, "risk_candidates": rc or [],
            "needs_human_review": nhr, "violations": viol or {}}


def clean_strong_guard(rt="reagent_management"):
    if rt == "reagent_management":
        inv = [
            obj("o1", label="illegible", evidence="瓶身标签字迹模糊看不清，瓶内有液体"),
            obj("o2", label="illegible", evidence="白色标签字迹模糊，瓶内有液体"),
        ]
    elif rt == "flammable_near_heat":
        inv = [
            obj("o1", flags=["heat"], category="heat_source", evidence="点燃的火焰正在加热"),
            obj("o2", flags=["comb"], category="paper_textile", evidence="旁边堆放纸巾纸质可燃物"),
        ]
    else:
        inv = [obj("o1"), obj("o2")]
    cls = {rt: cell(rt, valid_object_ids=["o1", "o2"])}
    for other in TYPES:
        if other != rt:
            cls[other] = cell(other, state="checked_not_found")
    return guard(inv=inv, cls=cls, rc=[rt], nhr=False, viol={})


def test_default_off_is_noop_never_confirmed():
    r = gate_fact_candidates(clean_strong_guard())          # 无 cfg → 默认 off
    assert r["enabled"] is False
    assert r["candidates"] == [] and r["triage"]["queue"] == []
    assert r["summary"]["confirmed_findings"] == 0


def test_guard_truncated_or_parse_failed_abstains():
    for st in ("truncated", "parse_failed", "empty_response", "invalid_schema"):
        r = gate_fact_candidates(guard(status=st), cfg=ON)
        assert r["decision"] == D_ABSTAIN, st
        assert r["candidates"] == [] and r["summary"]["confirmed_findings"] == 0


def test_missing_or_non_mapping_guard_abstains():
    for bad in (None, "", 123, []):
        assert gate_fact_candidates(bad, cfg=ON)["decision"] == D_ABSTAIN


def test_ok_but_empty_candidates_is_no_candidate():
    r = gate_fact_candidates(guard(status="ok", rc=[], nhr=True, viol={"evidence_missing": 2}), cfg=ON)
    assert r["decision"] == D_NO_CANDIDATE
    assert r["summary"]["confirmed_findings"] == 0 and r["candidates"] == []


def test_weak_evidence_candidate_routes_to_human_review():
    cls = {"reagent_management": cell("reagent_management", valid_object_ids=["o1"], weak_evidence=True)}
    r = gate_fact_candidates(guard(inv=[obj("o1")], cls=cls, rc=["reagent_management"], nhr=True), cfg=ON)
    assert r["candidates"][0]["decision"] == D_HUMAN
    assert "weak_evidence" in r["candidates"][0]["reasons"]
    assert r["candidates"][0]["confirmed"] is False


def test_binding_missing_routes_to_human_review():
    cls = {"reagent_management": cell("reagent_management", binding_missing=True)}
    r = gate_fact_candidates(guard(cls=cls, rc=["reagent_management"], nhr=True), cfg=ON)
    assert r["candidates"][0]["decision"] == D_HUMAN
    assert "binding_missing" in r["candidates"][0]["reasons"]


def test_unsupported_and_evidence_missing_route_to_human():
    inv = [obj("o1", unsupported_properties=["flag:heat"]), obj("o2", evidence_missing=True)]
    cls = {"flammable_near_heat": cell("flammable_near_heat", valid_object_ids=["o1", "o2"])}
    r = gate_fact_candidates(guard(inv=inv, cls=cls, rc=["flammable_near_heat"], nhr=True), cfg=ON)
    reasons = r["candidates"][0]["reasons"]
    assert {"unsupported_properties", "evidence_missing"} <= set(reasons)
    assert r["candidates"][0]["decision"] == D_HUMAN


def test_strong_clean_candidate_is_rule_reentry_never_confirmed():
    r = gate_fact_candidates(clean_strong_guard(), cfg=ON)
    cand = r["candidates"][0]
    assert cand["decision"] == D_REENTRY
    assert cand["confirmed"] is False and cand["verification_required"] is True
    assert cand["tier_hint"] == "tier2"
    assert r["summary"]["confirmed_findings"] == 0


def test_guard_violations_flag_candidate_as_human():
    g = clean_strong_guard()
    g["violations"] = {"candidate_weak_evidence": 1}
    g["needs_human_review"] = True
    r = gate_fact_candidates(g, cfg=ON)
    assert r["candidates"][0]["decision"] == D_HUMAN


def test_conclusion_leak_blocks_candidate():
    g = clean_strong_guard()
    g["violations"] = {"conclusion_field_leak": 1}
    g["needs_human_review"] = True
    r = gate_fact_candidates(g, cfg=ON)
    assert r["candidates"][0]["decision"] == D_BLOCKED
    assert r["candidates"][0]["confirmed"] is False


def test_a4_divergence_forces_human_review():
    g1 = clean_strong_guard()
    g2 = copy.deepcopy(g1)
    g2["class_checks"]["reagent_management"]["state"] = "checked_not_found"
    r = gate_fact_candidates(g1, g2, cfg=ON)
    cand = r["candidates"][0]
    assert cand["decision"] == D_HUMAN and "a4_divergence" in cand["reasons"]
    assert cand["a4_status"] in {"differ", "only_a", "only_b", "missing"}


def test_two_models_agree_still_not_confirmed():
    g1 = clean_strong_guard()
    r = gate_fact_candidates(g1, copy.deepcopy(g1), cfg=ON)  # 第二模型完全一致
    cand = r["candidates"][0]
    assert cand["decision"] == D_REENTRY                      # 一致也只是待核实/规则重入
    assert cand["confirmed"] is False
    assert r["summary"]["confirmed_findings"] == 0


def test_a8_queue_includes_confuse02_candidate_needs_human():
    # confuse_02：模型把培养皿液体+固体误报为 reagent_management，guard 已标记弱证据
    inv = [obj("o1", category="glassware", evidence="透明玻璃量筒内装满液体"),
           obj("o2", category="glassware", evidence="透明玻璃培养皿中有液体和固体",
               unsupported_properties=["flag:liq"], weak=True)]
    cls = {"reagent_management": cell("reagent_management", valid_object_ids=["o1", "o2"], weak_evidence=True)}
    r = gate_fact_candidates(guard(inv=inv, cls=cls, rc=["reagent_management"], nhr=True), cfg=ON)
    queued = {q.get("risk_type"): q for q in r["triage"]["queue"]}
    assert "reagent_management" in queued, r["triage"]
    assert queued["reagent_management"]["needs_human_review"] is True
    assert r["triage"]["ranks"] == sorted(r["triage"]["ranks"])
    assert r["candidates"][0]["decision"] == D_HUMAN


def test_multiple_candidates_mixed_and_summary():
    inv = [obj("o1"), obj("o2", evidence_missing=True)]
    cls = {
        "flammable_near_heat": cell("flammable_near_heat", valid_object_ids=["o1"]),
        "reagent_management": cell("reagent_management", valid_object_ids=["o2"], weak_evidence=True),
    }
    r = gate_fact_candidates(guard(inv=inv, cls=cls, rc=["flammable_near_heat", "reagent_management"], nhr=True), cfg=ON)
    dec = {c["risk_type"]: c["decision"] for c in r["candidates"]}
    assert dec["reagent_management"] == D_HUMAN
    assert dec["flammable_near_heat"] in {D_HUMAN, D_REENTRY}  # 全局 needs_human_review 会保守上送人审
    assert r["summary"]["candidates_total"] == 2
    assert sum(r["summary"]["by_decision"].values()) == 2
    assert r["summary"]["confirmed_findings"] == 0


def test_inputs_are_never_modified():
    g1 = clean_strong_guard()
    g2 = copy.deepcopy(g1)
    g2["class_checks"]["reagent_management"]["state"] = "checked_not_found"
    before1, before2 = copy.deepcopy(g1), copy.deepcopy(g2)
    gate_fact_candidates(g1, g2, cfg=ON)
    assert g1 == before1 and g2 == before2


def test_repeated_calls_are_stable():
    g = clean_strong_guard("flammable_near_heat")
    g["violations"] = {"evidence_missing": 1}
    g["needs_human_review"] = True
    a = gate_fact_candidates(g, cfg=ON)
    b = gate_fact_candidates(g, cfg=ON)
    assert a == b


def test_summary_has_no_confirmed_across_all_paths():
    cases = [clean_strong_guard(), guard(status="truncated"),
             guard(rc=[], nhr=True, viol={"x": 1}), guard(status="ok", rc=["reagent_management"],
                                                           cls={"reagent_management": cell("reagent_management")}, nhr=True)]
    for g in cases:
        r = gate_fact_candidates(g, cfg=ON)
        assert r["summary"]["confirmed_findings"] == 0
        assert all(c["decision"] != "confirmed" for c in r["candidates"])


def test_reagent_candidate_with_only_liquid_and_no_label_fact_goes_human():
    inv = [obj("o1", category="glassware", flags=["liq"], label="", evidence="透明玻璃器皿内有液体残留")]
    cls = {"reagent_management": cell("reagent_management", valid_object_ids=["o1"])}
    r = gate_fact_candidates(guard(inv=inv, cls=cls, rc=["reagent_management"], nhr=False), cfg=ON)
    cand = r["candidates"][0]
    assert cand["decision"] == D_HUMAN
    assert "candidate_basis_missing:reagent_label_risk_fact" in cand["reasons"]
    assert cand["confirmed"] is False and r["summary"]["confirmed_findings"] == 0


def test_flammable_candidate_needs_both_heat_and_combustible_facts():
    inv = [obj("o1", flags=["heat"], category="heat_source", evidence="点燃的火焰"),
           obj("o2", flags=["liq"], category="container", evidence="烧杯内有液体")]
    cls = {"flammable_near_heat": cell("flammable_near_heat", valid_object_ids=["o1", "o2"])}
    r = gate_fact_candidates(guard(inv=inv, cls=cls, rc=["flammable_near_heat"], nhr=False), cfg=ON)
    cand = r["candidates"][0]
    assert cand["decision"] == D_HUMAN
    assert "candidate_basis_missing:heat_and_combustible_facts" in cand["reasons"]

    strong = gate_fact_candidates(clean_strong_guard("flammable_near_heat"), cfg=ON)
    assert strong["candidates"][0]["decision"] == D_REENTRY  # still never confirmed


def test_ppe_candidate_without_person_or_ppe_fact_goes_human():
    inv = [obj("o1", category="container", flags=["liq"], evidence="瓶内有液体")]
    cls = {"ppe_missing": cell("ppe_missing", valid_object_ids=["o1"])}
    r = gate_fact_candidates(guard(inv=inv, cls=cls, rc=["ppe_missing"], nhr=False), cfg=ON)
    assert r["candidates"][0]["decision"] == D_HUMAN
    assert "candidate_basis_missing:ppe_person_or_ppe_fact" in r["candidates"][0]["reasons"]


def test_reagent_candidate_label_on_paper_textile_only_is_category_mismatch_human():
    inv = [obj("o1", category="paper_textile", flags=[], label="absent",
               evidence="白色卫生纸卷，无标签字迹")]
    cls = {"reagent_management": cell("reagent_management", valid_object_ids=["o1"])}
    r = gate_fact_candidates(guard(inv=inv, cls=cls, rc=["reagent_management"], nhr=False), cfg=ON)
    cand = r["candidates"][0]
    assert cand["decision"] == D_HUMAN
    assert "candidate_category_mismatch:reagent_label_not_on_container" in cand["reasons"]
    assert cand["confirmed"] is False


def test_reagent_candidate_with_container_label_risk_plus_paper_still_reentry():
    inv = [obj("o1", category="container", label="absent", evidence="白色塑料试剂瓶表面没有任何标签字迹"),
           obj("o2", category="paper_textile", flags=[], label="absent", evidence="卫生纸卷无标签字迹")]
    cls = {"reagent_management": cell("reagent_management", valid_object_ids=["o1", "o2"])}
    r = gate_fact_candidates(guard(inv=inv, cls=cls, rc=["reagent_management"], nhr=False), cfg=ON)
    cand = r["candidates"][0]
    assert cand["decision"] == D_REENTRY  # still never confirmed
    assert "candidate_category_mismatch:reagent_label_not_on_container" not in cand["reasons"]


def _second_with_extra_spill():
    g = clean_strong_guard("reagent_management")
    g["inventory"] = list(g["inventory"]) + [
        obj("spill1", category="spill_or_mark", flags=["liq"], label="",
            evidence="实验室地面有液体洒漏痕迹，边界可见")]
    g["class_checks"]["spill_or_obstruction"] = cell("spill_or_obstruction", valid_object_ids=["spill1"])
    g["risk_candidates"] = ["reagent_management", "spill_or_obstruction"]
    return g


UNION = {"enabled": True, "a4_candidate_union": True}


def test_union_default_off_does_not_surface_second_only_candidates():
    primary = clean_strong_guard("reagent_management")
    second = _second_with_extra_spill()
    r = gate_fact_candidates(primary, second, cfg=ON)
    assert [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    assert r["candidates"][0]["decision"] == D_REENTRY and r["candidates"][0]["confirmed"] is False
    assert r["summary"]["confirmed_findings"] == 0


def test_union_enabled_adds_second_only_candidate_as_human_never_confirmed():
    primary = clean_strong_guard("reagent_management")
    second = _second_with_extra_spill()
    before_primary, before_second = copy.deepcopy(primary), copy.deepcopy(second)
    r = gate_fact_candidates(primary, second, cfg=UNION)
    assert primary == before_primary and second == before_second
    by_type = {c["risk_type"]: c for c in r["candidates"]}
    assert set(by_type) == {"reagent_management", "spill_or_obstruction"}
    assert by_type["reagent_management"]["decision"] == D_REENTRY  # primary candidate unchanged
    assert by_type["reagent_management"]["candidate_origin"] == "primary"
    spill = by_type["spill_or_obstruction"]
    assert spill["decision"] == D_HUMAN and spill["candidate_origin"] == "second_only"
    assert spill["source_guard"] == "second" and spill["confirmed"] is False
    assert "a4_divergence" in spill["reasons"] or "second_source_only_unverified" in spill["reasons"]
    assert r["decision"] == D_DONE and r["candidate_union"] is True
    assert r["summary"]["union_second_only_candidates"] == 1
    assert r["summary"]["human_review"] == 1 and r["summary"]["rule_reentry_required"] == 1
    assert r["summary"]["confirmed_findings"] == 0 and r["invariants"]["confirmed_emitted"] is False
    assert all(c["confirmed"] is False for c in r["candidates"])
    assert r["triage"]["queue"] and any(x.get("risk_type") == "spill_or_obstruction" for x in r["triage"]["queue"])


def test_union_second_only_with_a4_unavailable_stays_unverified_human():
    primary = clean_strong_guard("reagent_management")
    second = _second_with_extra_spill()
    r = gate_fact_candidates(primary, second, cfg={"enabled": True, "a4_enabled": False, "a4_candidate_union": True})
    spill = next(c for c in r["candidates"] if c["risk_type"] == "spill_or_obstruction")
    assert spill["decision"] == D_HUMAN
    assert "second_source_only_unverified" in spill["reasons"]
    assert spill["confirmed"] is False and r["summary"]["confirmed_findings"] == 0


def test_union_can_surface_second_only_when_primary_had_no_candidates():
    primary = guard(status="ok", rc=[])
    second = _second_with_extra_spill()
    off = gate_fact_candidates(primary, second, cfg=ON)
    assert off["decision"] == D_NO_CANDIDATE and off["candidates"] == []
    on = gate_fact_candidates(primary, second, cfg=UNION)
    assert on["decision"] == D_DONE
    assert [c["risk_type"] for c in on["candidates"]] == ["reagent_management", "spill_or_obstruction"]
    assert all(c["decision"] == D_HUMAN and c["candidate_origin"] == "second_only" for c in on["candidates"])
    assert on["summary"]["confirmed_findings"] == 0 and on["invariants"]["confirmed_emitted"] is False


def test_union_skips_bad_second_guard_and_still_abstains_on_bad_primary():
    primary = clean_strong_guard("reagent_management")
    bad_second = guard(status="parse_failed")
    r = gate_fact_candidates(primary, bad_second, cfg=UNION)
    assert r["decision"] == D_DONE and [c["risk_type"] for c in r["candidates"]] == ["reagent_management"]
    assert r["candidates"][0]["decision"] == D_REENTRY
    assert any("union skipped" in n for n in r["notes"])
    # fail-closed: bad primary guard cannot be rescued by a good second guard
    r2 = gate_fact_candidates(guard(status="truncated"), _second_with_extra_spill(), cfg=UNION)
    assert r2["decision"] == D_ABSTAIN and r2["candidates"] == []
    assert r2["summary"]["confirmed_findings"] == 0
