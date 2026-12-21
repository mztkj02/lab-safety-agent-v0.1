"""r864: fixes for the r862 clean-room cold-start acceptance findings.

Covers:
- K2  configs/model routers carry repo-relative weight paths only (no D:/XHHinfo);
      loaders resolve them against the repo root; the default fusion config still
      exposes the same 8 sources and pilot15 config default (.8451) is untouched
      (recomputed by scripts/fusion_eval_r816.py, not here).
- K1  a clean client without models/*.pt gets explicit warnings from /api/status,
      /api/ai_overview and /api/gateway_status; the GUI shows one notice line.
- K2  API / prediction-backed sources with a missing preds_path are not
      "available": /api/fusion_sources reports cache_missing, bbox_fusion
      available_sources returns False.
- K3  「待复核」uses one definition: summary.pending_review (review queue count)
      equals /api/events queue_count and /api/events/review-queue count, while
      the old needs_human_review flag keeps its per-finding meaning.
- K5  start_gui.bat honours an argument or SAFETY_GUI_PORT (default 8000);
      requirements.txt declares the optional ultralytics dependency.
- K7  LICENSE exists and is conservative (internal use only, no open-source grant).
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "app", ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

pytest.importorskip("flask")
from server import create_app  # noqa: E402

import bbox_fusion as bf  # noqa: E402

LLM_ENV_KEYS = (
    "SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL", "SAFETY_LLM_IMAGE_FORMAT",
)


# --------------------------------------------------------------------------- helpers
def _walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _walk_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_strings(item)


def _clean_project(tmp_path: Path) -> Path:
    """A clean-client-like project: no models/*.pt, no reports predictions/cache."""
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True)
    shutil.copy(ROOT / "ui" / "index.html", root / "ui")
    (root / "configs").mkdir()
    for name in ("strategy_current.json", "fusion_sources.json", "model_registry.json"):
        shutil.copy(ROOT / "configs" / name, root / "configs")
    (root / "models").mkdir()
    for path in (ROOT / "models").glob("*.json"):
        shutil.copy(path, root / "models")
    return root


# --------------------------------------------------------------------------- K2: paths
def test_runtime_configs_have_no_absolute_weight_paths():
    files = [
        ROOT / "configs" / "fusion_sources.json",
        ROOT / "configs" / "model_registry.json",
        *sorted((ROOT / "models").glob("lab_items_yolo.expert_router*.json")),
    ]
    assert len(files) >= 5
    drive_abs = re.compile(r"^[A-Za-z]:[\\/]")
    for path in files:
        text = path.read_text(encoding="utf-8-sig")
        assert "XHHinfo" not in text, f"{path.name} 仍含本机绝对路径"
        payload = json.loads(text)
        for value in _walk_strings(payload):
            assert not drive_abs.match(value), f"{path.name}: 绝对路径 {value!r}"


def test_relative_weight_paths_resolve_against_repo_root():
    import model_gateway as gw

    cfg = bf.load_config()
    by_name = {s["name"]: s for s in bf.load_sources()}
    assert by_name["coco_yolo_ens"]["weights_paths"] == [
        f"weights/coco_yolo_ens/{name}"
        for name in ("yolo26l.pt", "yolo26m.pt", "yolo26x.pt", "yolo11l.pt", "yolo11x.pt")
    ]
    # bbox_fusion resolves relative paths against the repo root, not the CWD.
    for rel in by_name["coco_yolo_ens"]["weights_paths"]:
        assert not Path(rel).is_absolute()
        assert bf._resolve(rel) == ROOT / rel
        assert bf._resolve(rel).is_file(), rel
        assert gw.resolve_weights_path(rel) == ROOT / rel
    # Default fusion list is unchanged by the path rewrite.
    assert [s["name"] for s in bf.active_sources()] == [
        "deepseek_vlm", "owlv2", "vlm_v3", "kimi_vlm",
    ]
    assert cfg["exploratory_pilot15"]["config_default_ap50"] == pytest.approx(0.8451)
    assert len(by_name) == 8

    router = json.loads((ROOT / "models" / "lab_items_yolo.expert_router_chemeq25.json").read_text(encoding="utf-8"))
    for spec in router["branches"].values():
        assert not Path(spec["weights"]).is_absolute()
        assert (ROOT / spec["weights"]).is_file(), spec["weights"]


def test_expert_router_relative_weights_resolve_against_project_root(tmp_path, monkeypatch):
    import lab_yolo

    seen = {}

    class _FakeYOLO:
        def __init__(self, path):
            seen["path"] = path

    fake_ultra = types.ModuleType("ultralytics")
    fake_ultra.YOLO = _FakeYOLO
    fake_torch = types.ModuleType("torch")
    fake_torch.cuda = types.SimpleNamespace(is_available=lambda: False)
    monkeypatch.setitem(sys.modules, "ultralytics", fake_ultra)
    monkeypatch.setitem(sys.modules, "torch", fake_torch)

    cfg = tmp_path / "router.json"
    cfg.write_text(json.dumps({
        "branches": {"b": {
            "kind": "yolo", "weights": "weights/expert_router/_r864_stub.pt",
            "classes": ["beaker"], "resolution": 640,
        }},
    }), encoding="utf-8")
    monkeypatch.setenv("SAFETY_LAB_YOLO_EXPERT_CONFIG", str(cfg))
    detector = lab_yolo.LabYoloDetector(
        tmp_path / "w.pt", conf=0.25, thresholds={}, review_queue=False,
        review_queue_path=tmp_path / "queue.jsonl", overrides={},
    )
    detector._load_expert()
    assert Path(seen["path"]) == lab_yolo.PROJECT_ROOT / "weights/expert_router/_r864_stub.pt"


# --------------------------------------------------------------------------- K2: preds availability
def test_available_sources_checks_preds_path_and_cached_local_sources(tmp_path, monkeypatch):
    cached = tmp_path / "cached.json"
    cached.write_text("{}", encoding="utf-8")
    missing = tmp_path / "missing.json"
    cfg = tmp_path / "fusion_sources.json"
    cfg.write_text(json.dumps({"sources": [
        {"name": "api_cached", "kind": "api", "api_key_env": "R864_TEST_KEY", "weights_paths": [], "preds_path": str(cached)},
        {"name": "api_nocache", "kind": "api", "api_key_env": "R864_TEST_KEY", "weights_paths": []},
        {"name": "api_missing", "kind": "api", "api_key_env": "R864_TEST_KEY", "weights_paths": [], "preds_path": str(missing)},
        {"name": "local_cache_only", "kind": "local_weights", "weights_paths": [str(tmp_path / "absent.pt")], "preds_path": str(cached)},
        {"name": "local_nothing", "kind": "local_weights", "weights_paths": [str(tmp_path / "absent.pt")]},
    ]}), encoding="utf-8")
    monkeypatch.setenv("R864_TEST_KEY", "x")
    av = bf.available_sources(cfg, registry_path=tmp_path / "none.json")
    assert av == {
        "api_cached": True,
        "api_nocache": True,
        "api_missing": False,
        "local_cache_only": True,
        "local_nothing": False,
    }
    # An API source with a declared preds_path is not available without its key either.
    monkeypatch.delenv("R864_TEST_KEY", raising=False)
    assert bf.available_sources(cfg, registry_path=tmp_path / "none.json")["api_cached"] is False
    # The real config still marks all 8 pilot15 sources available on this checkout
    # (weights or cached predictions exist), matching the runtime tests.
    avail = bf.available_sources()
    assert all(avail[name] is True for name in (
        "deepseek_vlm", "coco_yolo_ens", "grounding_dino", "owlv2",
        "yolo_world", "ctg2_yolo11s", "vlm_v3", "kimi_vlm",
    ))


# --------------------------------------------------------------------------- K1: local weights warnings
def test_clean_project_status_and_ai_overview_warn_local_weights_missing(tmp_path):
    root = _clean_project(tmp_path)
    client = create_app(root).test_client()

    status = client.get("/api/status").get_json()
    assert status["local_weights_missing"] == [
        "models/lab_items_yolo.pt", "models/heinsight_chemical.pt",
    ]
    assert status["local_yolo_available"] is False
    assert status["local_chemical_available"] is False
    assert status["warnings"] and "本地权重缺失，已跳过本地 YOLO（仅 VLM）" in status["warnings"][0]
    assert "models/lab_items_yolo.pt" in status["warnings"][0]

    overview = client.get("/api/ai_overview").get_json()
    assert overview["local_weights_missing"] == status["local_weights_missing"]
    assert overview["warnings"] == status["warnings"]
    assert overview["local_yolo_available"] is False


def test_status_has_no_local_weight_warning_when_both_weights_exist(tmp_path):
    root = _clean_project(tmp_path)
    for rel in ("models/lab_items_yolo.pt", "models/heinsight_chemical.pt"):
        (root / rel).write_bytes(b"fake-weights")
    status = create_app(root).test_client().get("/api/status").get_json()
    assert status["warnings"] == []
    assert status["local_weights_missing"] == []
    assert status["local_yolo_available"] is True
    assert status["local_chemical_available"] is True


def test_gateway_status_carries_local_weight_sync_without_changing_legacy_warnings(tmp_path, monkeypatch):
    import model_gateway as gw

    root = _clean_project(tmp_path)
    monkeypatch.setattr(gw, "check_health", lambda entry, timeout=3.0, env=None: {
        "status": "ok", "latency_ms": 0.05, "detail": "mock ok",
    })
    monkeypatch.setattr(gw, "discover_local_endpoints", lambda *a, **k: [])
    data = create_app(root).test_client().get("/api/gateway_status").get_json()
    assert data["local_weights_missing"] == [
        "models/lab_items_yolo.pt", "models/heinsight_chemical.pt",
    ]
    assert data["local_warnings"] and "本地权重缺失，已跳过本地 YOLO（仅 VLM）" in data["local_warnings"][0]
    assert data["local_yolo_available"] is False
    # legacy fields stay untouched (gateway wiring tests assert warnings == [] / status == "ok")
    assert data["warnings"] == []
    assert data["status"] == "ok"


# --------------------------------------------------------------------------- K2: fusion status
def test_clean_project_fusion_sources_report_cache_missing_not_available(tmp_path):
    root = _clean_project(tmp_path)
    client = create_app(root).test_client()
    data = client.get("/api/fusion_sources").get_json()
    by_name = {s["name"]: s for s in data["builtin_sources"]}

    for name in ("deepseek_vlm", "vlm_v3", "kimi_vlm"):
        src = by_name[name]
        assert src["status"] == "cache_missing", name
        assert src["status_label"] == "缓存缺失·需先跑预测"
        assert src["cache_missing"] is True
        assert src["preds_available"] is False
        assert src["runtime_available"] is False
    assert set(data["cache_missing_sources"]) >= {"deepseek_vlm", "vlm_v3", "kimi_vlm"}
    assert data["runtime_available_count"] == 0
    assert any("缓存缺失·需先跑预测" in w and "kimi_vlm" in w for w in data["warnings"])

    # Local enabled source also stops claiming "available" without weights/preds.
    owlv2 = by_name["owlv2"]
    assert owlv2["enabled"] is True
    assert owlv2["status"] == "missing_weights"
    assert owlv2["weights_available"] is False
    assert owlv2["runtime_available"] is False
    assert any("owlv2" in w for w in data["warnings"])


def test_fusion_sources_available_again_when_preds_cache_is_present(tmp_path):
    root = _clean_project(tmp_path)
    cfg = json.loads((ROOT / "configs" / "fusion_sources.json").read_text(encoding="utf-8"))
    for src in cfg["sources"]:
        rel = src.get("preds_path")
        if rel and (ROOT / rel).is_file():
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, dest)
    data = create_app(root).test_client().get("/api/fusion_sources").get_json()
    by_name = {s["name"]: s for s in data["builtin_sources"]}
    kimi = by_name["kimi_vlm"]
    assert kimi["status"] == "available" and kimi["cache_missing"] is False
    assert kimi["runtime_available"] is True
    assert data["cache_missing_sources"] == []


# --------------------------------------------------------------------------- K3: unified review count
class _DummyReport:
    def __init__(self):
        self.findings = _findings()

    def to_dict(self):
        return {
            "sample_id": "r864_pending", "scenario": "chemistry_lab", "mode": "api",
            "analysis_mode": "multi_agent", "strategy_version": "v0.9-rules-fast",
            "frame_count": 1, "duration_ms": 5, "model_calls": 2, "tool_calls": 0,
            "findings": _findings(),
            # r862 shape: flag count = 1 (the rejected spill finding only)
            "summary": {"total": 3, "effective": 2, "by_status": {"uncertain": 2, "rejected": 1},
                        "high_risk": 0, "needs_human_review": 1},
            "conflicts": [], "traces": [], "analysis_errors": [],
        }


def _findings():
    return [
        {"risk_type": "reagent_management", "severity": "uncertain", "status": "uncertain",
         "confidence": 0.49, "evidence": "unlabeled bottle", "recommendation": "label it",
         "needs_human_review": False},
        {"risk_type": "flammable_near_heat", "severity": "uncertain", "status": "uncertain",
         "confidence": 0.49, "evidence": "paper near hot plate", "recommendation": "move it",
         "needs_human_review": False},
        {"risk_type": "spill_or_obstruction", "severity": "uncertain", "status": "rejected",
         "confidence": 0.0, "evidence": "unclear spill", "recommendation": "check",
         "needs_human_review": True},
    ]


class _DummyPool:
    def analyze(self, *a, **k):
        out = k.get("output_dir")
        if out:
            Path(out).mkdir(parents=True, exist_ok=True)
        return _DummyReport()


def _review_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True)
    (root / "ui" / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    for name in ("data", "configs", "versions", "memory", "rules"):
        (root / name).mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    (root / "versions" / "rules_v0.1.json").write_text(
        json.dumps({"version": "v0.1", "rules": []}), encoding="utf-8")
    shutil.copy(ROOT / "rules" / "lab_safety_rules.json", root / "rules")
    return root


def test_pending_review_count_matches_queue_endpoints(tmp_path, monkeypatch):
    for key in LLM_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    app = create_app(_review_project(tmp_path))
    app.config["PIPELINE_POOL"] = _DummyPool()
    client = app.test_client()
    res = client.post("/api/analyze", data={
        "file": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 32), "t.png"),
        "scenario": "chemistry_lab",
    }, content_type="multipart/form-data")
    assert res.status_code == 200, res.get_data(as_text=True)
    data = res.get_json()
    assert data["ok"] is True
    # old per-finding flag stays intact; new shared queue count is 2 (both uncertain findings).
    assert data["summary"]["needs_human_review"] == 1
    assert data["summary"]["pending_review"] == 2
    assert data["pending_review"] == 2

    events = client.get("/api/events").get_json()
    queue = client.get("/api/events/review-queue").get_json()
    assert events["queue_count"] == 2
    assert queue["count"] == 2
    assert data["summary"]["pending_review"] == events["queue_count"] == queue["count"]

    latest = client.get("/api/latest").get_json()
    assert latest["summary"]["pending_review"] == 2


def test_ui_uses_unified_review_count_and_shows_weight_notice():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert 'id="localWeightsNotice"' in html
    assert "本地权重缺失，已跳过本地 YOLO（仅 VLM）" in html
    assert "pending_review" in html
    assert "cache_missing" in html
    assert "缓存缺失·需先跑预测" in html
    assert "运行时不可用" in html
    # the old result-card source (summary.needs_human_review) must no longer decide the count
    fn = html.split("function reportReviewCount(data) {", 1)[1].split("\n}", 1)[0]
    assert "s.pending_review" in fn
    # the old unconditional needs_human_review return is gone; it survives only
    # as the offline-demo fallback inside the strategy_version === 'offline' branch
    assert "Number.isFinite(Number(s.needs_human_review)) ? Number(s.needs_human_review) : derived" not in fn
    assert "s.needs_human_review" in fn.split("'offline'", 1)[1]


# --------------------------------------------------------------------------- K5 / K7: launcher, deps, license
def test_start_gui_bat_port_is_configurable_and_license_dependency_documented():
    bat = (ROOT / "start_gui.bat").read_text(encoding="utf-8")
    assert "SAFETY_GUI_PORT" in bat and "%~1" in bat and "8000" in bat
    assert "~dp0" in bat

    req = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert re.search(r"(?m)^ultralytics>=8\.0\.0\s*$", req)
    assert "可选" in req and ".pt" in req

    lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "未授予开源许可" in lic and "仅内部使用" in lic
    assert "MIT" in lic and "不得" in lic  # explicitly denies an open-source grant


@pytest.mark.skipif(os.name != "nt", reason="start_gui.bat is Windows-only")
def test_start_gui_bat_actually_forwards_port_argument(tmp_path):
    """Run the real .bat with a stub `python` and check the forwarded port."""
    work = tmp_path / "bat"
    work.mkdir()
    shutil.copy(ROOT / "start_gui.bat", work / "start_gui.bat")
    (work / "python.bat").write_text(
        "@echo off\r\necho %* > \"%~dp0args.txt\"\r\nexit /b 0\r\n", encoding="ascii")

    def run(args, port_env=None):
        env = dict(os.environ)
        env["PATH"] = str(work) + os.pathsep + env.get("PATH", "")
        env.pop("SAFETY_GUI_PORT", None)
        env.pop("SAFETY_GUI_HOST", None)
        if port_env is not None:
            env["SAFETY_GUI_PORT"] = port_env
        target = (work / "args.txt")
        if target.exists():
            target.unlink()
        proc = subprocess.run(
            ["cmd", "/c", "start_gui.bat", *args], cwd=str(work), env=env,
            stdin=subprocess.DEVNULL, capture_output=True, timeout=30,
        )
        assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
        return target.read_text(encoding="ascii", errors="replace")

    assert "--port 8234" in run(["8234"], port_env="8123")  # argument wins
    assert "--port 8123" in run([], port_env="8123")        # env fallback
    assert "--port 8000" in run([])                         # default
