"""r892 UI 第二波接线测试：多模型管理 / 模型评测 / 偏好与花费 / 思考过程 /
视频 1FPS / 监控流 / 分析记录 + PDF / 数字刷新。

服务端用 Flask test_client（tmp 项目根，不写仓库配置/报告）；模型评测与视频/监控流
走 mock 自检（不联网、不花钱），但仍执行真实的 r878/r887 评测引擎与 r876 视频/流模块。
真模型 + 真浏览器走查见 reports/fusion/qa/UI_WAVE2_r892.md。
"""

from __future__ import annotations

import functools
import http.server
import io
import json
import re
import shutil
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from server import create_app  # noqa: E402

UI = ROOT / "ui" / "index.html"
HTML = UI.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- fixtures / helpers
def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions",
                "reports/uploads", "data", "tmp"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui" / "index.html").write_text(HTML, encoding="utf-8")
    for rel in ("configs/strategy_current.json", "rules/lab_safety_rules.json",
                "configs/ux_preferences.json", "configs/model_prices_r885.json",
                "configs/ux_copy_r875.json"):
        shutil.copy(ROOT / rel, root / rel)
    (root / "configs" / "llm_config.json").write_text(json.dumps({
        "provider": "openai", "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini", "api_key": "",
    }), encoding="utf-8")
    (root / "versions" / "rules_v0.1.json").write_text(
        json.dumps({"version": "v0.1", "rules": []}), encoding="utf-8")
    return root


@pytest.fixture()
def project(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_MODEL_DISPATCH", "SAFETY_HUMAN_REVIEW_ENABLED",
                "SAFETY_ALERT_DEBOUNCE_FRAMES", "SAFETY_LLM_TIMEOUT"):
        monkeypatch.delenv(key, raising=False)
    return _make_project(tmp_path)


@pytest.fixture()
def app(project):
    application = create_app(project)
    application.config["TESTING"] = True
    application.config["BENCHMARK_DATA_ROOT"] = str(ROOT)
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


def _wait_job(client, url: str, timeout: float = 40.0):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        resp = client.get(url)
        assert resp.status_code == 200, resp.get_data(as_text=True)
        job = resp.get_json().get("job") or {}
        last = job
        if job.get("status") in ("done", "error", "stopped"):
            return job
        time.sleep(0.05)
    raise AssertionError(f"任务超时未结束：{url} last={last!r}")


def _make_video(path: Path) -> Path:
    cv2 = pytest.importorskip("cv2")
    import numpy as np

    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 5.0, (160, 120))
    assert writer.isOpened(), "cv2 VideoWriter 打不开（测试环境缺视频编码器）"
    for i in range(15):
        img = np.full((120, 160, 3), 40 + i * 10, np.uint8)
        cv2.putText(img, str(i), (10, 60), 0, 1, (255, 255, 255), 1)
        writer.write(img)
    writer.release()
    assert path.is_file() and path.stat().st_size > 0
    return path


class _QuietHTTPHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args, **kwargs):
        pass


