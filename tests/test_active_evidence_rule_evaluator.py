"""A2 active-evidence facts → 确定性 risk_rules evaluator 的合成单测（全离线；无 API/无 IO）。

覆盖：默认 off、compact spill 正常权威回写、未知/不完整 fail-closed、compact reagent 不可信不升级、
缺/歧义 item、非法字段/空/畸形封装、内部与 base 冲突、通用 facts 白名单与来源中和、
rule_id/质量/归因/只升不降门、非法规则输出与异常、observed 形态、输入深拷贝、active_evidence
apply_rule_reentry 对篡改结果的兜底。全部样例为合成，不代表真实准确率/收益。
"""
import copy

import pytest

import active_evidence as ae
import active_evidence_rule_evaluator as aer
from risk_rules import MIN_FACT_CONFIDENCE, evaluate_risk

ON = {"enabled": True}
RID_SPILL_OBS = "RR-SPILL-OBSTRUCTION-001"
RID_SPILL_LIQ = "RR-SPILL-LIQUID-001"
RID_REAG = "RR-REAGENT-LABEL-001"
RT_SPILL = "spill_or_obstruction"
RT_REAG = "reagent_management"
_MISSING = object()


def finding(rule_id=RID_SPILL_OBS, risk_type=RT_SPILL, status="uncertain", severity="uncertain",
            confidence=0.45, **over):
    row = {
        "rule_id": rule_id, "risk_type": risk_type, "status": status, "severity": severity,
        "confidence": confidence, "uncertainty": "合成样例", "bbox": [0, 269, 78, 399],
        "source_image": "synthetic_a2.jpg", "location": "合成位置",
    }
    row.update(over)
    return row


def payload(rule_id, risk_type, *, index=0):
    return {
        "finding_ref": {"rule_id": rule_id, "risk_type": risk_type, "index": index},
        "request_id": f"ae:{index}:{rule_id}", "source": "active_evidence",
    }


def ev_facts(rule_id, risk_type, facts, **over):
    p = payload(rule_id, risk_type)
    p["facts"] = facts
    p.update(over)
    return p


def ev_observed(rule_id, risk_type, observed, evidence=_MISSING, **over):
    p = payload(rule_id, risk_type)
    p["observed"] = observed
    if evidence is not _MISSING:
        p["evidence"] = evidence
    p.update(over)
    return p


def context_obstruction():
    """独立可信上下文：场景描述+物品清单（由 base_facts 提供，不由 A2 patch 提供）。"""
    return {
        "scene_description": "实验室通道，工作台之间堆有杂物，仅容一人侧身通过",
        "items": [{"id": "box1", "kind": "cardboard", "name": "纸箱堆", "evidence": "通道内堆叠的纸箱",
                   "confidence": 0.9, "location": "通道"}],
    }


def context_reagent(**item_over):
    item = {"id": "r1", "kind": "reagent_container", "name": "丙酮", "hazard_class": "flammable",
            "placement": "shelf", "label_region_visible": True, "confidence": 0.9, "location": "试剂架"}
    item.update(item_over)
    return {"items": [item]}


def assert_fail_closed(out, expected_reason=None):
    assert out["rule_authoritative"] is False
    assert "result" not in out
    for key in ("status", "severity", "confidence", "finding", "findings", "evidence_chain"):
        assert key not in out
    assert isinstance(out["reason_code"], str) and out["reason_code"]
    assert out["audit"]["rule_authoritative"] is False
    if expected_reason is not None:
        assert out["reason_code"] == expected_reason


OBSTRUCTION_FACTS = {
    "liquid_or_spill_visible": False, "obstruction_visible": True, "blocks_path": True,
    "visible_evidence": "裁剪图中可见堆叠的纸箱，占据通道，阻碍通行", "confidence": 0.88,
}
REAGENT_FACTS = {
    "label_status": "illegible", "label_text": "",
    "visible_evidence": "瓶身标签字迹模糊无法辨认", "confidence": 0.85,
}


def test_default_off_shadow_module_never_auto_runs(monkeypatch):
    # 模块自身默认关：仅 shadow 常量；未被 active_evidence 默认路径引用。
    assert aer.MODE == "shadow_only" and aer.DEFAULT_ENABLED is False
    ev = aer.make_rule_evaluator()
    assert ev.mode == "shadow_only" and ev.enabled is False and ev.__name__ == "active_evidence_rule_evaluator"
    with pytest.raises(TypeError):
        aer.make_rule_evaluator(base_facts=[])
    with pytest.raises(TypeError):
        aer.make_rule_evaluator(item_id=123)
    rows = [finding()]
    calls = {"llm": 0, "eval": 0, "rules": 0}

    def llm(req):
        calls["llm"] += 1
        return {"facts": OBSTRUCTION_FACTS}

    def dummy_eval(f, p):
        calls["eval"] += 1
        return {"rule_authoritative": True, "result": {"status": "confirmed", "severity": "high", "confidence": 0.99}}

    spy_ev = aer.make_rule_evaluator(base_facts=context_obstruction(),
                                    rule_evaluator=lambda ff: calls.__setitem__("rules", calls["rules"] + 1) or evaluate_risk(ff))
    out = ae.run_active_evidence(rows, (640, 480), llm=llm, evaluator=spy_ev)  # cfg=None → disabled
    assert out["mode"] == "disabled" and out["enabled"] is False and out["changed"] is False
    assert out["findings"] == rows and calls == {"llm": 0, "eval": 0, "rules": 0}
    out2 = ae.run_active_evidence(rows, (640, 480), llm=llm, evaluator=dummy_eval, cfg={"enabled": False})
    assert out2["mode"] == "disabled" and out2["findings"] == rows and calls["eval"] == 0 and calls["llm"] == 0


