"""R3 src-fusion P2 回归：超限温度去重、畸形 URL 打码、add_user_model 合并更新。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sensor_fusion import SensorEvent, fuse_events  # noqa: E402
import stream_ingest_r876 as si  # noqa: E402
import bbox_fusion as bf  # noqa: E402


def _temp(sec: int, sev: str = "medium") -> SensorEvent:
    return SensorEvent(sensor_id="temp-1", type="temperature", value=85.0, unit="°C",
                       timestamp="2026-12-11T06:00:%02d+00:00" % sec,
                       zone="bench", severity=sev, quality=0.95)


def test_r3_fus_02_overlimit_temp_is_deduped():
    r = fuse_events([], [_temp(0), _temp(10), _temp(20)], alarm_cooldown_seconds=60.0)
    overheating = [x for x in r["inferred_risks"] if x["risk_type"] == "overheating"]
    assert len(overheating) == 1
    r2 = fuse_events([], [_temp(0, "high"), _temp(10, "high"), _temp(20, "high")],
                     alarm_cooldown_seconds=60.0)
    assert len([x for x in r2["inferred_risks"] if x["risk_type"] == "overheating"]) == 1


def test_r3_fus_04_redact_url_masks_password_with_question_hash():
    assert si.redact_url("rtsp://admin:p?ss@host/live") == "rtsp://admin:***@host/live"
    assert si.redact_url("rtsp://admin:p#ss@host/live") == "rtsp://admin:***@host/live"
    assert "p?ss" not in si._sanitize_error("open rtsp://admin:p?ss@host/live failed")


def test_r3_fus_05_add_user_model_update_merges(tmp_path):
    p = tmp_path / "fusion_sources.json"
    p.write_text(json.dumps({
        "sources": [], "defaults": {},
        "user_models": [{
            "name": "m", "kind": "api", "api_key_env": "MY_KEY",
            "base_url": "http://example.invalid/v1", "model": "mv",
            "provider": "prov", "weight": 0.4, "enabled": True,
            "user_added": True, "weights_paths": [],
        }],
    }), encoding="utf-8")
    bf.add_user_model("m", weight=0.6, config_path=p)
    after = json.loads(p.read_text(encoding="utf-8"))["user_models"][0]
    assert after["kind"] == "api"
    assert after["api_key_env"] == "MY_KEY"
    assert after["base_url"] == "http://example.invalid/v1"
    assert after["weight"] == 0.6
