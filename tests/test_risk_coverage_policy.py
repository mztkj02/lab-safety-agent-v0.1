"""Tests for risk coverage-gap policy r778 (food_or_drink / container_bulging abstain->human review)."""
import io, json, shutil, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT / "app"), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)
from risk_coverage_policy import apply_coverage_to_findings, coverage_for, load_policy, POLICY_TAG  # noqa: E402
flask = pytest.importorskip("flask")


def test_config_gaps_and_synthetic_rule():
    p = load_policy()
    assert p["version"] == "r778"
    gaps = [t for t, c in p["types"].items() if c["status"] == "coverage_gap"]
    assert set(gaps) == {"food_or_drink", "container_bulging"}
    assert p["synthetic"]["allowed_as_real_gold"] is False
    assert coverage_for("food_or_drink")["auto_positive_allowed"] is False
    assert coverage_for("reagent_management")["status"] == "covered"
    assert coverage_for("ppe_missing")["status"] == "policy_waived"


def test_apply_annotates_gap_and_unmapped_as_human_review():
    fs = [{"risk_type": "food_or_drink", "severity": "medium"}, {"risk_type": "container_bulging", "severity": "high"}, {"risk_type": "reagent_management", "severity": "high"}, {"risk_type": "something_new", "severity": "low"}, {"risk_type": "ppe_missing", "severity": "medium"}]
    before = json.dumps(fs, sort_keys=True)
    r = apply_coverage_to_findings(fs)
    assert json.dumps(fs, sort_keys=True) == before  # no mutation
    assert r["policy"] == POLICY_TAG and r["coverage_gap_count"] == 3
    by = {f["risk_type"]: f for f in r["findings"]}
    assert by["food_or_drink"]["coverage_gap"] is True and by["food_or_drink"]["auto_decision_allowed"] is False and by["food_or_drink"]["needs_human_review"] is True
    assert by["container_bulging"]["coverage_action"] == "human_review_abstain"
    assert by["something_new"]["coverage_status"] == "unmapped" and by["something_new"]["needs_human_review"] is True
    assert by["reagent_management"]["auto_decision_allowed"] is True and by["reagent_management"]["coverage_gap"] is False
    assert by["reagent_management"].get("needs_human_review") is None
    assert by["ppe_missing"]["coverage_status"] == "policy_waived" and by["ppe_missing"]["auto_decision_allowed"] is True
    assert r["auto_decision_allowed_count"] == 2
    assert r["synthetic_allowed_as_real_gold"] is False


def test_apply_empty_and_invalid():
    assert apply_coverage_to_findings([])["coverage_gap_count"] == 0
    with pytest.raises(TypeError):
        apply_coverage_to_findings("bad")


# ---- server integration ----
def _make_project(tmp_path):
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True); (root / "ui" / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    (root / "data").mkdir(); (root / "configs").mkdir(); (root / "versions").mkdir(); (root / "memory").mkdir(); (root / "rules").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    (root / "versions" / "rules_v0.1.json").write_text(json.dumps({"version": "v0.1", "rules": []}), encoding="utf-8")
    shutil.copy(ROOT / "rules" / "lab_safety_rules.json", root / "rules")
    return root


class _Report:
    def __init__(self, findings):
        self._findings = findings

    def to_dict(self):
        return {"sample_id": "x", "scenario": "chemistry_lab", "mode": "mock", "analysis_mode": "multi_agent", "strategy_version": "v0.1", "frame_count": 1, "duration_ms": 1, "model_calls": 0, "tool_calls": 0,
                "findings": [dict(f) for f in self._findings], "summary": {"total": len(self._findings), "effective": len(self._findings), "by_status": {"confirmed": len(self._findings)}, "by_severity": {}, "high_risk": 0, "needs_human_review": 0}, "conflicts": [], "traces": [], "analysis_errors": []}


class _Pool:
    def __init__(self, findings): self.findings = findings

    def analyze(self, *a, **k):
        out = k.get("output_dir")
        if out: Path(out).mkdir(parents=True, exist_ok=True)
        return _Report(self.findings)


def _post(client, findings):
    return client.post("/api/analyze", data={"file": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 32), "t.png"), "scenario": "chemistry_lab"}, content_type="multipart/form-data")


def test_server_marks_gap_findings_human_review(tmp_path):
    from server import create_app
    fs = [{"risk_type": "food_or_drink", "severity": "medium", "status": "confirmed", "needs_human_review": False}, {"risk_type": "container_bulging", "severity": "high", "status": "confirmed", "needs_human_review": False}, {"risk_type": "reagent_management", "severity": "high", "status": "confirmed", "needs_human_review": False}]
    app = create_app(_make_project(tmp_path)); app.config["PIPELINE_POOL"] = _Pool(fs); client = app.test_client()
    res = _post(client, fs); d = res.get_json(); assert res.status_code == 200 and d.get("ok")
    by = {f["risk_type"]: f for f in d["findings"]}
    assert by["food_or_drink"]["coverage_gap"] is True and by["food_or_drink"]["auto_decision_allowed"] is False and by["food_or_drink"]["needs_human_review"] is True
    assert by["container_bulging"]["coverage_gap"] is True and by["container_bulging"]["needs_human_review"] is True
    assert by["reagent_management"]["auto_decision_allowed"] is True
    assert d["coverage_gap_count"] == 2 and d["coverage_gap_flagged"] is True
    assert d["summary"]["needs_human_review"] == 2 and d["summary"]["coverage_gap_count"] == 2
    assert d["risk_coverage_policy"] == POLICY_TAG


def test_server_no_gap_no_flag(tmp_path):
    from server import create_app
    fs = [{"risk_type": "reagent_management", "severity": "high", "status": "confirmed", "needs_human_review": False}]
    app = create_app(_make_project(tmp_path)); app.config["PIPELINE_POOL"] = _Pool(fs); client = app.test_client()
    d = _post(client, fs).get_json()
    assert d["coverage_gap_count"] == 0 and d["coverage_gap_flagged"] is False
    assert d["summary"]["needs_human_review"] == 0 and d["findings"][0]["auto_decision_allowed"] is True
