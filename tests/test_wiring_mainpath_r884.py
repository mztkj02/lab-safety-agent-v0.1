"""r884 总装接线测试：失败→人审 / DispatcherLLM / 判官三态 / 防抖告警 / routing / 账本 / P1 顺手修。

覆盖：
A. 非 mock 的 analysis_errors → analysis_failed 伪 finding（needs_human_review=True）→ 事件/复核队列；响应带 analysis_errors。
   未配置 key 的 mock 明确标 llm_unconfigured=True、不生成 analysis_failed。
B. DispatcherLLM(BaseLLM)：单图真走 r880 Dispatcher（候选=settings 当前模型 + registry enabled），
   首候选失败→换候选→routing_log（attempts/latency/fallback）；全失败抛 LLMCallError；complete_json 也带降级。
C. 判官三态：auto_candidate（不 confirmed）/ human_review_required / no_candidate；gap 守卫；mock 永不 auto；
   告警防抖：同 camera 连续 N 帧 auto → shadow 告警候选；幂等；高风险 1 帧；非 auto 重置。
D. 响应 routing；gateway_status 的 route_preview.dispatch 用当前配置（glm 在 settings、不在 registry）。
E. 检测级 run 账本写入同一 review_ledger 哈希链 + /api/evidence/verify 只读校验（篡改可检出）。
F. r883 顺手修：MD 用后处理后的 payload 重渲染；带空格/括号文件名 sample_id 合法可寻址；
   provider=anthropic 未填 base_url/model 时用 Anthropic 默认；真实不可达端点端到端失败 → 人审。
"""
from __future__ import annotations

import copy
import io
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import model_dispatcher_r880 as md  # noqa: E402
import dispatcher_llm_r884 as dl  # noqa: E402
import mainpath_wiring_r884 as mw  # noqa: E402

flask = pytest.importorskip("flask")
from server import create_app  # noqa: E402

LLM_ENV_KEYS = ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_LLM_IMAGE_FORMAT", "SAFETY_LLM_PROVIDER", "SAFETY_MODEL_DISPATCH",
                "SAFETY_MODEL_DISPATCH_POLICY", "SAFETY_MODEL_DISPATCH_ATTEMPTS",
                "SAFETY_LLM_TIMEOUT", "SAFETY_HUMAN_REVIEW_ENABLED", "SAFETY_ALERT_DEBOUNCE_FRAMES")
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in LLM_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    yield


def _project(tmp_path):
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "data"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    if not (root / "ui" / "index.html").exists():
        shutil.copy(ROOT / "ui" / "index.html", root / "ui" / "index.html")
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    shutil.copy(ROOT / "rules" / "lab_safety_rules.json", root / "rules")
    return root


def _post(client, name="shot.png", mock=None, file_bytes=None, **form):
    data = {"file": (io.BytesIO(PNG if file_bytes is None else file_bytes), name), "scenario": "chemistry_lab"}
    if mock is not None:
        data["mock"] = "true" if mock else "false"
    data.update(form)
    return client.post("/api/analyze", data=data, content_type="multipart/form-data")


def _api_payload(findings=None, errors=None, **extra):
    payload = {
        "sample_id": "x", "input_path": "x.png", "scenario": "chemistry_lab",
        "mode": "api", "analysis_mode": "multi_agent", "strategy_version": "v0.9-rules-fast",
        "generated_at": "2026-12-21T18:00:00+08:00", "duration_ms": 10, "frame_count": 1,
        "model_calls": 1, "tool_calls": 0,
        "config": {"model": "glm-4v-flash", "dispatch": {
            "schema": "dispatcher-llm-r884-v1", "enabled": True, "policy": "auto",
            "policy_hint": "自动：云端主路→本地兜底", "configured_model": "glm-4v-flash",
            "model_used": "glm-4v-flash", "calls": 1, "attempts_total": 1,
            "fallback_used": False, "fallback": None, "failed_calls": 0, "ok": True,
            "total_latency_s": 0.8, "candidate_order": ["settings_llm"],
            "candidate_order_names": ["settings_llm"], "excluded": [], "model_options": [],
            "notes": {}, "routing_log": [{
                "schema": "model-dispatcher-r880-v1", "ts": "2026-12-21T18:00:00+08:00",
                "task": "perception_combined", "policy": "auto", "candidates": ["settings_llm"],
                "excluded": [], "attempt_budget": 1,
                "attempts": [{"backend": "settings_llm", "kind": "api", "model": "glm-4v-flash",
                              "ok": True, "latency_s": 0.8, "error_kind": None,
                              "error_kind_zh": "", "error": None}],
                "tried": ["settings_llm"], "error_kinds": [None], "chosen": "settings_llm",
                "reason": "首个候选即成功", "fallback_used": False, "fallback": None,
                "total_latency_s": 0.8, "text_chars": 200,
            }],
        }},
        "findings": list(findings or []), "conflicts": [], "traces": [],
        "analysis_errors": list(errors or []),
        "summary": {"total": len(findings or []), "effective": len(findings or []),
                    "by_status": {}, "by_severity": {}, "high_risk": 0, "needs_human_review": 0},
        "disclaimer": "本结果用于教学与辅助分析，必须人工复核。",
    }
    payload.update(extra)
    return payload


class _FakeReport:
    def __init__(self, payload):
        self.payload = copy.deepcopy(payload)

    def to_dict(self):
        return copy.deepcopy(self.payload)


class _FakePool:
    def __init__(self, *payloads):
        self.payloads = list(payloads)
        self.calls = 0

    def analyze(self, *a, **k):
        out = k.get("output_dir")
        if out:
            Path(out).mkdir(parents=True, exist_ok=True)
        payload = copy.deepcopy(self.payloads[min(self.calls, len(self.payloads) - 1)])
        # 真实 pipeline 的 sample_id/input_path 来自落盘文件；fake pool 也照此对齐，
        # 否则 /api/report/<id> 会按 payload.sample_id 找不到 server 用上传 stem 写的报告。
        if a:
            payload["sample_id"] = Path(a[0]).stem
            payload["input_path"] = str(a[0])
        self.calls += 1
        return _FakeReport(payload)


