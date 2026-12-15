"""统一风险类型注册表回归测试。"""

import json
from pathlib import Path

import evaluate
from agents import PerceptionAgent
from risk_registry import (
    RISK_TYPE_WHITELIST,
    SENSOR_FUSION_RISK_TYPES,
    TRACKING_EVENT_TO_RISK_TYPE,
    TRACKING_RISK_TYPES,
    VISUAL_RISK_TYPES,
    is_valid_risk_type,
    visual_risk_types,
)
from risk_rules import RISK_TYPES as RULE_RISK_TYPES
from tracking import EVENT_TYPES, _RISK_TYPE_BY_EVENT


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_visual_risk_types_match_rules_and_strategy():
    assert VISUAL_RISK_TYPES == (
        "flammable_near_heat",
        "food_or_drink",
        "ppe_missing",
        "reagent_management",
        "spill_or_obstruction",
        "packaging_damage",
        "container_bulging",
    )
    assert RULE_RISK_TYPES == VISUAL_RISK_TYPES
    strategy = json.loads((PROJECT_ROOT / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert set(strategy["risk_types"]) == set(VISUAL_RISK_TYPES)


def test_sensor_and_tracking_types_share_one_whitelist():
    assert SENSOR_FUSION_RISK_TYPES == {
        "gas_exposure",
        "overheating",
        "temperature_rising",
        "sensor_high_alarm",
        "visual_inferred_risk",
    }
    assert TRACKING_EVENT_TO_RISK_TYPE == _RISK_TYPE_BY_EVENT
    assert set(TRACKING_EVENT_TO_RISK_TYPE) == set(EVENT_TYPES)
    assert TRACKING_RISK_TYPES <= set(VISUAL_RISK_TYPES)
    assert RISK_TYPE_WHITELIST == set(VISUAL_RISK_TYPES) | SENSOR_FUSION_RISK_TYPES
    assert is_valid_risk_type("gas_exposure")
    assert is_valid_risk_type("spill_or_obstruction")
    assert not is_valid_risk_type("ppe_missng")


def test_agents_and_evaluate_use_the_same_registry():
    assert evaluate.RISK_TYPE_WHITELIST is RISK_TYPE_WHITELIST
    assert evaluate.SENSOR_FUSION_RISK_TYPES is SENSOR_FUSION_RISK_TYPES
    assert evaluate.RISK_TYPES == VISUAL_RISK_TYPES

    strategy = {"risk_types": ["ppe_missing", "gas_exposure", "typo"]}
    assert visual_risk_types(strategy) == ("ppe_missing",)
    prompt = PerceptionAgent(object(), strategy)._build_prompt("chemistry_lab")
    assert '["ppe_missing"]' in prompt
    assert "gas_exposure" not in prompt
    assert "typo" not in prompt


def test_empty_or_legacy_risk_config_falls_back_to_registered_visual_types():
    assert visual_risk_types({}) == VISUAL_RISK_TYPES
    assert visual_risk_types({"risk_types": ["normal"]}) == VISUAL_RISK_TYPES
