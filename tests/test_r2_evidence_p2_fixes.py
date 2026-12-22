"""R2 evidence P2 回归：last_decision 保留、WeCom 非 JSON 不假成功、rollback alert rewind 失败要报错。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import notifier_r885  # noqa: E402
from risk_ledger import RiskLedger  # noqa: E402
from shadow_evidence_store import ShadowEvidenceStore  # noqa: E402


def test_r2_ev_06_merge_observation_keeps_last_decision_when_omitted(tmp_path):
    led = RiskLedger(enabled=True, path=str(tmp_path / "ledger.sqlite3"))
    try:
        led.put("c1", ledger_registered_facts={"name": "ethanol"})
        led.merge_observation("c1", visible_image_evidence=[{"fingerprint": "fp-1"}],
                              last_decision={"risk_type": "reagent_management",
                                             "status": "confirmed"})
        led.merge_observation("c1", visible_image_evidence=[{"fingerprint": "fp-2"}])
        assert led.get("c1")["entry"]["last_decision"]["status"] == "confirmed"
    finally:
        led.close()


class _FakeResp:
    status = 200

    def getcode(self):
        return 200

    def read(self, n=-1):
        return b"<html>login page, not a WeCom JSON response</html>"

    def close(self):
        pass


class _FakeOpener:
    def open(self, request, timeout=None):
        return _FakeResp()


def test_r2_ev_07_wecom_non_json_2xx_is_not_sent():
    out = notifier_r885.notify(
        {"title": "LabScope test", "message": "hi"},
        {"notify_enabled": True,
         "notify_webhook": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=x"},
        opener=_FakeOpener(),
    )
    assert out["ok"] is False
    assert out["status"] == "error"
    assert out["reason"] == "provider_response_invalid"


def test_r2_ev_08_rollback_reports_failed_alert_rewind(tmp_path):
    store = ShadowEvidenceStore(tmp_path / "review_ledger")
    for i in range(2):
        rec = {"record_type": "analysis_run_r884", "seq": i,
               "alert": {"alert_id": f"ALERT-{i}", "camera_id": "cam"}}
        r = store.append_mirror_record(rec)
        assert r.get("ok"), r
    store.project_root = tmp_path
    orig_plan = store._plan_alert_rewind
    store._plan_alert_rewind = lambda removed: {**orig_plan(removed), "needed": True}
    store._apply_alert_rewind = lambda plan: {"ok": False, "error": "simulated"}
    res = store.rollback_to(0)
    assert res.get("ok") is False
    assert "alert_rewind" in str(res.get("error", ""))