def _serve_stream_dir(directory: Path):
    """r896：合法白名单的本地 HTTP 假流（不违反 stream_ingest 的默认安全策略）。"""
    handler = functools.partial(_QuietHTTPHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _write_report(root: Path, rid: str = "20261221_120000_000000_demo_r892",
                  sample_id: str = "demo_r892"):
    folder = root / "reports" / "sessions" / rid
    folder.mkdir(parents=True, exist_ok=True)
    payload = {
        "ok": True, "sample_id": sample_id, "report_id": rid,
        "generated_at": "2026-12-21 12:00:00", "scenario": "chemistry_lab", "mode": "mock",
        "strategy_version": "v0.1", "frame_count": 1, "duration_ms": 12,
        "findings": [{
            "risk_type": "flammable_near_heat", "severity": "high", "status": "confirmed",
            "evidence": "热源旁有易燃试剂", "location": "台面",
            "recommendation": "移走", "confidence": 0.9,
        }],
        "summary": {"total": 1, "effective": 1, "high_risk": 1, "needs_human_review": 0,
                    "pending_review": 0, "by_status": {"confirmed": 1},
                    "by_severity": {"high": 1}},
    }
    path = folder / f"{sample_id}_report.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return rid, path


# =========================================================================== P0-1 多模型 / API Key
def test_profiles_crud_never_echoes_key_and_persists(project, client):
    first = client.get("/api/profiles")
    assert first.status_code == 200
    data = first.get_json()
    assert data["ok"] is True and data["schema"] == "llm_profiles_v1"
    assert isinstance(data["profiles"], list) and data["profiles"], "首次应自动从旧配置迁移出默认档案"
    assert all("api_key" not in p for p in data["profiles"])

    secret = "sk-r892-SECRET-abcdef123456"
    payload = {
        "name": "我的视觉模型", "provider": "custom", "base_url": "https://example.invalid/v1",
        "model": "demo-vl", "api_key": secret, "protocol": "openai",
        "tasks": {"recognition": True, "risk": True, "orchestrator": True},
    }
    resp = client.post("/api/profiles", json=payload)
    assert resp.status_code == 201, resp.get_data(as_text=True)
    raw = resp.get_data(as_text=True)
    assert secret not in raw
    view = resp.get_json()["profile"]
    assert "api_key" not in view
    assert view["has_key"] is True and view["api_key_masked"] == "***"
    assert view["tasks"] == {"recognition": True, "risk": True, "orchestrator": True}
    assert resp.get_json()["summary"]["total"] >= 2
    pid = view["id"]

    listing = client.get("/api/profiles")
    assert secret not in listing.get_data(as_text=True)
    assert any(p["id"] == pid and p["tasks"]["orchestrator"] for p in listing.get_json()["profiles"])

    # Key 只落本机 llm_profiles.json；旧 llm_config.json 不得被写入 Key。
    profiles_file = project / "configs" / "llm_profiles.json"
    profiles_text = profiles_file.read_text(encoding="utf-8")
    assert secret not in profiles_text  # DPAPI 密文落盘，不是明文
    stored_row = next(p for p in json.loads(profiles_text)["profiles"] if p["id"] == pid)
    assert stored_row["api_key"] and stored_row["api_key"] != secret
    assert secret not in (project / "configs" / "llm_config.json").read_text(encoding="utf-8")

    # PATCH tasks：只留统筹 → 仍启用；三项全 false → 停用 + 警告。
    r = client.patch(f"/api/profiles/{pid}/tasks",
                     json={"recognition": False, "risk": False, "orchestrator": True})
    assert r.status_code == 200
    v = r.get_json()["profile"]
    assert v["selected_tasks"] == ["orchestrator"] and v["enabled"] is True
    r = client.patch(f"/api/profiles/{pid}/tasks",
                     json={"recognition": False, "risk": False, "orchestrator": False})
    assert r.status_code == 200
    v = r.get_json()["profile"]
    assert v["enabled"] is False and v["warnings"]
    assert client.patch(f"/api/profiles/{pid}/tasks", json={"recognition": True}).status_code == 400

    # 编辑不留 Key 字段 → 保留原 Key（且不回显）。
    r = client.patch(f"/api/profiles/{pid}", json={"name": "改名后的视觉模型"})
    assert r.status_code == 200
    v = r.get_json()["profile"]
    assert v["name"] == "改名后的视觉模型" and v["has_key"] is True
    assert secret not in r.get_data(as_text=True)

    # 换 base_url 源站却不带新 Key → 旧 Key 必须清掉并停用（防串 Key）。
    r = client.patch(f"/api/profiles/{pid}", json={"base_url": "https://other.invalid/v1", "enabled": True})
    assert r.status_code == 200
    v = r.get_json()["profile"]
    assert v["has_key"] is False and v["enabled"] is False and v["warnings"]
    # 带新 Key + enabled → 恢复。
    new_secret = "sk-r892-NEW-999999999"
    r = client.patch(f"/api/profiles/{pid}", json={
        "api_key": new_secret, "enabled": True,
        "tasks": {"recognition": True, "risk": True, "orchestrator": False}})
    assert r.status_code == 200
    v = r.get_json()["profile"]
    assert v["has_key"] is True and v["enabled"] is True
    assert new_secret not in r.get_data(as_text=True)

    # 设为默认
    r = client.post(f"/api/profiles/{pid}/activate")
    assert r.status_code == 200 and r.get_json()["active_default"] == pid

    # 删除：Key 从主文件与备份里都消失；空/未知 404。
    assert client.delete(f"/api/profiles/{pid}").status_code == 200
    after = client.get("/api/profiles").get_json()
    assert all(p["id"] != pid for p in after["profiles"])
    for leftover in (project / "configs").glob("llm_profiles.json*"):
        text = leftover.read_text(encoding="utf-8", errors="replace")
        assert new_secret not in text, f"删除后 Key 仍残留在 {leftover.name}"
        assert secret not in text, f"删除后旧 Key 仍残留在 {leftover.name}"
    assert client.delete(f"/api/profiles/{pid}").status_code == 404
    assert client.patch("/api/profiles/no-such-id", json={"name": "x"}).status_code == 404
    assert client.post("/api/profiles", json={"name": "缺字段"}).status_code == 400


def test_profile_test_endpoint_returns_ok_false_not_500(client, monkeypatch):
    import model_profiles_r888 as mp

    created = client.post("/api/profiles", json={
        "name": "探活测试", "provider": "custom", "base_url": "https://example.invalid/v1",
        "model": "demo-vl", "api_key": "sk-test-探活", "tasks": {"recognition": True, "risk": False},
    })
    assert created.status_code == 201
    pid = created.get_json()["profile"]["id"]
    seen = {}

    def fake_probe(profile_id, **kwargs):
        seen["id"] = profile_id
        return {"ok": True, "profile_id": profile_id, "model": "demo-vl",
                "protocol": "openai", "latency_ms": 12}

    monkeypatch.setattr(mp, "probe_profile", fake_probe)
    r = client.post(f"/api/profiles/{pid}/test", json={})
    assert r.status_code == 200 and r.get_json()["ok"] is True
    assert seen["id"] == pid

    monkeypatch.setattr(mp, "probe_profile", lambda profile_id, **kw: {
        "ok": False, "profile_id": profile_id, "model": "demo-vl", "protocol": "openai",
        "latency_ms": 30, "error": "连接超时（已脱敏）"})
    r = client.post(f"/api/profiles/{pid}/test", json={})
    assert r.status_code == 200
    assert r.get_json()["ok"] is False and "连接超时" in r.get_json()["error"]


# =========================================================================== P0-3 偏好 / 花费 / 准确率
def test_preferences_roundtrip_validation_and_reset(project, client):
    r = client.get("/api/preferences")
    assert r.status_code == 200
    prefs = r.get_json()["prefs"]
    assert prefs["human_review_enabled"] is True
    assert prefs["alert_debounce_frames"] == 2
    assert prefs["workers_default"] == 8
    assert prefs["accuracy_optin"] is False

    patch = {
        "human_review_enabled": False, "alert_debounce_frames": 4,
        "high_risk_immediate": True, "workers_default": 6,
        "max_cost_usd_per_execution": 0.25, "retention_days": 3,
        "accuracy_optin": True,
    }
    r = client.post("/api/preferences", json={"patch": patch})
    assert r.status_code == 200, r.get_data(as_text=True)
    got = r.get_json()["prefs"]
    for k, v in patch.items():
        assert got[k] == v, k
    on_disk = json.loads((project / "configs" / "ux_preferences.json").read_text(encoding="utf-8"))
    assert on_disk["human_review_enabled"] is False and on_disk["accuracy_optin"] is True
    assert on_disk["_notes"], "保存偏好不得丢掉 _notes"

    # 越界 / 类型错误 → 400，且不落盘改坏文件。
    for bad in ({"workers_default": 999}, {"alert_debounce_frames": "x"},
                {"retention_days": 0}, {"human_review_enabled": "maybe"}):
        rr = client.post("/api/preferences", json={"patch": bad})
        assert rr.status_code == 400, bad
    assert client.post("/api/preferences", json={}).status_code == 400

    r = client.post("/api/preferences/reset")
    assert r.status_code == 200
    defaults = r.get_json()["prefs"]
    assert defaults["human_review_enabled"] is True
    assert defaults["workers_default"] == 8 and defaults["accuracy_optin"] is False


def test_cost_summary_reads_ledger_and_budget(project, client):
    import cost_tracker_r885 as ct

    tracker = ct.CostTracker(
        ledger_path=project / "reports" / "cost_ledger_r885.jsonl",
        prices_path=project / "configs" / "model_prices_r885.json",
    )
    tracker.record({"prompt_tokens": 1_000_000, "completion_tokens": 500_000},
                   "deepseek/deepseek-v4.1-flash")
    r = client.get("/api/cost/summary")
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True and data["cost_label"] == "est."
    assert data["all"]["calls"] == 1
    assert data["all"]["est_cost_usd"] == pytest.approx(0.6)  # 1M×$0.2 + 0.5M×$0.8
    assert "execution" in data and "est_cost_usd" in data["execution"]
    assert data["budget"]["budget_usd"] == pytest.approx(0.5)
    assert data["budget"]["budget_status"] in ("ok", "exceeded", "unknown")
    assert "不是账单" in data["note"]


def test_accuracy_estimate_endpoint_optin_and_n0(client):
    r = client.get("/api/accuracy/estimate")
    assert r.status_code == 200
    off = r.get_json()
    assert off["optin"] is False and off["status"] == "not_enabled"
    assert "n_reviewed" not in off and "auto_precision" not in off

    client.post("/api/preferences", json={"patch": {"accuracy_optin": True}})
    r = client.get("/api/accuracy/estimate")
    assert r.status_code == 200
    on = r.get_json()
    assert on["optin"] is True
    assert on["n_reviewed"] == 0 and on["status"] == "no_reviewed_data"
    assert on["card"]

    # 关闭开关时清掉本机估算文件（不留旧数字）。
    out = Path(client.application.config["PROJECT_ROOT"]) / "reports" / "accuracy_estimates_r890.json"
    assert out.is_file()
    client.post("/api/preferences", json={"patch": {"accuracy_optin": False}})
    assert not out.is_file()


# =========================================================================== P0-2 模型评测
def test_benchmark_datasets_and_plan(client):
    r = client.get("/api/benchmark/datasets")
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True
    ids = [d["id"] for d in data["datasets"]]
    assert ids == ["bbox56", "risk71"]
    by = {d["id"]: d for d in data["datasets"]}
    assert by["bbox56"]["n"] == 56 and by["bbox56"]["task"] == "recognition"
    assert by["risk71"]["n"] == 71 and by["risk71"]["task"] == "risk"
    assert by["bbox56"]["n_options"] == [8, 16, 32, 56]
    assert by["risk71"]["n_options"] == [8, 16, 32, 71]
    assert "非验收" in by["bbox56"]["caveat"] and "非验收" in by["risk71"]["caveat"]
    assert "非 gold" in by["risk71"]["caveat"]
    assert data["default_workers"] == 8

    plan = client.get("/api/benchmark/plan?dataset=bbox56&n=16&workers=8")
    assert plan.status_code == 200
    p = plan.get_json()
    assert p["ok"] is True and p["n"] == 16 and p["workers"] == 8
    assert "cost" in p and "time" in p and "tokens" in p
    assert p["time"]["wall_seconds_range"][0] >= 1
    assert "disclaimer" in p["cost"] or "note" in p["cost"]
    assert client.get("/api/benchmark/plan?dataset=nope").status_code == 400
    assert client.get("/api/benchmark/plan?dataset=risk71&n=999").get_json()["n"] == 71


def test_benchmark_run_requires_confirm_and_valid_dataset(client):
    r = client.post("/api/benchmark/run", json={"dataset": "bbox56", "n": 8, "workers": 2})
    assert r.status_code == 400 and "确认" in r.get_json()["error"]
    r = client.post("/api/benchmark/run", json={"dataset": "nope", "confirm": True})
    assert r.status_code == 400
    r = client.post("/api/benchmark/run", json={"dataset": "bbox56", "confirm": True, "n": 999})
    assert r.status_code == 400
    assert client.get("/api/benchmark/jobs/no-such-job").status_code == 404


def test_benchmark_bbox_mock_selfcheck_end_to_end(client):
    """真实 r878 引擎 + 真实 56 张基准包 + 不联网 mock 自检（证明评测链路可跑）。"""
    r = client.post("/api/benchmark/run", json={
        "dataset": "bbox56", "n": 8, "workers": 2, "confirm": True, "mock": True})
    assert r.status_code == 202, r.get_data(as_text=True)
    job_id = r.get_json()["job_id"]
    assert r.get_json()["mock"] is True
    job = _wait_job(client, f"/api/benchmark/jobs/{job_id}")
    assert job["status"] == "done", job.get("error")
    assert job["dataset"] == "bbox56" and job["done"] == 8 and job["total"] == 8
    res = job["result"]
    assert res["mock_selfcheck"] is True
    assert res["n_images"] == 8
    acc = res["accuracy"]
    assert "ap50" in acc and acc["gt"] > 0
    assert acc["n_images"] == 8
    assert res["latency"]["n"] == 8
    assert res["recommended_workers"] >= 1
    assert "p50_s" in res["alert_lag_seconds"] and "p95_s" in res["alert_lag_seconds"]
    assert "cost" in res["cost_estimate"]
    assert res["mock_selfcheck"] is True
    assert (Path(client.application.config["PROJECT_ROOT"]) / "reports" / "benchmark_r892"
            / f"{job_id}_bbox56.json").is_file()
    # mock 自检不记入花费台账（不污染真实花费）。
    cost = client.get("/api/cost/summary").get_json()
    assert cost["all"]["calls"] == 0


def test_benchmark_risk_mock_selfcheck_end_to_end(client):
    r = client.post("/api/benchmark/run", json={
        "dataset": "risk71", "n": 8, "workers": 2, "confirm": True, "mock": True})
    assert r.status_code == 202, r.get_data(as_text=True)
    job = _wait_job(client, f"/api/benchmark/jobs/{r.get_json()['job_id']}")
    assert job["status"] == "done", job.get("error")
    res = job["result"]
    assert res["n"] == 8 and res["dataset"]["id"] == "risk71"
    acc = res["accuracy"]
    assert "miss_rate_conservative" in acc and "auto_false_positive_samples" in acc
    assert acc["positives_total"] + acc["negatives_total"] == 8
    assert "per_type" in res
    assert res["recommended_workers"] >= 1
    assert "p50_s" in res["alert_lag_seconds"]
    assert "cost_estimate" in res
    assert "items" not in res, "评测结果不应把逐条原始响应塞进 job 轮询响应"


# =========================================================================== P1-5 视频 1 FPS
def test_video_analyze_mock_end_to_end(client, tmp_path):
    video = _make_video(tmp_path / "demo_r892.mp4")
    r = client.post("/api/video/analyze", data={
        "file": (io.BytesIO(video.read_bytes()), "demo_r892.mp4"),
        "fps": "1", "workers": "2", "max_frames": "3", "mock": "true",
    }, content_type="multipart/form-data")
    assert r.status_code == 202, r.get_data(as_text=True)
    job_id = r.get_json()["job_id"]
    assert r.get_json()["fps"] == 1.0
    job = _wait_job(client, f"/api/video/jobs/{job_id}", timeout=40)
    assert job["status"] == "done", job.get("error")
    res = job["result"]
    assert res["engine"] == "video_analyzer_r876"
    assert res["meta"]["sample_fps"] == 1.0
    assert len(res["frames"]) == 3 and len(res["timeline"]) >= 0
    assert all("frame_path" not in f for f in res["frames"]), "不应向浏览器暴露本机绝对路径"
    assert all(f["frame_url"].startswith(f"/api/video/jobs/{job_id}/frame/") for f in res["frames"])
    assert res["summary"]["simulated"] is True
    assert "processed" in job["progress"] and "fps" in job["progress"] and "lag_s" in job["progress"]
    assert job["progress"]["processed"] == 3
    frame = client.get(res["frames"][0]["frame_url"])
    assert frame.status_code == 200 and frame.data[:2] == b"\xff\xd8"  # JPEG
    assert client.get(f"/api/video/jobs/{job_id}/frame/99").status_code == 404

    bad = client.post("/api/video/analyze", data={
        "file": (io.BytesIO(b"not a video"), "broken.mp4"), "mock": "true",
    }, content_type="multipart/form-data")
    assert bad.status_code == 400
    assert client.get("/api/video/jobs/nope").status_code == 404


# =========================================================================== P1-6 监控流
def test_stream_templates_probe_snapshot_and_collect(client, tmp_path, app, monkeypatch, request):
    t = client.get("/api/stream/templates")
    assert t.status_code == 200
    vendors = {v["vendor"]: v for v in t.get_json()["vendors"]}
    assert {"hikvision", "dahua", "uniview", "tplink", "generic"} <= set(vendors)
    labels = " ".join(v["label"] for v in vendors.values())
    assert "海康" in labels and "大华" in labels and "宇视" in labels and "TP-LINK" in labels and "通用" in labels
    assert vendors["hikvision"]["main"] and vendors["dahua"]["main"]

    video = _make_video(tmp_path / "stream_r892.mp4")
    # r896 安全默认：HTTP 路由不再接受裸本地路径；用 127.0.0.1 的 HTTP 假流并把这个
    # 地址显式加入白名单，才能测试 snapshot/probe/start 的正常成功路径。
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "127.0.0.1")
    server, base = _serve_stream_dir(tmp_path)
    request.addfinalizer(server.server_close)
    request.addfinalizer(server.shutdown)
    stream_url = f"{base}/{video.name}"
    snap = client.post("/api/stream/snapshot", json={"url": stream_url, "timeout": 6})
    assert snap.status_code == 200, snap.get_data(as_text=True)
    sdata = snap.get_json()
    assert sdata["ok"] is True and sdata["frame_url"].startswith("/api/stream/snapshots/")
    img = client.get(sdata["frame_url"])
    assert img.status_code == 200 and img.data[:2] == b"\xff\xd8"
    assert "path" not in sdata

    probe = client.post("/api/stream/probe", json={"url": stream_url, "timeout": 6})
    assert probe.status_code == 200
    pdata = probe.get_json()
    assert pdata["ok"] is True and pdata["reachable"] is True and pdata["frame_read"] is True
    assert pdata["width"] == 160 and pdata["height"] == 120

    # 密码不得回显：假装是一条带密码的 RTSP；探测失败也要 200 + 中文原因，且响应里没有明文密码。
    bad = client.post("/api/stream/probe", json={
        "url": "rtsp://admin:TopSecret-r892@127.0.0.1:1/Streaming/Channels/101", "timeout": 2})
    assert bad.status_code == 200
    braw = bad.get_data(as_text=True)
    assert "TopSecret-r892" not in braw
    assert bad.get_json()["ok"] is False and bad.get_json()["error"]

    started = client.post("/api/stream/start", json={
        "url": stream_url, "max_frames": 3, "mock": True})
    assert started.status_code == 202, started.get_data(as_text=True)
    job_id = started.get_json()["job_id"]
    assert "TopSecret" not in started.get_data(as_text=True)
    job = _wait_job(client, f"/api/stream/jobs/{job_id}", timeout=40)
    assert job["status"] == "done", job.get("error")
    assert len(job["frames"]) == 3 and len(job["timeline"]) >= 0
    assert job["progress"]["processed"] == 3 and "processed" in job["progress"]
    assert job["summary"]["simulated"] is True
    assert all("frame_path" not in f for f in job["frames"])
    fr = client.get(job["frames"][0]["frame_url"])
    assert fr.status_code == 200 and fr.data[:2] == b"\xff\xd8"
    assert client.post(f"/api/stream/jobs/{job_id}/stop").status_code == 200
    assert client.post("/api/stream/jobs/nope/stop").status_code == 404
    assert client.get("/api/stream/jobs/nope").status_code == 404


