# -*- coding: utf-8 -*-
"""R3 src-fusion 复审探针（只读；不修改生产代码）。

运行：
  .venv\\Scripts\\python.exe -X utf8 reports/fusion/qa/reaudit3/probes/repro_r3_src_fusion_probe.py

F1 tracking.reset() 不清默认 ByteTrack 后端（reset 后新视频时间戳被拒 / track_id 不重置）
F2 sensor_fusion 超限温度（非 _is_alarm）绕过告警去重 → 重复 overheating
F3 sensor_fusion「应有气体监测」缺失证据只扫 visual 区域，不扫 sensor 区域
F4 stream_ingest redact_url 对密码含未编码 ? / # / 空格的畸形 URL 泄露明文
F5 bbox_fusion add_user_model 更新已有条目时丢掉未传字段（kind/api_key_env/base_url...）
F6 (观察) sensor_fusion scene_model 用类型名只作用于同名区域实例，不作用于 bench_1/bench_2
"""
from __future__ import annotations

import json
import sys
import tempfile
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def f1() -> None:
    print("=" * 70)
    print("F1  tracking.TrackingEngine.reset() vs default ByteTrack backend")
    try:
        import tracking
        from tracking import TrackingEngine
    except Exception as exc:  # pragma: no cover
        print("  SKIP import:", type(exc).__name__, exc)
        return

    cfg = {
        "enabled": True, "classes": ["person"], "min_confidence": 0.0,
        "state_ttl_seconds": 2.0, "tracker": {"algorithm": "bytetrack"},
        "rules": {}, "zones": [],
    }
    engine = TrackingEngine(config=cfg)
    det = lambda: [{"class_name": "person", "bbox": [10, 10, 60, 60],
                    "confidence": 0.9, "ppe_missing": ()}]

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        before = []
        for i in range(41):  # 0.0 .. 4.0s
            r = engine.update(det(), timestamp=i * 0.1)
            if r.status != "ok":
                print("  update status:", r.status, r.reason)
                return
            ids = [t["track_id"] for t in r.tracks]
            if ids:
                before = ids
        print("  before reset: last track_ids =", before, "| last ts = 4.0")
        print("  wrapper has reset attr:", getattr(engine._tracker, "reset", None) is not None,
              "| inner has reset:", callable(getattr(getattr(engine._tracker, "tracker", None), "reset", None)))

        engine.reset()
        after = []
        skipped = 0
        for i in range(6):  # 新视频/新场景：时间戳又从 0.0 开始
            r = engine.update(det(), timestamp=i * 0.1)
            ids = [t["track_id"] for t in r.tracks]
            after.append(ids)
        skipped = sum(1 for w in caught if "earlier than the previous timestamp" in str(w.message))
    print("  after reset 6 frames (t=0.0..0.5): tracks per frame =", after)
    print("  ByteTrack warnings 'earlier than previous timestamp':", skipped)
    print("  -> 新视频开头 0..4.0s 的 update 被 ByteTrack 全部跳过（时间倒退）；reset 未清 _last_timestamp/tracks")
    print("  -> 即使时间戳相同/更大，track_id 也从旧分配器继续（不重置）")


def f2() -> None:
    print("=" * 70)
    print("F2  sensor_fusion: 超限温度读数绕过 alarm_cooldown 去重")
    from sensor_fusion import SensorEvent, fuse_events

    def t(sec, sev):
        return SensorEvent(
            sensor_id="temp-1", type="temperature", value=85.0, unit="°C",
            timestamp="2026-12-11T06:00:%02d+00:00" % sec,
            zone="bench", severity=sev, quality=0.95,
        )

    r = fuse_events([], [t(0, "medium"), t(10, "medium"), t(20, "medium")],
                    alarm_cooldown_seconds=60.0)
    print("  severity=medium, 85°C × 3 (t=0/10/20s, cooldown=60s) ->",
          len(r["inferred_risks"]), "risks:",
          [(x["risk_type"], x["status"], x["evidence_ids"]) for x in r["inferred_risks"]])
    r2 = fuse_events([], [t(0, "high"), t(10, "high"), t(20, "high")],
                     alarm_cooldown_seconds=60.0)
    print("  severity=high   (对照，_is_alarm=True) ->", len(r2["inferred_risks"]), "risks")


