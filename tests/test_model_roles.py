"""model_roles 单元测试：默认 off、fail-closed 校验、独立性、调用预算与降级审计。

只测纯函数 / 内存账本：不调 API、不读环境变量 Key、不写仓库文件。
测试覆盖：
- 默认 strategy（无 agents.roles）→ 三个模型角色全部 disabled；
- load / validate 不修改输入，注册表不回显明文凭据；
- 缺角色 / 未知角色 / 非模型角色 / 重复 role / 未知字段 / 明文 secret 字段 → fail-closed；
- 启用角色必须齐全且合法才 enabled / valid；
- provider、endpoint_host、model_family、credential_ref、independence_group 五项独立性；
- CallBudget：per-sample / total / token / timeout / circuit breaker / deterministic fallback / 审计统计。
"""

from __future__ import annotations

import copy
import json
import sys
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import model_roles as mr  # noqa: E402

_OMIT = object()
SECRET_SENTINEL = "SENTINEL-PLAINTEXT-SECRET-5d4c3b2a"


# ---------------------------------------------------------------------------
# 构造辅助
# ---------------------------------------------------------------------------


def role_entry(role=mr.PERCEPTION_PRIMARY, **overrides):
    """一条字段齐全的主模型角色配置；overrides 值为 _OMIT 表示删除该字段。"""
    entry = {
        "role": role,
        "enabled": True,
        "provider": "vendor-primary",
        "base_url": "https://api.primary.example.com/v1",
        "model": "vision-pro",
        "model_family": "family-alpha",
        "credential_ref": "cred:vendor-primary/primary-key",
        "timeout_s": 20,
        "max_calls": 2,
        "max_tokens": 4000,
        "budget": {"max_calls": 6, "max_tokens": 30000},
        "independence_group": "group-primary",
    }
    entry.update(overrides)
    return {key: value for key, value in entry.items() if value is not _OMIT}


def reviewer_entry(role=mr.REVIEW_SECONDARY):
    """与主模型五项独立性因子都不同的第二意见角色配置。"""
    if role == mr.REVIEW_SECONDARY:
        return role_entry(
            role,
            provider="vendor-review-b",
            base_url="https://api.review-b.example.net/v1",
            model="review-b-pro",
            model_family="family-beta",
            credential_ref="cred:vendor-review-b/key",
            independence_group="group-review-b",
        )
    if role == mr.REVIEW_FOCUSED:
        return role_entry(
            role,
            provider="vendor-review-c",
            base_url="https://api.review-c.example.org/v1",
            model="review-c-lite",
            model_family="family-gamma",
            credential_ref="cred:vendor-review-c/key",
            independence_group="group-review-c",
        )
    return role_entry(role)


def strategy_with(*entries, version="test-v1"):
    return {"version": version, "agents": {"roles": list(entries)}}


def mapping_payload(entries, *, omit_role=True):
    roles = {}
    for entry in entries:
        role_id = entry["role"]
        body = {key: value for key, value in entry.items() if key != "role"} if omit_role else dict(entry)
        roles[role_id] = body
    return {"version": "test-v1", "agents": {"roles": roles}}


def error_codes(errors):
    return [item["code"] for item in errors]


def report_json(report):
    return json.dumps(report, ensure_ascii=False, sort_keys=True, default=str)


# ---------------------------------------------------------------------------
# 导出接口与常量
# ---------------------------------------------------------------------------


def test_public_exports_exist_and_constants_are_consistent():
    for name in mr.__all__:
        assert hasattr(mr, name), name
    expected = {
        "CallBudget", "CallDecision", "CallOutcome", "RoleBudget", "RoleConfig", "RoleRegistry",
        "assess_independence", "fallback_target", "load_role_config", "validate_roles_config",
        "MODEL_ROLES", "NON_MODEL_ROLES", "REVIEW_ROLES", "SECOND_MODEL_ROLES", "ROLE_FIELDS",
        "INDEPENDENCE_FACTORS", "SCHEMA_VERSION", "REGISTRY_AUDIT_SCHEMA", "CALL_AUDIT_SCHEMA",
        "PERCEPTION_PRIMARY", "REVIEW_SECONDARY", "REVIEW_FOCUSED",
        "FALLBACK_DETERMINISTIC_REVIEW", "FALLBACK_HUMAN_REVIEW_NO_FACTS", "FALLBACK_HUMAN_REVIEW",
    }
    assert expected <= set(mr.__all__)

    assert mr.SCHEMA_VERSION == "model_roles_registry/v1"
    assert mr.REGISTRY_AUDIT_SCHEMA == "model_roles_audit/v1"
    assert mr.CALL_AUDIT_SCHEMA == "model_role_call_audit/v1"
    assert mr.MODEL_ROLES == (mr.PERCEPTION_PRIMARY, mr.REVIEW_SECONDARY, mr.REVIEW_FOCUSED)
    assert mr.MODEL_ROLES == ("perception.primary", "review.secondary", "review.focused")
    assert mr.REVIEW_ROLES == (mr.REVIEW_SECONDARY, mr.REVIEW_FOCUSED)
    assert mr.SECOND_MODEL_ROLES == mr.REVIEW_ROLES
    assert mr.NON_MODEL_ROLES == ("orchestrator",)
    assert "orchestrator" not in mr.MODEL_ROLES
    assert mr.INDEPENDENCE_FACTORS == (
        "provider", "endpoint_host", "model_family", "credential_ref", "independence_group",
    )
    assert len(mr.ROLE_FIELDS) == 12 and len(set(mr.ROLE_FIELDS)) == 12
    assert {"role", "enabled", "provider", "base_url", "model", "model_family", "credential_ref",
            "timeout_s", "max_calls", "max_tokens", "budget", "independence_group"} == set(mr.ROLE_FIELDS)
    assert mr.FALLBACK_DETERMINISTIC_REVIEW == "deterministic_review"
    assert mr.FALLBACK_HUMAN_REVIEW_NO_FACTS == "human_review_no_facts"
    assert mr.FALLBACK_HUMAN_REVIEW == "human_review"
    assert {"api_key", "secret", "token", "password"} <= set(mr.FORBIDDEN_SECRET_FIELDS)


def test_role_config_and_role_budget_data_helpers():
    budget = mr.RoleBudget(max_calls=4, max_tokens=500)
    assert budget.to_dict() == {"max_calls": 4, "max_tokens": 500}

    default = mr.RoleConfig(role=mr.PERCEPTION_PRIMARY)
    assert default.enabled is False and default.present is False
    assert default.missing is True and default.valid is False and default.configured_enabled is False
    data = default.to_dict()
    assert set(data) == {
        "role", "enabled", "provider", "base_url", "model", "model_family", "credential_ref",
        "timeout_s", "max_calls", "max_tokens", "budget", "independence_group",
        "endpoint_host", "present", "errors",
    }
    assert data["budget"] == {"max_calls": 0, "max_tokens": 0}
    assert data["errors"] == []
    json.dumps(data)


# ---------------------------------------------------------------------------
# 默认 off：当前 strategy 没有 agents.roles
# ---------------------------------------------------------------------------


def test_default_strategy_current_has_no_roles_and_all_roles_disabled(project_root):
    raw = (project_root / "configs" / "strategy_current.json").read_text(encoding="utf-8")
    strategy = json.loads(raw)
    assert "roles" not in strategy.get("agents", {}), "默认策略不应突然带上 agents.roles"

    snapshot = copy.deepcopy(strategy)
    registry = mr.load_role_config(strategy)
    assert isinstance(registry, mr.RoleRegistry)
    assert strategy == snapshot, "load_role_config 不得修改输入 strategy"

    assert registry.source_present is False
    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    assert registry.second_models_enabled() == []
    assert registry.missing_roles == list(mr.MODEL_ROLES)
    assert registry.errors == []
    assert registry.unknown_roles == [] and registry.non_model_roles == [] and registry.duplicate_roles == []
    assert list(registry) == list(mr.MODEL_ROLES)

    for role in mr.MODEL_ROLES:
        cfg = registry[role]
        assert cfg.present is False and cfg.missing is True
        assert cfg.enabled is False and cfg.valid is False
        assert cfg.configured_enabled is False
        assert cfg.errors == ()
        assert registry.is_enabled(role) is False

    report = registry.report()
    assert report["schema"] == mr.REGISTRY_AUDIT_SCHEMA
    assert report["valid"] is True
    assert report["fail_closed"] is True
    assert report["source_present"] is False
    assert report["strategy_version"] == strategy["version"]
    assert report["enabled_roles"] == []
    assert report["second_models_enabled"] == []
    assert report["missing_roles"] == list(mr.MODEL_ROLES)
    assert report["errors"] == []
    assert set(report["roles"]) == set(mr.MODEL_ROLES)
    for role in mr.MODEL_ROLES:
        assert report["roles"][role]["enabled"] is False
        assert report["roles"][role]["present"] is False
    assert registry.audit_fragment() == report
    assert mr.validate_roles_config(strategy) == report
    assert strategy == snapshot, "validate_roles_config 不得修改输入 strategy"
    json.dumps(report)

    # 默认 off 时，独立性报告也不能把任何角色当作独立证据
    indep = registry.independence_report()
    assert indep["primary_role"] == mr.PERCEPTION_PRIMARY
    assert indep["primary_configured"] is False and indep["primary_enabled"] is False
    assert indep["enabled_review_roles"] == []
    assert set(indep["reviews"]) == set(mr.REVIEW_ROLES)
    for role in mr.REVIEW_ROLES:
        item = indep["reviews"][role]
        assert item["configured"] is False and item["enabled"] is False
        assert item["independent"] is False
        assert item["independent_evidence_allowed"] is False
        assert item["shared_factors"] == []


@pytest.mark.parametrize(
    "config",
    [
        None,
        {"version": "v1"},
        {"version": "v1", "agents": {}},
        {"version": "v1", "agents": {"perception": {"enabled": True}, "review": {}}},
        {"version": "v1", "agents": {"roles": None}},
    ],
)
def test_absent_roles_section_means_all_disabled(config):
    registry = mr.load_role_config(config)
    assert registry.source_present is False
    assert registry.all_disabled is True
    assert registry.errors == []
    assert registry.enabled_roles() == []
    assert registry.second_models_enabled() == []
    assert registry.missing_roles == list(mr.MODEL_ROLES)
    report = mr.validate_roles_config(config)
    assert report["valid"] is True and report["fail_closed"] is True
    assert report["enabled_roles"] == [] and report["second_models_enabled"] == []
    assert report["source_present"] is False


@pytest.mark.parametrize(
    "strategy",
    [
        {"version": "v1", "agents": {"roles": []}},
        {"version": "v1", "agents": {"roles": {}}},
        {"roles": []},
        {"roles": {}},
    ],
)
def test_empty_roles_section_is_present_but_all_disabled(strategy):
    registry = mr.load_role_config(strategy)
    assert registry.source_present is True
    assert registry.all_disabled is True
    assert registry.errors == []
    assert registry.enabled_roles() == []
    assert registry.second_models_enabled() == []
    assert registry.missing_roles == list(mr.MODEL_ROLES)
    report = registry.report()
    assert report["valid"] is True and report["fail_closed"] is True
    assert report["source_present"] is True
    assert report["enabled_roles"] == []


# ---------------------------------------------------------------------------
# 合法配置：启用角色必须字段齐全且合法
# ---------------------------------------------------------------------------


def test_complete_enabled_role_is_valid_and_enabled():
    entry = role_entry()
    strategy = strategy_with(entry)
    snapshot = copy.deepcopy(strategy)

    registry = mr.load_role_config(strategy)
    assert strategy == snapshot
    assert registry.source_present is True
    assert registry.errors == []
    assert registry.enabled_roles() == [mr.PERCEPTION_PRIMARY]
    assert registry.second_models_enabled() == []
    assert registry.missing_roles == [mr.REVIEW_SECONDARY, mr.REVIEW_FOCUSED]
    assert registry.duplicate_roles == [] and registry.unknown_roles == [] and registry.non_model_roles == []

    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.present is True and cfg.missing is False
    assert cfg.valid is True and cfg.enabled is True and cfg.configured_enabled is True
    assert cfg.errors == ()
    assert cfg.role == mr.PERCEPTION_PRIMARY
    assert cfg.provider == "vendor-primary"
    assert cfg.base_url == "https://api.primary.example.com/v1"
    assert cfg.endpoint_host == "api.primary.example.com"
    assert cfg.model == "vision-pro"
    assert cfg.model_family == "family-alpha"
    assert cfg.credential_ref == "cred:vendor-primary/primary-key"
    assert cfg.independence_group == "group-primary"
    assert cfg.timeout_s == 20.0
    assert cfg.max_calls == 2 and cfg.max_tokens == 4000
    assert cfg.budget.to_dict() == {"max_calls": 6, "max_tokens": 30000}

    # 未配置的角色仍是 disabled 占位
    for missing_role in (mr.REVIEW_SECONDARY, mr.REVIEW_FOCUSED):
        missing_cfg = registry[missing_role]
        assert missing_cfg.present is False and missing_cfg.missing is True
        assert missing_cfg.enabled is False and missing_cfg.valid is False

    report = mr.validate_roles_config(strategy)
    assert report["schema"] == mr.REGISTRY_AUDIT_SCHEMA
    assert report["valid"] is True and report["fail_closed"] is True
    assert report["source_present"] is True
    assert report["strategy_version"] == "test-v1"
    assert report["enabled_roles"] == [mr.PERCEPTION_PRIMARY]
    assert report["second_models_enabled"] == []
    assert report["missing_roles"] == [mr.REVIEW_SECONDARY, mr.REVIEW_FOCUSED]
    assert report["errors"] == []
    assert report["roles"][mr.PERCEPTION_PRIMARY]["enabled"] is True
    assert report["roles"][mr.PERCEPTION_PRIMARY]["valid"] if "valid" in report["roles"][mr.PERCEPTION_PRIMARY] else True
    assert report["roles"][mr.PERCEPTION_PRIMARY]["endpoint_host"] == "api.primary.example.com"
    assert report["roles"][mr.REVIEW_SECONDARY]["present"] is False
    assert report["roles"][mr.REVIEW_SECONDARY]["enabled"] is False
    json.dumps(report)
    assert strategy == snapshot


