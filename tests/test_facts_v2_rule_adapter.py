"""B1e facts→guard→facts_patch→apply_rule_reentry 影子适配器测试（全合成、离线、默认off）。"""
from __future__ import annotations

import copy
import json

import pytest

from facts_v2_rule_adapter import (
    PATCH_PREFIX,
    SOURCE_TAG,
    build_facts_patch,
    normalize_facts_input,
    run_rule_reentry_shadow,
)
from models import RiskFinding
from risk_rules import evaluate_risk


def _compact(o1=None, cls=None):
    inv = [o1 or {
        "id": "o1", "region": "bottom_left", "category": "container",
        "bb": [0.1, 0.4, 0.35, 0.75], "flags": "liq", "label": "illegible",
        "ev": "棕色瓶盛液体，标签字迹模糊无法辨认", "conf": 0.9,
    }]
    return {"inv": inv, "cls": cls or {"reagent_management": "candidate_objects:o1"}}


def _base_finding(risk_type="reagent_management"):
    return RiskFinding(risk_type=risk_type, status="uncertain", severity="uncertain",
                       confidence=0.45, evidence="原结论", location="unknown")


def _spy(calls):
    def evaluator(facts):
        calls.append(copy.deepcopy(dict(facts)))
        return []
    return evaluator


def test_default_off_pure_and_inputs_untouched():
    compact, base, facts = _compact(), _base_finding(), {}
    c0, b0, f0 = copy.deepcopy(compact), copy.deepcopy(base), copy.deepcopy(facts)
    r1 = run_rule_reentry_shadow(base, facts, compact)
    r2 = run_rule_reentry_shadow(base, facts, compact)
    assert r1 == r2
    assert compact == c0 and base.to_dict() == b0.to_dict() and facts == f0
    assert r1["applied"] is False and r1["mode"] == "shadow_only"


def test_guard_truncated_never_reaches_rules():
    calls = []
    out = run_rule_reentry_shadow(_base_finding(), {}, json.dumps(_compact(), ensure_ascii=False),
                                  finish_reason="length", evaluator=_spy(calls))
    assert out["outcome"] == "guard_rejected" and out["guard"]["status"] == "truncated"
    assert out["patch_keys"] == [] and calls == [] and out["applied"] is False


def test_guard_parse_failed_rejected():
    out = run_rule_reentry_shadow(_base_finding(), {}, "not a json at all {{{")
    assert out["outcome"] == "guard_rejected"
    assert out["guard"]["status"] in {"parse_failed", "invalid_schema", "empty_response"}


def test_weak_candidate_without_evidence_excluded():
    o = {"id": "o1", "region": "center", "category": "container", "flags": "liq", "label": "illegible", "conf": 0.9}
    out = run_rule_reentry_shadow(_base_finding(), {}, _compact(o))
    assert out["outcome"] == "all_candidates_excluded"
    assert out["excluded_objects"] == [{"id": "o1", "reason": "evidence_missing", "label": "illegible", "flags": ["liq"]}]
    assert out["patch_keys"] == []


def test_unsupported_properties_excluded():
    o = {"id": "o1", "region": "center", "category": "container", "label": "illegible",
         "ev": "棕色瓶放在台面上", "conf": 0.7}
    audit = build_facts_patch(normalize_facts_input(_compact(o)), "reagent_management")
    assert audit["outcome"] == "all_candidates_excluded"
    assert audit["excluded_objects"][0]["reason"].startswith("unsupported_properties:label:")


def test_strong_label_object_maps_to_patch_rows():
    o = {"id": "o1", "region": "middle_left", "category": "container", "label": "absent",
         "ev": "白色塑料桶，表面没有任何标签标贴", "conf": 0.9, "bb": [0.2, 0.3, 0.4, 0.8]}
    audit = build_facts_patch(normalize_facts_input(_compact(o)), "reagent_management")
    patch = audit["patch"]
    assert audit["outcome"] == "patch_built"
    item, check = patch["items"][0], patch["reagent_checks"][0]
    assert item["id"] == PATCH_PREFIX + "o1" and item["instance_id"] == "o1"
    assert item["source"] == SOURCE_TAG and item["kind"] == "container"
    assert item["bbox_norm_xyxy"] == [0.2, 0.3, 0.4, 0.8]
    assert check["item_id"] == PATCH_PREFIX + "o1" and check["label_status"] == "missing"
    assert check["label_check_complete"] is False and check["check_type"] == SOURCE_TAG
    assert check["source"] == SOURCE_TAG and "status" not in check and "risk_type" not in check