def f3() -> None:
    print("=" * 70)
    print("F3  sensor_fusion: gas_monitoring_expected 缺失证据只扫 visual 区域")
    from sensor_fusion import SensorEvent, fuse_events

    ev = SensorEvent(sensor_id="temp-1", type="temperature", value=85.0, unit="C",
                     timestamp="2026-12-11T06:00:00+00:00", zone="fume_hood",
                     severity="high", quality=0.95)
    r = fuse_events([], [ev])
    print("  visuals=[] + temp@fume_hood -> missing_evidence =", r["missing_evidence"])
    print("  contains gas-monitoring warning:",
          any("气体监测" in m for m in r["missing_evidence"]))
    v = {"event_id": "v1", "type": "visual_anomaly", "value": "smoke",
         "timestamp": "2026-12-11T06:00:01+00:00", "zone": "fume_hood",
         "severity": "high", "quality": 0.9, "status": "confirmed"}
    r2 = fuse_events([v], [ev])
    print("  加上同区 visual 后 missing_evidence =", r2["missing_evidence"])
    print("  contains gas-monitoring warning:",
          any("气体监测" in m for m in r2["missing_evidence"]))


def f4() -> None:
    print("=" * 70)
    print("F4  stream_ingest.redact_url: 畸形 URL 的密码明文泄露")
    import stream_ingest_r876 as si

    for raw in (
        "rtsp://admin:p?ss@host/live",
        "rtsp://admin:p#ss@host/live",
        "rtsp://admin:pa ss@host/live",
        "rtsp://admin:pa/ss@host/live",  # 对照：这个能打码
    ):
        out = si.redact_url(raw)
        print("  in :", raw)
        print("  out:", out, "| leaked:", ("p?ss" in out or "p#ss" in out or "pa ss" in out))
    err = "open rtsp://admin:p?ss@host/live failed"
    print("  _sanitize_error ->", si._sanitize_error(err))


def f5() -> None:
    print("=" * 70)
    print("F5  bbox_fusion.add_user_model: 更新已有条目时丢掉未传字段")
    import bbox_fusion as bf

    d = Path(tempfile.mkdtemp(prefix="r3_fusion_"))
    p = d / "fusion_sources.json"
    cfg = {
        "sources": [],
        "user_models": [{
            "name": "m", "kind": "api", "api_key_env": "MY_KEY",
            "base_url": "http://example.invalid/v1", "model": "mv",
            "provider": "prov", "weight": 0.4, "enabled": True,
            "user_added": True, "weights_paths": [],
        }],
        "defaults": {},
    }
    p.write_text(json.dumps(cfg), encoding="utf-8")
    bf.add_user_model("m", weight=0.6, config_path=p)
    after = json.loads(p.read_text(encoding="utf-8"))["user_models"][0]
    print("  after add_user_model('m', weight=0.6):")
    for k in ("kind", "api_key_env", "base_url", "model", "provider", "weight", "label"):
        print("   ", k, "=", repr(after.get(k)))
    print("  -> kind 从 api 变 local_weights；api_key_env/base_url/model/provider 全部丢失")


def f6() -> None:
    print("=" * 70)
    print("F6  (观察) sensor_fusion.scene_model 类型键只作用于同名区域实例")
    from sensor_fusion import SensorEvent, fuse_events

    def temp(zone):
        return SensorEvent(sensor_id="t1", type="temperature", value=50.0, unit="C",
                           timestamp="2026-12-11T06:00:00+00:00", zone=zone,
                           severity="high", quality=0.95)

    for z in ("bench", "bench_1", "bench_2"):
        r = fuse_events([], [temp(z)], scene_model={"bench": {"temperature_limit_c": 40}})
        limits = [x.get("temperature_limit_c") for x in r["inferred_risks"]]
        print("  zone=%-8s scene_model['bench'] limit=40 ->" % z, limits)


if __name__ == "__main__":
    f1()
    f2()
    f3()
    f4()
    f5()
    f6()
    print("=" * 70)
    print("done")
