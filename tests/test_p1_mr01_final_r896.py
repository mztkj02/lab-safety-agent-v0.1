"""P1 MR-01 最终收尾回归：perception.primary 边界 + 独立性理由不变量 + 异常 fail-open。

设计决定（写死为测试）：
- 默认（无 agents.roles）不构造任何 runtime、不调用模型。
- perception.primary 是主感知角色，不是 shadow reviewer；启用它（单独或与 review.secondary）
  一律在启动时报 ModelRoleConfigError，不构造 runtime、不发模型调用。
- 角色元数据 five-factor distinct 只能说明“配置上独立”，不能替代 primary 真正执行：
  builder 拒绝 primary enabled 时，运行时不得据此宣称独立。
- 运行时 `_independence` 只有在 primary 实际已接（当前恒 False）且 reasons 非空时才可 True；
  同源/缺元数据的 false 必须带非空 reasons。
- review.secondary 的 shadow 调用抛异常/失败不能拖垮主链，且不修改原 finding。
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dispatcher_llm_r884 as dl  # noqa: E402
import model_roles as mr  # noqa: E402
from models import RiskFinding  # noqa: E402

PRIMARY_KEY_ENV = "MR01F_PRIMARY_KEY"
REVIEW_KEY_ENV = "MR01F_REVIEW_KEY"
FAKE_KEY = "mr01-final-fake-key-not-real"


def _primary_entry(**overrides):
    entry = {
        "role": "perception.primary", "enabled": True, "provider": "vendor-primary",
        "base_url": "https://primary.example.invalid/v1", "model": "primary-vl",
        "model_family": "family-primary", "credential_ref": f"env:{PRIMARY_KEY_ENV}",
        "timeout_s": 5, "max_calls": 2, "max_tokens": 256,
        "budget": {"max_calls": 2, "max_tokens": 1000},
        "independence_group": "group-primary",
    }
    entry.update(overrides)
    return entry


def _secondary_entry(**overrides):
    entry = {
        "role": "review.secondary", "enabled": True, "provider": "vendor-review",
        "base_url": "https://review.example.invalid/v1", "model": "review-vl",
        "model_family": "family-review", "credential_ref": f"env:{REVIEW_KEY_ENV}",
        "timeout_s": 5, "max_calls": 2, "max_tokens": 256,
        "budget": {"max_calls": 2, "max_tokens": 1000},
        "independence_group": "group-review",
    }
    entry.update(overrides)
    return entry


def _strategy(entries):
    return {"version": "mr01-final-test", "agents": {"roles": list(entries)}}


def _env():
    return {PRIMARY_KEY_ENV: FAKE_KEY, REVIEW_KEY_ENV: FAKE_KEY}


def _uncertain():
    return RiskFinding(
        risk_type="spill_or_obstruction", severity="medium",
        evidence="地面有不明液体，仅单帧可见，证据边界待确认", confidence=0.4,
        status="uncertain", uncertainty="仅单帧，分辨率低", location="地面",
    )


class _RaisingBackend:
    name = "fake:boom"
    model = "review-vl"

    def __init__(self):
        self.calls = 0

    def call_vision(self, *args, **kwargs):
        self.calls += 1
        raise RuntimeError("mr01-final simulated backend exception")


class _FakeRegistry:
    def __init__(self, role_config, report):
        self.role_config = role_config
        self.report = report

    def __getitem__(self, key):
        assert key == mr.REVIEW_SECONDARY
        return self.role_config

    def independence_report(self):
        return self.report


def test_mr01_final_default_off_never_constructs_runtime(monkeypatch):
    made = []

    class BoomRuntime:
        def __init__(self, *args, **kwargs):
            made.append("constructed")
            raise AssertionError("默认 off 不应构造 SecondaryReviewRuntime")

    monkeypatch.setattr(dl, "SecondaryReviewRuntime", BoomRuntime)
    assert dl.build_model_role_runtime({"version": "t"}, env={}) is None
    assert dl.build_model_role_runtime({"version": "t", "agents": {}}, env={}) is None
    assert dl.build_model_role_runtime({"version": "t", "agents": {"roles": []}}, env={}) is None
    assert made == []


@pytest.mark.parametrize("entries", [
    [_primary_entry()],
    [_primary_entry(), _secondary_entry()],
])
def test_mr01_final_enabled_primary_is_rejected_before_runtime_or_backend(
    entries, monkeypatch,
):
    constructed = []
    monkeypatch.setattr(
        dl, "SecondaryReviewRuntime",
        lambda *a, **k: constructed.append("constructed") or object(),
    )
    with pytest.raises(dl.ModelRoleConfigError) as exc_info:
        dl.build_model_role_runtime(_strategy(entries), env=_env())
    text = str(exc_info.value)
    assert "perception.primary" in text
    assert "尚未接入" in text
    assert "review.secondary" in text and "shadow" in text
    assert "独立" in text
    assert "不能当 shadow reviewer" in text
    assert constructed == []


def test_mr01_final_metadata_independence_is_not_usable_while_primary_unwired():
    """五个 independence 因子全不同只是配置元数据；未执行 primary 时不能拿来宣称独立。"""
    registry = mr.load_role_config(_strategy([_primary_entry(), _secondary_entry()]))
    assert registry.errors == []
    sec = registry.independence_report()["reviews"]["review.secondary"]
    assert sec["independent"] is True
    assert sec["independent_evidence_allowed"] is True
    assert sec["reasons"] and all(str(r).strip() for r in sec["reasons"])
    assert sec["reasons"] == [f"distinct_{f}" for f in mr.INDEPENDENCE_FACTORS]

    # builder 必须拒绝 primary enabled，所以在生产入口根本拿不到声称 allowed 的 runtime。
    with pytest.raises(dl.ModelRoleConfigError):
        dl.build_model_role_runtime(
            _strategy([_primary_entry(), _secondary_entry()]), env=_env(),
        )


def test_mr01_final_runtime_independence_false_with_nonempty_reasons_without_primary():
    registry = mr.load_role_config(_strategy([_secondary_entry()]))
    runtime = dl.SecondaryReviewRuntime(registry, env=_env())
    assert runtime._primary_source_wired is False
    ind = runtime._independence()
    assert ind["independent"] is False
    assert ind["reasons"] and all(isinstance(r, str) and r.strip() for r in ind["reasons"])
    assert any("primary" in reason for reason in ind["reasons"])
    assert "primary_role_not_wired_or_not_enabled" in ind["reasons"]
    # 元数据层面即便独立（假设有独立 primary 元数据），未接 primary 也不能 true。
    registry2 = mr.load_role_config(_strategy([_primary_entry(), _secondary_entry()]))
    runtime2 = dl.SecondaryReviewRuntime(registry2, env=_env())
    ind2 = runtime2._independence()
    assert ind2["independent"] is False
    assert ind2["reasons"]
    assert "primary_role_not_wired_or_not_enabled" in ind2["reasons"]


def test_mr01_final_independence_true_requires_nonempty_reasons_and_wired_primary_source():
    registry = mr.load_role_config(_strategy([_secondary_entry()]))
    runtime = dl.SecondaryReviewRuntime(registry, env=_env())
    role_config = registry[mr.REVIEW_SECONDARY]

    def _report(*, allowed, reasons):
        return {"reviews": {"review.secondary": {
            "independent": allowed, "independent_evidence_allowed": allowed, "reasons": list(reasons),
        }}}

    # 主感知未接（当前恒 False）：即使 report 声称 allowed 也降为 False 并补理由。
    runtime.registry = _FakeRegistry(role_config, _report(
        allowed=True, reasons=["distinct_provider", "distinct_endpoint_host"],
    ))
    ind = runtime._independence()
    assert ind["independent"] is False
    assert "primary_role_not_wired_or_not_enabled" in ind["reasons"]

    # 单测守卫：只有“primary 已真正执行 + reasons 非空”才允许 true（当前没有代码路径置 True）。
    runtime._primary_source_wired = True
    runtime.registry = _FakeRegistry(role_config, _report(
        allowed=True, reasons=["distinct_provider", "distinct_endpoint_host"],
    ))
    ind = runtime._independence()
    assert ind["independent"] is True
    assert ind["reasons"] == ["distinct_provider", "distinct_endpoint_host"]

    runtime.registry = _FakeRegistry(role_config, _report(allowed=True, reasons=[]))
    ind = runtime._independence()
    assert ind["independent"] is False
    assert "independence_reasons_missing" in ind["reasons"]

    runtime.registry = _FakeRegistry(role_config, _report(allowed=False, reasons=[]))
    ind = runtime._independence()
    assert ind["independent"] is False
    assert "independence_not_established" in ind["reasons"]


def test_mr01_final_shadow_backend_exception_fails_open_without_changing_finding(tmp_path):
    runtime = dl.build_model_role_runtime(_strategy([_secondary_entry()]), env=_env())
    backend = _RaisingBackend()
    runtime._backend = backend
    finding = _uncertain()
    before = copy.deepcopy(finding.to_dict())
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"fake-image-bytes")

    audit = runtime.review("sample-1", [finding], [image])

    assert backend.calls == 1
    assert audit["wired"] is True and audit["mode"] == "shadow_only"
    assert audit["applied"] is False
    assert audit["call"]["attempted"] is True and audit["call"]["ok"] is False
    assert audit["outcome"]["ok"] is False and audit["outcome"]["reason"] == "unknown"
    assert audit["evaluation"]["applied_to_report"] is False
    assert audit.get("skipped") == "budget_outcome_failed"
    assert runtime.budget.calls_recorded == 1
    assert runtime.budget.failed_calls == 1
    assert finding.to_dict() == before
    assert "second_opinion" not in (finding.arbitration or {})
