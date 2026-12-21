"""active_evidence 原型单测：全部离线、无真实模型/文件 IO；用 fake llm/evaluator 验证预算与回流边界。"""
import copy
import json
import time
import pytest
import active_evidence as ae
ON = {"enabled": True}
def f_unc(**over):
    row = {"rule_id": "RR-REAGENT-LABEL-001", "risk_type": "reagent_management", "status": "uncertain",
           "severity": "uncertain", "confidence": 0.45, "uncertainty": "置信度不足", "bbox": [40, 60, 200, 260],
           "source_image": "sample_001.jpg"}
    row.update(over)
    return row
def f_conf(**over):
    row = {"rule_id": "RR-PPE-MISSING-001", "risk_type": "ppe_missing", "status": "confirmed",
           "severity": "high", "confidence": 0.92, "uncertainty": "", "bbox": [10, 20, 100, 200],
           "source_image": "sample_001.jpg"}
    row.update(over)
    return row
def test_default_off_plans_nothing_and_never_calls_llm():
    rows = [f_unc()]
    for cfg in (None, {}, {"enabled": False}):
        plan = ae.plan_active_evidence(rows, (640, 480), cfg=cfg)
        assert plan["enabled"] is False and plan["requests"] == [] and plan["skipped"] == []
        assert plan["reason_code"] == "disabled"
    calls = []
    out = ae.run_active_evidence(rows, (640, 480), llm=lambda r: calls.append(r) or {"facts": {"x": 1}}, cfg={"enabled": False})
    assert out["mode"] == "disabled" and out["changed"] is False and calls == [] and out["findings"] == rows
def test_uncertain_high_conf_and_occlusion_trigger_while_high_conf_confirmed_does_not():
    hi_unc = f_unc(confidence=0.95)  # uncertain 即便置信度数字高仍触发
    occ_text = f_conf(rule_id="RR-REAGENT-LABEL-001", risk_type="reagent_management", uncertainty="标签被遮挡", confidence=0.95)
    occ_flag = f_unc(occluded=True)
    plan = ae.plan_active_evidence([hi_unc, occ_text, occ_flag], (640, 480), cfg=dict(ON, max_requests=3))
    assert [r["reason_code"] for r in plan["requests"]] == ["uncertain", "occlusion", "occlusion"]
    caveat = f_conf(evidence_caveat="visible_region_only_not_full_label", uncertainty="")
    assert ae.plan_active_evidence([caveat], (640, 480), cfg=ON)["requests"][0]["reason_code"] == "evidence_boundary"
    plain = ae.plan_active_evidence([f_conf()], (640, 480), cfg=ON)
    assert plain["requests"] == [] and plain["skipped"][0]["reason_code"] == "not_triggered"
def test_low_confidence_and_config_flags_and_allowlists():
    low = f_conf(confidence=0.6)
    assert ae.plan_active_evidence([low], (640, 480), cfg=ON)["requests"][0]["reason_code"] == "low_confidence"
    assert ae.plan_active_evidence([low], (640, 480), cfg=dict(ON, trigger_on_low_confidence=False))["requests"] == []
    assert ae.plan_active_evidence([f_unc()], (640, 480), cfg=dict(ON, trigger_on_uncertain=False))["requests"] == []
    occ = f_conf(uncertainty="标签被遮挡")
    assert ae.plan_active_evidence([occ], (640, 480), cfg=dict(ON, trigger_on_evidence_boundary=False))["requests"] == []
    rejected = ae.plan_active_evidence([f_unc(status="rejected")], (640, 480), cfg=ON)
    assert rejected["requests"] == [] and rejected["skipped"][0]["reason_code"] == "rejected"
    denied = ae.plan_active_evidence([f_unc()], (640, 480), cfg=dict(ON, risk_types=["ppe_missing"]))
    assert denied["requests"] == [] and denied["skipped"][0]["reason_code"] == "risk_type_not_allowed"
    medium = f_conf(confidence=0.6, severity="medium")  # 默认只放行 high 低置信
    assert ae.plan_active_evidence([medium], (640, 480), cfg=ON)["requests"] == []