@pytest.mark.parametrize("role", mr.MODEL_ROLES)
def test_each_model_role_can_be_enabled(role):
    entry = role_entry(role) if role == mr.PERCEPTION_PRIMARY else reviewer_entry(role)
    registry = mr.load_role_config(strategy_with(entry))
    assert registry.errors == []
    assert registry.enabled_roles() == [role]
    assert registry.is_enabled(role) is True
    assert registry.second_models_enabled() == ([role] if role in mr.REVIEW_ROLES else [])
    assert registry.roles[role].valid is True
    assert registry.missing_roles == [r for r in mr.MODEL_ROLES if r != role]
    report = registry.report()
    assert report["valid"] is True
    assert report["enabled_roles"] == [role]
    assert report["second_models_enabled"] == ([role] if role in mr.REVIEW_ROLES else [])


def test_mapping_form_and_role_from_key_accepted():
    entries = [role_entry(), reviewer_entry(mr.REVIEW_SECONDARY), reviewer_entry(mr.REVIEW_FOCUSED)]
    strategy = mapping_payload(entries, omit_role=True)
    assert all("role" not in body for body in strategy["agents"]["roles"].values())
    registry = mr.load_role_config(strategy)
    assert registry.errors == []
    assert registry.enabled_roles() == list(mr.MODEL_ROLES)
    assert registry.second_models_enabled() == list(mr.REVIEW_ROLES)
    assert registry.missing_roles == []
    report = registry.report()
    assert report["valid"] is True
    assert report["enabled_roles"] == list(mr.MODEL_ROLES)

    # 带匹配 role 字段的映射形式同样接受
    registry2 = mr.load_role_config(mapping_payload(entries, omit_role=False))
    assert registry2.errors == []
    assert registry2.enabled_roles() == list(mr.MODEL_ROLES)


def test_all_three_roles_enabled_and_independent():
    strategy = strategy_with(role_entry(), reviewer_entry(mr.REVIEW_SECONDARY), reviewer_entry(mr.REVIEW_FOCUSED))
    registry = mr.load_role_config(strategy)
    assert registry.errors == []
    assert registry.enabled_roles() == list(mr.MODEL_ROLES)
    assert registry.second_models_enabled() == list(mr.REVIEW_ROLES)
    assert registry.missing_roles == []
    report = registry.report()
    assert report["valid"] is True
    assert report["enabled_roles"] == list(mr.MODEL_ROLES)
    assert report["second_models_enabled"] == list(mr.REVIEW_ROLES)


def test_bare_roles_payload_forms_accepted():
    entries = [role_entry(), reviewer_entry(mr.REVIEW_SECONDARY), reviewer_entry(mr.REVIEW_FOCUSED)]
    direct_mapping = {e["role"]: {k: v for k, v in e.items() if k != "role"} for e in entries}
    for payload in ({"roles": entries}, {"roles": direct_mapping}, direct_mapping):
        registry = mr.load_role_config(payload)
        assert registry.errors == [], registry.errors
        assert registry.enabled_roles() == list(mr.MODEL_ROLES)
        assert registry.source_present is True


def test_valid_entry_is_normalized_and_accepts_boundaries():
    entry = role_entry(
        enabled=" YES ",
        provider="  Vendor-Primary  ",
        base_url="  https://API.Primary.Example.COM:8443/v1?region=cn  ",
        model="  vision-pro  ",
        model_family="  family-alpha ",
        credential_ref="  cred:vendor-primary/primary-key  ",
        timeout_s=600,
        max_calls=1,
        max_tokens=1,
        budget={"max_calls": 1, "max_tokens": 1},
        independence_group=" group-primary ",
    )
    registry = mr.load_role_config(strategy_with(entry))
    assert registry.errors == []
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.enabled is True and cfg.valid is True
    assert cfg.provider == "Vendor-Primary"
    assert cfg.base_url == "https://API.Primary.Example.COM:8443/v1?region=cn"
    assert cfg.endpoint_host == "api.primary.example.com"
    assert cfg.model == "vision-pro"
    assert cfg.model_family == "family-alpha"
    assert cfg.credential_ref == "cred:vendor-primary/primary-key"
    assert cfg.independence_group == "group-primary"
    assert cfg.timeout_s == 600.0
    assert cfg.max_calls == 1 and cfg.max_tokens == 1
    assert cfg.budget.to_dict() == {"max_calls": 1, "max_tokens": 1}


@pytest.mark.parametrize("field", [f for f in mr.REQUIRED_ENABLED_FIELDS if f != "role"])
def test_enabled_role_missing_any_required_field_is_disabled(field):
    entry = role_entry(**{field: _OMIT})
    registry = mr.load_role_config(strategy_with(entry))
    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    assert registry.second_models_enabled() == []
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.present is True
    assert cfg.enabled is False and cfg.configured_enabled is False
    assert cfg.valid is False
    assert any(e["code"] == "missing_field" and e.get("field") == field for e in cfg.errors), cfg.errors
    assert "missing_field" in error_codes(registry.errors)
    report = registry.report()
    assert report["valid"] is False and report["fail_closed"] is True
    assert report["enabled_roles"] == []


def test_entry_without_role_field_is_rejected():
    entry = role_entry(role=_OMIT)
    assert "role" not in entry
    registry = mr.load_role_config({"version": "t", "agents": {"roles": [entry]}})
    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    assert error_codes(registry.errors) == ["missing_role"]
    assert registry.missing_roles == list(mr.MODEL_ROLES)
    assert registry.unknown_roles == [] and registry.non_model_roles == [] and registry.duplicate_roles == []
    assert registry.report()["valid"] is False


@pytest.mark.parametrize(
    "budget,expected_field,expected_code",
    [
        ({"max_calls": 6}, "budget.max_tokens", "missing_field"),
        ({"max_tokens": 30000}, "budget.max_calls", "missing_field"),
        ({"max_calls": None, "max_tokens": 30000}, "budget.max_calls", "missing_field"),
        ({"max_calls": 6, "max_tokens": None}, "budget.max_tokens", "missing_field"),
        ({"max_calls": 6, "max_tokens": 30000, "extra": 1}, "budget", "invalid_budget"),
        ({"max_calls": 0, "max_tokens": 30000}, "budget.max_calls", "invalid_budget"),
        ({"max_calls": 6, "max_tokens": -1}, "budget.max_tokens", "invalid_budget"),
        ({"max_calls": True, "max_tokens": 30000}, "budget.max_calls", "invalid_budget"),
    ],
)
def test_budget_shape_is_validated(budget, expected_field, expected_code):
    registry = mr.load_role_config(strategy_with(role_entry(budget=budget)))
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert registry.all_disabled is True
    assert cfg.present is True and cfg.enabled is False and cfg.valid is False
    matches = [e for e in cfg.errors if e["code"] == expected_code and e.get("field") == expected_field]
    assert matches, cfg.errors
    report = registry.report()
    assert report["valid"] is False
    assert report["enabled_roles"] == []
    json.dumps(report)


INVALID_FIELD_CASES = [
    ("provider", "", "missing_field"),
    ("provider", "   ", "missing_field"),
    ("provider", 123, "invalid_provider"),
    ("provider", "sk-SENTINELprovider123456", "embedded_secret_not_allowed"),
    ("provider", "p" * 129, "invalid_provider"),
    ("base_url", "", "missing_field"),
    ("base_url", 123, "invalid_base_url"),
    ("base_url", "ftp://api.example.com/v1", "invalid_base_url"),
    ("base_url", "api.example.com/v1", "invalid_base_url"),
    ("base_url", "https://", "invalid_base_url"),
    ("base_url", "https://api.example.com/v1 /extra", "invalid_base_url"),
    ("base_url", "https://api.example.com/v1#fragment", "invalid_base_url"),
    ("base_url", "https://user:SENTINELpass@api.example.com/v1", "base_url_userinfo_not_allowed"),
    ("base_url", "https://api.example.com/v1?api_key=SENTINELquery", "base_url_sensitive_query_not_allowed"),
    ("base_url", "https://api.example.com/v1?access_token=abc", "base_url_sensitive_query_not_allowed"),
    ("base_url", "https://api.example.com/v1?x=sk-SENTINELvalue123456", "base_url_sensitive_query_not_allowed"),
    ("model", "", "missing_field"),
    ("model", 42, "invalid_model"),
    ("model", "m" * 257, "invalid_model"),
    ("model", "sk-SENTINELmodel1234567", "embedded_secret_not_allowed"),
    ("model_family", "", "missing_field"),
    ("model_family", [], "invalid_model_family"),
    ("model_family", "f" * 129, "invalid_model_family"),
    ("credential_ref", "", "missing_field"),
    ("credential_ref", 42, "invalid_credential_ref"),
    ("credential_ref", "changeme", "credential_ref_placeholder"),
    ("credential_ref", "YOUR_API_KEY", "credential_ref_placeholder"),
    ("credential_ref", "<redacted>", "credential_ref_placeholder"),
    ("credential_ref", "sk-proj-SENTINELcredential123456", "credential_ref_looks_like_secret"),
    ("credential_ref", "cred key with spaces", "invalid_credential_ref"),
    ("credential_ref", "1credential", "invalid_credential_ref"),
    ("credential_ref", "cred:" + "a" * 130, "invalid_credential_ref"),
    ("timeout_s", 0, "invalid_timeout_s"),
    ("timeout_s", -1, "invalid_timeout_s"),
    ("timeout_s", 0.0, "invalid_timeout_s"),
    ("timeout_s", 600.5, "invalid_timeout_s"),
    ("timeout_s", True, "invalid_timeout_s"),
    ("timeout_s", "10", "invalid_timeout_s"),
    ("timeout_s", float("nan"), "invalid_timeout_s"),
    ("timeout_s", float("inf"), "invalid_timeout_s"),
    ("max_calls", 0, "invalid_max_calls"),
    ("max_calls", -2, "invalid_max_calls"),
    ("max_calls", 1.5, "invalid_max_calls"),
    ("max_calls", True, "invalid_max_calls"),
    ("max_calls", "3", "invalid_max_calls"),
    ("max_tokens", 0, "invalid_max_tokens"),
    ("max_tokens", -1, "invalid_max_tokens"),
    ("max_tokens", True, "invalid_max_tokens"),
    ("max_tokens", 2.0, "invalid_max_tokens"),
    ("budget", "max", "invalid_budget"),
    ("budget", 5, "invalid_budget"),
    ("budget", [], "invalid_budget"),
    ("independence_group", "", "missing_field"),
    ("independence_group", 5, "invalid_independence_group"),
    ("independence_group", "g" * 129, "invalid_independence_group"),
    ("independence_group", "sk-SENTINELgroup123456789", "embedded_secret_not_allowed"),
]


@pytest.mark.parametrize(
    "field,value,expected_code",
    INVALID_FIELD_CASES,
    ids=[f"{f}={v!r}" for f, v, _ in INVALID_FIELD_CASES],
)
def test_invalid_enabled_field_value_fails_closed(field, value, expected_code):
    entry = role_entry(**{field: value})
    strategy = strategy_with(entry)
    registry = mr.load_role_config(strategy)
    cfg = registry[mr.PERCEPTION_PRIMARY]

    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    assert registry.second_models_enabled() == []
    assert cfg.present is True
    assert cfg.enabled is False and cfg.configured_enabled is False
    assert cfg.valid is False
    assert any(e["code"] == expected_code and e.get("field") == field for e in cfg.errors), cfg.errors
    if expected_code in {
        "invalid_credential_ref", "credential_ref_placeholder", "credential_ref_looks_like_secret",
    }:
        assert cfg.credential_ref == ""
    if field == "base_url":
        assert cfg.base_url == "" and cfg.endpoint_host == ""

    report = mr.validate_roles_config(strategy)
    assert report["valid"] is False and report["fail_closed"] is True
    assert report["enabled_roles"] == []
    blob = report_json(report)
    if isinstance(value, str) and "SENTINEL" in value:
        assert value.strip() not in blob, "错误消息 / 报告不得回显疑似凭据的原值"
    # 输入未被修改
    assert entry[field] == value or (isinstance(value, float) and value != value and entry[field] != entry[field])


@pytest.mark.parametrize("raw,expected_enabled", [
    (True, True), (False, False), (1, True), (0, False),
    ("true", True), ("TRUE", True), (" yes ", True), ("on", True), ("1", True),
    ("false", False), ("FALSE", False), ("off", False), (" no ", False), ("0", False),
])
def test_enabled_flag_parsing(raw, expected_enabled):
    registry = mr.load_role_config(strategy_with(role_entry(enabled=raw)))
    assert registry.errors == []
    assert registry.is_enabled(mr.PERCEPTION_PRIMARY) is expected_enabled
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.valid is True and cfg.enabled is expected_enabled
    assert registry.enabled_roles() == ([mr.PERCEPTION_PRIMARY] if expected_enabled else [])
    assert registry.report()["valid"] is True


