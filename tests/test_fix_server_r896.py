"""r896 server-4 修复回归（先红后绿）。

覆盖：
- S4-02 make_benchmark_llm_call 捕获 provider usage，且线程隔离；
- S4-03 并发 analyze 的 CostTracker 分桶不再串（execution_id ↔ ledger 行一致）；
- S3-02 LabInventory 并发 upsert 不丢条；损坏 JSON 报错且不覆盖原文件；
- S4-07 4 个 POST 端点对非 dict JSON body 返回 400；
- S3-03 /api/alerts?limit= 1..200 生效，limit=0 回空，负值 400。

全部本机、离线；临时项目根在 tmp_path，不写仓库 memory/、reports/。
"""

from __future__ import annotations

import io
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")

import server as server_mod  # noqa: E402
import lab_memory  # noqa: E402
import llm as llm_mod  # noqa: E402
import cost_tracker_r885 as ct  # noqa: E402
from server import create_app, make_benchmark_llm_call  # noqa: E402
from test_ui_wave2_r892 import _make_project as _make_ui_project  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_MODEL_DISPATCH", "SAFETY_HUMAN_REVIEW_ENABLED",
                "SAFETY_ALERT_DEBOUNCE_FRAMES", "SAFETY_LLM_TIMEOUT"):
        monkeypatch.delenv(key, raising=False)
    yield


# =========================================================================== S4-02 usage
class _FakeVisionUsage:
    """模拟 llm.py 的客户端：analyze_image 只返回解析后的 JSON（不返回 usage），
    原始 provider usage 只在 _post 的返回里 —— 和真实 OpenAICompatibleVisionLLM 一样。"""

    model = "fake-usage-model"

    def __init__(self):
        self._ctx = threading.local()

    def analyze_image(self, prompt, image_path, task="perception"):
        # 编号写在线程本地：并发时每个线程靠自己那份编号造不同 usage。
        try:
            self._ctx.i = int(Path(image_path).stem.rsplit("_", 1)[-1])
        except (TypeError, ValueError):
            self._ctx.i = 0
        self._post([{"role": "user", "content": prompt}])
        return {"boxes": []}

    def _post(self, messages, response_format=True):
        i = int(getattr(self._ctx, "i", 0))
        return {
            "choices": [{"message": {"content": "{\"boxes\": []}"}}],
            "usage": {"prompt_tokens": 100 + i, "completion_tokens": i,
                      "total_tokens": 100 + 2 * i},
        }


def test_make_benchmark_llm_call_captures_provider_usage(monkeypatch, tmp_path):
    fake = _FakeVisionUsage()
    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda **kw: fake)
    call, model, source = make_benchmark_llm_call(settings={
        "api_key": "sk-test-fake", "model": "fake-usage-model",
        "base_url": "https://example.invalid/v1", "provider": "openai",
    })
    assert model == "fake-usage-model" and source == "current_settings"

    img = tmp_path / "frame_0.jpg"
    img.write_bytes(b"not-an-image")
    out = call(str(img), "p")
    assert "error" not in out or out.get("error") is None
    assert out["usage"] == {"prompt_tokens": 100, "completion_tokens": 0, "total_tokens": 100}


def test_make_benchmark_llm_call_usage_is_thread_local(monkeypatch, tmp_path):
    fake = _FakeVisionUsage()
    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda **kw: fake)
    call, _, _ = make_benchmark_llm_call(settings={
        "api_key": "sk-test-fake", "model": "fake-usage-model",
        "base_url": "https://example.invalid/v1", "provider": "openai",
    })
    paths = []
    for i in range(8):
        p = tmp_path / f"frame_{i}.jpg"
        p.write_bytes(b"x")
        paths.append(p)

    def one(i):
        return i, call(str(paths[i]), "p")

    with ThreadPoolExecutor(max_workers=8) as pool:
        outs = list(pool.map(one, range(8)))
    for i, out in outs:
        assert out["usage"] is not None, f"thread {i} lost usage"
        assert out["usage"]["prompt_tokens"] == 100 + i
        assert out["usage"]["completion_tokens"] == i


def test_make_benchmark_llm_call_no_usage_stays_none(monkeypatch, tmp_path):
    class _NoUsage(_FakeVisionUsage):
        def _post(self, messages, response_format=True):
            return {"choices": [{"message": {"content": "{\"boxes\": []}"}}]}

    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda **kw: _NoUsage())
    call, _, _ = make_benchmark_llm_call(settings={
        "api_key": "sk-test-fake", "model": "fake-usage-model",
        "base_url": "https://example.invalid/v1", "provider": "openai",
    })
    img = tmp_path / "frame_0.jpg"
    img.write_bytes(b"x")
    assert call(str(img), "p")["usage"] is None


