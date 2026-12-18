"""focused/第二意见 facts-only 规则重入桥接器测试（全部合成、离线、shadow_only）。"""
from __future__ import annotations

import copy

from models import RiskFinding
from risk_rules import evaluate_risk
from second_opinion_facts_bridge import MODE, SOURCE, apply_rule_reentry

RULE_ID = "RR-PPE-MISSING-001"


def _base():
    """用真实 risk_rules 生成一个 uncertain 的 RR-PPE-MISSING-001 原 finding。"""
    facts = {
        "scene_zone": "wet_lab",
        "scene_description": "学生在实验台移液操作",
        "zones": {"实验台": "wet_lab"},
        "items": [{"id": "beaker", "kind": "glassware", "name": "烧杯", "evidence": "移液操作", "location": "实验台"}],
        "ppe_checks": [{
            "id": "p1", "location": "实验台", "visible": True, "face_visible": True,
            "hands_visible": True, "body_visible": True, "goggles": None, "gloves": None,
            "coat": None, "confidence": 0.4, "source": "structured_fact", "check_type": "ppe",
        }],
    }
    row = next(r for r in evaluate_risk(facts) if r["rule_id"] == RULE_ID)
    assert row["status"] == "uncertain"
    finding = RiskFinding.from_dict({
        **copy.deepcopy(row), "rule_ids": list(row["matched_rule_ids"]),
        "source_image": "frame.jpg", "rule_status": row["status"], "rule_facts": copy.deepcopy(facts),
    })
    finding.arbitration = {
        "selected_source": "rule_engine", "reason": "original",
        "post_arbitration": {"source": "legacy", "action": "keep", "before": {}, "after": {}},
    }
    return finding, facts

def _confirmed_patch():
    """第二意见只补结构化 PPE 事实：新的人 p2 在实验台操作化学品且明确未戴护目镜。"""
    return {"ppe_checks": [{
        "id": "p2", "location": "实验台", "visible": True, "face_visible": True,
        "hands_visible": True, "body_visible": True, "goggles": False, "gloves": True,
        "coat": True, "chemical_handling": True, "confidence": 0.95,
        "source": "structured_fact", "check_type": "ppe",
    }]}


def _candidate(**over):
    row = {
        "risk_type": "ppe_missing", "rule_id": RULE_ID, "status": "confirmed", "severity": "high",
        "confidence": 0.95, "evidence": "规则证据", "evidence_chain": [{"fact": "rule", "value": True}],
        "rule_ids": [RULE_ID], "matched_rule_ids": [RULE_ID], "location": "实验台",
    }
    row.update(over)
    return row

def test_confirmed_upgrade_is_rule_authoritative_and_preserves_audit():
    base, facts = _base()
    patch = _confirmed_patch()
    base_before, facts_before, patch_before = copy.deepcopy(base), copy.deepcopy(facts), copy.deepcopy(patch)
    out = apply_rule_reentry(base, facts, patch)
    assert out["mode"] == "shadow_only" == MODE
    assert out["applied"] is True and "blocked_reasons" not in out
    new = out["finding"]
    assert isinstance(new, RiskFinding) and new is not base and new is not base_before
    assert (new.status, new.severity, new.confidence) == ("confirmed", "high", 0.95)
    assert new.rule_id == RULE_ID and new.rule_status == "confirmed" and new.needs_human_review is False
    rf = out["rule_finding"]
    assert rf["rule_id"] == RULE_ID and rf["status"] == "confirmed" and rf["evidence_chain"]
    audit = out["audit"]
    assert audit["source"] == SOURCE == "second_opinion:rule_reentry"
    assert audit["rule_id"] == RULE_ID and audit["rule_authoritative"] is True
    assert audit["facts_patch_keys"] == ["ppe_checks"]
    assert audit["before"]["status"] == "uncertain" and audit["after"]["status"] == "confirmed"
    assert audit["after"]["severity"] == "high" and audit["after"]["confidence"] == 0.95
    assert SOURCE in audit["reason"] and RULE_ID in audit["reason"]
    # 保留原 evidence_chain + 规则链（去重并集）
    assert all(e in new.evidence_chain for e in base_before.evidence_chain)
    assert all(e in new.evidence_chain for e in rf["evidence_chain"])
    assert len(new.evidence_chain) > len(base_before.evidence_chain)
    # 原审计保留；新审计命名空间与 post_arbitration 标明 source/rule_id
    arb = new.arbitration
    assert arb["selected_source"] == "rule_engine" and arb["reason"] == "original"
    assert arb["prior_post_arbitration"] == base_before.arbitration["post_arbitration"]
    rec = arb["second_opinion_rule_reentry"]
    assert rec["source"] == SOURCE and rec["rule_id"] == RULE_ID and rec["applied"] is True
    assert rec["before"]["status"] == "uncertain" and rec["after"]["status"] == "confirmed"
    assert arb["post_arbitration"]["source"] == SOURCE and arb["post_arbitration"]["rule_id"] == RULE_ID
    # 合并是 append 而非覆盖：p1 仍在、p2 追加；并深拷贝脱离原对象
    assert [r["id"] for r in new.rule_facts["ppe_checks"]] == ["p1", "p2"]
    assert new.rule_facts["items"] == facts_before["items"]
    assert new.rule_facts["items"][0] is not facts["items"][0]
    assert new.rule_facts is not facts
    # 原对象一律未变
    assert base == base_before and facts == facts_before and patch == patch_before
    # 同一 finding/输入重复调用：确定性且仍不改原对象
    again = apply_rule_reentry(base, facts, patch)
    assert again == out and base == base_before and facts == facts_before