@pytest.mark.parametrize("raw", ["maybe", "", 2, -1, 1.5, None, [], {}])
def test_invalid_enabled_flag_fails_closed(raw):
    registry = mr.load_role_config(strategy_with(role_entry(enabled=raw)))
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.enabled is False and cfg.configured_enabled is False and cfg.valid is False
    assert registry.all_disabled is True
    assert error_codes(registry.errors) == ["invalid_enabled"]
    assert registry.errors[0]["field"] == "enabled"
    assert registry.report()["valid"] is False


def test_enabled_defaults_to_false_when_omitted():
    registry = mr.load_role_config(strategy_with(role_entry(enabled=_OMIT)))
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.enabled is False and cfg.valid is True and cfg.errors == ()
    assert cfg.configured_enabled is False
    assert registry.errors == [] and registry.all_disabled is True
    assert registry.report()["valid"] is True
    assert registry.report()["enabled_roles"] == []


def test_disabled_minimal_entry_is_valid_but_not_enabled():
    entry = {"role": mr.PERCEPTION_PRIMARY, "enabled": False}
    registry = mr.load_role_config(strategy_with(entry))
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.present is True and cfg.enabled is False
    assert cfg.errors == () and cfg.valid is True and cfg.configured_enabled is False
    assert registry.errors == [] and registry.all_disabled is True
    report = registry.report()
    assert report["valid"] is True and report["enabled_roles"] == []
    assert report["roles"][mr.PERCEPTION_PRIMARY]["enabled"] is False


def test_disabled_role_with_invalid_value_is_invalid_but_never_enabled():
    strategy = strategy_with(role_entry(enabled=False, timeout_s=0, max_calls=0))
    registry = mr.load_role_config(strategy)
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.present is True and cfg.enabled is False and cfg.configured_enabled is False
    assert cfg.valid is False
    assert {"invalid_timeout_s", "invalid_max_calls"} <= set(error_codes(cfg.errors))
    assert registry.all_disabled is True
    assert registry.report()["valid"] is False
    assert registry.report()["enabled_roles"] == []


# ---------------------------------------------------------------------------
# 缺角色 / 未知角色 / 非模型角色 / 重复 role / 未知字段 / 明文 secret
# ---------------------------------------------------------------------------


def test_missing_roles_default_off_not_enabled():
    registry = mr.load_role_config(strategy_with(role_entry()))
    assert registry.enabled_roles() == [mr.PERCEPTION_PRIMARY]
    assert registry.errors == []
    for role in (mr.REVIEW_SECONDARY, mr.REVIEW_FOCUSED):
        cfg = registry[role]
        assert cfg.present is False and cfg.missing is True
        assert cfg.enabled is False and cfg.valid is False
        assert registry.is_enabled(role) is False
    assert registry.missing_roles == [mr.REVIEW_SECONDARY, mr.REVIEW_FOCUSED]
    assert registry.report()["valid"] is True
    assert registry.report()["missing_roles"] == [mr.REVIEW_SECONDARY, mr.REVIEW_FOCUSED]
    assert registry.report()["enabled_roles"] == [mr.PERCEPTION_PRIMARY]
    assert registry.report()["second_models_enabled"] == []


def test_unknown_role_in_list_fails_closed_and_is_isolated():
    unknown = role_entry(role="planner")
    registry = mr.load_role_config(strategy_with(unknown))
    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    assert registry.unknown_roles == ["planner"]
    assert error_codes(registry.errors) == ["unknown_role"]
    err = registry.errors[0]
    assert err["role"] == "planner" and err["field"] == "role"
    assert registry.get("planner") is None and "planner" not in registry
    assert registry.missing_roles == list(mr.MODEL_ROLES)
    report = registry.report()
    assert report["valid"] is False
    assert report["unknown_roles"] == ["planner"]
    assert report["enabled_roles"] == []

    # 未知角色只影响自身；另一个合法角色仍可启用
    registry2 = mr.load_role_config(strategy_with(unknown, reviewer_entry(mr.REVIEW_SECONDARY)))
    assert registry2.enabled_roles() == [mr.REVIEW_SECONDARY]
    assert registry2.unknown_roles == ["planner"]
    assert error_codes(registry2.errors) == ["unknown_role"]
    assert registry2.report()["valid"] is False
    assert registry2.missing_roles == [mr.PERCEPTION_PRIMARY, mr.REVIEW_FOCUSED]


def test_unknown_role_in_mapping_form_fails_closed():
    payload = mapping_payload([role_entry(role="planner")], omit_role=True)
    registry = mr.load_role_config(payload)
    assert registry.all_disabled is True
    assert registry.unknown_roles == ["planner"]
    assert error_codes(registry.errors) == ["unknown_role"]
    assert registry.get("planner") is None
    assert registry.missing_roles == list(mr.MODEL_ROLES)


def test_unknown_role_that_looks_like_secret_is_redacted():
    token = "sk-SENTINELrolename1234567890"
    registry = mr.load_role_config(strategy_with(role_entry(role=token)))
    assert registry.all_disabled is True
    assert registry.unknown_roles == ["<redacted>"]
    assert error_codes(registry.errors) == ["unknown_role"]
    assert registry.errors[0]["role"] == "<redacted>"
    blob = report_json(registry.report())
    assert token not in blob
    assert token not in str(registry.errors)


def test_orchestrator_is_non_model_role_rejected():
    assert mr.NON_MODEL_ROLES == ("orchestrator",)
    assert "orchestrator" not in mr.MODEL_ROLES
    registry = mr.load_role_config(strategy_with(role_entry(role="orchestrator")))
    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    assert registry.non_model_roles == ["orchestrator"]
    assert registry.unknown_roles == []
    assert error_codes(registry.errors) == ["non_model_role"]
    err = registry.errors[0]
    assert err["role"] == "orchestrator" and err["field"] == "role"
    assert "not a model role" in err["message"] and "code-only" in err["message"]
    assert registry.get("orchestrator") is None and "orchestrator" not in registry
    assert registry.missing_roles == list(mr.MODEL_ROLES)
    report = registry.report()
    assert report["valid"] is False
    assert report["non_model_roles"] == ["orchestrator"]
    assert report["enabled_roles"] == []
    assert set(report["roles"]) == set(mr.MODEL_ROLES)


def test_orchestrator_in_mapping_form_and_alongside_valid_role():
    payload = mapping_payload([role_entry(role="orchestrator")], omit_role=True)
    registry = mr.load_role_config(payload)
    assert registry.all_disabled is True
    assert registry.non_model_roles == ["orchestrator"]
    assert error_codes(registry.errors) == ["non_model_role"]
    assert registry.get("orchestrator") is None

    registry2 = mr.load_role_config(
        strategy_with(role_entry(role="orchestrator"), reviewer_entry(mr.REVIEW_FOCUSED))
    )
    assert registry2.enabled_roles() == [mr.REVIEW_FOCUSED]
    assert registry2.second_models_enabled() == [mr.REVIEW_FOCUSED]
    assert registry2.non_model_roles == ["orchestrator"]
    assert error_codes(registry2.errors) == ["non_model_role"]


@pytest.mark.parametrize("second_enabled", [True, False])
def test_duplicate_role_via_list_disables_all_copies(second_enabled):
    strategy = strategy_with(role_entry(), role_entry(model="vision-pro-2", enabled=second_enabled))
    registry = mr.load_role_config(strategy)
    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    assert registry.duplicate_roles == [mr.PERCEPTION_PRIMARY]
    assert "duplicate_role" in error_codes(registry.errors)
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.present is True and cfg.enabled is False and cfg.configured_enabled is False
    assert cfg.valid is False
    dup = [e for e in cfg.errors if e["code"] == "duplicate_role"]
    assert len(dup) == 1
    assert dup[0]["role"] == mr.PERCEPTION_PRIMARY and dup[0]["field"] == "role"
    assert "2 times" in dup[0]["message"]
    assert registry.missing_roles == [mr.REVIEW_SECONDARY, mr.REVIEW_FOCUSED]
    report = registry.report()
    assert report["valid"] is False
    assert report["duplicate_roles"] == [mr.PERCEPTION_PRIMARY]
    assert report["enabled_roles"] == []


def test_duplicate_role_via_mapping_keys_after_whitespace_normalization():
    body1 = {k: v for k, v in role_entry().items() if k != "role"}
    body2 = {k: v for k, v in role_entry(model="vision-pro-2").items() if k != "role"}
    roles = {" perception.primary ": body1, "perception.primary": body2}
    registry = mr.load_role_config({"version": "t", "agents": {"roles": roles}})
    assert registry.duplicate_roles == [mr.PERCEPTION_PRIMARY]
    assert registry.all_disabled is True
    assert "duplicate_role" in error_codes(registry.errors)
    assert registry.report()["valid"] is False


def test_duplicate_role_does_not_disable_other_roles():
    strategy = strategy_with(
        role_entry(), role_entry(model="vision-pro-2"), reviewer_entry(mr.REVIEW_SECONDARY)
    )
    registry = mr.load_role_config(strategy)
    assert registry.enabled_roles() == [mr.REVIEW_SECONDARY]
    assert registry.second_models_enabled() == [mr.REVIEW_SECONDARY]
    assert registry.duplicate_roles == [mr.PERCEPTION_PRIMARY]
    assert registry.is_enabled(mr.PERCEPTION_PRIMARY) is False
    assert registry.missing_roles == [mr.REVIEW_FOCUSED]
    assert registry.report()["valid"] is False


def test_mapping_role_key_mismatch_fails_closed():
    body = {k: v for k, v in reviewer_entry(mr.REVIEW_SECONDARY).items() if k != "role"}
    body["role"] = mr.REVIEW_FOCUSED  # key 说 secondary，entry 写 focused
    roles = {mr.REVIEW_SECONDARY: body}
    registry = mr.load_role_config({"version": "t", "agents": {"roles": roles}})
    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    assert error_codes(registry.errors) == ["role_key_mismatch"]
    err = registry.errors[0]
    assert err["role"] == mr.REVIEW_SECONDARY and err["field"] == "role"
    cfg = registry[mr.REVIEW_SECONDARY]
    assert cfg.present is True and cfg.enabled is False and cfg.configured_enabled is False
    assert cfg.valid is False
    assert registry.missing_roles == [mr.PERCEPTION_PRIMARY, mr.REVIEW_FOCUSED]
    assert registry.report()["valid"] is False


def test_mapping_empty_role_key_rejected():
    body = {k: v for k, v in role_entry().items() if k != "role"}
    registry = mr.load_role_config({"version": "t", "agents": {"roles": {"   ": body}}})
    assert registry.all_disabled is True
    assert error_codes(registry.errors) == ["invalid_role"]
    assert registry.missing_roles == list(mr.MODEL_ROLES)
    assert registry.report()["valid"] is False


@pytest.mark.parametrize("field", sorted(mr.FORBIDDEN_SECRET_FIELDS))
def test_plaintext_secret_fields_fail_closed_without_echo(field):
    entry = role_entry(**{field: SECRET_SENTINEL})
    strategy = strategy_with(entry)
    registry = mr.load_role_config(strategy)
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    assert cfg.present is True and cfg.enabled is False and cfg.configured_enabled is False
    assert cfg.valid is False
    errs = [e for e in cfg.errors if e["code"] == "embedded_secret_not_allowed" and e.get("field") == field]
    assert len(errs) == 1, cfg.errors
    report = registry.report()
    assert report["valid"] is False
    blob = report_json(report)
    assert SECRET_SENTINEL not in blob
    assert SECRET_SENTINEL not in repr(cfg.to_dict())
    assert SECRET_SENTINEL not in str(registry.errors)
    assert SECRET_SENTINEL not in json.dumps(mr.validate_roles_config(strategy), ensure_ascii=False)
    # 原始输入未被修改，值仍只在调用方手里
    assert entry[field] == SECRET_SENTINEL


@pytest.mark.parametrize("enabled", [True, False, "off"])
def test_secret_fields_rejected_even_when_role_disabled(enabled):
    entry = role_entry(enabled=enabled, api_key=SECRET_SENTINEL)
    registry = mr.load_role_config(strategy_with(entry))
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.enabled is False and cfg.configured_enabled is False
    assert cfg.valid is False
    assert "embedded_secret_not_allowed" in error_codes(cfg.errors)
    assert registry.all_disabled is True
    assert SECRET_SENTINEL not in report_json(registry.report())
    assert SECRET_SENTINEL not in repr(cfg.to_dict())


@pytest.mark.parametrize(
    "field", ["temperature", "top_p", "apiKey", "baseURL", "max_call", "roles", "_private"]
)
def test_unknown_entry_fields_fail_closed(field):
    sentinel = "SENTINEL-UNKNOWN-FIELD-VALUE-1a2b3c"
    entry = role_entry(**{field: sentinel})
    registry = mr.load_role_config(strategy_with(entry))
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert registry.all_disabled is True
    assert cfg.present is True and cfg.enabled is False and cfg.configured_enabled is False
    assert cfg.valid is False
    errs = [e for e in cfg.errors if e["code"] == "unknown_field" and e.get("field") == field]
    assert errs, cfg.errors
    blob = report_json(registry.report())
    assert sentinel not in blob, "未知字段的值不得进入报告"
    assert registry.report()["valid"] is False
    assert registry.report()["enabled_roles"] == []