# ---------------------------------------------------------------------------
# B. DispatcherLLM 适配
# ---------------------------------------------------------------------------


def _img(tmp_path):
    p = tmp_path / "frame.jpg"
    p.write_bytes(b"fake-jpeg")
    return p


def test_dispatcher_llm_single_image_success_records_routing(tmp_path):
    backend = md._ScriptedBackend("only_api", kind="api", model="single-vl",
                                  script=[{"ok": True, "text": '{"risk_type": "none"}',
                                           "data": {"risk_type": "none"}, "latency_s": 0.42}])
    dispatcher = md.Dispatcher([backend], policy="api_only", max_attempts=2)
    llm = dl.DispatcherLLM(settings={"model": "single-vl", "api_key": "k",
                                     "base_url": "https://example.invalid/v1"}, dispatcher=dispatcher)
    result = llm.analyze_images("prompt", [_img(tmp_path)], task="perception")
    assert result == {"risk_type": "none"}
    assert llm.calls == 1 and llm.model == "single-vl"
    summary = llm.routing_summary()
    assert summary["schema"] == dl.SCHEMA and summary["enabled"] is True
    assert summary["calls"] == 1 and summary["attempts_total"] == 1
    assert summary["fallback_used"] is False and summary["ok"] is True
    log = summary["routing_log"][0]
    assert log["chosen"] == "only_api" and log["task"] == "perception"
    assert log["attempts"][0]["backend"] == "only_api" and log["attempts"][0]["ok"] is True
    assert log["total_latency_s"] >= 0


def test_dispatcher_llm_falls_back_to_second_candidate(tmp_path):
    first = md._ScriptedBackend("primary", kind="api", model="m1",
                                script=[{"ok": False, "error_kind": "rate_limit", "error": "HTTP 429"}])
    second = md._ScriptedBackend("backup", kind="api", model="m2",
                                 script=[{"ok": True, "text": '{"ok": true}', "data": {"ok": True}}])
    dispatcher = md.Dispatcher([first, second], policy="api_only", max_attempts=2)
    llm = dl.DispatcherLLM(settings={"model": "m1", "api_key": "k",
                                     "base_url": "https://example.invalid/v1"}, dispatcher=dispatcher)
    result = llm.analyze_images("p", [_img(tmp_path)], task="perception")
    assert result == {"ok": True}
    summary = llm.routing_summary()
    assert summary["fallback_used"] is True and summary["fallback_calls"] == 1
    assert summary["attempts_total"] == 2 and summary["model_used"] == "m2"
    log = summary["routing_log"][0]
    assert [a["backend"] for a in log["attempts"]] == ["primary", "backup"]
    assert [a["error_kind"] for a in log["attempts"]] == ["rate_limit", None]
    assert log["fallback_used"] is True and log["chosen"] == "backup"


def test_dispatcher_llm_all_fail_raises_clear_error_not_empty_findings(tmp_path):
    only = md._ScriptedBackend("only_api", kind="api", model="m1",
                               script=[{"ok": False, "error_kind": "rate_limit", "error": "HTTP 429"}])
    llm = dl.DispatcherLLM(settings={"model": "m1", "api_key": "k", "base_url": "https://x.invalid/v1"},
                           dispatcher=md.Dispatcher([only], policy="api_only", max_attempts=2))
    with pytest.raises(dl.LLMCallError) as excinfo:
        llm.analyze_images("p", [_img(tmp_path)], task="perception")
    err = excinfo.value
    assert "rate_limit" in str(err) and "human_review" in str(err)
    assert err.routing.get("fallback") == "human_review"
    assert err.routing.get("chosen") is None
    summary = llm.routing_summary()
    assert summary["ok"] is False and summary["fallback"] == "human_review"
    assert summary["failed_calls"] == 1 and summary["model_used"] is None


def test_dispatcher_llm_no_candidates_raises(tmp_path):
    llm = dl.DispatcherLLM(settings={"model": "m1", "api_key": "k", "base_url": "https://x.invalid/v1"},
                           dispatcher=md.Dispatcher([], policy="api_only", max_attempts=2))
    with pytest.raises(dl.LLMCallError) as excinfo:
        llm.analyze_images("p", [_img(tmp_path)], task="perception")
    assert "无可用候选" in str(excinfo.value)
    assert excinfo.value.routing.get("fallback") == "human_review"


class _FakeTextClient:
    def __init__(self, text):
        self.text = text

    def _post(self, messages, response_format=True, temperature=None):
        return {"choices": [{"message": {"content": self.text}}]}

    @staticmethod
    def _content(data):
        return data["choices"][0]["message"]["content"]


class _TextBackend(md.VisionBackend):
    def __init__(self, name, *, text=None, raises=False):
        super().__init__(name, "text-model")
        self._text = text
        self._raises = raises

    def make_client(self):
        if self._raises:
            raise RuntimeError("boom: backend unavailable")
        return _FakeTextClient(self._text)


def test_dispatcher_llm_complete_json_uses_same_fallback_chain():
    bad = _TextBackend("text_bad", raises=True)
    good = _TextBackend("text_good", text='{"result": "ok"}')
    llm = dl.DispatcherLLM(settings={"model": "m", "api_key": "k", "base_url": "https://x.invalid/v1"},
                           dispatcher=md.Dispatcher([bad, good], policy="api_only", max_attempts=2))
    assert llm.complete_json("system", "user") == {"result": "ok"}
    summary = llm.routing_summary()
    assert summary["fallback_used"] is True
    log = summary["routing_log"][0]
    assert log["task"] == "complete_json" and log["chosen"] == "text_good"
    assert [a["backend"] for a in log["attempts"]] == ["text_bad", "text_good"]
    assert log["fallback_used"] is True


