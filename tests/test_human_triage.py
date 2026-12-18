"""A8 人机协同分诊队列原型：纯离线单测（默认 off / 队列 / 评分 / 预算 / 裁决 / 统计）。"""
import copy
import json

import pytest

import human_triage as ht
from models import RiskFinding

ON = {"enabled": True}

def _f(**kw):
    base = {"risk_type": "ppe_missing", "severity": "high", "status": "uncertain", "confidence": 0.4, "evidence": "visible",
            "location": "bench-left", "time_range": "00:00-00:05", "instance_id": "", "uncertainty": "", "needs_human_review": False,
            "analysis_severity": "", "disagreement": "", "evidence_caveat": "", "source_image": ""}
    return {**base, **kw}

def test_default_off_returns_enabled_false_empty_queue():
    items = [_f(instance_id="a"), _f(status="warning", instance_id="b")]
    result = ht.build_triage_queue(items)
    assert result["enabled"] is False and result["queue"] == [] and result["skipped"] == []
    assert ht.build_triage_queue(items, max_items=3, cfg={"enabled": False})["enabled"] is False
    assert ht.build_triage_queue(None, cfg={})["queue"] == []
    summary = ht.summarize_triage(result)
    assert summary["enabled"] is False and summary["queued"] == 0 and summary["top_ref"] is None

def test_uncertain_warning_and_low_confidence_enqueue():
    items = [_f(instance_id="u"),
             _f(status="warning", severity="low", confidence=0.9, instance_id="w"),
             _f(status="confirmed", confidence=0.6, instance_id="c")]
    result = ht.build_triage_queue(items, cfg=ON)
    by_id = {q["instance_id"]: q for q in result["queue"]}
    assert "status_uncertain" in by_id["u"]["reasons"] and "status_warning" in by_id["w"]["reasons"] and "low_confidence" in by_id["c"]["reasons"]
    assert result["candidates"] == 3 and result["skipped"] == []
    assert all(q["needs_human_review"] is True and q["redacted"] is True for q in result["queue"])
    assert all(q["rank"] >= 1 and q["evidence_hint"] for q in result["queue"])

def test_boundary_conflict_and_flag_enqueue_high_confirmed():
    items = [
        _f(status="confirmed", confidence=0.95, instance_id="boundary", evidence_caveat="仅见瓶身"),
        _f(status="confirmed", confidence=0.95, instance_id="disagree", disagreement="分析 high / 复核 medium"),
        _f(status="confirmed", confidence=0.95, instance_id="mismatch", analysis_severity="high", severity="medium"),
        _f(status="confirmed", confidence=0.95, instance_id="flag", needs_human_review=True),
    ]
    by_id = {q["instance_id"]: q for q in ht.build_triage_queue(items, cfg=ON)["queue"]}
    assert "evidence_boundary" in by_id["boundary"]["reasons"] and "conflict_disagreement" in by_id["disagree"]["reasons"]
    assert "conflict_severity_mismatch" in by_id["mismatch"]["reasons"] and "needs_human_review_flag" in by_id["flag"]["reasons"]
    rf = RiskFinding(risk_type="reagent_management", severity="high", status="confirmed", confidence=0.95,
                     evidence="visible", instance_id="text-boundary", uncertainty="证据边界：画面被遮挡")
    r = ht.build_triage_queue([rf], cfg=ON)
    assert r["candidates"] == 1 and "evidence_boundary" in r["queue"][0]["reasons"]

def test_confirmed_high_confidence_and_non_candidates_skipped():
    items = [_f(status="confirmed", confidence=0.95, instance_id="ok"),
             _f(status="confirmed", confidence=0.85, instance_id="edge"),
             _f(status="rejected", confidence=0.99, instance_id="rej"),
             _f(status="candidate", confidence=0.0, instance_id="raw")]
    result = ht.build_triage_queue(items, cfg=ON)
    assert result["queue"] == [] and result["candidates"] == 0 and result["truncated"] == 0
    assert {s["instance_id"]: s["reason"] for s in result["skipped"]} == {"ok": "confirmed_high_confidence", "edge": "confirmed_high_confidence", "rej": "status_rejected", "raw": "status_candidate_not_reviewed"}

def test_low_confidence_threshold_is_strictly_less():
    items = [_f(status="confirmed", confidence=0.8499, instance_id="low"),
             _f(status="confirmed", confidence=0.85, instance_id="high")]
    result = ht.build_triage_queue(items, cfg=ON)
    assert [q["instance_id"] for q in result["queue"]] == ["low"]
    assert result["queue"][0]["reasons"] == ["low_confidence"]
    assert result["skipped"][0]["reason"] == "confirmed_high_confidence"