@pytest.mark.parametrize(
    "overrides,expected_code,secret",
    [
        ({"api_key": "SENTINEL-FIELDVALUE-9f3a7c"}, "embedded_secret_not_allowed", "SENTINEL-FIELDVALUE-9f3a7c"),
        ({"access_token": "SENTINEL-ACCESSTOKEN-7b2d"}, "embedded_secret_not_allowed", "SENTINEL-ACCESSTOKEN-7b2d"),
        ({"provider": "sk-SENTINELprovider123456"}, "embedded_secret_not_allowed", "sk-SENTINELprovider123456"),
        ({"model": "sk-SENTINELmodel1234567"}, "embedded_secret_not_allowed", "sk-SENTINELmodel1234567"),
        ({"model_family": "ghp_SENTINELabcdefghijklmnopqrstuvwxyz0123"}, "embedded_secret_not_allowed", "ghp_SENTINELabcdefghijklmnopqrstuvwxyz0123"),
        ({"credential_ref": "sk-proj-SENTINEL1234567890abcdef"}, "credential_ref_looks_like_secret", "sk-proj-SENTINEL1234567890abcdef"),
        ({"base_url": "https://user:SENTINELPASSWORD7c1e@api.example.com/v1"}, "base_url_userinfo_not_allowed", "SENTINELPASSWORD7c1e"),
        ({"base_url": "https://api.example.com/v1?api_key=SENTINELQUERY7c1e"}, "base_url_sensitive_query_not_allowed", "SENTINELQUERY7c1e"),
        ({"base_url": "https://api.example.com/v1?x=sk-SENTINELvalue123456"}, "base_url_sensitive_query_not_allowed", "sk-SENTINELvalue123456"),
    ],
)
def test_plaintext_secret_values_never_echoed(overrides, expected_code, secret):
    entry = role_entry(**overrides)
    strategy = strategy_with(entry)
    registry = mr.load_role_config(strategy)
    assert registry.all_disabled is True
    assert expected_code in error_codes(registry.errors)
    report = registry.report()
    assert report["valid"] is False and report["fail_closed"] is True
    cfg = registry[mr.PERCEPTION_PRIMARY]
    for blob in (
        report_json(report),
        str(registry.errors),
        repr(cfg.to_dict()),
        repr(cfg),
        str(registry.missing_roles) + str(registry.unknown_roles),
    ):
        assert secret not in blob, (
            f"明文凭据片段 {secret!r} 通过错误/报告回显了；命中 {expected_code}"
        )
    # 原始输入不被改写
    for key, value in overrides.items():
        assert entry[key] == value


# ---------------------------------------------------------------------------
# load / validate 不修改输入、凭据 resolver、异常输入不抛
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("form", ["valid_list", "mapping", "mixed_invalid"])
def test_load_and_validate_do_not_mutate_input(form):
    if form == "valid_list":
        strategy = strategy_with(role_entry(), reviewer_entry(mr.REVIEW_SECONDARY))
    elif form == "mapping":
        strategy = mapping_payload(
            [role_entry(), reviewer_entry(mr.REVIEW_SECONDARY), reviewer_entry(mr.REVIEW_FOCUSED)]
        )
    else:
        strategy = strategy_with(
            role_entry(api_key="SENTINEL-NO-ECHO"),
            {"role": "planner", "enabled": True},
            {"role": "orchestrator", "enabled": True},
            role_entry(model="vision-pro-2"),
            None,
            42,
            reviewer_entry(mr.REVIEW_FOCUSED),
        )
    snapshot = copy.deepcopy(strategy)
    registry = mr.load_role_config(strategy)
    assert strategy == snapshot, "load_role_config 修改了输入"
    report = mr.validate_roles_config(strategy)
    assert strategy == snapshot, "validate_roles_config 修改了输入"
    assert report == registry.report()


def test_registry_does_not_alias_mutable_input():
    entry = role_entry()
    strategy = strategy_with(entry)
    registry = mr.load_role_config(strategy)
    before = registry[mr.PERCEPTION_PRIMARY].to_dict()
    # 外部调用者之后改写输入，不应影响已加载的注册表
    entry["provider"] = "tampered"
    entry["budget"]["max_calls"] = 999
    entry["enabled"] = False
    strategy["agents"]["roles"].append(reviewer_entry(mr.REVIEW_SECONDARY))
    assert registry[mr.PERCEPTION_PRIMARY].to_dict() == before
    assert registry.enabled_roles() == [mr.PERCEPTION_PRIMARY]
    assert registry.missing_roles == [mr.REVIEW_SECONDARY, mr.REVIEW_FOCUSED]


def test_role_configs_are_frozen_and_reports_are_copies():
    registry = mr.load_role_config(strategy_with(role_entry()))
    cfg = registry[mr.PERCEPTION_PRIMARY]
    with pytest.raises(FrozenInstanceError):
        cfg.enabled = False  # type: ignore[misc]
    report = registry.report()
    report["enabled_roles"].append("hacked")
    report["errors"].append({"code": "fake"})
    report["roles"][mr.PERCEPTION_PRIMARY]["enabled"] = False
    report["roles"][mr.PERCEPTION_PRIMARY]["errors"].append({"code": "fake"})
    fresh = registry.report()
    assert fresh["enabled_roles"] == [mr.PERCEPTION_PRIMARY]
    assert fresh["errors"] == []
    assert fresh["roles"][mr.PERCEPTION_PRIMARY]["enabled"] is True
    assert fresh["roles"][mr.PERCEPTION_PRIMARY]["errors"] == []


def test_registry_lookup_helpers():
    registry = mr.load_role_config(strategy_with(reviewer_entry(mr.REVIEW_SECONDARY)))
    assert registry.get(mr.REVIEW_SECONDARY) is registry[mr.REVIEW_SECONDARY]
    assert registry.get("orchestrator") is None
    assert registry.get("missing", "fallback") == "fallback"
    with pytest.raises(KeyError):
        _ = registry["orchestrator"]
    assert mr.REVIEW_SECONDARY in registry and "orchestrator" not in registry
    assert list(registry) == list(mr.MODEL_ROLES)
    assert registry.is_enabled(mr.REVIEW_SECONDARY) is True
    assert registry.is_enabled("unknown") is False
    assert registry.second_models_enabled() == [mr.REVIEW_SECONDARY]


def test_credential_resolver_true_enables_role_and_receives_only_ref():
    seen = []

    def resolver(ref):
        seen.append(ref)
        return True

    registry = mr.load_role_config(strategy_with(role_entry()), credential_resolver=resolver)
    assert seen == ["cred:vendor-primary/primary-key"]
    assert registry.errors == []
    assert registry.enabled_roles() == [mr.PERCEPTION_PRIMARY]
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.enabled is True and cfg.valid is True and cfg.errors == ()
    assert cfg.credential_ref == "cred:vendor-primary/primary-key"
    # credential_ref 是可审计的引用名（不是密钥），报告里可以有
    assert "cred:vendor-primary/primary-key" in report_json(registry.report())


def test_credential_resolver_false_fails_closed():
    seen = []

    def resolver(ref):
        seen.append(ref)
        return False

    registry = mr.load_role_config(strategy_with(role_entry()), credential_resolver=resolver)
    assert seen == ["cred:vendor-primary/primary-key"]
    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.present is True and cfg.enabled is False and cfg.configured_enabled is False
    assert cfg.valid is False
    assert cfg.credential_ref == "cred:vendor-primary/primary-key"
    errs = [e for e in cfg.errors if e["code"] == "credential_unavailable"]
    assert len(errs) == 1 and errs[0]["field"] == "credential_ref"
    report = registry.report()
    assert report["valid"] is False and report["fail_closed"] is True


def test_credential_resolver_exception_fails_closed_without_leaking_message():
    def boom(ref):
        raise RuntimeError("resolver exploded SENTINEL-RESOLVER-ERR")

    registry = mr.load_role_config(strategy_with(role_entry()), credential_resolver=boom)
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert registry.all_disabled is True
    assert cfg.enabled is False and cfg.valid is False
    assert error_codes(cfg.errors) == ["credential_unavailable"]
    assert "SENTINEL-RESOLVER-ERR" not in report_json(registry.report())
    assert "SENTINEL-RESOLVER-ERR" not in str(registry.errors)


def test_credential_resolver_not_called_when_role_disabled_or_invalid():
    calls = []

    def resolver(ref):
        calls.append(ref)
        return True

    cases = [
        strategy_with(role_entry(enabled=False)),
        strategy_with(role_entry(temperature=1)),
        strategy_with(role_entry(credential_ref="changeme")),
        strategy_with(role_entry(api_key="SENTINEL")),
        {"agents": {"roles": "not-a-payload"}},
        {"version": "v1"},
        None,
    ]
    for strategy in cases:
        registry = mr.load_role_config(strategy, credential_resolver=resolver)
        assert registry.all_disabled is True
    assert calls == []


def test_non_callable_credential_resolver_is_type_error():
    with pytest.raises(TypeError):
        mr.load_role_config({"version": "v1"}, credential_resolver=123)
    with pytest.raises(TypeError):
        mr.validate_roles_config({"version": "v1"}, credential_resolver="yes")


MALFORMED_TOP_LEVELS = [
    (["not", "a", "mapping"], "invalid_strategy"),
    ("strategy", "invalid_strategy"),
    (42, "invalid_strategy"),
    (True, "invalid_strategy"),
    ({"version": "v1", "agents": []}, "invalid_agents_section"),
    ({"version": "v1", "agents": "none"}, "invalid_agents_section"),
    ({"version": "v1", "agents": None}, "invalid_agents_section"),
    ({"version": "v1", "agents": {"roles": "perception.primary"}}, "invalid_roles_section"),
    ({"version": "v1", "agents": {"roles": 123}}, "invalid_roles_section"),
    ({"version": "v1", "agents": {"roles": True}}, "invalid_roles_section"),
    ({"roles": 7}, "invalid_roles_section"),
]


@pytest.mark.parametrize("config,expected_code", MALFORMED_TOP_LEVELS)
def test_malformed_sections_fail_closed_with_error(config, expected_code):
    registry = mr.load_role_config(config)
    assert registry.all_disabled is True
    assert registry.enabled_roles() == []
    assert registry.second_models_enabled() == []
    assert expected_code in error_codes(registry.errors)
    report = registry.report()
    assert report["valid"] is False and report["fail_closed"] is True
    assert expected_code in [e["code"] for e in report["errors"]]
    assert mr.validate_roles_config(config) == report
    json.dumps(report)


def test_non_object_entries_fail_closed_without_crashing():
    strategy = {"version": "v1", "agents": {"roles": [None, 3, "perception.primary", []]}}
    registry = mr.load_role_config(strategy)
    assert registry.all_disabled is True
    assert error_codes(registry.errors) == ["invalid_entry"] * 4
    assert registry.missing_roles == list(mr.MODEL_ROLES)
    assert registry.unknown_roles == [] and registry.non_model_roles == [] and registry.duplicate_roles == []
    assert registry.report()["valid"] is False


@pytest.mark.parametrize("payload", [
    0, 3.14, True, "x", [], ["x"],
    {"agents": []}, {"agents": {"roles": "x"}},
    {"agents": {"roles": [None, 3, "x", {"role": "unknown"}, {"role": "orchestrator"}]}},
    {"roles": 7},
])
def test_validate_never_raises_on_malformed_config(payload):
    report = mr.validate_roles_config(payload)
    assert isinstance(report, dict)
    assert report["schema"] == mr.REGISTRY_AUDIT_SCHEMA
    assert report["fail_closed"] is True
    assert report["valid"] is False
    assert report["enabled_roles"] == [] and report["second_models_enabled"] == []
    json.dumps(report)


# ---------------------------------------------------------------------------
# 独立性：五项因子全部可得且互不相同才算 independent
# ---------------------------------------------------------------------------


def indep_view(**overrides):
    view = {
        "provider": "vendor-a",
        "base_url": "https://api.a.example.com/v1",
        "model_family": "family-a",
        "credential_ref": "cred:vendor-a/key",
        "independence_group": "group-a",
    }
    view.update(overrides)
    return {key: value for key, value in view.items() if value is not _OMIT}


def review_view(**overrides):
    view = indep_view(
        provider="vendor-b",
        base_url="https://api.b.example.net/v1",
        model_family="family-b",
        credential_ref="cred:vendor-b/key",
        independence_group="group-b",
    )
    view.update(overrides)
    return {key: value for key, value in view.items() if value is not _OMIT}


def test_distinct_five_factors_is_independent():
    result = mr.assess_independence(indep_view(), review_view())
    assert set(result) == {"independent", "reasons", "shared_factors"}
    assert result["independent"] is True
    assert result["shared_factors"] == []
    assert result["reasons"] == [f"distinct_{f}" for f in mr.INDEPENDENCE_FACTORS]


def test_same_provider_family_and_credential_is_not_independent():
    primary = indep_view()
    reviewer = review_view(
        provider="vendor-a",
        model_family="family-a",
        credential_ref="cred:vendor-a/key",
        # endpoint_host 与 independence_group 仍不同，用于证明是这三项同源导致
    )
    result = mr.assess_independence(primary, reviewer)
    assert result["independent"] is False
    assert result["shared_factors"] == ["provider", "model_family", "credential_ref"]
    assert set(result["shared_factors"]) <= set(mr.INDEPENDENCE_FACTORS)
    joined = " | ".join(result["reasons"])
    assert "same_provider: both use provider 'vendor-a'" in joined
    assert "same_model_family: both use model_family 'family-a'" in joined
    assert "same_credential_ref: both reference credential 'cred:vendor-a/key'" in joined
    assert "same_endpoint_host" not in joined
    assert "same_independence_group" not in joined