def test_dispatcher_llm_multi_image_marks_direct_multi_image(tmp_path):
    llm = dl.DispatcherLLM(settings={"model": "m", "api_key": "k", "base_url": "https://x.invalid/v1"},
                           dispatcher=md.Dispatcher([], policy="api_only"))

    class _Client:
        def analyze_images(self, prompt, paths, task="perception"):
            assert len(paths) == 2
            return {"ok": True, "n": 2}

    llm._build_direct_client = lambda: _Client()  # type: ignore[method-assign]
    a, b = _img(tmp_path), tmp_path / "crop.jpg"
    b.write_bytes(b"x")
    assert llm.analyze_images("p", [a, b], task="perception") == {"ok": True, "n": 2}
    log = llm.routing_summary()["routing_log"][0]
    assert log["mode"] == "direct_multi_image" and log["chosen"] == "settings_llm"
    assert log["fallback_used"] is False


def test_build_candidate_backends_settings_first_and_registry_enabled(monkeypatch):
    registry = {"schema_version": 1, "models": [
        {"id": "reg_ok", "kind": "api", "model": "reg-model", "baseURL": "https://reg.example/v1",
         "apiKeyEnv": "REG_OK_KEY", "capabilities": ["vision"], "enabled": True},
        {"id": "reg_nokey", "kind": "api", "model": "nokey-model", "baseURL": "https://x.example/v1",
         "apiKeyEnv": "REG_MISSING_KEY", "capabilities": ["vision"], "enabled": True},
        {"id": "reg_off", "kind": "api", "model": "off-model", "baseURL": "https://off.example/v1",
         "apiKeyEnv": "REG_OK_KEY", "capabilities": ["vision"], "enabled": False},
        {"id": "dup", "kind": "api", "model": "glm-4v-flash", "baseURL": "https://glm.example/v1",
         "apiKeyEnv": "REG_OK_KEY", "capabilities": ["vision"], "enabled": True},
    ]}
    monkeypatch.setattr(md, "load_registry", lambda *a, **k: registry)
    env = {"REG_OK_KEY": "secret-ok", "SAFETY_LLM_TIMEOUT": "30"}
    settings = {"provider": "openai", "base_url": "https://glm.example/v1", "model": "glm-4v-flash",
                "image_format": "base64", "api_key": "settings-key"}
    backends, notes = dl.build_candidate_backends(settings=settings, env=env)
    names = [b.name for b in backends]
    assert names[0] == "settings_llm"
    assert "reg_ok" in names
    assert "reg_nokey" not in names and "reg_off" not in names
    assert names.count("settings_llm") == 1
    assert "dup" not in names, "与 settings 同 model/base_url 的 registry 条目应去重"
    assert any("重复" in str(x.get("reason") or "") for x in notes["registry"]["skipped"])
    assert notes["settings_candidate"]["included"] is True
    assert notes["settings_candidate"]["model"] == "glm-4v-flash"
    assert "secret-ok" not in json.dumps(notes, ensure_ascii=False)
    assert "settings-key" not in json.dumps(notes, ensure_ascii=False)
    # 预算 2：候选顺序 settings → reg_ok
    dispatcher = md.Dispatcher(backends, policy="auto", max_attempts=2)
    ordered = [b.name for b in dispatcher.candidates()["selected"]]
    assert ordered[:2] == ["settings_llm", "reg_ok"]


def test_build_candidate_backends_without_key_is_empty_and_marked(monkeypatch):
    monkeypatch.setattr(md, "load_registry", lambda *a, **k: {"schema_version": 1, "models": []})
    settings = {"provider": "openai", "base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini",
                "image_format": "data_uri", "api_key": ""}
    backends, notes = dl.build_candidate_backends(settings=settings, env={})
    assert backends == []
    assert notes["settings_candidate"]["included"] is False
    assert "未配置 API Key" in notes["settings_candidate"]["reason"]


def test_get_llm_uses_dispatcher_by_default_and_env_switch(monkeypatch):
    import llm as llm_mod

    monkeypatch.setattr(md, "load_registry", lambda *a, **k: {"schema_version": 1, "models": []})
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "sk-test-key")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("SAFETY_LLM_MODEL", "glm-4v-flash")
    llm_obj = llm_mod.get_llm()
    assert isinstance(llm_obj, dl.DispatcherLLM)
    assert llm_obj.model == "glm-4v-flash"
    # 一键回退旧直连
    monkeypatch.setenv("SAFETY_MODEL_DISPATCH", "0")
    old = llm_mod.get_llm()
    assert not isinstance(old, dl.DispatcherLLM)
    # 没 key → MockLLM（未配置 key 的 mock，由 server 标 llm_unconfigured）
    monkeypatch.delenv("SAFETY_MODEL_DISPATCH", raising=False)
    monkeypatch.delenv("SAFETY_LLM_API_KEY", raising=False)
    assert isinstance(llm_mod.get_llm(), llm_mod.MockLLM)


# ---------------------------------------------------------------------------
# C. 判官三态 / 失败人审 / 防抖
# ---------------------------------------------------------------------------

REAGENT_AUTO = {"risk_type": "reagent_management", "severity": "high", "status": "confirmed",
                "auto_decision_allowed": True, "needs_human_review": False, "confidence": 0.9,
                "evidence": "unlabeled bottle", "rule_id": "R-REAGENT-01",
                "rule_facts": {"vessel_type": "reagent_bottle", "label_state": "missing",
                               "storage_context": True}}
PPE_AUTO = {"risk_type": "ppe_missing", "severity": "medium", "status": "confirmed",
            "auto_decision_allowed": True, "needs_human_review": False, "confidence": 0.9,
            "evidence": "no goggles", "rule_id": "R-PPE-01"}


def test_judge_auto_candidate_never_confirms():
    res = mw.judge_and_annotate([copy.deepcopy(REAGENT_AUTO)], mode="api")
    f = res["findings"][0]
    assert res["decision"] == mw.AUTO and f["frame_decision"] == mw.AUTO
    assert f["auto_confirm"] is False and f["confirmed"] is False
    assert f["status"] == "confirmed", "auto_candidate 是路由标签，不改 finding.status"
    assert f.get("needs_human_review") is False
    assert f.get("mainpath_human_review") is None
    assert res["judge"]["called"] is True and res["judge"]["claims"] == 1
    assert mw.AUTO in res["decision_reasons"] or any("r781" in r for r in res["decision_reasons"])


