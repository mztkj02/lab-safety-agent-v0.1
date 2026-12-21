# -*- coding: utf-8 -*-
"""r896 pipeline 审计修复回归（PIPE-02/04/05/06）。

修前失败（先写测试再改）：
- PIPE-04 两个不同画面里只出现 1 个 → 被当「多数帧持续」+0.05；恰好一半也加成。
- PIPE-05 AlertDebouncer / MainpathOrchestrator 只看 camera streak，不看 risk_type：
  两个不同类型的一次性 auto 能凑成 streak=2 触发告警；触发记录只留末帧类型。
- PIPE-06 risk_judge_mainpath 的 auto_decision_allowed=False（以及 0/None/""/"false"）
  被 spill/packaging/reagent-storage 分支无视，judge_risks 仍返回 auto_candidate。
- PIPE-02 裸 pipeline 的 analysis_errors 没有落成 analysis_failed 伪 finding；
  MD 在模型失败且无 findings 时仍写「未识别到明确风险」。
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from models import AgentTrace, AnalysisReport, RiskFinding  # noqa: E402
from pipeline import SafetyAnalysisPipeline  # noqa: E402
import mainpath_wiring_r884 as mw  # noqa: E402
import risk_judge_mainpath as rj  # noqa: E402
from mainpath_orchestrator_r788 import AUTO, MainpathOrchestrator  # noqa: E402


# ---------------------------------------------------------------------------
# PIPE-04：时间融合的「多数」边界
# ---------------------------------------------------------------------------

def _imgs(tmp_path: Path, names):
    """写内容互不相同的假帧（同一文件名内容即同一画面）。"""
    frames = []
    for idx, name in enumerate(names):
        p = tmp_path / name
        p.write_bytes(name.encode("utf-8"))
        frames.append((p, float(idx)))
    return frames


def _finding(confidence: float = 0.8, risk_type: str = "flammable_near_heat") -> RiskFinding:
    return RiskFinding(
        risk_type=risk_type, severity="high", evidence="可见证据描述足够长",
        confidence=confidence, status="confirmed",
    )


def test_temporal_fuse_two_scenes_one_hit_is_transient_not_persistent(tmp_path):
    frames = _imgs(tmp_path, ["a.jpg", "b.jpg"])
    merged = SafetyAnalysisPipeline._temporal_fuse(
        [(0, "a.jpg", [_finding()]), (1, "b.jpg", [])], frames,
    )
    item = merged[0]
    assert item.persistence == 0.5
    assert item.status == "uncertain", "1/2 不是多数，应走瞬态降级"
    assert item.confidence < 0.8, "不得 +0.05"
    assert item.needs_human_review is True
    assert "多数帧" not in item.uncertainty
    assert "persistent" not in json.dumps(item.arbitration, ensure_ascii=False)


def test_temporal_fuse_two_scenes_both_hits_still_boost(tmp_path):
    frames = _imgs(tmp_path, ["a.jpg", "b.jpg"])
    merged = SafetyAnalysisPipeline._temporal_fuse(
        [(0, "a.jpg", [_finding()]), (1, "b.jpg", [_finding()])], frames,
    )
    item = merged[0]
    assert item.persistence == 1.0
    assert item.confidence == pytest.approx(0.85)
    assert item.status == "confirmed"


def test_temporal_fuse_exact_half_is_not_majority(tmp_path):
    frames = _imgs(tmp_path, ["a.jpg", "b.jpg", "c.jpg", "d.jpg"])
    merged = SafetyAnalysisPipeline._temporal_fuse(
        [(0, "a.jpg", [_finding()]), (1, "b.jpg", [_finding()]), (2, "c.jpg", []), (3, "d.jpg", [])],
        frames,
    )
    item = merged[0]
    assert item.persistence == 0.5
    assert item.confidence == pytest.approx(0.8 * 0.7, abs=0.01)
    assert item.status == "uncertain"
    assert "多数帧" not in item.uncertainty


# ---------------------------------------------------------------------------
# PIPE-05：streak 不能跨 risk_type 拼凑，告警记录保存本轮并集
# ---------------------------------------------------------------------------

def test_alert_debouncer_disjoint_risk_types_do_not_make_streak(tmp_path):
    base = tmp_path / "alerts"
    d = mw.AlertDebouncer(base, debounce_frames=2)
    r1 = d.observe(camera_id="cam1", report_id="r1", decision=mw.AUTO,
                   risk_types=["reagent_management"], content_hash="h1")
    assert r1["consecutive_auto_frames"] == 1 and r1["alert_triggered"] is False
    r2 = d.observe(camera_id="cam1", report_id="r2", decision=mw.AUTO,
                   risk_types=["spill_or_obstruction"], content_hash="h2")
    assert r2["consecutive_auto_frames"] == 1, "不同类型不能把 streak 累到 2"
    assert r2["alert_triggered"] is False
    assert not (base / "alerts.jsonl").exists(), "不同类型的一次性候选不得触发告警"
    assert d.snapshot()["cameras"]["cam1"]["streak"] == 1

    # 同一个新类型再连续一帧（r2/r3 同类）才构成该类型的 2 帧
    r3 = d.observe(camera_id="cam1", report_id="r3", decision=mw.AUTO,
                   risk_types=["spill_or_obstruction"], content_hash="h3")
    assert r3["consecutive_auto_frames"] == 2 and r3["alert_triggered"] is True
    rec = json.loads((base / "alerts.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert rec["risk_types"] == ["spill_or_obstruction"]


def test_alert_debouncer_overlapping_risk_types_union_is_recorded(tmp_path):
    base = tmp_path / "alerts"
    d = mw.AlertDebouncer(base, debounce_frames=2)
    d.observe(camera_id="cam1", report_id="r1", decision=mw.AUTO,
              risk_types=["reagent_management"], content_hash="h1")
    r2 = d.observe(camera_id="cam1", report_id="r2", decision=mw.AUTO,
                   risk_types=["reagent_management", "spill_or_obstruction"], content_hash="h2")
    assert r2["alert_triggered"] is True, "有交集（reagent_management）应延续"
    rec = json.loads((base / "alerts.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert rec["risk_types"] == ["reagent_management", "spill_or_obstruction"], "告警应保留本轮贡献过的类型并集"


def _orc_frame(ts: float, risk_type: str) -> dict:
    return {
        "timestamp_s": float(ts), "frame_id": f"f{ts}", "camera_id": "cam1", "track_id": "t1",
        "candidates": [{
            "risk_type": risk_type, "source": "r896-test", "status": "yes", "confidence": 0.95,
            "auto_decision_allowed": True, "evidence": {"bbox": [1, 2, 3, 4]},
        }],
    }


def test_orchestrator_disjoint_risk_types_do_not_make_streak():
    orch = MainpathOrchestrator(debounce_frames=2)
    o1 = orch.process_frame(_orc_frame(0.0, "reagent_management"))
    o2 = orch.process_frame(_orc_frame(1.0, "spill_or_obstruction"))
    assert o1["frame_decision"] == AUTO and o2["frame_decision"] == AUTO
    assert o2["debounce"]["consecutive_auto_frames"] == 1
    assert o2["alert_triggered_this_frame"] is False
    assert o2["alert_candidate"] is None
    o3 = orch.process_frame(_orc_frame(2.0, "spill_or_obstruction"))
    assert o3["debounce"]["consecutive_auto_frames"] == 2 and o3["alert_triggered_this_frame"] is True
    assert o3["alert_candidate"]["risk_types"] == ["spill_or_obstruction"]


# ---------------------------------------------------------------------------
# PIPE-06：judge_risks 的 auto 标志必须 fail-closed
# ---------------------------------------------------------------------------

_BAD_AUTO_VALUES = [False, 0, None, "", "false"]


def _spill_claim(auto_flag):
    return {
        "risk_type": "spill_or_obstruction", "prediction_status": "yes",
        "auto_decision_allowed": auto_flag, "confidence": 0.9,
        "evidence": "visible liquid spill on bench",
    }


@pytest.mark.parametrize("flag", _BAD_AUTO_VALUES)
def test_judge_spill_never_auto_when_auto_not_allowed(flag):
    res = rj.judge_risks(_spill_claim(flag))
    assert res["decision"] != "auto_candidate"
    assert res["per_type"].get("spill_or_obstruction", {}).get("decision") == "human_review"


@pytest.mark.parametrize("flag", _BAD_AUTO_VALUES)
def test_judge_packaging_damage_never_auto_when_auto_not_allowed(flag):
    claim = {
        "risk_type": "packaging_damage", "prediction_status": "yes",
        "auto_decision_allowed": flag, "confidence": 0.9, "evidence": "broken beaker on bench",
        "facts": {"broken": True},
    }
    res = rj.judge_risks(claim)
    assert res["decision"] != "auto_candidate"
    assert res["per_type"].get("packaging_damage", {}).get("decision") == "human_review"


def test_judge_reagent_storage_label_missing_respects_auto_false():
    claim = {
        "risk_type": "reagent_management", "prediction_status": "yes",
        "auto_decision_allowed": False, "confidence": 0.9, "evidence": "unlabeled reagent bottle",
        "facts": {"vessel_type": "reagent_bottle", "label_state": "missing"},
    }
    res = rj.judge_risks(claim)
    assert res["per_type"].get("reagent_management", {}).get("decision") == "human_review"


def test_judge_auto_true_still_allows_visible_spill():
    res = rj.judge_risks(_spill_claim(True))
    assert res["decision"] == "auto_candidate"
    assert res["per_type"]["spill_or_obstruction"]["decision"] == "auto_candidate"


def test_judge_missing_auto_flag_keeps_legacy_default_allow():
    claim = {"risk_type": "spill_or_obstruction", "prediction_status": "yes",
             "evidence": "visible liquid spill on bench"}
    assert rj.judge_risks(claim)["decision"] == "auto_candidate"


# ---------------------------------------------------------------------------
# PIPE-02：裸 pipeline（CLI）模型失败必须落成 analysis_failed，MD 不得说「未识别」
# ---------------------------------------------------------------------------

def test_render_markdown_surfaces_analysis_errors_instead_of_no_risk():
    report = AnalysisReport(
        sample_id="s", input_path="x.png", scenario="chemistry_lab", mode="api",
        strategy_version="v", findings=[],
        traces=[AgentTrace(agent="感知 Agent", input_summary="img",
                           output_summary="感知步骤失败，本帧结果不可用", error="HTTP 429")],
        analysis_errors=["感知 Agent：HTTP 429"],
    )
    md = SafetyAnalysisPipeline._render_markdown(report)
    assert "分析失败" in md
    assert "HTTP 429" in md
    assert "未识别到明确风险" not in md


def test_pipeline_analyze_appends_analysis_failed_for_bare_cli_path(project_root, tmp_path, monkeypatch):
    """不经过 server 的 wire_analysis：裸 pipeline 也要把 trace.error 变成人审条目。"""
    sample = tmp_path / "fail_case.png"
    shutil.copyfile(project_root / "data" / "dev" / "ppe_example.jpg", sample)
    pipeline = SafetyAnalysisPipeline(
        project_root, project_root / "configs" / "strategy_current.json", force_mock=True,
    )
    monkeypatch.setattr(pipeline.llm, "mode", "api")  # 模拟真实（非 mock）模型失败
    monkeypatch.setattr(pipeline, "_recognize_frame_items", lambda image_path: ([], "", []))
    err_trace = AgentTrace(
        agent="感知 Agent", input_summary="img", output_summary="感知步骤失败，本帧结果不可用",
        error="HTTP 429",
    )
    monkeypatch.setattr(pipeline, "_analyze_frame", lambda *a, **k: ([], [err_trace]))

    report = pipeline.analyze(sample, "chemistry_lab", tmp_path / "out")

    assert report.mode == "api"
    assert report.analysis_errors and "HTTP 429" in report.analysis_errors[0]
    failed = [f for f in report.findings if f.risk_type == "analysis_failed"]
    assert len(failed) == 1, "裸 pipeline 也要追加 analysis_failed 伪 finding"
    assert failed[0].needs_human_review is True and failed[0].status == "uncertain"
    assert report.summary()["needs_human_review"] == 1
    md = (tmp_path / "out" / f"{sample.stem}_report.md").read_text(encoding="utf-8")
    assert "HTTP 429" in md and "未识别到明确风险" not in md
    saved = json.loads((tmp_path / "out" / f"{sample.stem}_report.json").read_text(encoding="utf-8"))
    assert any(f["risk_type"] == "analysis_failed" for f in saved["findings"])


def test_wire_analysis_enriches_pipeline_stub_and_clears_coverage_gap():
    """server 先 coverage 再 wire：pipeline 的 analysis_failed 精简 stub 要补全且不残留 gap 计数。"""
    stub = {
        "risk_type": "analysis_failed", "severity": "high", "status": "uncertain",
        "evidence": "本次分析未完成（模型调用失败…）", "location": "整帧", "confidence": 0.0,
        "uncertainty": "", "recommendation": "", "needs_human_review": True,
        "coverage_status": "unmapped", "coverage_gap": True, "auto_decision_allowed": False,
    }
    payload = {
        "report_id": "rid-stub", "mode": "api", "analysis_errors": ["感知 Agent：HTTP 429"],
        "findings": [stub],
        "summary": {"total": 1, "needs_human_review": 1, "coverage_gap_count": 1},
        "coverage_gap_count": 1, "coverage_gap_flagged": True,
        "coverage_gap_findings": [{"risk_type": "analysis_failed", "sample_id": None, "status": "unmapped"}],
    }
    mw.wire_analysis(payload, has_api_key=True, camera_id="cam1", alerts_dir=None)
    f = payload["findings"][0]
    assert f["risk_type"] == "analysis_failed"
    assert f["analysis_failed"] is True and f["source"] == "analysis_error"
    assert f["coverage_status"] == "analysis_failed" and f["coverage_gap"] is False
    assert f["auto_decision_allowed"] is False and f["needs_human_review"] is True
    assert payload["coverage_gap_count"] == 0 and payload["coverage_gap_flagged"] is False
    assert payload["coverage_gap_findings"] == []
    assert payload["summary"].get("coverage_gap_count", 0) == 0
    assert payload["decision"] == "human_review_required"
    assert len([x for x in payload["findings"] if x["risk_type"] == "analysis_failed"]) == 1