def test_sorting_and_stable_input_order_ties():
    items = [_f(risk_type="spill_or_obstruction", severity="low", instance_id="low"),
             _f(risk_type="ppe_missing", severity="high", instance_id="tie1"),
             _f(risk_type="ppe_missing", severity="high", instance_id="tie2"),
             _f(risk_type="reagent_management", severity="medium", instance_id="mid")]
    queue = ht.build_triage_queue(items, cfg=ON)["queue"]
    assert [q["instance_id"] for q in queue] == ["tie1", "tie2", "mid", "low"]
    assert [q["rank"] for q in queue] == [1, 2, 3, 4]
    scores = [q["priority_score"] for q in queue]
    assert scores == sorted(scores, reverse=True) and scores[0] == scores[1] > scores[2] > scores[3]
    flipped = ht.build_triage_queue([items[2], items[1], items[3], items[0]], cfg=ON)["queue"]
    assert [q["instance_id"] for q in flipped] == ["tie2", "tie1", "mid", "low"]

def test_max_items_hard_budget_and_truncation():
    items = [_f(instance_id=f"i{i}", severity="high" if i == 0 else "low") for i in range(5)]
    result = ht.build_triage_queue(items, max_items=2, cfg=ON)
    assert len(result["queue"]) == 2 and result["candidates"] == 5
    assert result["queued"] == 2 and result["truncated"] == 3
    assert [q["rank"] for q in result["queue"]] == [1, 2]
    assert result["budget"] == {"max_items": 2, "used": 2, "remaining": 0}
    assert result["skipped"] == [] and result["queue"][0]["instance_id"] == "i0"
    zero = ht.build_triage_queue(items, max_items=0, cfg=ON)
    assert zero["queue"] == [] and zero["truncated"] == 5 and zero["budget"]["remaining"] == 0
    assert len(ht.build_triage_queue(items, cfg={"enabled": True, "max_items": 1})["queue"]) == 1
    with pytest.raises(ValueError): ht.build_triage_queue(items, max_items=-1, cfg=ON)
    with pytest.raises(ValueError): ht.build_triage_queue(items, max_items=True, cfg=ON)

def test_dedupe_same_finding_keeps_best_candidate():
    items = [
        _f(instance_id="dup", status="confirmed", confidence=0.95, evidence_caveat="仅见手套盒"),
        _f(instance_id="dup", status="uncertain", confidence=0.4),
        _f(instance_id="dup", risk_type="reagent_management", status="uncertain", confidence=0.4),
        _f(instance_id="dup2", status="uncertain", confidence=0.4),
        dict(_f(), evidence="x"),
        dict(_f(), evidence="x"),
    ]
    result = ht.build_triage_queue(items, cfg=ON)
    assert result["total_findings"] == 6 and result["candidates"] == 4 and result["deduplicated"] == 2
    assert sorted(q["instance_id"] for q in result["queue"]) == ["", "dup", "dup", "dup2"]
    assert len([q for q in result["queue"] if q["risk_type"] == "reagent_management"]) == 1
    dup_skip = [s for s in result["skipped"] if s["instance_id"] == "dup"]
    assert len(dup_skip) == 1 and dup_skip[0]["finding_ref"] == "finding:0"
    assert dup_skip[0]["reason"] == "duplicate_of:finding:1"
    x_skips = [s for s in result["skipped"] if s["instance_id"] == ""]
    assert len(x_skips) == 1 and x_skips[0]["finding_ref"] == "finding:5"
    assert x_skips[0]["reason"] == "duplicate_of:finding:4"
    clean = [_f(status="confirmed", confidence=0.95, evidence="clean"), _f(status="confirmed", confidence=0.95, evidence="clean")]
    clean_result = ht.build_triage_queue(clean, cfg=ON)
    assert clean_result["queue"] == []
    assert [s["reason"] for s in clean_result["skipped"]] == ["confirmed_high_confidence", "duplicate_of:finding:0"]

def test_custom_weights_and_risk_type_multipliers():
    items = [_f(risk_type="ppe_missing", instance_id="ppe"),
             _f(risk_type="spill_or_obstruction", instance_id="spill")]
    default = ht.build_triage_queue(items, cfg=ON)["queue"]
    assert [q["instance_id"] for q in default] == ["ppe", "spill"]
    custom = ht.build_triage_queue(items, cfg={"enabled": True, "risk_type_weights": {
        "ppe_missing": 0.5, "spill_or_obstruction": 2.0}})["queue"]
    assert [q["instance_id"] for q in custom] == ["spill", "ppe"]
    assert custom[0]["score_breakdown"]["risk_type_weight"] == 2.0
    sev_items = [_f(instance_id="hi", severity="high"), _f(instance_id="lo", severity="low", risk_type="spill_or_obstruction")]
    sev_custom = ht.build_triage_queue(sev_items, cfg={"enabled": True, "severity_weights": {
        "high": 1.0, "low": 9.0}})["queue"]
    assert [q["instance_id"] for q in sev_custom] == ["lo", "hi"]
    assert sev_custom[0]["score_breakdown"]["severity_weight"] == 9.0

