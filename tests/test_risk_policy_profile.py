"""task-97：用户可调风险口径 profile 的 pytest 验收（零 API、只读默认 config）。

覆盖：默认值对应用户 7 条答复、006 normal、试剂近看/远距、active 15s、
覆盖与 revision/user_modified、非法参数/未知 risk_type、深拷贝不变式、
R1 deprecated、食品/胀袋路由、灰区 human_review、hash 确定性/变化、JSON 可序列化与 CLI。
"""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import risk_policy_profile as rpp

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BASELINE_EFFECTIVE_HASH = "b3a9d448a605129d2bce01e4d7e576893cb5f059e8c70a0daf3e22220009ea3e"
FIXED_NOW = "2026-12-19T20:30:00Z"


@pytest.fixture()
def policy():
    return rpp.load_policy()


@pytest.fixture()
def baseline_hash(policy):
    return rpp.effective_policy_hash(policy)


# --------------------------------------------------------------------------- #
# 默认 profile：元数据 & 用户 7 条答复映射
# --------------------------------------------------------------------------- #


def test_load_defaults_metadata(policy):
    assert policy["schema"] == "risk-policy-profile-v1"
    assert policy["version"] == "r746"
    assert policy["status"] == "user_confirmed_policy_not_acceptance"
    assert policy["confirmed_by"] == "user-wechat"
    assert policy["updated_by"] == "riskpolicy-r746"
    assert policy["all_user_tunable"] is True
    assert policy["wired_into_default_pipeline"] is False
    assert policy["revision"] == 0 and policy["user_modified"] is False
    assert policy["source_report"] == "reports/fusion/risk_definition_user_confirmed_r746.json"
    assert policy["raw_answer_ref"].endswith("risk_definition_user_confirmed_r746.json#raw_message")
    assert "006正常" in policy["raw_answer"] and "15s" in policy["raw_answer"]
    assert policy["notes"] and all(isinstance(note, str) and note for note in policy["notes"])
    assert rpp.validate_policy(policy) is True


def test_all_seven_rules_user_editable_and_match_core_risk_types(policy):
    from risk_rules import RISK_TYPES as CORE_RISK_TYPES

    assert tuple(policy["rules"].keys()) == rpp.RISK_TYPES
    assert len(rpp.RISK_TYPES) == 7
    assert set(rpp.RISK_TYPES) == set(CORE_RISK_TYPES)
    for risk_type in rpp.RISK_TYPES:
        rule = policy["rules"][risk_type]
        assert rule["risk_type"] == risk_type
        assert rule["user_editable"] is True
        assert rule["source"] == "user_confirmed_2026-12-19"
        assert rule["user_option"] == rpp.EXPECTED_USER_OPTIONS[risk_type]
        assert rule["summary"] and rule["user_reply"]
        assert rule["params"]
        assert set(rule["param_sources"]) == set(rule["params"])
        assert set(rule["param_sources"].values()) <= set(rpp.SOURCES)
        defaults = {
            key for key, source in rule["param_sources"].items() if source == "default_assumption"
        }
        assert set(rule["default_assumption_notes"]) == defaults
        assert all(note.strip() for note in rule["default_assumption_notes"].values())
        assert rule["user_modified"] is False and rule["revision"] == 0
    assert policy["revision"] == 0 and policy["user_modified"] is False


def test_ppe_defaults_and_006_is_normal(policy):
    rule = policy["rules"]["ppe_missing"]
    assert rule["user_option"] == "A"
    assert rule["params"]["required_ppe"] == ["lab_coat", "goggles", "gloves"]
    assert rule["params"]["applies"] == "hands_on_at_bench"
    assert rule["params"]["exemptions"] == ["visitor", "office", "demo"]
    assert rule["params"]["case_006"] == "normal"
    assert rule["params"]["configurable"] is True
    assert set(rule["param_sources"].values()) == {"user_confirmed_2026-12-19"}
    assert rule["default_assumption_notes"] == {}


def test_reagent_defaults_close_visible_counts_and_unclear_goes_human_review(policy):
    rule = policy["rules"]["reagent_management"]
    params = rule["params"]
    assert rule["user_option"] == "A"
    assert params["close_visible_label_defects"] == ["missing", "damaged", "illegible"]
    assert params["distant_or_cabinet_unclear_label_policy"] == "human_review"
    assert params["clearly_visible_unlabeled_bottle_in_cabinet"] is True
    assert params["require_nonordinary_or_non_teaching"] is True
    assert set(rule["param_sources"].values()) == {"user_confirmed_2026-12-19"}


