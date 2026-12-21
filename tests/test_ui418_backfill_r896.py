# -*- coding: utf-8 -*-
"""UI4-18 / UX-05 旧报告回填与 PDF 显示同口径回归（离线）。"""
import copy
import json
from pathlib import Path

import pytest

import backfill_ui418_llm_status_r896 as bf
import report_pdf_r875 as rpt
from llm_trace_display_r896 import trace_display_conflicts, trace_llm_status_text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OLD_FAILURE = "风险分析 Agent 的模型调用失败，已回退为规则默认等级。"
DEMO = "演示：未调用真实模型，按规则默认等级。"


def _trace(agent, conflicts=None):
    return {
        "agent": agent,
        "input_summary": "in",
        "output_summary": "out",
        "tool_calls": [],
        "conflicts": list(conflicts or []),
        "duration_ms": 12,
        "error": "",
    }


def _report(mode="mock", *, with_status=False, status="skipped_not_enabled", attempted=False):
    risk = _trace("风险分析 Agent", [OLD_FAILURE] if mode == "mock" else [])
    if with_status:
        risk.update({
            "llm_status": status,
            "llm_attempted": attempted,
            "llm_status_source": "unit_test",
        })
    return {
        "sample_id": "ui418_old_mock",
        "input_path": "",
        "scenario": "chemistry_lab",
        "mode": mode,
        "analysis_mode": "multi_agent",
        "strategy_version": "v0.9-rules-fast",
        "generated_at": "2026-12-11 11:00:59",
        "duration_ms": 43,
        "frame_count": 1,
        "model_calls": 3,
        "tool_calls": 2,
        "summary": {
            "total": 1, "effective": 1, "high_risk": 1, "needs_human_review": 1,
            "conflict_count": 0, "by_status": {"confirmed": 1},
        },
        "findings": [{
            "risk_type": "ppe_missing", "severity": "high", "status": "confirmed",
            "confidence": 0.8, "evidence": "实验台前人员未戴护目镜",
            "location": "实验台", "recommendation": "",
        }],
        "conflicts": [],
        "analysis_errors": [],
        "traces": [
            _trace("场景感知 Agent"),
            risk,
            _trace("证据复核 Agent"),
        ],
        "disclaimer": "本结果用于教学与辅助分析，必须人工复核。",
    }


def test_trace_llm_status_text_matches_ui_mapping():
    assert trace_llm_status_text({"llm_status": "skipped_not_enabled"}) == DEMO
    assert trace_llm_status_text({"llm_status": "failed_exception"}) == "模型调用失败（真实调用异常）。"
    assert trace_llm_status_text({"llm_status": "invalid_json"}) == "模型返回无法解析（已尝试调用）。"
    assert trace_llm_status_text({"llm_status": "ok"}) == "已调用成功。"
    assert trace_llm_status_text({"llm_attempted": True}) == "已尝试调用模型。"
    assert trace_llm_status_text({"llm_attempted": False}) == DEMO
    assert trace_llm_status_text({}, "mock") == DEMO
    assert trace_llm_status_text({}, "api") == ""


def test_trace_display_conflicts_normalizes_only_proven_skip():
    assert trace_display_conflicts({"llm_status": "skipped_not_enabled", "conflicts": [OLD_FAILURE]}, "mock") == [DEMO]
    assert trace_display_conflicts({"llm_attempted": False, "conflicts": [OLD_FAILURE]}, "api") == [DEMO]
    assert trace_display_conflicts({"conflicts": [OLD_FAILURE]}, "mock") == [DEMO]
    # api without fields is unverified: never rewrite the historical text.
    assert trace_display_conflicts({"conflicts": [OLD_FAILURE]}, "api") == [OLD_FAILURE]
    assert trace_display_conflicts({"llm_status": "failed_exception", "conflicts": [OLD_FAILURE]}, "api") == [OLD_FAILURE]
    advice = "处置建议模型调用失败，保留确定性规则建议。"
    assert trace_display_conflicts({"llm_status": "skipped_not_enabled", "conflicts": [advice]}, "mock") == [
        "演示：未调用真实模型，保留确定性规则建议。"
    ]


def test_backfill_report_adds_fields_only_to_risk_trace_and_preserves_original_conflict():
    original = _report("mock")
    snapshot = copy.deepcopy(original)
    out, added = bf.backfill_report(original)

    assert len(added) == 1 and added[0]["trace_index"] == 1
    risk = out["traces"][1]
    assert risk["llm_status"] == "skipped_not_enabled"
    assert risk["llm_attempted"] is False
    assert risk["llm_status_source"] == "backfill_legacy_mock"
    assert risk["conflicts"] == [OLD_FAILURE], "original conflict text must remain untouched for audit"
    assert "llm_status" not in out["traces"][0] and "llm_status" not in out["traces"][2]
    # Source dict is not mutated; verdict/confidence/findings untouched.
    assert original == snapshot
    assert out["findings"] == original["findings"]
    assert out["findings"][0]["severity"] == "high" and out["findings"][0]["confidence"] == 0.8