def test_compact_spill_obstruction_authoritative_end_to_end():
    ctx = context_obstruction()
    rows = [finding(rule_facts=copy.deepcopy(ctx))]
    orig = copy.deepcopy(rows)
    reqs = []

    def llm(req):
        reqs.append(copy.deepcopy(req))
        return {"facts": copy.deepcopy(OBSTRUCTION_FACTS), "usage": {"total_tokens": 123}}

    out = ae.run_active_evidence(rows, (640, 480), llm=llm, evaluator=aer.make_rule_evaluator(), cfg=ON)
    # 原输入不改；不新增 finding；规则回写目标副本
    assert rows == orig and out["findings"] != rows and out["findings"][0] is not rows[0]
    assert len(out["findings"]) == 1 and out["changed"] is True and out["mode"] == "executed"
    top = out["findings"][0]
    assert (top["status"], top["severity"], top["confidence"]) == ("confirmed", "high", 0.88)
    assert top["rule_authoritative"] is True and top["needs_human_review"] is False
    assert top["rule_id"] == RID_SPILL_OBS and top["risk_type"] == RT_SPILL
    assert top["evidence"] == "物品明确阻塞通道、行走路径或出口，且通过场景/物品清单交叉印证"
    assert top["uncertainty"] == ""
    assert top["active_evidence"][-1]["event"] == "rule_reentry" and top["active_evidence"][-1]["rule_authoritative"] is True
    assert top["active_evidence"][-1]["source"] == "active_evidence"
    assert top["active_evidence"][-1]["before"]["status"] == "uncertain" and top["active_evidence"][-1]["after"]["status"] == "confirmed"
    res = out["results"][0]
    assert res["reentry"] == "rule_authoritative" and res["after"] == {"status": "confirmed", "severity": "high", "confidence": 0.88, "uncertainty": ""}
    reentry = [a for a in out["audit"] if a["event"] == "reentry"]
    # active_evidence 的 reentry 审计记录用 reason_code="rule_authoritative" 标识规则回写
    # （rule_authoritative=True 落在副本 finding.active_evidence[-1]，见上方断言）。
    assert len(reentry) == 1 and reentry[0]["reason_code"] == "rule_authoritative"
    assert reentry[0]["before"]["status"] == "uncertain" and reentry[0]["after"]["status"] == "confirmed"
    patch = out["facts_patch"][f"ae:0:{RID_SPILL_OBS}"]
    assert patch["facts"] == OBSTRUCTION_FACTS and patch["source"] == "active_evidence" and out["patches"] == [patch]

    # evaluator 返回形态：权威仅来自规则；顶层不得出现 status/severity/confidence
    direct = aer.evaluate_active_evidence(rows[0], copy.deepcopy(patch), base_facts=ctx)
    assert direct["rule_authoritative"] is True and direct["reason_code"] == "rule_authoritative"
    for key in ("status", "severity", "confidence", "finding", "findings", "evidence_chain"):
        assert key not in direct
    assert direct["result"] == {
        "rule_id": RID_SPILL_OBS, "risk_type": RT_SPILL, "status": "confirmed", "severity": "high",
        "confidence": 0.88, "evidence": "物品明确阻塞通道、行走路径或出口，且通过场景/物品清单交叉印证", "uncertainty": "",
    }
    audit = direct["audit"]
    assert audit["rule_authoritative"] is True and audit["source"] == aer.EVALUATOR_SOURCE
    assert audit["before"] == {"status": "uncertain", "severity": "uncertain", "confidence": 0.45}
    assert audit["after"] == {"status": "confirmed", "severity": "high", "confidence": 0.88}
    assert audit["attributable_to_patch"] is True and audit["baseline_rule_candidate"] is None
    assert audit["fact_shape"] == "compact" and audit["patch_form"] == "facts"
    assert audit["facts_meta"]["compact_shape"] == "spill_obstruction"
    assert audit["facts_meta"]["target_item_id"] if "target_item_id" in audit["facts_meta"] else True
    assert audit["rule_candidate"]["rule_id"] == RID_SPILL_OBS and audit["rule_candidate"]["status"] == "confirmed"
    assert audit["facts_meta"]["mapped_rows"] == [f"obstructions:ae_obstruction_{audit['facts_meta']['mapped_rows'][0].split('_')[-1]}"]
    # 对照：同一 facts 在确定性规则下确实产出该 RR confirmed（非本模块自造结论）
    merged_ctx = {**ctx, "obstructions": [{"id": "probe", "kind": "obstruction", "obstructs": True, "blocks_path": True,
                                           "confidence": 0.88, "evidence": "裁剪图中可见堆叠的纸箱，占据通道，阻碍通行"}]}
    rule_rows = [r for r in evaluate_risk(merged_ctx) if r["rule_id"] == RID_SPILL_OBS]
    assert len(rule_rows) == 1 and rule_rows[0]["status"] == "confirmed" and rule_rows[0]["severity"] == "high"
    assert rule_rows[0]["confidence"] == 0.88 and rule_rows[0]["evidence"] == top["evidence"]


def test_compact_spill_incomplete_unknown_or_unbacked_is_never_authoritative():
    ctx = context_obstruction()
    f_obs = finding()
    f_liq = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)
    p_obs = ev_facts(RID_SPILL_OBS, RT_SPILL, OBSTRUCTION_FACTS)
    # 无独立上下文：A2 纸箱/通道描述不能自证阻塞 → 规则 uncertain → 不采纳
    out = aer.evaluate_active_evidence(f_obs, p_obs)
    assert_fail_closed(out, "rule_candidate_not_adoptable:uncertain")
    assert "缺少场景或物品清单交叉印证" in out["audit"]["rule_candidate"]["evidence"]
    # blocks_path=unknown：路径影响未知 → uncertain → 不采纳
    p_unknown = ev_facts(RID_SPILL_OBS, RT_SPILL, {**OBSTRUCTION_FACTS, "blocks_path": "unknown"})
    out = aer.evaluate_active_evidence(f_obs, p_unknown, base_facts=ctx)
    assert_fail_closed(out, "rule_candidate_not_adoptable:uncertain")
    # 仅 liquid_visible=true：缺 bounded/reflection_only → uncertain；本模块不补造这些字段
    p_liq = ev_facts(RID_SPILL_LIQ, RT_SPILL, {
        "liquid_or_spill_visible": True, "obstruction_visible": False, "blocks_path": "unknown",
        "visible_evidence": "裁剪图中可见台面液体洒漏", "confidence": 0.9,
    })
    out = aer.evaluate_active_evidence(f_liq, p_liq, base_facts=ctx)
    assert_fail_closed(out, "rule_candidate_not_adoptable:uncertain")
    assert "边界或反光排除事实不足" in out["audit"]["rule_candidate"]["evidence"]
    # 全部 unknown/false：无正向观察 → 不重判
    p_none = ev_facts(RID_SPILL_OBS, RT_SPILL, {
        "liquid_or_spill_visible": False, "obstruction_visible": "unknown", "blocks_path": "unknown",
        "visible_evidence": "画面未见明确异常", "confidence": 0.6,
    })
    out = aer.evaluate_active_evidence(f_obs, p_none, base_facts=ctx)
    assert_fail_closed(out, "no_positive_observation")
    # 端到端：liquid-only 不改变 finding，走 facts_only 审计；facts_patch 仍保留为观察
    out_e = ae.run_active_evidence([dict(f_liq)], (640, 480),
                                   llm=lambda req: {"facts": copy.deepcopy(p_liq["facts"])},
                                   evaluator=aer.evaluate_active_evidence, cfg=ON)
    assert out_e["changed"] is False and out_e["findings"] == [f_liq]
    assert out_e["results"][0]["reentry"] == "facts_only" and out_e["results"][0]["status"] == "adopted"
    fo = [a for a in out_e["audit"] if a["event"] == "facts_only"]
    assert len(fo) == 1 and fo[0]["reason_code"] == "rule_candidate_not_adoptable:uncertain"
    assert out_e["facts_patch"][f"ae:0:{RID_SPILL_LIQ}"]["facts"]["liquid_or_spill_visible"] is True