def test_flammable_defaults_active_b_window_15s_and_default_assumptions(policy):
    rule = policy["rules"]["flammable_near_heat"]
    params = rule["params"]
    assert rule["user_option"] == "B"
    assert params["active_option"] == "B"
    assert params["residual_heat_active_window_s"] == 15
    assert rule["param_sources"]["residual_heat_active_window_s"] == "user_confirmed_2026-12-19"
    # 近热源条件：用户未逐项改，按原提案默认，可调；50cm 明确标注为默认假设。
    assert params["require_active_heat_source"] is True
    assert params["require_distinct_identifiable_flammable"] is True
    assert params["require_same_bench"] is True
    assert params["same_bench_max_distance_cm"] == 50.0
    assert params["require_no_barrier"] is True
    assert params["unknown_liquid_counts_as_flammable"] is False
    assert params["heat_source_only_counts"] is False
    for key in (
        "require_active_heat_source",
        "require_distinct_identifiable_flammable",
        "require_same_bench",
        "same_bench_max_distance_cm",
        "require_no_barrier",
        "unknown_liquid_counts_as_flammable",
        "heat_source_only_counts",
    ):
        assert rule["param_sources"][key] == "default_assumption"
        assert key in rule["default_assumption_notes"]
        assert "用户未单独改" in rule["default_assumption_notes"][key]


def test_food_defaults_only_opened_consumed_exposed_and_cabinet_routes_to_reagent(policy):
    rule = policy["rules"]["food_or_drink"]
    params = rule["params"]
    assert rule["user_option"] == "B"
    assert params["qualifying_states"] == ["opened", "consumed", "exposed"]
    assert "sealed_unopened" not in params["qualifying_states"]
    assert "unopened" not in params["qualifying_states"]
    assert params["food_in_reagent_cabinet_risk_type"] == "reagent_management"
    assert rule["param_sources"]["food_in_reagent_cabinet_risk_type"] == "user_confirmed_2026-12-19"
    assert params["empty_or_packaging_only_policy"] == "human_review"
    assert rule["param_sources"]["empty_or_packaging_only_policy"] == "default_assumption"
    assert "empty_or_packaging_only_policy" in rule["default_assumption_notes"]


def test_packaging_defaults_and_puffy_bag_routes_to_container_bulging(policy):
    rule = policy["rules"]["packaging_damage"]
    params = rule["params"]
    assert rule["user_option"] == "A"
    assert params["rupture_required"] is True
    assert params["barrier_breach_or_content_exposed_required"] is True
    assert params["crease_counts"] is False
    assert params["stale_counts"] is False
    assert params["label_damage_only_counts"] is False
    assert params["exterior_box_only_counts"] is False
    assert params["puffy_bag_risk_type"] == "container_bulging"
    assert params["puffy_bag_risk_type"] != "packaging_damage"
    assert rule["param_sources"]["puffy_bag_risk_type"] == "user_confirmed_2026-12-19"
    assert set(rule["param_sources"].values()) == {"user_confirmed_2026-12-19"}


def test_spill_defaults_visible_or_blocks_only_and_old_residue_human_review(policy):
    rule = policy["rules"]["spill_or_obstruction"]
    params = rule["params"]
    assert rule["user_option"] == "A"
    assert params["visible_liquid_or_leak_counts"] is True
    assert params["blocks_aisle_or_exit_counts"] is True
    assert params["old_stain_policy"] == "human_review"
    assert params["bio_cabinet_brown_residue_policy"] == "human_review"
    assert params["reflection_shadow_texture_counts"] is False
    assert params["liquid_contained_in_tray_counts"] is False
    assert set(rule["param_sources"].values()) == {"user_confirmed_2026-12-19"}


def test_bulging_defaults_any_container_and_commons035_frame_defaults_to_human_review(policy):
    rule = policy["rules"]["container_bulging"]
    params = rule["params"]
    assert rule["user_option"] == "A"
    assert params["applies_to"] == "any_container_or_sealed_package"
    assert params["obvious_bulge_counts"] is True
    assert params["severe_deformation_counts"] is True
    assert params["slight_dent_counts"] is False
    assert params["natural_wrinkle_counts"] is False
    assert params["commons035_frame_policy"] == "human_review"
    assert rule["param_sources"]["commons035_frame_policy"] == "default_assumption"
    assert "commons_035" in rule["default_assumption_notes"]["commons035_frame_policy"]
    assert params["unclear_or_occluded_policy"] == "human_review"
    assert rule["param_sources"]["unclear_or_occluded_policy"] == "default_assumption"


