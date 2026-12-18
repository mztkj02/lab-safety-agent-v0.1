"""Tests for A7 risk-ledger v0 prototype (default off, two evidence lanes, expiry/rollback)."""
from datetime import datetime, timedelta, timezone

import pytest

from risk_ledger import RiskLedger, fingerprint

T0 = datetime(2026, 12, 19, 5, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self, dt=T0):
        self.dt = dt

    def __call__(self):
        return self.dt

    def advance(self, **kw):
        self.dt += timedelta(**kw)


def test_default_off_is_noop_and_never_fabricates(tmp_path):
    led = RiskLedger(enabled=False, path=str(tmp_path / "never.db"))
    assert not (tmp_path / "never.db").exists()
    assert led.put("c1", ledger_registered_facts={"name": "乙醇"})["enabled"] is False
    g = led.get("c1")
    assert g["enabled"] is False and g["entry"] is None and g["prior_usable"] is False
    assert led.list_entries()["entries"] == []
    assert led.delete("c1")["enabled"] is False and led.rollback("c1", 1)["enabled"] is False


def test_roundtrip_separates_visible_evidence_from_registered_facts():
    clock = Clock()
    led = RiskLedger(enabled=True, clock=clock)
    r = led.put("bottle_01", ledger_registered_facts={"name": "乙醇", "hazard_class": "flammable", "location": "上层"},
                visible_image_evidence=[{"fingerprint": "sha256:abc123", "summary": "瓶身可见 GHS 火焰标志"}])
    assert r["enabled"] and r["applied"] and r["entry"]["version"] == 1
    g = led.get("bottle_01")
    assert g["status"] == "ok" and g["prior_usable"] is True and g["stale"] is False
    assert g["ledger_registered_facts"]["name"] == "乙醇"
    assert g["visible_image_evidence"][0]["fingerprint"] == "sha256:abc123"
    assert g["evidence_policy"]["ledger_facts_are_prior_only"] is True
    assert g["evidence_policy"]["ledger_not_image_evidence"] is True
    assert g["evidence_policy"]["usable_for_confirmation"] is False


def test_missing_entry_is_unknown_not_guessed():
    g = RiskLedger(enabled=True, clock=Clock()).get("not_there")
    assert g["status"] == "unknown" and g["entry"] is None and g["prior_usable"] is False
    assert "not_registered_do_not_fabricate" in g["warnings"]


@pytest.mark.parametrize("bad", [
    {"status": "confirmed"}, {"severity": "high"}, {"risk_type": "reagent_management"},
    {"rule_id": "RR-X"}, {"visible_image_evidence": []}, {"unknown_key": 1},
])
def test_registered_facts_reject_conclusion_and_unknown_keys(bad):
    led = RiskLedger(enabled=True, clock=Clock())
    with pytest.raises(ValueError):
        led.put("c1", ledger_registered_facts=bad)


@pytest.mark.parametrize("bad", [
    [{"fingerprint": "x", "status": "confirmed"}], [{"summary": "no fingerprint"}],
    "not-a-list", [{"fingerprint": "x", "unknown": 1}],
])
def test_visible_evidence_validation(bad):
    led = RiskLedger(enabled=True, clock=Clock())
    with pytest.raises(ValueError):
        led.put("c1", visible_image_evidence=bad)


def test_invalid_container_id_and_timestamps():
    led = RiskLedger(enabled=True, clock=Clock())
    for cid in ("", "   ", None, 5, "x" * 129):
        with pytest.raises(ValueError):
            led.put(cid, ledger_registered_facts={"name": "x"})
    with pytest.raises(ValueError):
        led.put("c1", expires_at="not-a-time")
    with pytest.raises(ValueError):
        led.put("c1", ttl_days=0)
    with pytest.raises(ValueError):
        RiskLedger(enabled=True, ttl_days=-1)


def test_expiry_degrades_to_stale_but_keeps_both_lanes_displayed():
    clock = Clock()
    led = RiskLedger(enabled=True, clock=clock)
    led.put("c1", ledger_registered_facts={"name": "丙酮"}, visible_image_evidence=[{"fingerprint": "fp1", "summary": "图内见瓶"}],
            ttl_days=2)
    assert led.get("c1")["status"] == "ok"
    clock.advance(days=3)
    g = led.get("c1")
    assert g["status"] == "stale" and g["stale"] is True and g["prior_usable"] is False
    assert g["entry"] is not None and g["ledger_registered_facts"]["name"] == "丙酮"
    assert g["visible_image_evidence"][0]["fingerprint"] == "fp1"
    assert "ledger_entry_expired_prior_only" in g["warnings"]
    assert led.list_entries(include_stale=False)["entries"] == []
    assert led.list_entries(include_stale=True)["count"] == 1