def test_bbox_and_zone_geometry_never_blind_crop():
    no_box = f_unc()
    no_box.pop("bbox")
    named = f_unc(zone="实验台-试剂柜")
    named.pop("bbox")
    plan = ae.plan_active_evidence([no_box, named], (640, 480), cfg=ON)
    assert plan["requests"] == [] and [s["reason_code"] for s in plan["skipped"]] == ["no_reliable_bbox", "no_reliable_bbox"]
    z = f_unc(zone=[0.1, 0.25, 0.5, 0.75])
    z.pop("bbox")
    req = ae.plan_active_evidence([z], (800, 400), cfg=ON)["requests"][0]
    assert req["bbox"] == [80.0, 100.0, 400.0, 300.0] and req["zone"]["source"] == "finding.zone"
    clamped = ae.plan_active_evidence([f_unc(bbox=[-10, 20, 700, 500])], (640, 480), cfg=ON)["requests"][0]
    assert clamped["bbox"] == [0.0, 20.0, 640.0, 480.0]
    outside = ae.plan_active_evidence([f_unc(bbox=[700, 700, 800, 800])], (640, 480), cfg=ON)
    assert outside["requests"] == [] and outside["skipped"][0]["reason_code"] == "no_reliable_bbox"
    unknown = ae.plan_active_evidence([f_unc()], None, cfg=ON)
    assert unknown["requests"] == [] and unknown["skipped"][0]["reason_code"] == "no_reliable_bbox"
def test_question_and_request_fields_by_risk_type():
    needles = {"reagent_management": "标签", "flammable_near_heat": "热源", "spill_or_obstruction": "液体",
               "ppe_missing": "护目镜", "food_or_drink": "食品", "packaging_damage": "包装", "container_bulging": "鼓胀"}
    rows = [f_unc(rule_id=f"R-{i}", risk_type=rt, bbox=[10 + i, 10, 100 + i, 100]) for i, rt in enumerate(needles)]
    plan = ae.plan_active_evidence(rows, (640, 480), cfg=dict(ON, max_requests=7))
    assert len(plan["requests"]) == 7 and plan["skipped"] == []
    for req in plan["requests"]:
        assert needles[req["risk_type"]] in req["question"]
        assert req["budget_key"] == "active_evidence:sample_001.jpg" and req["source"] == "active_evidence"
    first = plan["requests"][0]
    assert first["finding_ref"] == {"rule_id": "R-0", "risk_type": "reagent_management", "index": 0}
    custom = ae.plan_active_evidence([f_unc()], (640, 480), cfg=dict(ON, questions={"reagent_management": "只问标签可读吗"}))
    assert custom["requests"][0]["question"] == "只问标签可读吗"
    sample2 = ae.plan_active_evidence([f_unc(source_image="other.jpg")], (640, 480), cfg=ON)
    assert sample2["requests"][0]["budget_key"] == "active_evidence:other.jpg"
def test_max_requests_cap_is_enforced_and_audited():
    rows = [f_unc(rule_id=f"R{i}", bbox=[10, 10, 100 + i, 100]) for i in range(3)]
    plan = ae.plan_active_evidence(rows, (640, 480), cfg=dict(ON, max_requests=2))
    assert [r["finding_ref"]["index"] for r in plan["requests"]] == [0, 1]
    assert plan["skipped"][0]["finding_ref"]["index"] == 2 and plan["skipped"][0]["reason_code"] == "max_requests"
    calls = []
    out = ae.run_active_evidence(rows, (640, 480), llm=lambda r: calls.append(r) or {"facts": {"label_readable": True}},
                                 cfg=dict(ON, max_requests=2))
    assert len(calls) == 2 and out["budget"]["calls"] == 2 and out["budget"]["requests"] == 2
    skip = [a for a in out["audit"] if a["event"] == "skip" and a["reason_code"] == "max_requests"]
    assert len(skip) == 1 and skip[0]["source"] == "active_evidence" and skip[0]["budget"]["requests"] == 0
def test_evidence_budget_unit_and_validation():
    b = ae.EvidenceBudget(max_requests=1, max_calls=2, max_tokens=100, timeout_s=1.0, max_retries_per_request=1)
    assert b.can_request() and b.can_call(10) and not b.can_call(100)
    b.charge_request()
    assert not b.can_request()
    b.charge_call(10)
    b.charge_tokens(20)
    snap = b.snapshot()
    assert snap["requests"] == 1 and snap["calls"] == 1 and snap["tokens"] == 30
    assert snap["remaining"] == {"requests": 0, "calls": 1, "tokens": 70}
    assert not b.can_call(70) and b.can_call(69)
    with pytest.raises(RuntimeError):
        b.charge_request()
    with pytest.raises(ValueError):
        ae.EvidenceBudget(timeout_s=0)
    with pytest.raises(ValueError):
        ae.EvidenceBudget(max_tokens=-1)
    alias = ae.EvidenceBudget.from_cfg({"timeout": 1.5, "max_retries": 0, "max_calls": 2, "max_tokens": 10, "max_requests": 1})
    assert alias.timeout_s == 1.5 and alias.max_retries_per_request == 0