# =========================================================================== P1-7 记录 + PDF
def test_analysis_records_list_detail_and_pdf(project, client, monkeypatch):
    rid, report_path = _write_report(project)
    r = client.get("/api/analysis_records")
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True and data["count"] >= 1
    rec = next(x for x in data["records"] if x["id"] == rid)
    assert rec["title"] == "demo_r892" and rec["high_risk"] == 1
    raw = r.get_data(as_text=True)
    assert "report_path" not in rec and str(project) not in raw

    detail = client.get(f"/api/analysis_records/{rid}")
    assert detail.status_code == 200
    dd = detail.get_json()
    assert dd["ok"] is True and dd["report"]["sample_id"] == "demo_r892"
    assert dd["record"]["id"] == rid
    assert client.get("/api/analysis_records/no-such-record").status_code == 404

    import report_pdf_r875 as rp

    calls = {}

    def fake_render(record_id, out_pdf, **kwargs):
        calls["id"] = record_id
        Path(out_pdf).write_bytes(b"%PDF-1.4\n% r892 fake pdf\n")
        return {"ok": True, "path": str(out_pdf), "pages": 1, "bytes": 30}

    monkeypatch.setattr(rp, "render_record_pdf", fake_render)
    pdf = client.get(f"/api/report/{rid}/pdf?record_id={rid}")
    assert pdf.status_code == 200, pdf.get_data(as_text=True)
    assert pdf.data.startswith(b"%PDF")
    assert "application/pdf" in pdf.headers.get("Content-Type", "")
    assert calls["id"] == rid
    assert client.get("/api/report/no-such-record/pdf").status_code == 404
    assert client.get("/api/report/..%2Fetc/pdf").status_code in (400, 404)


