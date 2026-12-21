"""R896 P2 收口（audit-prefs）：PREFS-08/09/11/12 的红→绿回归。"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from events import EventStore
from main import cmd_review_queue
from risk_ledger import RiskLedger

T0 = "2026-12-11T06:00:00+00:00"


def _report(findings=None):
    return {"sample_id": "s1", "generated_at": T0,
            "findings": findings or [{"risk_type": "spill", "severity": "high",
                                      "status": "candidate", "location": "lab1",
                                      "evidence": "liquid spill", "bbox": [1, 1, 2, 2]}]}


# ---------------------------------------------------------------- PREFS-08
def test_event_store_review_resolved_is_terminal(tmp_path):
    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(_report(), report_id="r1")
    eid = store.list_events()[0]["event_id"]
    store.review_event(eid, "resolve", "u1", "done", "已现场处置")
    with pytest.raises(ValueError):
        store.review_event(eid, "confirm", "u1", "again")
    after = store.get_event(eid)
    assert after["status"] == "resolved" and after["resolution"] == "已现场处置"
    # 重新补充处置记录（同一方向）仍允许
    again = store.review_event(eid, "resolve", "u2", "补充", "再次确认已处置")
    assert again["status"] == "resolved" and again["resolution"] == "再次确认已处置"


# ---------------------------------------------------------------- PREFS-09
def test_import_report_counts_only_rows_actually_changed(tmp_path):
    store = EventStore(tmp_path / "events.sqlite3")
    assert store.import_report(_report(), report_id="r1") == 1
    ev = store.list_events()[0]
    store.review_event(ev["event_id"], "reject", "u1", "误报")
    # 已复核行被 UPSERT 的 WHERE 守卫跳过 → 不能算 imported
    assert store.import_report(_report(), report_id="r1") == 0


def test_import_report_partial_change_count(tmp_path):
    two = [
        {"risk_type": "spill", "severity": "high", "status": "candidate", "location": "lab1",
         "evidence": "old", "bbox": [1, 1, 2, 2]},
        {"risk_type": "ppe_missing", "severity": "medium", "status": "candidate", "location": "lab2",
         "evidence": "old2", "bbox": [3, 3, 4, 4]},
    ]
    store = EventStore(tmp_path / "events.sqlite3")
    assert store.import_report(_report(two), report_id="r2") == 2
    first = next(e for e in store.list_events() if e["risk_type"] == "spill")
    store.review_event(first["event_id"], "confirm", "u1", "ok")
    two[0]["evidence"] = "new"   # signature excludes evidence → reviewed guard allows, WHERE skips
    two[1]["evidence"] = "new2"  # unreviewed row updates
    assert store.import_report(_report(two), report_id="r2") == 1


# ---------------------------------------------------------------- PREFS-11
def test_risk_ledger_can_be_used_from_another_thread(tmp_path):
    ledger = RiskLedger(enabled=True, path=str(tmp_path / "ledger.sqlite3"))
    ledger.put("c1", ledger_registered_facts={"name": "ethanol", "hazard_class": "flammable"})
    out = {}
    errors = []

    def worker():
        try:
            out["x"] = ledger.get("c1")
            ledger.put("c1", ledger_registered_facts={"name": "ethanol", "hazard_class": "flammable"})
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    t = threading.Thread(target=worker)
    t.start()
    t.join(10)
    assert not errors
    assert out["x"]["status"] in ("ok", "stale", "unknown")
    ledger.close()


def test_risk_ledger_concurrent_puts_keep_unique_versions(tmp_path):
    path = str(tmp_path / "ledger.sqlite3")
    ledgers = [RiskLedger(enabled=True, path=path) for _ in range(3)]
    errors = []
    barrier = threading.Barrier(3)

    def worker(idx):
        try:
            barrier.wait(5)
            for n in range(6):
                ledgers[idx].put("c1", ledger_registered_facts={"name": f"ethanol-{idx}-{n}"})
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert not errors
    entries = ledgers[0].list_entries()["entries"]
    assert len(entries) == 1 and entries[0]["version"] == 18
    with sqlite3.connect(path) as conn:
        versions = [row[0] for row in conn.execute(
            "SELECT version FROM ledger_history WHERE container_id='c1' ORDER BY version")]
    assert versions == list(range(1, 19))
    for ledger in ledgers:
        ledger.close()


# ---------------------------------------------------------------- PREFS-12
def test_review_queue_skips_valid_non_object_json_lines(tmp_path, capsys):
    path = tmp_path / "review_queue.jsonl"
    path.write_text("\n".join([
        json.dumps({"timestamp": "2026-12-11T06:00:00+00:00", "label": "spill", "confidence": 0.5,
                    "reason": "low_confidence", "image_path": "x.jpg"}),
        "123", "[]", "null", "{broken",
    ]) + "\n", encoding="utf-8")
    cmd_review_queue(SimpleNamespace(path=path, reason="", limit=10))
    out = capsys.readouterr().out
    assert "待复核检测共 1 条" in out
    assert "x.jpg" in out
