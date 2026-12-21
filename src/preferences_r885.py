"""User preferences for the single-machine / single-user LabScope app (r885).

Source of truth: ``configs/ux_preferences.json``.  This module is intentionally
standalone (standard library only, no Flask / pipeline imports) so that the
settings page, the cost tracker, the cleanup wrapper and the notifier can all
share one validated schema.

Public API
----------
``DEFAULTS`` / ``PREF_KEYS``
    Default values and the closed set of preference keys (see config file).
``load(path=None, *, strict=False)`` -> dict
    Read + validate; missing / invalid fields fall back to defaults unless
    ``strict=True``.  Never returns metadata keys such as ``_notes``.
``load_with_warnings(path=None)`` -> (dict, list[str])
``save(prefs, path=None)`` -> dict
    Validate, write atomically (tmp + fsync + os.replace) and keep the previous
    file as ``<name>.bak``.  Preserves ``_notes`` / ``_disclaimer``.
``get(key, default=None, path=None)`` / ``set(key, value, path=None)``
``update(patch, path=None)`` -> dict
``reset_defaults(path=None)`` -> dict
``validate(prefs, *, partial=False)`` -> dict
``apply_human_review_gate(decision, prefs=None)`` -> dict
    When human review is disabled, frame-level ``human_review_required``
    decisions become ``record_only`` (see docstring below).
``effective_debounce_frames(prefs, *, high_risk=False)`` -> int
    ``1`` for high-risk frames when ``high_risk_immediate`` is on, else
    ``alert_debounce_frames``.

Privacy: preferences are local-only; ``accuracy_optin`` defaults to false and
only permits local accuracy estimation from the user's own review feedback.
The app has no telemetry; the only outbound calls are the user's own model
APIs and (when the user explicitly enables + fills it) the webhook notifier.

Human review gate rule (conservative)
-------------------------------------
* ``human_review_enabled`` is on (default): decision is returned unchanged
  (plus a ``human_review_gate`` audit block).
* It is off: ONLY frames routed ``human_review_required`` (or carrying
  ``human_review_required=True``) are remapped to ``frame_decision="record_only"``
  / ``decision="record_only"``.  They are **not** promoted to ``auto_candidate``
  and are not silently discarded: the frame is kept for audit, no human queue
  entry and no alert are emitted.  Any alert-candidate fields on such a frame
  are cleared and preserved under ``human_review_gate.original_alert_candidate``.
  Candidate-level detail is left untouched so evidence stays auditable.
* ``auto_candidate`` / ``no_candidate*`` frames are untouched.
* Only an explicit boolean ``False`` disables review (fail-safe: missing or
  malformed preference keeps review enabled).  The input mapping is not mutated.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Optional
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = PROJECT_ROOT / "configs" / "ux_preferences.json"
SCHEMA_VERSION = 1

DEFAULTS: dict[str, Any] = {
    "human_review_enabled": True,
    "alert_debounce_frames": 2,
    "high_risk_immediate": False,
    "workers_default": 8,
    "max_cost_usd_per_execution": 0.5,
    "retention_days": 1,
    # r896 UI1-02 final: default OFF; opt-in switch for the server-side retention scheduler.
    "retention_auto": False,
    "notify_webhook": "",
    "notify_enabled": False,
    "model_policy": "auto",
    "accuracy_optin": False,
    # r896 FB-09: independent consent for local feedback tuning (default off).
    # accuracy_optin is local-accuracy-only and must not enable this module.
    "feedback_tuning_optin": False,
}
PREF_KEYS: tuple[str, ...] = tuple(DEFAULTS)

_BOOL_KEYS = ("human_review_enabled", "high_risk_immediate", "notify_enabled", "accuracy_optin",
              "feedback_tuning_optin", "retention_auto")
_INT_RANGES: dict[str, tuple[int, int]] = {
    "alert_debounce_frames": (1, 10),
    "workers_default": (1, 32),
    "retention_days": (1, 365),
}
_FLOAT_RANGES: dict[str, tuple[float, float]] = {
    "max_cost_usd_per_execution": (0.0, 100.0),
}
_TRUE_STRINGS = {"true", "1", "yes", "on"}
_FALSE_STRINGS = {"false", "0", "no", "off"}
_INT_RE = re.compile(r"^[+-]?\d+$")
_WEBHOOK_MAX_LEN = 2048
_POLICY_MAX_LEN = 64

HUMAN_REVIEW_REQUIRED = "human_review_required"
RECORD_ONLY = "record_only"


class PreferenceError(ValueError):
    """Invalid preference value / unreadable preferences file."""


class UnknownPreferenceError(PreferenceError, KeyError):
    """未知偏好项：既是 PreferenceError（HTTP 层可按 400 处理），也兼容旧的 KeyError 捕获。"""


# --------------------------------------------------------------------------- mutation lock
_MUTATION_LOCKS_GUARD = threading.Lock()
_MUTATION_LOCKS: dict[str, threading.RLock] = {}
_PROCESS_LOCK_TIMEOUT_S = 10.0


def _mutation_key(path: Any) -> str:
    return os.path.normcase(os.path.abspath(str(_resolve_path(path))))


def _thread_lock_for(target: Path) -> threading.RLock:
    key = _mutation_key(target)
    with _MUTATION_LOCKS_GUARD:
        lock = _MUTATION_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _MUTATION_LOCKS[key] = lock
        return lock


def _process_lock_path(target: Path) -> Path:
    digest = hashlib.sha256(_mutation_key(target).encode("utf-8", "surrogatepass")).hexdigest()[:24]
    return Path(tempfile.gettempdir()) / f"labscope-preferences-{digest}.lock"


@contextmanager
def _mutation_lock(path: Any = None):
    """Serialize load-modify-save for one preferences file across threads and processes."""
    target = _resolve_path(path)
    with _thread_lock_for(target):
        fd = os.open(str(_process_lock_path(target)), os.O_CREAT | os.O_RDWR, 0o600)
        locked = False
        try:
            if os.name == "nt":
                import msvcrt  # noqa: PLC0415 - Windows-only

                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"\0")
                deadline = time.monotonic() + _PROCESS_LOCK_TIMEOUT_S
                while True:
                    try:
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                        locked = True
                        break
                    except OSError:
                        if time.monotonic() >= deadline:
                            raise PreferenceError("preferences 文件正被另一个进程修改，请稍后重试")
                        time.sleep(0.02)
            else:
                import fcntl  # noqa: PLC0415 - POSIX-only

                fcntl.flock(fd, fcntl.LOCK_EX)
                locked = True
            yield
        finally:
            if locked:
                try:
                    if os.name == "nt":
                        import msvcrt  # noqa: PLC0415

                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl  # noqa: PLC0415

                        fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
            os.close(fd)


# --------------------------------------------------------------------------- helpers
def default_path() -> Path:
    return DEFAULT_PATH


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _resolve_path(path: Any = None) -> Path:
    return Path(path) if path is not None else DEFAULT_PATH


def _as_bool(value: Any, key: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        low = value.strip().lower()
        if low in _TRUE_STRINGS:
            return True
        if low in _FALSE_STRINGS:
            return False
    raise PreferenceError(f"{key}: 必须是布尔值 true/false（收到 {value!r}）")


def _as_int(value: Any, key: str) -> int:
    if isinstance(value, bool):
        raise PreferenceError(f"{key}: 必须是整数（不能是布尔值）")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise PreferenceError(f"{key}: 必须是整数（收到 {value!r}）")
    if isinstance(value, str) and _INT_RE.match(value.strip()):
        return int(value.strip())
    raise PreferenceError(f"{key}: 必须是整数（收到 {value!r}）")


def _as_float(value: Any, key: str) -> float:
    if isinstance(value, bool):
        raise PreferenceError(f"{key}: 必须是数字（不能是布尔值）")
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError as exc:
            raise PreferenceError(f"{key}: 必须是数字（收到 {value!r}）") from exc
    else:
        raise PreferenceError(f"{key}: 必须是数字（收到 {value!r}）")
    if not math.isfinite(number):
        raise PreferenceError(f"{key}: 必须是有限数字（收到 {value!r}）")
    return number


def _as_webhook(value: Any, key: str = "notify_webhook") -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise PreferenceError(f"{key}: 必须是字符串 URL")
    text = value.strip()
    if not text:
        return ""
    if len(text) > _WEBHOOK_MAX_LEN:
        raise PreferenceError(f"{key}: URL 太长（>{_WEBHOOK_MAX_LEN} 字符）")
    if any(ord(ch) < 33 or ch.isspace() for ch in text):
        raise PreferenceError(f"{key}: URL 不能包含空白或控制字符")
    try:
        parsed = urlparse(text)
    except ValueError as exc:
        raise PreferenceError(f"{key}: 不是合法 URL（{exc}）") from exc
    if parsed.scheme.lower() not in ("http", "https"):
        raise PreferenceError(f"{key}: 只支持 http/https 的 webhook URL")
    if not parsed.netloc:
        raise PreferenceError(f"{key}: URL 缺少主机名")
    return text


def _as_policy(value: Any, key: str = "model_policy") -> str:
    if not isinstance(value, str):
        raise PreferenceError(f"{key}: 必须是字符串")
    text = value.strip()
    if not text:
        raise PreferenceError(f"{key}: 不能为空")
    if len(text) > _POLICY_MAX_LEN:
        raise PreferenceError(f"{key}: 最长 {_POLICY_MAX_LEN} 字符")
    if any(ord(ch) < 32 or ch.isspace() for ch in text):
        raise PreferenceError(f"{key}: 不能包含空白或控制字符")
    return text


def _validate_field(key: str, value: Any) -> Any:
    if key in _BOOL_KEYS:
        return _as_bool(value, key)
    if key in _INT_RANGES:
        low, high = _INT_RANGES[key]
        number = _as_int(value, key)
        if not low <= number <= high:
            raise PreferenceError(f"{key}: 必须在 {low}-{high} 之间（收到 {number}）")
        return number
    if key in _FLOAT_RANGES:
        low, high = _FLOAT_RANGES[key]
        number = _as_float(value, key)
        if not low <= number <= high:
            raise PreferenceError(f"{key}: 必须在 {low:g}-{high:g} 之间（收到 {number:g}）")
        return number
    if key == "notify_webhook":
        return _as_webhook(value, key)
    if key == "model_policy":
        return _as_policy(value, key)
    raise PreferenceError(f"未知偏好项：{key}")


def validate(prefs: Any, *, partial: bool = False) -> dict[str, Any]:
    """Return a normalized copy of ``prefs``; raise :class:`PreferenceError`.

    ``partial=True`` validates only keys that are present.  In full mode
    missing keys are filled from :data:`DEFAULTS` and unknown keys are ignored.
    """
    if not isinstance(prefs, Mapping):
        raise PreferenceError("preferences 必须是一个 dict")
    out: dict[str, Any] = {}
    for key in PREF_KEYS:
        if key not in prefs:
            if not partial:
                out[key] = copy.deepcopy(DEFAULTS[key])
            continue
        out[key] = _validate_field(key, prefs[key])
    return out


# --------------------------------------------------------------------------- file I/O
def _read_document(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise PreferenceError(f"preferences 文件不存在：{path}") from exc
    except OSError as exc:
        raise PreferenceError(f"preferences 文件读取失败：{path}（{type(exc).__name__}）") from exc
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PreferenceError(f"preferences 不是合法 JSON：{path}（{exc.msg}，行 {exc.lineno}）") from exc
    if not isinstance(doc, dict):
        raise PreferenceError(f"preferences 顶层必须是 JSON 对象：{path}")
    return doc


def _document_to_prefs(doc: Mapping[str, Any], warnings: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in PREF_KEYS:
        if key not in doc:
            out[key] = copy.deepcopy(DEFAULTS[key])
            warnings.append(f"缺少 {key}，使用默认值 {DEFAULTS[key]!r}")
            continue
        try:
            out[key] = _validate_field(key, doc[key])
        except PreferenceError as exc:
            out[key] = copy.deepcopy(DEFAULTS[key])
            warnings.append(f"{exc}；改用默认值 {DEFAULTS[key]!r}")
    return out


def load_with_warnings(path: Any = None) -> tuple[dict[str, Any], list[str]]:
    """Read preferences, repairing invalid fields to defaults and listing them."""
    target = _resolve_path(path)
    warnings: list[str] = []
    if not target.exists():
        warnings.append(f"preferences 文件不存在（{target.name}），使用内置默认值")
        return copy.deepcopy(DEFAULTS), warnings
    try:
        doc = _read_document(target)
    except PreferenceError as exc:
        warnings.append(f"{exc}；使用内置默认值")
        return copy.deepcopy(DEFAULTS), warnings
    return _document_to_prefs(doc, warnings), warnings


def load(path: Any = None, *, strict: bool = False) -> dict[str, Any]:
    """Load preferences.  Non-strict mode repairs invalid/missing fields."""
    target = _resolve_path(path)
    if strict:
        doc = _read_document(target)
        warnings: list[str] = []
        prefs = _document_to_prefs(doc, warnings)
        if warnings:
            raise PreferenceError("；".join(warnings))
        return prefs
    prefs, _warnings = load_with_warnings(target)
    return prefs


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    finally:
        try:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
        except OSError:
            pass


def save(prefs: Mapping[str, Any], path: Any = None) -> dict[str, Any]:
    """Validate and atomically persist preferences; previous file kept as ``.bak``."""
    normalized = validate(prefs)
    target = _resolve_path(path)

    extras: dict[str, Any] = {}
    if target.exists():
        try:
            old_doc = _read_document(target)
            extras = {k: v for k, v in old_doc.items() if k not in PREF_KEYS}
        except PreferenceError:
            extras = {}  # corrupt old file is still backed up below; don't die on metadata

    doc: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "updated_at": _now_iso()}
    doc.update({key: normalized[key] for key in PREF_KEYS})
    for key, value in extras.items():
        doc.setdefault(key, value)
    text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"

    if target.exists():
        try:
            backup = target.with_name(target.name + ".bak")
            _write_atomic(backup, target.read_text(encoding="utf-8"))
        except OSError:
            pass  # backup is best-effort; the atomic write below is the real commit
    _write_atomic(target, text)
    return normalized


def get(key: str, default: Any = None, path: Any = None) -> Any:
    if key not in DEFAULTS:
        raise UnknownPreferenceError(f"未知偏好项：{key}")
    prefs = load(path)
    return prefs.get(key, default)


def set(key: str, value: Any, path: Any = None) -> dict[str, Any]:  # noqa: A001 - documented API name
    if key not in DEFAULTS:
        raise UnknownPreferenceError(f"未知偏好项：{key}")
    target = _resolve_path(path)
    with _mutation_lock(target):
        current = load(target)
        current[key] = value
        return save(current, target)


def update(patch: Mapping[str, Any], path: Any = None) -> dict[str, Any]:
    """Validate and save several changed fields at once; unknown keys rejected."""
    if not isinstance(patch, Mapping):
        raise PreferenceError("patch 必须是 dict")
    unknown = [str(key) for key in patch if key not in DEFAULTS]
    if unknown:
        raise UnknownPreferenceError(f"未知偏好项：{', '.join(unknown)}")
    target = _resolve_path(path)
    with _mutation_lock(target):
        current = load(target)
        current.update(dict(patch))
        return save(current, target)


def reset_defaults(path: Any = None) -> dict[str, Any]:
    target = _resolve_path(path)
    with _mutation_lock(target):
        return save(copy.deepcopy(DEFAULTS), target)


# --------------------------------------------------------------------------- gate helpers
def _gate_enabled(prefs: Any) -> bool:
    """Fail-safe: only an explicit boolean False disables human review."""
    if prefs is None or not isinstance(prefs, Mapping):
        return True
    return prefs.get("human_review_enabled", True) is not False


def effective_debounce_frames(prefs: Any = None, *, high_risk: bool = False) -> int:
    """Frames a track must stay auto_candidate before an alert candidate fires.

    High-risk frames use 1 frame when ``high_risk_immediate`` is true.  Invalid
    or missing prefs fall back to the defaults (2 frames, immediate off).
    """
    frames = DEFAULTS["alert_debounce_frames"]
    immediate = False
    if isinstance(prefs, Mapping):
        try:
            frames = _validate_field("alert_debounce_frames", prefs.get("alert_debounce_frames", frames))
        except PreferenceError:
            frames = DEFAULTS["alert_debounce_frames"]
        immediate = prefs.get("high_risk_immediate") is True
    if high_risk and immediate:
        return 1
    return int(frames)


def apply_human_review_gate(decision: Mapping[str, Any], prefs: Any = None) -> dict[str, Any]:
    """Apply the ``human_review_enabled`` preference to a frame decision.

    Returns a deep copy; the input is never mutated.  See the module docstring
    for the rule: with review disabled, ``human_review_required`` frames become
    ``record_only`` (recorded for audit, no human queue, no alert, never
    auto-promoted to ``auto_candidate``).  ``human_review_gate`` records what
    happened; ``original_alert_candidate`` keeps any cleared alert payload.
    """
    if not isinstance(decision, Mapping):
        raise TypeError("decision 必须是 mapping（dict）")
    out = copy.deepcopy(dict(decision))
    original = out.get("frame_decision")
    if original is None:
        original = out.get("decision")
    if original is None:
        original = out.get("route")
    enabled = _gate_enabled(prefs)
    human_required = original == HUMAN_REVIEW_REQUIRED or out.get("human_review_required") is True

    gate: dict[str, Any] = {
        "enabled": enabled,
        "applied": False,
        "original_decision": original,
        "effective_decision": original,
        "rule": "",
    }
    if enabled:
        gate["rule"] = "human_review_enabled_unchanged"
        out["human_review_gate"] = gate
        return out
    if not human_required:
        gate["rule"] = "not_human_review_required_unchanged"
        out["human_review_gate"] = gate
        return out

    route_keys = [key for key in ("frame_decision", "decision", "route") if key in out]
    if not route_keys:
        route_keys = ["frame_decision"]
    for key in route_keys:
        out[key] = RECORD_ONLY
    if "human_review_required" in out:
        out["human_review_required"] = False
    if "human_review_enqueued" in out:
        out["human_review_enqueued"] = False
    if "human_review_queue_id" in out:
        out["human_review_queue_id"] = None

    prior_alert = out.get("alert_candidate") if "alert_candidate" in out else None
    if "alert_candidate" in out:
        out["alert_candidate"] = None
    for key in ("alert_candidate_after_debounce", "alert_triggered_this_frame"):
        if key in out:
            out[key] = False

    marker = "human_review_disabled:record_only"
    reasons = out.get("reasons")
    if isinstance(reasons, list):
        if marker not in reasons:
            reasons = list(reasons) + [marker]
        out["reasons"] = reasons
    elif isinstance(reasons, str):
        out["reasons"] = reasons if marker in reasons else (f"{reasons};{marker}" if reasons else marker)
    else:
        out["reasons"] = [marker]

    out["record_only"] = True
    gate.update(
        applied=True,
        effective_decision=RECORD_ONLY,
        rule="human_review_disabled_human_required_to_record_only",
        human_review_required=True,
        promoted_to_auto_candidate=False,
    )
    if prior_alert is not None:
        gate["original_alert_candidate"] = prior_alert
    out["human_review_gate"] = gate
    return out


__all__ = [
    "DEFAULTS",
    "PREF_KEYS",
    "SCHEMA_VERSION",
    "PreferenceError",
    "UnknownPreferenceError",
    "HUMAN_REVIEW_REQUIRED",
    "RECORD_ONLY",
    "default_path",
    "load",
    "load_with_warnings",
    "save",
    "validate",
    "get",
    "set",
    "update",
    "reset_defaults",
    "apply_human_review_gate",
    "effective_debounce_frames",
]