def test_fake_llm_success_outputs_only_facts_patch_and_no_evaluator_keeps_findings():
    rows = [f_unc()]
    orig = copy.deepcopy(rows)
    seen = []
    def llm(req):
        seen.append(copy.deepcopy(req))
        req["bbox"][0] = 999  # 模拟执行器改动入参
        return {"facts": {"label_readable": True, "label_text": "丙酮"}, "usage": {"total_tokens": 42}}
    out = ae.run_active_evidence(rows, (640, 480), llm=llm, cfg=ON)
    assert rows == orig and out["findings"] == orig and out["findings"] is not rows and out["findings"][0] is not rows[0]
    assert out["mode"] == "executed" and out["changed"] is False and len(seen) == 1
    assert seen[0]["request_id"] == "ae:0:RR-REAGENT-LABEL-001" and seen[0]["bbox"] == [40.0, 60.0, 200.0, 260.0]
    patch = out["facts_patch"]["ae:0:RR-REAGENT-LABEL-001"]
    assert patch["facts"] == {"label_readable": True, "label_text": "丙酮"} and patch["source"] == "active_evidence"
    assert patch["finding_ref"] == seen[0]["finding_ref"] and "status" not in patch and "severity" not in patch
    res = out["results"][0]
    assert res["status"] == "adopted" and res["calls"] == 1 and res["tokens"] == out["budget"]["tokens"] and res["tokens"] == 42
    assert res["reentry"] == "none" and out["budget"]["calls"] == 1 and out["patches"] == [patch]
    adopt = [a for a in out["audit"] if a["event"] == "adopt"]
    assert len(adopt) == 1 and adopt[0]["source"] == "active_evidence" and adopt[0]["before"] == adopt[0]["after"]
    assert adopt[0]["budget"]["calls"] == 1 and adopt[0]["budget"]["tokens"] == out["budget"]["tokens"]
def test_observed_evidence_form_and_fenced_json_are_accepted():
    raw = '```json\n{"observed": "unknown", "evidence": {"label_readable": "unknown", "reason": "被遮挡"}}\n```'
    out = ae.run_active_evidence([f_unc()], (640, 480), llm=lambda r: raw, cfg=ON)
    patch = out["facts_patch"]["ae:0:RR-REAGENT-LABEL-001"]
    assert patch["observed"] == "unknown" and patch["evidence"]["reason"] == "被遮挡" and out["changed"] is False
    out2 = ae.run_active_evidence([f_unc()], (640, 480), llm=lambda r: {"observed": True, "evidence": "label readable"}, cfg=ON)
    assert out2["results"][0]["status"] == "adopted" and out2["facts_patch"]["ae:0:RR-REAGENT-LABEL-001"]["observed"] is True
def test_retry_then_success_and_retry_cap_and_max_calls():
    calls = []
    def flaky(req):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("temporary")
        return {"facts": {"label_readable": True}}
    out = ae.run_active_evidence([f_unc()], (640, 480), llm=flaky, cfg=dict(ON, max_retries_per_request=1, max_calls=4))
    res = out["results"][0]
    assert res["status"] == "adopted" and res["attempts"] == 2 and res["calls"] == 2 and out["budget"]["calls"] == 2
    assert [a["reason_code"] for a in out["audit"] if a["event"] == "failure"] == ["llm_error"]
    boom_calls = []
    def boom(req):
        boom_calls.append(1)
        raise ValueError("bad")
    out2 = ae.run_active_evidence([f_unc()], (640, 480), llm=boom, cfg=dict(ON, max_retries_per_request=1, max_calls=9))
    assert len(boom_calls) == 2 and out2["results"][0]["status"] == "failed" and out2["results"][0]["reason_code"] == "llm_error"
    assert out2["changed"] is False and out2["findings"][0]["status"] == "uncertain"
    capped = []
    out3 = ae.run_active_evidence([f_unc()], (640, 480), llm=lambda r: capped.append(1) or (_ for _ in ()).throw(ValueError("x")),
                                  cfg=dict(ON, max_retries_per_request=5, max_calls=1))
    assert len(capped) == 1 and out3["results"][0]["attempts"] == 1 and "max_calls" in out3["results"][0]["failures"]
