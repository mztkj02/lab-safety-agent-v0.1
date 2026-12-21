"""r896 MR-01 回归：model_roles 的 review.secondary 真正接入 shadow 执行 + CallBudget。

覆盖：
- 默认无 agents.roles → runtime None（默认行为零变化）；
- review.secondary enabled 但凭据引用不可解析 / 配置有错 / 启用了未接线角色 → 启动报 ModelRoleConfigError；
- enabled review.secondary → 真调 fake backend + CallBudget.begin_call/record_success；
- 只对 should_trigger 命中的 finding 发问，且 shadow 结果不修改原 finding；
- 总调用预算耗尽后不再发第二次调用；
- pipeline.analyze 会把 model_roles 审计写进 report.config["model_roles"]。

不联网：所有 backend 都是 fake/scripted；不打印任何真实 key。
"""

from __future__ import annotations

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dispatcher_llm_r884 as dl  # noqa: E402
from models import RiskFinding  # noqa: E402

FAKE_KEY = "mr01-fake-key-not-real"
KEY_ENV = "MR01_REVIEW_KEY"
KEY_REF = f"env:{KEY_ENV}"


def _role_entry(role: str = "review.secondary", **overrides):
    entry = {
        "role": role,
        "enabled": True,
        "provider": "openai",
        "base_url": "https://review-b.example.invalid/v1",
        "model": "review-b-vl",
        "model_family": "review-family-b",
        "credential_ref": KEY_REF,
        "timeout_s": 5,
        "max_calls": 2,
        "max_tokens": 256,
        "budget": {"max_calls": 2, "max_tokens": 1000},
        "independence_group": "review-group-b",
    }
    entry.update(overrides)
    return entry


def _strategy(entries):
    return {"version": "mr01-test", "agents": {"roles": list(entries)}}


def _uncertain(risk_type: str = "spill_or_obstruction") -> RiskFinding:
    return RiskFinding(
        risk_type=risk_type,
        severity="medium",
        evidence="地面有不明液体，仅单帧可见，证据边界待确认",
        confidence=0.4,
        status="uncertain",
        uncertainty="仅单帧，分辨率低",
        location="地面",
    )


def _confirmed() -> RiskFinding:
    return RiskFinding(
        risk_type="ppe_missing",
        severity="high",
        evidence="实验人员未佩戴护目镜，可见证据充分",
        confidence=0.9,
        status="confirmed",
        location="面部",
    )


class FakeBackend:
    def __init__(self, answers=None, *, ok=True, usage=None, latency_s=0.05):
        self.answers = answers if answers is not None else [
            {"verdict": "downgrade", "reason": "单帧证据不足"},
        ]
        self.ok = ok
        self.usage = usage if usage is not None else {
            "prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30,
        }
        self.latency_s = latency_s
        self.calls = []
        self.name = "fake:review"
        self.model = "review-b-vl"

    def call_vision(self, image, prompt, max_tokens=None, expect_json=False):
        self.calls.append({"image": image, "prompt": prompt, "max_tokens": max_tokens,
                           "expect_json": expect_json})
        if not self.ok:
            return {"ok": False, "error_kind": "timeout", "error": "fake timeout",
                    "latency_s": self.latency_s, "usage": self.usage,
                    "backend": self.name, "model": self.model, "data": None}
        data = {"answers": self.answers}
        return {
            "ok": True, "text": json.dumps(data, ensure_ascii=False), "data": data,
            "backend": self.name, "kind": "api", "model": self.model,
            "latency_s": self.latency_s, "usage": self.usage,
            "error_kind": None, "error_kind_zh": "", "error": None,
        }


def test_default_strategy_carries_no_enabled_role_runtime():
    assert dl.build_model_role_runtime({"version": "t"}, env={}) is None
    assert dl.build_model_role_runtime({"version": "t", "agents": {}}, env={}) is None
    assert dl.build_model_role_runtime({"version": "t", "agents": {"roles": []}}, env={}) is None