def test_model_direct_status_fields_are_rejected_even_with_useful_facts():
    base, facts = _base()
    before = copy.deepcopy(base)
    cases = [
        ({"status": "confirmed"}, "invalid_field:status"),
        ({"severity": "high", "confidence": 0.99}, "invalid_field:severity"),
        ({"risk_type": "ppe_missing", "rule_id": RULE_ID}, "invalid_field:risk_type"),
        ({"unknown_key": 1}, "invalid_field:unknown_key"),
        ({**_confirmed_patch(), "status": "confirmed"}, "invalid_field:status"),
    ]
    for patch, code in cases:
        out = apply_rule_reentry(base, facts, patch)
        assert out["applied"] is False and out["finding"] == before
        assert code in out["blocked_reasons"]
        assert out["audit"]["rule_authoritative"] is False and out["audit"]["source"] == SOURCE
        assert out["audit"]["before"] == out["audit"]["after"]
        assert out["audit"]["facts_patch_keys"] == []
    nested = copy.deepcopy(_confirmed_patch())
    nested["ppe_checks"][0]["status"] = "confirmed"
    out = apply_rule_reentry(base, facts, nested)
    assert out["applied"] is False and out["finding"] == before
    assert out["blocked_reasons"] == ["forbidden_nested_field:ppe_checks[0].status"]
    assert out["audit"]["rule_authoritative"] is False and base == before

def test_rule_reentry_still_uncertain_or_rejected_never_changes():
    base, facts = _base()
    before = copy.deepcopy(base)
    uncertain_patch = _confirmed_patch()
    uncertain_patch["ppe_checks"][0]["confidence"] = 0.5
    out = apply_rule_reentry(base, facts, uncertain_patch)
    assert out["applied"] is False and out["finding"] == before
    assert "status_not_adoptable:uncertain" in out["blocked_reasons"]
    assert out["audit"]["rule_authoritative"] is True
    assert out["audit"]["before"] == out["audit"]["after"]
    rejected_patch = _confirmed_patch()
    rejected_patch["ppe_checks"][0]["zone"] = "office"
    out2 = apply_rule_reentry(base, facts, rejected_patch)
    assert out2["applied"] is False and out2["finding"] == before
    assert "status_not_adoptable:rejected" in out2["blocked_reasons"]
    only_rejected = apply_rule_reentry(
        base, facts, _confirmed_patch(),
        evaluator=lambda merged: [_candidate(status="rejected", severity="uncertain", confidence=0.0)],
    )
    assert only_rejected["applied"] is False and only_rejected["finding"] == before
    assert only_rejected["blocked_reasons"] == ["invalid_severity:uncertain", "status_not_adoptable:rejected"]
    assert only_rejected["audit"]["rule_authoritative"] is True and base == before