def test_r1_is_deprecated_contradicts_user_2a_and_not_executable(policy):
    deprecated = policy["deprecated_rules"]
    assert set(deprecated) == {"F_reagent_label_nonempty"}
    entry = deprecated["F_reagent_label_nonempty"]
    assert entry["status"] == "deprecated_contradicts_user_2A"
    assert entry["source"] == "user_confirmed_2026-12-19"
    assert "2A" in entry["reason"] and "冲突" in entry["reason"]
    assert "reagent_management" in entry["superseded_by"]
    assert "F_reagent_label_nonempty" not in policy["rules"]
    with pytest.raises(rpp.UnknownRiskTypeError):
        rpp.get_rule(policy, "F_reagent_label_nonempty")


# --------------------------------------------------------------------------- #
# 覆盖：示例、range、revision、persistence、不变式
# --------------------------------------------------------------------------- #


def test_override_window_to_30_persists_validates_and_increments_revision(policy, tmp_path, baseline_hash):
    snapshot = copy.deepcopy(policy)
    updated = rpp.set_param(
        policy,
        "flammable_near_heat",
        "residual_heat_active_window_s",
        30,
        updated_by="user-wechat",
        now=FIXED_NOW,
    )
    assert updated["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 30
    assert policy == snapshot  # 原对象不被修改
    assert updated["rules"]["flammable_near_heat"]["user_modified"] is True
    assert updated["rules"]["flammable_near_heat"]["revision"] == 1
    assert updated["revision"] == 1
    assert updated["user_modified"] is True
    assert updated["updated_by"] == "user-wechat"
    assert updated["updated_at"] == FIXED_NOW
    assert updated["created_at"] == policy["created_at"]
    assert rpp.validate_policy(updated) is True
    assert rpp.effective_policy_hash(updated) != baseline_hash

    path = tmp_path / "profile_window30.json"
    saved = rpp.save_policy(updated, path)
    assert saved == path
    reloaded = rpp.load_policy(path)
    assert reloaded == updated
    assert reloaded["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 30
    assert reloaded["revision"] == 1
    assert rpp.effective_policy_hash(reloaded) == rpp.effective_policy_hash(updated)


def test_override_ppe_to_gloves_only_and_tune_exemptions(policy, baseline_hash):
    updated = rpp.set_param(
        policy, "ppe_missing", "required_ppe", ["gloves"], now=FIXED_NOW
    )
    assert updated["rules"]["ppe_missing"]["params"]["required_ppe"] == ["gloves"]
    assert updated["rules"]["ppe_missing"]["params"]["exemptions"] == ["visitor", "office", "demo"]
    assert rpp.validate_policy(updated) is True
    assert rpp.effective_policy_hash(updated) != baseline_hash

    more = rpp.update_rule(
        updated,
        "ppe_missing",
        exemptions=["short_visit"],
        applies="chemical_or_hazardous_only",
        now=FIXED_NOW,
    )
    assert more["rules"]["ppe_missing"]["params"]["exemptions"] == ["short_visit"]
    assert more["rules"]["ppe_missing"]["params"]["applies"] == "chemical_or_hazardous_only"
    assert more["rules"]["ppe_missing"]["params"]["required_ppe"] == ["gloves"]
    assert more["rules"]["ppe_missing"]["revision"] == 2
    assert more["revision"] == 2
    assert more["user_modified"] is True
    # 空豁免/空三件套也合法（用户显式关闭该条件）。
    disabled = rpp.set_param(more, "ppe_missing", "exemptions", [], now=FIXED_NOW)
    assert disabled["rules"]["ppe_missing"]["params"]["exemptions"] == []
    assert rpp.validate_policy(disabled) is True
    assert policy["rules"]["ppe_missing"]["params"]["required_ppe"] == ["lab_coat", "goggles", "gloves"]


def test_override_006_normal_to_risk(policy, baseline_hash):
    updated = rpp.set_param(policy, "ppe_missing", "case_006", "risk", now=FIXED_NOW)
    assert updated["rules"]["ppe_missing"]["params"]["case_006"] == "risk"
    assert updated["revision"] == 1
    assert updated["rules"]["ppe_missing"]["user_modified"] is True
    assert rpp.validate_policy(updated) is True
    assert rpp.effective_policy_hash(updated) != baseline_hash
    assert policy["rules"]["ppe_missing"]["params"]["case_006"] == "normal"


def test_update_rule_accepts_mapping_and_kwargs_and_revisions_are_consistent(policy):
    p1 = rpp.update_rule(
        policy,
        "flammable_near_heat",
        {"residual_heat_active_window_s": 30},
        same_bench_max_distance_cm=100.0,
        now=FIXED_NOW,
    )
    params = p1["rules"]["flammable_near_heat"]["params"]
    assert params["residual_heat_active_window_s"] == 30
    assert params["same_bench_max_distance_cm"] == 100.0
    assert params["require_same_bench"] is True and params["require_no_barrier"] is True
    assert p1["rules"]["flammable_near_heat"]["revision"] == 1
    assert p1["revision"] == 1 and p1["user_modified"] is True
    assert rpp.validate_policy(p1) is True

    p2 = rpp.update_rule(p1, "flammable_near_heat", residual_heat_active_window_s=45, now=FIXED_NOW)
    assert p2["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 45
    assert p2["rules"]["flammable_near_heat"]["params"]["same_bench_max_distance_cm"] == 100.0
    assert p2["rules"]["flammable_near_heat"]["revision"] == 2
    assert p2["revision"] == 2 and p2["user_modified"] is True
    assert p2["rules"]["flammable_near_heat"]["user_modified"] is True
    assert p1["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 30
    assert policy["revision"] == 0
    assert policy["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 15

    # 不同 rule 各改一次：top revision = 各 rule revision 之和。
    p3 = rpp.set_param(p2, "ppe_missing", "case_006", "risk", now=FIXED_NOW)
    assert p3["revision"] == 3
    assert p3["rules"]["flammable_near_heat"]["revision"] == 2
    assert p3["rules"]["ppe_missing"]["revision"] == 1
    assert sum(rule["revision"] for rule in p3["rules"].values()) == p3["revision"] == 3
    assert rpp.validate_policy(p3) is True


def test_unresolved_gray_defaults_are_tunable(policy, baseline_hash):
    p_commons = rpp.set_param(
        policy, "container_bulging", "commons035_frame_policy", "risk", now=FIXED_NOW
    )
    assert p_commons["rules"]["container_bulging"]["params"]["commons035_frame_policy"] == "risk"
    assert rpp.validate_policy(p_commons) is True
    assert rpp.effective_policy_hash(p_commons) != baseline_hash

    p_empty = rpp.set_param(
        policy, "food_or_drink", "empty_or_packaging_only_policy", "risk", now=FIXED_NOW
    )
    assert p_empty["rules"]["food_or_drink"]["params"]["empty_or_packaging_only_policy"] == "risk"
    assert rpp.validate_policy(p_empty) is True

    p_stain = rpp.set_param(
        policy, "spill_or_obstruction", "old_stain_policy", "risk", now=FIXED_NOW
    )
    assert p_stain["rules"]["spill_or_obstruction"]["params"]["old_stain_policy"] == "risk"
    assert rpp.validate_policy(p_stain) is True

    p_label = rpp.set_param(
        policy, "reagent_management", "distant_or_cabinet_unclear_label_policy", "risk", now=FIXED_NOW
    )
    assert p_label["rules"]["reagent_management"]["params"][
        "distant_or_cabinet_unclear_label_policy"
    ] == "risk"
    assert rpp.validate_policy(p_label) is True

    p_foodmap = rpp.set_param(
        policy, "food_or_drink", "food_in_reagent_cabinet_risk_type", "food_or_drink", now=FIXED_NOW
    )
    assert p_foodmap["rules"]["food_or_drink"]["params"][
        "food_in_reagent_cabinet_risk_type"
    ] == "food_or_drink"
    assert rpp.validate_policy(p_foodmap) is True

    p_puffy = rpp.set_param(
        policy, "packaging_damage", "puffy_bag_risk_type", "container_bulging", now=FIXED_NOW
    )
    assert rpp.validate_policy(p_puffy) is True


def test_override_same_value_still_marks_user_modified_but_hash_is_effective(policy, baseline_hash):
    same = rpp.set_param(
        policy, "flammable_near_heat", "residual_heat_active_window_s", 15, now=FIXED_NOW
    )
    assert same["revision"] == 1
    assert same["rules"]["flammable_near_heat"]["user_modified"] is True
    assert rpp.effective_policy_hash(same) == baseline_hash  # 有效参数未变 -> hash 不变


# --------------------------------------------------------------------------- #
# 非法输入 / 未知 risk_type / 错误不污染入参
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("value", [0, 0.0, 0.5, 15, 30, 300, 300.0])
def test_residual_heat_active_window_valid_bounds(policy, value):
    updated = rpp.set_param(
        policy, "flammable_near_heat", "residual_heat_active_window_s", value, now=FIXED_NOW
    )
    assert updated["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == value
    assert rpp.validate_policy(updated) is True


@pytest.mark.parametrize(
    "value", [-0.01, -1, 300.01, 301, 1000, "15", "30s", True, False, None, float("nan"), float("inf")]
)
def test_residual_heat_active_window_invalid_rejected_without_mutation(policy, value):
    snapshot = copy.deepcopy(policy)
    with pytest.raises(rpp.PolicyValidationError):
        rpp.set_param(policy, "flammable_near_heat", "residual_heat_active_window_s", value)
    assert policy == snapshot
    assert policy["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 15
    assert policy["revision"] == 0


@pytest.mark.parametrize(
    "risk_type,param,value",
    [
        ("ppe_missing", "required_ppe", "gloves"),
        ("ppe_missing", "required_ppe", ["helmet"]),
        ("ppe_missing", "required_ppe", ["gloves", "gloves"]),
        ("ppe_missing", "required_ppe", [None]),
        ("ppe_missing", "exemptions", ["visitor", "unknown"]),
        ("ppe_missing", "exemptions", "visitor"),
        ("ppe_missing", "applies", "office_only"),
        ("ppe_missing", "case_006", "maybe"),
        ("ppe_missing", "configurable", False),
        ("reagent_management", "close_visible_label_defects", ["missing", "missing"]),
        ("reagent_management", "close_visible_label_defects", ["missing", "torn"]),
        ("reagent_management", "distant_or_cabinet_unclear_label_policy", "skip"),
        ("reagent_management", "clearly_visible_unlabeled_bottle_in_cabinet", 1),
        ("flammable_near_heat", "active_option", "C"),
        ("flammable_near_heat", "same_bench_max_distance_cm", 0),
        ("flammable_near_heat", "same_bench_max_distance_cm", -5),
        ("flammable_near_heat", "same_bench_max_distance_cm", 1000.01),
        ("flammable_near_heat", "same_bench_max_distance_cm", "50"),
        ("flammable_near_heat", "require_no_barrier", "yes"),
        ("food_or_drink", "qualifying_states", ["opened", "sealed"]),
        ("food_or_drink", "qualifying_states", "opened"),
        ("food_or_drink", "food_in_reagent_cabinet_risk_type", "not_a_risk"),
        ("food_or_drink", "empty_or_packaging_only_policy", "maybe"),
        ("spill_or_obstruction", "old_stain_policy", "auto"),
        ("packaging_damage", "puffy_bag_risk_type", "not_a_risk"),
        ("packaging_damage", "crease_counts", 0),
        ("container_bulging", "commons035_frame_policy", "skip"),
        ("container_bulging", "applies_to", "reagent_only"),
    ],
)
def test_invalid_param_values_rejected_without_mutation(policy, risk_type, param, value):
    snapshot = copy.deepcopy(policy)
    with pytest.raises(rpp.PolicyValidationError):
        rpp.set_param(policy, risk_type, param, value)
    assert policy == snapshot
    assert rpp.validate_policy(policy) is True


def test_unknown_param_unknown_risk_type_and_empty_override_rejected(policy):
    snapshot = copy.deepcopy(policy)
    with pytest.raises(rpp.PolicyValidationError) as excinfo:
        rpp.set_param(policy, "ppe_missing", "nonexistent_param", 1)
    assert "unknown parameter" in str(excinfo.value)
    with pytest.raises(rpp.PolicyValidationError):
        rpp.update_rule(policy, "ppe_missing", {"nonexistent_param": 1})
    with pytest.raises(rpp.PolicyValidationError):
        rpp.update_rule(policy, "ppe_missing")  # 至少一个覆盖

    for bad_type in ("unknown_type", "F_reagent_label_nonempty", "ppe", "", None, 123):
        with pytest.raises(rpp.UnknownRiskTypeError):
            rpp.get_rule(policy, bad_type)  # type: ignore[arg-type]
        with pytest.raises(rpp.UnknownRiskTypeError):
            rpp.set_param(policy, bad_type, "x", 1)  # type: ignore[arg-type]
        with pytest.raises(rpp.UnknownRiskTypeError):
            rpp.update_rule(policy, bad_type, x=1)  # type: ignore[arg-type]
    assert issubclass(rpp.UnknownRiskTypeError, rpp.PolicyValidationError)
    assert issubclass(rpp.PolicyValidationError, ValueError)
    assert policy == snapshot


# --------------------------------------------------------------------------- #
# deep copy / 不变式
# --------------------------------------------------------------------------- #


def test_get_rule_returns_deep_copy(policy):
    rule = rpp.get_rule(policy, "ppe_missing")
    assert rule == policy["rules"]["ppe_missing"]
    assert rule is not policy["rules"]["ppe_missing"]
    assert rule["params"] is not policy["rules"]["ppe_missing"]["params"]
    rule["params"]["required_ppe"].append("respirator")
    rule["params"]["case_006"] = "risk"
    rule["user_modified"] = True
    rule["summary"] = "mutated"
    assert policy["rules"]["ppe_missing"]["params"]["required_ppe"] == ["lab_coat", "goggles", "gloves"]
    assert policy["rules"]["ppe_missing"]["params"]["case_006"] == "normal"
    assert policy["rules"]["ppe_missing"]["user_modified"] is False
    assert policy["rules"]["ppe_missing"]["summary"] != "mutated"
    assert rpp.validate_policy(policy) is True
    again = rpp.get_rule(policy, "ppe_missing")
    assert again["params"]["required_ppe"] == ["lab_coat", "goggles", "gloves"]


def test_update_copies_inputs_and_returned_policy_and_never_mutates_original(policy):
    snapshot = copy.deepcopy(policy)
    input_list = ["gloves"]
    updated = rpp.set_param(policy, "ppe_missing", "required_ppe", input_list, now=FIXED_NOW)
    input_list.append("goggles")  # 调用方事后改自己的 list
    assert updated["rules"]["ppe_missing"]["params"]["required_ppe"] == ["gloves"]
    assert policy == snapshot

    # 改返回的新 policy 不应影响原 policy（也不应回溯影响调用方之外的对象）。
    updated["rules"]["ppe_missing"]["params"]["required_ppe"].append("respirator")
    updated["rules"]["ppe_missing"]["params"]["case_006"] = "risk"
    updated["rules"]["ppe_missing"]["user_modified"] = False
    assert policy == snapshot
    assert rpp.validate_policy(policy) is True

    # 一次失败的覆盖不得改原对象。
    with pytest.raises(rpp.PolicyValidationError):
        rpp.set_param(policy, "ppe_missing", "required_ppe", ["not_a_ppe"])
    assert policy == snapshot

    # 两次独立覆盖得到的结构也不同对象。
    a = rpp.set_param(policy, "ppe_missing", "case_006", "risk", now=FIXED_NOW)
    b = rpp.set_param(policy, "ppe_missing", "case_006", "human_review", now=FIXED_NOW)
    assert a["rules"]["ppe_missing"]["params"]["case_006"] == "risk"
    assert b["rules"]["ppe_missing"]["params"]["case_006"] == "human_review"
    assert policy == snapshot


def test_effective_rules_are_deep_copy_and_policy_is_json_serializable(policy):
    rules = rpp.to_effective_rules(policy)
    assert list(rules) == list(rpp.RISK_TYPES)
    for risk_type in rpp.RISK_TYPES:
        assert rules[risk_type] == policy["rules"][risk_type]["params"]
        assert rules[risk_type] is not policy["rules"][risk_type]["params"]
    rules["ppe_missing"]["required_ppe"].append("respirator")
    rules["flammable_near_heat"]["residual_heat_active_window_s"] = 99
    assert policy["rules"]["ppe_missing"]["params"]["required_ppe"] == ["lab_coat", "goggles", "gloves"]
    assert policy["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 15

    text = json.dumps(policy, ensure_ascii=False, allow_nan=False)
    roundtrip = json.loads(text)
    assert roundtrip == policy
    assert rpp.validate_policy(roundtrip) is True
    assert rpp.effective_policy_hash(roundtrip) == rpp.effective_policy_hash(policy)

    effective = rpp.effective_policy(policy)
    assert set(effective) == {"schema", "version", "all_user_tunable", "rules", "deprecated_rules"}
    assert "revision" not in effective and "updated_at" not in effective and "user_modified" not in effective
    assert json.loads(json.dumps(effective, ensure_ascii=False, allow_nan=False)) == effective


# --------------------------------------------------------------------------- #
# 确定性 hash
# --------------------------------------------------------------------------- #


def test_effective_policy_hash_is_deterministic_snapshot_and_changes_on_override(policy, baseline_hash):
    assert baseline_hash == BASELINE_EFFECTIVE_HASH
    assert re.fullmatch(r"[0-9a-f]{64}", baseline_hash)
    reloaded = rpp.load_policy()
    assert rpp.effective_policy_hash(reloaded) == baseline_hash
    roundtrip = json.loads(json.dumps(policy, ensure_ascii=False))
    assert rpp.effective_policy_hash(roundtrip) == baseline_hash

    # 对象键插入顺序不影响 hash（canonical sort_keys）。
    reordered = {key: policy[key] for key in reversed(list(policy))}
    reordered["rules"] = {
        risk_type: policy["rules"][risk_type] for risk_type in reversed(rpp.RISK_TYPES)
    }
    assert rpp.effective_policy_hash(reordered) == baseline_hash

    for risk_type, param, value in (
        ("flammable_near_heat", "residual_heat_active_window_s", 30),
        ("ppe_missing", "case_006", "risk"),
        ("ppe_missing", "required_ppe", ["gloves"]),
        ("container_bulging", "commons035_frame_policy", "risk"),
        ("spill_or_obstruction", "old_stain_policy", "risk"),
    ):
        changed = rpp.set_param(policy, risk_type, param, value, now=FIXED_NOW)
        assert rpp.effective_policy_hash(changed) != baseline_hash


# --------------------------------------------------------------------------- #
# validator 对损坏 profile 的拒绝（含未知 risk_type / 非法 range / R1 状态）
# --------------------------------------------------------------------------- #


def _corrupted_profiles(policy):
    """返回 [(label, mutate_fn)]；每个 case 对 deepcopy 后的合法 profile 做一处破坏。"""

    def add(cases, label, mutate):
        cases.append((label, mutate))

    cases = []
    add(cases, "schema", lambda p: p.__setitem__("schema", "risk-policy-profile-v2"))
    add(cases, "version", lambda p: p.__setitem__("version", "r745"))
    add(cases, "status", lambda p: p.__setitem__("status", "accepted"))
    add(cases, "confirmed-by", lambda p: p.__setitem__("confirmed_by", "assistant"))
    add(cases, "all-user-tunable-false", lambda p: p.__setitem__("all_user_tunable", False))
    add(cases, "wired-true", lambda p: p.__setitem__("wired_into_default_pipeline", True))
    add(cases, "missing-raw-answer", lambda p: p.pop("raw_answer"))
    add(cases, "empty-raw-answer-ref", lambda p: p.__setitem__("raw_answer_ref", " "))
    add(cases, "extra-top-field", lambda p: p.__setitem__("unexpected", 1))
    add(cases, "empty-notes", lambda p: p.__setitem__("notes", []))
    add(cases, "rules-not-object", lambda p: p.__setitem__("rules", []))
    add(
        cases,
        "extra-risk-type",
        lambda p: p["rules"].__setitem__("unknown_risk", copy.deepcopy(p["rules"]["ppe_missing"])),
    )
    add(cases, "missing-risk-type", lambda p: p["rules"].pop("container_bulging"))
    add(cases, "rule-not-editable", lambda p: p["rules"]["ppe_missing"].__setitem__("user_editable", False))
    add(cases, "wrong-user-option", lambda p: p["rules"]["flammable_near_heat"].__setitem__("user_option", "A"))
    add(cases, "wrong-rule-risk-type", lambda p: p["rules"]["ppe_missing"].__setitem__("risk_type", "container_bulging"))
    add(cases, "missing-param", lambda p: p["rules"]["ppe_missing"]["params"].pop("case_006"))
    add(cases, "unknown-param", lambda p: p["rules"]["ppe_missing"]["params"].__setitem__("not_a_param", 1))
    add(
        cases,
        "window-above-max",
        lambda p: p["rules"]["flammable_near_heat"]["params"].__setitem__("residual_heat_active_window_s", 301),
    )
    add(
        cases,
        "window-below-min",
        lambda p: p["rules"]["flammable_near_heat"]["params"].__setitem__("residual_heat_active_window_s", -0.1),
    )
    add(
        cases,
        "window-nan",
        lambda p: p["rules"]["flammable_near_heat"]["params"].__setitem__("residual_heat_active_window_s", float("nan")),
    )
    add(
        cases,
        "unknown-source",
        lambda p: p["rules"]["flammable_near_heat"]["param_sources"].__setitem__("require_no_barrier", "guess"),
    )
    add(
        cases,
        "missing-assumption-note",
        lambda p: p["rules"]["flammable_near_heat"]["default_assumption_notes"].pop("require_no_barrier"),
    )
    add(
        cases,
        "note-for-confirmed-param",
        lambda p: p["rules"]["flammable_near_heat"]["default_assumption_notes"].__setitem__(
            "residual_heat_active_window_s", "x"
        ),
    )
    add(
        cases,
        "r1-status",
        lambda p: p["deprecated_rules"]["F_reagent_label_nonempty"].__setitem__("status", "active"),
    )
    add(
        cases,
        "r1-reason-empty",
        lambda p: p["deprecated_rules"]["F_reagent_label_nonempty"].__setitem__("reason", ""),
    )
    add(
        cases,
        "r1-extra-deprecated-gate",
        lambda p: p["deprecated_rules"].__setitem__(
            "F_other", copy.deepcopy(p["deprecated_rules"]["F_reagent_label_nonempty"])
        ),
    )
    add(cases, "top-revision-mismatch", lambda p: p.__setitem__("revision", 2))
    add(cases, "top-modified-mismatch", lambda p: p.__setitem__("user_modified", True))
    add(cases, "rule-revision-inconsistent", lambda p: p["rules"]["ppe_missing"].__setitem__("revision", 1))
    return cases


def test_validate_policy_rejects_corrupted_profiles_with_field_path(policy):
    cases = _corrupted_profiles(policy)
    assert len(cases) >= 20
    for label, mutate in cases:
        bad = copy.deepcopy(policy)
        mutate(bad)
        with pytest.raises(rpp.PolicyValidationError) as excinfo:
            rpp.validate_policy(bad)
        assert str(excinfo.value).strip(), f"empty error message for {label}"
        # 错误消息带字段路径（policy... / policy.rules...）。
        assert "policy" in str(excinfo.value), label
    # 原始合法 profile 未受影响。
    assert rpp.validate_policy(policy) is True
    assert policy["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 15


def test_load_policy_rejects_malformed_nonfinite_unknown_and_non_object(tmp_path, policy):
    malformed = tmp_path / "malformed.json"
    malformed.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(rpp.PolicyValidationError):
        rpp.load_policy(malformed)

    extra = copy.deepcopy(policy)
    extra["rules"]["not_a_risk_type"] = copy.deepcopy(extra["rules"]["ppe_missing"])
    unknown_path = tmp_path / "unknown_type.json"
    unknown_path.write_text(json.dumps(extra, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(rpp.PolicyValidationError) as excinfo:
        rpp.load_policy(unknown_path)
    assert "unknown risk type" in str(excinfo.value)

    nonfinite = copy.deepcopy(policy)
    nonfinite["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] = float("nan")
    nan_path = tmp_path / "nan.json"
    nan_path.write_text(json.dumps(nonfinite, ensure_ascii=False, allow_nan=True), encoding="utf-8")
    with pytest.raises(rpp.PolicyValidationError) as excinfo:
        rpp.load_policy(nan_path)
    assert "non-finite" in str(excinfo.value)

    not_object = tmp_path / "list.json"
    not_object.write_text("[]", encoding="utf-8")
    with pytest.raises(rpp.PolicyValidationError):
        rpp.load_policy(not_object)

    with pytest.raises(FileNotFoundError):
        rpp.load_policy(tmp_path / "missing.json")


# --------------------------------------------------------------------------- #
# CLI（可选）：--show / --hash / --set / --out / 错误退出码
# --------------------------------------------------------------------------- #


def test_cli_show_hash_set_out(tmp_path, capsys, policy, baseline_hash):
    assert rpp.main(["--show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown == policy

    assert rpp.main(["--hash"]) == 0
    assert capsys.readouterr().out.strip() == baseline_hash

    out = tmp_path / "profile_override.json"
    rc = rpp.main(
        [
            "--set",
            "flammable_near_heat.residual_heat_active_window_s=30",
            "--set",
            'ppe_missing.required_ppe=["gloves"]',
            "--set",
            "ppe_missing.case_006=risk",
            "--out",
            str(out),
        ]
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert "wrote" in captured.out
    saved = rpp.load_policy(out)
    assert saved["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 30
    assert saved["rules"]["ppe_missing"]["params"]["required_ppe"] == ["gloves"]
    assert saved["rules"]["ppe_missing"]["params"]["case_006"] == "risk"
    assert saved["revision"] == 3 and saved["user_modified"] is True
    assert saved["updated_by"] == "user-wechat"
    assert rpp.validate_policy(saved) is True
    assert policy["revision"] == 0  # 默认 profile 对象未被改

    assert rpp.main(["--policy", str(out), "--hash"]) == 0
    assert capsys.readouterr().out.strip() == rpp.effective_policy_hash(saved)
    assert rpp.effective_policy_hash(saved) != baseline_hash


def test_cli_invalid_override_reports_error_and_writes_nothing(tmp_path, capsys, policy):
    out = tmp_path / "bad.json"
    rc = rpp.main(
        [
            "--set",
            "flammable_near_heat.residual_heat_active_window_s=999",
            "--out",
            str(out),
        ]
    )
    captured = capsys.readouterr()
    assert rc == 2
    assert "error" in captured.err.lower()
    assert captured.out == ""
    assert not out.exists()
    assert policy["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 15

    rc2 = rpp.main(["--set", "not-a-valid-spec"])
    captured2 = capsys.readouterr()
    assert rc2 == 2
    assert "error" in captured2.err.lower()


def test_module_cli_invocation_returns_hash(baseline_hash):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    completed = subprocess.run(
        [sys.executable, "-m", "src.risk_policy_profile", "--hash"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == baseline_hash