def test_generic_spills_are_adjudicated_only_by_deterministic_rule(): 
    f_liq = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)
    row = {"id": "sp1", "kind": "liquid_spill", "liquid_visible": True, "bounded": True, "reflection_only": False,
           "confidence": 0.9, "evidence": "台面可见有边界的液体滩", "location": "实验台", "source": "structured_fact"}
    p = ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [row]})
    out = aer.evaluate_active_evidence(f_liq, p)
    assert out["rule_authoritative"] is True
    assert out["result"] == {
        "rule_id": RID_SPILL_LIQ, "risk_type": RT_SPILL, "status": "confirmed", "severity": "medium",
        "confidence": 0.9, "evidence": "可见有边界的液体滩，且已排除反光/阴影", "uncertainty": "",
    }
    assert out["audit"]["fact_shape"] == "generic" and out["audit"]["facts_meta"]["generic_keys"] == ["spills"]
    # 缺 bounded 或缺 reflection_only=false：规则只给 uncertain → 不采纳
    for missing_key in ("bounded", "reflection_only"):
        incomplete = {k: v for k, v in row.items() if k != missing_key}
        out2 = aer.evaluate_active_evidence(f_liq, ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [incomplete]}))
        assert_fail_closed(out2, "rule_candidate_not_adoptable:uncertain")
        assert out2["audit"]["rule_candidate"]["status"] == "uncertain"
    # 端到端：通用 facts → 规则确认 → apply_rule_reentry 写回副本；只改目标，不新增 finding
    rows = [finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)]
    orig = copy.deepcopy(rows)
    out_e = ae.run_active_evidence(rows, (640, 480), llm=lambda req: {"facts": {"spills": [copy.deepcopy(row)]}},
                                   evaluator=aer.evaluate_active_evidence, cfg=ON)
    assert rows == orig and out_e["changed"] is True and len(out_e["findings"]) == 1
    top = out_e["findings"][0]
    assert (top["status"], top["severity"], top["confidence"]) == ("confirmed", "medium", 0.9)
    assert top["rule_authoritative"] is True and top["evidence"] == "可见有边界的液体滩，且已排除反光/阴影"
    assert top["rule_id"] == RID_SPILL_LIQ
    assert out_e["results"][0]["reentry"] == "rule_authoritative"


def test_compact_reagent_label_observation_is_never_promoted_by_generic_vlm():
    base = context_reagent()
    f = finding(rule_id=RID_REAG, risk_type=RT_REAG, item_id="r1")
    p = ev_facts(RID_REAG, RT_REAG, copy.deepcopy(REAGENT_FACTS))
    captured = []

    def rule_spy(ff):
        captured.append(copy.deepcopy(ff))
        return evaluate_risk(ff)

    ev = aer.make_rule_evaluator(base_facts=base, rule_evaluator=rule_spy)
    out = ev(f, p)
    assert_fail_closed(out, "rule_candidate_not_adoptable:uncertain")
    cand = out["audit"]["rule_candidate"]
    assert cand["rule_id"] == RID_REAG and cand["status"] == "uncertain" and cand["severity"] == "uncertain"
    assert "通用 VLM 或非专用预检查" in cand["evidence"]
    assert out["audit"]["facts_meta"]["compact_shape"] == "reagent_label"
    assert out["audit"]["facts_meta"]["label_check_complete"] is False
    # 传给确定性规则的检查行：来源/类型被固定为不可信；A2 永远不能声明完整标签检查
    assert len(captured) == 1
    row = captured[0]["reagent_checks"][0]
    assert row["source"] == "active_evidence" and row["check_type"] == "a2_visible_observation"
    assert row["label_check_complete"] is False and row["label_status"] == "illegible" and row["item_id"] == "r1"
    assert "label_region_visible" not in row and "ghs_visible" not in row
    assert captured[0]["items"][0]["name"] == "丙酮"
    # 端到端：原始 finding 完全不变，facts_only 审计带本 evaluator 的 reason_code
    orig = copy.deepcopy(f)
    out_e = ae.run_active_evidence([f], (640, 480), llm=lambda req: {"facts": copy.deepcopy(REAGENT_FACTS)},
                                   evaluator=ev, cfg=ON)
    assert out_e["changed"] is False and out_e["findings"] == [orig] and f == orig
    assert out_e["results"][0]["reentry"] == "facts_only" and out_e["results"][0]["status"] == "adopted"
    fo = [a for a in out_e["audit"] if a["event"] == "facts_only"]
    assert len(fo) == 1 and fo[0]["reason_code"] == "rule_candidate_not_adoptable:uncertain"
    assert out_e["facts_patch"][f"ae:0:{RID_REAG}"]["facts"]["label_status"] == "illegible"


def test_compact_reagent_missing_or_ambiguous_item_fails_closed():
    f = finding(rule_id=RID_REAG, risk_type=RT_REAG, item_id="r1")
    p = ev_facts(RID_REAG, RT_REAG, copy.deepcopy(REAGENT_FACTS))
    out = aer.evaluate_active_evidence(f, p)
    assert_fail_closed(out, "missing_item:finding.item_id=r1")
    f2 = finding(rule_id=RID_REAG, risk_type=RT_REAG)  # 无目标提示
    out2 = aer.evaluate_active_evidence(f2, p)
    assert_fail_closed(out2, "missing_item:no_items")
    base2 = {"items": [{"id": "r1", "kind": "reagent_container", "name": "丙酮"},
                       {"id": "r2", "kind": "reagent_container", "name": "乙醇"}]}
    out3 = aer.evaluate_active_evidence(f2, p, base_facts=base2)
    assert_fail_closed(out3, "ambiguous_target_item")
    out4 = aer.evaluate_active_evidence(f2, p, base_facts=base2, item_id="r2")
    assert_fail_closed(out4, "rule_candidate_not_adoptable:uncertain")
    assert out4["audit"]["facts_meta"]["target_item_id"] == "r2"
    # 通用 reagent_checks 引用不存在的 item：不落 orphan 猜测，直接 fail-closed
    pg = ev_facts(RID_REAG, RT_REAG, {"reagent_checks": [{
        "id": "chk1", "item_id": "nope", "label_status": "missing", "label_check_complete": True,
        "label_region_visible": True, "ghs_visible": False, "confidence": 0.95, "evidence": "标签缺失",
    }]})
    out5 = aer.evaluate_active_evidence(f2, pg, base_facts=context_reagent())
    assert_fail_closed(out5, "missing_item:reagent_checks:nope")
    # 通用 reagent_checks 缺显式 item 引用
    pg2 = ev_facts(RID_REAG, RT_REAG, {"reagent_checks": [{
        "id": "chk2", "label_status": "missing", "label_check_complete": True, "confidence": 0.95,
        "label_region_visible": True, "ghs_visible": False, "evidence": "标签缺失",
    }]})
    out6 = aer.evaluate_active_evidence(f2, pg2, base_facts=context_reagent())
    assert_fail_closed(out6, "missing_item_reference:reagent_checks:chk2")