def test_current_default_strategy_has_no_role_runtime(project_root):
    strategy = json.loads(
        (project_root / "configs" / "strategy_current.json").read_text(encoding="utf-8")
    )
    assert dl.build_model_role_runtime(strategy, env={}) is None


def test_resolve_role_credential_supports_plain_name_and_env_prefix():
    env = {"SOME_REVIEW_KEY": "fake-value-not-real"}
    assert dl.resolve_role_credential("SOME_REVIEW_KEY", env=env) == "fake-value-not-real"
    assert dl.resolve_role_credential("env:SOME_REVIEW_KEY", env=env) == "fake-value-not-real"
    assert dl.resolve_role_credential("env:NOT_SET", env=env) == ""
    assert dl.resolve_role_credential("", env=env) == ""
    assert dl.resolve_role_credential(None, env=env) == ""


def test_enabled_secondary_builds_runtime_and_budget():
    runtime = dl.build_model_role_runtime(_strategy([_role_entry()]), env={KEY_ENV: FAKE_KEY})
    assert isinstance(runtime, dl.SecondaryReviewRuntime)
    assert runtime.role_config.role == "review.secondary"
    assert runtime.budget.role == "review.secondary"
    assert runtime.budget.max_total_calls == 2
    assert runtime.budget.calls_allowed == 0 and runtime.budget.calls_recorded == 0


def test_enabled_secondary_missing_credential_is_loud_not_silent():
    with pytest.raises(dl.ModelRoleConfigError) as exc_info:
        dl.build_model_role_runtime(_strategy([_role_entry()]), env={})
    text = str(exc_info.value)
    assert "credential_unavailable" in text or "credential" in text.lower()
    assert FAKE_KEY not in text


def test_enabled_secondary_invalid_config_is_loud_not_silent():
    with pytest.raises(dl.ModelRoleConfigError) as exc_info:
        dl.build_model_role_runtime(
            _strategy([_role_entry(max_calls=0)]), env={KEY_ENV: FAKE_KEY},
        )
    assert "invalid" in str(exc_info.value).lower() or "配置无效" in str(exc_info.value)


def test_enabled_unwired_role_is_loud_not_silent():
    primary = _role_entry(role="perception.primary", provider="vendor-primary",
                          base_url="https://primary.example.invalid/v1", model="primary-vl",
                          model_family="family-primary", credential_ref=KEY_REF,
                          independence_group="group-primary")
    with pytest.raises(dl.ModelRoleConfigError) as exc_info:
        dl.build_model_role_runtime(_strategy([primary]), env={KEY_ENV: FAKE_KEY})
    assert "perception.primary" in str(exc_info.value)
    assert "尚未接入" in str(exc_info.value)


def test_review_secondary_shadow_calls_llm_and_budget_without_changing_findings(tmp_path):
    runtime = dl.build_model_role_runtime(_strategy([_role_entry()]), env={KEY_ENV: FAKE_KEY})
    fake = FakeBackend()
    runtime._backend = fake
    uncertain = _uncertain()
    confirmed = _confirmed()
    before_uncertain = copy.deepcopy(uncertain.to_dict())
    before_confirmed = copy.deepcopy(confirmed.to_dict())
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"fake-image-bytes")

    audit = runtime.review("sample-1", [uncertain, confirmed], [image])

    assert len(fake.calls) == 1
    call = fake.calls[0]
    assert call["image"] == str(image)
    assert "spill_or_obstruction" in call["prompt"]
    assert "ppe_missing" not in call["prompt"]  # confirmed 不触发
    assert call["expect_json"] is True and call["max_tokens"] == 256

    assert audit["wired"] is True and audit["mode"] == "shadow_only" and audit["applied"] is False
    assert audit["candidate_count"] == 2 and audit["triggered"] == 1
    assert audit["call"]["attempted"] is True and audit["call"]["ok"] is True
    assert audit["call"]["tokens"] == 30
    assert audit["outcome"]["ok"] is True
    assert audit["evaluation"]["counts"]["triggered"] == 1
    assert audit["evaluation"]["applied_to_report"] is False
    assert audit["independence"]["independent"] is False

    # CallBudget 真记账
    assert runtime.budget.calls_allowed == 1
    assert runtime.budget.calls_recorded == 1
    assert runtime.budget.tokens_used == 30

    # shadow：原 finding 一个字段都不改
    assert uncertain.to_dict() == before_uncertain
    assert confirmed.to_dict() == before_confirmed
    assert "second_opinion" not in (uncertain.arbitration or {})