def test_dangerous_patch_cannot_overwrite_downgrade_or_duplicate_old_facts():
    base, facts = _base()
    before, facts_before = copy.deepcopy(base), copy.deepcopy(facts)
    override_item = {"items": [{"id": "beaker", "kind": "glassware", "name": "水", "evidence": "无水", "location": "实验台"}]}
    out = apply_rule_reentry(base, facts, override_item)
    assert out["applied"] is False and out["finding"] == before
    assert out["blocked_reasons"] == ["id_collision:items:beaker"]
    out = apply_rule_reentry(base, facts, {"scene_zone": "office"})
    assert out["applied"] is False and out["blocked_reasons"] == ["scalar_override:scene_zone"]
    out = apply_rule_reentry(base, facts, {"zones": {"实验台": "office"}})
    assert out["applied"] is False and out["blocked_reasons"] == ["zone_override:实验台"]
    out = apply_rule_reentry(base, facts, {"items": [copy.deepcopy(facts["items"][0])]})
    assert out["applied"] is False and out["blocked_reasons"] == ["patch_no_new_facts"]
    assert out["finding"] == before and out["audit"]["facts_patch_keys"] == ["items"]
    dup = {"ppe_checks": [{"id": "x", "visible": True, "goggles": False}, {"id": "x", "visible": True, "goggles": True}]}
    out = apply_rule_reentry(base, facts, dup)
    assert out["applied"] is False and out["blocked_reasons"] == ["patch_conflict:ppe_checks:x"]
    assert base == before and facts == facts_before

def test_evaluator_exception_and_non_rule_candidates_fallback():
    base, facts = _base()
    before, patch = copy.deepcopy(base), _confirmed_patch()

    def boom(merged):
        raise RuntimeError("boom")

    raised = apply_rule_reentry(base, facts, patch, evaluator=boom)
    assert raised["applied"] is False and raised["finding"] == before
    assert raised["blocked_reasons"] == ["evaluator_error"]
    assert raised["audit"]["before"] == raised["audit"]["after"]
    assert raised["audit"]["facts_patch_keys"] == ["ppe_checks"] and raised["audit"]["rule_authoritative"] is False
    timed = apply_rule_reentry(base, facts, patch, evaluator=lambda merged: (_ for _ in ()).throw(TimeoutError()))
    assert timed["blocked_reasons"] == ["evaluator_timeout"] and timed["finding"] == before
    nonlist = apply_rule_reentry(base, facts, patch, evaluator=lambda merged: _candidate())
    assert nonlist["blocked_reasons"] == ["evaluator_non_list"] and nonlist["finding"] == before
    empty = apply_rule_reentry(base, facts, patch, evaluator=lambda merged: [])
    assert empty["blocked_reasons"] == ["no_rule_candidate"] and empty["finding"] == before
    other = apply_rule_reentry(base, facts, patch, evaluator=lambda merged: [_candidate(risk_type="food_or_drink")])
    assert other["blocked_reasons"] == ["no_rule_candidate"] and other["finding"] == before
    fake = apply_rule_reentry(base, facts, patch, evaluator=lambda merged: [_candidate(rule_id="MODEL-OPINION", evidence_chain=[])])
    assert fake["applied"] is False and fake["finding"] == before
    assert "not_rule_authoritative" in fake["blocked_reasons"] and fake["audit"]["rule_authoritative"] is False
    garbage = apply_rule_reentry(base, facts, patch, evaluator=lambda merged: [_candidate(rule_id="RR-FAKE-999")])
    assert garbage["applied"] is False and garbage["finding"] == before
    assert garbage["blocked_reasons"] == ["unknown_rule_id"]
    assert garbage["audit"]["rule_authoritative"] is True and garbage["audit"]["applied"] is False
    # evaluator 只拿到合并后的深拷贝，篡改它不污染 base
    seen = {}

    def spy(merged):
        seen["ids"] = [r["id"] for r in merged["ppe_checks"]]
        merged["items"][0]["name"] = "被污染"
        merged["ppe_checks"].append({"id": "evil"})
        return []

    apply_rule_reentry(base, facts, patch, evaluator=spy)
    assert seen["ids"] == ["p1", "p2"]
    assert facts["items"][0]["name"] == "烧杯" and len(facts["ppe_checks"]) == 1 and base == before