@pytest.mark.parametrize(
    "factor,override",
    [
        ("provider", {"provider": "  VENDOR-A  "}),
        ("endpoint_host", {"base_url": "https://API.A.EXAMPLE.COM:8443/other/path?x=1"}),
        ("model_family", {"model_family": " FAMILY-A "}),
        ("credential_ref", {"credential_ref": "CRED:VENDOR-A/KEY"}),
        ("independence_group", {"independence_group": " Group-A "}),
    ],
)
def test_one_shared_factor_blocks_independence(factor, override):
    result = mr.assess_independence(indep_view(), review_view(**override))
    assert result["independent"] is False
    assert result["shared_factors"] == [factor]
    labels = {
        "provider": "same_provider",
        "endpoint_host": "same_endpoint_host",
        "model_family": "same_model_family",
        "credential_ref": "same_credential_ref",
        "independence_group": "same_independence_group",
    }
    assert any(reason.startswith(labels[factor] + ":") for reason in result["reasons"])


@pytest.mark.parametrize(
    "side,factor",
    [(side, factor) for side in ("primary", "reviewer") for factor in mr.INDEPENDENCE_FACTORS],
)
def test_missing_factor_fails_closed(side, factor):
    override = {"base_url": _OMIT} if factor == "endpoint_host" else {factor: _OMIT}
    if side == "primary":
        result = mr.assess_independence(indep_view(**override), review_view())
    else:
        result = mr.assess_independence(indep_view(), review_view(**override))
    assert result["independent"] is False
    assert result["shared_factors"] == []
    assert f"missing_metadata: {side}.{factor}" in result["reasons"]


def test_blank_factor_values_are_missing_metadata():
    result = mr.assess_independence(indep_view(provider="   ", credential_ref=""), review_view())
    assert result["independent"] is False
    assert result["shared_factors"] == []
    assert "missing_metadata: primary.provider" in result["reasons"]
    assert "missing_metadata: primary.credential_ref" in result["reasons"]


def test_empty_mappings_fail_closed_with_missing_metadata():
    result = mr.assess_independence({}, {})
    assert result["independent"] is False
    assert result["shared_factors"] == []
    assert sum(reason.startswith("missing_metadata: ") for reason in result["reasons"]) == 10


@pytest.mark.parametrize("bad", [None, "orchestrator", 42, [], 3.14])
def test_invalid_independence_inputs_fail_closed(bad):
    for primary, reviewer in ((bad, review_view()), (indep_view(), bad), (bad, bad)):
        result = mr.assess_independence(primary, reviewer)
        assert result["independent"] is False
        assert result["shared_factors"] == []
        assert any(reason.startswith("invalid_input") for reason in result["reasons"])


def test_orchestrator_cannot_be_an_independent_reviewer():
    result = mr.assess_independence(indep_view(), "orchestrator")
    assert result["independent"] is False
    assert any("invalid_input" in r and "reviewer" in r for r in result["reasons"])
    result_rev = mr.assess_independence("orchestrator", review_view())
    assert result_rev["independent"] is False
    assert any("invalid_input" in r and "primary" in r for r in result_rev["reasons"])
    # 即使名为 orchestrator 的 RoleConfig 硬造出来，也不在模型角色白名单里
    assert "orchestrator" not in mr.MODEL_ROLES and "orchestrator" in mr.NON_MODEL_ROLES


def test_assess_independence_with_role_configs_from_registry():
    strategy = strategy_with(role_entry(), reviewer_entry(mr.REVIEW_SECONDARY), reviewer_entry(mr.REVIEW_FOCUSED))
    registry = mr.load_role_config(strategy)
    assert registry.enabled_roles() == list(mr.MODEL_ROLES)
    primary_cfg = registry[mr.PERCEPTION_PRIMARY]
    sec = mr.assess_independence(primary_cfg, registry[mr.REVIEW_SECONDARY])
    foc = mr.assess_independence(primary_cfg, registry[mr.REVIEW_FOCUSED])
    assert sec["independent"] is True and sec["shared_factors"] == []
    assert foc["independent"] is True and foc["shared_factors"] == []
    assert sec["reasons"] == [f"distinct_{f}" for f in mr.INDEPENDENCE_FACTORS]

    # 同源 reviewer：复用主模型的 provider / model_family / credential_ref，host 与 group 不同
    same_source = role_entry(
        mr.REVIEW_SECONDARY,
        base_url="https://api.review-b.example.net/v1",
        independence_group="group-review-b",
    )
    reg2 = mr.load_role_config(strategy_with(role_entry(), same_source))
    assert reg2.errors == []
    assert reg2.enabled_roles() == [mr.PERCEPTION_PRIMARY, mr.REVIEW_SECONDARY]
    res = mr.assess_independence(reg2[mr.PERCEPTION_PRIMARY], reg2[mr.REVIEW_SECONDARY])
    assert res["independent"] is False
    assert res["shared_factors"] == ["provider", "model_family", "credential_ref"]


def test_role_config_without_endpoint_host_derives_host_from_base_url():
    a = mr.RoleConfig(
        role="a", provider="vendor-a", base_url="https://Host-A.example.com:8443/v1",
        model_family="family-a", credential_ref="cred:a/key", independence_group="group-a",
    )
    b = mr.RoleConfig(
        role="b", provider="vendor-b", base_url="https://host-a.example.com/v2",
        model_family="family-b", credential_ref="cred:b/key", independence_group="group-b",
    )
    assert a.endpoint_host == "" and b.endpoint_host == ""
    result = mr.assess_independence(a, b)
    assert result["independent"] is False
    assert result["shared_factors"] == ["endpoint_host"]

    c = mr.RoleConfig(
        role="c", provider="vendor-c", base_url="https://host-c.example.org/v1",
        model_family="family-c", credential_ref="cred:c/key", independence_group="group-c",
    )
    ok = mr.assess_independence(a, c)
    assert ok["independent"] is True
    assert ok["shared_factors"] == []


def test_explicit_endpoint_host_overrides_base_url_and_blank_falls_back():
    p = indep_view(endpoint_host="shared-edge.example.com")
    r = review_view(endpoint_host="shared-edge.example.com")  # base_url hosts 不同
    res = mr.assess_independence(p, r)
    assert res["independent"] is False
    assert res["shared_factors"] == ["endpoint_host"]

    r2 = review_view(endpoint_host="", base_url="https://api.a.example.com:8443/other")
    res2 = mr.assess_independence(indep_view(endpoint_host=""), r2)
    assert res2["independent"] is False
    assert res2["shared_factors"] == ["endpoint_host"]


def test_independence_report_for_enabled_independent_roles():
    strategy = strategy_with(role_entry(), reviewer_entry(mr.REVIEW_SECONDARY), reviewer_entry(mr.REVIEW_FOCUSED))
    registry = mr.load_role_config(strategy)
    rep = registry.independence_report()
    assert rep["primary_role"] == mr.PERCEPTION_PRIMARY
    assert rep["primary_configured"] is True and rep["primary_enabled"] is True
    assert rep["enabled_review_roles"] == list(mr.REVIEW_ROLES)
    for role in mr.REVIEW_ROLES:
        item = rep["reviews"][role]
        assert item["role"] == role
        assert item["configured"] is True and item["enabled"] is True
        assert item["independent"] is True
        assert item["independent_evidence_allowed"] is True
        assert item["shared_factors"] == []
        assert item["reasons"] == [f"distinct_{f}" for f in mr.INDEPENDENCE_FACTORS]
    assert rep["all_enabled_reviews_independent"] is True
    json.dumps(rep)


def test_independence_report_same_source_reviewer_not_allowed_as_evidence():
    same_source = role_entry(
        mr.REVIEW_SECONDARY,
        base_url="https://api.review-b.example.net/v1",
        independence_group="group-review-b",
    )
    strategy = strategy_with(role_entry(), same_source, reviewer_entry(mr.REVIEW_FOCUSED))
    registry = mr.load_role_config(strategy)
    assert registry.errors == []
    assert registry.enabled_roles() == list(mr.MODEL_ROLES)
    rep = registry.independence_report()
    sec = rep["reviews"][mr.REVIEW_SECONDARY]
    assert sec["configured"] is True and sec["enabled"] is True
    assert sec["independent"] is False
    assert sec["independent_evidence_allowed"] is False
    assert sec["shared_factors"] == ["provider", "model_family", "credential_ref"]
    foc = rep["reviews"][mr.REVIEW_FOCUSED]
    assert foc["independent"] is True and foc["independent_evidence_allowed"] is True
    assert rep["enabled_review_roles"] == list(mr.REVIEW_ROLES)
    assert rep["all_enabled_reviews_independent"] is False


def test_independence_report_disabled_or_missing_roles_not_evidence():
    # 仅启用 primary，没有 reviewer
    registry = mr.load_role_config(strategy_with(role_entry()))
    rep = registry.independence_report()
    assert rep["primary_configured"] is True and rep["primary_enabled"] is True
    assert rep["enabled_review_roles"] == []
    for role in mr.REVIEW_ROLES:
        item = rep["reviews"][role]
        assert item["configured"] is False and item["enabled"] is False
        assert item["independent"] is False
        assert item["independent_evidence_allowed"] is False
        assert item["shared_factors"] == []

    # 仅启用独立 reviewer，但 primary 未配置：缺 primary 元数据 → 独立不成立
    registry2 = mr.load_role_config(strategy_with(reviewer_entry(mr.REVIEW_SECONDARY)))
    assert registry2.errors == []
    rep2 = registry2.independence_report()
    assert rep2["primary_configured"] is False and rep2["primary_enabled"] is False
    assert rep2["enabled_review_roles"] == [mr.REVIEW_SECONDARY]
    sec = rep2["reviews"][mr.REVIEW_SECONDARY]
    assert sec["configured"] is True and sec["enabled"] is True
    assert sec["independent"] is False
    assert sec["independent_evidence_allowed"] is False
    assert any(r.startswith("missing_metadata: primary.") for r in sec["reasons"])
    foc = rep2["reviews"][mr.REVIEW_FOCUSED]
    assert foc["configured"] is False and foc["enabled"] is False and foc["independent"] is False
    assert foc["independent_evidence_allowed"] is False
    assert rep2["all_enabled_reviews_independent"] is False


def test_independence_evidence_requires_primary_enabled_too():
    # primary 配置了且元数据互异，但 enabled=False：reviewer 独立性成立，但不能当独立证据
    strategy = strategy_with(role_entry(enabled=False), reviewer_entry(mr.REVIEW_SECONDARY))
    registry = mr.load_role_config(strategy)
    assert registry.errors == []
    assert registry.enabled_roles() == [mr.REVIEW_SECONDARY]
    rep = registry.independence_report()
    assert rep["primary_configured"] is True and rep["primary_enabled"] is False
    sec = rep["reviews"][mr.REVIEW_SECONDARY]
    assert sec["configured"] is True and sec["enabled"] is True
    assert sec["independent"] is True
    assert sec["independent_evidence_allowed"] is False
    # all_enabled_reviews_independent 只描述元数据独立性；是否可作证据看 independent_evidence_allowed
    assert rep["all_enabled_reviews_independent"] is True


# ---------------------------------------------------------------------------
# 调用治理：fallback / CallBudget
# ---------------------------------------------------------------------------


def make_budget(role=mr.REVIEW_SECONDARY, **overrides):
    params = {
        "role": role,
        "sample_max_calls": 2,
        "max_total_calls": 5,
        "max_total_tokens": 1000,
        "timeout_s": 10.0,
        "per_call_max_tokens": 400,
        "max_consecutive_failures": 2,
    }
    params.update(overrides)
    return mr.CallBudget(**params)


@pytest.mark.parametrize("role,expected", [
    (mr.REVIEW_SECONDARY, mr.FALLBACK_DETERMINISTIC_REVIEW),
    (mr.REVIEW_FOCUSED, mr.FALLBACK_DETERMINISTIC_REVIEW),
    (mr.PERCEPTION_PRIMARY, mr.FALLBACK_HUMAN_REVIEW_NO_FACTS),
    (" review.secondary ", mr.FALLBACK_DETERMINISTIC_REVIEW),
    ("orchestrator", mr.FALLBACK_HUMAN_REVIEW),
    ("unknown.role", mr.FALLBACK_HUMAN_REVIEW),
    ("", mr.FALLBACK_HUMAN_REVIEW),
    (None, mr.FALLBACK_HUMAN_REVIEW),
    (123, mr.FALLBACK_HUMAN_REVIEW),
])
def test_fallback_target_is_deterministic_by_role(role, expected):
    assert mr.fallback_target(role) == expected
    assert mr.fallback_target(role) == mr.fallback_target(role)


def test_constructor_defaults_and_attributes():
    b = make_budget(role=" review.secondary ", max_total_failures=3)
    assert b.role == "review.secondary"
    assert b.fallback_target == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert b.sample_max_calls == 2 and b.max_total_calls == 5 and b.max_total_tokens == 1000
    assert b.timeout_s == 10.0 and b.per_call_max_tokens == 400
    assert b.max_consecutive_failures == 2 and b.max_total_failures == 3
    st = b.stats()
    assert st["role"] == "review.secondary"
    assert st["usage"]["tokens_used"] == 0 and st["usage"]["calls_allowed"] == 0
    assert st["usage"]["calls_recorded"] == 0 and st["usage"]["rejected_calls"] == 0
    assert st["circuit"]["open"] is False and st["circuit"]["open_count"] == 0
    assert st["degradation"]["degradation_count"] == 0
    assert st["events_total"] == 0 and st["events_dropped"] == 0


