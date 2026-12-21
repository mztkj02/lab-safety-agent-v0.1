# -*- coding: utf-8 -*-
"""UX-05 / UI4-18 root cause: analysis LLM skipped vs failed vs invalid JSON.

Only deterministic fakes; no network, no keys.
"""
import json

import pytest

from agents import RiskAnalysisAgent
from models import AgentTrace, AnalysisReport, RiskFinding


def _strategy(*, use_llm):
    return {
        "risk_types": ["ppe_missing", "reagent_management", "flammable_near_heat",
                       "food_or_drink", "spill_or_obstruction"],
        "prompts": {},
        "agents": {"analysis": {"use_llm": use_llm}},
    }


class _FakeAnalysisLLM:
    mode = "api"

    def __init__(self, *, is_simulated=False, complete_json=None):
        self.is_simulated = is_simulated
        self.calls = 0
        self._complete_json = complete_json

    def complete_json(self, system, user):
        self.calls += 1
        if self._complete_json is None:
            raise AssertionError("LLM must not be called in this path")
        return self._complete_json(system, user)


def _legacy_agent(llm, *, use_llm):
    return RiskAnalysisAgent(
        llm, None, None, _strategy(use_llm=use_llm),
        use_rules=False, use_memory=False, use_risk_rules=False,
    )


def _rule_agent(llm, *, use_llm):
    return RiskAnalysisAgent(
        llm, None, None, _strategy(use_llm=use_llm),
        use_rules=False, use_memory=False, use_risk_rules=True,
    )


def _legacy_perception():
    return {"findings": [{
        "risk_type": "ppe_missing", "severity": "high",
        "evidence": "实验台前人员未戴护目镜", "location": "实验台", "confidence": 0.8,
    }]}


def _rule_perception():
    return {
        "facts": {},
        "rule_findings": [{
            "risk_type": "ppe_missing", "rule_id": "RR-TEST", "matched_rule_ids": ["RR-TEST"],
            "severity": "medium", "status": "confirmed", "confidence": 0.9,
            "evidence": "实验台前人员未戴护目镜", "location": "实验台",
            "recommendation": "请佩戴护目镜", "time_range": "unknown", "source_image": "a.jpg",
        }],
    }


def test_legacy_disabled_shows_demo_text_not_failure():
    llm = _FakeAnalysisLLM()
    findings, trace = _legacy_agent(llm, use_llm=False).run(_legacy_perception())

    assert findings and llm.calls == 0
    assert "模型调用失败" not in " ".join(trace.conflicts)
    assert "演示：未调用真实模型，按规则默认等级。" in trace.conflicts
    assert trace.llm_status == "skipped_not_enabled"
    assert trace.llm_status_source == "policy_disabled"
    assert trace.llm_attempted is False
    assert isinstance(trace, AgentTrace)


def test_legacy_mock_mode_skips_even_when_use_llm_true():
    llm = _FakeAnalysisLLM(is_simulated=True)  # complete_json would raise AssertionError
    findings, trace = _legacy_agent(llm, use_llm=True).run(_legacy_perception())

    assert findings and llm.calls == 0
    assert "模型调用失败" not in " ".join(trace.conflicts)
    assert "演示：未调用真实模型，按规则默认等级。" in trace.conflicts
    assert trace.llm_status == "skipped_not_enabled"
    assert trace.llm_status_source == "mock_mode"
    assert trace.llm_attempted is False


def test_legacy_failed_exception_keeps_original_failure_text():
    def boom(system, user):
        raise RuntimeError("boom")

    llm = _FakeAnalysisLLM(complete_json=boom)
    # A high but invalid severity from the LLM must still fall back (A-04); here it returns nothing.
    findings, trace = _legacy_agent(llm, use_llm=True).run(_legacy_perception())

    assert llm.calls == 1
    assert "风险分析 Agent 的模型调用失败，已回退为规则默认等级。" in trace.conflicts
    assert "演示：未调用真实模型" not in " ".join(trace.conflicts)
    assert trace.llm_status == "failed_exception"
    assert trace.llm_status_source == "exception:RuntimeError"
    assert trace.llm_attempted is True