@pytest.mark.parametrize("facts,expected", [
    ({"visible_evidence": "标签字迹模糊", "confidence": 0.85}, "missing_label_status"),
    ({"label_status": "unknown", "visible_evidence": "看不清", "confidence": 0.6}, "label_status_unknown"),
    ({"label_status": "present", "label_text": "丙酮", "visible_evidence": "标签字迹清晰可读：丙酮", "confidence": 0.85},
     "label_status_present_no_violation"),
    ({"label_status": "maybe", "visible_evidence": "标签模糊", "confidence": 0.8}, "invalid_label_status"),
    ({"label_status": True, "visible_evidence": "标签模糊", "confidence": 0.8}, "invalid_type:label_status"),
    ({"label_status": "illegible", "label_text": 123, "visible_evidence": "标签模糊", "confidence": 0.8},
     "invalid_type:label_text"),
    ({"label_status": "illegible", "label_text": "", "confidence": 0.85}, "missing_visible_evidence"),
    ({"label_status": "illegible", "label_text": "", "visible_evidence": "   ", "confidence": 0.85},
     "missing_visible_evidence"),
    ({"label_status": "illegible", "label_text": "", "visible_evidence": "标签字迹模糊"}, "invalid_confidence"),
    ({"label_status": "illegible", "label_text": "", "visible_evidence": "标签字迹模糊", "confidence": True},
     "invalid_confidence"),
    ({"label_status": "illegible", "label_text": "", "visible_evidence": "标签字迹模糊", "confidence": 1.2},
     "invalid_confidence"),
    ({"label_status": "illegible", "label_text": "", "visible_evidence": "标签字迹模糊", "confidence": "0.85"},
     "invalid_confidence"),
    ({"label_status": "illegible", "label_text": "", "visible_evidence": "标签字迹模糊", "confidence": 0.85,
      "diagnosis": "confirmed"}, "invalid_field:diagnosis"),
    ({"label_status": "illegible", "label_text": "", "visible_evidence": "标签字迹模糊", "confidence": 0.85,
      "status": "confirmed"}, "forbidden_field:status"),
    ({"label_status": "illegible", "label_text": "", "visible_evidence": "标签字迹模糊", "confidence": 0.85,
      "rule_id": RID_REAG}, "forbidden_field:rule_id"),
])
def test_compact_reagent_invalid_unsupported_unknown_fields_fail_closed(facts, expected):
    f = finding(rule_id=RID_REAG, risk_type=RT_REAG, item_id="r1")
    out = aer.evaluate_active_evidence(f, ev_facts(RID_REAG, RT_REAG, facts), base_facts=context_reagent())
    assert_fail_closed(out, expected)
    assert out["audit"]["rule_authoritative"] is False


@pytest.mark.parametrize("facts,expected", [
    ({"obstruction_visible": True, "blocks_path": True, "confidence": 0.8}, "missing_visible_evidence"),
    ({"obstruction_visible": True, "blocks_path": True, "visible_evidence": "纸箱"}, "invalid_confidence"),
    ({"obstruction_visible": "yes", "blocks_path": True, "visible_evidence": "纸箱", "confidence": 0.8},
     "invalid_spill_flag:obstruction_visible"),
    ({"obstruction_visible": True, "blocks_path": 1, "visible_evidence": "纸箱", "confidence": 0.8},
     "invalid_spill_flag:blocks_path"),
    ({"label_status": "illegible", "visible_evidence": "x", "confidence": 0.8}, "invalid_field:label_status"),
    ({"obstruction_visible": True, "blocks_path": True, "visible_evidence": "纸箱", "confidence": 0.8,
      "hidden": "x"}, "invalid_field:hidden"),
    ({"visible_evidence": "x", "confidence": 0.8}, "missing_spill_facts"),
])
def test_compact_spill_invalid_unknown_fields_fail_closed(facts, expected):
    f = finding()
    out = aer.evaluate_active_evidence(f, ev_facts(RID_SPILL_OBS, RT_SPILL, facts), base_facts=context_obstruction())
    assert_fail_closed(out, expected)


def test_other_compact_risk_types_only_have_free_text_and_fail_closed():
    f = finding(rule_id="RR-FLAMMABLE-HEAT-001", risk_type="flammable_near_heat")
    p = ev_facts("RR-FLAMMABLE-HEAT-001", "flammable_near_heat",
                 {"visible_evidence": "裁剪图里可见酒精灯旁有一瓶液体", "confidence": 0.9})
    out = aer.evaluate_active_evidence(f, p)
    assert_fail_closed(out, "insufficient_structured_facts")
    # 标错风险类型的 compact 字段：拒收，不套用到其它规则
    p2 = ev_facts("RR-FLAMMABLE-HEAT-001", "flammable_near_heat",
                  {"label_status": "illegible", "visible_evidence": "x", "confidence": 0.9})
    out2 = aer.evaluate_active_evidence(f, p2)
    assert_fail_closed(out2, "invalid_field:label_status")


def test_conflicts_internal_base_and_envelope_are_rejected():
    # 1) A2 内部：missing/illegible 与可读 label_text 冲突
    f = finding(rule_id=RID_REAG, risk_type=RT_REAG, item_id="r1")
    out = aer.evaluate_active_evidence(f, ev_facts(RID_REAG, RT_REAG, {
        "label_status": "missing", "label_text": "丙酮 500mL", "visible_evidence": "标签缺失", "confidence": 0.9,
    }), base_facts=context_reagent())
    assert_fail_closed(out, "conflict:label_status_vs_label_text")
    # 2) 与 base 既有标签正面事实冲突（不覆盖旧事实、不降级）
    out = aer.evaluate_active_evidence(f, ev_facts(RID_REAG, RT_REAG, {
        "label_status": "missing", "label_text": "", "visible_evidence": "瓶身标签缺失，未见标签", "confidence": 0.9,
    }), base_facts=context_reagent(label_status="present", label_text="丙酮 500mL", ghs_visible=True))
    assert_fail_closed(out, "conflict_with_base_facts:base_label_positive")
    # 3) base 有可见 GHS 却报 missing
    base_ghs = {"items": [{"id": "r1", "kind": "reagent_container", "name": "丙酮", "ghs_visible": True,
                           "placement": "shelf", "confidence": 0.9}]}
    out = aer.evaluate_active_evidence(f, ev_facts(RID_REAG, RT_REAG, {
        "label_status": "missing", "label_text": "", "visible_evidence": "标签缺失", "confidence": 0.9,
    }), base_facts=base_ghs)
    assert_fail_closed(out, "conflict_with_base_facts:base_ghs_visible")
    # 4) A2 报 present 但 base 明确 missing（不同结论冲突）
    base_neg = {"items": [{"id": "r1", "kind": "reagent_container", "name": "丙酮", "label_status": "missing",
                           "placement": "shelf", "confidence": 0.9}]}
    out = aer.evaluate_active_evidence(f, ev_facts(RID_REAG, RT_REAG, {
        "label_status": "present", "label_text": "丙酮", "visible_evidence": "标签清晰可读", "confidence": 0.9,
    }), base_facts=base_neg)
    assert_fail_closed(out, "conflict_with_base_facts:base_label_negative")
    # 5) 同一容器两个可读文本不一致
    out = aer.evaluate_active_evidence(f, ev_facts(RID_REAG, RT_REAG, {
        "label_status": "present", "label_text": "乙醇", "visible_evidence": "标签清晰可读：乙醇", "confidence": 0.9,
    }), base_facts=context_reagent(label_status="present", label_text="丙酮"))
    assert_fail_closed(out, "conflict_with_base_facts:label_text_mismatch")
    # 6) blocks_path=true 却无可见障碍物
    f_obs = finding()
    out = aer.evaluate_active_evidence(f_obs, ev_facts(RID_SPILL_OBS, RT_SPILL, {
        "liquid_or_spill_visible": False, "obstruction_visible": False, "blocks_path": True,
        "visible_evidence": "通道被遮挡", "confidence": 0.85,
    }), base_facts=context_obstruction())
    assert_fail_closed(out, "conflict:blocks_path_without_obstruction")
    # 7) facts 与 observed 同时出现 → 语义冲突
    p = ev_facts(RID_SPILL_OBS, RT_SPILL, copy.deepcopy(OBSTRUCTION_FACTS))
    p_both = dict(p, observed=True, evidence="x")
    out = aer.evaluate_active_evidence(f_obs, p_both, base_facts=context_obstruction())
    assert_fail_closed(out, "conflict:ambiguous_envelope")
    # 8) finding_ref 与 finding 不一致
    p_ref = ev_facts(RID_SPILL_LIQ, RT_SPILL, copy.deepcopy(OBSTRUCTION_FACTS))
    out = aer.evaluate_active_evidence(f_obs, p_ref, base_facts=context_obstruction())
    assert_fail_closed(out, "conflict:finding_ref_mismatch")
    # 9) compact 与通用 facts 混用 → 语义不明确
    p_mix = ev_facts(RID_SPILL_OBS, RT_SPILL, {**OBSTRUCTION_FACTS, "spills": [{"id": "x"}]})
    out = aer.evaluate_active_evidence(f_obs, p_mix, base_facts=context_obstruction())
    assert_fail_closed(out, "conflict:mixed_fact_shapes")


