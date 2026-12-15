from pipeline import SafetyAnalysisPipeline
from models import RiskFinding


def test_dedupe_findings_keeps_highest_confidence():
    findings = [
        RiskFinding(risk_type="spill_or_obstruction", rule_id="RR-SPILL-001", status="confirmed", source_image="a.jpg", confidence=0.7),
        RiskFinding(risk_type="spill_or_obstruction", rule_id="RR-SPILL-001", status="confirmed", source_image="a.jpg", confidence=0.9),
        RiskFinding(risk_type="spill_or_obstruction", rule_id="RR-SPILL-001", status="confirmed", source_image="b.jpg", confidence=0.8),
    ]
    result = SafetyAnalysisPipeline._dedupe_findings(findings)
    assert len(result) == 2
    assert max(row.confidence for row in result if row.source_image == "a.jpg") == 0.9
