"""R896 fixes for W3-SH-01..06 (shadow risks P1): red-first regression tests.

Only read-only/temporary fixtures: no network, no real reports/ledger data.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "src"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from autonomous_risk_orchestrator import compute_record_hash  # noqa: E402
from sensor_fusion import SensorEvent, fuse_events  # noqa: E402
from shadow_evidence_store import GENESIS, ShadowEvidenceStore  # noqa: E402
from src import autonomous_risk_shadow as ars  # noqa: E402
from src.risk_forecast import (  # noqa: E402
    RiskForecaster,
    _load_samples,
    evaluate_forecast,
)


# ---------------------------------------------------------------------------
# W3-SH-01: frame_meta sanitization must not stringify a nested dict/list
# ---------------------------------------------------------------------------
def test_w3_sh01_nested_forbidden_key_is_not_leaked():
    meta = {"a": {"b": {"c": {"d": {"e": {"payload": {"secret": "W3SH01_LEAK"}}}}}}}
    out = ars._sanitize_meta(meta)
    assert "W3SH01_LEAK" not in json.dumps(out, ensure_ascii=False)


def test_w3_sh01_nested_list_does_not_leak_and_normal_meta_survives():
    meta = {"a": {"b": {"c": {"d": {"e": {"payload": [{"token": "W3SH01_LIST"}]}}}}},
            "dataset": "keep", "nested": {"frame_id": "f1"}}
    out = ars._sanitize_meta(meta)
    assert "W3SH01_LIST" not in json.dumps(out, ensure_ascii=False)
    assert out["dataset"] == "keep" and out["nested"] == {"frame_id": "f1"}


# ---------------------------------------------------------------------------
# W3-SH-02/03: rollback must be all-or-nothing; verify must not mutate
# ---------------------------------------------------------------------------
def _seed_two_ledger_entries(store: ShadowEvidenceStore) -> None:
    prev = GENESIS
    for i in range(2):
        rec = {"seq": i, "kind": "w3_shadow_red", "i": i}
        rh = compute_record_hash(prev, rec)
        res = store.append_ledger_entry(
            {"index": i, "prev_hash": prev, "record": rec, "record_hash": rh}
        )
        assert res.get("ok") is True and not res.get("idempotent"), res
        prev = rh


def test_w3_sh02_rollback_failure_leaves_all_store_files_byte_identical(tmp_path):
    store = ShadowEvidenceStore(tmp_path / "store", fsync=False)
    _seed_two_ledger_entries(store)
    store.queue_path.write_bytes(b"not-json\n{}\n")
    paths = (store.ledger_path, store.queue_path, store.queue_events_path, store.audit_path)
    before = {p: p.read_bytes() for p in paths}

    res = store.rollback_to(0)

    assert res["ok"] is False and "queue_read_failed" in res.get("error", "")
    for p in paths:
        assert p.read_bytes() == before[p], f"{p.name} changed despite rollback failure"


def test_w3_sh03_verify_with_bad_tail_is_false_and_does_not_rewrite_ledger(tmp_path):
    store = ShadowEvidenceStore(tmp_path / "store", fsync=False)
    _seed_two_ledger_entries(store)
    with store.ledger_path.open("ab") as fh:
        fh.write(b'{"index":2,"broken"\n')
    raw = store.ledger_path.read_bytes()

    res = store.verify_ledger(verify_bindings=False)

    assert res["ok"] is False
    assert store.ledger_path.read_bytes() == raw, "verify must not truncate/quarantine the ledger"


def test_w3_sh03_rollback_refuses_bad_tail_without_mutation(tmp_path):
    store = ShadowEvidenceStore(tmp_path / "store", fsync=False)
    _seed_two_ledger_entries(store)
    with store.ledger_path.open("ab") as fh:
        fh.write(b'{"index":2,"broken"\n')
    raw = store.ledger_path.read_bytes()

    res = store.rollback_to(0)

    assert res["ok"] is False
    assert store.ledger_path.read_bytes() == raw


# ---------------------------------------------------------------------------
# W3-SH-04: candidate/warning are not confirmed-grade visual evidence
# ---------------------------------------------------------------------------
TS = "2026-12-11T06:00:00+00:00"


def _gas_alarm():
    return SensorEvent(
        sensor_id="gas-1", type="gas_detector", value="alarm", unit="status",
        timestamp=TS, zone="bench", severity="high", source="fake", quality=0.95,
    )


def _visual_status(status: str):
    return {
        "event_id": "v-gas", "type": "visual_anomaly", "value": "气体泄漏 white gas",
        "timestamp": TS, "zone": "bench", "severity": "high", "source": "fake",
        "quality": 0.9, "status": status,
    }


@pytest.mark.parametrize("status", ["candidate", "warning", "analyzed", "simulated"])
def test_w3_sh04_nonconfirmed_visual_status_cannot_confirm_gas_alarm(status):
    result = fuse_events([_visual_status(status)], [_gas_alarm()])
    risks = [r for r in result["inferred_risks"] if r["risk_type"] == "gas_exposure"]
    assert len(risks) == 1
    assert risks[0]["status"] == "uncertain"
    assert risks[0]["confidence"] <= 0.49


def test_w3_sh04_confirmed_visual_status_still_can_confirm():
    result = fuse_events([_visual_status("confirmed")], [_gas_alarm()])
    risks = [r for r in result["inferred_risks"] if r["risk_type"] == "gas_exposure"]
    assert len(risks) == 1 and risks[0]["status"] == "confirmed"


# ---------------------------------------------------------------------------
# W3-SH-05: a benign sensor event must not suppress unrelated visual risk
# ---------------------------------------------------------------------------
def _ppe_visual():
    return {
        "event_id": "v-ppe", "type": "ppe_missing", "value": "人员未戴护目镜",
        "timestamp": TS, "zone": "bench", "severity": "medium", "source": "fake",
        "quality": 0.9, "status": "confirmed",
    }


def _benign_temperature():
    return SensorEvent(
        sensor_id="temp-1", type="temperature", value=25.0, unit="°C",
        timestamp=TS, zone="bench", severity="medium", source="fake", quality=0.95,
    )


def test_w3_sh05_benign_sensor_does_not_remove_visual_only_risk():
    without_sensor = fuse_events([_ppe_visual()], [])
    with_sensor = fuse_events([_ppe_visual()], [_benign_temperature()])

    before = [r for r in without_sensor["inferred_risks"] if r["risk_type"] == "visual_inferred_risk"]
    after = [r for r in with_sensor["inferred_risks"] if r["risk_type"] == "visual_inferred_risk"]
    assert len(before) == 1, "baseline: no-sensor path should emit visual-only risk"
    assert len(after) == 1, "adding a benign unrelated sensor must not drop the visual risk"
    assert after[0]["status"] == "uncertain"
    assert after[0]["evidence_ids"] == ["v-ppe"]


# ---------------------------------------------------------------------------
# W3-SH-06: recursive report loading, report.sample_id, duplicate detection
# ---------------------------------------------------------------------------
def _write_report(path: Path, sample_id: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"sample_id": sample_id, "findings": [], "config": {"risk_facts": []}}),
        encoding="utf-8",
    )


def test_w3_sh06_nested_web_session_report_is_loaded(tmp_path):
    reports = tmp_path / "reports"
    _write_report(reports / "sessions" / "sess1" / "x1_report.json", "x1")
    labels = tmp_path / "labels.csv"
    labels.write_text("sample_id,risk_type\nx1,normal\n", encoding="utf-8")

    metrics = evaluate_forecast(reports, labels, RiskForecaster())

    assert metrics["sample_count"] == 1
    assert [r["sample_id"] for r in metrics["per_sample"]] == ["x1"]
    assert len(_load_samples(reports, labels)) == 1


def test_w3_sh06_duplicate_normalized_sample_id_is_rejected(tmp_path):
    reports = tmp_path / "reports"
    _write_report(reports / "x1_report.json", "x1")
    _write_report(reports / "sessions" / "sess1" / "web_x1_report.json", "x1")
    labels = tmp_path / "labels.csv"
    labels.write_text("sample_id,risk_type\nx1,normal\n", encoding="utf-8")

    with pytest.raises(ValueError):
        evaluate_forecast(reports, labels, RiskForecaster())
