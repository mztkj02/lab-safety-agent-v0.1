# -*- coding: utf-8 -*-
"""R896-EV-09: unsupported risk types must fail with an explicit adapter outcome."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from facts_v2_rule_adapter import (
    build_facts_patch,
    normalize_facts_input,
    run_rule_reentry_shadow,
)

UNSUPPORTED = [
    ("ppe_missing", "person", "人员未戴护目镜"),
    ("flammable_near_heat", "heat_source", "加热板正在工作，旁边有纸张"),
    ("packaging_damage", "container", "包装破损，内容物暴露"),
    ("container_bulging", "container", "容器明显鼓胀变形"),
]


def _compact(risk_type, category, evidence):
    return {"inv": [{"id": "o1", "region": "center", "category": category,
                     "ev": evidence, "conf": 0.9}],
            "cls": {risk_type: "candidate_objects:o1"}}


def _base(risk_type):
    return {"risk_type": risk_type, "status": "uncertain", "severity": "uncertain",
            "confidence": 0.3, "evidence": "原结论", "rule_id": "RR-UNUSED"}


@pytest.mark.parametrize("rt,category,ev", UNSUPPORTED)
def test_unsupported_risk_type_returns_explicit_outcome_without_evaluator(rt, category, ev):
    calls = []

    def spy(facts):
        calls.append(facts)
        return []

    out = run_rule_reentry_shadow(_base(rt), {}, _compact(rt, category, ev),
                                  evaluator=spy, allow_rule_upgrade=True)
    assert out["outcome"] == "adapter_unsupported_risk_type"
    assert out["applied"] is False
    assert calls == []
    assert out["patch_keys"] == []
    assert out["unsupported_reason"]
    assert rt in out["unsupported_reason"]
    assert out["rule"] is None


@pytest.mark.parametrize("rt,category,ev", UNSUPPORTED)
def test_build_facts_patch_marks_unsupported_outcome_and_reason(rt, category, ev):
    guard = normalize_facts_input(_compact(rt, category, ev), risk_types=[rt])
    assert guard["status"] == "ok"
    audit = build_facts_patch(guard, rt)
    assert audit["outcome"] == "adapter_unsupported_risk_type"
    assert audit["unsupported_reason"]
    assert audit["patch"] == {}
    assert audit["binding"] is None


def test_unknown_risk_type_is_also_explicitly_unsupported():
    raw = {"inv": [{"id": "o1", "region": "center", "category": "container",
                    "ev": "未知类型测试", "conf": 0.9}],
           "cls": {"mystery_risk": "candidate_objects:o1"}}
    calls = []
    out = run_rule_reentry_shadow(_base("mystery_risk"), {}, raw,
                                  evaluator=lambda f: calls.append(f) or [])
    assert out["outcome"] == "adapter_unsupported_risk_type"
    assert calls == []
    assert "mystery_risk" in out["unsupported_reason"]


def test_guard_failure_keeps_guard_rejected_priority_for_unsupported_type():
    out = run_rule_reentry_shadow(_base("ppe_missing"), {},
                                  _compact("ppe_missing", "person", "人员未戴护目镜"),
                                  finish_reason="length")
    assert out["outcome"] == "guard_rejected"
    assert out["applied"] is False


def test_supported_risk_type_still_calls_evaluator_and_is_not_unsupported():
    calls = []

    def spy(facts):
        calls.append(facts)
        return []

    compact = {"inv": [{"id": "o1", "region": "center", "category": "container",
                         "flags": "liq", "label": "absent", "conf": 0.9,
                         "ev": "白色塑料瓶没有标签标贴，瓶内有液体"}],
               "cls": {"reagent_management": "candidate_objects:o1"}}
    out = run_rule_reentry_shadow(_base("reagent_management"), {}, compact,
                                  evaluator=spy, allow_rule_upgrade=True)
    assert out["outcome"] != "adapter_unsupported_risk_type"
    assert len(calls) == 1
