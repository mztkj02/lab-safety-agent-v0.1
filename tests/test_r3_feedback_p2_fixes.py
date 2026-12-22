"""R3 src-feedback P2 回归：withdrawn 过滤、low_confidence 口径、hazard_class 改类重映射。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import feedback_tuning_r891 as ft  # noqa: E402
import selective_escalation as se  # noqa: E402
from lab_memory import LabInventory  # noqa: E402


def test_r3_fb_01_withdrawn_case_excluded_from_feedback(tmp_path):
    (tmp_path / "memory").mkdir()
    (tmp_path / "memory" / "cases.json").write_text(json.dumps([{
        "report_sample_id": "s1", "original_risk_type": "ppe_missing",
        "correct_risk_type": "ppe_missing", "reviewer": "alice",
        "created_at": "2026-12-21 10:00:00", "case_id": "c1", "review_id": "r1",
        "withdrawn": True,
    }]), encoding="utf-8")
    fb = ft.load_feedback(tmp_path)
    assert fb == []


def test_r3_fb_04_low_confidence_only_confirmed():
    cfg = se.EscalationConfig(enabled=True, trigger_policy="D")
    rejected = {"risk_type": "ppe_missing", "status": "rejected",
                "severity": "high", "confidence": 0.2}
    codes = se.finding_reasons(rejected, cfg)
    assert "low_confidence" not in codes
    assert "any_low_confidence" in codes


def test_r3_fb_06_hazard_class_change_remaps_risk_types(tmp_path):
    mem = LabInventory(tmp_path / "lab_inventory.json")
    mem.upsert("乙醇", hazard_class="flammable", state="liquid")
    out = mem.upsert("乙醇", hazard_class="acid")
    assert out["hazard_class"] == "acid"
    assert out["risk_types"] == ["reagent_management"]
