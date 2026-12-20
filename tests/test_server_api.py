"""Web 接口的回归测试：报告恢复、推演入口、晋升必须留确认人。

这些接口以前没有任何测试：`/api/promote` 不带确认人也能晋升（与"人工确认"的说法
矛盾），`/api/report` 的 md 分支和 `/api/latest` 都没人验证过。
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"
SRC = ROOT / "src"
for path in (str(APP_DIR), str(SRC)):
    if path not in sys.path:
        sys.path.insert(0, path)

flask = pytest.importorskip("flask")

from server import create_app  # noqa: E402


def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True)
    (root / "ui" / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    (root / "data").mkdir()
    (root / "data" / "web_labels_test.csv").write_text(
        "sample_id,file_path,split,risk_type,severity,evidence,location,notes\n"
        "s1,data/synth/synth_ppe_missing_02.jpg,test,normal,normal,,,,\n",
        encoding="utf-8",
    )
    (root / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    (root / "versions").mkdir()
    (root / "memory").mkdir()
    (root / "versions" / "rules_v0.1.json").write_text(
        json.dumps({"version": "v0.1", "rules": []}), encoding="utf-8"
    )
    # 规则库是晋升时真正被写入的东西，缺了它会 404（真实仓库里它是 rules/lab_safety_rules.json）
    (root / "rules").mkdir()
    shutil.copy(ROOT / "rules" / "lab_safety_rules.json", root / "rules")
    return root


def _write_report(root: Path, sample_id: str, findings):
    session = root / "reports" / "sessions" / sample_id
    session.mkdir(parents=True)
    payload = {
        "sample_id": sample_id,
        "scenario": "chemistry_lab",
        "mode": "mock",
        "analysis_mode": "multi_agent",
        "strategy_version": "v0.1",
        "frame_count": 1,
        "duration_ms": 12,
        "model_calls": 3,
        "tool_calls": 0,
        "findings": findings,
        "traces": [],
        "conflicts": [],
        "analysis_errors": [],
    }
    (session / f"{sample_id}_report.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )
    return session


def test_latest_returns_newest_report(tmp_path):
    root = _make_project(tmp_path)
    _write_report(root, "s_old", [])
    _write_report(root, "s_new", [{"risk_type": "ppe_missing", "evidence": "未戴护目镜"}])

    client = create_app(root).test_client()
    res = client.get("/api/latest")
    assert res.status_code == 200
    assert res.get_json()["sample_id"] == "s_new"


def test_latest_404_when_no_report(tmp_path):
    client = create_app(_make_project(tmp_path)).test_client()
    assert client.get("/api/latest").status_code == 404


def test_promote_requires_reviewer(tmp_path):
    root = _make_project(tmp_path)
    # 造一个可晋升的版本文件：promote 需要一个存在的 strategy_vX.json
    strategy = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    strategy["version"] = "v0.2"
    # r790: 晋升现在必须过开发集统计闸门；给这个测试版本一个 accepted=True 的闸门。
    strategy["change_log"] = [{
        "from": "v0.1", "to": "v0.2", "status": "pending_human_confirmation",
        "changes": ["test"], "dev_metrics": {"accepted": True},
    }]
    (root / "versions" / "strategy_v0.2.json").write_text(
        json.dumps(strategy, ensure_ascii=False), encoding="utf-8"
    )

    client = create_app(root).test_client()
    no_reviewer = client.post("/api/promote", json={"version": "v0.2"})
    assert no_reviewer.status_code == 400
    assert "确认人" in no_reviewer.get_json()["error"]

    ok = client.post("/api/promote", json={"version": "v0.2", "reviewer": "测试组员"})
    assert ok.status_code == 200
    assert ok.get_json()["version"] == "v0.2"


def test_report_md_404_when_only_json_exists(tmp_path):
    root = _make_project(tmp_path)
    _write_report(root, "s1", [])
    client = create_app(root).test_client()

    assert client.get("/api/report/s1").status_code == 200
    assert client.get("/api/report/s1?format=md").status_code == 404


def _write_png(path: Path):
    from PIL import Image

    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (2, 2), "white").save(path)


def _write_media_report(root: Path, input_path):
    session = _write_report(root, "s1", [])
    report_path = session / "s1_report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["input_path"] = str(input_path)
    report_path.write_text(json.dumps(report), encoding="utf-8")
    return session


def _request_report_source(client, endpoint: str, frame: str = ""):
    if endpoint == "media":
        query = f"?frame={frame}" if frame else ""
        return client.get(f"/api/report/s1/media{query}")
    payload = {
        "sample_id": "s1",
        "bbox": [0, 0, 1, 1],
        "original_label": "normal",
        "corrected_label": "ppe_missing",
    }
    if frame:
        payload["frame"] = frame
    return client.post("/api/yolo/corrections", json=payload)


@pytest.mark.parametrize("endpoint", ["media", "correction"])
def test_report_image_source_allows_uploads(tmp_path, endpoint):
    root = _make_project(tmp_path)
    source = root / "reports" / "uploads" / "20261218" / "ok.png"
    _write_png(source)
    _write_media_report(root, source)
    client = create_app(root).test_client()

    res = _request_report_source(client, endpoint)

    assert res.status_code == 200
    if endpoint == "media":
        assert res.data == source.read_bytes()


@pytest.mark.parametrize("endpoint", ["media", "correction"])
@pytest.mark.parametrize("path_kind", ["absolute", "parent_escape", "outside_relative"])
def test_report_image_source_rejects_outside_uploads(tmp_path, endpoint, path_kind):
    root = _make_project(tmp_path)
    outside = root / "data" / "outside.png"
    _write_png(outside)
    input_path = {
        "absolute": str(outside),
        "parent_escape": "reports/uploads/../../data/outside.png",
        "outside_relative": "data/outside.png",
    }[path_kind]
    _write_media_report(root, input_path)
    client = create_app(root).test_client()

    res = _request_report_source(client, endpoint)

    assert res.status_code == (404 if endpoint == "media" else 400)
    assert str(outside) not in res.get_data(as_text=True)


@pytest.mark.parametrize("endpoint", ["media", "correction"])
def test_report_frame_does_not_use_input_path_boundary(tmp_path, endpoint):
    root = _make_project(tmp_path)
    outside = root / "data" / "outside.png"
    _write_png(outside)
    session = _write_media_report(root, outside)
    frame = session / "frames" / "frame_001.png"
    _write_png(frame)
    client = create_app(root).test_client()

    res = _request_report_source(client, endpoint, frame.name)

    assert res.status_code == 200
    if endpoint == "media":
        assert res.data == frame.read_bytes()


@pytest.mark.parametrize("endpoint", ["media", "correction"])
@pytest.mark.parametrize("frame", [
    "../outside.png", r"..\outside.png", r"C:\outside.png", r"\\server\share\outside.png",
])
def test_report_frame_rejects_unsafe_names(tmp_path, endpoint, frame):
    root = _make_project(tmp_path)
    _write_media_report(root, root / "data" / "video.mp4")
    client = create_app(root).test_client()

    res = _request_report_source(client, endpoint, frame)

    assert res.status_code == 400


@pytest.mark.parametrize("endpoint", ["media", "correction"])
def test_report_frame_rejects_frames_root_junction(tmp_path, endpoint):
    if sys.platform != "win32":
        pytest.skip("Windows junction 专项")
    root = _make_project(tmp_path)
    outside = tmp_path / "outside" / "outside.png"
    _write_png(outside)
    session = _write_media_report(root, root / "data" / "video.mp4")
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(session / "frames"), str(outside.parent)],
        check=True, capture_output=True,
    )
    client = create_app(root).test_client()

    res = _request_report_source(client, endpoint, outside.name)

    assert res.status_code == (404 if endpoint == "media" else 400)
    assert client.get("/api/report/s1/frames").get_json()["frames"] == []


@pytest.mark.parametrize("endpoint", ["media", "correction"])
def test_report_frame_rejects_file_symlink_outside(tmp_path, endpoint):
    root = _make_project(tmp_path)
    outside = root / "data" / "outside.png"
    _write_png(outside)
    session = _write_media_report(root, root / "data" / "video.mp4")
    link = session / "frames" / "outside.png"
    link.parent.mkdir()
    try:
        link.symlink_to(outside)
    except (NotImplementedError, OSError) as err:
        pytest.skip(f"当前环境不能创建文件符号链接：{err}")
    client = create_app(root).test_client()

    res = _request_report_source(client, endpoint, link.name)

    assert res.status_code == (404 if endpoint == "media" else 400)


def test_twin_endpoint_builds_animation(tmp_path):
    root = _make_project(tmp_path)
    _write_report(root, "s2", [{
        "risk_type": "spill_or_obstruction",
        "location": "地面/通道",
        "confidence": 0.8,
        "evidence": "地面有液体残留，通道被纸箱占用",
        "status": "confirmed",
    }])
    client = create_app(root).test_client()

    res = client.post("/api/twin", json={"sample_id": "s2"})
    assert res.status_code == 200
    data = res.get_json()
    assert data["ok"] is True
    assert data["schematic"] is True
    assert "非物理仿真" in data["meta"]
    assert (root / "reports" / "twin" / "s2" / "twin.gif").exists()

    missing = client.post("/api/twin", json={"sample_id": "nope"})
    assert missing.status_code == 404

def test_compare_counts_uploaded_prediction(tmp_path):
    """上传 → 落盘 → 评测：预测必须能和标注对上，否则界面显示 100% 漏报。"""
    root = _make_project(tmp_path)
    sample = ROOT / "data" / "synth" / "synth_ppe_missing_02.jpg"
    if not sample.exists():
        pytest.skip("缺少样本")
    (root / "data" / "web_labels_test.csv").write_text(
        "sample_id,file_path,split,risk_type,severity,evidence,location,notes\n"
        "synth_ppe_missing_02,data/synth/synth_ppe_missing_02.jpg,test,ppe_missing,high,,,\n",
        encoding="utf-8",
    )

    client = create_app(root).test_client()
    with sample.open("rb") as handle:
        upload = client.post(
            "/api/analyze",
            # r773: PPE missing counts only when user marks high-risk experiment; this test checks a high-risk PPE sample TP.
            data={"file": (handle, sample.name), "mock": "true", "scenario": "chemistry_lab", "high_risk_experiment": "true"},
            content_type="multipart/form-data",
        )
    assert upload.status_code == 200
    payload = upload.get_json()
    assert payload["sample_id"] == "synth_ppe_missing_02", "报告 id 不应带时间戳前缀"

    compare = client.get("/api/compare").get_json()
    assert compare["ok"] is True
    assert compare["metrics"]["sample_count"] >= 1
    # 预测对上了真值：这条样本应记为 TP，而不是"没有预测"
    assert compare["metrics"]["totals"]["tp"] >= 1
    assert compare["metrics"]["miss_rate"] == 0.0

def test_inventory_api_roundtrip(tmp_path):
    """界面登记试剂：新增 → 出现在列表与相容性提醒里 → 删除。"""
    client = create_app(_make_project(tmp_path)).test_client()
    resp = client.post("/api/inventory", json={
        "name": "丙酮", "hazard_class": "flammable", "storage": "试剂柜A-1",
        "aliases": "acetone", "by": "张三",
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] == 1
    assert data["items"][0]["name"] == "丙酮"
    assert data["items"][0]["annotated_by"] == "张三"

    resp = client.post("/api/inventory", json={
        "name": "高锰酸钾", "hazard_class": "oxidizer", "storage": "试剂柜B-2",
    })
    data = resp.get_json()
    assert data["count"] == 2
    pairs = [set(w["items"]) for w in data["warnings"]]
    assert {"丙酮", "高锰酸钾"} in pairs, "新增后应立刻给出相容性提醒"

    resp = client.delete("/api/inventory/丙酮")
    assert resp.status_code == 200
    assert resp.get_json()["count"] == 1


def test_inventory_api_rejects_bad_input(tmp_path):
    client = create_app(_make_project(tmp_path)).test_client()
    assert client.post("/api/inventory", json={"name": ""}).status_code == 400
    resp = client.post("/api/inventory", json={"name": "某试剂", "hazard_class": "radioactive"})
    assert resp.status_code == 400
    assert client.delete("/api/inventory/不存在").status_code == 404