def test_untrusted_source_yields_uncertain_fallback_end_to_end():
    out = run_rule_reentry_shadow(_base_finding(), {}, _compact())
    assert out["outcome"] == "rule_candidate_not_adoptable"
    assert out["applied"] is False
    assert "status_not_adoptable:uncertain" in out["blocked_reasons"]
    assert out["rule"] is not None and out["rule"]["status"] == "uncertain"
    assert out["rule"]["rule_id"] == "RR-REAGENT-LABEL-001"
    assert "通用 VLM" in out["rule"]["evidence"]
    # 候选确由规则引擎权威产出（RR-*+证据链），但 uncertain 不可采纳 → 只能回退
    assert out["rule_authoritative"] is True
    assert "回退原 finding" in out["bridge_reason"]
    assert out["patched_object_ids"] == [PATCH_PREFIX + "o1"]


def test_multi_object_only_bound_selected():
    compact = _compact()
    compact["inv"] += [
        {"id": "o2", "region": "center", "category": "equipment", "ev": "仪器", "conf": 0.7},
        {"id": "o3", "region": "top_right", "category": "paper_textile", "ev": "纸张", "conf": 0.9},
    ]
    out = run_rule_reentry_shadow(_base_finding(), {}, compact)
    assert out["patched_object_ids"] == [PATCH_PREFIX + "o1"]


def test_empty_compact_no_bound_candidates():
    out = run_rule_reentry_shadow(_base_finding(), {}, {"inv": [], "cls": {}})
    assert out["outcome"] == "no_bound_candidates" and out["patch_keys"] == []


def test_evaluator_error_falls_back():
    def bad(facts):
        raise RuntimeError("boom")
    out = run_rule_reentry_shadow(_base_finding(), {}, _compact(), evaluator=bad)
    assert out["outcome"] == "reentry_fallback"
    assert "evaluator_error" in out["blocked_reasons"] and out["applied"] is False


_RULE_ID_BY_RISK_TYPE = {
    "reagent_management": "RR-REAGENT-LABEL-001",
    "ppe_missing": "RR-PPE-MISSING-001",
}


def _authoritative_row(risk_type):
    return {"risk_type": risk_type, "rule_id": _RULE_ID_BY_RISK_TYPE.get(risk_type, "RR-PPE-MISSING-001"),
            "status": "confirmed", "severity": "high", "confidence": 0.95, "evidence": "规则确认证据",
            "evidence_chain": [{"fact": "injected", "source": "structured_fact"}]}


def test_rule_upgrade_disabled_by_default_and_honoured_when_allowed():
    # EV-09: ppe_missing is explicitly unsupported (no real field mapping). Use a
    # supported risk_type here so this test still covers the allow_rule_upgrade gate.
    compact = _compact()
    base = _base_finding("reagent_management")
    ev = lambda facts: [_authoritative_row("reagent_management")]
    off = run_rule_reentry_shadow(base, {}, compact, evaluator=ev)
    assert off["outcome"] == "rule_upgrade_disabled" and off["applied"] is False
    on = run_rule_reentry_shadow(base, {}, compact, evaluator=ev, allow_rule_upgrade=True)
    assert on["outcome"] == "rule_upgrade_applied" and on["applied"] is True
    assert on["rule"]["rule_id"] == "RR-REAGENT-LABEL-001"
    assert base.status == "uncertain"  # 输入未被改写


def test_patch_id_collision_with_base_rejected():
    base_facts = {"items": [{"id": PATCH_PREFIX + "o1", "kind": "different_row"}]}
    out = run_rule_reentry_shadow(_base_finding(), base_facts, _compact())
    assert out["outcome"] == "patch_validation_failed"
    assert any(r.startswith("id_collision") for r in out["blocked_reasons"])


def test_guard_result_can_be_passed_directly():
    guard = normalize_facts_input(_compact())
    calls = []
    out = run_rule_reentry_shadow(_base_finding(), {}, guard, evaluator=_spy(calls))
    assert out["guard"]["status"] == "ok"
    assert out["outcome"] == "no_rule_candidate" and out["patched_object_ids"] == [PATCH_PREFIX + "o1"]
    assert len(calls) == 1
    merged = calls[0]
    assert merged["items"][0]["source"] == SOURCE_TAG
    assert merged["reagent_checks"][0]["check_type"] == SOURCE_TAG


def test_spill_like_flag_never_self_confirms():
    o = {"id": "o1", "region": "bottom_left", "category": "spill_or_mark", "flags": "liq",
         "ev": "台面有反光的液体滩", "conf": 0.9}
    compact = _compact(o, {"spill_or_obstruction": "candidate_objects:o1"})
    base = _base_finding("spill_or_obstruction")
    out = run_rule_reentry_shadow(base, {}, compact, evaluator=evaluate_risk)
    # patch 只带 liquid_visible，不带 bounded/reflection_only → 不可能被自造 confirmed
    audit = build_facts_patch(normalize_facts_input(compact), "spill_or_obstruction")
    row = audit["patch"]["items"][0]
    assert row["liquid_visible"] is True and "bounded" not in row and "reflection_only" not in row
    assert out["applied"] is False
    assert out["rule"] is None or out["rule"]["status"] != "confirmed"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
