"""r896 SO-03: verified existing review.secondary -> second_opinion_review shadow wiring.

No new wiring is added here: audit-model's MR-01 already added the explicit
default-off ``strategy.agents.roles[review.secondary]`` switch and the single
shadow-only evaluation call. These end-to-end tests pin the three required
properties from the SO-03 handoff (off => no call, on => shadow only, error =>
main pipeline survives).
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
import second_opinion_review as sor  # noqa: E402
from models import RiskFinding  # noqa: E402

FAKE_KEY = "so03-fake-key-not-real"
KEY_ENV = "SO03_REVIEW_KEY"
KEY_REF = f"env:{KEY_ENV}"


def _role_entry(**overrides):
    entry = {
        "role": "review.secondary", "enabled": True, "provider": "openai",
        "base_url": "https://review-b.example.invalid/v1", "model": "review-b-vl",
        "model_family": "review-family-b", "credential_ref": KEY_REF, "timeout_s": 5,
        "max_calls": 2, "max_tokens": 256, "budget": {"max_calls": 2, "max_tokens": 1000},
        "independence_group": "review-group-b",
    }
    entry.update(overrides)
    return entry


def _uncertain():
    return RiskFinding(
        risk_type="spill_or_obstruction", severity="medium",
        evidence="地面有不明液体，仅单帧可见，证据边界待确认", confidence=0.4,
        status="uncertain", uncertainty="仅单帧，分辨率低", location="地面",
    )


class FakeBackend:
    def __init__(self):
        self.calls = []
        self.name = "fake:review"
        self.model = "review-b-vl"

    def call_vision(self, image, prompt, max_tokens=None, expect_json=False):
        self.calls.append({"image": image, "prompt": prompt})
        data = {"answers": [{"verdict": "downgrade", "reason": "单帧证据不足"}]}
        return {
            "ok": True, "text": json.dumps(data, ensure_ascii=False), "data": data,
            "backend": self.name, "kind": "api", "model": self.model,
            "latency_s": 0.01, "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
            "error_kind": None, "error_kind_zh": "", "error": None,
        }


def _sample(project_root, tmp_path):
    sample = tmp_path / "so03_case.png"
    shutil.copyfile(project_root / "data" / "dev" / "ppe_example.jpg", sample)
    return sample


def _patch_analysis(pipeline, monkeypatch):
    monkeypatch.setattr(pipeline, "_recognize_frame_items", lambda image_path: ([], "", []))
    monkeypatch.setattr(pipeline, "_analyze_frame", lambda *a, **k: ([_uncertain()], []))


def test_so03_default_off_is_zero_impact(project_root, tmp_path, monkeypatch):
    from pipeline import SafetyAnalysisPipeline

    strategy_path = tmp_path / "strategy_off.json"
    shutil.copyfile(project_root / "configs" / "strategy_current.json", strategy_path)
    called = []
    monkeypatch.setattr(sor, "should_trigger", lambda *a, **k: called.append("trigger") or False)
    monkeypatch.setattr(sor, "evaluate_second_opinion", lambda *a, **k: called.append("evaluate") or {})
    pipeline = SafetyAnalysisPipeline(project_root, strategy_path, force_mock=True)
    assert pipeline.model_role_runtime is None
    _patch_analysis(pipeline, monkeypatch)
    report = pipeline.analyze(_sample(project_root, tmp_path), "chemistry_lab", tmp_path / "out")
    assert called == []
    assert "model_roles" not in report.config
    assert "second_opinion" not in (report.findings[0].arbitration or {})


def test_so03_enabled_switch_evaluates_only_shadow(project_root, tmp_path, monkeypatch):
    from pipeline import SafetyAnalysisPipeline

    strategy = json.loads((project_root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    strategy.setdefault("agents", {})["roles"] = [_role_entry()]
    strategy_path = tmp_path / "strategy_on.json"
    strategy_path.write_text(json.dumps(strategy, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv(KEY_ENV, FAKE_KEY)
    pipeline = SafetyAnalysisPipeline(project_root, strategy_path, force_mock=True)
    assert isinstance(pipeline.model_role_runtime, dl.SecondaryReviewRuntime)
    fake = FakeBackend()
    pipeline.model_role_runtime._backend = fake
    _patch_analysis(pipeline, monkeypatch)

    before = _uncertain().to_dict()
    report = pipeline.analyze(_sample(project_root, tmp_path), "chemistry_lab", tmp_path / "out")
    audit = report.config.get("model_roles")
    assert audit and audit["role"] == "review.secondary" and audit["wired"] is True
    assert audit["mode"] == "shadow_only" and audit["applied"] is False
    assert audit["triggered"] == 1 and audit["evaluation"]["counts"]["triggered"] == 1
    assert audit["evaluation"]["applied_to_report"] is False
    assert len(fake.calls) == 1
    # The engine is actually reached in the production pipeline path.
    assert "second_opinion" not in (report.findings[0].arbitration or {})
    assert report.findings[0].to_dict() == {**before, "arbitration": report.findings[0].arbitration} or (
        report.findings[0].status == before["status"]
        and report.findings[0].confidence == before["confidence"]
    )


def test_so03_runtime_exception_does_not_break_main_pipeline(project_root, tmp_path, monkeypatch):
    from pipeline import SafetyAnalysisPipeline

    strategy = json.loads((project_root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    strategy.setdefault("agents", {})["roles"] = [_role_entry()]
    strategy_path = tmp_path / "strategy_err.json"
    strategy_path.write_text(json.dumps(strategy, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv(KEY_ENV, FAKE_KEY)
    pipeline = SafetyAnalysisPipeline(project_root, strategy_path, force_mock=True)
    _patch_analysis(pipeline, monkeypatch)

    def explode(*args, **kwargs):
        raise RuntimeError("so03 simulated secondary failure")

    monkeypatch.setattr(pipeline.model_role_runtime, "review", explode)
    report = pipeline.analyze(_sample(project_root, tmp_path), "chemistry_lab", tmp_path / "out")
    audit = report.config.get("model_roles") or {}
    assert audit.get("applied") is False
    assert audit.get("role") == "review.secondary"
    assert "RuntimeError" in audit.get("error", "")
    assert any(f.risk_type == "spill_or_obstruction" for f in report.findings)
    assert (tmp_path / "out" / "so03_case_report.json").exists()