def test_update_increments_version_keeps_history_and_no_input_mutation():
    clock = Clock()
    led = RiskLedger(enabled=True, clock=clock)
    facts = {"name": "乙醇", "location": "上层"}
    led.put("c1", ledger_registered_facts=facts)
    facts["name"] = "被外部改了"
    assert led.get("c1")["ledger_registered_facts"]["name"] == "乙醇"
    led.put("c1", ledger_registered_facts={"name": "甲醇", "location": "下层"})
    cur = led.get("c1")
    assert cur["entry"]["version"] == 2 and cur["ledger_registered_facts"]["name"] == "甲醇"
    cur["ledger_registered_facts"]["name"] = "mutate result"
    assert led.get("c1")["ledger_registered_facts"]["name"] == "甲醇"


def test_rollback_restores_older_registered_facts_as_new_version():
    led = RiskLedger(enabled=True, clock=Clock())
    led.put("c1", ledger_registered_facts={"name": "乙醇", "location": "上层"})
    led.put("c1", ledger_registered_facts={"name": "甲醇", "location": "下层"})
    rb = led.rollback("c1", 1)
    assert rb["applied"] and rb["restored_from_version"] == 1 and rb["entry"]["version"] == 3
    g = led.get("c1")
    assert g["status"] == "ok" and g["ledger_registered_facts"] == {"name": "乙醇", "location": "上层"}
    with pytest.raises(KeyError):
        led.rollback("c1", 99)

def test_delete_removes_current_but_rollback_can_restore_history():
    led = RiskLedger(enabled=True, clock=Clock())
    led.put("c1", ledger_registered_facts={"name": "乙醇"})
    d = led.delete("c1")
    assert d["deleted"] is True and d["history_preserved"] is True
    assert led.get("c1")["status"] == "unknown"
    assert led.delete("c1")["deleted"] is False
    rb = led.rollback("c1", 1)
    assert rb["applied"] is True and led.get("c1")["ledger_registered_facts"]["name"] == "乙醇"


def test_conflicts_detected_without_overwriting_ledger():
    led = RiskLedger(enabled=True, clock=Clock())
    led.put("c1", ledger_registered_facts={"name": "乙醇", "hazard_class": "flammable", "location": "上层"})
    same = led.check_conflicts("c1", {"name": "乙醇", "location": "上层"})
    assert same["has_conflict"] is False and same["conflicts"] == []
    diff = led.check_conflicts("c1", {"name": "甲醇", "location": "下层"})
    assert diff["has_conflict"] is True
    fields = sorted(c["field"] for c in diff["conflicts"] if c["type"] == "identity_or_location_conflict")
    assert fields == ["location", "name"]
    assert "conflict_found_do_not_overwrite" in diff["warnings"]
    assert led.get("c1")["ledger_registered_facts"]["name"] == "乙醇"


def test_stale_ledger_conflict_marks_stale_warning():
    clock = Clock()
    led = RiskLedger(enabled=True, clock=clock)
    led.put("c1", ledger_registered_facts={"name": "乙醇"}, ttl_days=1)
    clock.advance(days=2)
    out = led.check_conflicts("c1", {"name": "甲醇"})
    assert out["stale"] is True
    assert any(c["type"] == "stale_ledger" for c in out["conflicts"])
    assert out["has_conflict"] is True


def test_sqlite_persistence_reopen_and_history(tmp_path):
    path = str(tmp_path / "ledger.sqlite")
    led = RiskLedger(enabled=True, path=path, clock=Clock())
    led.put("c1", ledger_registered_facts={"name": "乙醇"})
    led.put("c1", ledger_registered_facts={"name": "甲醇"})
    led.close()
    again = RiskLedger(enabled=True, path=path, clock=Clock())
    g = again.get("c1")
    assert g["entry"]["version"] == 2 and g["ledger_registered_facts"]["name"] == "甲醇"
    rb = again.rollback("c1", 1)
    assert rb["entry"]["version"] == 3 and again.get("c1")["ledger_registered_facts"]["name"] == "乙醇"
    again.close()


def test_duplicate_evidence_fingerprint_deduped_and_other_evidence_kept():
    led = RiskLedger(enabled=True, clock=Clock())
    ev = [{"fingerprint": "a", "summary": "1"}, {"fingerprint": "a", "summary": "dup"}, {"image_sha256": "b", "summary": "2"}]
    led.put("c1", visible_image_evidence=ev)
    got = led.get("c1")["visible_image_evidence"]
    assert [x["fingerprint"] for x in got] == ["a", "b"]


def test_fingerprint_stable_and_does_not_include_raw_text():
    a = fingerprint({"name": "乙醇", "location": "上层"})
    assert a == fingerprint({"location": "上层", "name": "乙醇"}) and len(a) == 16
    assert fingerprint({"name": "甲醇", "location": "上层"}) != a