def test_empty_and_malformed_envelopes_fail_closed():
    f = finding()
    base = payload(RID_SPILL_OBS, RT_SPILL)
    cases = [
        (None, "invalid_envelope"),
        ("not-a-mapping", "invalid_envelope"),
        ([], "invalid_envelope"),
        ({}, "empty_facts_patch"),
        ({**base, "facts": {}}, "empty_facts"),
        ({**base, "facts": None}, "invalid_facts_type"),
        ({**base, "facts": []}, "invalid_facts_type"),
        ({**base}, "missing_facts_payload"),
        ({k: v for k, v in base.items() if k != "request_id"} | {"facts": OBSTRUCTION_FACTS}, "missing_request_id"),
        ({**base, "request_id": "  ", "facts": OBSTRUCTION_FACTS}, "missing_request_id"),
        ({**base, "source": "model_self_report", "facts": OBSTRUCTION_FACTS}, "untrusted_source"),
        ({k: v for k, v in base.items() if k != "source"} | {"facts": OBSTRUCTION_FACTS}, "untrusted_source"),
        ({k: v for k, v in base.items() if k != "finding_ref"} | {"facts": OBSTRUCTION_FACTS}, "missing_finding_ref"),
        ({**base, "finding_ref": "x", "facts": OBSTRUCTION_FACTS}, "invalid_finding_ref"),
        ({**base, "finding_ref": {"rule_id": RID_SPILL_OBS, "risk_type": RT_SPILL, "index": -1},
          "facts": OBSTRUCTION_FACTS}, "invalid_finding_ref:index"),
        ({**base, "finding_ref": {"rule_id": RID_SPILL_OBS, "risk_type": RT_SPILL, "index": True},
          "facts": OBSTRUCTION_FACTS}, "invalid_finding_ref:index"),
        ({**base, "facts": OBSTRUCTION_FACTS, "status": "confirmed"}, "invalid_field:status"),
        ({**base, "facts": OBSTRUCTION_FACTS, "result": {"status": "confirmed"}}, "invalid_field:result"),
        (ev_observed(RID_SPILL_OBS, RT_SPILL, "unknown", "看不清"), "observation_not_positive"),
        (ev_observed(RID_SPILL_OBS, RT_SPILL, False, {"spills": [{"id": "x"}]}), "observation_not_positive"),
        (ev_observed(RID_SPILL_OBS, RT_SPILL, True, "label readable"), "unstructured_observation"),
        (ev_observed(RID_SPILL_OBS, RT_SPILL, True, []), "unstructured_observation"),
        (ev_observed(RID_SPILL_OBS, RT_SPILL, True, {}), "unstructured_observation"),
        (ev_observed(RID_SPILL_OBS, RT_SPILL, True), "missing_evidence"),
        (ev_observed(RID_SPILL_OBS, RT_SPILL, "yes", "x"), "invalid_observed"),
        (ev_observed(RID_SPILL_OBS, RT_SPILL, True, {"spills": [{"id": "x", "status": "confirmed"}]}), "forbidden_field:status"),
    ]
    for patch, expected in cases:
        out = aer.evaluate_active_evidence(f, patch, base_facts=context_obstruction())
        assert_fail_closed(out, expected)
        assert out["audit"]["rule_authoritative"] is False


def test_generic_whitelist_neutralizes_provenance_and_is_append_only():
    # A2 不允许注入场景/身份/距离/登记表上下文（只能来自 base_facts）
    f = finding(rule_id=RID_REAG, risk_type=RT_REAG, item_id="r1")
    for key, val in (
        ("items", [{"id": "r2", "kind": "reagent_container", "name": "乙醇"}]),
        ("inventory", [{"item_id": "r1", "name": "乙醇", "hazard_class": "flammable"}]),
        ("ocr", [{"id": "o1", "item_id": "r1", "label_text": "乙醇"}]),
        ("relations", [{"left_id": "a", "right_id": "b", "distance_cm": 1}]),
        ("distances", [{"left_id": "a", "right_id": "b", "distance_cm": 1}]),
        ("chemical_equalities", [{"left_id": "a", "right_id": "b", "equal": True}]),
        ("zones", {"实验台": "wet_lab"}),
        ("scene_description", "实验台上有酒精灯和乙醇，通道被纸箱堵塞"),
        ("scene_zone", "wet_lab"),
        ("source_image", "synthetic_a2.jpg"),
        ("reagent_rechecked", True),
    ):
        out = aer.evaluate_active_evidence(f, ev_facts(RID_REAG, RT_REAG, {key: val}), base_facts=context_reagent())
        assert_fail_closed(out, f"disallowed_generic_field:{key}")

    # A2 自称 label_precheck / label / structured_fact / verified：必须被中和，规则只给 uncertain
    base = context_reagent()
    captured = []

    def rule_spy(ff):
        captured.append(copy.deepcopy(ff))
        return evaluate_risk(ff)

    claimed = {
        "id": "chk1", "item_id": "r1", "label_status": "missing", "label_check_complete": True,
        "label_region_visible": True, "ghs_visible": False, "confidence": 0.95, "evidence": "标签缺失",
        "source": "label_precheck", "check_type": "label", "label_check_source": "label_precheck",
        "label_check_type": "label", "identity_verified": True, "hazard_verified": True, "trusted": True,
    }
    facts_obj = {"reagent_checks": [claimed]}
    facts_before = copy.deepcopy(facts_obj)
    out = aer.evaluate_active_evidence(f, ev_facts(RID_REAG, RT_REAG, facts_obj), base_facts=base, rule_evaluator=rule_spy)
    assert_fail_closed(out, "rule_candidate_not_adoptable:uncertain")
    assert "通用 VLM 或非专用预检查" in out["audit"]["rule_candidate"]["evidence"]
    assert facts_obj == facts_before and claimed["source"] == "label_precheck"  # 输入未被改写
    sanitized = captured[0]["reagent_checks"][0]
    assert sanitized["source"] == "active_evidence" and sanitized["check_type"] == "a2_visible_observation"
    assert sanitized["label_check_source"] == "active_evidence" and sanitized["label_check_type"] == "a2_visible_observation"
    assert sanitized["identity_verified"] is False and sanitized["hazard_verified"] is False and sanitized["trusted"] is False

    # 其它专用预检同样不可由 A2 自称：ppe/package/container → 规则 uncertain → 不采纳
    other_cases = [
        ("RR-PPE-MISSING-001", "ppe_missing", {"ppe_checks": [{
            "id": "p1", "visible": True, "face_visible": True, "hands_visible": True, "body_visible": True,
            "goggles": False, "gloves": False, "coat": False, "confidence": 0.95, "chemical_handling": True,
            "task_type": "chemical_handling", "check_type": "ppe", "source": "ppe_precheck",
            "evidence": "未戴护目镜和手套",
        }]}),
        ("RR-PACKAGE-DAMAGE-001", "packaging_damage", {"package_checks": [{
            "id": "pk1", "packaging_intact": False, "contents_exposed": True, "confidence": 0.95,
            "source": "package_precheck", "check_type": "package", "evidence": "包装破损内容物暴露",
        }]}),
        ("RR-CONTAINER-BULGING-001", "container_bulging", {"container_checks": [{
            "id": "c1", "bulging": True, "confidence": 0.95, "source": "container_precheck",
            "check_type": "container", "evidence": "容器鼓胀",
        }]}),
    ]
    for rid, rt, facts in other_cases:
        out = aer.evaluate_active_evidence(finding(rule_id=rid, risk_type=rt), ev_facts(rid, rt, facts))
        assert_fail_closed(out, "rule_candidate_not_adoptable:uncertain")
        assert out["audit"]["rule_candidate"]["status"] == "uncertain"

    # 行 id 缺失/类型错误/非对象列表 → fail-closed
    f_liq = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)
    bad_shapes = [
        ({"spills": [{"kind": "liquid_spill", "liquid_visible": True}]}, "missing_row_id:spills[0]"),
        ({"spills": ["not-a-dict"]}, "invalid_type:spills[0]"),
        ({"spills": "x"}, "invalid_type:spills"),
        ({"spills": []}, "no_new_facts"),
        ({"spills": [{"id": "d1", "kind": "liquid_spill", "liquid_visible": True, "status": "confirmed"}]},
         "forbidden_field:spills[0].status"),
    ]
    for facts, expected in bad_shapes:
        out = aer.evaluate_active_evidence(f_liq, ev_facts(RID_SPILL_LIQ, RT_SPILL, facts))
        assert_fail_closed(out, expected)


