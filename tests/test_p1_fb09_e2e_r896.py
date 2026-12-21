# -*- coding: utf-8 -*-
"""P1 FB-09 real Flask round-trip (not a Node/fetch stub).

Uses create_app(root).test_client(): toggle feedback_tuning_optin through the
preferences API, submit a human review and a manual /api/feedback correction,
then request /api/feedback-tuning/draft with a fake LLM client (no network).
The response is a pending, applied=False draft; strategy/prompt/rules bytes are
unchanged by the draft call.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import threading
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
import server as server_mod  # noqa: E402
import feedback_tuning_r891 as ft  # noqa: E402


_FINDING = {
    "finding_id": "stable", "risk_type": "reagent_management", "status": "uncertain",
    "severity": "high", "confidence": 0.4,
    "evidence": "台面试剂未归位，标签不清", "recommendation": "现场核对并归位",
}

_SETTINGS_WITH_FAKE_KEY = {
    "provider": "openai", "base_url": "https://api.openai.com/v1",
    "model": "fake-model-fb09", "api_key": "sk-FAKE-fb09-e2e-secret",
    "image_format": "data_uri", "override_env": True,
}


def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions",
                "reports/uploads", "data", "tmp"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    for rel in (
        "ui/index.html", "configs/strategy_current.json", "rules/lab_safety_rules.json",
        "configs/ux_preferences.json", "configs/model_prices_r885.json",
        "configs/ux_copy_r875.json", "configs/prompt_templates.json",
        "configs/feedback_optimizer_r891.json",
    ):
        src = ROOT / rel
        if src.is_file():
            shutil.copy(src, root / rel)
    # Empty profile store in the temp project; the test does not read the real store.
    (root / "configs" / "llm_profiles.json").write_text(
        json.dumps({"schema": "llm_profiles_v1", "profiles": [], "active_default": None}),
        encoding="utf-8",
    )
    session = root / "reports" / "sessions" / "s1"
    session.mkdir(parents=True, exist_ok=True)
    (session / "s1_report.json").write_text(json.dumps({
        "sample_id": "s1", "generated_at": "2026-12-22T03:00:00+08:00",
        "findings": [_FINDING],
    }, ensure_ascii=False), encoding="utf-8")
    return root


def _snapshot(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*") if p.is_file()
    }


class _FakeLLM:
    def __init__(self, reply):
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, system_prompt: str, user_prompt: str):
        self.calls.append((system_prompt, user_prompt))
        return self.reply


def _patch_orchestrator(monkeypatch, fake):
    """r896 PF-06: the draft route now consumes the orchestrator profile's llm_call."""
    monkeypatch.setattr(
        ft, "build_orchestrator_llm_call",
        lambda *_a, **_k: (
            lambda system_prompt, user_prompt: fake.complete_json(system_prompt, user_prompt),
            {"status": "ready", "profile_id": "fake-orch", "provider": "fake", "model": "fake-model"},
        ),
    )