def test_timeout_is_hard_bounded_and_falls_back():
    def slow(req):
        time.sleep(0.25)
        return {"facts": {"label_readable": True}}
    started = time.perf_counter()
    out = ae.run_active_evidence([f_unc()], (640, 480), llm=slow, cfg=dict(ON, timeout_s=0.05, max_retries_per_request=0, max_calls=2))
    elapsed = time.perf_counter() - started
    res = out["results"][0]
    assert res["status"] == "failed" and res["reason_code"] == "timeout" and res["attempts"] == 1 and res["calls"] == 1
    assert elapsed < 0.2 and out["changed"] is False and out["findings"] == [f_unc()]
    assert any(a["event"] == "failure" and a["reason_code"] == "timeout" for a in out["audit"])
def test_invalid_json_and_invalid_payload_are_rejected():
    payloads = [
        ("{not valid", "invalid_json"),
        (json.dumps({"status": "confirmed", "severity": "high", "confidence": 0.99}), "invalid_payload"),
        (json.dumps({"facts": {}}), "invalid_payload"),
        (json.dumps({"facts": "not-a-dict"}), "invalid_payload"),
        (json.dumps({"observed": "yes", "evidence": "x"}), "invalid_payload"),
        (json.dumps({"observed": True, "evidence": ""}), "invalid_payload"),
        (json.dumps([1, 2]), "invalid_payload"),
    ]
    for raw, expected in payloads:
        out = ae.run_active_evidence([f_unc()], (640, 480), llm=lambda r, raw=raw: raw,
                                     cfg=dict(ON, max_retries_per_request=1, max_calls=4, max_tokens=100000))
        res = out["results"][0]
        assert res["status"] == "failed" and res["reason_code"] == expected and res["attempts"] == 2 and res["calls"] == 2
        assert out["changed"] is False and out["findings"] == [f_unc()] and out["facts_patch"] == {} and out["patches"] == []
def test_token_budget_skips_before_call_and_rejects_over_budget_response():
    calls = []
    out = ae.run_active_evidence([f_unc()], (640, 480), llm=lambda r: calls.append(1) or {"facts": {"ok": 1}},
                                 cfg=dict(ON, max_tokens=10))
    assert calls == [] and out["results"][0]["status"] == "skipped" and out["results"][0]["reason_code"] == "max_tokens"
    assert out["changed"] is False and out["budget"]["calls"] == 0
    out2 = ae.run_active_evidence([f_unc()], (640, 480), llm=lambda r: {"facts": {"label_readable": True}, "usage": {"total_tokens": 999}},
                                  cfg=dict(ON, max_tokens=300, max_retries_per_request=0))
    res = out2["results"][0]
    assert res["status"] == "failed" and res["reason_code"] == "token_budget_exceeded" and out2["facts_patch"] == {}
    assert out2["budget"]["tokens"] > 300 and out2["findings"] == [f_unc()] and out2["changed"] is False
def test_evaluator_authoritative_reentry_only_updates_target_copy():
    rows = [f_unc(), f_conf()]
    orig = copy.deepcopy(rows)
    seen = []
    def evaluator(finding, patch):
        seen.append((finding, patch))
        finding["status"] = "confirmed"  # 改的是传给 evaluator 的副本，不得直写
        return {"rule_authoritative": True, "status": "confirmed", "severity": "high", "confidence": 0.91,
                "evidence": "crop label readable", "uncertainty": ""}
    out = ae.run_active_evidence(rows, (640, 480), llm=lambda r: {"facts": {"label_readable": True}}, evaluator=evaluator, cfg=ON)
    assert rows == orig and out["changed"] is True and len(out["findings"]) == len(rows) == 2
    assert out["findings"][1] == orig[1] and out["findings"][0] is not rows[0]
    top = out["findings"][0]
    assert (top["status"], top["severity"], top["confidence"]) == ("confirmed", "high", 0.91)
    assert top["evidence"] == "crop label readable" and top["rule_authoritative"] is True and top["needs_human_review"] is False
    assert top["active_evidence"][0]["source"] == "active_evidence" and top["active_evidence"][0]["before"]["status"] == "uncertain"
    assert seen[0][1]["facts"] == {"label_readable": True} and seen[0][1]["source"] == "active_evidence"
    reentry = [a for a in out["audit"] if a["event"] == "reentry"]
    assert len(reentry) == 1 and reentry[0]["before"]["status"] == "uncertain" and reentry[0]["after"]["status"] == "confirmed"
    assert reentry[0]["source"] == "active_evidence" and reentry[0]["budget"]["calls"] == 1
    assert reentry[0]["finding_ref"] == {"rule_id": "RR-REAGENT-LABEL-001", "risk_type": "reagent_management", "index": 0}