# =========================================================================== P0-4 / UI 静态接线
def test_gui_static_wires_all_wave2_entries():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    # 新 tab / panel
    for needle in ('id="tab-benchmark"', 'id="panel-benchmark"', 'id="tab-stream"',
                   'id="panel-stream"', 'id="tab-records"', 'id="panel-records"',
                   'aria-label="模型评测"', 'aria-label="监控流"', 'aria-label="分析记录"'):
        assert needle in html, f"缺少入口：{needle}"
    assert html.count('role="tab"') == 13  # r906 新增「操作日志」

    # P0-1 多模型管理：三块 + Key 安全文案 + 全 CRUD 接线
    for needle in ("多模型 / API Key 管理", "我们不给 Key", "configs/llm_profiles.json",
                   "gitignore", "不回显", "识别模型（可多选）", "风险分析模型（可多选）",
                   "统筹调度AI", "保存并测试连接", "/api/profiles", "/test", "activate",
                   "data-prof-action", "deleteProfileById", "onProfilesChange",
                   "type=\"password\" autocomplete=\"new-password\""):
        assert needle in html, f"多模型管理缺少：{needle}"
    assert "删除后该档案的 API Key 与全部用途将一并撤销" in html

    # P0-2 评测：基准/张数/workers/预计费用耗时/确认/进度/结果
    for needle in ("模型评测", "/api/benchmark/datasets", "/api/benchmark/plan",
                   "/api/benchmark/run", "/api/benchmark/jobs/", "benchConfirm",
                   "benchWorkers", "benchEstimate", "benchProgress", "benchResult",
                   "越多越准", "我确认：评测会真实调用模型并消耗 token / 费用",
                   "建议并发", "预警滞后", "renderBenchResult", "alert_lag_seconds"):
        assert needle in html, f"模型评测缺少：{needle}"

    # P0-3 偏好 + 花费
    for needle in ("id=\"prefsBox\"", "human_review_enabled", "prefHumanReview",
                   "prefDebounce", "prefHighRiskImmediate", "prefWorkers", "prefMaxCost",
                   "prefRetention", "prefAccuracyOptin", "/api/preferences",
                   "/api/cost/summary", "/api/accuracy/estimate", "id=\"costPill\"",
                   "本次 est.", "累计 est.", "loadCostSummary", "renderCostPill",
                   "accuracy_optin"):
        assert needle in html, f"偏好/花费缺少：{needle}"

    # P0-4 思考过程
    for needle in ('id="thinkingBox"', "模型思考 / 判定过程", "renderThinking(data)",
                   "不是模型的原始思维链", "routingBrief(r)", "analysis_errors",
                   "judge_reasons", "decision_reasons", "human_review_gate",
                   "auto_decision_allowed", "per_type", "renderVideoThinking"):
        assert needle in html, f"思考过程缺少：{needle}"

    # P1-5 视频 1FPS
    for needle in ("/api/video/analyze", "/api/video/jobs/", "runVideoAnalysis",
                   "isVideoFile(state.file)", "videoBox", "renderVideoProgress",
                   "renderVideoResult", "r892TimelineHtml", "measured_fps", "lag_s",
                   "1FPS 视频分析进行中"):
        assert needle in html, f"视频接线缺少：{needle}"

    # P1-6 监控流
    for needle in ("/api/stream/templates", "/api/stream/probe", "/api/stream/snapshot",
                   "/api/stream/start", "/api/stream/jobs/", "streamProbe", "streamSnapshot",
                   "streamStart", "streamStop", "海康", "大华", "宇视", "TP-LINK", "通用",
                   "streamVendor", "streamPreview", "streamResult"):
        assert needle in html, f"监控流接线缺少：{needle}"

    # P1-7 分析记录 + PDF
    for needle in ("/api/analysis_records", "loadAnalysisRecords", "openAnalysisRecord",
                   "openRecordPdf", 'id="dlPdf"', "下载 PDF", "data-rec-pdf", "data-rec-open"):
        assert needle in html, f"分析记录/PDF 缺少：{needle}"

    # 不破坏 r884 的新功能
    for needle in ("analysisErrorsHtml", "mainpathNoteHtml", "decisionLabel", "routingBrief",
                   "renderGatewayDispatch", "startGuide", "honestyBar", "mockBanner",
                   "human_review_required", "record_only"):
        assert needle in html, f"r884 接线被破坏：{needle}"