def test_generic_dedupe_id_collision_and_patch_conflict_are_append_only():
    f_liq = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)
    base_row = {"id": "sp1", "kind": "liquid_spill", "liquid_visible": True, "bounded": True,
                "reflection_only": False, "confidence": 0.9, "evidence": "台面可见有边界的液体滩",
                "location": "实验台", "source": "active_evidence"}
    base = {"spills": [copy.deepcopy(base_row)]}
    # 与 base 完全一致 → 旧事实不算新证据 → no_new_facts（不重入，不把旧结论归功 A2）
    out = aer.evaluate_active_evidence(f_liq, ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [copy.deepcopy(base_row)]}), base_facts=base)
    assert_fail_closed(out, "no_new_facts")
    # 同 id 不同内容 → id_collision（禁止覆盖 base 旧事实）
    out = aer.evaluate_active_evidence(f_liq, ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [{**base_row, "confidence": 0.8}]}), base_facts=base)
    assert_fail_closed(out, "conflict:id_collision:spills:sp1")
    # patch 内同 id 自冲突
    a = {"id": "spx", "kind": "liquid_spill", "liquid_visible": True, "bounded": True, "reflection_only": False,
         "confidence": 0.9, "evidence": "台面可见有边界的液体滩 A"}
    b = {**a, "evidence": "台面可见有边界的液体滩 B"}
    out = aer.evaluate_active_evidence(f_liq, ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [a, b]}))
    assert_fail_closed(out, "conflict:patch_conflict:spills:spx")


def test_rule_output_quality_and_invalid_rule_results_fail_closed():
    f_liq = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)
    p = ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [{
        "id": "sp1", "kind": "liquid_spill", "liquid_visible": True, "bounded": True,
        "reflection_only": False, "confidence": 0.9, "evidence": "台面可见有边界的液体滩",
    }]})
    good = {"rule_id": RID_SPILL_LIQ, "risk_type": RT_SPILL, "status": "confirmed", "severity": "medium",
            "confidence": 0.9, "evidence": "可见有边界的液体滩，且已排除反光/阴影",
            "evidence_chain": [{"fact": "现场观测"}], "uncertainty": ""}

    def raises(ff):
        raise RuntimeError("rule boom")

    cases = [
        (raises, "rule_eval_error"),
        (lambda ff: {"not": "a list"}, "invalid_rule_output"),
        (lambda ff: [dict(good, rule_id="MODEL-OPINION")], "rule_candidate_invalid:rule_id_not_rr"),
        (lambda ff: [dict(good, rule_id="RR-FAKE-999")], "rule_candidate_invalid:unknown_rule_id"),
        (lambda ff: [dict(good, evidence_chain=[])], "rule_candidate_invalid:invalid_evidence_chain"),
        (lambda ff: [dict(good, evidence_chain=["not-mapping"])], "rule_candidate_invalid:invalid_evidence_chain"),
        (lambda ff: [dict(good, evidence="")], "rule_candidate_invalid:empty_evidence"),
        (lambda ff: [dict(good, severity="catastrophic")], "rule_candidate_invalid:invalid_severity:catastrophic"),
        (lambda ff: [dict(good, confidence=0.5)], "rule_candidate_invalid:low_confidence"),
        (lambda ff: [dict(good, confidence=1.5)], "rule_candidate_invalid:invalid_confidence"),
        (lambda ff: [dict(good, confidence=True)], "rule_candidate_invalid:invalid_confidence"),
        (lambda ff: [dict(good, status="uncertain", severity="uncertain", confidence=0.49)],
         "rule_candidate_not_adoptable:uncertain"),
        (lambda ff: [dict(good, status="rejected", severity="uncertain", confidence=0.9)],
         "rule_candidate_not_adoptable:rejected"),
        (lambda ff: [dict(good, risk_type="reagent_management")], "no_rule_candidate"),
        (lambda ff: ["garbage"], "no_rule_candidate"),
        (lambda ff: [], "no_rule_candidate"),
    ]
    for rule_fn, expected in cases:
        out = aer.evaluate_active_evidence(f_liq, p, rule_evaluator=rule_fn)
        assert_fail_closed(out, expected)
        for key in ("status", "severity", "confidence"):
            assert key not in out
    out = aer.evaluate_active_evidence(f_liq, p, rule_evaluator=None)
    assert_fail_closed(out, "rule_evaluator_not_callable")
    # 规则返回 tuple 也可接受
    out = aer.evaluate_active_evidence(f_liq, p, rule_evaluator=lambda ff: (copy.deepcopy(good),))
    assert out["rule_authoritative"] is True and out["result"]["status"] == "confirmed"


def test_rule_id_mismatch_never_crosses_rules():
    ctx = context_obstruction()
    f_liq = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)
    p_obs = ev_facts(RID_SPILL_OBS, RT_SPILL, copy.deepcopy(OBSTRUCTION_FACTS))
    # 事实只让 RR-SPILL-OBSTRUCTION-001 confirmed；原 finding 是 LIQUID 规则 → 不跨规则写回
    out = aer.evaluate_active_evidence(f_liq, p_obs, base_facts=ctx)
    assert_fail_closed(out, f"rule_id_mismatch:{RID_SPILL_OBS}")
    assert out["audit"]["rule_candidate"] is not None and out["audit"]["rule_candidate"]["rule_id"] == RID_SPILL_OBS
    # 反向：finding 是 OBSTRUCTION，通用事实只让 LIQUID confirmed → 不跨规则写回
    p_liq = ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [{
        "id": "sp1", "kind": "liquid_spill", "liquid_visible": True, "bounded": True,
        "reflection_only": False, "confidence": 0.9, "evidence": "台面可见有边界的液体滩",
    }]})
    out2 = aer.evaluate_active_evidence(finding(), p_liq, base_facts=ctx)
    assert_fail_closed(out2, f"rule_id_mismatch:{RID_SPILL_LIQ}")


