"""r896 audit-server-4 P2 回归（server 侧）。

覆盖：S1-01/02/03/04/05、S2-02/04/07/08/09/10/12/13、S3-04/06/07/08/09、S4-09 与
W3-MISC-18 / W3-BR-12 handoff。所有项目根在 tmp_path，不写仓库真实数据。
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server as server_mod  # noqa: E402
from server import create_app  # noqa: E402
from events import EventStore  # noqa: E402
from test_ui_wave2_r892 import _make_project  # noqa: E402


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_MODEL_DISPATCH", "SAFETY_MODEL_DISPATCH_ATTEMPTS",
                "SAFETY_MODEL_DISPATCH_POLICY"):
        monkeypatch.delenv(key, raising=False)
    yield


def _copy_fusion(root: Path) -> None:
    shutil.copy(ROOT / "configs" / "fusion_sources.json", root / "configs" / "fusion_sources.json")


def _write_registry(root: Path, models: list) -> None:
    (root / "configs" / "model_registry.json").write_text(
        json.dumps({"models": models}, ensure_ascii=False), encoding="utf-8"
    )


def _vis_entry(name: str, **extra) -> dict:
    e = {"id": name, "name": name, "model": name, "display_name": name,
         "kind": "local_weights", "capabilities": ["vision"], "user_added": True,
         "fusion_source": True, "enabled": True, "weights_paths": [], "tested": False}
    e.update(extra)
    return e


# --------------------------------------------------------------------------- S1-01
@pytest.mark.parametrize("bad", [
    "http://localhost./v1", "http://2130706433/v1", "http://0x7f000001/v1",
    "http://127.1/v1", "http://[::ffff:127.0.0.1]/v1",
])
def test_s1_01_private_ip_literal_variants_rejected(bad):
    with pytest.raises(ValueError):
        server_mod.validate_llm_base_url(bad)


def test_s1_01_domain_resolving_to_loopback_rejected(monkeypatch):
    def fake_getaddrinfo(host, port, *a, **k):
        if host == "dns-local.example":
            return [(2, 1, 6, "", ("127.0.0.1", 0))]
        raise OSError("no dns in test")
    monkeypatch.setattr(server_mod.socket, "getaddrinfo", fake_getaddrinfo)
    with pytest.raises(ValueError):
        server_mod.validate_llm_base_url("https://dns-local.example/v1")


# --------------------------------------------------------------------------- S1-02
def test_s1_02_pending_count_uses_event_identity_and_ignores_finding_reviewer(tmp_path):
    project = _make_project(tmp_path)
    finding = {"risk_type": "flammable_near_heat", "severity": "high",
               "status": "uncertain", "reviewer": "alice"}
    findings = [dict(finding), dict(finding),
                {"risk_type": "other", "severity": "high", "status": "confirmed"},
                {"risk_type": "gone", "severity": "high", "status": "rejected"}]
    store = EventStore(project / "reports" / "events.sqlite3")
    store.import_report({"sample_id": "s1", "findings": findings}, report_id="r-s1")
    n = server_mod._pending_review_count(findings)
    assert n == 2
    assert len(store.list_events(review_queue=True)) == n


# --------------------------------------------------------------------------- S1-03
def test_s1_03_sanitize_note_chinese_adjacent_drive_and_unc():
    text = "见D:\\x\\a.txt，缓存在D:/x/a.json里；权重\\\\server\\share\\w.pt，权重 weights/a.pt https://x/y"
    out = server_mod._sanitize_note(text)
    for blocked in ("D:\\x\\a.txt", "D:/x/a.json", "\\\\server\\share\\w.pt"):
        assert blocked not in out
    assert "weights/a.pt" in out and "https://x/y" in out


# --------------------------------------------------------------------------- S1-04 / S1-05 / S1-06 / S2-02
def test_s1_04_unreadable_config_user_rows_not_editable(tmp_path):
    project = _make_project(tmp_path)
    _write_registry(project, [_vis_entry("vision-a")])
    (project / "configs" / "fusion_sources.json").write_text("{bad json", encoding="utf-8")
    client = create_app(project).test_client()
    data = client.get("/api/fusion_sources").get_json()
    assert data["weights_editable"] is False
    assert data["user_models"] and all(r["can_toggle"] is False for r in data["user_models"])


def test_s1_05_registry_filter_matches_runtime_eligibility(tmp_path):
    import bbox_fusion
    project = _make_project(tmp_path)
    _copy_fusion(project)
    _write_registry(project, [
        _vis_entry("vision-ok"),
        _vis_entry("text-only", capabilities=["text"]),
        _vis_entry("no-fusion", fusion_source=False),
    ])
    client = create_app(project).test_client()
    data = client.get("/api/fusion_sources").get_json()
    names = [x["name"] for x in data["user_models"]]
    assert "vision-ok" in names
    assert "text-only" not in names and "no-fusion" not in names
    # S1-06：保留原始 kind，不再硬改成 "user"。
    ok = next(x for x in data["user_models"] if x["name"] == "vision-ok")
    assert ok["kind"] == "local_weights"
    # S2-03：counts.enabled 与 bbox_fusion.active_sources 同口径（ineligible 已过滤）。
    active = bbox_fusion.active_sources(project / "configs" / "fusion_sources.json",
                                        project / "configs" / "model_registry.json")
    assert data["counts"]["enabled"] == len(active)


def test_s2_02_excluded_registry_row_not_editable_or_writable(tmp_path):
    project = _make_project(tmp_path)
    _copy_fusion(project)
    _write_registry(project, [_vis_entry("excluded-v", excluded=True)])
    reg_path = project / "configs" / "model_registry.json"
    before = reg_path.read_bytes()
    client = create_app(project).test_client()
    view = next(x for x in client.get("/api/fusion_sources").get_json()["user_models"]
                if x["name"] == "excluded-v")
    assert view["status"] == "excluded" and view["can_toggle"] is False
    assert client.post("/api/fusion_sources/toggle", json={"name": "excluded-v", "enabled": True}).status_code == 400
    assert client.post("/api/fusion_sources/weight", json={"name": "excluded-v", "weight": 0.5}).status_code == 400
    assert reg_path.read_bytes() == before


# --------------------------------------------------------------------------- S2-04
def test_s2_04_settings_model_exact_match_not_substring(tmp_path):
    project = _make_project(tmp_path)
    _copy_fusion(project)
    cfg_path = project / "configs" / "fusion_sources.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cfg.setdefault("user_models", []).append({
        "name": "user_model:zhipu:glm-4v-flash-9b", "model": "glm-4v-flash-9b",
        "provider": "zhipu", "origin": "settings", "kind": "api", "family": "user",
        "weight": 0.3, "enabled": True,
    })
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    client = create_app(project).test_client()
    r = client.post("/api/settings", json={"provider": "zhipu", "base_url": "https://example.invalid/v1",
                                            "model": "glm-4v-flash", "api_key": "sk-test-p2",
                                            "override_env": False, "image_format": "data_uri"})
    assert r.status_code == 200, r.get_data(as_text=True)
    saved = json.loads(cfg_path.read_text(encoding="utf-8"))["user_models"]
    assert any(x.get("name") == "user_model:zhipu:glm-4v-flash" and x.get("model") == "glm-4v-flash" for x in saved)
    old = next(x for x in saved if x.get("model") == "glm-4v-flash-9b")
    assert old.get("weight") == 0.3


# --------------------------------------------------------------------------- S2-07
def test_s2_07_env_only_settings_model_not_synthesized_as_enabled(tmp_path, monkeypatch):
    project = _make_project(tmp_path)
    _copy_fusion(project)
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-key-p2")
    monkeypatch.setenv("SAFETY_LLM_MODEL", "env-only-model")
    data = create_app(project).test_client().get("/api/fusion_sources").get_json()
    assert not any(x.get("model") == "env-only-model" for x in data["user_models"])
    assert not any(x.get("model") == "env-only-model" for x in data["sources"])


# --------------------------------------------------------------------------- S2-08
def test_s2_08_kimi_disclaimer_follows_config(tmp_path):
    project = _make_project(tmp_path)
    _copy_fusion(project)
    cfg_path = project / "configs" / "fusion_sources.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    for src in cfg.get("sources", []):
        if src.get("name") == "kimi_vlm":
            src["enabled"] = False
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    data = create_app(project).test_client().get("/api/fusion_sources").get_json()
    assert data["kimi_in_default_fusion"] is False
    assert "未启用 kimi_vlm" in data["disclaimer"]


# --------------------------------------------------------------------------- S2-09
def test_s2_09_second_write_backup_is_pre_change_not_intermediate(tmp_path):
    project = _make_project(tmp_path)
    client = create_app(project).test_client()
    body = {"provider": "custom", "base_url": "https://example.invalid/v1",
            "api_key": "sk-test-p2", "image_format": "data_uri", "override_env": False}
    r = client.post("/api/settings", json={**body, "model": "model-a"})
    assert r.status_code == 200, r.get_data(as_text=True)
    cfg_path = project / "configs" / "fusion_sources.json"
    pre = cfg_path.read_bytes()
    r = client.post("/api/settings", json={**body, "model": "model-b"})
    assert r.status_code == 200, r.get_data(as_text=True)
    bak = project / "configs" / "fusion_sources.json.bak"
    assert bak.read_bytes() == pre


# --------------------------------------------------------------------------- S2-10
def test_s2_10_weight_precedence_and_write_both_fields(tmp_path):
    project = _make_project(tmp_path)
    _copy_fusion(project)
    _write_registry(project, [_vis_entry("dual-w", weight=0.7, weight_for_fusion=0.3)])
    client = create_app(project).test_client()
    view = next(x for x in client.get("/api/fusion_sources").get_json()["user_models"] if x["name"] == "dual-w")
    assert view["weight"] == pytest.approx(0.7)
    r = client.post("/api/fusion_sources/weight", json={"name": "dual-w", "weight": 0.5})
    assert r.status_code == 200, r.get_data(as_text=True)
    e = next(x for x in json.loads((project / "configs" / "model_registry.json").read_text(encoding="utf-8"))["models"]
             if x["id"] == "dual-w")
    assert e["weight"] == pytest.approx(0.5) and e["weight_for_fusion"] == pytest.approx(0.5)


# --------------------------------------------------------------------------- S2-12 / S2-13
def test_s2_12_twin_non_dict_json_400(tmp_path):
    project = _make_project(tmp_path)
    r = create_app(project).test_client().post("/api/twin", json=[])
    assert r.status_code == 400


def test_s2_13_origin_null_403_and_plain_copy_rejected(tmp_path):
    project = _make_project(tmp_path)
    client = create_app(project).test_client()
    assert client.get("/api/status", headers={"Origin": "null"}).status_code == 403
    r = client.post("/api/prompt_templates/risk_v31_default/copy", data="x", content_type="text/plain")
    assert r.status_code == 400


# --------------------------------------------------------------------------- S3-04
def test_s3_04_dispatch_preview_honours_dispatch_off(tmp_path, monkeypatch):
    project = _make_project(tmp_path)
    monkeypatch.setenv("SAFETY_MODEL_DISPATCH", "0")
    r = create_app(project).test_client().get("/api/gateway_status")
    assert r.status_code == 200
    d = r.get_json()["route_preview"]["dispatch"]
    assert d["enabled"] is False and d["candidates"] == [] and d["order"] == []
    assert "SAFETY_MODEL_DISPATCH=0" in d["reason"]


# --------------------------------------------------------------------------- S3-06
def test_s3_06_inventory_rejects_non_string_aliases_and_accepts_clean(tmp_path):
    project = _make_project(tmp_path)
    client = create_app(project).test_client()
    assert client.post("/api/inventory", json={"name": "乙醇", "aliases": ["酒精"]}).status_code == 200
    inv = project / "memory" / "inventory.json"
    before = inv.read_bytes() if inv.is_file() else None
    for bad in ([123], [{"x": 1}], [["a"]]):
        assert client.post("/api/inventory", json={"name": "丙醇", "aliases": bad}).status_code == 400
    assert (inv.read_bytes() if inv.is_file() else None) == before
    assert client.post("/api/inventory", json={"name": "丙酮", "aliases": "丙酮, 二甲基酮"}).status_code == 200


# --------------------------------------------------------------------------- S3-07 / S3-08
def _seed_review_project(tmp_path, n=3):
    project = _make_project(tmp_path)
    from test_ui_wave2_r892 import _write_report
    rid, path = _write_report(project)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["findings"] = [
        {"risk_type": "flammable_near_heat", "severity": "high", "status": "confirmed",
         "finding_id": f"f{i}", "needs_human_review": True, "evidence": f"e{i}", "location": "台面",
         "recommendation": "隔离", "confidence": 0.9}
        for i in range(n)
    ]
    # 一条 confirmed 但没有任何复核理由的事件：只有 review_loop 的旧口径会剔掉。
    payload["findings"].append({"risk_type": "other_risk", "severity": "medium", "status": "confirmed",
                                "finding_id": "clean", "evidence": "clean", "confidence": 0.99})
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return project, rid


def test_s3_07_review_queue_endpoints_have_same_members(tmp_path):
    project, _rid = _seed_review_project(tmp_path)
    client = create_app(project).test_client()
    q = client.get("/api/events/review-queue").get_json()
    e = client.get("/api/events?review_queue=true").get_json()
    assert q["total"] == 3 and q["count"] == 3
    assert {x["event_id"] for x in q["events"]} == {x["event_id"] for x in e["events"]}
    assert e["queue_count"] == 3


def test_s3_08_review_queue_has_total_and_offset_pagination(tmp_path):
    project, _rid = _seed_review_project(tmp_path)
    client = create_app(project).test_client()
    p1 = client.get("/api/events/review-queue?limit=1&offset=0").get_json()
    p2 = client.get("/api/events/review-queue?limit=1&offset=2").get_json()
    assert p1["total"] == 3 and p1["count"] == 1 and p1["has_more"] is True
    assert p2["count"] == 1 and p2["has_more"] is False
    assert p1["events"][0]["event_id"] != p2["events"][0]["event_id"]
    assert client.get("/api/events/review-queue?offset=-1").status_code == 400


# --------------------------------------------------------------------------- S3-09
def test_s3_09_evidence_verify_scrubs_absolute_paths_in_values(tmp_path):
    project = _make_project(tmp_path)
    app = create_app(project)
    loop = app.config["REVIEW_LOOP"]
    leak = str(project / "reports" / "events.sqlite3")
    loop.verify_evidence = lambda: {"ok": False, "error": f"missing {leak}", "event_db": leak,
                                    "detail": f"打开 {leak} 失败"}
    r = app.test_client().get("/api/evidence/verify")
    text = r.get_data(as_text=True)
    assert r.status_code == 200
    assert str(project) not in text and "events.sqlite3" not in text
    assert "event_db" not in r.get_json()


# --------------------------------------------------------------------------- S4-09
def test_s4_09_benchmark_history_is_readable_after_restart(tmp_path):
    project = _make_project(tmp_path)
    hist = project / "reports" / "benchmark_r892" / "history_r893.jsonl"
    hist.parent.mkdir(parents=True, exist_ok=True)
    hist.write_text(json.dumps({"job_id": "j1", "dataset": "d1"}) + "\nnot-json\n"
                    + json.dumps({"job_id": "j2", "dataset": "d2"}) + "\n", encoding="utf-8")
    client = create_app(project).test_client()
    data = client.get("/api/benchmark/history").get_json()
    assert data["total"] == 2 and data["skipped"] == 1
    assert data["records"][0]["job_id"] == "j2"  # 新→旧
    assert data["records"][1]["job_id"] == "j1"


# --------------------------------------------------------------------------- W3-MISC-18
def test_w3_misc18_inventory_clear_fields_web_passthrough(tmp_path):
    project = _make_project(tmp_path)
    client = create_app(project).test_client()
    assert client.post("/api/inventory", json={"name": "强酸", "notes": "旧备注", "container": "玻璃瓶"}).status_code == 200
    r = client.post("/api/inventory", json={"name": "强酸", "notes": "", "clear_fields": ["notes"]})
    assert r.status_code == 200, r.get_data(as_text=True)
    assert r.get_json()["item"]["notes"] == ""
