"""Post-arbitration audit writeback tests for optional/other post-processing paths."""

from pathlib import Path

from agents import evidence_recheck
from models import RiskFinding
from pipeline import SafetyAnalysisPipeline
from post_arbitration_audit import (
    annotate_post_arbitration,
    downgrade_with_audit,
    ensure_post_arbitration_audit,
)


def base_finding(**overrides):
    row = dict(
        risk_type="flammable_near_heat", status="confirmed", severity="high",
        confidence=0.9, evidence="酒精灯附近可能有溶剂瓶", location="通风橱",
        rule_id="RR-FLAMMABLE-HEAT-001", rule_ids=["RR-FLAMMABLE-HEAT-001"],
        rule_status="confirmed", review_verdict="confirmed", needs_human_review=False,
        arbitration={
            "input": {"rule_id": "RR-FLAMMABLE-HEAT-001", "status": "confirmed"},
            "review_opinion": {"verdict": "confirmed", "reason": "通过阈值复核", "source": "deterministic"},
            "selected_source": "rules",
            "reason": "复核未改变规则结论",
        },
    )
    row.update(overrides)
    return RiskFinding(**row)


def test_downgrade_with_audit_writes_back_all_state_and_audit():
    finding = base_finding()
    downgrade_with_audit(
        finding, source="goggles_detected_veto", reason="检测器检到护目镜",
        review_verdict="goggles_detected_veto", confidence_cap=0.49,
        append_uncertainty="检测器在画面中检到护目镜，按保守口径降级",
    )
    assert (finding.status, finding.severity, finding.rule_status) == ("uncertain", "uncertain", "uncertain")
    assert finding.confidence == 0.49
    assert finding.needs_human_review is True
    assert finding.review_verdict == "goggles_detected_veto"
    assert "检测器在画面中检到护目镜" in finding.uncertainty
    audit = finding.arbitration
    assert audit["input"]["rule_id"] == "RR-FLAMMABLE-HEAT-001"
    assert audit["review_opinion"]["verdict"] == "uncertain"
    assert audit["review_opinion"]["source"] == "goggles_detected_veto"
    assert audit["selected_source"] == "goggles_detected_veto"
    assert audit["post_arbitration"]["before"]["status"] == "confirmed"
    assert audit["post_arbitration"]["before"]["confidence"] == 0.9
    assert audit["post_arbitration"]["after"]["status"] == "uncertain"


def test_ensure_audit_fills_missing_but_keeps_existing_review():
    added = RiskFinding(risk_type="ppe_missing", status="uncertain", severity="medium",
                        confidence=0.85, rule_ids=["PPE-ZOOM"])
    ensure_post_arbitration_audit(added, source="ppe_zoom:second_opinion",
                                  action="append_uncertain", reason="头部裁剪复核仅作第二意见")
    assert added.arbitration["review_opinion"]["verdict"] == "uncertain"
    assert added.arbitration["selected_source"] == "ppe_zoom:second_opinion"
    assert added.arbitration["input"]["rule_id"] == "PPE-ZOOM"
    assert added.arbitration["post_arbitration"]["action"] == "append_uncertain"

    existing = base_finding(arbitration={
        "input": {"rule_id": "RR-X"},
        "review_opinion": {"verdict": "confirmed", "reason": "原复核", "source": "rules"},
        "selected_source": "rules", "reason": "原结论",
    })
    ensure_post_arbitration_audit(existing, source="ppe_zoom:rule_reentry",
                                  action="rule_reentry", reason="重入规则")
    assert existing.arbitration["review_opinion"]["source"] == "rules"
    assert existing.arbitration["selected_source"] == "rules"
    assert existing.arbitration["reason"] == "原结论"
    assert existing.arbitration["post_arbitration"]["action"] == "rule_reentry"


