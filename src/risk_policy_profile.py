"""用户可调风险口径 profile（r746）：加载、校验、覆盖与确定性 hash。

定位：本模块把手动 2026-12-19 微信确认的 7 条风险口径做成可配置、可校验、
可覆盖的 policy profile（策略输入）。默认确定性规则消费
``DEFAULT_PIPELINE_WIRED_PARAMS`` 列出的 8 个参数（flammable 的距离阈值与
require_active_heat_source / require_same_bench / require_no_barrier；spill 两类计数门；
容器明显鼓胀/严重变形；由 risk_rules.evaluate_risk 从默认 profile 文件加载并校验）。
其余 33 个参数仍只由 shadow 的 risk_policy_gate / heat_activity_state 等消费；
可见 :func:`default_pipeline_wiring` 的只读契约。`wired_into_default_pipeline` 保持
False 表示本 profile **尚未全部接入**默认 pipeline；不做自动确认、不是验收/安全指标。

配置来源：``reports/fusion/risk_definition_user_confirmed_r746.json``（权威答复）。
所有 7 类规则的口径/阈值/例外均 ``user_editable``；每项参数在 ``param_sources``
中标注 ``user_confirmed_2026-12-19`` 或 ``default_assumption``（用户未逐项拍板、
按提案保守保留的默认值，可覆盖）。

主要 API（全部返回新对象/深拷贝，不修改入参）::

    policy = load_policy()                       # 校验并返回默认 profile
    rule = get_rule(policy, "ppe_missing")       # 深拷贝单条规则
    policy2 = set_param(policy, "flammable_near_heat",
                        "residual_heat_active_window_s", 30)
    policy2 = update_rule(policy, "ppe_missing", required_ppe=["gloves"])
    validate_policy(policy2)                     # 非法时抛 PolicyValidationError
    effective_policy_hash(policy2)               # 确定性 sha256（有效口径，不含审计元数据）
    to_effective_rules(policy2)                  # {risk_type: params}

CLI（可选）::

    python -m src.risk_policy_profile --show
    python -m src.risk_policy_profile --hash
    python -m src.risk_policy_profile --set flammable_near_heat.residual_heat_active_window_s=30 --out my_profile.json
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import shutil
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

SCHEMA = "risk-policy-profile-v1"
VERSION = "r746"
STATUS = "user_confirmed_policy_not_acceptance"
CONFIRMED_BY = "user-wechat"
SOURCE_USER_CONFIRMED = "user_confirmed_2026-12-19"
SOURCE_DEFAULT_ASSUMPTION = "default_assumption"
SOURCES = (SOURCE_USER_CONFIRMED, SOURCE_DEFAULT_ASSUMPTION)
USER_MODIFIED_BY = "user-wechat"

DEPRECATED_R1 = "F_reagent_label_nonempty"
R1_DEPRECATED_STATUS = "deprecated_contradicts_user_2A"

DEFAULT_POLICY_PATH = Path(__file__).resolve().parent.parent / "config" / "risk_policy_r746.json"
# 兼容别名：默认 profile 路径。
PROFILE_PATH = DEFAULT_POLICY_PATH

#: 默认确定性规则 ``risk_rules.evaluate_risk`` 真正读取的参数（写死在这里做可审计契约）。
#: 其余参数仍只由 shadow risk_policy_gate / heat_activity_state 等消费；不是“全部可调会生效”。
DEFAULT_PIPELINE_WIRED_PARAMS: Dict[str, tuple[str, ...]] = {
    "flammable_near_heat": (
        "same_bench_max_distance_cm",
        "require_active_heat_source",
        "require_same_bench",
        "require_no_barrier",
    ),
    "spill_or_obstruction": (
        "visible_liquid_or_leak_counts",
        "blocks_aisle_or_exit_counts",
    ),
    "container_bulging": (
        "obvious_bulge_counts",
        "severe_deformation_counts",
    ),
}

#: 这些组里的其余参数为什么仍是 shadow-only（供只读展示/API 契约用）。
DEFAULT_PIPELINE_SHADOW_ONLY_REASONS: Dict[str, str] = {
    "ppe_missing": "evaluate_risk 没有任务/角色适用性、豁免、006 场景的结构化事实，required_ppe 也未接。",
    "reagent_management": "缺远处/柜内标签政策、非普通/教学条件、damaged 等标签缺陷类型的事实，默认 risk_rules 未消费这些参数。",
    "flammable_near_heat": "余热时间窗需要时序事实；未知液体计数、需可识别易燃物、仅热源计数属于定义性开关，需另定事实语义，未接。",
    "food_or_drink": "qualifying_states 与既有 sealed 食品低风险分支冲突；柜内归属与空包装政策无对应结构化事实。",
    "spill_or_obstruction": "陈旧干渍/生物安全柜残留缺事实；反光纹理与接液盘例外会与 RULES-05 矛盾分支交互，未接。",
    "packaging_damage": "压皱/陈旧/仅标签损坏/仅外盒破损/胀袋改派缺少独立结构化事实；rupture/barrier 两个条件耦合，未接。",
    "container_bulging": "applies_to 需可靠容器/密封包装分类；轻微凹陷、自然褶皱、遮挡/commons035 整帧人审无结构化事实。",
}

# 规范顺序 = 用户 1..7 的答复顺序（与 src/risk_rules.py 的 RISK_TYPES 同一集合）。
RISK_TYPES = (
    "ppe_missing",
    "reagent_management",
    "flammable_near_heat",
    "food_or_drink",
    "spill_or_obstruction",
    "packaging_damage",
    "container_bulging",
)

EXPECTED_USER_OPTIONS = {
    "ppe_missing": "A",
    "reagent_management": "A",
    "flammable_near_heat": "B",
    "food_or_drink": "B",
    "spill_or_obstruction": "A",
    "packaging_damage": "A",
    "container_bulging": "A",
}

# 判定口径：risk=算风险（候选）；normal=不算风险；human_review=不自动判、转人审。
DECISION_POLICIES = ("risk", "normal", "human_review")

PPE_ITEMS = ("lab_coat", "goggles", "gloves", "face_shield", "respirator")
PPE_APPLIES = ("hands_on_at_bench", "chemical_or_hazardous_only", "any_lab_activity")
PPE_EXEMPTIONS = ("visitor", "office", "demo", "short_visit", "data_only")
LABEL_DEFECTS = ("missing", "damaged", "illegible")
FOOD_STATES = ("opened", "consumed", "exposed", "sealed_unopened", "unopened")
BULGING_SCOPES = (
    "any_container_or_sealed_package",
    "reagent_or_chemical_containers_only",
    "sealed_packages_only",
)

TOP_LEVEL_KEYS = frozenset(
    {
        "schema",
        "version",
        "status",
        "created_at",
        "confirmed_at",
        "updated_at",
        "updated_by",
        "confirmed_by",
        "source_report",
        "source_report_md",
        "raw_answer_ref",
        "raw_answer",
        "all_user_tunable",
        "wired_into_default_pipeline",
        "revision",
        "user_modified",
        "notes",
        "rules",
        "deprecated_rules",
    }
)

RULE_KEYS = frozenset(
    {
        "risk_type",
        "user_option",
        "source",
        "user_editable",
        "user_reply",
        "summary",
        "params",
        "param_sources",
        "default_assumption_notes",
        "user_modified",
        "revision",
    }
)

DEPRECATED_ENTRY_KEYS = frozenset({"status", "reason", "superseded_by", "source"})


class PolicyValidationError(ValueError):
    """profile 不符合 schema/取值约束时抛出（消息带出错字段路径）。"""


class UnknownRiskTypeError(PolicyValidationError):
    """查询/覆盖了 7 类之外的 risk_type 时抛出。"""


# --------------------------------------------------------------------------- #
# 基础校验器
# --------------------------------------------------------------------------- #


def _err(path: str, message: str) -> None:
    raise PolicyValidationError(f"{path}: {message}")


def _require_keys(mapping: Mapping[Any, Any], expected: frozenset[str] | set[str], path: str) -> None:
    actual = set(mapping.keys())
    missing = sorted(expected - actual)
    extra = sorted(actual - expected, key=str)
    if missing:
        _err(path, f"missing required field(s): {', '.join(missing)}")
    if extra:
        _err(path, f"unknown field(s): {', '.join(str(item) for item in extra)}")


def _check_bool(value: Any, path: str, *, expected: bool | None = None) -> bool:
    if not isinstance(value, bool):
        _err(path, f"must be a boolean, got {type(value).__name__}")
    if expected is not None and value is not expected:
        _err(path, f"must be {str(expected).lower()}")
    return value


def _check_int(value: Any, path: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _err(path, f"must be an integer, got {type(value).__name__}")
    if value < minimum:
        _err(path, f"must be >= {minimum}, got {value}")
    return value


def _check_str(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        _err(path, "must be a non-empty string")
    return value


def _check_enum(value: Any, path: str, choices: Sequence[str]) -> str:
    if not isinstance(value, str) or value not in choices:
        _err(path, f"must be one of [{', '.join(choices)}], got {value!r}")
    return value


def _check_token_list(value: Any, path: str, allowed: Sequence[str]) -> list[str]:
    """允许空列表（= 用户显式关闭该条件/豁免），元素须无重复且在已知 token 内。"""
    if not isinstance(value, list):
        _err(path, f"must be a list of strings, got {type(value).__name__}")
    seen: set[str] = set()
    for index, item in enumerate(value):
        if not isinstance(item, str) or item not in allowed:
            _err(f"{path}[{index}]", f"must be one of [{', '.join(allowed)}], got {item!r}")
        if item in seen:
            _err(f"{path}[{index}]", f"duplicate token {item!r}")
        seen.add(item)
    return value


def _check_number(
    value: Any,
    path: str,
    *,
    minimum: float,
    maximum: float,
    minimum_inclusive: bool = True,
    maximum_inclusive: bool = True,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        _err(path, f"must be a finite number, got {value!r}")
    if minimum_inclusive:
        if value < minimum:
            _err(path, f"must be >= {minimum}, got {value}")
    elif value <= minimum:
        _err(path, f"must be > {minimum}, got {value}")
    if maximum_inclusive:
        if value > maximum:
            _err(path, f"must be <= {maximum}, got {value}")
    elif value >= maximum:
        _err(path, f"must be < {maximum}, got {value}")
    return value


def _v_window(value: Any, path: str) -> float:
    # 用户可调：0 = 不启用余热窗口；上限 300s。
    return _check_number(value, path, minimum=0, maximum=300)


def _v_heat_distance(value: Any, path: str) -> float:
    return _check_number(value, path, minimum=0, maximum=1000, minimum_inclusive=False)


def _v_risk_type(value: Any, path: str) -> str:
    return _check_enum(value, path, RISK_TYPES)


def _enum(*choices: str) -> Callable[[Any, str], str]:
    return lambda value, path: _check_enum(value, path, choices)


def _bool(*, expected: bool | None = None) -> Callable[[Any, str], bool]:
    return lambda value, path: _check_bool(value, path, expected=expected)


def _tokens(allowed: Sequence[str]) -> Callable[[Any, str], list[str]]:
    return lambda value, path: _check_token_list(value, path, allowed)


# 每类 rule.params 的完整参数表 + 各自校验器。键集合必须与 JSON 完全一致。
PARAM_VALIDATORS: Dict[str, Dict[str, Callable[[Any, str], Any]]] = {
    "ppe_missing": {
        "required_ppe": _tokens(PPE_ITEMS),
        "applies": _enum(*PPE_APPLIES),
        "exemptions": _tokens(PPE_EXEMPTIONS),
        "case_006": _enum(*DECISION_POLICIES),
        "configurable": _bool(expected=True),
    },
    "reagent_management": {
        "close_visible_label_defects": _tokens(LABEL_DEFECTS),
        "distant_or_cabinet_unclear_label_policy": _enum(*DECISION_POLICIES),
        "clearly_visible_unlabeled_bottle_in_cabinet": _bool(),
        "require_nonordinary_or_non_teaching": _bool(),
    },
    "flammable_near_heat": {
        "active_option": _enum("A", "B"),
        "residual_heat_active_window_s": _v_window,
        "require_active_heat_source": _bool(),
        "require_distinct_identifiable_flammable": _bool(),
        "require_same_bench": _bool(),
        "same_bench_max_distance_cm": _v_heat_distance,
        "require_no_barrier": _bool(),
        "unknown_liquid_counts_as_flammable": _bool(),
        "heat_source_only_counts": _bool(),
    },
    "food_or_drink": {
        "qualifying_states": _tokens(FOOD_STATES),
        "food_in_reagent_cabinet_risk_type": _v_risk_type,
        "empty_or_packaging_only_policy": _enum(*DECISION_POLICIES),
    },
    "spill_or_obstruction": {
        "visible_liquid_or_leak_counts": _bool(),
        "blocks_aisle_or_exit_counts": _bool(),
        "old_stain_policy": _enum(*DECISION_POLICIES),
        "bio_cabinet_brown_residue_policy": _enum(*DECISION_POLICIES),
        "reflection_shadow_texture_counts": _bool(),
        "liquid_contained_in_tray_counts": _bool(),
    },
    "packaging_damage": {
        "rupture_required": _bool(),
        "barrier_breach_or_content_exposed_required": _bool(),
        "crease_counts": _bool(),
        "stale_counts": _bool(),
        "label_damage_only_counts": _bool(),
        "exterior_box_only_counts": _bool(),
        "puffy_bag_risk_type": _v_risk_type,
    },
    "container_bulging": {
        "applies_to": _enum(*BULGING_SCOPES),
        "obvious_bulge_counts": _bool(),
        "severe_deformation_counts": _bool(),
        "slight_dent_counts": _bool(),
        "natural_wrinkle_counts": _bool(),
        "commons035_frame_policy": _enum(*DECISION_POLICIES),
        "unclear_or_occluded_policy": _enum(*DECISION_POLICIES),
    },
}


# --------------------------------------------------------------------------- #
# 校验
# --------------------------------------------------------------------------- #


def _validate_rule(risk_type: str, rule: Any, path: str) -> None:
    if not isinstance(rule, Mapping):
        _err(path, f"must be an object, got {type(rule).__name__}")
    _require_keys(rule, RULE_KEYS, path)

    if rule["risk_type"] != risk_type:
        _err(f"{path}.risk_type", f"must equal its key {risk_type!r}, got {rule['risk_type']!r}")
    if rule["user_option"] != EXPECTED_USER_OPTIONS[risk_type]:
        _err(
            f"{path}.user_option",
            f"must be the confirmed user option {EXPECTED_USER_OPTIONS[risk_type]!r} for {risk_type}",
        )
    if rule["source"] != SOURCE_USER_CONFIRMED:
        _err(f"{path}.source", f"must be {SOURCE_USER_CONFIRMED!r}")
    if rule["user_editable"] is not True:
        _err(f"{path}.user_editable", "must be true: all 7 risk rules are user-tunable")
    _check_str(rule["user_reply"], f"{path}.user_reply")
    _check_str(rule["summary"], f"{path}.summary")

    params = rule["params"]
    if not isinstance(params, Mapping):
        _err(f"{path}.params", f"must be an object, got {type(params).__name__}")
    validators = PARAM_VALIDATORS[risk_type]
    _require_keys(params, set(validators.keys()), f"{path}.params")
    for key, validator in validators.items():
        validator(params[key], f"{path}.params.{key}")

    param_sources = rule["param_sources"]
    if not isinstance(param_sources, Mapping):
        _err(f"{path}.param_sources", f"must be an object, got {type(param_sources).__name__}")
    _require_keys(param_sources, set(validators.keys()), f"{path}.param_sources")
    for key in validators:
        source = param_sources[key]
        if not isinstance(source, str) or source not in SOURCES:
            _err(
                f"{path}.param_sources.{key}",
                f"must be one of [{', '.join(SOURCES)}], got {source!r}",
            )

    notes = rule["default_assumption_notes"]
    if not isinstance(notes, Mapping):
        _err(f"{path}.default_assumption_notes", f"must be an object, got {type(notes).__name__}")
    expected_notes = {
        key for key in validators if param_sources[key] == SOURCE_DEFAULT_ASSUMPTION
    }
    _require_keys(notes, expected_notes, f"{path}.default_assumption_notes")
    for key in expected_notes:
        _check_str(notes[key], f"{path}.default_assumption_notes.{key}")

    revision = _check_int(rule["revision"], f"{path}.revision", minimum=0)
    modified = _check_bool(rule["user_modified"], f"{path}.user_modified")
    if (revision > 0) != modified:
        _err(f"{path}.user_modified", "must be true iff revision > 0")


def validate_policy(policy: Any) -> bool:
    """校验整份 profile；合法返回 True，非法抛 PolicyValidationError（带字段路径）。

    检查：schema/version/status/确认人/可调声明/必需元数据、恰好 7 类已知
    risk_type、每条 rule 的字段与 user_option、params 键集合与类型/枚举/范围、
    param_sources 与 default_assumption_notes 一致、revision/user_modified 一致、
    deprecated_rules 中 R1 的作废状态。未知 risk_type 或未知参数均报错。
    """
    if not isinstance(policy, Mapping):
        _err("policy", f"must be a JSON object, got {type(policy).__name__}")
    _require_keys(policy, TOP_LEVEL_KEYS, "policy")

    if policy["schema"] != SCHEMA:
        _err("policy.schema", f"must be {SCHEMA!r}, got {policy['schema']!r}")
    if policy["version"] != VERSION:
        _err("policy.version", f"must be {VERSION!r}, got {policy['version']!r}")
    if policy["status"] != STATUS:
        _err("policy.status", f"must be {STATUS!r}")
    if policy["confirmed_by"] != CONFIRMED_BY:
        _err("policy.confirmed_by", f"must be {CONFIRMED_BY!r}")
    if policy["all_user_tunable"] is not True:
        _err("policy.all_user_tunable", "must be true")
    if policy["wired_into_default_pipeline"] is not False:
        _err(
            "policy.wired_into_default_pipeline",
            "must be false for r746: only DEFAULT_PIPELINE_WIRED_PARAMS are consumed by "
            "default risk_rules; this profile is not fully wired into the default pipeline",
        )

    for key in (
        "created_at",
        "confirmed_at",
        "updated_at",
        "updated_by",
        "source_report",
        "source_report_md",
        "raw_answer_ref",
        "raw_answer",
    ):
        _check_str(policy[key], f"policy.{key}")

    notes = policy["notes"]
    if not isinstance(notes, list) or not notes:
        _err("policy.notes", "must be a non-empty list of strings")
    for index, note in enumerate(notes):
        _check_str(note, f"policy.notes[{index}]")

    rules = policy["rules"]
    if not isinstance(rules, Mapping):
        _err("policy.rules", f"must be an object keyed by risk_type, got {type(rules).__name__}")
    unknown = sorted(str(key) for key in rules if key not in RISK_TYPES)
    if unknown:
        _err(
            "policy.rules",
            f"unknown risk type(s): {', '.join(unknown)}; allowed: {', '.join(RISK_TYPES)}",
        )
    missing = [risk_type for risk_type in RISK_TYPES if risk_type not in rules]
    if missing:
        _err("policy.rules", f"missing risk type(s): {', '.join(missing)}")
    for risk_type in RISK_TYPES:
        _validate_rule(risk_type, rules[risk_type], f"policy.rules.{risk_type}")

    deprecated = policy["deprecated_rules"]
    if not isinstance(deprecated, Mapping):
        _err(
            "policy.deprecated_rules",
            f"must be an object, got {type(deprecated).__name__}",
        )
    if set(deprecated.keys()) != {DEPRECATED_R1}:
        _err(
            "policy.deprecated_rules",
            f"must contain exactly {{{DEPRECATED_R1!r}}}, got {sorted(str(k) for k in deprecated)}",
        )
    entry = deprecated[DEPRECATED_R1]
    entry_path = f"policy.deprecated_rules.{DEPRECATED_R1}"
    if not isinstance(entry, Mapping):
        _err(entry_path, f"must be an object, got {type(entry).__name__}")
    _require_keys(entry, DEPRECATED_ENTRY_KEYS, entry_path)
    if entry["status"] != R1_DEPRECATED_STATUS:
        _err(f"{entry_path}.status", f"must be {R1_DEPRECATED_STATUS!r}")
    if entry["source"] != SOURCE_USER_CONFIRMED:
        _err(f"{entry_path}.source", f"must be {SOURCE_USER_CONFIRMED!r}")
    _check_str(entry["reason"], f"{entry_path}.reason")
    _check_str(entry["superseded_by"], f"{entry_path}.superseded_by")

    revision = _check_int(policy["revision"], "policy.revision", minimum=0)
    modified = _check_bool(policy["user_modified"], "policy.user_modified")
    rule_revision_sum = sum(rules[risk_type]["revision"] for risk_type in RISK_TYPES)
    any_rule_modified = any(bool(rules[risk_type]["user_modified"]) for risk_type in RISK_TYPES)
    if revision != rule_revision_sum:
        _err(
            "policy.revision",
            f"must equal the sum of per-rule revisions ({rule_revision_sum}), got {revision}",
        )
    if modified != any_rule_modified:
        _err(
            "policy.user_modified",
            f"must equal whether any rule has user_modified=true ({str(any_rule_modified).lower()})",
        )

    return True


# --------------------------------------------------------------------------- #
# 加载 / 查询 / 有效口径
# --------------------------------------------------------------------------- #


def _reject_non_finite_json_constant(token: str) -> None:
    raise PolicyValidationError(f"non-finite JSON number is not allowed in policy: {token}")


def load_policy(path: str | os.PathLike[str] | None = None) -> Dict[str, Any]:
    """读取并校验 profile；``path`` 为空时读仓库默认 config。返回普通 dict。"""
    target = DEFAULT_POLICY_PATH if path is None else Path(path)
    text = target.read_text(encoding="utf-8")
    try:
        policy = json.loads(text, parse_constant=_reject_non_finite_json_constant)
    except json.JSONDecodeError as exc:
        raise PolicyValidationError(f"{target}: invalid JSON ({exc})") from exc
    if not isinstance(policy, Mapping):
        _err(str(target), f"top-level JSON value must be an object, got {type(policy).__name__}")
    validate_policy(policy)
    return policy  # type: ignore[return-value]


def _require_known_risk_type(risk_type: Any) -> str:
    if not isinstance(risk_type, str) or risk_type not in RISK_TYPES:
        raise UnknownRiskTypeError(
            f"risk_type: unknown risk type {risk_type!r}; allowed: {', '.join(RISK_TYPES)}"
        )
    return risk_type


def get_rule(policy: Mapping[str, Any], risk_type: str) -> Dict[str, Any]:
    """返回单条 rule 的深拷贝（含 params / 来源 / audit 元数据）；未知类型报错。"""
    validate_policy(policy)
    _require_known_risk_type(risk_type)
    return copy.deepcopy(dict(policy["rules"][risk_type]))


def to_effective_rules(policy: Mapping[str, Any]) -> Dict[str, Dict[str, Any]]:
    """返回 ``{risk_type: params 深拷贝}``（仅有效口径，不含 audit 元数据）。"""
    validate_policy(policy)
    return {
        risk_type: copy.deepcopy(dict(policy["rules"][risk_type]["params"]))
        for risk_type in RISK_TYPES
    }


def default_pipeline_wiring(policy: Mapping[str, Any] | None = None) -> Dict[str, Any]:
    """只读契约：哪些参数被默认 ``risk_rules.evaluate_risk`` 真正消费。

    返回 ``wired_params`` / ``shadow_only_params`` / 两个计数 / ``fully_wired`` 与
    每组 shadow-only 原因。``wired_params`` 是代码中的事实（见 risk_rules），
    不是“用户可编辑”的同义词；当前 profile 并未全部接入默认 pipeline。
    """
    if policy is None:
        policy = load_policy()
    else:
        validate_policy(policy)
    all_params = {
        risk_type: list(policy["rules"][risk_type]["params"].keys())
        for risk_type in RISK_TYPES
    }
    wired = {risk_type: list(keys) for risk_type, keys in DEFAULT_PIPELINE_WIRED_PARAMS.items()}
    for risk_type, keys in wired.items():
        missing = [key for key in keys if key not in all_params.get(risk_type, [])]
        if missing:
            raise PolicyValidationError(
                f"policy: wired params missing for {risk_type}: {', '.join(missing)}"
            )
    shadow = {
        risk_type: [key for key in keys if key not in wired.get(risk_type, [])]
        for risk_type, keys in all_params.items()
    }
    wired_count = sum(len(keys) for keys in wired.values())
    total = sum(len(keys) for keys in all_params.values())
    return {
        "wired_params": wired,
        "shadow_only_params": shadow,
        "wired_count": wired_count,
        "shadow_only_count": total - wired_count,
        "total_param_count": total,
        "fully_wired": wired_count == total,
        "shadow_only_reasons": dict(DEFAULT_PIPELINE_SHADOW_ONLY_REASONS),
        "source": "risk_rules.evaluate_risk (default deterministic pipeline)",
    }


def effective_policy(policy: Mapping[str, Any]) -> Dict[str, Any]:
    """“有效口径”投影：只含 schema/version/all_user_tunable、七类 params、R1 作废状态。

    刻意不含时间戳、updated_by、revision、user_modified、摘要/来源说明，
    因此相同有效规则得到相同 hash；显式覆盖任一有效参数则 hash 改变。
    """
    validate_policy(policy)
    deprecated = policy["deprecated_rules"]
    return {
        "schema": policy["schema"],
        "version": policy["version"],
        "all_user_tunable": policy["all_user_tunable"],
        "rules": to_effective_rules(policy),
        "deprecated_rules": {
            name: {
                "status": deprecated[name]["status"],
                "superseded_by": deprecated[name]["superseded_by"],
            }
            for name in sorted(deprecated.keys())
        },
    }


def effective_policy_hash(policy: Mapping[str, Any]) -> str:
    """确定性 sha256（64 位小写 hex）：canonical JSON(sort_keys, 无多余空白, UTF-8)。"""
    canonical = json.dumps(
        effective_policy(policy),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def save_policy(policy: Mapping[str, Any], path: str | os.PathLike[str]) -> Path:
    """校验后原子写入 UTF-8 JSON（2 空格缩进 + 末尾换行）；返回写入路径。

    先写同目录临时文件 + fsync，再 ``os.replace``；替换失败时旧文件保持不变。
    覆盖已有文件前先生成 ``<name>.bak`` 备份（可手工恢复），避免误覆盖丢 profile。
    """
    validate_policy(policy)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(policy, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    tmp_path: Path | None = None
    try:
        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent),
        )
        tmp_path = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if target.exists():
            shutil.copy2(target, target.with_name(target.name + ".bak"))
        os.replace(tmp_path, target)
        tmp_path = None
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    return target


# --------------------------------------------------------------------------- #
# 覆盖（不可变式：返回新 policy，入参永不被修改）
# --------------------------------------------------------------------------- #


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def update_rule(
    policy: Mapping[str, Any],
    risk_type: str,
    overrides: Mapping[str, Any] | None = None,
    *,
    updated_by: str = USER_MODIFIED_BY,
    now: str | None = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """覆盖一条 rule 的一个或多个 param，返回**新**且已校验的 policy。

    - 接受 ``update_rule(p, rt, {"param": value})``、``update_rule(p, rt, param=value)``
      或二者合并（kwargs 优先）；至少提供一个覆盖。
    - 只允许覆盖已有 param 名；未知参数 / 非法值 → PolicyValidationError，入参不变。
    - 成功时：该 rule ``user_modified=true``、``revision += 1``；top-level
      ``user_modified=true``、``revision += 1``；``updated_at`` 更新（或显式传 ``now``），
      ``updated_by`` 记录覆盖者；有效参数变化时 ``effective_policy_hash`` 随之变化。
    - 重复覆盖保持 ``user_modified=true`` 并把 revision 继续累加。
    """
    validate_policy(policy)
    _require_known_risk_type(risk_type)

    payload: Dict[str, Any] = {}
    if overrides is not None:
        if not isinstance(overrides, Mapping):
            _err("overrides", f"must be a mapping of {{param: value}}, got {type(overrides).__name__}")
        payload.update(overrides)
    payload.update(kwargs)
    if not payload:
        raise PolicyValidationError("overrides: at least one parameter override is required")

    allowed_params = PARAM_VALIDATORS[risk_type]
    unknown_params = sorted(str(key) for key in payload if key not in allowed_params)
    if unknown_params:
        raise PolicyValidationError(
            f"policy.rules.{risk_type}.params: unknown parameter(s): "
            f"{', '.join(unknown_params)}; allowed: {', '.join(allowed_params)}"
        )

    new_policy = copy.deepcopy(dict(policy))
    rule = new_policy["rules"][risk_type]
    for key, value in payload.items():
        rule["params"][key] = copy.deepcopy(value)
    rule["user_modified"] = True
    rule["revision"] = int(rule["revision"]) + 1

    new_policy["revision"] = int(new_policy["revision"]) + 1
    new_policy["user_modified"] = True
    new_policy["updated_by"] = updated_by
    new_policy["updated_at"] = _utc_now() if now is None else now

    validate_policy(new_policy)
    return new_policy


def set_param(
    policy: Mapping[str, Any],
    risk_type: str,
    param: str,
    value: Any,
    *,
    updated_by: str = USER_MODIFIED_BY,
    now: str | None = None,
) -> Dict[str, Any]:
    """覆盖单个 param；等价于 ``update_rule(policy, risk_type, {param: value})``。"""
    if not isinstance(param, str):
        _err("param", f"must be a string, got {type(param).__name__}")
    return update_rule(
        policy, risk_type, {param: value}, updated_by=updated_by, now=now
    )


# --------------------------------------------------------------------------- #
# 可选 CLI
# --------------------------------------------------------------------------- #


def _parse_set_spec(spec: str) -> tuple[str, str, Any]:
    if "=" not in spec:
        raise PolicyValidationError(
            f"--set {spec!r}: expected RISK_TYPE.PARAM=VALUE (e.g. flammable_near_heat.residual_heat_active_window_s=30)"
        )
    lhs, raw = spec.split("=", 1)
    if "." not in lhs:
        raise PolicyValidationError(
            f"--set {spec!r}: expected RISK_TYPE.PARAM=VALUE (missing '.' between risk type and param)"
        )
    risk_type, param = lhs.split(".", 1)
    risk_type = risk_type.strip()
    param = param.strip()
    raw = raw.strip()
    if not risk_type or not param:
        raise PolicyValidationError(f"--set {spec!r}: risk type and param must be non-empty")
    if not raw:
        raise PolicyValidationError(f"--set {spec!r}: value must be non-empty")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        value = raw  # 允许裸字符串，如 case_006=risk / old_stain_policy=human_review
    return risk_type, param, value


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.risk_policy_profile",
        description=(
            "用户可调风险口径 profile（r746）：--show 查看、--hash 有效口径 hash、"
            "--set 覆盖参数（可重复）、--out 另存为新 profile。默认仅读取 config/risk_policy_r746.json，"
            "不写回、不改默认 pipeline。"
        ),
    )
    parser.add_argument(
        "--policy",
        type=Path,
        default=DEFAULT_POLICY_PATH,
        help="profile JSON 路径（默认 config/risk_policy_r746.json）",
    )
    parser.add_argument("--show", action="store_true", help="输出（覆盖后的）完整 policy JSON")
    parser.add_argument(
        "--hash", action="store_true", help="输出（覆盖后的）effective_policy_hash（64 位 sha256）"
    )
    parser.add_argument(
        "--set",
        dest="set_specs",
        action="append",
        default=[],
        metavar="RISK_TYPE.PARAM=VALUE",
        help="覆盖一个参数；可重复；VALUE 按 JSON 解析，解析失败按裸字符串（如 30、true、[\"gloves\"]、risk）",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="把（覆盖后的）profile 另存为指定路径（UTF-8 JSON，2 空格缩进）；不指定则只输出到 stdout",
    )
    parser.add_argument(
        "--updated-by", default=USER_MODIFIED_BY, help="覆盖时写入 updated_by（默认 user-wechat）"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        policy = load_policy(args.policy)
        for spec in args.set_specs:
            risk_type, param, value = _parse_set_spec(spec)
            policy = set_param(policy, risk_type, param, value, updated_by=args.updated_by)
        written: Path | None = None
        if args.out is not None:
            written = save_policy(policy, args.out)
    except (PolicyValidationError, OSError) as exc:
        print(f"risk_policy_profile: error: {exc}", file=sys.stderr)
        return 2

    if args.hash:
        print(effective_policy_hash(policy))
    if args.show or (not args.hash and written is None):
        print(json.dumps(policy, ensure_ascii=False, indent=2))
    if written is not None and not args.show and not args.hash:
        print(f"wrote {written}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