def test_score_breakdown_formula_and_evidence_gap_clamp():
    one = ht.build_triage_queue([_f(instance_id="s")], cfg=ON)["queue"][0]
    assert one["reasons"] == ["status_uncertain"]
    assert one["priority_score"] == 8.64  # 3.0 * 1.5 * 1.2 * 1.6 * 1.0
    b = one["score_breakdown"]
    assert (b["severity_weight"], b["evidence_gap"], b["risk_type_weight"], b["confidence_factor"], b["trigger_multiplier"]) == (3.0, 1.5, 1.2, 1.6, 1.0)
    heavy = _f(instance_id="heavy", confidence=0.3, uncertainty="证据边界：被遮挡", evidence_caveat="仅局部可见",
               disagreement="两 Agent 意见不一致", analysis_severity="low", severity="high")
    hq = ht.build_triage_queue([heavy], cfg=ON)["queue"][0]
    assert hq["score_breakdown"]["evidence_gap"] == 2.5  # 1.0+0.5+0.5+0.25+0.5=2.75 -> clamp
    assert hq["score_breakdown"]["trigger_multiplier"] == round(1.3 * 1.15, 4)
    assert "conflict_disagreement" in hq["reasons"] and "conflict_severity_mismatch" in hq["reasons"]
    assert hq["priority_score"] == round(3.0 * 2.5 * 1.2 * (1.0 + 0.7) * (1.3 * 1.15), 4)

def test_redaction_hides_raw_evidence_uncertainty_and_paths():
    secret = "学生张三 13800138000 在 /home/alice/lab/secret.txt 的配方，邮箱 a@b.com"
    f = _f(instance_id="pii", evidence=secret, uncertainty="隐藏线索 13800138000",
           location="C:\\Users\\alice\\Desktop\\实验室平面图.png", source_image="C:/Users/alice/secret.jpg")
    result = ht.build_triage_queue([f], cfg=ON)
    payload = json.dumps(result, ensure_ascii=False)
    assert "13800138000" not in payload and "alice" not in payload and "张三" not in payload and "a@b.com" not in payload
    assert secret not in payload and "隐藏线索" not in payload
    item = result["queue"][0]
    assert item["redacted"] is True and item["evidence_hint"].startswith("核对 ppe_missing")
    assert "<path>" in item["evidence_hint"] and item["evidence_hint"].count("<path>") == 2
    assert "evidence" not in item and "uncertainty" not in item

def test_deepcopy_inputs_and_result_detached():
    src = _f(instance_id="a", uncertainty="证据边界 遮挡")
    rf = RiskFinding(risk_type="reagent_management", severity="high", status="uncertain", confidence=0.3,
                     evidence="visible", instance_id="b")
    snap_src, snap_rf = copy.deepcopy(src), copy.deepcopy(rf)
    result = ht.build_triage_queue({"sample_id": "s1", "findings": [src, rf]}, cfg=ON)
    assert src == snap_src and rf == snap_rf
    assert result["candidates"] == 2 and {q["instance_id"] for q in result["queue"]} == {"a", "b"}
    scores = [q["priority_score"] for q in result["queue"]]
    src["evidence_caveat"] = "changed"
    rf.confidence = 0.99
    assert src != snap_src and rf != snap_rf
    result["queue"][0]["reasons"].append("mutated")
    assert "mutated" not in result["queue"][1]["reasons"]  # 队列项相互独立
    fresh = ht.build_triage_queue({"findings": [snap_src, snap_rf]}, cfg=ON)
    assert [q["priority_score"] for q in fresh["queue"]] == scores
    assert all("mutated" not in q["reasons"] for q in fresh["queue"])