def test_annotate_post_arbitration_does_not_change_state():
    finding = base_finding()
    annotate_post_arbitration(finding, source="temporal_fusion:persistent",
                              action="confidence_bonus", reason="持续出现",
                              before={"confidence": 0.85, "status": "confirmed"})
    assert (finding.status, finding.severity, finding.confidence) == ("confirmed", "high", 0.9)
    assert finding.arbitration["post_arbitration"]["before"]["confidence"] == 0.85
    assert finding.arbitration["post_arbitration"]["after"]["confidence"] == 0.9


class RecheckLLM:
    def analyze_images(self, prompt, images, task="perception"):
        assert task == "evidence_recheck"
        return {"results": [{"index": 0, "visible": False, "reason": "只看到反光，没有液流"}]}


def test_evidence_recheck_downgrade_writes_arbitration():
    finding = base_finding(risk_type="spill_or_obstruction", evidence="地面可能有水渍",
                           rule_id="RR-SPILL-001", rule_ids=["RR-SPILL-001"])
    out = evidence_recheck(RecheckLLM(), [finding], Path("x.jpg"))
    assert out[0].status == "uncertain"
    assert out[0].severity == "uncertain"
    assert out[0].review_verdict == "recheck_rejected"
    assert out[0].needs_human_review is True
    assert out[0].confidence == 0.9
    assert out[0].arbitration["selected_source"] == "evidence_recheck"
    assert out[0].arbitration["review_opinion"]["verdict"] == "uncertain"
    assert out[0].arbitration["post_arbitration"]["before"]["status"] == "confirmed"
    assert "只看到反光" in out[0].arbitration["reason"]


def test_temporal_transient_downgrade_writes_arbitration(tmp_path):
    frames = []
    for idx in range(4):
        path = tmp_path / f"f{idx}.jpg"
        path.write_bytes(f"distinct-frame-{idx}".encode())
        frames.append((path, float(idx)))
    original = base_finding(
        risk_type="ppe_missing", severity="medium", confidence=0.8,
        rule_id="RR-PPE-MISSING-001", rule_ids=["RR-PPE-MISSING-001"], evidence="未戴护目镜",
        arbitration={
            "input": {"rule_id": "RR-PPE-MISSING-001"},
            "review_opinion": {"verdict": "confirmed", "reason": "通过阈值复核", "source": "deterministic"},
            "selected_source": "rules", "reason": "复核未改变规则结论",
        },
    )
    merged = SafetyAnalysisPipeline._temporal_fuse(
        [(1, "f1.jpg", [original])], frames,
    )
    item = merged[0]
    assert item.status == "uncertain"
    assert item.needs_human_review is True
    assert item.confidence < 0.8
    assert item.arbitration["selected_source"] == "temporal_fusion:transient"
    assert item.arbitration["review_opinion"]["verdict"] == "uncertain"
    assert item.arbitration["post_arbitration"]["before"]["status"] == "confirmed"
    assert item.arbitration["post_arbitration"]["before"]["confidence"] == 0.8
    assert item.arbitration["input"]["rule_id"] == "RR-PPE-MISSING-001"


def test_temporal_persistent_confidence_bonus_is_audited_without_state_change(tmp_path):
    frames = []
    for idx in range(4):
        path = tmp_path / f"g{idx}.jpg"
        path.write_bytes(f"other-frame-{idx}".encode())
        frames.append((path, float(idx)))
    row = base_finding(risk_type="spill_or_obstruction", severity="medium", confidence=0.8,
                       rule_id="RR-SPILL-001", rule_ids=["RR-SPILL-001"], evidence="地面液流")
    merged = SafetyAnalysisPipeline._temporal_fuse(
        [(0, "g0.jpg", [row]), (1, "g1.jpg", [row]), (2, "g2.jpg", [row])], frames,
    )
    item = merged[0]
    assert item.status == "confirmed"
    assert item.confidence == 0.85
    assert item.arbitration["post_arbitration"]["source"] == "temporal_fusion:persistent"
    assert item.arbitration["post_arbitration"]["before"]["confidence"] == 0.8
    assert item.arbitration["post_arbitration"]["after"]["confidence"] == 0.85