def test_budget_exhaustion_prevents_second_llm_call(tmp_path):
    entry = _role_entry(budget={"max_calls": 1, "max_tokens": 1000}, max_calls=2)
    runtime = dl.build_model_role_runtime(_strategy([entry]), env={KEY_ENV: FAKE_KEY})
    fake = FakeBackend()
    runtime._backend = fake
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"fake")

    first = runtime.review("sample-1", [_uncertain()], [image])
    assert first["outcome"]["ok"] is True
    second = runtime.review("sample-1", [_uncertain()], [image])

    assert len(fake.calls) == 1
    assert second["decision"]["allowed"] is False
    assert second["skipped"] == "budget_denied"
    assert second["fallback_signal"]
    assert second.get("call") is None
    assert runtime.budget.calls_recorded == 1


def test_no_triggered_findings_makes_no_llm_call(tmp_path):
    runtime = dl.build_model_role_runtime(_strategy([_role_entry()]), env={KEY_ENV: FAKE_KEY})
    fake = FakeBackend()
    runtime._backend = fake
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"fake")

    audit = runtime.review("sample-1", [_confirmed()], [image])
    assert fake.calls == []
    assert audit["triggered"] == 0
    assert audit["skipped"] == "no_triggered_findings"
    assert runtime.budget.calls_allowed == 0


def test_pipeline_analyze_attaches_model_role_audit_without_applying(project_root, tmp_path, monkeypatch):
    from pipeline import SafetyAnalysisPipeline

    strategy = json.loads((project_root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    strategy.setdefault("agents", {})["roles"] = [_role_entry()]
    strategy_path = tmp_path / "strategy_with_roles.json"
    strategy_path.write_text(json.dumps(strategy, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv(KEY_ENV, FAKE_KEY)

    sample = tmp_path / "role_case.png"
    shutil.copyfile(project_root / "data" / "dev" / "ppe_example.jpg", sample)
    pipeline = SafetyAnalysisPipeline(project_root, strategy_path, force_mock=True)
    assert isinstance(pipeline.model_role_runtime, dl.SecondaryReviewRuntime)

    fake = FakeBackend()
    pipeline.model_role_runtime._backend = fake
    finding = _uncertain()
    monkeypatch.setattr(pipeline, "_recognize_frame_items", lambda image_path: ([], "", []))
    monkeypatch.setattr(pipeline, "_analyze_frame", lambda *a, **k: ([finding], []))

    report = pipeline.analyze(sample, "chemistry_lab", tmp_path / "out")

    audit = report.config.get("model_roles")
    assert audit and audit["role"] == "review.secondary"
    assert audit["wired"] is True and audit["mode"] == "shadow_only" and audit["applied"] is False
    assert audit["triggered"] == 1
    assert len(fake.calls) == 1
    assert pipeline.model_role_runtime.budget.calls_recorded == 1
    assert pipeline.model_role_runtime.budget.tokens_used == 30
    assert report.model_calls == 1  # 主 mock 没调用，secondary shadow 真调 1 次计入 model_calls
    # apply=shadow：报告 finding 仍是原样（不是 evaluation 中降级后的副本）
    matched = [f for f in report.findings if f.risk_type == "spill_or_obstruction"]
    assert matched and matched[0].status == "uncertain" and matched[0].confidence == 0.4
    assert "second_opinion" not in (matched[0].arbitration or {})