def test_record_verdict_returns_pending_event_without_source_mutation():
    item = ht.build_triage_queue([_f(instance_id="v")], cfg=ON)["queue"][0]
    snapshot = copy.deepcopy(item)
    event = ht.record_verdict(item, "confirmed", " 李老师 ", " 复核通过 ", "2026-12-19T05:00:00+08:00")
    assert event["event_type"] == "human_triage_verdict" and event["pending_writeback"] is True
    assert event["applied"] is False and event["verdict"] == "confirm"
    assert event["finding_ref"] == item["finding_ref"] and event["risk_type"] == "ppe_missing"
    assert event["instance_id"] == "v" and event["reviewer"] == "李老师" and event["note"] == "复核通过"
    assert event["at"] == "2026-12-19T05:00:00+08:00" and event["redacted"] is True
    assert item == snapshot
    for word in ht.VERDICT_ALLOWLIST:
        assert ht.record_verdict(item, word, "r", "", 1)["verdict"] == word
    assert ht.record_verdict(item, "rejected", "r", "", "t")["verdict"] == "reject" and ht.record_verdict(item, "downgraded", "r", "", "t")["verdict"] == "downgrade"

def test_record_verdict_rejects_invalid_inputs():
    item = ht.build_triage_queue([_f(instance_id="v")], cfg=ON)["queue"][0]
    bad_calls = [
        (item, "approve", "r", "", "t"), (item, "", "r", "", "t"), (item, None, "r", "", "t"),
        (item, "confirm", "   ", "", "t"), (item, "confirm", 123, "", "t"), (item, "confirm", "r", None, "t"),
        (item, "confirm", "r", ["x"], "t"), (item, "confirm", "r", "", ""), (item, "confirm", "r", "", None),
        (item, "confirm", "r", "", True), ("not-an-item", "confirm", "r", "", "t"),
        ({"risk_type": "ppe_missing"}, "confirm", "r", "", "t"), ([], "confirm", "r", "", "t"),
    ]
    for args in bad_calls:
        with pytest.raises(ValueError): ht.record_verdict(*args)

def test_summarize_triage_statistics():
    items = [_f(instance_id="a"), _f(instance_id="b", evidence_caveat="遮挡"),
             _f(instance_id="c", risk_type="reagent_management", severity="medium", status="warning", confidence=0.9),
             _f(instance_id="ok", status="confirmed", confidence=0.98)]
    result = ht.build_triage_queue(items, max_items=2, cfg=ON)
    summary = ht.summarize_triage(result)
    assert summary["enabled"] is True and summary["total_findings"] == 4
    assert (summary["candidates"], summary["queued"], summary["skipped"], summary["truncated"]) == (3, 2, 1, 1)
    assert (summary["budget_max"], summary["budget_used"], summary["needs_human_review"]) == (2, 2, 2)
    assert summary["by_risk_type"] == {"ppe_missing": 2} and summary["by_status"] == {"uncertain": 2}
    assert summary["by_reason"]["status_uncertain"] == 2 and summary["by_reason"]["evidence_boundary"] == 1
    assert summary["skipped_by_reason"] == {"confirmed_high_confidence": 1}
    scores = [q["priority_score"] for q in result["queue"]]
    assert summary["top_ref"] == result["queue"][0]["finding_ref"] and summary["top_priority_score"] == max(scores)
    assert summary["avg_priority_score"] == round(sum(scores) / len(scores), 4)
    off = ht.summarize_triage(ht.build_triage_queue(items))
    assert off["enabled"] is False and off["queued"] == 0 and off["candidates"] == 0 and off["top_ref"] is None
    assert ht.summarize_triage(None)["queued"] == 0 and ht.summarize_triage({})["top_ref"] is None
    result["queue"].clear(); assert len(summary["by_risk_type"]) == 1  # summary 是独立快照，不随后续 result 变更

def test_report_dict_single_finding_and_unsupported_items():
    rf = RiskFinding(risk_type="reagent_management", severity="high", status="uncertain", confidence=0.2,
                     evidence="visible", instance_id="rf-1")
    report = {"sample_id": "s1", "findings": [rf, _f(instance_id="d-1")]}
    by_report = ht.build_triage_queue(report, cfg=ON)
    assert by_report["total_findings"] == 2 and by_report["candidates"] == 2
    assert {q["risk_type"] for q in by_report["queue"]} == {"reagent_management", "ppe_missing"}
    assert ht.build_triage_queue(_f(instance_id="single"), cfg=ON)["candidates"] == 1
    mixed = ht.build_triage_queue([_f(instance_id="ok"), "junk", 42], cfg=ON)
    assert mixed["candidates"] == 1
    assert [s["reason"] for s in mixed["skipped"]] == ["unsupported_item", "unsupported_item"]
    assert [s["finding_ref"] for s in mixed["skipped"]] == ["finding:1", "finding:2"]
    with pytest.raises(TypeError): ht.build_triage_queue({"no_findings": []}, cfg=ON)
    assert ht.build_triage_queue({"findings": []}, cfg=ON)["queue"] == []