def test_judge_gap_guard_and_uncertain_go_human():
    gap = {"risk_type": "food_or_drink", "severity": "medium", "status": "confirmed",
           "coverage_gap": True, "coverage_status": "coverage_gap", "auto_decision_allowed": False,
           "needs_human_review": True, "confidence": 0.95, "evidence": "cup on bench"}
    uncertain = {"risk_type": "flammable_near_heat", "severity": "uncertain", "status": "uncertain",
                 "auto_decision_allowed": True, "needs_human_review": False, "confidence": 0.4,
                 "evidence": "paper near hot plate"}
    res = mw.judge_and_annotate([gap, uncertain], mode="api")
    assert res["decision"] == mw.HUMAN
    by = {f["risk_type"]: f for f in res["findings"]}
    assert by["food_or_drink"]["frame_decision"] == mw.HUMAN
    assert "coverage_gate_human_review" in by["food_or_drink"]["decision_reasons"]
    assert by["food_or_drink"]["needs_human_review"] is True  # upstream gate kept
    assert by["flammable_near_heat"]["frame_decision"] == mw.HUMAN
    # 不清空 upstream needs_human_review 原义；用 human_review_reason 进复核队列
    assert by["flammable_near_heat"].get("needs_human_review") is False
    assert by["flammable_near_heat"]["mainpath_human_review"] is True
    assert by["flammable_near_heat"]["human_review_reason"]
    assert "upstream_uncertain" in by["flammable_near_heat"]["decision_reasons"]


def test_judge_ppe_waived_uses_online_gate():
    res = mw.judge_and_annotate([copy.deepcopy(PPE_AUTO)], mode="api")
    f = res["findings"][0]
    assert f["judge_decision"] == "waived"
    assert f["frame_decision"] == mw.AUTO and res["decision"] == mw.AUTO
    blocked = copy.deepcopy(PPE_AUTO)
    blocked.update({"auto_decision_allowed": False, "needs_human_review": True})
    res2 = mw.judge_and_annotate([blocked], mode="api")
    assert res2["findings"][0]["frame_decision"] == mw.HUMAN
    assert res2["decision"] == mw.HUMAN


def test_judge_suppressed_reagent_goes_human_not_dropped():
    # 判官认为「试剂标签可读」应 suppressed，但在线 finding 已 confirmed → 不一致交人审，不删 finding。
    f = {"risk_type": "reagent_management", "severity": "high", "status": "confirmed",
         "auto_decision_allowed": True, "needs_human_review": False, "confidence": 0.9,
         "evidence": "label readable, reagent bottle in use", "rule_facts": {"vessel_type": "reagent_bottle",
                                                                              "label_state": "readable"}}
    res = mw.judge_and_annotate([f], mode="api")
    assert len(res["findings"]) == 1
    assert res["findings"][0]["frame_decision"] == mw.HUMAN
    assert res["findings"][0]["judge_decision"] == "suppressed"
    assert res["decision"] == mw.HUMAN


def test_judge_unknown_risk_type_goes_human():
    res = mw.judge_and_annotate([{"risk_type": "gas_exposure", "severity": "high", "status": "confirmed",
                                  "auto_decision_allowed": False, "needs_human_review": True,
                                  "confidence": 0.9, "evidence": "sensor alarm"}], mode="api")
    assert res["decision"] == mw.HUMAN
    assert "risk_type_outside_mainpath_core7" in res["findings"][0]["decision_reasons"]


def test_judge_mock_never_auto_and_keeps_upstream_flag():
    res = mw.judge_and_annotate([copy.deepcopy(REAGENT_AUTO)], mode="mock")
    f = res["findings"][0]
    assert f["frame_decision"] == mw.HUMAN and res["decision"] == mw.HUMAN
    assert f.get("needs_human_review") is False  # mock 不改 upstream 标志（r864 旧断言）
    assert "mock_simulated_output_not_confirmable" in f["decision_reasons"]


def test_judge_human_review_disabled_routes_record_only_not_auto():
    uncertain = {"risk_type": "flammable_near_heat", "severity": "uncertain", "status": "uncertain",
                 "auto_decision_allowed": True, "needs_human_review": False, "confidence": 0.4,
                 "evidence": "paper near hot plate"}
    res = mw.judge_and_annotate([uncertain], mode="api", human_review_enabled=False)
    assert res["decision"] == "record_only"
    f = res["findings"][0]
    assert f["frame_decision"] == "record_only" and f["record_only"] is True
    assert f["frame_decision"] != mw.AUTO, "关人审时不得把 human 自动升级为 auto_candidate"
    assert res["human_review_gate"]["applied"] is True
    # 真 auto 的仍 auto（只把 human_required 改 record_only）
    res2 = mw.judge_and_annotate([copy.deepcopy(REAGENT_AUTO)], mode="api", human_review_enabled=False)
    assert res2["decision"] == mw.AUTO
    assert res2["findings"][0]["frame_decision"] == mw.AUTO