@pytest.mark.parametrize("kwargs,exc", [
    ({"role": 5}, TypeError),
    ({"sample_max_calls": 0}, ValueError),
    ({"sample_max_calls": -1}, ValueError),
    ({"sample_max_calls": 1.5}, ValueError),
    ({"sample_max_calls": True}, ValueError),
    ({"sample_max_calls": "2"}, ValueError),
    ({"max_total_calls": 0}, ValueError),
    ({"max_total_calls": True}, ValueError),
    ({"max_total_tokens": 0}, ValueError),
    ({"max_total_tokens": -5}, ValueError),
    ({"timeout_s": 0}, ValueError),
    ({"timeout_s": -1}, ValueError),
    ({"timeout_s": True}, ValueError),
    ({"timeout_s": "5"}, ValueError),
    ({"timeout_s": float("nan")}, ValueError),
    ({"timeout_s": float("inf")}, ValueError),
    ({"per_call_max_tokens": 0}, ValueError),
    ({"per_call_max_tokens": -1}, ValueError),
    ({"per_call_max_tokens": True}, ValueError),
    ({"max_consecutive_failures": 0}, ValueError),
    ({"max_consecutive_failures": True}, ValueError),
    ({"max_total_failures": 0}, ValueError),
    ({"max_total_failures": -1}, ValueError),
])
def test_constructor_rejects_invalid_limits(kwargs, exc):
    params = {
        "role": mr.REVIEW_SECONDARY, "sample_max_calls": 2, "max_total_calls": 5,
        "max_total_tokens": 1000, "timeout_s": 10.0,
    }
    params.update(kwargs)
    with pytest.raises(exc):
        mr.CallBudget(**params)


def test_constructor_accepts_none_optionals():
    b = make_budget(
        per_call_max_tokens=None, max_total_failures=None, max_consecutive_failures=1,
        max_total_tokens=2_000_000, max_total_calls=5,
    )
    assert b.per_call_max_tokens is None and b.max_total_failures is None
    d = b.begin_call("s1", estimated_tokens=1_000_000)
    assert d.allowed is True
    out = b.record_success("s1", tokens=1_000_000, elapsed_s=1.0)
    assert out.ok is True and out.per_call_token_cap_exceeded is False
    assert b.stats()["degradation"]["call_token_cap_exceeded_count"] == 0


def test_from_role_builds_budget_from_enabled_role_config():
    registry = mr.load_role_config(strategy_with(role_entry(
        timeout_s=15, max_calls=3, max_tokens=2500, budget={"max_calls": 7, "max_tokens": 20000}
    )))
    cfg = registry[mr.PERCEPTION_PRIMARY]
    assert cfg.enabled is True
    b = mr.CallBudget.from_role(cfg)
    assert b.role == mr.PERCEPTION_PRIMARY
    assert b.fallback_target == mr.FALLBACK_HUMAN_REVIEW_NO_FACTS
    assert b.sample_max_calls == 3
    assert b.max_total_calls == 7
    assert b.max_total_tokens == 20000
    assert b.timeout_s == 15.0
    assert b.per_call_max_tokens == 2500
    assert b.max_consecutive_failures == 2 and b.max_total_failures is None
    b2 = mr.CallBudget.from_role(cfg, max_consecutive_failures=4, max_total_failures=6)
    assert b2.max_consecutive_failures == 4 and b2.max_total_failures == 6
    # 用 from_role 构造的账本确实能按角色配置治理
    d = b.begin_call("s1", estimated_tokens=100)
    assert d.allowed is True and d.remaining_sample_calls == 2 and d.remaining_total_calls == 6
    assert d.remaining_tokens == 20000


def test_from_role_refuses_disabled_or_invalid_config():
    disabled = mr.load_role_config(
        {"version": "t", "agents": {"roles": [{"role": mr.PERCEPTION_PRIMARY, "enabled": False}]}}
    )[mr.PERCEPTION_PRIMARY]
    assert disabled.enabled is False
    with pytest.raises(ValueError):
        mr.CallBudget.from_role(disabled)

    invalid = mr.load_role_config(strategy_with(role_entry(api_key=SECRET_SENTINEL)))[mr.PERCEPTION_PRIMARY]
    assert invalid.enabled is False
    with pytest.raises(ValueError):
        mr.CallBudget.from_role(invalid)

    with pytest.raises(TypeError):
        mr.CallBudget.from_role({"enabled": True})  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        mr.CallBudget.from_role(None)  # type: ignore[arg-type]


@pytest.mark.parametrize("overrides", [
    {"max_calls": 0},
    {"budget": mr.RoleBudget(max_calls=0, max_tokens=1000)},
    {"budget": mr.RoleBudget(max_calls=5, max_tokens=0)},
    {"max_tokens": 0},
    {"timeout_s": 0.0},
])
def test_from_role_refuses_enabled_config_without_usable_budget(overrides):
    base = mr.RoleConfig(
        role=mr.PERCEPTION_PRIMARY, enabled=True, provider="p",
        base_url="https://api.example.com/v1", model="m", model_family="f",
        credential_ref="cred:x/key", timeout_s=10.0, max_calls=2, max_tokens=100,
        budget=mr.RoleBudget(max_calls=5, max_tokens=1000), independence_group="g",
    )
    cfg = replace(base, **overrides)
    with pytest.raises(ValueError):
        mr.CallBudget.from_role(cfg)


def test_per_sample_call_limit_rejects_without_consuming_budget():
    b = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=2, max_total_calls=10,
        max_total_tokens=10000, timeout_s=10.0, per_call_max_tokens=500,
    )
    d1 = b.begin_call("sample-a", estimated_tokens=50)
    assert d1.allowed is True and d1.reason == "allowed"
    assert d1.fallback_signal is None and d1.fallback is None and d1.circuit_open is False
    assert d1.role == mr.REVIEW_SECONDARY and d1.sample_id == "sample-a"
    assert d1.remaining_sample_calls == 1
    assert d1.remaining_total_calls == 9
    assert d1.remaining_tokens == 10000
    assert b.stats()["usage"]["in_flight"] == 1

    o1 = b.record_success("sample-a", tokens=100, elapsed_s=2.0)
    assert o1.ok is True and o1.reason == "ok"
    assert o1.fallback_signal is None and o1.fallback is None
    assert o1.tokens_used == 100 and o1.consecutive_failures == 0 and o1.total_failures == 0
    assert b.stats()["usage"]["in_flight"] == 0

    d2 = b.begin_call("sample-a", estimated_tokens=50)
    assert d2.allowed is True and d2.remaining_sample_calls == 0 and d2.remaining_total_calls == 8
    o2 = b.record_success("sample-a", tokens=150, elapsed_s=1.0)
    assert o2.ok is True and o2.tokens_used == 250

    # 第三次同一样本被拒：不消耗调用次数、不新增准入，也不动 tokens
    d3 = b.begin_call("sample-a", estimated_tokens=50)
    assert d3.allowed is False and d3.reason == "sample_call_limit"
    assert d3.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert d3.fallback == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert d3.remaining_sample_calls == 0
    assert d3.remaining_total_calls == 8
    assert d3.remaining_tokens == 9750
    assert d3.circuit_open is False
    assert d3.role == mr.REVIEW_SECONDARY and d3.sample_id == "sample-a"

    usage = b.stats()["usage"]
    assert usage["calls_allowed"] == 2 and usage["calls_recorded"] == 2
    assert usage["successful_calls"] == 2 and usage["failed_calls"] == 0
    assert usage["tokens_used"] == 250 and usage["tokens_remaining"] == 9750
    assert usage["per_sample_calls"] == {"sample-a": 2}
    assert usage["rejected_calls"] == 1 and usage["in_flight"] == 0
    deg = b.stats()["degradation"]
    assert deg["degradation_count"] == 1
    assert deg["rejections_by_reason"] == {"sample_call_limit": 1}
    assert deg["fallback_signals"] == {mr.FALLBACK_DETERMINISTIC_REVIEW: 1}

    # 其他样本的 per-sample 额度独立
    d4 = b.begin_call("sample-b", estimated_tokens=50)
    assert d4.allowed is True and d4.remaining_sample_calls == 1 and d4.remaining_total_calls == 7
    assert b.stats()["usage"]["per_sample_calls"] == {"sample-a": 2, "sample-b": 1}
    assert b.stats()["usage"]["calls_allowed"] == 3


def test_total_call_budget_limits_across_samples():
    b = make_budget(
        role=mr.REVIEW_FOCUSED, sample_max_calls=10, max_total_calls=3,
        max_total_tokens=10000, timeout_s=10.0, per_call_max_tokens=500,
    )
    for i in range(3):
        d = b.begin_call(f"s{i}", estimated_tokens=10)
        assert d.allowed is True
        assert b.record_success(f"s{i}", tokens=10, elapsed_s=0.5).ok is True
    assert b.stats()["usage"]["calls_allowed"] == 3

    d4 = b.begin_call("s4", estimated_tokens=10)
    assert d4.allowed is False and d4.reason == "total_call_limit"
    assert d4.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert d4.remaining_total_calls == 0 and d4.remaining_sample_calls == 10
    assert d4.circuit_open is False

    u = b.stats()["usage"]
    assert u["calls_allowed"] == 3 and u["calls_recorded"] == 3 and u["tokens_used"] == 30
    assert u["per_sample_calls"] == {"s0": 1, "s1": 1, "s2": 1}
    assert u["rejected_calls"] == 1
    deg = b.stats()["degradation"]
    assert deg["rejections_by_reason"] == {"total_call_limit": 1}
    assert deg["degradation_count"] == 1
    assert deg["fallback_signals"] == {mr.FALLBACK_DETERMINISTIC_REVIEW: 1}


def test_rejection_precedence_sample_then_total():
    b = make_budget(sample_max_calls=1, max_total_calls=1, max_total_tokens=1000, per_call_max_tokens=500)
    assert b.begin_call("s1", estimated_tokens=0).allowed is True
    assert b.record_success("s1", tokens=10).ok is True
    d2 = b.begin_call("s1")
    assert d2.allowed is False and d2.reason == "sample_call_limit"
    d3 = b.begin_call("s2")
    assert d3.allowed is False and d3.reason == "total_call_limit"
    deg = b.stats()["degradation"]
    assert deg["rejections_by_reason"] == {"sample_call_limit": 1, "total_call_limit": 1}
    assert deg["degradation_count"] == 2
    assert b.stats()["usage"]["calls_allowed"] == 1


def test_token_budget_and_per_call_estimate():
    b = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=10, max_total_calls=10,
        max_total_tokens=100, timeout_s=10.0, per_call_max_tokens=60,
    )
    # 预估超单次上限：拒绝且不消耗
    d_rej = b.begin_call("s1", estimated_tokens=61)
    assert d_rej.allowed is False and d_rej.reason == "per_call_token_limit"
    assert d_rej.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert d_rej.remaining_tokens == 100 and d_rej.remaining_total_calls == 10
    assert b.stats()["usage"]["per_sample_calls"] == {}

    # 预估恰为上界：允许
    d1 = b.begin_call("s1", estimated_tokens=60)
    assert d1.allowed is True and d1.remaining_tokens == 100
    o1 = b.record_success("s1", tokens=40, elapsed_s=1.0)
    assert o1.ok is True and o1.tokens_used == 40 and o1.total_budget_exceeded is False
    assert b.stats()["usage"]["tokens_remaining"] == 60

    # 预估恰好用完剩余总量：允许
    d2 = b.begin_call("s1", estimated_tokens=60)
    assert d2.allowed is True and d2.remaining_tokens == 60
    o2 = b.record_success("s1", tokens=60, elapsed_s=1.0)
    assert o2.ok is True and o2.tokens_used == 100 and o2.fallback_signal is None
    assert b.stats()["usage"]["tokens_remaining"] == 0

    # 预算耗尽：即使预估 0 也拒绝
    d3 = b.begin_call("s2", estimated_tokens=0)
    assert d3.allowed is False and d3.reason == "token_budget_exhausted"
    assert d3.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW and d3.remaining_tokens == 0

    u = b.stats()["usage"]
    assert u["calls_allowed"] == 2 and u["calls_recorded"] == 2 and u["tokens_used"] == 100
    assert u["per_sample_calls"] == {"s1": 2}
    deg = b.stats()["degradation"]
    assert deg["rejections_by_reason"] == {
        "per_call_token_limit": 1, "token_budget_exhausted": 1,
    }
    assert deg["degradation_count"] == 2 and deg["budget_exceeded_count"] == 0
    assert b.circuit_open is False


def test_begin_call_estimate_over_remaining_total_tokens_rejected():
    b = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=10, max_total_calls=10,
        max_total_tokens=100, timeout_s=10.0, per_call_max_tokens=None,
    )
    assert b.begin_call("s1", estimated_tokens=100).allowed is True
    assert b.record_success("s1", tokens=40, elapsed_s=1.0).ok is True
    d = b.begin_call("s2", estimated_tokens=61)
    assert d.allowed is False and d.reason == "token_budget_exhausted"
    assert d.remaining_tokens == 60 and d.remaining_total_calls == 9
    assert b.stats()["usage"]["per_sample_calls"] == {"s1": 1}
    d_ok = b.begin_call("s2", estimated_tokens=60)
    assert d_ok.allowed is True and d_ok.remaining_tokens == 60
    assert b.stats()["usage"]["tokens_used"] == 40
    assert b.stats()["usage"]["calls_allowed"] == 2