# =========================================================================== S4-03 cost tracker
class _UsageReport:
    def __init__(self, dispatch):
        self.dispatch = dispatch

    def to_dict(self):
        return {
            "sample_id": "cost_demo_r893", "scenario": "chemistry_lab", "mode": "api",
            "analysis_mode": "multi_agent", "strategy_version": "v0.9-rules-fast",
            "frame_count": 1, "duration_ms": 12, "model_calls": 1, "tool_calls": 0,
            "config": {"model": "deepseek/deepseek-v4.1-flash", "dispatch": self.dispatch},
            "findings": [], "summary": {"total": 0, "effective": 0, "by_status": {},
                                        "by_severity": {}, "high_risk": 0,
                                        "needs_human_review": 0},
            "conflicts": [], "traces": [], "analysis_errors": [],
            "lab_items": [], "process_states": [], "sensor_fusion": {},
            "incompatibility": [], "inventory_hits": {}, "risk_forecast": None,
        }


class _UsagePool:
    def __init__(self, dispatch):
        self.dispatch = dispatch

    def analyze(self, *a, **k):
        out = k.get("output_dir")
        if out:
            Path(out).mkdir(parents=True, exist_ok=True)
        return _UsageReport(self.dispatch)


def _dispatch_for_concurrency():
    model = "deepseek/deepseek-v4.1-flash"
    return {
        "schema": "model-dispatcher-r880-v1", "enabled": True, "calls": 2,
        "model_used": model,
        "usage": {"prompt_tokens": 200, "completion_tokens": 100, "total_tokens": 300,
                  "calls_with_usage": 2, "calls": 2},
        "usage_log": [
            {"ts": "2026-12-21T22:00:00+08:00", "task": "risk", "model": model,
             "prompt_tokens": 120, "completion_tokens": 60, "total_tokens": 180},
            {"ts": "2026-12-21T22:00:01+08:00", "task": "perception", "model": model,
             "prompt_tokens": 80, "completion_tokens": 40, "total_tokens": 120},
        ],
        "routing_log": [], "candidate_sources": [], "notes": {},
    }


def _post_analyze(client):
    return client.post("/api/analyze", data={
        "file": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 32), "cost_demo_r893.png"),
        "scenario": "chemistry_lab",
    }, content_type="multipart/form-data")


def test_concurrent_analyze_execution_buckets_do_not_mix(monkeypatch, tmp_path):
    project = _make_ui_project(tmp_path)
    app = create_app(project)
    app.config["TESTING"] = True
    app.config["PIPELINE_POOL"] = _UsagePool(_dispatch_for_concurrency())

    # 两个 analyze 都走到 start_execution 后再放行 → 旧实现共享同一个 _execution_id/_bucket，
    # 一方会拿到自己的 id 却把 ledger 行记到另一方 id 下；新实现（各自 tracker）不受影响。
    barrier = threading.Barrier(2, timeout=15)
    orig = ct.CostTracker.start_execution

    def synced(self, execution_id=None):
        eid = orig(self, execution_id)
        barrier.wait()
        return eid

    monkeypatch.setattr(ct.CostTracker, "start_execution", synced)

    def one(_):
        with app.test_client() as c:
            return _post_analyze(c)

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(one, range(2)))
    for r in responses:
        assert r.status_code == 200, r.get_data(as_text=True)
    data = [r.get_json() for r in responses]
    assert all(d["cost"]["recorded"] is True for d in data)
    ids = {d["cost"]["execution_id"] for d in data}
    assert len(ids) == 2, f"两个 analyze 应该各有 execution_id: {ids}"

    ledger_path = project / "reports" / "cost_ledger_r885.jsonl"
    rows = [json.loads(x) for x in ledger_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    for d in data:
        eid = d["cost"]["execution_id"]
        mine = [row for row in rows if row.get("execution_id") == eid]
        assert len(mine) == len(d["cost"]["records"]) == 2, (
            f"execution {eid} 的 ledger 行 {len(mine)} 与响应 records {len(d['cost']['records'])} 不一致"
        )
    summary = app.test_client().get("/api/cost/summary").get_json()
    assert summary["all"]["calls"] == 4
    assert summary["execution"]["calls"] == 2, "「本次」不应混入另一个并发请求的 2 条"


# =========================================================================== S3-02 inventory
def test_inventory_concurrent_upserts_are_not_lost(monkeypatch, tmp_path):
    path = tmp_path / "memory" / "lab_inventory.json"
    n = 40
    orig_save = lab_memory.LabInventory.save

    def slow_save(self, data):
        time.sleep(0.005)  # 放大旧实现 load→save 的竞态窗口；新实现持锁只会变慢仍正确
        return orig_save(self, data)

    monkeypatch.setattr(lab_memory.LabInventory, "save", slow_save)
    barrier = threading.Barrier(n, timeout=20)
    errors = []

    def worker(i):
        try:
            inv = lab_memory.LabInventory(path)
            barrier.wait()
            inv.upsert(f"试剂{i:02d}", hazard_class="inert")
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)

    assert not errors, errors[:3]
    items = lab_memory.LabInventory(path).items()
    names = {it.get("name") for it in items}
    assert len(items) == n, f"并发 upsert 丢了 {n - len(items)} 条"
    assert names == {f"试剂{i:02d}" for i in range(n)}