def test_wire_analysis_failure_adds_analysis_failed_finding_idempotently():
    p = _api_payload([], errors=["感知调用失败：HTTP 429"])
    out = mw.wire_analysis(p, force_mock=False, has_api_key=True, alerts_dir=None)
    assert out["failed_finding_added"] is True
    assert out["decision"] == mw.HUMAN and p["decision"] == mw.HUMAN
    ff = [f for f in p["findings"] if f["risk_type"] == mw.ANALYSIS_FAILED]
    assert len(ff) == 1
    f = ff[0]
    assert f["status"] == "uncertain" and f["needs_human_review"] is True
    assert f["human_review_reason"] == "analysis_failed" and f["error_kind"] == "llm_error"
    assert f["frame_decision"] == mw.HUMAN and f["auto_decision_allowed"] is False
    assert f["confirmed"] is False and f["auto_confirm"] is False
    assert p["summary"]["analysis_failed"] is True and p["summary"]["analysis_error_count"] == 1
    assert p["summary"]["needs_human_review"] == 1 and p["analysis_failed"] is True
    # 再跑一次同一个 payload：不重复追加
    out2 = mw.wire_analysis(p, force_mock=False, has_api_key=True, alerts_dir=None)
    assert out2["failed_finding_added"] is False
    assert len([f for f in p["findings"] if f["risk_type"] == mw.ANALYSIS_FAILED]) == 1
    # routing 里带上失败信息（fallback=human_review / failed_calls）
    assert p["routing"]["fallback"] == "human_review"
    assert p["routing"]["attempts_total"] == 1


def test_wire_analysis_mock_errors_do_not_create_analysis_failed():
    p = _api_payload([], errors=["mock 里的一次非致命错误"])
    p["mode"] = "mock"
    out = mw.wire_analysis(p, force_mock=True, has_api_key=True, alerts_dir=None)
    assert out["failed_finding_added"] is False
    assert p["findings"] == []
    assert p["analysis_failed"] is False
    assert p["summary"]["analysis_failed"] is False
    assert p["routing"]["simulated"] is True and p["routing"]["explicit_mock"] is True