def test_authority_requires_strict_upgrade_and_patch_attribution():
    f_liq = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)
    medium_row = {"id": "sp1", "kind": "liquid_spill", "liquid_visible": True, "bounded": True,
                  "reflection_only": False, "confidence": 0.9, "evidence": "台面可见有边界的液体滩"}
    high_row = {**medium_row, "id": "sp2", "in_walkway": True, "evidence": "通道地面可见有边界的液体滩"}
    p_medium = ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [copy.deepcopy(medium_row)]})
    p_high = ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [copy.deepcopy(high_row)]})
    # 候选弱于原 finding（severity/confidence 降低）→ 不降级
    f_strong = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL, status="confirmed", severity="high", confidence=0.95)
    out = aer.evaluate_active_evidence(f_strong, p_medium)
    assert_fail_closed(out, "rule_candidate_weaker")
    assert out["audit"]["rule_candidate"]["status"] == "confirmed"
    # 候选与原 finding 完全一致（confirmed high 0.9）→ 无可权威变更，不采纳
    f_equal = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL, status="confirmed", severity="high", confidence=0.9)
    out = aer.evaluate_active_evidence(f_equal, p_high)
    assert_fail_closed(out, "rule_candidate_no_change")
    # warning medium 0.8 → 规则 confirmed high 0.9：严格更强 → 采纳（只升不降）
    f_warn = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL, status="warning", severity="medium", confidence=0.8)
    out = aer.evaluate_active_evidence(f_warn, p_high)
    assert out["rule_authoritative"] is True and out["result"]["severity"] == "high"
    assert out["audit"]["before"] == {"status": "warning", "severity": "medium", "confidence": 0.8}
    assert out["audit"]["after"] == {"status": "confirmed", "severity": "high", "confidence": 0.9}
    # 归因：base 自身已能产出同强度 confirmed 候选；A2 追加同等观察不构成“新证据带来的权威改判”
    base_attr = {"spills": [{**copy.deepcopy(medium_row), "id": "sp0", "evidence": "台面可见有边界的液体滩（既有）"}]}
    p_attr = ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [{**copy.deepcopy(medium_row), "id": "sp9",
                                                          "evidence": "台面可见有边界的液体滩（A2）"}]})
    out = aer.evaluate_active_evidence(f_liq, p_attr, base_facts=base_attr)
    assert_fail_closed(out, "rule_candidate_not_attributable_to_patch")
    base_cand = out["audit"].get("baseline_rule_candidate")
    assert base_cand is not None and base_cand["rule_id"] == RID_SPILL_LIQ and base_cand["status"] == "confirmed"


def test_compact_reagent_base_trusted_conclusion_is_not_credited_to_a2_patch():
    base = context_reagent()
    base["reagent_checks"] = [{
        "id": "base_chk", "item_id": "r1", "label_status": "missing", "label_check_complete": True,
        "label_region_visible": True, "ghs_visible": False, "confidence": 0.95, "source": "label_precheck",
        "check_type": "label", "evidence": "标签缺失",
    }]
    f = finding(rule_id=RID_REAG, risk_type=RT_REAG, item_id="r1")
    p = ev_facts(RID_REAG, RT_REAG, copy.deepcopy(REAGENT_FACTS))
    # base 单独已让规则 confirmed medium 0.95；A2 追加 untrusted illegible 检查未被选中 → 无严格提升
    out = aer.evaluate_active_evidence(f, p, base_facts=base)
    assert_fail_closed(out, "rule_candidate_not_attributable_to_patch")
    cand = out["audit"]["rule_candidate"]
    assert cand["rule_id"] == RID_REAG and cand["status"] == "confirmed"
    assert out["audit"]["baseline_rule_candidate"]["status"] == "confirmed"
    # 端到端：base 既有结论不因 A2 观察被“刷新”/改写 finding
    row = dict(f, rule_facts=copy.deepcopy(base))
    out_e = ae.run_active_evidence([row], (640, 480), llm=lambda req: {"facts": copy.deepcopy(REAGENT_FACTS)},
                                   evaluator=aer.make_rule_evaluator(), cfg=ON)
    assert out_e["changed"] is False and out_e["findings"] == [row]
    assert out_e["results"][0]["reentry"] == "facts_only"
    fo = [a for a in out_e["audit"] if a["event"] == "facts_only"]
    assert len(fo) == 1 and fo[0]["reason_code"] == "rule_candidate_not_attributable_to_patch"


def test_invalid_finding_malformed_base_and_rule_failure_fail_closed():
    good_f = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)
    p = ev_facts(RID_SPILL_LIQ, RT_SPILL, {"spills": [{
        "id": "sp1", "kind": "liquid_spill", "liquid_visible": True, "bounded": True,
        "reflection_only": False, "confidence": 0.9, "evidence": "台面可见有边界的液体滩",
    }]})
    bad_findings = [
        (None, "invalid_finding"),
        ("not-a-finding", "invalid_finding"),
        ({}, "invalid_finding:rule_id_not_rr"),
        (finding(rule_id="R-0", risk_type=RT_SPILL), "invalid_finding:rule_id_not_rr"),
        (finding(rule_id="RR-FAKE-999", risk_type=RT_SPILL), "invalid_finding:unknown_rule_id"),
        (finding(rule_id=RID_SPILL_LIQ, risk_type=""), "invalid_finding:missing_risk_type"),
        (finding(rule_id=RID_SPILL_OBS, risk_type=RT_REAG), "invalid_finding:rule_card_risk_type_mismatch"),
        (finding(status="weird"), "invalid_finding:status"),
        (finding(severity="catastrophic"), "invalid_finding:severity"),
        (finding(confidence=True), "invalid_finding:confidence"),
        (finding(confidence=1.5), "invalid_finding:confidence"),
        (finding(risk_type=None, rule_id=None), "invalid_finding:rule_id_not_rr"),
    ]
    for bad, expected in bad_findings:
        out = aer.evaluate_active_evidence(bad, p, base_facts={})
        assert_fail_closed(out, expected)
    # base_facts 类型非法 / finding.rule_facts 非映射
    assert_fail_closed(aer.evaluate_active_evidence(good_f, p, base_facts=[]), "invalid_base_facts")
    assert_fail_closed(aer.evaluate_active_evidence(dict(good_f, rule_facts="bad"), p), "invalid_base_facts")
    # 畸形 base facts：规则抛异常 → rule_eval_error（merged 或 baseline 阶段），不泄漏
    out = aer.evaluate_active_evidence(good_f, p, base_facts={"items": "not-a-list"})
    assert_fail_closed(out, "rule_eval_error")
    assert out["audit"]["rule_stage"] == "merged"
    out = aer.evaluate_active_evidence(good_f, p, base_facts={"spills": {"not": "a-list"}})
    assert_fail_closed(out, "invalid_base_facts:spills_not_list")
    # 支持 RiskFinding 类对象（to_dict）
    class _FindingObj:
        def __init__(self, data):
            self._data = copy.deepcopy(data)

        def to_dict(self):
            return copy.deepcopy(self._data)

    out = aer.evaluate_active_evidence(_FindingObj(good_f), p)
    assert out["rule_authoritative"] is True and out["result"]["status"] == "confirmed"