def test_inventory_corrupt_json_raises_and_file_is_preserved(tmp_path):
    path = tmp_path / "memory" / "lab_inventory.json"
    path.parent.mkdir(parents=True)
    broken = '{"version": 1, "items": [{"name": "丙酮"'
    path.write_text(broken, encoding="utf-8")

    inv = lab_memory.LabInventory(path)
    with pytest.raises(lab_memory.InventoryDataError):
        inv.items()
    with pytest.raises(lab_memory.InventoryDataError):
        inv.upsert("乙醇", hazard_class="flammable")
    assert path.read_text(encoding="utf-8") == broken, "损坏的登记表不得被空表/新表覆盖"


def test_inventory_api_corrupt_reports_error_and_keeps_file(tmp_path):
    project = _make_ui_project(tmp_path)
    mem = project / "memory" / "lab_inventory.json"
    mem.parent.mkdir(parents=True, exist_ok=True)
    broken = '{"version": 1, "items": [{"name": "丙酮"'
    mem.write_text(broken, encoding="utf-8")
    client = create_app(project).test_client()

    r = client.get("/api/inventory")
    assert r.status_code == 500
    body = r.get_json()
    assert body["ok"] is False and body.get("error"), body
    assert "损坏" in body["error"] or "读取失败" in body["error"]

    r = client.post("/api/inventory", json={"name": "乙醇", "hazard_class": "flammable"})
    assert r.status_code == 500 and r.get_json()["ok"] is False
    assert mem.read_text(encoding="utf-8") == broken


# =========================================================================== S4-07 non-dict JSON
@pytest.mark.parametrize("endpoint", [
    "/api/profiles/nope/test", "/api/stream/probe",
    "/api/stream/snapshot", "/api/stream/start",
])
@pytest.mark.parametrize("body", [[1, 2], "x", 1])
def test_non_object_json_body_returns_400(tmp_path, endpoint, body):
    project = _make_ui_project(tmp_path)
    app = create_app(project)
    app.config["TESTING"] = True
    client = app.test_client()
    r = client.post(endpoint, json=body)
    assert r.status_code == 400, (endpoint, body, r.status_code, r.get_data(as_text=True)[:300])
    data = r.get_json()
    assert data and data.get("ok") is False


# =========================================================================== S3-03 alerts limit
def test_alerts_limit_honored_up_to_200_zero_empty_negative_400(tmp_path):
    project = _make_ui_project(tmp_path)
    app = create_app(project)
    app.config["TESTING"] = True
    state_dir = tmp_path / "alerts_state"
    state_dir.mkdir(parents=True)
    app.config["ALERT_STATE_DIR"] = str(state_dir)
    with (state_dir / "alerts.jsonl").open("w", encoding="utf-8") as fh:
        for i in range(60):
            fh.write(json.dumps({"alert_id": f"a{i:03d}", "camera": "c1"}) + "\n")
    client = app.test_client()

    r = client.get("/api/alerts?limit=200")
    assert r.status_code == 200
    d = r.get_json()
    assert d["count"] == 60 and len(d["alerts"]) == 60, f"limit=200 只返回 {d['count']}"
    assert [a["alert_id"] for a in d["alerts"]] == [f"a{i:03d}" for i in range(60)]

    d = client.get("/api/alerts?limit=10").get_json()
    assert d["count"] == 10 and [a["alert_id"] for a in d["alerts"]] == [f"a{i:03d}" for i in range(50, 60)]

    d = client.get("/api/alerts?limit=0").get_json()
    assert d["ok"] is True and d["count"] == 0 and d["alerts"] == []

    assert client.get("/api/alerts?limit=-1").status_code == 400
    assert client.get("/api/alerts?limit=abc").status_code == 400
