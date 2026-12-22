"""R2-RET-01: manual deletion is bound to the exact confirmed preview."""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server as server_mod  # noqa: E402
from test_ui102_retention_final_r896 import _make_project, _old_pair  # noqa: E402


def _app_with_old_pair(tmp_path, tag="20250101_000000_r2ret"):
    root = _make_project(tmp_path)
    old = time.time() - 3 * 86400
    sdir, udir, _, _ = _old_pair(root, tag, old_ts=old)
    return root, server_mod.create_app(root).test_client(), sdir, udir


def _preview(client):
    response = client.post("/api/retention/preview", json={})
    assert response.status_code == 200, response.get_data(as_text=True)
    body = response.get_json()
    assert body["preview_token"] == body["preview_id"]
    assert len(body["preview_token"]) == 64
    assert len(body["preview_candidates_hash"]) == 64
    assert body["dry_run"] is True
    return body


def test_retention_explicit_token_deletes_once_and_replay_409(tmp_path):
    root, client, sdir, udir = _app_with_old_pair(tmp_path)
    preview = _preview(client)
    assert sdir.exists() and udir.exists()
    ran = client.post("/api/retention/run", json={
        "confirm": True, "preview_token": preview["preview_token"],
    })
    assert ran.status_code == 200, ran.get_data(as_text=True)
    assert ran.get_json()["deleted"]["sessions"] == 1
    assert not sdir.exists() and not udir.exists()
    replay = client.post("/api/retention/run", json={
        "confirm": True, "preview_token": preview["preview_token"],
    })
    assert replay.status_code == 409
    assert replay.get_json()["code"] == "retention_preview_required"


def test_retention_preference_change_409_consumes_token_and_deletes_nothing(tmp_path):
    root, client, sdir, udir = _app_with_old_pair(tmp_path)
    preview = _preview(client)
    saved = client.post("/api/preferences", json={"patch": {"retention_days": 2}})
    assert saved.status_code == 200
    stale = client.post("/api/retention/run", json={
        "confirm": True, "preview_id": preview["preview_id"],
    })
    assert stale.status_code == 409
    assert stale.get_json()["code"] == "retention_preview_stale"
    assert sdir.exists() and udir.exists()
    # A rejected confirmation cannot be repaired by changing preferences back.
    client.post("/api/preferences", json={"patch": {"retention_days": 1}})
    replay = client.post("/api/retention/run", json={
        "confirm": True, "preview_token": preview["preview_token"],
    })
    assert replay.status_code == 409
    assert sdir.exists() and udir.exists()


def test_retention_candidate_change_409_deletes_nothing_and_token_is_single_use(tmp_path):
    root, client, first_s, first_u = _app_with_old_pair(tmp_path)
    preview = _preview(client)
    second_s, second_u, _, _ = _old_pair(
        root, "20250101_000001_r2ret_new", old_ts=time.time() - 3 * 86400,
    )
    changed = client.post("/api/retention/run", json={
        "confirm": True, "preview_token": preview["preview_token"],
    })
    assert changed.status_code == 409, changed.get_data(as_text=True)
    assert changed.get_json()["code"] == "retention_candidates_changed"
    assert all(p.exists() for p in (first_s, first_u, second_s, second_u))
    replay = client.post("/api/retention/run", json={
        "confirm": True, "preview_token": preview["preview_token"],
    })
    assert replay.status_code == 409
    assert all(p.exists() for p in (first_s, first_u, second_s, second_u))


def test_retention_expired_token_409_deletes_nothing(tmp_path, monkeypatch):
    root, client, sdir, udir = _app_with_old_pair(tmp_path)
    real_time = time.time
    monkeypatch.setattr(server_mod.time, "time", lambda: real_time() - 601)
    preview = _preview(client)
    monkeypatch.setattr(server_mod.time, "time", real_time)
    expired = client.post("/api/retention/run", json={
        "confirm": True, "preview_token": preview["preview_token"],
    })
    assert expired.status_code == 409
    assert expired.get_json()["code"] == "retention_preview_required"
    assert sdir.exists() and udir.exists()


def test_retention_missing_token_409_even_with_single_valid_preview(tmp_path):
    root, client, sdir, udir = _app_with_old_pair(tmp_path)
    missing = client.post("/api/retention/run", json={"confirm": True})
    assert missing.status_code == 409
    assert sdir.exists() and udir.exists()
    _preview(client)
    ran = client.post("/api/retention/run", json={"confirm": True})
    # R2-RET-01：不再有“只有一份预览就自动绑定”的兼容；没有 token 一律 409 且不删。
    assert ran.status_code == 409
    assert ran.get_json()["code"] == "retention_preview_required"
    assert sdir.exists() and udir.exists()


def test_retention_missing_token_rejects_multiple_previews_without_deletion(tmp_path):
    root, client, sdir, udir = _app_with_old_pair(tmp_path)
    _preview(client)
    _preview(client)
    ambiguous = client.post("/api/retention/run", json={"confirm": True})
    assert ambiguous.status_code == 409
    assert sdir.exists() and udir.exists()


@pytest.mark.parametrize("body", [{"confirm": True, "preview_token": "unknown"},
                                  {"confirm": True, "preview_token": 123}])
def test_retention_bad_token_never_deletes(tmp_path, body):
    root, client, sdir, udir = _app_with_old_pair(tmp_path)
    _preview(client)
    response = client.post("/api/retention/run", json=body)
    assert response.status_code in (400, 409)
    assert sdir.exists() and udir.exists()