def test_alert_debouncer_two_consecutive_auto_frames_and_idempotent(tmp_path):
    d = mw.AlertDebouncer(tmp_path / "alerts", debounce_frames=2)
    r1 = d.observe(camera_id="camA", report_id="rep-1", decision=mw.AUTO, risk_types=["reagent_management"])
    assert r1["consecutive_auto_frames"] == 1 and r1["alert_active"] is False
    assert r1["alert_triggered"] is False and r1["state"] == "accumulating"
    r2 = d.observe(camera_id="camA", report_id="rep-2", decision=mw.AUTO, risk_types=["reagent_management"])
    assert r2["consecutive_auto_frames"] == 2 and r2["alert_active"] is True
    assert r2["alert_triggered"] is True and r2["state"] == "alert_candidate"
    assert r2["alert_id"] and r2["alert_status"] == "pending_human_confirmation"
    # 幂等：同一 report 重试不重复计帧/不重复告警
    r2b = d.observe(camera_id="camA", report_id="rep-2", decision=mw.AUTO, risk_types=["reagent_management"])
    assert r2b["idempotent"] is True and r2b["alert_triggered"] is False
    assert r2b["alert_active"] is True and r2b["consecutive_auto_frames"] == 2
    # 持续 auto：保持 active 但不重复触发
    r3 = d.observe(camera_id="camA", report_id="rep-3", decision=mw.AUTO, risk_types=["reagent_management"])
    assert r3["alert_active"] is True and r3["alert_triggered"] is False and r3["consecutive_auto_frames"] == 3
    alerts = [json.loads(x) for x in (tmp_path / "alerts" / "alerts.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(alerts) == 1
    assert alerts[0]["status"] == "pending_human_confirmation" and alerts[0]["confirmed"] is False
    assert alerts[0]["auto_confirm"] is False and alerts[0]["shadow_only"] is True
    # 另一个 camera 独立计数
    other = d.observe(camera_id="camB", report_id="rep-9", decision=mw.AUTO, risk_types=["ppe_missing"])
    assert other["consecutive_auto_frames"] == 1 and other["alert_active"] is False
    # 非 auto 重置
    reset = d.observe(camera_id="camA", report_id="rep-4", decision=mw.HUMAN)
    assert reset["consecutive_auto_frames"] == 0 and reset["alert_active"] is False
    assert reset["state"] == "reset"


def test_alert_debouncer_high_risk_immediate_one_frame(tmp_path):
    d = mw.AlertDebouncer(tmp_path / "alerts", debounce_frames=2)
    r = d.observe(camera_id="camH", report_id="h1", decision=mw.AUTO, risk_types=["reagent_management"],
                  high_risk=True, high_risk_immediate=True)
    assert r["required_frames"] == 1 and r["alert_active"] is True and r["alert_triggered"] is True
    # 未开 high_risk_immediate 时仍按 2 帧
    d2 = mw.AlertDebouncer(tmp_path / "alerts2", debounce_frames=2)
    r2 = d2.observe(camera_id="camH", report_id="h2", decision=mw.AUTO, high_risk=True, high_risk_immediate=False)
    assert r2["required_frames"] == 2 and r2["alert_active"] is False


def test_wire_analysis_two_auto_reports_trigger_alert_candidate(tmp_path):
    alerts = tmp_path / "alerts"
    p1 = _api_payload([copy.deepcopy(REAGENT_AUTO)], report_id="r1")
    out1 = mw.wire_analysis(p1, has_api_key=True, camera_id="cam1", alerts_dir=alerts)
    assert out1["decision"] == mw.AUTO and out1["alert"]["alert_active"] is False
    p2 = _api_payload([copy.deepcopy(REAGENT_AUTO)], report_id="r2")
    out2 = mw.wire_analysis(p2, has_api_key=True, camera_id="cam1", alerts_dir=alerts)
    assert out2["decision"] == mw.AUTO and out2["alert"]["alert_triggered"] is True
    assert p2["mainpath"]["alert_candidate_after_debounce"] is True
    assert p2["mainpath"]["alert_triggered_this_frame"] is True
    assert p2["summary"]["alert_candidate"] is True
    # 非 auto 报告重置
    gap = {"risk_type": "food_or_drink", "severity": "medium", "status": "confirmed",
           "coverage_gap": True, "coverage_status": "coverage_gap", "auto_decision_allowed": False,
           "needs_human_review": True, "confidence": 0.95, "evidence": "cup"}
    p3 = _api_payload([gap], report_id="r3")
    out3 = mw.wire_analysis(p3, has_api_key=True, camera_id="cam1", alerts_dir=alerts)
    assert out3["decision"] == mw.HUMAN
    assert out3["alert"]["alert_active"] is False and out3["alert"]["consecutive_auto_frames"] == 0
    snap = mw.AlertDebouncer(alerts).snapshot()
    assert snap["cameras"]["cam1"]["streak"] == 0
    assert len(snap["alerts"]) == 1


# ---------------------------------------------------------------------------
# D/E/F. server 集成
# ---------------------------------------------------------------------------


def test_server_failure_creates_analysis_failed_review_event(tmp_path):
    proj = _project(tmp_path)
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = _FakePool(_api_payload([], errors=["场景感知失败：HTTP 429 限流"]))
    client = app.test_client()
    res = _post(client)
    assert res.status_code == 200, res.get_data(as_text=True)
    data = res.get_json()
    assert data["ok"] is True and data["analysis_failed"] is True
    assert data["analysis_errors"] == ["场景感知失败：HTTP 429 限流"]
    assert data["decision"] == "human_review_required" and data["frame_decision"] == "human_review_required"
    ff = [f for f in data["findings"] if f["risk_type"] == "analysis_failed"]
    assert len(ff) == 1 and ff[0]["needs_human_review"] is True
    assert data["summary"]["analysis_failed"] is True and data["summary"]["analysis_error_count"] == 1
    assert data["pending_review"] == 1 and data["summary"]["pending_review"] == 1
    # 事件 + 复核队列可见
    queue = client.get("/api/events/review-queue").get_json()
    assert queue["count"] == 1 and queue["events"][0]["risk_type"] == "analysis_failed"
    assert "needs_human_review" in queue["events"][0]["review_reasons"]
    events = client.get("/api/events").get_json()
    assert events["count"] == 1 and events["events"][0]["risk_type"] == "analysis_failed"
    assert events["events"][0]["finding"]["frame_decision"] == "human_review_required"
    # 落盘报告也是分析失败
    saved = json.loads((proj / "reports" / "sessions" / data["report_id"] / f"{data['sample_id']}_report.json").read_text(encoding="utf-8"))
    assert saved["analysis_failed"] is True and any(f["risk_type"] == "analysis_failed" for f in saved["findings"])
    # r884 E：run 账本写入同一哈希链，只读校验通过
    assert data["evidence_ledger"]["ok"] is True
    verify = client.get("/api/evidence/verify").get_json()
    assert verify["ok"] is True and verify["n_records"] >= 1
    assert verify["read_only"] is True
    assert str(proj) not in json.dumps(verify, ensure_ascii=False)


def test_server_analyze_routing_decision_and_two_frame_alert(tmp_path):
    proj = _project(tmp_path)
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = _FakePool(_api_payload([copy.deepcopy(REAGENT_AUTO)]))
    client = app.test_client()
    d1 = _post(client, name="frame-1.png", camera_id="cam-x").get_json()
    assert d1["decision"] == "auto_candidate" and d1["frame_decision"] == "auto_candidate"
    assert d1["routing"]["model_used"] == "glm-4v-flash"
    assert d1["routing"]["enabled"] is True and d1["routing"]["policy"] == "auto"
    assert d1["routing"]["calls"] == 1 and d1["routing"]["attempts_total"] == 1
    assert d1["routing"]["candidate_order"] == ["settings_llm"]
    f = d1["findings"][0]
    assert f["frame_decision"] == "auto_candidate" and f["auto_confirm"] is False and f["confirmed"] is False
    assert f["routing"]["model_used"] == "glm-4v-flash"
    assert d1["mainpath"]["alert"]["alert_active"] is False
    # 高置信 auto_candidate 不进复核队列；事件仍可在全部事件里查到（带 frame_decision/routing）
    assert client.get("/api/events/review-queue").get_json()["count"] == 0
    ev = client.get("/api/events").get_json()["events"][0]
    assert ev["finding"]["frame_decision"] == "auto_candidate"
    assert ev["finding"]["routing"]["model_used"] == "glm-4v-flash"
    # 同 camera 第二帧 auto → shadow 告警候选
    # r895：同 camera 的第二个「真不同帧」（内容哈希不同）才应把 streak 推到 2 并触发。
    d2 = _post(client, name="frame-2.png", camera_id="cam-x", file_bytes=PNG + b"-frame-2").get_json()
    assert d2["mainpath"]["alert"]["consecutive_auto_frames"] == 2
    assert d2["mainpath"]["alert"]["alert_triggered_this_frame"] is True
    assert d2["mainpath"]["alert"]["alert_id"].startswith("ALERT-")
    alerts = client.get("/api/alerts").get_json()
    assert alerts["ok"] is True and alerts["count"] == 1 and alerts["shadow_only"] is True
    assert alerts["alerts"][0]["status"] == "pending_human_confirmation"
    assert alerts["alerts"][0]["confirmed"] is False


def test_server_gap_finding_goes_to_review_queue(tmp_path):
    proj = _project(tmp_path)
    gap = {"risk_type": "food_or_drink", "severity": "medium", "status": "confirmed",
           "confidence": 0.95, "evidence": "cup with drink on bench", "recommendation": "remove"}
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = _FakePool(_api_payload([gap]))
    client = app.test_client()
    data = _post(client).get_json()
    assert data["decision"] == "human_review_required"
    f = data["findings"][0]
    assert f["needs_human_review"] is True and f["auto_decision_allowed"] is False
    assert f["frame_decision"] == "human_review_required"
    assert "coverage_gate_human_review" in f["decision_reasons"]
    queue = client.get("/api/events/review-queue").get_json()
    assert queue["count"] == 1 and queue["events"][0]["risk_type"] == "food_or_drink"


def test_server_unconfigured_key_mock_is_marked_not_failure(tmp_path):
    proj = _project(tmp_path)
    app = create_app(proj)
    client = app.test_client()
    # 不传 mock：无 key → get_llm 回落 MockLLM（真实 pipeline mock 分支，按文件名出演示 finding）
    data = _post(client, name="synth_ppe_missing_01.png", high_risk_experiment="true").get_json()
    assert data["ok"] is True and data["mode"] == "mock"
    assert data["analysis_failed"] is False
    assert data["llm_unconfigured"] is True and data["simulated"] is True
    assert data["routing"]["mode"] == "mock" and data["routing"]["simulated"] is True
    assert data["routing"]["unconfigured"] is True
    assert not any(f["risk_type"] == "analysis_failed" for f in data["findings"])
    assert data["decision"] == "human_review_required"  # 模拟结果不可自动确认，但不算分析失败
    # 显式 mock=true 时是「用户主动演示」，不算未配置
    data2 = _post(client, name="synth_ppe_missing_01.png", mock=True, high_risk_experiment="true").get_json()
    assert data2["routing"]["explicit_mock"] is True and data2["llm_unconfigured"] is False


def test_server_real_dispatch_unreachable_endpoint_fails_closed(tmp_path, monkeypatch):
    """真 pipeline + DispatcherLLM：把 base_url 指向本机不可达端口 → 必须 analysis_failed 进人审。"""
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "sk-test-fake")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("SAFETY_LLM_MODEL", "fake-model")
    monkeypatch.setenv("SAFETY_LLM_TIMEOUT", "1")
    monkeypatch.setenv("SAFETY_MODEL_DISPATCH", "1")
    monkeypatch.setattr(md, "load_registry", lambda *a, **k: {"schema_version": 1, "models": []})
    proj = _project(tmp_path)
    # r896 CT-01 final：未知价会在发请求前拒绝；本例要测不可达端点的 dispatch 失败路径，
    # 给 fake-model 配一个已知价（测试价，非真实报价）。
    price_path = proj / "configs" / "model_prices_r885.json"
    if not price_path.exists():
        shutil.copyfile(ROOT / "configs" / "model_prices_r885.json", price_path)
    price_doc = json.loads(price_path.read_text(encoding="utf-8"))
    price_doc.setdefault("models", {})["fake-model"] = {
        "input_usd_per_1m": 0.2, "output_usd_per_1m": 0.8,
        "confidence": "low", "source": "test_fixture", "note": "CT-01 reservation test price",
    }
    price_path.write_text(json.dumps(price_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    app = create_app(proj)
    client = app.test_client()
    res = _post(client, name="real_fail.png", scenario="chemistry_lab", high_risk_experiment="true")
    assert res.status_code == 200, res.get_data(as_text=True)
    data = res.get_json()
    assert data["analysis_failed"] is True, "模型失败不得被吞成 0 findings 的正常报告"
    assert data["analysis_errors"], "响应必须带 analysis_errors"
    assert data["findings"] and data["findings"][0]["risk_type"] == "analysis_failed"
    assert data["decision"] == "human_review_required"
    assert data["routing"]["enabled"] is True and data["routing"]["fallback"] == "human_review"
    assert data["routing"]["failed_calls"] >= 1 and data["routing"]["model_used"] is None
    assert data["routing"]["attempts_total"] >= 1
    queue = client.get("/api/events/review-queue").get_json()
    assert queue["count"] == 1 and queue["events"][0]["risk_type"] == "analysis_failed"
    # 进人审的是 analysis_failed（不是 0 findings 的安静通过）
    assert data["summary"]["analysis_failed"] is True and data["summary"]["pending_review"] == 1


def test_server_gateway_dispatch_preview_uses_current_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "sk-test-key")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", "https://open.bigmodel.cn/api/paas/v4")
    monkeypatch.setenv("SAFETY_LLM_MODEL", "glm-4v-flash")
    monkeypatch.setattr(md, "load_registry", lambda *a, **k: {"schema_version": 1, "models": []})
    client = create_app(_project(tmp_path)).test_client()
    data = client.get("/api/gateway_status").get_json()
    assert data["ok"] is True
    disp = data["route_preview"]["dispatch"]
    assert disp["primary"] == "settings_llm"
    assert disp["candidates"][0]["id"] == "settings_llm"
    assert disp["candidates"][0]["model"] == "glm-4v-flash"
    assert disp["candidates"][0]["source"] == "llm_settings"
    assert disp["configured_model"] == "glm-4v-flash"
    assert disp["fallback_chain"] == ["settings_llm", "human_review"]
    assert disp["policy"] == "auto"
    assert "sk-test-key" not in json.dumps(data, ensure_ascii=False)
    # 兼容：旧的 auto/local_only 预览仍在
    for policy in ("auto", "local_only"):
        for task in ("bbox", "risk"):
            assert "candidates" in data["route_preview"][policy][task]


def test_server_gateway_dispatch_preview_without_key_is_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(md, "load_registry", lambda *a, **k: {"schema_version": 1, "models": []})
    client = create_app(_project(tmp_path)).test_client()
    disp = client.get("/api/gateway_status").get_json()["route_preview"]["dispatch"]
    assert disp["candidates"] == [] and disp["primary"] is None
    assert disp["settings_candidate"]["included"] is False
    assert disp["fallback_chain"] == ["human_review"]


def test_server_run_ledger_appends_and_verify_detects_tamper(tmp_path):
    proj = _project(tmp_path)
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = _FakePool(_api_payload([copy.deepcopy(REAGENT_AUTO)]))
    client = app.test_client()
    d = _post(client).get_json()
    led = d["evidence_ledger"]
    assert led["ok"] is True and led["record_type"] == "analysis_run_r884" and led["index"] == 0
    assert led["record_hash"] and led["prev_hash"] == "0" * 64
    v1 = client.get("/api/evidence/verify").get_json()
    assert v1["ok"] is True and v1["n_records"] == 1 and v1["first_bad_index"] is None
    # 第二次分析 → 链上再一笔，prev 接上
    d2 = _post(client).get_json()
    assert d2["evidence_ledger"]["index"] == 1 and d2["evidence_ledger"]["prev_hash"] == led["record_hash"]
    v2 = client.get("/api/evidence/verify").get_json()
    assert v2["ok"] is True and v2["n_records"] == 2
    # 篡改临时账本里的一行 → verify 必须 ok=false
    ledger_path = proj / "reports" / "review_ledger" / "ledger.jsonl"
    lines = ledger_path.read_text(encoding="utf-8").splitlines()
    obj = json.loads(lines[0])
    obj["record"]["decision"] = "tampered"
    lines[0] = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    bad = client.get("/api/evidence/verify").get_json()
    assert bad["ok"] is False and bad["first_bad_index"] == 0


def test_server_md_rerender_uses_postprocessed_payload(tmp_path):
    proj = _project(tmp_path)
    findings = [
        {"risk_type": "ppe_missing", "severity": "medium", "status": "confirmed",
         "confidence": 0.9, "evidence": "no goggles", "recommendation": "wear goggles",
         "needs_human_review": False},
        {"risk_type": "food_or_drink", "severity": "high", "status": "confirmed",
         "confidence": 0.95, "evidence": "cup on bench", "recommendation": "remove cup",
         "needs_human_review": False},
    ]
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = _FakePool(_api_payload(findings))
    client = app.test_client()
    data = _post(client, high_risk_experiment="false").get_json()
    # JSON 后处理：ppe 被豁免；food_or_drink 被 coverage 标人审
    assert [f["risk_type"] for f in data["findings"]] == ["food_or_drink"]
    assert data["findings"][0]["needs_human_review"] is True
    md = client.get(f"/api/report/{data['sample_id']}?format=md").get_data(as_text=True)
    assert "ppe_missing" not in md, "PPE 已豁免，Markdown 不应还报 ppe_missing（旧结论）"
    assert "food_or_drink" in md and "⚠ 需人工优先复核" in md
    assert "风险条目：1（其中高风险 1）" in md
    assert f"- 报告 ID：{data['report_id']}" in md
    assert str(data["report_id"]) in md
    # 同时落盘 md 文件也已重渲染
    saved_md = (proj / "reports" / "sessions" / data["report_id"] / f"{data['sample_id']}_report.md").read_text(encoding="utf-8")
    assert "ppe_missing" not in saved_md and "food_or_drink" in saved_md


def test_upload_name_with_spaces_and_brackets_is_addressable(tmp_path):
    proj = _project(tmp_path)
    app = create_app(proj)
    client = app.test_client()
    data = _post(client, name="IMG_1234 (1).png", mock=True, high_risk_experiment="true").get_json()
    assert data["ok"] is True
    assert data["sample_id"] == "IMG_1234_1"
    assert data["original_filename"] == "IMG_1234 (1).png"
    assert client.get("/api/report/IMG_1234_1").status_code == 200
    md = client.get("/api/report/IMG_1234_1?format=md")
    assert md.status_code == 200
    assert client.get("/api/latest").status_code == 200
    # 含中文/井号的文件名也可寻址
    data2 = _post(client, name="实验 照片 #2.png", mock=True, high_risk_experiment="true").get_json()
    assert data2["sample_id"] and data2["sample_id"] == mw_sample_stem("实验 照片 #2")
    assert client.get(f"/api/report/{data2['sample_id']}").status_code == 200


def mw_sample_stem(name):
    from server import normalize_sample_stem
    return normalize_sample_stem(name)


def test_normalize_sample_stem_rules():
    from server import normalize_sample_stem as norm
    assert norm("IMG_1234 (1)") == "IMG_1234_1"
    assert norm("实验 照片 #2") == "实验_照片_2"
    assert norm("same_name") == "same_name"
    assert norm("  ..weird..  ") == "weird"
    assert norm("") == "sample"
    assert len(norm("a" * 200)) == 80


def test_anthropic_provider_only_defaults_to_anthropic_endpoint(tmp_path):
    import llm as llm_mod
    from llm import ANTHROPIC_DEFAULT_BASE_URL, ANTHROPIC_DEFAULT_MODEL
    env = {"SAFETY_LLM_PROVIDER": "anthropic", "SAFETY_LLM_API_KEY": "sk-ant-test"}
    # load_llm_settings 读 os.environ（不是入参 env）
    import os as _os
    old = {k: _os.environ.get(k) for k in env}
    try:
        _os.environ.update(env)
        for k in ("SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL"):
            _os.environ.pop(k, None)
        settings = llm_mod.load_llm_settings(tmp_path)  # tmp 无 llm_config → 用默认再被 provider 修正
        assert settings["base_url"] == ANTHROPIC_DEFAULT_BASE_URL
        assert settings["model"] == ANTHROPIC_DEFAULT_MODEL
        public = llm_mod.public_llm_settings(settings)
        assert public["protocol"] == "anthropic"
        client = llm_mod.build_vision_llm(settings)
        assert isinstance(client, llm_mod.AnthropicVisionLLM)
        assert client.base_url.rstrip("/") == ANTHROPIC_DEFAULT_BASE_URL.rstrip("/")
        # 只设 provider 不改 OpenAI 正常路径
        _os.environ["SAFETY_LLM_PROVIDER"] = "openai"
        plain = llm_mod.load_llm_settings(tmp_path)
        assert plain["base_url"] == "https://api.openai.com/v1"
    finally:
        for k, v in old.items():
            if v is None:
                _os.environ.pop(k, None)
            else:
                _os.environ[k] = v


def test_gui_static_wires_analysis_errors_decision_routing_and_dispatch_preview():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    for needle in ("analysisErrorsHtml", "analysis_errors", "analysis_failed",
                   "analysis_failed: '分析失败（需人工复核）'", "mainpathNoteHtml",
                   "decisionLabel", "routingBrief", "frame_decision", "rp.dispatch",
                   "renderGatewayDispatch", "当前配置实际调度候选", "主链判定", "告警候选（待人工确认）"):
        assert needle in html, f"GUI 缺少 r884 接线：{needle}"
    # 事件类型改类型下拉不应把 analysis_failed / normal 当可选正确类型
    assert "!['unknown', 'normal', 'analysis_failed'].includes(type)" in html