@pytest.mark.parametrize("payload", [
    {"results": []},
    {"results": "not-a-list"},
    {"not_results": []},
    [],
])
def test_legacy_invalid_json_payloads_are_classified(payload):
    llm = _FakeAnalysisLLM(complete_json=lambda system, user: payload)
    _, trace = _legacy_agent(llm, use_llm=True).run(_legacy_perception())

    assert trace.llm_status == "invalid_json"
    assert trace.llm_status_source.startswith("invalid_json:")
    assert trace.llm_attempted is True
    assert "不是有效 JSON" in " ".join(trace.conflicts)
    assert "模型调用失败" not in " ".join(trace.conflicts)


def test_legacy_parse_valueerror_and_jsondecodeerror_are_invalid_json():
    def parse_fail(system, user):
        raise ValueError("无法从模型返回中解析 JSON：{bad")

    _, trace = _legacy_agent(_FakeAnalysisLLM(complete_json=parse_fail), use_llm=True).run(
        _legacy_perception())
    assert trace.llm_status == "invalid_json"
    assert trace.llm_status_source == "invalid_json:parse_error"

    def json_fail(system, user):
        raise json.JSONDecodeError("bad", "{bad", 1)

    _, trace2 = _legacy_agent(_FakeAnalysisLLM(complete_json=json_fail), use_llm=True).run(
        _legacy_perception())
    assert trace2.llm_status == "invalid_json"
    assert trace2.llm_status_source == "invalid_json:parse_error"


def test_rule_candidates_disabled_shows_demo_and_llm_status():
    llm = _FakeAnalysisLLM()
    findings, trace = _rule_agent(llm, use_llm=False).run(_rule_perception())

    assert findings and llm.calls == 0
    assert "模型调用失败" not in " ".join(trace.conflicts)
    assert "演示：未调用真实模型，按规则默认等级。" in trace.conflicts
    assert trace.llm_status == "skipped_not_enabled"
    assert trace.llm_status_source == "policy_disabled"


def test_rule_candidates_failed_exception_keeps_recommendation_failure_text():
    def boom(system, user):
        raise TimeoutError("slow")

    llm = _FakeAnalysisLLM(complete_json=boom)
    findings, trace = _rule_agent(llm, use_llm=True).run(_rule_perception())

    assert findings and llm.calls == 1
    assert "处置建议模型调用失败，保留确定性规则建议。" in trace.conflicts
    assert trace.llm_status == "failed_exception"
    assert trace.llm_status_source == "exception:TimeoutError"
    assert trace.llm_attempted is True


def test_rule_candidates_valid_result_is_ok_and_sets_llm_status():
    llm = _FakeAnalysisLLM(complete_json=lambda system, user: {
        "results": [{"index": 0, "recommendation": "模型建议：重新佩戴护目镜"}],
    })
    findings, trace = _rule_agent(llm, use_llm=True).run(_rule_perception())

    assert findings[0].recommendation == "模型建议：重新佩戴护目镜"
    assert trace.llm_status == "ok"
    assert trace.llm_status_source == ""
    assert trace.llm_attempted is True
    assert not any("演示：未调用真实模型" in item for item in trace.conflicts)


def test_analysis_trace_to_dict_includes_llm_status_fields():
    _, trace = _legacy_agent(_FakeAnalysisLLM(), use_llm=False).run(_legacy_perception())
    as_dict = trace.to_dict()
    assert as_dict["llm_status"] == "skipped_not_enabled"
    assert as_dict["llm_status_source"] == "policy_disabled"
    assert as_dict["llm_failure_source"] == "policy_disabled"
    assert as_dict["llm_attempted"] is False
    # Other AgentTrace fields are still serialized.
    assert as_dict["agent"] == "风险分析 Agent"
    assert "conflicts" in as_dict


def test_analysis_report_to_dict_carries_llm_status_into_result_json():
    _, trace = _legacy_agent(_FakeAnalysisLLM(), use_llm=False).run(_legacy_perception())
    report = AnalysisReport(
        sample_id="ux05", input_path="a.jpg", scenario="chemistry_lab", mode="api",
        strategy_version="test", findings=[], traces=[trace],
    )
    result = report.to_dict()
    assert result["traces"][0]["llm_status"] == "skipped_not_enabled"
    assert result["traces"][0]["llm_status_source"] == "policy_disabled"
    assert result["traces"][0]["llm_attempted"] is False
