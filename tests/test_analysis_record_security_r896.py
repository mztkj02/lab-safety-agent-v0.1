"""R896-S4-01 回归：分析记录路由不得把 record_id 当作任意本机 JSON 路径。

覆盖 Flask test_client 的详情/PDF 入口与 ``load_analysis_record`` 数据层：
项目外、项目内（配置/会话目录）marker JSON 经绝对路径、相对路径、
``..`` 路径、反斜杠、盘符路径均被拒且响应不含 marker/api_key；合法记录不变。
所有密钥都是测试临时生成的假值，不读取也不打印真实配置里的 key。
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "app"), str(ROOT / "src")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

pytest.importorskip("flask")
from server import create_app  # noqa: E402
import report_pdf_r875 as rp  # noqa: E402


OUTSIDE_MARKER = "R896_FAKE_SECRET_OUTSIDE_MARKER"
INSIDE_MARKER = "R896_FAKE_SECRET_INSIDE_MARKER"
SESSION_MARKER = "R896_FAKE_SECRET_SESSION_MARKER"
API_KEY_MARKER = "R896_FAKE_SECRET_LLM_PROFILES_API_KEY"

VALID_ID = "20261221_120000_000000_demo_r896"
VALID_SAMPLE = "demo_r896"


def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions",
                "reports/uploads", "data", "tmp"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui" / "index.html").write_text("<!doctype html><html><body>r896</body></html>",
                                             encoding="utf-8")
    for rel in ("configs/strategy_current.json", "rules/lab_safety_rules.json",
                "configs/ux_preferences.json", "configs/model_prices_r885.json",
                "configs/ux_copy_r875.json"):
        src = ROOT / rel
        if src.is_file():
            shutil.copy2(src, root / rel)
    (root / "configs" / "llm_config.json").write_text(json.dumps({
        "provider": "openai", "base_url": "https://example.invalid/v1",
        "model": "demo-vl", "api_key": "",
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
    root = _make_project(tmp_path)
    # 相对路径用例按服务实际工作目录（项目根）解析。
    monkeypatch.chdir(root)
    return root


@pytest.fixture()
def client(project):
    application = create_app(project)
    application.config["TESTING"] = True
    return application.test_client()


def _write_report(root: Path) -> Path:
    folder = root / "reports" / "sessions" / VALID_ID
    folder.mkdir(parents=True, exist_ok=True)
    payload = {
        "ok": True, "sample_id": VALID_SAMPLE, "report_id": VALID_ID,
        "generated_at": "2026-12-21 12:00:00", "scenario": "chemistry_lab", "mode": "mock",
        "findings": [{
            "risk_type": "flammable_near_heat", "severity": "high", "status": "confirmed",
            "evidence": "测试记录", "location": "台面", "recommendation": "移走", "confidence": 0.9,
        }],
        "summary": {"total": 1, "effective": 1, "high_risk": 1, "needs_human_review": 0,
                    "pending_review": 0, "by_status": {"confirmed": 1},
                    "by_severity": {"high": 1}},
    }
    path = folder / f"{VALID_SAMPLE}_report.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _write_marker(path: Path, token: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "sample_id": "marker", "marker": token, "api_key": token,
        "summary": {"total": 0}, "findings": [],
    }), encoding="utf-8")
    return path


def _marker_files(tmp_path: Path, project: Path):
    """返回 (文件路径, 唯一 marker)；覆盖项目外、项目内配置区、允许 sessions root 内。"""
    return [
        ("outside", _write_marker(tmp_path / "outside_r896_marker.json", OUTSIDE_MARKER),
         OUTSIDE_MARKER),
        ("inside_configs", _write_marker(project / "configs" / "inside_r896_marker.json",
                                         INSIDE_MARKER), INSIDE_MARKER),
        ("inside_sessions", _write_marker(project / "reports" / "sessions"
                                          / "inside_r896_marker.json", SESSION_MARKER),
         SESSION_MARKER),
    ]


def _path_variants(project: Path, marker: Path):
    """同一 marker 的绝对/相对/..%2F/反斜杠/盘符路径形态。调用方会整体 URL 编码。"""
    resolved = marker.resolve()
    abs_bs = str(resolved)
    abs_posix = abs_bs.replace("\\", "/")
    rel = os.path.relpath(resolved, project)
    rel_posix = rel.replace("\\", "/")
    from_sessions = os.path.relpath(resolved, project / "reports" / "sessions").replace("\\", "/")
    return [
        ("abs_backslash", abs_bs),
        ("drive_abs_posix", abs_posix),
        ("rel_backslash", rel),
        ("rel_posix", rel_posix),
        ("dotdot_encoded", from_sessions),
    ]


def _url_id(value: str) -> str:
    return quote(value, safe="")


def _assert_blocked(resp, secret: str, project: Path, label: str) -> None:
    assert resp.status_code in (400, 404), (
        f"{label}: 应被拒，实际 {resp.status_code}: {resp.get_data(as_text=True)[:200]}"
    )
    raw = resp.get_data(as_text=True)
    assert secret not in raw, f"{label}: 响应泄露 marker"
    assert "api_key" not in raw, f"{label}: 响应含 api_key 字段"
    assert str(project) not in raw, f"{label}: 错误响应泄露项目绝对路径"
    assert "Traceback" not in raw, f"{label}: 错误响应泄露异常细节"


def test_analysis_record_detail_rejects_all_path_shapes(project, client, tmp_path):
    for marker_label, marker, token in _marker_files(tmp_path, project):
        for shape, raw_id in _path_variants(project, marker):
            label = f"detail/{marker_label}/{shape}"
            resp = client.get("/api/analysis_records/" + _url_id(raw_id))
            _assert_blocked(resp, token, project, label)

    # 纯 .json 文件名（无分隔符）同样不能进入路径分支。
    resp = client.get("/api/analysis_records/llm_profiles.json")
    _assert_blocked(resp, API_KEY_MARKER, project, "detail/bare_json")


def test_report_pdf_rejects_all_path_shapes(project, client, tmp_path):
    for marker_label, marker, token in _marker_files(tmp_path, project):
        for shape, raw_id in _path_variants(project, marker):
            label = f"pdf/{marker_label}/{shape}"
            resp = client.get("/api/report/" + _url_id(raw_id) + "/pdf")
            _assert_blocked(resp, token, project, label)


def test_report_pdf_record_key_and_query_id_use_same_validation(project, client, tmp_path,
                                                                 monkeypatch):
    _write_report(project)
    _write_marker(tmp_path / "outside_r896_marker.json", OUTSIDE_MARKER)

    rendered = []

    def fake_render(record_id, out_pdf, **kwargs):
        rendered.append(record_id)
        Path(out_pdf).write_bytes(b"%PDF-1.4\n% r896 fake pdf\n")
        return {"ok": True, "path": str(out_pdf), "pages": 1, "bytes": 30}

    monkeypatch.setattr(rp, "render_record_pdf", fake_render)
    bad = "../outside_r896_marker.json"
    # 查询串里的 record_id 也只能是合法纯 ID，不能覆盖成路径。
    for url, params in (
        ("/api/report/" + _url_id(bad) + "/pdf", None),
        ("/api/report/" + VALID_ID + "/pdf", {"record_id": bad}),
        ("/api/report/..%2Fetc/pdf", {"record_id": VALID_ID}),
    ):
        resp = client.get(url, query_string=params)
        _assert_blocked(resp, OUTSIDE_MARKER, project, f"pdf query bypass {url} {params}")
    assert rendered == [], "非法 record_key/record_id 在参数校验前就进入了渲染"


def test_llm_profiles_path_never_returns_api_key(project, client, tmp_path, monkeypatch):
    _write_report(project)
    profiles = project / "configs" / "llm_profiles.json"
    profiles.write_text(json.dumps({
        "schema": "llm_profiles_v1",
        "profiles": [{"id": "fake", "name": "fake", "api_key": API_KEY_MARKER}],
    }), encoding="utf-8")

    rendered = []

    def fake_render(record_id, out_pdf, **kwargs):
        rendered.append(record_id)
        Path(out_pdf).write_bytes(b"%PDF-1.4\n% r896 fake pdf\n")
        return {"ok": True, "path": str(out_pdf), "pages": 1, "bytes": 30}

    monkeypatch.setattr(rp, "render_record_pdf", fake_render)
    resolved = profiles.resolve()
    candidates = [
        str(resolved), str(resolved).replace("\\", "/"),
        "configs/llm_profiles.json", "configs\\llm_profiles.json", "llm_profiles.json",
        "../proj/configs/llm_profiles.json",
    ]
    for candidate in candidates:
        blocked = [
            client.get("/api/analysis_records/" + _url_id(candidate)),
            client.get("/api/report/" + _url_id(candidate) + "/pdf"),
            client.get("/api/report/" + VALID_ID + "/pdf",
                       query_string={"record_id": candidate}),
        ]
        for resp in blocked:
            _assert_blocked(resp, API_KEY_MARKER, project, f"profiles/{candidate}")
    assert rendered == []
    assert API_KEY_MARKER not in (client.get("/api/analysis_records").get_data(as_text=True))


def test_valid_analysis_record_id_and_sample_still_work(project, client, monkeypatch):
    _write_report(project)
    listing = client.get("/api/analysis_records")
    assert listing.status_code == 200
    assert any(row.get("id") == VALID_ID for row in listing.get_json()["records"])

    for key in (VALID_ID, VALID_SAMPLE):
        resp = client.get("/api/analysis_records/" + _url_id(key))
        assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
        data = resp.get_json()
        assert data["ok"] is True and data["record"]["id"] == VALID_ID
        assert data["report"]["sample_id"] == VALID_SAMPLE
        assert "report_path" not in data["record"]

    def fake_render(record_id, out_pdf, **kwargs):
        Path(out_pdf).write_bytes(b"%PDF-1.4\n% r896 fake pdf\n")
        return {"ok": True, "path": str(out_pdf), "pages": 1, "bytes": 30}

    monkeypatch.setattr(rp, "render_record_pdf", fake_render)
    pdf = client.get("/api/report/" + _url_id(VALID_ID) + "/pdf")
    assert pdf.status_code == 200, pdf.get_data(as_text=True)[:300]
    assert pdf.data.startswith(b"%PDF")
    pdf_by_query = client.get("/api/report/" + VALID_ID + "/pdf?record_id=" + _url_id(VALID_SAMPLE))
    assert pdf_by_query.status_code == 200


def test_load_analysis_record_denies_paths_by_default_and_limits_opt_in(project, tmp_path):
    _write_report(project)
    outside = _write_marker(tmp_path / "outside_r896_marker.json", OUTSIDE_MARKER).resolve()
    inside = _write_marker(project / "configs" / "inside_r896_marker.json", INSIDE_MARKER).resolve()
    session = _write_marker(project / "reports" / "sessions" / "inside_r896_marker.json",
                             SESSION_MARKER).resolve()

    for marker in (outside, inside, session):
        for wanted in (str(marker), marker.name):
            with pytest.raises(KeyError):
                rp.load_analysis_record(wanted, project)
    with pytest.raises(KeyError):
        rp.load_analysis_record("../outside_r896_marker.json", project)

    # 显式 allow_path=True 只对允许 root 内的路径生效；项目外/配置区仍被拒。
    for marker in (outside, inside):
        with pytest.raises(KeyError):
            rp.load_analysis_record(str(marker), project, allow_path=True)
    loaded_marker = rp.load_analysis_record(str(session), project, allow_path=True)
    assert loaded_marker["report"]["marker"] == SESSION_MARKER

    # 合法索引 ID / sample_id 不受影响。
    by_id = rp.load_analysis_record(VALID_ID, project)
    by_sample = rp.load_analysis_record(VALID_SAMPLE, project)
    assert by_id["report"]["sample_id"] == VALID_SAMPLE
    assert by_sample["record"]["id"] == VALID_ID


def test_load_analysis_record_rejects_index_path_outside_session_roots(project, tmp_path,
                                                                       monkeypatch):
    outside = _write_marker(tmp_path / "outside_r896_marker.json", OUTSIDE_MARKER).resolve()
    poisoned = [{
        "id": "poisoned_r896", "sample_id": "poisoned_r896", "title": "poisoned_r896",
        "report_path": str(outside),
    }]
    monkeypatch.setattr(rp, "list_analysis_records", lambda *args, **kwargs: poisoned)
    with pytest.raises(KeyError):
        rp.load_analysis_record("poisoned_r896", project)
    with pytest.raises(KeyError):
        rp.load_analysis_record("poisoned_r896", project, allow_path=True)
