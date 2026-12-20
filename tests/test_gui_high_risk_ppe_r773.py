"""r773 GUI/server tests: "此时为高危实验" toggle gates PPE exemption."""
import io, json, shutil, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT / "app"), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)
flask = pytest.importorskip("flask")
from server import create_app  # noqa: E402


def _make_project(tmp_path):
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True); (root / "ui" / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    (root / "data").mkdir(); (root / "configs").mkdir(); (root / "versions").mkdir(); (root / "memory").mkdir(); (root / "rules").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    (root / "versions" / "rules_v0.1.json").write_text(json.dumps({"version": "v0.1", "rules": []}), encoding="utf-8")
    shutil.copy(ROOT / "rules" / "lab_safety_rules.json", root / "rules")
    return root


def _findings():
    return [
        {"risk_type": "ppe_missing", "severity": "medium", "evidence": "no goggles", "status": "confirmed", "needs_human_review": False},
        {"risk_type": "reagent_management", "severity": "high", "evidence": "unlabeled bottle", "status": "confirmed", "needs_human_review": False},
    ]


class _DummyReport:
    def __init__(self):
        self.findings = _findings()

    def to_dict(self):
        return {"sample_id": "x", "scenario": "chemistry_lab", "mode": "mock", "analysis_mode": "multi_agent", "strategy_version": "v0.1", "frame_count": 1,
                "duration_ms": 1, "model_calls": 0, "tool_calls": 0, "findings": _findings(),
                "summary": {"total": 2, "effective": 2, "by_status": {"confirmed": 2}, "by_severity": {"medium": 1, "high": 1}, "high_risk": 1, "needs_human_review": 0},
                "conflicts": [], "traces": [], "analysis_errors": []}


class _DummyPool:
    def analyze(self, *a, **k):
        out = k.get("output_dir")
        if out:
            Path(out).mkdir(parents=True, exist_ok=True)
        return _DummyReport()


def _post(client, high):
    return client.post("/api/analyze", data={"file": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 32), "t.png"), "scenario": "chemistry_lab", "high_risk_experiment": "true" if high else "false"}, content_type="multipart/form-data")


def test_gui_toggle_and_submit_field():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert 'id="highRiskExperiment"' in html and "此时为高危实验" in html
    assert "PPE缺失豁免" in html and "才要求PPE全套" in html
    assert "fd.append('high_risk_experiment', $('highRiskExperiment').checked ? 'true' : 'false')" in html


def test_analyze_default_waives_ppe_finding(tmp_path):
    app = create_app(_make_project(tmp_path)); app.config["PIPELINE_POOL"] = _DummyPool(); client = app.test_client()
    res = _post(client, False); data = res.get_json(); assert res.status_code == 200 and data.get("ok")
    assert [f["risk_type"] for f in data["findings"]] == ["reagent_management"]
    assert len(data["ppe_exempted_findings"]) == 1 and data["ppe_exempted_findings"][0]["ppe_exempted"] is True
    assert data["high_risk_experiment"] is False and data["experiment_risk_level"] == "unknown"
    assert data["ppe_exemption_policy"] == "ppe_exemption_policy_r773"
    assert data["summary"]["total"] == 1 and data["summary"]["effective"] == 1 and data["summary"]["ppe_exempted_count"] == 1
    assert data["summary"]["by_severity"].get("medium", 0) == 0 and data["summary"]["high_risk"] == 1


def test_analyze_high_risk_keeps_ppe_finding(tmp_path):
    app = create_app(_make_project(tmp_path)); app.config["PIPELINE_POOL"] = _DummyPool(); client = app.test_client()
    res = _post(client, True); data = res.get_json(); assert res.status_code == 200 and data.get("ok")
    assert sorted(f["risk_type"] for f in data["findings"]) == ["ppe_missing", "reagent_management"]
    assert data["ppe_exempted_findings"] == []
    assert data["high_risk_experiment"] is True and data["experiment_risk_level"] == "high"
    assert data["summary"]["total"] == 2 and data["summary"]["effective"] == 2