def test_deepcopy_idempotence_and_upgrade_switch():
    base, facts = _base()
    before_base, before_facts, patch = copy.deepcopy(base), copy.deepcopy(facts), _confirmed_patch()
    out = apply_rule_reentry(base, facts, patch)
    merged = copy.deepcopy(out["finding"].rule_facts)
    # 篡改输出副本，不能影响输入或后续结果
    out["finding"].evidence_chain.append({"fact": "tampered"})
    out["finding"].rule_facts["items"][0]["name"] = "tampered"
    out["rule_finding"]["status"] = "rejected"
    assert base == before_base and facts == before_facts
    out2 = apply_rule_reentry(base, facts, patch)
    assert out2["finding"].evidence_chain is not base.evidence_chain
    assert out2["finding"].evidence_chain[0] is not base.evidence_chain[0]
    assert out2["finding"].rule_facts["items"][0] is not facts["items"][0]
    # 已应用 finding + 已合并 facts 再投同一 patch：无新事实、不改动、不重复 append
    again = apply_rule_reentry(out2["finding"], merged, patch)
    assert again["applied"] is False and again["finding"] == out2["finding"]
    assert again["blocked_reasons"] == ["patch_no_new_facts"]
    assert [r["id"] for r in again["finding"].rule_facts["ppe_checks"]] == ["p1", "p2"]
    # 对已升级 finding 用原 base_facts 重放：规则候选与原结论一致 → no_change
    replay = apply_rule_reentry(out2["finding"], facts, patch)
    assert replay["applied"] is False and replay["finding"] == out2["finding"]
    assert replay["blocked_reasons"] == ["rule_candidate_no_change"]
    assert replay["audit"]["rule_authoritative"] is True
    # allow_rule_upgrade=False：权威规则候选的升级也被拦住，回退原 finding
    blocked = apply_rule_reentry(base, facts, patch, allow_rule_upgrade=False)
    assert blocked["applied"] is False and blocked["finding"] == before_base
    assert blocked["blocked_reasons"] == ["rule_upgrade_disabled"]
    assert blocked["audit"]["rule_authoritative"] is True and blocked["audit"]["rule_id"] == RULE_ID
    assert blocked["rule_finding"]["status"] == "confirmed"
    assert base == before_base and facts == before_facts

def _flammable_base():
    facts = {"scene_zone": "wet_lab", "items": [
        {"id": "heat", "kind": "heat_source", "name": "酒精灯", "active": True, "confidence": 0.95, "location": "实验台左侧"},
        {"id": "fuel", "kind": "reagent_container", "name": "试剂瓶", "hazard_class": "flammable", "identity_source": "vlm", "inventory_id": "inv-ethanol", "confidence": 0.9, "location": "实验台右侧"},
    ], "relations": [{"left_id": "heat", "right_id": "fuel", "distance_cm": 30, "distance_verified": True, "same_surface": True, "protective_barrier": False, "confidence": 0.9}]}
    row = next(r for r in evaluate_risk(facts) if r["rule_id"] == "RR-FLAMMABLE-HEAT-001")
    assert row["status"] == "uncertain"
    return RiskFinding.from_dict({**row, "rule_ids": list(row["matched_rule_ids"]), "source_image": "f.jpg", "rule_status": row["status"], "rule_facts": copy.deepcopy(facts)}), facts

def test_flammable_identity_gate_rescued_by_inventory_fact_only():
    base, facts = _flammable_base()
    before = copy.deepcopy(base)
    out = apply_rule_reentry(base, facts, {"inventory": [{"item_id": "inv-ethanol", "name": "乙醇", "hazard_class": "flammable", "confidence": 0.95}]})
    assert out["applied"] is True and (out["finding"].status, out["finding"].severity) == ("confirmed", "high")
    assert out["finding"].rule_id == "RR-FLAMMABLE-HEAT-001" and out["finding"].confidence >= 0.7
    assert out["audit"]["rule_authoritative"] is True and out["audit"]["facts_patch_keys"] == ["inventory"]
    assert out["audit"]["before"]["status"] == "uncertain" and out["audit"]["after"]["status"] == "confirmed"
    assert [r["id"] for r in out["finding"].rule_facts["items"]] == ["heat", "fuel"]
    assert "inventory" not in facts and base == before
    # 只给空 inventory（没有新身份事实）→ 不重入、不升级
    noop = apply_rule_reentry(base, facts, {"inventory": []})
    assert noop["applied"] is False and noop["finding"] == before and noop["blocked_reasons"] == ["patch_no_new_facts"]