def test_record_success_over_per_call_token_cap_returns_fallback_not_exception():
    b = make_budget(
        role=mr.REVIEW_FOCUSED, sample_max_calls=5, max_total_calls=10,
        max_total_tokens=500, timeout_s=10.0, per_call_max_tokens=50,
        max_consecutive_failures=3,
    )
    assert b.begin_call("s1", estimated_tokens=40).allowed is True
    out = b.record_success("s1", tokens=51, elapsed_s=1.0)
    assert isinstance(out, mr.CallOutcome)
    assert out.ok is False and out.reason == "per_call_token_cap_exceeded"
    assert out.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert out.fallback == out.fallback_signal
    assert out.timed_out is False and out.circuit_opened is False and out.circuit_open is False
    assert out.total_budget_exceeded is False and out.per_call_token_cap_exceeded is True
    assert out.tokens_used == 51 and out.consecutive_failures == 1 and out.total_failures == 1
    st = b.stats()
    assert st["usage"]["tokens_used"] == 51
    assert st["usage"]["successful_calls"] == 0 and st["usage"]["failed_calls"] == 1
    assert st["usage"]["calls_recorded"] == 1 and st["usage"]["in_flight"] == 0
    assert st["degradation"]["call_token_cap_exceeded_count"] == 1
    assert st["degradation"]["budget_exceeded_count"] == 0
    assert st["degradation"]["failures_by_reason"] == {"per_call_token_cap_exceeded": 1}
    assert st["degradation"]["fallback_signals"] == {mr.FALLBACK_DETERMINISTIC_REVIEW: 1}
    assert st["degradation"]["degradation_count"] == 1


def test_record_success_over_total_token_budget_returns_fallback_and_exhausts():
    b = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=5, max_total_calls=10,
        max_total_tokens=100, timeout_s=10.0, per_call_max_tokens=80,
        max_consecutive_failures=3,
    )
    assert b.begin_call("s1", estimated_tokens=60).allowed is True
    o1 = b.record_success("s1", tokens=60, elapsed_s=1.0)
    assert o1.ok is True and o1.tokens_used == 60
    assert b.begin_call("s2", estimated_tokens=40).allowed is True
    o2 = b.record_success("s2", tokens=41, elapsed_s=1.0)
    assert o2.ok is False and o2.reason == "token_budget_exhausted"
    assert o2.total_budget_exceeded is True and o2.per_call_token_cap_exceeded is False
    assert o2.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert o2.tokens_used == 101 and o2.consecutive_failures == 1 and o2.total_failures == 1
    st = b.stats()
    assert st["usage"]["tokens_used"] == 101 and st["usage"]["tokens_remaining"] == 0
    assert st["usage"]["successful_calls"] == 1 and st["usage"]["failed_calls"] == 1
    assert st["degradation"]["budget_exceeded_count"] == 1
    assert st["degradation"]["call_token_cap_exceeded_count"] == 0
    assert st["degradation"]["failures_by_reason"] == {"token_budget_exhausted": 1}
    assert st["degradation"]["degradation_count"] == 1
    assert st["degradation"]["fallback_signals"] == {mr.FALLBACK_DETERMINISTIC_REVIEW: 1}

    # 之后任何调用都因 token 预算耗尽被拒（列入 rejections_by_reason）
    d3 = b.begin_call("s3", estimated_tokens=0)
    assert d3.allowed is False and d3.reason == "token_budget_exhausted"
    assert d3.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW
    st2 = b.stats()
    assert st2["usage"]["tokens_used"] == 101 and st2["usage"]["calls_allowed"] == 2
    assert st2["degradation"]["rejections_by_reason"] == {"token_budget_exhausted": 1}
    assert st2["degradation"]["degradation_count"] == 2


def test_timeout_paths_return_fallback_and_count_failures():
    b = make_budget(
        role=mr.PERCEPTION_PRIMARY, sample_max_calls=6, max_total_calls=12,
        max_total_tokens=1000, timeout_s=5.0, per_call_max_tokens=200,
        max_consecutive_failures=4,
    )
    # 1) 显式 record_timeout，未给 elapsed → 取 timeout_s
    assert b.begin_call("s1", estimated_tokens=10).allowed is True
    o1 = b.record_timeout("s1")
    assert o1.ok is False and o1.reason == "timeout" and o1.timed_out is True
    assert o1.fallback_signal == mr.FALLBACK_HUMAN_REVIEW_NO_FACTS
    assert o1.fallback == mr.FALLBACK_HUMAN_REVIEW_NO_FACTS
    assert o1.circuit_opened is False and o1.circuit_open is False
    assert o1.consecutive_failures == 1 and o1.total_failures == 1 and o1.tokens_used == 0
    assert b.stats()["usage"]["timed_out_calls"] == 1
    assert b.stats()["usage"]["failed_calls"] == 1

    # 2) record_success 但耗时超过 timeout_s → 仍判超时失败，token 照常计入
    assert b.begin_call("s2", estimated_tokens=10).allowed is True
    o2 = b.record_success("s2", tokens=10, elapsed_s=5.5)
    assert o2.ok is False and o2.reason == "timeout" and o2.timed_out is True
    assert o2.fallback_signal == mr.FALLBACK_HUMAN_REVIEW_NO_FACTS
    assert o2.tokens_used == 10 and o2.consecutive_failures == 2 and o2.total_failures == 2
    assert b.stats()["usage"]["successful_calls"] == 0
    assert b.stats()["usage"]["failed_calls"] == 2
    assert b.stats()["usage"]["timed_out_calls"] == 2

    # 3) record_failure 的 elapsed_s 超过 timeout_s → 即使 reason=error 也归一为 timeout
    assert b.begin_call("s3", estimated_tokens=10).allowed is True
    o3 = b.record_failure("s3", reason="provider_error", tokens=5, elapsed_s=6.0)
    assert o3.ok is False and o3.reason == "timeout" and o3.timed_out is True
    assert o3.consecutive_failures == 3 and o3.total_failures == 3 and o3.tokens_used == 15
    st = b.stats()
    assert st["degradation"]["failures_by_reason"] == {"timeout": 3}
    assert st["usage"]["timed_out_calls"] == 3
    assert st["circuit"]["open"] is False  # 3 < max_consecutive_failures=4

    # 4) elapsed == timeout_s 是允许边界（严格大于才算超时）
    b2 = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=2, max_total_calls=4,
        max_total_tokens=100, timeout_s=5.0, per_call_max_tokens=None,
    )
    assert b2.begin_call("s1").allowed is True
    ok = b2.record_success("s1", tokens=1, elapsed_s=5.0)
    assert ok.ok is True and ok.timed_out is False and ok.reason == "ok"

    # 5) record_failure(reason="timeout") 不带耗时也算超时并触发熔断
    b3 = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=2, max_total_calls=4,
        max_total_tokens=100, timeout_s=5.0, max_consecutive_failures=1,
    )
    assert b3.begin_call("s1").allowed is True
    out = b3.record_failure("s1", reason="timeout", elapsed_s=0.0)
    assert out.ok is False and out.timed_out is True and out.reason == "timeout"
    assert out.circuit_opened is True and out.circuit_open is True
    assert out.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW


def test_consecutive_failure_circuit_breaker_opens_and_blocks_calls():
    b = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=10, max_total_calls=20,
        max_total_tokens=10000, timeout_s=5.0, per_call_max_tokens=200,
        max_consecutive_failures=2,
    )
    assert b.begin_call("s1", estimated_tokens=10).allowed is True
    o1 = b.record_failure("s1", reason="provider_error", tokens=10)
    assert o1.ok is False and o1.reason == "provider_error"
    assert o1.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert o1.circuit_opened is False and o1.circuit_open is False
    assert o1.consecutive_failures == 1 and o1.total_failures == 1
    assert b.stats()["degradation"]["failures_by_reason"] == {"provider_error": 1}

    assert b.begin_call("s1", estimated_tokens=10).allowed is True
    o2 = b.record_failure("s1", reason="provider_error", tokens=10)
    assert o2.ok is False and o2.circuit_opened is True and o2.circuit_open is True
    assert o2.consecutive_failures == 2 and o2.total_failures == 2
    assert o2.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert b.stats()["circuit"] == {
        "open": True, "consecutive_failures": 2, "total_failures": 2, "open_count": 1,
    }
    assert b.circuit_open is True

    # 熔断打开后：任何样本都不再准入，也不消耗额度
    d3 = b.begin_call("s2", estimated_tokens=10)
    assert d3.allowed is False and d3.reason == "circuit_open" and d3.circuit_open is True
    assert d3.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert d3.remaining_total_calls == 18
    assert d3.remaining_tokens == 10000 - 20
    assert d3.remaining_sample_calls == 10
    u = b.stats()["usage"]
    assert u["calls_allowed"] == 2 and u["calls_recorded"] == 2
    assert u["per_sample_calls"] == {"s1": 2}
    assert u["rejected_calls"] == 1 and u["failed_calls"] == 2 and u["tokens_used"] == 20
    deg = b.stats()["degradation"]
    assert deg["degradation_count"] == 3
    assert deg["rejections_by_reason"] == {"circuit_open": 1}
    assert deg["failures_by_reason"] == {"provider_error": 2}
    assert deg["fallback_signals"] == {mr.FALLBACK_DETERMINISTIC_REVIEW: 3}

    # 持续被熔断拒绝：仍然只是结构化返回，不抛异常、不消耗额度
    d4 = b.begin_call("s1", estimated_tokens=10)
    assert d4.allowed is False and d4.reason == "circuit_open" and d4.circuit_open is True
    assert b.stats()["usage"]["calls_allowed"] == 2
    assert b.stats()["usage"]["rejected_calls"] == 2
    assert b.stats()["degradation"]["degradation_count"] == 4

    # 手动复位：只清熔断/连续失败计数，历史 total_failures / open_count 保留
    assert b.reset_circuit() is True
    assert b.reset_circuit() is False
    st2 = b.stats()
    assert st2["circuit"]["open"] is False and st2["circuit"]["consecutive_failures"] == 0
    assert st2["circuit"]["total_failures"] == 2 and st2["circuit"]["open_count"] == 1
    d5 = b.begin_call("s2", estimated_tokens=10)
    assert d5.allowed is True and d5.circuit_open is False and d5.remaining_sample_calls == 9
    o5 = b.record_success("s2", tokens=5, elapsed_s=1.0)
    assert o5.ok is True and o5.circuit_open is False and o5.consecutive_failures == 0
    assert b.stats()["degradation"]["degradation_count"] == 4


def test_success_resets_consecutive_failures_but_not_total_failures():
    b = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=10, max_total_calls=20,
        max_total_tokens=10000, timeout_s=5.0, per_call_max_tokens=200,
        max_consecutive_failures=2,
    )

    def fail(sample):
        assert b.begin_call(sample, estimated_tokens=10).allowed is True
        return b.record_failure(sample, reason="provider_error", tokens=5)

    def succeed(sample):
        assert b.begin_call(sample, estimated_tokens=10).allowed is True
        return b.record_success(sample, tokens=5, elapsed_s=1.0)

    o1 = fail("s1")
    assert o1.consecutive_failures == 1 and o1.circuit_opened is False
    o2 = succeed("s1")
    assert o2.ok is True and o2.consecutive_failures == 0 and o2.total_failures == 1
    o3 = fail("s1")
    assert o3.consecutive_failures == 1 and o3.total_failures == 2
    assert o3.circuit_opened is False and o3.circuit_open is False
    assert b.begin_call("s1", estimated_tokens=10).allowed is True
    st = b.stats()
    assert st["circuit"] == {
        "open": False, "consecutive_failures": 1, "total_failures": 2, "open_count": 0,
    }
    assert st["usage"]["successful_calls"] == 1 and st["usage"]["failed_calls"] == 2


def test_total_failure_breaker():
    b = make_budget(
        role=mr.REVIEW_FOCUSED, sample_max_calls=10, max_total_calls=20,
        max_total_tokens=10000, timeout_s=5.0, per_call_max_tokens=200,
        max_consecutive_failures=5, max_total_failures=2,
    )
    assert b.begin_call("s1", estimated_tokens=10).allowed is True
    o1 = b.record_failure("s1", reason="provider_error", tokens=5)
    assert o1.circuit_opened is False and o1.total_failures == 1 and o1.consecutive_failures == 1

    assert b.begin_call("s1", estimated_tokens=10).allowed is True
    o2 = b.record_success("s1", tokens=5, elapsed_s=1.0)
    assert o2.ok is True and o2.consecutive_failures == 0 and o2.total_failures == 1

    assert b.begin_call("s2", estimated_tokens=10).allowed is True
    o3 = b.record_failure("s2", reason="provider_error", tokens=5)
    assert o3.consecutive_failures == 1 and o3.total_failures == 2
    assert o3.circuit_opened is True and o3.circuit_open is True
    st = b.stats()
    assert st["circuit"] == {
        "open": True, "consecutive_failures": 1, "total_failures": 2, "open_count": 1,
    }
    assert st["limits"]["max_total_failures"] == 2
    d = b.begin_call("s3", estimated_tokens=10)
    assert d.allowed is False and d.reason == "circuit_open"
    assert d.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW


@pytest.mark.parametrize("role,expected", [
    (mr.REVIEW_SECONDARY, mr.FALLBACK_DETERMINISTIC_REVIEW),
    (mr.REVIEW_FOCUSED, mr.FALLBACK_DETERMINISTIC_REVIEW),
    (mr.PERCEPTION_PRIMARY, mr.FALLBACK_HUMAN_REVIEW_NO_FACTS),
    ("orchestrator", mr.FALLBACK_HUMAN_REVIEW),
    ("", mr.FALLBACK_HUMAN_REVIEW),
])
def test_call_budget_degrade_signals_are_deterministic(role, expected):
    b = make_budget(
        role=role, sample_max_calls=1, max_total_calls=1, max_total_tokens=100,
        timeout_s=5.0, per_call_max_tokens=50, max_consecutive_failures=5,
    )
    assert b.fallback_target == expected
    # 失败回执
    assert b.begin_call("s1", estimated_tokens=10).allowed is True
    out = b.record_failure("s1", reason="provider_error", tokens=5)
    assert out.ok is False and out.fallback_signal == expected and out.fallback == expected
    assert b.fallback_signals == {expected: 1}
    # 超限拒绝：s1 的 per-sample 限额先触发
    d1 = b.begin_call("s1", estimated_tokens=10)
    assert d1.allowed is False and d1.reason == "sample_call_limit"
    assert d1.fallback_signal == expected and d1.fallback == expected
    # 其他样本：总调用限额触发
    d2 = b.begin_call("s2", estimated_tokens=10)
    assert d2.allowed is False and d2.reason == "total_call_limit"
    assert d2.fallback_signal == expected and d2.fallback == expected
    st = b.stats()
    assert st["degradation"]["fallback_target"] == expected
    assert st["degradation"]["fallback_signals"] == {expected: 3}
    assert st["degradation"]["rejections_by_reason"] == {
        "sample_call_limit": 1, "total_call_limit": 1,
    }
    assert st["degradation"]["degradation_count"] == 3


def test_decision_and_outcome_to_dict_shapes():
    b = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=1, max_total_calls=5,
        max_total_tokens=100, timeout_s=5.0, per_call_max_tokens=50,
    )
    d = b.begin_call("s1", estimated_tokens=10)
    dd = d.to_dict()
    assert set(dd) == {
        "allowed", "reason", "role", "sample_id", "fallback",
        "remaining_sample_calls", "remaining_total_calls", "remaining_tokens", "circuit_open",
        "reservation_id",
    }
    assert dd["allowed"] is True and dd["reason"] == "allowed" and dd["fallback"] is None
    assert dd["role"] == mr.REVIEW_SECONDARY and dd["sample_id"] == "s1"
    json.dumps(dd)

    ok = b.record_success("s1", tokens=10, elapsed_s=1.0, reservation_id=dd["reservation_id"])
    okd = ok.to_dict()
    assert set(okd) == {
        "ok", "reason", "role", "sample_id", "timed_out", "fallback", "circuit_opened",
        "circuit_open", "consecutive_failures", "total_failures", "tokens_used",
        "total_budget_exceeded", "per_call_token_cap_exceeded",
    }
    assert okd["ok"] is True and okd["fallback"] is None and okd["reason"] == "ok"
    json.dumps(okd)

    rej = b.begin_call("s1", estimated_tokens=10)
    assert rej.to_dict()["fallback"] == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert rej.to_dict()["reason"] == "sample_call_limit"

    assert b.begin_call("s2", estimated_tokens=10).allowed is True
    bad = b.record_failure("s2", reason="provider_error", tokens=5)
    bd = bad.to_dict()
    assert set(bd) == set(okd)
    assert bd["ok"] is False and bd["reason"] == "provider_error"
    assert bd["fallback"] == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert bad.fallback == bad.fallback_signal == mr.FALLBACK_DETERMINISTIC_REVIEW
    json.dumps(bd)


def test_in_flight_tracks_admitted_calls_until_receipt():
    b = make_budget(sample_max_calls=5, max_total_calls=10, max_total_tokens=1000, per_call_max_tokens=None)
    d1 = b.begin_call("s1")
    d2 = b.begin_call("s1")
    assert d1.allowed is True and d2.allowed is True
    assert b.stats()["usage"]["in_flight"] == 2
    assert b.record_success("s1", tokens=1, elapsed_s=0.1).ok is True
    assert b.stats()["usage"]["in_flight"] == 1
    assert b.record_timeout("s1").ok is False
    assert b.stats()["usage"]["in_flight"] == 0
    # 上一步仍 allowed（s1 已用 2 次 < 5）；重新用真实超限场景校验“被拒的调用不增加 in_flight”。
    b2 = make_budget(sample_max_calls=2, max_total_calls=10, max_total_tokens=1000, per_call_max_tokens=None)
    assert b2.begin_call("s1").allowed is True
    assert b2.begin_call("s1").allowed is True
    assert b2.stats()["usage"]["in_flight"] == 2
    denied = b2.begin_call("s1")
    assert denied.allowed is False
    assert b2.stats()["usage"]["in_flight"] == 2


def test_malformed_budget_call_arguments_raise_value_error():
    b = make_budget()
    for bad_sample in ("", "  ", None, 5):
        with pytest.raises(ValueError):
            b.begin_call(bad_sample)
    for bad_estimate in (-1, True, 1.5, "10"):
        with pytest.raises(ValueError):
            b.begin_call("s1", estimated_tokens=bad_estimate)
    for bad_tokens in (-1, True, 1.5, "5"):
        with pytest.raises(ValueError):
            b.record_success("s1", tokens=bad_tokens)
    for bad_elapsed in (-0.1, float("nan"), float("inf"), True, "1"):
        with pytest.raises(ValueError):
            b.record_success("s1", tokens=0, elapsed_s=bad_elapsed)
    for bad_tokens in (-1, True):
        with pytest.raises(ValueError):
            b.record_failure("s1", tokens=bad_tokens)
    with pytest.raises(ValueError):
        b.record_failure("s1", reason=123)
    with pytest.raises(ValueError):
        b.record_timeout("", elapsed_s=1.0)
    with pytest.raises(ValueError):
        b.record_timeout("s1", elapsed_s=-1)
    with pytest.raises(ValueError):
        b.record_timeout("s1", tokens=-1)
    st = b.stats()
    assert st["events_total"] == 0
    assert st["usage"]["calls_allowed"] == 0 and st["usage"]["calls_recorded"] == 0
    assert st["usage"]["tokens_used"] == 0 and st["usage"]["in_flight"] == 0


def test_governance_mixed_run_audit_statistics():
    b = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=3, max_total_calls=8,
        max_total_tokens=300, timeout_s=5.0, per_call_max_tokens=80,
        max_consecutive_failures=2,
    )
    outcomes = []

    d = b.begin_call("s1", estimated_tokens=50)
    assert d.allowed is True
    outcomes.append(b.record_success("s1", tokens=50, elapsed_s=1.0))

    d = b.begin_call("s1", estimated_tokens=50)
    assert d.allowed is True
    outcomes.append(b.record_timeout("s1", elapsed_s=6.0))

    d = b.begin_call("s1", estimated_tokens=50)
    assert d.allowed is True
    outcomes.append(b.record_success("s1", tokens=50, elapsed_s=1.0))

    d = b.begin_call("s1", estimated_tokens=50)
    assert d.allowed is False and d.reason == "sample_call_limit"

    d = b.begin_call("s2", estimated_tokens=35)
    assert d.allowed is True
    outcomes.append(b.record_success("s2", tokens=35, elapsed_s=1.0))

    d = b.begin_call("s2", estimated_tokens=5)
    assert d.allowed is True
    outcomes.append(b.record_failure("s2", reason="provider_error", tokens=5))

    d = b.begin_call("s2", estimated_tokens=5)
    assert d.allowed is True
    outcomes.append(b.record_failure("s2", reason="provider_error", tokens=5))

    d = b.begin_call("s3", estimated_tokens=10)
    assert d.allowed is False and d.reason == "circuit_open"
    assert b.circuit_open is True

    assert b.reset_circuit() is True

    d = b.begin_call("s3", estimated_tokens=60)
    assert d.allowed is True
    outcomes.append(b.record_success("s3", tokens=60, elapsed_s=2.0))

    d = b.begin_call("s3", estimated_tokens=70)
    assert d.allowed is True and d.remaining_total_calls == 0
    outcomes.append(b.record_success("s3", tokens=70, elapsed_s=2.0))

    d = b.begin_call("s4", estimated_tokens=0)
    assert d.allowed is False and d.reason == "total_call_limit"

    # 超限路径全部返回结构化对象，不抛异常
    assert all(isinstance(o, mr.CallOutcome) for o in outcomes)
    assert [o.ok for o in outcomes] == [True, False, True, True, False, False, True, True]
    assert [o.reason for o in outcomes] == [
        "ok", "timeout", "ok", "ok", "provider_error", "provider_error", "ok", "ok",
    ]
    assert [o.fallback_signal for o in outcomes] == [
        None, mr.FALLBACK_DETERMINISTIC_REVIEW, None, None,
        mr.FALLBACK_DETERMINISTIC_REVIEW, mr.FALLBACK_DETERMINISTIC_REVIEW, None, None,
    ]

    st = b.stats()
    assert st["role"] == mr.REVIEW_SECONDARY
    assert st["limits"] == {
        "sample_max_calls": 3, "max_total_calls": 8, "max_total_tokens": 300,
        "timeout_s": 5.0, "per_call_max_tokens": 80,
        "max_consecutive_failures": 2, "max_total_failures": None,
    }
    assert st["usage"] == {
        "calls_allowed": 8, "calls_recorded": 8, "successful_calls": 5, "failed_calls": 3,
        "timed_out_calls": 1, "rejected_calls": 3, "tokens_used": 275,
        "tokens_remaining": 25, "per_sample_calls": {"s1": 3, "s2": 3, "s3": 2},
        "in_flight": 0,
    }
    assert st["circuit"] == {
        "open": False, "consecutive_failures": 0, "total_failures": 3, "open_count": 1,
    }
    assert st["degradation"] == {
        "degradation_count": 6, "budget_exceeded_count": 0, "call_token_cap_exceeded_count": 0,
        "rejections_by_reason": {"sample_call_limit": 1, "circuit_open": 1, "total_call_limit": 1},
        "failures_by_reason": {"timeout": 1, "provider_error": 2},
        "fallback_signals": {mr.FALLBACK_DETERMINISTIC_REVIEW: 6},
        "fallback_target": mr.FALLBACK_DETERMINISTIC_REVIEW,
    }
    assert st["events_total"] == 21 and st["events_dropped"] == 0
    assert json.loads(json.dumps(st)) == st

    audit = b.audit_fragment()
    assert audit["schema"] == mr.CALL_AUDIT_SCHEMA
    assert audit["role"] == mr.REVIEW_SECONDARY
    assert audit["fallback_target"] == mr.FALLBACK_DETERMINISTIC_REVIEW
    assert audit["limits"] == st["limits"] and audit["usage"] == st["usage"]
    assert audit["circuit"] == st["circuit"] and audit["degradation"] == st["degradation"]
    assert audit["events_total"] == 21 and audit["events_dropped"] == 0
    assert len(audit["events"]) == 21
    assert [e["seq"] for e in audit["events"]] == list(range(1, 22))
    names = [e["event"] for e in audit["events"]]
    assert names.count("call_allowed") == 8
    assert names.count("call_success") == 5
    assert names.count("call_failure") == 3
    assert names.count("circuit_opened") == 1
    assert names.count("circuit_reset") == 1
    assert names.count("call_rejected") == 3
    assert json.loads(json.dumps(audit)) == audit

    no_events = b.audit_fragment(include_events=False)
    assert no_events["events"] == []
    assert no_events["usage"] == st["usage"] and no_events["degradation"] == st["degradation"]
    assert b.snapshot() == st


def test_audit_events_are_bounded_and_dropped_counted():
    b = make_budget(
        role=mr.REVIEW_SECONDARY, sample_max_calls=200, max_total_calls=200,
        max_total_tokens=1_000_000, timeout_s=10.0, per_call_max_tokens=None,
        max_consecutive_failures=50,
    )
    for i in range(150):
        sample = f"s{i % 5}"
        d = b.begin_call(sample, estimated_tokens=1)
        assert d.allowed is True
        o = b.record_success(sample, tokens=0, elapsed_s=0.1)
        assert o.ok is True
    st = b.stats()
    assert st["usage"]["calls_allowed"] == 150 and st["usage"]["calls_recorded"] == 150
    assert st["usage"]["successful_calls"] == 150 and st["usage"]["tokens_used"] == 0
    assert st["events_total"] == 300
    assert st["events_dropped"] == 300 - mr.MAX_AUDIT_EVENTS
    assert mr.MAX_AUDIT_EVENTS == 256

    audit = b.audit_fragment()
    assert len(audit["events"]) == mr.MAX_AUDIT_EVENTS
    assert audit["events_total"] == 300 and audit["events_dropped"] == 44
    assert audit["events"][0]["seq"] == 45 and audit["events"][-1]["seq"] == 300
    assert [e["seq"] for e in audit["events"]] == list(range(45, 301))
    assert b.audit_fragment(include_events=False)["events"] == []
    json.dumps(audit)
