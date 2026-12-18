"""Isolated smoke probe for the LabScope GUI "自定义 OpenAI 兼容 API" settings.

Safety properties of this probe:
- No real model/network API calls: ``urllib.request.urlopen`` is replaced by an
  in-process fake for the whole run; every submitted URL uses ``.invalid``.
- No real project config is read or written. Every Flask app gets a fresh temp
  project root; ``llm.LLM_CONFIG_PATH`` is only redirected in memory for the
  runtime-client sub-probe and restored immediately.
- Importing ``llm`` normally loads the repo ``.env``; this process removes every
  ``SAFETY_LLM_*`` / ``SAFETY_ALLOW_PRIVATE_LLM`` entry right after import and
  never prints environment values.
- The output JSON is checked to contain none of the fake probe keys before it is
  written or printed. All error/body strings are redacted first.
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "app", ROOT / "src"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import llm  # noqa: E402  (import has the .env side effect, neutralised below)
from server import create_app  # noqa: E402


# Importing llm may have populated real SAFETY_LLM_* entries from the repo .env.
# Drop them before any scenario and never record their values.
_CLEARED_ENV_NAMES = sorted(
    key for key in os.environ
    if key.startswith("SAFETY_LLM_") or key == "SAFETY_ALLOW_PRIVATE_LLM"
)
for _key in list(os.environ):
    if _key.startswith("SAFETY_LLM_") or _key.startswith("SAFETY_ALLOW_PRIVATE_LLM"):
        os.environ.pop(_key, None)


# Clearly fake values; none is a real credential.
SECRET_A = "smoke-fake-key-A-7f3a9c1d"
SECRET_B = "smoke-fake-key-B-4e8b2d6a"
SECRET_C = "smoke-fake-key-C-9a1c5e7b"
SECRET_ENV = "smoke-fake-env-key-D-2b6d8f4e"
SECRETS = (SECRET_A, SECRET_B, SECRET_C, SECRET_ENV)
SECRET_LABELS = {
    SECRET_A: "A",
    SECRET_B: "B",
    SECRET_C: "C",
    SECRET_ENV: "ENV",
}
ALL_KEYS = {"A": SECRET_A, "B": SECRET_B, "C": SECRET_C, "ENV": SECRET_ENV}

PUBLIC_FIELDS = (
    "provider",
    "base_url",
    "model",
    "image_format",
    "has_api_key",
    "api_key",
    "key_source",
)


def redact(text: object) -> str:
    out = str(text)
    for secret in SECRETS:
        out = out.replace(secret, "<REDACTED>")
    return out


def leaked(raw: str) -> dict:
    return {name: (secret in raw) for name, secret in ALL_KEYS.items()}


def public_pick(settings: object) -> dict | None:
    if not isinstance(settings, dict):
        return None
    return {field: settings.get(field) for field in PUBLIC_FIELDS}


def response_summary(response, raw_secret_names: dict | None = None) -> dict:
    raw = response.get_data(as_text=True)
    data = response.get_json(silent=True)
    out = {
        "status": response.status_code,
        "leaks": leaked(raw),
        "body_redacted": redact(raw),
    }
    if isinstance(data, dict):
        if "ok" in data:
            out["ok"] = data.get("ok")
        for field in ("error", "message"):
            if field in data:
                out[field] = redact(data.get(field))
        if isinstance(data.get("settings"), dict):
            out["settings"] = public_pick(data["settings"])
    return out


def saved_summary(root: Path) -> dict:
    path = root / "configs" / "llm_config.json"
    if not path.exists():
        return {"exists": False}
    saved = json.loads(path.read_text(encoding="utf-8"))
    raw_key = str(saved.get("api_key") or "")
    return {
        "exists": True,
        "provider": saved.get("provider"),
        "base_url": saved.get("base_url"),
        "model": saved.get("model"),
        "image_format": saved.get("image_format"),
        "api_key_nonempty": bool(raw_key),
        "api_key_matches": sorted(SECRET_LABELS[s] for s in SECRETS if raw_key == s),
        # Deliberately never include raw_key; the literal mask is not a secret.
        "api_key_is_literal_mask": raw_key == "********",
    }


def loaded_summary(root: Path) -> dict:
    loaded = llm.load_llm_settings(root)
    raw_key = str(loaded.get("api_key") or "")
    return {
        "public": public_pick(llm.public_llm_settings(loaded)),
        "api_key_nonempty": bool(raw_key),
        "api_key_matches": sorted(SECRET_LABELS[s] for s in SECRETS if raw_key == s),
    }


# ---------------------------------------------------------------------------
# Fake urlopen: records only non-secret metadata and never opens a socket.
# ---------------------------------------------------------------------------

FAKE = {
    "mode": "ok",
    "calls": [],
    "submitted_key": None,
    "saved_key": None,
    "env_key": None,
    "expected_raw_b64": None,
}
ORIGINAL_URLOPEN = urllib.request.urlopen


class FakeResponse:
    def __init__(self, payload: bytes):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return self.payload


def fake_urlopen(req, timeout=None):
    headers = {key.lower(): value for key, value in req.header_items()}
    auth = headers.get("authorization", "")
    raw_body = req.data or b""
    try:
        body = json.loads(raw_body.decode("utf-8"))
    except Exception:  # noqa: BLE001
        body = {}

    image_parts = []
    for message in body.get("messages", []) if isinstance(body, dict) else []:
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    url = str((part.get("image_url") or {}).get("url") or "")
                    expected = FAKE.get("expected_raw_b64")
                    image_parts.append({
                        "has_data_uri_prefix": url.startswith("data:"),
                        "equals_expected_raw_base64": bool(expected) and url == expected,
                        "url_length": len(url),
                    })

    call = {
        "url": req.full_url,
        "http_method": req.get_method(),
        "timeout": timeout,
        "authorization_present": bool(auth),
        "authorization_scheme": auth.split(" ")[0] if auth else "",
        "auth_matches_submitted_key": bool(FAKE["submitted_key"])
        and auth == "Bearer " + str(FAKE["submitted_key"]),
        "auth_matches_saved_key": bool(FAKE["saved_key"])
        and auth == "Bearer " + str(FAKE["saved_key"]),
        "auth_matches_env_key": bool(FAKE["env_key"])
        and auth == "Bearer " + str(FAKE["env_key"]),
        "auth_matches_any_probe_secret": any(auth == "Bearer " + secret for secret in SECRETS),
        "body_model": body.get("model") if isinstance(body, dict) else None,
        "body_max_tokens": body.get("max_tokens") if isinstance(body, dict) else None,
        "body_temperature": body.get("temperature") if isinstance(body, dict) else None,
        "body_response_format": body.get("response_format") if isinstance(body, dict) else None,
        "body_roles": [m.get("role") for m in body.get("messages", [])]
        if isinstance(body, dict) else None,
        "image_parts": image_parts,
    }
    # Only keep the tiny plain-text messages; never keep image payloads.
    if not image_parts and isinstance(body, dict):
        call["body_messages"] = body.get("messages")
    FAKE["calls"].append(call)

    mode = FAKE["mode"]
    if mode == "ok":
        return FakeResponse(b'{"choices": [{"message": {"content": "OK"}}]}')
    if mode == "ok_json":
        content = json.dumps({"scene_description": "ok", "findings": []})
        return FakeResponse(
            json.dumps({"choices": [{"message": {"content": content}}]}).encode("utf-8")
        )
    if mode == "oserror_with_key":
        raise OSError("simulated reset while using " + str(FAKE["submitted_key"]))
    if mode == "http_401":
        error_body = json.dumps({"error": "invalid key " + str(FAKE["submitted_key"])}).encode("utf-8")
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(error_body))
    raise AssertionError("unknown fake mode")


def reset_fake(mode: str = "ok", submitted_key: str | None = None,
               saved_key: str | None = None, env_key: str | None = None) -> None:
    FAKE.update({
        "mode": mode,
        "calls": [],
        "submitted_key": submitted_key,
        "saved_key": saved_key,
        "env_key": env_key,
        "expected_raw_b64": None,
    })


urllib.request.urlopen = fake_urlopen


RESULTS: dict = {
    "meta": {
        "purpose": "Isolated settings smoke probe; no real model API calls, no real config writes.",
        "branch": "1218noon",
        "head": "466a2cff177bee53aa04c28a49a9776fb050ccef",
        "cleared_env_names_on_entry": _CLEARED_ENV_NAMES,
        "fake_keys_are_not_real_credentials": True,
        "urlopen_replaced_by_fake": True,
    },
    "invariants": {},
    "observations": {},
}

INVARIANTS: dict = RESULTS["invariants"]
OBSERVATIONS: dict = RESULTS["observations"]


def invariant(name: str, condition: bool, detail: object = None) -> None:
    INVARIANTS[name] = {"ok": bool(condition)}
    if detail is not None:
        INVARIANTS[name]["detail"] = detail


def make_project(name: str):
    base = Path(tempfile.gettempdir()) / "labscope-api-settings-smoke"
    base.mkdir(parents=True, exist_ok=True)
    root = base / name
    if root.exists():
        shutil.rmtree(root)
    (root / "configs").mkdir(parents=True)
    shutil.copy2(ROOT / "configs" / "strategy_current.json", root / "configs")
    return root, create_app(root).test_client()


def post_json(client, path: str, payload: dict):
    return client.post(path, json=payload)


try:
    # =====================================================================
    # 1. Clean env: defaults -> save custom config -> public reads -> reload
    # =====================================================================
    main_root, main_client = make_project("main")

    r = main_client.get("/api/settings")
    initial = response_summary(r)
    OBSERVATIONS["clean_env_initial_get_settings"] = initial
    invariant(
        "clean_env_defaults",
        initial["status"] == 200
        and initial.get("settings") == {
            "provider": "openai",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o-mini",
            "image_format": "data_uri",
            "has_api_key": False,
            "api_key": "",
            "key_source": "config",
        },
        initial.get("settings"),
    )

    save1 = {
        "provider": "custom",
        "base_url": "https://api.custom.invalid/v1",
        "model": "custom-vlm-1",
        "api_key": SECRET_A,
        "image_format": "base64",
    }
    r = post_json(main_client, "/api/settings", save1)
    s = response_summary(r)
    OBSERVATIONS["save_custom_response"] = s
    invariant(
        "save_custom_status_200_and_no_key_in_response",
        s["status"] == 200 and not any(s["leaks"].values()),
        s["leaks"],
    )
    invariant(
        "save_custom_response_masks_key",
        s.get("settings", {}).get("api_key") == "********"
        and s.get("settings", {}).get("has_api_key") is True
        and s.get("settings", {}).get("key_source") == "config",
        s.get("settings"),
    )
    invariant(
        "save_custom_all_fields_persisted_to_disk_as_submitted",
        saved_summary(main_root) == {
            "exists": True,
            "provider": "custom",
            "base_url": "https://api.custom.invalid/v1",
            "model": "custom-vlm-1",
            "image_format": "base64",
            "api_key_nonempty": True,
            "api_key_matches": ["A"],
            "api_key_is_literal_mask": False,
        },
        saved_summary(main_root),
    )
    loaded1 = loaded_summary(main_root)
    OBSERVATIONS["load_after_save"] = loaded1
    invariant(
        "load_llm_settings_returns_saved_key_for_server_use",
        loaded1["api_key_matches"] == ["A"]
        and loaded1["public"]["has_api_key"] is True
        and loaded1["public"]["api_key"] == "********"
        and loaded1["public"]["base_url"] == "https://api.custom.invalid/v1"
        and loaded1["public"]["model"] == "custom-vlm-1"
        and loaded1["public"]["image_format"] == "base64",
        loaded1,
    )
    backend = llm.describe_backend(main_root)
    OBSERVATIONS["describe_backend_after_save"] = backend
    invariant(
        "describe_backend_reports_api_mode_without_key",
        backend.get("mode") == "api"
        and backend.get("has_api_key") is True
        and backend.get("base_url") == "https://api.custom.invalid/v1"
        and backend.get("model") == "custom-vlm-1"
        and "api_key" not in backend,
        backend,
    )
    r = main_client.get("/api/settings")
    g = response_summary(r)
    OBSERVATIONS["get_settings_after_save"] = g
    invariant(
        "get_settings_never_echoes_key_and_masks_it",
        g["status"] == 200
        and not any(g["leaks"].values())
        and g["settings"]["api_key"] == "********"
        and g["settings"]["model"] == "custom-vlm-1",
        g["leaks"],
    )
    r = main_client.get("/api/status")
    raw_status = r.get_data(as_text=True)
    OBSERVATIONS["api_status_after_save"] = {
        "status": r.status_code,
        "leaks": leaked(raw_status),
        "backend": (r.get_json(silent=True) or {}).get("backend"),
    }
    invariant(
        "api_status_does_not_echo_key",
        not any(leaked(raw_status).values()),
        leaked(raw_status),
    )

    # Empty key keeps the existing saved key (same base_url).
    r = post_json(main_client, "/api/settings", {
        "provider": "custom",
        "base_url": "https://api.custom.invalid/v1",
        "model": "custom-vlm-2",
        "api_key": "",
        "image_format": "data_uri",
    })
    s = response_summary(r)
    OBSERVATIONS["save_blank_key_same_base"] = s
    saved_after_blank = saved_summary(main_root)
    loaded_after_blank = loaded_summary(main_root)
    invariant(
        "blank_key_same_base_keeps_existing_key",
        s["status"] == 200
        and not any(s["leaks"].values())
        and saved_after_blank["api_key_matches"] == ["A"]
        and loaded_after_blank["api_key_matches"] == ["A"]
        and saved_after_blank["model"] == "custom-vlm-2"
        and saved_after_blank["image_format"] == "data_uri",
        {"saved": saved_after_blank, "loaded": loaded_after_blank},
    )

    # Literal mask keeps the existing saved key (same base_url).
    r = post_json(main_client, "/api/settings", {
        "provider": "custom",
        "base_url": "https://api.custom.invalid/v1",
        "model": "custom-vlm-3",
        "api_key": "********",
        "image_format": "base64",
    })
    s = response_summary(r)
    OBSERVATIONS["save_mask_key_same_base"] = s
    saved_after_mask = saved_summary(main_root)
    loaded_after_mask = loaded_summary(main_root)
    invariant(
        "mask_key_same_base_keeps_existing_key_never_saves_literal_mask",
        s["status"] == 200
        and not any(s["leaks"].values())
        and saved_after_mask["api_key_matches"] == ["A"]
        and saved_after_mask["api_key_is_literal_mask"] is False
        and loaded_after_mask["api_key_matches"] == ["A"]
        and saved_after_mask["model"] == "custom-vlm-3"
        and saved_after_mask["image_format"] == "base64",
        {"saved": saved_after_mask, "loaded": loaded_after_mask},
    )

    # Changing base_url with a blank key must be rejected and change nothing.
    before_reject = saved_summary(main_root)
    r = post_json(main_client, "/api/settings", {
        "provider": "custom",
        "base_url": "https://api.other.invalid/v1",
        "model": "other-model",
        "api_key": "",
        "image_format": "data_uri",
    })
    s = response_summary(r)
    after_reject = saved_summary(main_root)
    OBSERVATIONS["change_base_blank_key_rejected"] = s
    invariant(
        "change_base_blank_key_rejected_and_saved_config_unchanged",
        s["status"] == 400
        and s.get("error") == "更换接口地址时必须重新输入 API Key"
        and not any(s["leaks"].values())
        and before_reject == after_reject,
        {"response": s, "before": before_reject, "after": after_reject},
    )

    # Changing base_url with a newly typed key is allowed and replaces the key.
    r = post_json(main_client, "/api/settings", {
        "provider": "custom",
        "base_url": "https://api.third.invalid/v1",
        "model": "third-model",
        "api_key": SECRET_B,
        "image_format": "data_uri",
    })
    s = response_summary(r)
    saved_after_new_key = saved_summary(main_root)
    loaded_after_new_key = loaded_summary(main_root)
    OBSERVATIONS["change_base_with_new_key"] = s
    invariant(
        "change_base_with_new_key_saves_new_base_and_replaces_key",
        s["status"] == 200
        and not any(s["leaks"].values())
        and s.get("settings", {}).get("api_key") == "********"
        and saved_after_new_key["base_url"] == "https://api.third.invalid/v1"
        and saved_after_new_key["model"] == "third-model"
        and saved_after_new_key["api_key_matches"] == ["B"]
        and loaded_after_new_key["api_key_matches"] == ["B"],
        {"saved": saved_after_new_key, "loaded": loaded_after_new_key},
    )

    # =====================================================================
    # 2. Connection test: submitted settings are used; saved config untouched
    # =====================================================================
    conn_root, conn_client = make_project("conn")
    r = post_json(conn_client, "/api/settings", {
        "provider": "custom",
        "base_url": "https://saved.example.invalid/v1",
        "model": "saved-model",
        "api_key": SECRET_A,
        "image_format": "base64",
    })
    invariant(
        "conn_fixture_saved",
        r.status_code == 200 and saved_summary(conn_root)["api_key_matches"] == ["A"],
        saved_summary(conn_root),
    )
    saved_before_test = saved_summary(conn_root)
    reset_fake("ok", submitted_key=SECRET_B, saved_key=SECRET_A)
    r = post_json(conn_client, "/api/settings/test", {
        "provider": "custom",
        "base_url": "https://submitted.example.invalid/v1",
        "model": "submitted-model",
        "api_key": SECRET_B,
        "image_format": "data_uri",
    })
    s = response_summary(r)
    calls = list(FAKE["calls"])
    saved_after_test = saved_summary(conn_root)
    OBSERVATIONS["connection_test_with_new_submitted_settings"] = {
        "response": s,
        "captured_calls": calls,
        "saved_before": saved_before_test,
        "saved_after": saved_after_test,
    }
    call = calls[0] if len(calls) == 1 else {}
    invariant(
        "connection_test_uses_submitted_base_model_and_key",
        s["status"] == 200
        and s.get("message") == "连接成功：submitted-model"
        and len(calls) == 1
        and call.get("url") == "https://submitted.example.invalid/v1/chat/completions"
        and call.get("http_method") == "POST"
        and call.get("timeout") == 15
        and call.get("auth_matches_submitted_key") is True
        and call.get("auth_matches_saved_key") is False
        and call.get("body_model") == "submitted-model"
        and call.get("body_max_tokens") == 1
        and call.get("body_temperature") == 0
        and call.get("body_roles") == ["user"]
        and call.get("body_messages") == [{"role": "user", "content": "Reply OK"}],
        {"call": call, "response": s},
    )
    invariant(
        "connection_test_response_has_no_key_and_does_not_persist",
        not any(s["leaks"].values())
        and saved_before_test == saved_after_test
        and loaded_summary(conn_root)["public"]["base_url"] == "https://saved.example.invalid/v1",
        {"leaks": s["leaks"]},
    )

    # Blank key with saved config and SAME base_url: route falls back to saved key.
    reset_fake("ok", submitted_key=None, saved_key=SECRET_A)
    r = post_json(conn_client, "/api/settings/test", {
        "base_url": "https://saved.example.invalid/v1",
        "model": "saved-model",
        "api_key": "",
    })
    s_blank = response_summary(r)
    calls_blank = list(FAKE["calls"])
    call_blank = calls_blank[0] if len(calls_blank) == 1 else {}
    OBSERVATIONS["connection_test_blank_key_same_base_with_saved_key"] = {
        "response": s_blank,
        "captured_calls": calls_blank,
    }

    # Literal mask with saved config and SAME base_url: falls back to saved key,
    # uses the submitted model. Also checks whether a changed model is accepted.
    reset_fake("ok", submitted_key=None, saved_key=SECRET_A)
    r = post_json(conn_client, "/api/settings/test", {
        "base_url": "https://saved.example.invalid/v1",
        "model": "saved-model-2",
        "api_key": "********",
    })
    s_mask_same = response_summary(r)
    calls_mask_same = list(FAKE["calls"])
    call_mask_same = calls_mask_same[0] if len(calls_mask_same) == 1 else {}
    OBSERVATIONS["connection_test_mask_key_same_base_with_saved_key"] = {
        "response": s_mask_same,
        "captured_calls": calls_mask_same,
    }

    # No saved key, no env key, blank submitted key: clear error and no call.
    fresh_root, fresh_client = make_project("fresh_no_key")
    reset_fake("ok")
    r = post_json(fresh_client, "/api/settings/test", {
        "base_url": "https://fresh.example.invalid/v1",
        "model": "fresh-model",
        "api_key": "",
    })
    s_fresh = response_summary(r)
    OBSERVATIONS["connection_test_no_key_fresh_project"] = {
        "response": s_fresh,
        "captured_calls": list(FAKE["calls"]),
    }
    invariant(
        "connection_test_without_any_key_is_clear_400_and_no_network_call",
        s_fresh["status"] == 400
        and s_fresh.get("error") == "连接失败：请先填写 API Key"
        and len(FAKE["calls"]) == 0,
        s_fresh,
    )

    # Error text containing the submitted key must be masked in the response.
    reset_fake("oserror_with_key", submitted_key=SECRET_B, saved_key=SECRET_A)
    r = post_json(conn_client, "/api/settings/test", {
        "base_url": "https://submitted.example.invalid/v1",
        "model": "submitted-model",
        "api_key": SECRET_B,
    })
    s_err = response_summary(r)
    error_text = s_err.get("error", "")
    OBSERVATIONS["connection_test_oserror_message_containing_key"] = {
        "response": s_err,
        "captured_calls": list(FAKE["calls"]),
    }
    invariant(
        "connection_test_masks_key_in_network_exception_text",
        s_err["status"] == 400
        and not any(s_err["leaks"].values())
        and "********" in error_text
        and "simulated reset while using" in error_text
        and "smoke-fake-key" not in error_text,
        s_err,
    )

    # HTTP error body is not echoed; response is generic and key-free.
    reset_fake("http_401", submitted_key=SECRET_B, saved_key=SECRET_A)
    r = post_json(conn_client, "/api/settings/test", {
        "base_url": "https://submitted.example.invalid/v1",
        "model": "submitted-model",
        "api_key": SECRET_B,
    })
    s_http = response_summary(r)
    OBSERVATIONS["connection_test_http_401_body_contains_key"] = {
        "response": s_http,
        "captured_calls": list(FAKE["calls"]),
    }
    invariant(
        "connection_test_http_error_does_not_echo_key",
        s_http["status"] == 400
        and not any(s_http["leaks"].values())
        and s_http.get("error") == "连接失败（HTTP 401），请检查地址、模型和 Key",
        s_http,
    )

    # Temperature env var does not affect the hard-coded connection-test payload.
    os.environ["SAFETY_LLM_TEMPERATURE"] = "0.6"
    try:
        reset_fake("ok", submitted_key=SECRET_B, saved_key=SECRET_A)
        r = post_json(conn_client, "/api/settings/test", {
            "base_url": "https://submitted.example.invalid/v1",
            "model": "submitted-model",
            "api_key": SECRET_B,
        })
        s_temp = response_summary(r)
        calls_temp = list(FAKE["calls"])
        OBSERVATIONS["connection_test_with_temperature_env_0_6"] = {
            "response": s_temp,
            "captured_calls": calls_temp,
        }
        invariant(
            "connection_test_ignores_temperature_env_and_stays_at_0",
            len(calls_temp) == 1 and calls_temp[0].get("body_temperature") == 0,
            calls_temp,
        )
    finally:
        os.environ.pop("SAFETY_LLM_TEMPERATURE", None)

    # =====================================================================
    # 3. Runtime LLM client consumes the saved config (still fully faked)
    # =====================================================================
    runtime_root, runtime_client = make_project("runtime")
    r = post_json(runtime_client, "/api/settings", {
        "provider": "custom",
        "base_url": "https://runtime.example.invalid/v1",
        "model": "runtime-vlm-1",
        "api_key": SECRET_A,
        "image_format": "base64",
    })
    invariant(
        "runtime_fixture_saved_base64",
        r.status_code == 200
        and saved_summary(runtime_root)["image_format"] == "base64"
        and saved_summary(runtime_root)["api_key_matches"] == ["A"],
        saved_summary(runtime_root),
    )
    tiny_image = runtime_root / "tiny_probe.png"
    tiny_bytes = b"\x89PNG\r\n\x1a\n" + b"labscope-settings-smoke-probe"
    tiny_image.write_bytes(tiny_bytes)
    expected_raw_b64 = base64.b64encode(tiny_bytes).decode("ascii")
    original_config_path = llm.LLM_CONFIG_PATH
    try:
        llm.LLM_CONFIG_PATH = runtime_root / "configs" / "llm_config.json"
        reset_fake("ok_json", submitted_key=SECRET_A)
        FAKE["expected_raw_b64"] = expected_raw_b64
        runtime_llm = llm.OpenAICompatibleVisionLLM()
        parsed = runtime_llm.analyze_images("Return JSON", [tiny_image], task="perception")
    finally:
        llm.LLM_CONFIG_PATH = original_config_path
    runtime_calls = list(FAKE["calls"])
    runtime_call = runtime_calls[0] if len(runtime_calls) == 1 else {}
    OBSERVATIONS["runtime_client_from_saved_config"] = {
        "client_base_url": runtime_llm.base_url,
        "client_model": runtime_llm.model,
        "client_image_format": runtime_llm.image_format,
        "client_api_key_matches": sorted(
            SECRET_LABELS[s] for s in SECRETS if runtime_llm.api_key == s
        ),
        "client_has_api_key": bool(runtime_llm.api_key),
        "parsed_response": parsed,
        "captured_calls": runtime_calls,
    }
    invariant(
        "runtime_client_reads_saved_base_model_key_image_format",
        runtime_llm.base_url == "https://runtime.example.invalid/v1"
        and runtime_llm.model == "runtime-vlm-1"
        and runtime_llm.image_format == "base64"
        and runtime_llm.api_key == SECRET_A
        and len(runtime_calls) == 1
        and runtime_call.get("url") == "https://runtime.example.invalid/v1/chat/completions"
        and runtime_call.get("auth_matches_submitted_key") is True
        and runtime_call.get("body_model") == "runtime-vlm-1"
        and len(runtime_call.get("image_parts") or []) == 1
        and runtime_call["image_parts"][0].get("has_data_uri_prefix") is False
        and runtime_call["image_parts"][0].get("equals_expected_raw_base64") is True
        and parsed == {"scene_description": "ok", "findings": []},
        runtime_call,
    )

    # =====================================================================
    # 4. Gap probes: mask + changed base_url; saved-key fallback; env overlay
    # =====================================================================
    gap_root, gap_client = make_project("gap_mask_rebase")
    r = post_json(gap_client, "/api/settings", {
        "provider": "custom",
        "base_url": "https://api.custom.invalid/v1",
        "model": "custom-vlm-1",
        "api_key": SECRET_A,
        "image_format": "base64",
    })
    invariant(
        "gap_fixture_saved",
        r.status_code == 200 and saved_summary(gap_root)["api_key_matches"] == ["A"],
        saved_summary(gap_root),
    )
    r = post_json(gap_client, "/api/settings", {
        "provider": "custom",
        "base_url": "https://api.moved.invalid/v1",
        "model": "moved-model",
        "api_key": "********",
        "image_format": "data_uri",
    })
    s_gap = response_summary(r)
    gap_saved = saved_summary(gap_root)
    gap_loaded = loaded_summary(gap_root)
    OBSERVATIONS["gap_mask_key_with_changed_base_save"] = {
        "response": s_gap,
        "saved_after": gap_saved,
        "loaded_after": gap_loaded,
        "expected_by_guard_intent": "400 更换接口地址时必须重新输入 API Key; saved config unchanged",
    }
    gap_save_bypassed = (
        s_gap["status"] == 200
        and gap_saved.get("base_url") == "https://api.moved.invalid/v1"
        and gap_saved.get("api_key_matches") == ["A"]
        and gap_loaded["public"]["base_url"] == "https://api.moved.invalid/v1"
        and gap_loaded["api_key_matches"] == ["A"]
    )
    OBSERVATIONS["gap_mask_key_with_changed_base_save"]["guard_bypassed_old_key_rebound_to_new_base"] = gap_save_bypassed

    # Now the same trick on the connection test: old saved key sent to a NEW base.
    reset_fake("ok", submitted_key=None, saved_key=SECRET_A)
    r = post_json(gap_client, "/api/settings/test", {
        "provider": "custom",
        "base_url": "https://api.conn-new.invalid/v1",
        "model": "conn-new-model",
        "api_key": "********",
        "image_format": "data_uri",
    })
    s_gap_test = response_summary(r)
    calls_gap = list(FAKE["calls"])
    gap_call = calls_gap[0] if len(calls_gap) == 1 else {}
    gap_test_bypassed = (
        s_gap_test["status"] == 200
        and gap_call.get("url") == "https://api.conn-new.invalid/v1/chat/completions"
        and gap_call.get("auth_matches_saved_key") is True
        and gap_call.get("body_model") == "conn-new-model"
    )
    OBSERVATIONS["gap_mask_key_with_changed_base_connection_test"] = {
        "response": s_gap_test,
        "captured_calls": calls_gap,
        "guard_bypassed_old_key_sent_to_new_base": gap_test_bypassed,
        "expected_by_guard_intent": "400 连接失败：更换接口地址时必须重新输入 API Key; no request",
    }

    # Contrast: blank key + changed base_url is rejected before any call.
    reset_fake("ok", submitted_key=None, saved_key=SECRET_A)
    r = post_json(gap_client, "/api/settings/test", {
        "provider": "custom",
        "base_url": "https://api.conn-new.invalid/v1",
        "model": "conn-new-model",
        "api_key": "",
    })
    s_contrast = response_summary(r)
    contrast_calls = list(FAKE["calls"])
    OBSERVATIONS["contrast_blank_key_with_changed_base_connection_test"] = {
        "response": s_contrast,
        "captured_calls": contrast_calls,
    }
    invariant(
        "contrast_blank_key_changed_base_test_rejected_with_no_call",
        s_contrast["status"] == 400
        and s_contrast.get("error") == "连接失败：更换接口地址时必须重新输入 API Key"
        and len(contrast_calls) == 0,
        s_contrast,
    )

    # Env-overlay caveats (fake env values only; cleaned up in finally).
    env_root, env_client = make_project("env_overlay")
    try:
        os.environ["SAFETY_LLM_API_KEY"] = SECRET_ENV
        os.environ["SAFETY_LLM_BASE_URL"] = "https://env-base.example.invalid/v1"
        os.environ["SAFETY_LLM_MODEL"] = "env-model"
        os.environ["SAFETY_LLM_IMAGE_FORMAT"] = "data_uri"
        env_get0 = response_summary(env_client.get("/api/settings"))
        # Save a config under env override with a non-empty submitted key.
        env_save1 = response_summary(post_json(env_client, "/api/settings", {
            "provider": "custom",
            "base_url": "https://env-base.example.invalid/v1",
            "model": "saved-model-x",
            "api_key": SECRET_A,
            "image_format": "base64",
        }))
        env_saved1 = saved_summary(env_root)
        env_loaded1 = loaded_summary(env_root)
        # Blank key while env key is active: does the saved config key survive?
        env_save2 = response_summary(post_json(env_client, "/api/settings", {
            "provider": "custom",
            "base_url": "https://env-base.example.invalid/v1",
            "model": "saved-model-y",
            "api_key": "",
            "image_format": "data_uri",
        }))
        env_saved2 = saved_summary(env_root)
        env_loaded2 = loaded_summary(env_root)
        # Literal mask while env key is active: validate falls back to current
        # (env) key, and the env-key truthy bypass prevents the clearing branch.
        env_save3 = response_summary(post_json(env_client, "/api/settings", {
            "provider": "custom",
            "base_url": "https://env-base.example.invalid/v1",
            "model": "saved-model-z",
            "api_key": "********",
            "image_format": "base64",
        }))
        env_saved3 = saved_summary(env_root)
        env_loaded3 = loaded_summary(env_root)
        OBSERVATIONS["env_overlay_notes"] = {
            "initial_get": env_get0,
            "save_with_explicit_new_key": {
                "response": env_save1, "saved": env_saved1, "loaded": env_loaded1,
            },
            "save_with_blank_key_while_env_active": {
                "response": env_save2, "saved": env_saved2, "loaded": env_loaded2,
            },
            "save_with_literal_mask_while_env_active": {
                "response": env_save3, "saved": env_saved3, "loaded": env_loaded3,
            },
        }
    finally:
        for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                    "SAFETY_LLM_IMAGE_FORMAT"):
            os.environ.pop(key, None)

    # =====================================================================
    # 5. Kimi preset static inspection (no API calls)
    # =====================================================================
    ui_text = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    select_block = re.search(r'<select id="setProvider">(.*?)</select>', ui_text, re.S)
    provider_options = re.findall(r'<option value="([^"]+)">', select_block.group(1)) if select_block else []
    presets_block = re.search(r'const presets = \{(.*?)\n    \};', ui_text, re.S)
    preset_keys = re.findall(r'^\s*([a-z_]+):\s*\[', presets_block.group(1), re.M) if presets_block else []
    kimi_hits = {}
    for rel in ("app/server.py", "src/llm.py", "ui/index.html", "configs/llm_config.example.json",
                ".env.example", "tests/test_gui.py", "tests/test_server_api.py"):
        text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore")
        kimi_hits[rel] = len(re.findall(r"kimi|moonshot", text, re.I))
    llm_client_part = (ROOT / "src" / "llm.py").read_text(encoding="utf-8").split(
        "class OpenAICompatibleVisionLLM", 1
    )[-1]
    server_test_part = (ROOT / "app" / "server.py").read_text(encoding="utf-8").split(
        '@app.post("/api/settings/test")', 1
    )[-1].split("# ------------------------------------------------------------ 分析", 1)[0]
    OBSERVATIONS["kimi_preset_static"] = {
        "provider_options_in_ui": provider_options,
        "preset_handler_keys_in_ui": preset_keys,
        "has_kimi_or_moonshot_preset": any(
            "kimi" in item.lower() or "moonshot" in item.lower()
            for item in provider_options + preset_keys
        ),
        "kimi_or_moonshot_mentions_in_settings_path": kimi_hits,
        "provider_name_used_in_llm_request_path": "provider" in llm_client_part,
        "connection_test_payload_hardcodes_temperature_0": '"temperature": 0' in server_test_part,
        "connection_test_payload_hardcodes_max_tokens_1": '"max_tokens": 1' in server_test_part,
        "kimi_scripts_using_direct_api_env": sorted(
            path.name for path in (ROOT / "scripts").glob("*kimi*")
        ),
    }

finally:
    urllib.request.urlopen = ORIGINAL_URLOPEN
    # Restore the env to the state before section 4/5 additions (already empty
    # of SAFETY_LLM_* because the probe cleared them at import).
    base = Path(tempfile.gettempdir()) / "labscope-api-settings-smoke"
    shutil.rmtree(base, ignore_errors=True)


RESULTS["all_invariants_passed"] = all(item["ok"] for item in INVARIANTS.values())
RESULTS["failed_invariants"] = [name for name, item in INVARIANTS.items() if not item["ok"]]

serialized = json.dumps(RESULTS, ensure_ascii=False, indent=2)
if any(secret in serialized for secret in SECRETS):
    # Never print or persist a leaked probe key; fail loudly without the value.
    raise SystemExit("REFUSING to write probe output: a fake probe key was not redacted")
out_path = Path(__file__).resolve().parent / "api_settings_smoke_probe.json"
out_path.write_text(serialized + "\n", encoding="utf-8")
print(serialized)
if not RESULTS["all_invariants_passed"]:
    raise SystemExit(1)