def test_p1_fb09_real_flask_roundtrip_prefs_feedback_review_draft_no_apply(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    app = server_mod.create_app(root)
    app.config["TESTING"] = True
    client = app.test_client()

    strategy_before = (root / "configs" / "strategy_current.json").read_bytes()
    rules_before = (root / "rules" / "lab_safety_rules.json").read_bytes()
    prompt_templates_before = (root / "configs" / "prompt_templates.json").read_bytes()
    optimizer_cfg_before = (root / "configs" / "feedback_optimizer_r891.json").read_bytes()

    # 1) default is off (through the real preferences API).
    prefs0 = client.get("/api/preferences")
    assert prefs0.status_code == 200, prefs0.get_data(as_text=True)
    assert prefs0.get_json()["prefs"]["feedback_tuning_optin"] is False

    blocked = client.post("/api/feedback-tuning/draft", json={"min_n": 1})
    assert blocked.status_code == 403, blocked.get_data(as_text=True)
    assert blocked.get_json()["error_code"] == "feedback_tuning_not_enabled"

    # 2) turn it on only through the same preferences API the UI uses.
    res = client.post("/api/preferences", json={"patch": {"feedback_tuning_optin": True}})
    assert res.status_code == 200, res.get_data(as_text=True)
    assert res.get_json()["prefs"]["feedback_tuning_optin"] is True

    # 3) submit a real event review (change-type) via Flask -> review loop -> case+draft.
    queue = client.get("/api/events/review-queue?limit=100")
    assert queue.status_code == 200, queue.get_data(as_text=True)
    events = queue.get_json().get("events") or []
    assert events, queue.get_json()
    event_id = events[0]["event_id"]
    review = client.post(f"/api/events/{event_id}/change-type", json={
        "reviewer": "e2e-reviewer", "correct_risk_type": "food_or_drink",
        "review_note": "e2e：现场核实为食品饮料",
    })
    assert review.status_code == 200, review.get_data(as_text=True)
    reviewed = review.get_json()
    assert reviewed.get("ok") is True
    assert reviewed.get("self_evolution", {}).get("ok") is True, reviewed
    assert reviewed["self_evolution"].get("created_case") is True
    assert reviewed["self_evolution"].get("created_draft") is True

    # 4) submit a manual correction via POST /api/feedback (the other production path).
    manual = client.post("/api/feedback", json={
        "sample_id": "s1", "original_risk_type": "reagent_management",
        "correct_risk_type": "normal", "note": "e2e：台面整洁，无试剂管理风险",
        "reviewer": "e2e-feedback", "review_id": "rev_e2e_fb09_manual_1",
    })
    assert manual.status_code == 200, manual.get_data(as_text=True)
    manual_data = manual.get_json()
    assert manual_data.get("ok") is True
    assert manual_data.get("feedback_id", "").startswith("fb_")
    assert manual_data.get("ledger", {}).get("ok") is True, manual_data.get("ledger")

    # 5) preview now sees the real feedback submitted through both paths.
    preview_res = client.get("/api/feedback-tuning/preview?min_n=1")
    assert preview_res.status_code == 200, preview_res.get_data(as_text=True)
    preview = preview_res.get_json()
    assert preview["ok"] is True and preview["enabled"] is True
    assert preview["preview_only"] is True and preview["applied"] is False
    assert preview["ai"] == {"skipped": True, "reason": "preview_only"}
    stats = preview["stats"]
    assert stats["n_records"] >= 2, preview.get("warnings")
    assert stats.get("human_reviewed", 0) >= 2
    block = stats["per_type"]["reagent_management"]
    exemplar_ids = [i["sample_id"] for i in preview["exemplars"]["positive"] + preview["exemplars"]["negative"]]
    evidence_id = exemplar_ids[0] if exemplar_ids else "s1"

    # 6) draft call: real Flask route -> real run_tuning/validation; fake LLM only.
    n = block["n"]
    rejected = block.get("rejected", 0)
    proposed = (
        "当台面出现疑似试剂容器、但关键标签被遮挡时，保留 partial 候选并标注 "
        "review_needed=label_resolution；不得仅凭“看不清标签”直接判为无风险。"
    )
    reply = {
        "proposals": [{
            "id": "P1", "risk_type": "reagent_management", "kind": "prompt_clause",
            "current": "（新增）", "proposed": proposed,
            "reason": (
                f"reagent_management 已复核 n={n}，其中 {rejected} 条驳回；"
                "说明标签边界存在混淆；本条款保留候选并转人工，不降低任何安全门槛。"
            ),
            "evidence_case_ids": [evidence_id], "confidence": 0.7,
        }],
        "no_change_reason": "",
    }
    fake = _FakeLLM(reply)

    import llm as llm_mod

    _patch_orchestrator(monkeypatch, fake)

    before_draft = _snapshot(root)
    versions_before = sorted(p.name for p in (root / "versions").glob("strategy_v*.json"))
    current_before_resp = client.get("/api/versions")
    assert current_before_resp.status_code == 200

    draft_res = client.post("/api/feedback-tuning/draft", json={"min_n": 1, "max_n": 2})
    assert draft_res.status_code == 200, draft_res.get_data(as_text=True)
    draft = draft_res.get_json()
    assert draft["ok"] is True and draft["enabled"] is True
    assert draft["applied"] is False and draft["pending_confirmation"] is True
    assert draft["preview_only"] is False and draft["ai"]["skipped"] is False
    assert draft["ai"].get("validation_errors") == [], draft["ai"]
    assert len(draft["proposals"]) == 1 and draft["proposals"][0]["id"] == "P1"
    assert len(fake.calls) == 1, "the draft route must call the fake provider llm_call exactly once"
    assert evidence_id in fake.calls[0][1]

    # 7) draft-only: nothing on disk changed, no auto apply / promote / current switch.
    assert _snapshot(root) == before_draft, "draft must not write any file or alter prefs/cases/strategy"
    assert sorted(p.name for p in (root / "versions").glob("strategy_v*.json")) == versions_before
    assert (root / "configs" / "strategy_current.json").read_bytes() == strategy_before
    assert (root / "rules" / "lab_safety_rules.json").read_bytes() == rules_before
    assert (root / "configs" / "prompt_templates.json").read_bytes() == prompt_templates_before
    assert (root / "configs" / "feedback_optimizer_r891.json").read_bytes() == optimizer_cfg_before
    payload = draft_res.get_data(as_text=True)
    assert "sk-FAKE-fb09-e2e-secret" not in payload
    assert str(root) not in payload


def _http_json(base: str, method: str, path: str, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json"} if body is not None else {}
    request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def test_p1_fb09_real_http_server_preferences_feedback_draft_roundtrip(tmp_path, monkeypatch):
    """Optional stronger check: an actual ephemeral Flask HTTP server, not test_client."""
    from werkzeug.serving import make_server

    root = _make_project(tmp_path)
    app = server_mod.create_app(root)
    app.config["TESTING"] = True
    fake = _FakeLLM({
        "proposals": [{
            "id": "P1", "risk_type": "reagent_management", "kind": "prompt_clause",
            "current": "（新增）",
            "proposed": "保留看不清标签的 partial 候选并转人工，不因看不清而直接判无风险。",
            "reason": "reagent_management 已复核 n=1，其中 1 条驳回；需保留候选并转人工。",
            "evidence_case_ids": ["s1"], "confidence": 0.4,
        }],
        "no_change_reason": "",
    })
    import llm as llm_mod

    _patch_orchestrator(monkeypatch, fake)

    srv = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        status, prefs = _http_json(base, "GET", "/api/preferences")
        assert status == 200 and prefs["prefs"]["feedback_tuning_optin"] is False
        status, prefs = _http_json(base, "POST", "/api/preferences",
                                   {"patch": {"feedback_tuning_optin": True}})
        assert status == 200 and prefs["prefs"]["feedback_tuning_optin"] is True
        status, manual = _http_json(base, "POST", "/api/feedback", {
            "sample_id": "s1", "original_risk_type": "reagent_management",
            "correct_risk_type": "normal", "note": "e2e http：台面整洁",
            "reviewer": "e2e-http", "review_id": "rev_e2e_fb09_http_1",
        })
        assert status == 200 and manual["ok"] is True
        strategy_before = (root / "configs" / "strategy_current.json").read_bytes()
        before = _snapshot(root)
        status, draft = _http_json(base, "POST", "/api/feedback-tuning/draft", {"min_n": 1})
        assert status == 200, draft
        assert draft["ok"] is True and draft["applied"] is False
        assert draft["pending_confirmation"] is True and draft["ai"]["skipped"] is False
        assert draft["proposals"] and draft["proposals"][0]["id"] == "P1"
        assert len(fake.calls) == 1
        assert _snapshot(root) == before
        assert (root / "configs" / "strategy_current.json").read_bytes() == strategy_before
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=5)