def test_observed_form_only_maps_structured_positive_evidence_end_to_end():
    f_liq = finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)
    row = {"id": "obs1", "kind": "liquid_spill", "liquid_visible": True, "bounded": True,
           "reflection_only": False, "confidence": 0.9, "evidence": "台面可见有边界的液体滩", "location": "实验台"}
    p = ev_observed(RID_SPILL_LIQ, RT_SPILL, True, {"spills": [copy.deepcopy(row)]})
    out = aer.evaluate_active_evidence(f_liq, p)
    assert out["rule_authoritative"] is True and out["result"]["status"] == "confirmed"
    assert out["audit"]["patch_form"] == "observed" and out["audit"]["fact_shape"] == "generic"
    # 端到端：observed=true + 结构化 evidence 映射 → 规则确认 → 写回副本
    rows = [finding(rule_id=RID_SPILL_LIQ, risk_type=RT_SPILL)]
    orig = copy.deepcopy(rows)
    out_e = ae.run_active_evidence(rows, (640, 480),
                                   llm=lambda req: {"observed": True, "evidence": {"spills": [copy.deepcopy(row)]}},
                                   evaluator=aer.evaluate_active_evidence, cfg=ON)
    assert rows == orig and out_e["changed"] is True and len(out_e["findings"]) == 1
    assert out_e["findings"][0]["status"] == "confirmed" and out_e["findings"][0]["rule_authoritative"] is True
    assert out_e["facts_patch"][f"ae:0:{RID_SPILL_LIQ}"]["observed"] is True
    # observed=true 但 evidence 是自由文本：不映射为规则事实，端到端不改 finding
    rows2 = [dict(f_liq)]
    out_e2 = ae.run_active_evidence(rows2, (640, 480),
                                    llm=lambda req: {"observed": True, "evidence": "液体滩可见，有边界"},
                                    evaluator=aer.evaluate_active_evidence, cfg=ON)
    assert out_e2["changed"] is False and out_e2["findings"] == rows2
    fo = [a for a in out_e2["audit"] if a["event"] == "facts_only"]
    assert len(fo) == 1 and fo[0]["reason_code"] == "unstructured_observation"


def test_inputs_are_deepcopied_and_outputs_do_not_alias():
    ctx = context_obstruction()
    f = finding(rule_facts=copy.deepcopy(ctx))
    p = ev_facts(RID_SPILL_OBS, RT_SPILL, copy.deepcopy(OBSTRUCTION_FACTS))
    f_before, p_before, ctx_before = copy.deepcopy(f), copy.deepcopy(p), copy.deepcopy(ctx)
    out = aer.evaluate_active_evidence(f, p)
    assert out["rule_authoritative"] is True
    assert f == f_before and p == p_before and ctx == ctx_before
    # 篡改返回的 result/audit 嵌套对象，不影响任何输入
    out["result"]["evidence"] = "TAMPER"
    out["result"]["status"] = "rejected"
    out["audit"]["before"]["status"] = "TAMPER"
    out["audit"]["rule_candidate"]["rule_id"] = "TAMPER"
    out["audit"]["facts_meta"]["mapped_rows"].append("TAMPER")
    out["audit"]["baseline_rule_candidate"] = {"poison": True}
    assert f == f_before and p == p_before and ctx == ctx_before
    # 直接传 base_facts=ctx 时同样不改调用方 ctx；fallback 路径也不改输入
    out2 = aer.evaluate_active_evidence(f, p, base_facts=ctx)
    assert out2["rule_authoritative"] is True and ctx == ctx_before
    out3 = aer.evaluate_active_evidence(f, ev_facts(RID_SPILL_OBS, RT_SPILL, {
        "obstruction_visible": True, "blocks_path": "unknown", "visible_evidence": "纸箱", "confidence": 0.8,
    }), base_facts=ctx)
    assert_fail_closed(out3, "rule_candidate_not_adoptable:uncertain")
    out3["audit"]["rule_candidate"]["status"] = "TAMPER"
    assert f == f_before and p == p_before and ctx == ctx_before
    # run_active_evidence：fake llm 篡改 request；输入 rows 与 finding.rule_facts 保持逐项相等
    rows = [finding(rule_facts=copy.deepcopy(ctx))]
    orig = copy.deepcopy(rows)

    def mut_llm(req):
        req["bbox"][0] = 999
        req["question"] = "TAMPER"
        return {"facts": copy.deepcopy(OBSTRUCTION_FACTS)}

    out_e = ae.run_active_evidence(rows, (640, 480), llm=mut_llm, evaluator=aer.make_rule_evaluator(), cfg=ON)
    assert rows == orig and out_e["changed"] is True and out_e["findings"] != orig and out_e["findings"][0]["rule_facts"] == ctx
    assert out_e["facts_patch"][f"ae:0:{RID_SPILL_OBS}"]["facts"] == OBSTRUCTION_FACTS


def test_active_evidence_guard_rejects_forbidden_fields_and_tampered_rule_results():
    ctx = context_obstruction()
    f = finding(rule_facts=copy.deepcopy(ctx))

    # 1) LLM facts 里直插结论字段：active_evidence 先按 facts 收下，但本 evaluator 整包拒收 → facts_only、不改
    injected = {**OBSTRUCTION_FACTS, "status": "confirmed", "severity": "high", "confidence": 0.99}
    out = ae.run_active_evidence([f], (640, 480), llm=lambda req: {"facts": copy.deepcopy(injected)},
                                 evaluator=aer.make_rule_evaluator(), cfg=ON)
    assert out["changed"] is False and out["findings"] == [f]
    assert out["results"][0]["reentry"] == "facts_only" and out["results"][0]["status"] == "adopted"
    fo = [a for a in out["audit"] if a["event"] == "facts_only"]
    assert len(fo) == 1 and fo[0]["reason_code"] == "forbidden_field:status"
    assert out["findings"][0]["status"] == "uncertain" and out["findings"][0]["confidence"] == 0.45
    as_fact = aer.evaluate_active_evidence(f, payload(RID_SPILL_OBS, RT_SPILL) | {"facts": injected})
    assert_fail_closed(as_fact, "forbidden_field:status")
    # 2) 即使 evaluator 返回 rule_authoritative=True，apply_rule_reentry 仍校验非法 status/severity/confidence：
    #    篡改后的非法 result → active_evidence 记 invalid_rule_result 并回退原 finding
    real_ev = aer.make_rule_evaluator()

    def tampered(finding_copy, patch):
        res = real_ev(finding_copy, patch)
        assert res["rule_authoritative"] is True
        res["result"]["severity"] = "catastrophic"
        return res

    out2 = ae.run_active_evidence([finding(rule_facts=copy.deepcopy(ctx))], (640, 480),
                                  llm=lambda req: {"facts": copy.deepcopy(OBSTRUCTION_FACTS)},
                                  evaluator=tampered, cfg=ON)
    assert out2["changed"] is False and out2["findings"][0]["status"] == "uncertain"
    assert out2["results"][0]["reentry"] == "invalid_rule_result"
    assert any(a["event"] == "failure" and a["reason_code"] == "invalid_rule_result" for a in out2["audit"])
    assert not out2["findings"][0].get("active_evidence")