def test_backfill_run_is_idempotent_with_backup_and_unknown_api_untouched(tmp_path):
    sessions = tmp_path / "reports" / "sessions"
    mock_dir = sessions / "old_mock"
    api_dir = sessions / "old_api"
    mock_dir.mkdir(parents=True)
    api_dir.mkdir(parents=True)
    mock_path = mock_dir / "old_mock_report.json"
    api_path = api_dir / "old_api_report.json"
    mock_bytes = json.dumps(_report("mock"), ensure_ascii=False, indent=2).encode("utf-8")
    api_bytes = json.dumps(_report("api"), ensure_ascii=False, indent=2).encode("utf-8")
    mock_path.write_bytes(mock_bytes)
    api_path.write_bytes(api_bytes)
    backup_dir = tmp_path / "backup"
    manifest_path = tmp_path / "manifest.json"

    first = bf.run_backfill(sessions, backup_dir=backup_dir, manifest_path=manifest_path, apply=True)

    assert first["backfilled"] == 1 and first["unknown"] == 1
    after_mock = mock_path.read_bytes()
    assert after_mock != mock_bytes
    assert api_path.read_bytes() == api_bytes, "api report without evidence must stay byte-identical"
    data = json.loads(after_mock)
    assert data["traces"][1]["llm_status_source"] == "backfill_legacy_mock"
    assert data["findings"] == _report("mock")["findings"]
    backups = list(backup_dir.rglob("*.bak"))
    assert backups and any(b.read_bytes() == mock_bytes for b in backups)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = {e["path"].replace("\\", "/"): e for e in manifest["reports"]}
    assert any(e["action"] == "backfilled" for e in entries.values())
    assert any(e["action"] == "unknown" for e in entries.values())

    second = bf.run_backfill(sessions, backup_dir=backup_dir, manifest_path=manifest_path, apply=True)
    assert second["backfilled"] == 0
    assert mock_path.read_bytes() == after_mock, "second run must not rewrite or reformat the report"
    assert api_path.read_bytes() == api_bytes
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["stats"]["backfilled"] == 1


def test_dry_run_does_not_write(tmp_path):
    sessions = tmp_path / "reports" / "sessions"
    (sessions / "old").mkdir(parents=True)
    path = sessions / "old" / "old_mock_report.json"
    raw = json.dumps(_report("mock"), ensure_ascii=False).encode("utf-8")
    path.write_bytes(raw)
    manifest_path = tmp_path / "manifest.json"
    backup_dir = tmp_path / "backup"

    summary = bf.run_backfill(sessions, backup_dir=backup_dir, manifest_path=manifest_path, apply=False)

    assert summary["would_backfill"] == 1
    assert path.read_bytes() == raw
    assert not manifest_path.exists()
    assert not backup_dir.exists()


def test_old_mock_pdf_does_not_show_failure_and_uses_demo_wording():
    html = rpt.build_report_html(_report("mock"), root=PROJECT_ROOT, include_image=False)
    assert "模型调用失败" not in html
    assert DEMO in html
    assert "模拟调用" in html and "未真实调用" in html
    assert "模型调用：3 次" not in html


def test_old_api_pdf_without_evidence_keeps_real_failure_wording():
    html = rpt.build_report_html(_report("api"), root=PROJECT_ROOT, include_image=False)
    # No evidence that this old API trace was skipped; PDF must not invent the demo wording.
    assert DEMO not in html
    assert "未记录" in html


def test_new_failed_exception_pdf_keeps_failure_status_and_conflict():
    data = _report("api", with_status=True, status="failed_exception", attempted=True)
    data["traces"][1]["conflicts"] = [OLD_FAILURE]
    html = rpt.build_report_html(data, root=PROJECT_ROOT, include_image=False)
    assert "模型调用失败（真实调用异常）。" in html
    assert OLD_FAILURE in html
    assert DEMO not in html


def test_new_invalid_json_and_ok_pdf_status_texts():
    invalid = _report("api", with_status=True, status="invalid_json", attempted=True)
    assert "模型返回无法解析（已尝试调用）。" in rpt.build_report_html(invalid, root=PROJECT_ROOT, include_image=False)
    ok = _report("api", with_status=True, status="ok", attempted=True)
    assert "已调用成功。" in rpt.build_report_html(ok, root=PROJECT_ROOT, include_image=False)


def test_existing_llm_status_report_is_not_overwritten(tmp_path):
    data = _report("mock", with_status=True, status="ok", attempted=True)
    out, added = bf.backfill_report(data)
    assert added == []
    assert out["traces"][1]["llm_status"] == "ok"
    assert out["traces"][1]["llm_status_source"] == "unit_test"
    assert out["traces"][1]["llm_attempted"] is True