# =========================================================================== P1-8 数字刷新
def test_numbers_refresh_accuracy_and_ai_overview(client):
    acc = client.get("/api/model_accuracy").get_json()
    blob = json.dumps(acc, ensure_ascii=False)
    for needle in ("0.3984", ".3984", "旧 GT", "0.4044", ".4044", "0.3049", ".3049",
                   "0.1628", ".1628", "0.2360", ".2360", "38.7%", "80%", "1.000",
                   "1.041", "1.207", "62%"):
        assert needle in blob, f"/api/model_accuracy 缺少最新口径：{needle}"
    assert acc["refresh"] != "r838"
    assert "旧尺" in blob or "旧 GT" in blob
    assert "GT v2" in blob
    assert "非验收" in blob

    ov = client.get("/api/ai_overview").get_json()
    oblob = json.dumps(ov, ensure_ascii=False)
    for needle in (".3984", ".4044", ".3049", ".1628", ".2360", "38.7%", "80%",
                   "1.000", "62%", "Kimi", "6.45%"):
        assert needle in oblob, f"/api/ai_overview 缺少最新口径：{needle}"
    assert ov["snapshot_at"] and ov["acceptance"]["status"] == "NO-GO"
    assert ov["exploratory"] is True and ov["independent_acceptance"] is False

    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    # 首屏 / 接入指引弹窗不再印旧数（0.3366 / 82.4% / 69.2%）。
    assert "56 张独立确认 0.3366（未站住）" not in html
    assert "mAP50 82.4%" not in html
    assert "容器 AP50 69.2%" not in html
    for needle in (".3984", ".4044", "38.7%", "80%"):
        assert needle in html, f"首屏/指引文案缺少最新数字：{needle}"