def test_evaluator_missing_or_non_authoritative_or_broken_keeps_findings_unchanged():
    facts = lambda r: {"facts": {"label_readable": True}}
    out = ae.run_active_evidence([f_unc()], (640, 480), llm=facts, evaluator=lambda f, p: {"status": "confirmed", "severity": "high", "confidence": 0.9}, cfg=ON)
    assert out["changed"] is False and out["findings"] == [f_unc()] and out["results"][0]["reentry"] == "facts_only"
    assert any(a["event"] == "facts_only" and a["source"] == "active_evidence" for a in out["audit"])
    def broken(f, p):
        raise RuntimeError("evaluator down")
    out2 = ae.run_active_evidence([f_unc()], (640, 480), llm=facts, evaluator=broken, cfg=ON)
    assert out2["changed"] is False and out2["findings"] == [f_unc()] and out2["results"][0]["reentry"] == "evaluator_error"
    assert any(a["event"] == "failure" and a["reason_code"] == "evaluator_error" for a in out2["audit"])
    bad = lambda f, p: {"rule_authoritative": True, "status": "confirmed", "severity": "catastrophic", "confidence": 0.9}
    out3 = ae.run_active_evidence([f_unc()], (640, 480), llm=facts, evaluator=bad, cfg=ON)
    assert out3["changed"] is False and out3["findings"] == [f_unc()] and out3["results"][0]["reentry"] == "invalid_rule_result"
    assert out["findings"][0]["status"] == "uncertain" and out3["facts_patch"]["ae:0:RR-REAGENT-LABEL-001"]["facts"] == {"label_readable": True}
def test_apply_rule_reentry_contract_and_validation():
    row = f_unc()
    same = ae.apply_rule_reentry(row, {"rule_authoritative": False, "status": "confirmed", "severity": "high", "confidence": 0.9})
    assert same == row and same is not row
    with pytest.raises(ValueError):
        ae.apply_rule_reentry(row, {"rule_authoritative": True, "status": "nope", "severity": "high", "confidence": 0.9})
    with pytest.raises(ValueError):
        ae.apply_rule_reentry(row, {"rule_authoritative": True, "status": "confirmed", "severity": "high", "confidence": "x"})
    new = ae.apply_rule_reentry(row, {"rule_authoritative": True,
                                       "result": {"status": "confirmed", "severity": "high", "confidence": 1.5, "evidence": "x", "uncertainty": ""}})
    assert new["status"] == "confirmed" and new["severity"] == "high" and new["confidence"] == 1.0
    assert new["evidence"] == "x" and new["needs_human_review"] is False and new["rule_authoritative"] is True
    assert row["status"] == "uncertain" and row["confidence"] == 0.45 and "rule_authoritative" not in row
def test_dry_run_when_llm_none_returns_plan_only_and_evaluator_never_called():
    rows = [f_unc()]
    eval_calls = []
    out = ae.run_active_evidence(rows, {"size": (640, 480)}, llm=None, evaluator=lambda f, p: eval_calls.append(1), cfg=ON)
    assert out["mode"] == "dry_run" and out["dry_run"] is True and out["changed"] is False and out["findings"] == rows
    assert out["facts_patch"] == {} and out["results"] == [] and eval_calls == [] and len(out["requests"]) == 1
    assert out["audit"][-1]["event"] == "planned" and out["audit"][-1]["source"] == "active_evidence"
    assert out["audit"][-1]["budget"]["calls"] == 0 and out["budget"]["calls"] == 0
