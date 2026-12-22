"""Focused R2 server regressions: redirect keys, token bounds and early camera validation."""
from __future__ import annotations

import io
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server as server_mod  # noqa: E402
from test_fix_ct01_budget_r896 import _png, _project, _set_budget  # noqa: E402


def _closure_function(app, name):
    roots = list(app.view_functions.values())
    pool = app.config.get("PIPELINE_POOL")
    factory = getattr(pool, "_factory", None) or getattr(pool, "factory", None)
    if callable(factory):
        roots.append(factory)
    seen = set()

    def walk(fn, depth=0):
        if id(fn) in seen or depth > 3:
            return None
        seen.add(id(fn))
        for cell in getattr(fn, "__closure__", None) or ():
            try:
                value = cell.cell_contents
            except ValueError:
                continue
            if callable(value):
                if getattr(value, "__name__", "") == name:
                    return value
                found = walk(value, depth + 1)
                if found is not None:
                    return found
        return None

    for fn in roots:
        found = walk(fn)
        if found is not None:
            return found
    raise AssertionError(f"closure not found: {name}")


def test_budget_wrapper_binds_all_three_method_names(tmp_path):
    app = server_mod.create_app(_project(tmp_path))
    install = _closure_function(app, "_ct01_install_budget_llm")

    class Tracker:
        def __init__(self):
            self.bounds = []

        def reserve_call(self, _prefs, _model, **kwargs):
            self.bounds.append(kwargs)
            return {"allowed": True, "reservation_id": None}

    class LLM:
        mode = "api"
        model = "paid-vision"
        usage_log = []

        def analyze_images(self, prompt, image_paths, task="perception"):
            return {"ok": True}

        def analyze_image(self, prompt, image_path, task="perception"):
            return {"ok": True}

        def complete_json(self, system, user):
            return {"ok": True}

    llm = LLM()
    tracker = Tracker()
    install(llm)
    budget_local = None
    for cell, var in zip(install.__closure__ or (),
                         install.__code__.co_freevars):
        if var == "_CT01_BUDGET_LOCAL":
            budget_local = cell.cell_contents
            break
    assert budget_local is not None, "_CT01_BUDGET_LOCAL closure not found"
    budget_local.run = {"tracker": tracker, "records": []}
    budget_local.depth = 0
    try:
        llm.analyze_images("p", ["one", "two"])
        llm.analyze_image("p", "one")
        llm.complete_json("ab", "cd")
    finally:
        budget_local.run = None
        budget_local.depth = 0
    assert [x["max_prompt_tokens"] for x in tracker.bounds] == [17409, 9217, 1029]
    assert all(x["max_completion_tokens"] == 4096 for x in tracker.bounds)


def test_invalid_camera_id_costs_nothing_and_leaves_no_files_or_events(tmp_path, monkeypatch):
    root = _project(tmp_path)
    _set_budget(root, 10.0)
    calls = []

    class ForbiddenPipeline:
        def __init__(self, *args, **kwargs):
            calls.append("constructed")

        def analyze(self, *args, **kwargs):
            calls.append("charged")
            raise AssertionError("model must not run")

    monkeypatch.setattr(server_mod, "SafetyAnalysisPipeline", ForbiddenPipeline)
    client = server_mod.create_app(root).test_client()
    before = set(root.rglob("*"))
    response = client.post("/api/analyze", data={
        "file": (_png(), "bad-camera.png"), "scenario": "chemistry_lab",
        "camera_id": "c" * 121,
    }, content_type="multipart/form-data")
    assert response.status_code == 400
    assert calls == []
    assert set(root.rglob("*")) == before
    assert client.get("/api/events").get_json()["total"] == 0


class _Sink(BaseHTTPRequestHandler):
    seen = []

    def _capture(self):
        type(self).seen.append((self.command, self.path, self.headers.get("Authorization"),
                                self.headers.get("x-api-key")))
        body = b'{"choices":[{"message":{"content":"OK"}}]}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = _capture
    do_POST = _capture

    def log_message(self, *_args):
        pass


class _Redirect(BaseHTTPRequestHandler):
    sink_port = 0
    code = 302

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.send_response(type(self).code)
        self.send_header("Location", f"http://localhost:{type(self).sink_port}/capture")
        self.end_headers()

    def log_message(self, *_args):
        pass


@pytest.mark.parametrize("redirect_code", [301, 302, 307, 308])
def test_settings_test_dual_port_redirect_never_reaches_second_hop(tmp_path, monkeypatch, redirect_code):
    monkeypatch.setenv("SAFETY_ALLOW_PRIVATE_LLM", "1")
    _Sink.seen = []
    _Redirect.code = redirect_code
    sink = ThreadingHTTPServer(("127.0.0.1", 0), _Sink)
    _Redirect.sink_port = sink.server_port
    redirector = ThreadingHTTPServer(("127.0.0.1", 0), _Redirect)
    for httpd in (sink, redirector):
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        from test_ui_wave2_r892 import _make_project
        app = server_mod.create_app(_make_project(tmp_path))
        app.config["TESTING"] = True
        response = app.test_client().post("/api/settings/test", json={
            "provider": "openai", "base_url": f"http://127.0.0.1:{redirector.server_port}/v1",
            "model": "m1", "api_key": "sk-r2-fake-not-a-real-key", "override_env": False,
        })
        assert response.status_code == 400
        assert response.get_json()["ok"] is False
        assert _Sink.seen == [], "second port received a request / possible Authorization leak"
    finally:
        for httpd in (redirector, sink):
            httpd.shutdown()
            httpd.server_close()


@pytest.mark.parametrize("payload", [[], None, "not-an-object"])
def test_settings_test_non_object_json_is_400_not_500(tmp_path, monkeypatch, payload):
    monkeypatch.setenv("SAFETY_ALLOW_PRIVATE_LLM", "1")

    class JSONEndpoint(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), JSONEndpoint)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        from test_ui_wave2_r892 import _make_project
        app = server_mod.create_app(_make_project(tmp_path))
        app.config["TESTING"] = True
        response = app.test_client().post("/api/settings/test", json={
            "provider": "openai", "base_url": f"http://127.0.0.1:{httpd.server_port}/v1",
            "model": "m1", "api_key": "sk-r2-fake-not-a-real-key", "override_env": False,
        })
        assert response.status_code == 400
        assert "JSON" in response.get_json()["error"]
    finally:
        httpd.shutdown()
        httpd.server_close()
