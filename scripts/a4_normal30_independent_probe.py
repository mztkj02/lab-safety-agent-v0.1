#!/usr/bin/env python3
"""A4 independent-vision normal30 probe (non-blind dev only, Command Code).

Docs / boundaries (read before using numbers):
- Runs the SAME B1f prompt as scripts/prompt_ab_compact_bb_evidence_f_pilot.py on the 30
  user-confirmed-normal dev frames listed in reports/risk_parallel/normal30_secondopinion_labels.csv.
- Provider/model: Command Code relay `deepseek/deepseek-v4.1-flash`, image data_uri,
  User-Agent python-requests/2.34.2 (Cloudflare otherwise 1010), temperature 0,
  response_format json_object, NO max_tokens, timeout 180 s, direct no-proxy opener.
- API key: Windows User env COMMANDCODE_API_KEY (process env takes precedence if set);
  read only in memory, never printed, never written to any output/log.
- Non-blind dev probe only. NOT blind_v1/v2, NOT acceptance/accuracy/FPR evidence.
  No default/rule/weight/source changes. No git commit/push.
- Budget: 30 logical calls, at most 45 HTTP attempts. Pilot 5 frames first; only if the
  pilot gate passes does --stage full continue with the remaining 25.
  Stop rules: >=5 failed frames, >=3 consecutive failed frames, >=6 HTTP 429 attempts,
  >=3 consecutive logical calls ending in 429, or HTTP/logical budget exhaustion.
- Each guard result is replayed through fact_candidate_gateway.gate_fact_candidates with
  cfg {"enabled": True} as a SHADOW replay only (default cfg stays disabled; no source edit).
  The gateway must emit confirmed_findings=0 / confirmed_emitted=false.
- Staged/resumable: `--stage pilot` (5 frames), `--stage full` (rest; gate enforced),
  `--stage report` (zero API, rebuild JSON/MD from saved state).
  Raw responses + HTTP log + state + run log live under
  reports/fusion/a4_normal30_independent_probe_work/ and never contain the key.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import math
import mimetypes
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SRC = ROOT / "src"
for _p in (SCRIPTS, SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from prompt_ab_compact_bb_evidence_f_pilot import PROMPT_B1F, RISK_TYPES  # noqa: E402
from facts_v2_guard import guard_facts_response  # noqa: E402
from fact_candidate_gateway import gate_fact_candidates  # noqa: E402

LABELS_CSV = ROOT / "reports" / "risk_parallel" / "normal30_secondopinion_labels.csv"
FUS = ROOT / "reports" / "fusion"
WORK = FUS / "a4_normal30_independent_probe_work"
OUT_JSON = FUS / "a4_normal30_independent_probe.json"
OUT_MD = FUS / "a4_normal30_independent_probe.md"
PRIOR_DEV_JSON = FUS / "a4_independent_vision_dev_probe.json"

BASE_URL = "https://api.commandcode.ai/provider/v1"
ENDPOINT = BASE_URL.rstrip("/") + "/chat/completions"
MODEL = "deepseek/deepseek-v4.1-flash"
PROVIDER = "commandcode"
USER_AGENT = "python-requests/2.34.2"
TIMEOUT_S = 180
LOGICAL_BUDGET = 30
HTTP_BUDGET = 45
MAX_RETRIES = 2  # extra retries on 429/5xx/network errors (=> up to 3 attempts normally)
RETRY_BACKOFF_S = (2.0, 8.0)
MAX_RETRY_AFTER_S = 20.0
MAX_FAILED_FRAMES = 5
MAX_CONSEC_FAILED = 3
MAX_429_ATTEMPTS = 6
MAX_CONSEC_429_FRAMES = 3
PILOT_IDS = ["commons_006", "commons_016", "commons_021", "commons_042", "commons_005"]
PRIOR_SUBSET_IDS = ["commons_006", "commons_016", "commons_021", "commons_042"]
MILESTONES = {5, 10, 15, 20, 25, 30}
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
PROMPT_SHA16 = hashlib.sha256(PROMPT_B1F.encode("utf-8")).hexdigest()[:16]
STATE_SCHEMA = "a4-normal30-independent-probe-state-v1"
OUT_SCHEMA = "a4-normal30-independent-probe-v1"
CLASS_STATES = ["candidate_objects", "checked_not_found", "unable_to_check", "missing"]


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _jsonable(obj):
    """Round-trip to plain JSON types (guard returns defaultdict)."""
    return json.loads(json.dumps(obj, ensure_ascii=False))


def _write_json(path: Path, obj):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _sanitize(text, api_key=""):
    text = str(text or "")
    if api_key:
        text = text.replace(api_key, "[REDACTED]")
    text = re.sub(r"(?i)Bearer\s+\S+", "Bearer [REDACTED]", text)
    text = re.sub(r"sk-[A-Za-z0-9_\-]{8,}", "[REDACTED]", text)
    return text


def load_api_key():
    """Return (key, source). Never print/store the value."""
    val = os.environ.get("COMMANDCODE_API_KEY")
    if isinstance(val, str) and val.strip():
        return val.strip(), "process_env"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as h:
            raw, typ = winreg.QueryValueEx(h, "COMMANDCODE_API_KEY")
        if isinstance(raw, str) and raw.strip():
            if typ == winreg.REG_EXPAND_SZ:
                raw = os.path.expandvars(raw)
            return raw.strip(), "windows_user_env_registry"
        return "", "missing_empty"
    except Exception as exc:  # noqa: BLE001
        return "", f"missing:{type(exc).__name__}"


def backend_masked(key_source: str):
    return {
        "provider": PROVIDER,
        "base_url": BASE_URL,
        "endpoint": ENDPOINT,
        "model": MODEL,
        "user_agent": USER_AGENT,
        "image_format": "data_uri",
        "api_key_env": "COMMANDCODE_API_KEY",
        "key_source": key_source,
        "key_present": bool(key_source) and not str(key_source).startswith("missing"),
        "key_written_to_disk": False,
        "key_printed": False,
    }


def build_config(key_source: str):
    return {
        "provider": PROVIDER,
        "base_url": BASE_URL,
        "endpoint": ENDPOINT,
        "model": MODEL,
        "image_format": "data_uri",
        "user_agent": USER_AGENT,
        "temperature": 0,
        "response_format": "json_object",
        "max_tokens_sent": False,
        "timeout_s": TIMEOUT_S,
        "direct_no_proxy_opener": True,
        "logical_budget": LOGICAL_BUDGET,
        "http_budget": HTTP_BUDGET,
        "max_retries_429_5xx_network": MAX_RETRIES,
        "retry_backoff_s": list(RETRY_BACKOFF_S),
        "max_retry_after_s": MAX_RETRY_AFTER_S,
        "downgrade_response_format_on_http400": True,
        "stop_rules": {
            "max_failed_frames": MAX_FAILED_FRAMES,
            "max_consecutive_failed_frames": MAX_CONSEC_FAILED,
            "max_http_429_attempts": MAX_429_ATTEMPTS,
            "max_consecutive_exhausted_429_frames": MAX_CONSEC_429_FRAMES,
        },
        "pilot_ids": PILOT_IDS,
        "pilot_gate": "5/5 HTTP 200 + strict JSON parse + guard status ok + no truncation",
        "gateway_cfg": {"enabled": True, "a4_enabled": True, "a4_candidate_union": False},
        "gateway_second_guard_result": None,
        "gateway_note": "shadow replay only; DEFAULT_CFG stays enabled=false; no source/default/rule/weight changes",
        "key_source": key_source,
    }


def load_labels():
    rows = list(csv.DictReader(LABELS_CSV.open(encoding="utf-8-sig", newline="")))
    assert len(rows) == 30, f"expected 30 label rows, got {len(rows)}"
    ids = [r["sample_id"] for r in rows]
    assert len(set(ids)) == 30, "duplicate sample_id in labels"
    for r in rows:
        assert r.get("sample_id") and r.get("file_path"), f"bad label row: {r}"
    for sid in PILOT_IDS:
        assert sid in ids, f"pilot id missing from labels: {sid}"
    return rows, {r["sample_id"]: r for r in rows}


def new_state(key_source: str, csv_ids):
    return {
        "schema": STATE_SCHEMA,
        "created_at": utcnow(),
        "updated_at": utcnow(),
        "prompt_chars": len(PROMPT_B1F),
        "prompt_sha256_16": PROMPT_SHA16,
        "backend_masked": backend_masked(key_source),
        "config": build_config(key_source),
        "pilot_ids": list(PILOT_IDS),
        "csv_ids": list(csv_ids),
        "execution_order_all": list(PILOT_IDS) + [s for s in csv_ids if s not in PILOT_IDS],
        "samples": {},
        "http_log": [],
        "pilot_gate": None,
        "run": {
            "started_at": None,
            "finished_at": None,
            "last_stage": None,
            "stopped": False,
            "stopped_reason": None,
            "stages": [],
        },
    }


def append_log(text: str, log_path: Path):
    line = f"{utcnow()} {text}"
    print(line, flush=True)
    try:
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except Exception:  # noqa: BLE001
        pass


def extract_parse(raw: str):
    try:
        return json.loads(raw)
    except Exception:  # noqa: BLE001
        t = str(raw or "").strip()
        if t.startswith("```"):
            t = t.split("\n", 1)[1].rsplit("```", 1)[0] if "\n" in t else t
        try:
            return json.loads(t)
        except Exception:  # noqa: BLE001
            return None


def _strict(raw) -> bool:
    try:
        json.loads(raw)
        return True
    except Exception:  # noqa: BLE001
        return False


def _count(values):
    return dict(Counter(str(v) for v in values))


def _ordered_counts(values, keys):
    c = Counter(str(v) for v in values)
    return {k: int(c.get(k, 0)) for k in keys}


def _stats(values):
    vals = sorted(float(v) for v in values if isinstance(v, (int, float)) and not isinstance(v, bool))
    if not vals:
        return {"n": 0, "mean": None, "median": None, "min": None, "max": None, "p95": None, "upper_median": None}
    n = len(vals)
    return {
        "n": n,
        "mean": round(sum(vals) / n, 1),
        "median": round(statistics.median(vals), 1),
        "min": round(vals[0], 1),
        "max": round(vals[-1], 1),
        "p95": round(vals[max(0, math.ceil(0.95 * n) - 1)], 1),
        "upper_median": round(vals[n // 2], 1),
    }


def _retry_delay(headers, retry_idx: int) -> float:
    try:
        ra = headers.get("Retry-After") if headers is not None else None
        if ra is not None:
            sec = float(str(ra).strip())
            if sec >= 0:
                return min(MAX_RETRY_AFTER_S, sec)
    except Exception:  # noqa: BLE001
        pass
    return RETRY_BACKOFF_S[min(retry_idx, len(RETRY_BACKOFF_S) - 1)]


def http_call(sample_id, logical_no, image_path: Path, image_bytes: bytes, api_key: str, http_log, log_path: Path):
    """One logical call: POST image data_uri + B1f prompt. No max_tokens ever sent."""
    rec = {
        "tag": sample_id, "logical_no": logical_no, "attempts": 0, "status": None, "error": None,
        "ok": False, "sent_max_tokens": False, "downgraded_response_format": False,
        "retry_waits_s": [], "attempt_statuses": [],
    }
    if len(http_log) >= HTTP_BUDGET:
        rec["error"] = "skipped_http_budget"
        return rec
    mime = mimetypes.guess_type(image_path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "model": MODEL,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": PROMPT_B1F},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
        ]}],
    }
    assert "max_tokens" not in payload
    t0 = time.perf_counter()
    retry_no = 0
    drop_fmt = False
    while True:
        if len(http_log) >= HTTP_BUDGET:
            if not rec["error"]:
                rec["error"] = "http_budget_exhausted"
            break
        send_payload = payload if not drop_fmt else {k: v for k, v in payload.items() if k != "response_format"}
        body = json.dumps(send_payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": USER_AGENT,
        })
        rec["attempts"] += 1
        attempt = {
            "http_no": len(http_log) + 1, "tag": sample_id, "logical_no": logical_no,
            "attempt_no": rec["attempts"], "status": None, "ok": False, "error": None,
            "latency_ms": None, "dropped_response_format": bool(drop_fmt),
            "sent_max_tokens": False,
        }
        at0 = time.perf_counter()
        try:
            with OPENER.open(req, timeout=TIMEOUT_S) as resp:
                status = getattr(resp, "status", 200)
                raw_text = resp.read().decode("utf-8", "replace")
            attempt["latency_ms"] = int((time.perf_counter() - at0) * 1000)
            try:
                data = json.loads(raw_text)
            except Exception as je:  # noqa: BLE001
                err = _sanitize(f"HTTP {status} invalid_json: {type(je).__name__}", api_key)
                attempt.update(status=status, error=err)
                http_log.append(attempt)
                rec["status"] = status
                rec["error"] = err
                rec["attempt_statuses"].append(status)
                break
            choice = (data.get("choices") or [{}])[0] if isinstance(data, dict) else {}
            msg = choice.get("message") or {} if isinstance(choice, dict) else {}
            content = msg.get("content") or ""
            if isinstance(content, list):
                content = "".join(str(p.get("text", "")) if isinstance(p, dict) else str(p) for p in content)
            finish = choice.get("finish_reason") if isinstance(choice, dict) else None
            usage = data.get("usage") or {} if isinstance(data, dict) else {}
            rec.update(ok=True, status=status, content=content, finish_reason=finish, usage=usage)
            attempt.update(status=status, ok=True, content_chars=len(content),
                           finish_reason=finish, usage=usage)
            http_log.append(attempt)
            break
        except urllib.error.HTTPError as err:
            attempt["latency_ms"] = int((time.perf_counter() - at0) * 1000)
            try:
                detail = err.read().decode("utf-8", "ignore")[:300]
            except Exception:  # noqa: BLE001
                detail = ""
            detail = _sanitize(detail, api_key)
            status = err.code
            err_msg = _sanitize(f"HTTP {status}: {detail}", api_key)
            attempt.update(status=status, ok=False, error=err_msg)
            http_log.append(attempt)
            rec["status"] = status
            rec["error"] = err_msg
            rec["attempt_statuses"].append(status)
            if status == 400 and not drop_fmt and "response_format" in payload and len(http_log) < HTTP_BUDGET:
                drop_fmt = True
                rec["downgraded_response_format"] = True
                continue
            if (status == 429 or 500 <= status < 600) and retry_no < MAX_RETRIES and len(http_log) < HTTP_BUDGET:
                wait = _retry_delay(err.headers, retry_no)
                rec["retry_waits_s"].append(round(wait, 2))
                retry_no += 1
                time.sleep(wait)
                continue
            break
        except Exception as err:  # noqa: BLE001
            attempt["latency_ms"] = int((time.perf_counter() - at0) * 1000)
            err_msg = _sanitize(f"{type(err).__name__}: {str(err)[:240]}", api_key)
            attempt.update(error=err_msg)
            http_log.append(attempt)
            rec["error"] = err_msg
            rec["attempt_statuses"].append(None)
            if retry_no < MAX_RETRIES and len(http_log) < HTTP_BUDGET:
                wait = RETRY_BACKOFF_S[min(retry_no, len(RETRY_BACKOFF_S) - 1)]
                rec["retry_waits_s"].append(round(wait, 2))
                retry_no += 1
                time.sleep(wait)
                continue
            break
    rec["elapsed_ms"] = int((time.perf_counter() - t0) * 1000)
    return rec


def make_sample(rec, row, sid, logical_no, started_at, finished_at, img: Path, img_bytes: bytes):
    raw = rec.get("content") or ""
    parsed = extract_parse(raw) if raw else None
    strict = _strict(raw) if raw else False
    parse_ok = isinstance(parsed, dict) and bool(parsed)
    finish = rec.get("finish_reason")
    g = guard_facts_response(raw, finish_reason=(finish or "stop"), risk_types=RISK_TYPES) if raw else \
        guard_facts_response("", finish_reason=(finish or "stop"), risk_types=RISK_TYPES)
    g = _jsonable(g)
    gw = _jsonable(gate_fact_candidates(g, second_guard_result=None, cfg={"enabled": True}))
    cc_full = g.get("class_checks") or {}
    class_checks = {}
    for rt in RISK_TYPES:
        cell = cc_full.get(rt)
        if not isinstance(cell, dict):
            class_checks[rt] = {
                "state": "missing", "object_ids": [], "source_state": "",
                "reason": "class_check_absent", "binding_missing": False,
                "valid_object_ids": [], "dangling_object_ids": [], "weak_evidence": False,
            }
            continue
        class_checks[rt] = {
            "state": cell.get("state") or "missing",
            "object_ids": list(cell.get("object_ids") or []),
            "source_state": cell.get("source_state") or "",
            "reason": cell.get("reason") or "",
            "binding_missing": bool(cell.get("binding_missing", False)),
            "valid_object_ids": list(cell.get("valid_object_ids") or []),
            "dangling_object_ids": list(cell.get("dangling_object_ids") or []),
            "weak_evidence": bool(cell.get("weak_evidence", False)),
        }
    violations = {str(k): int(v) for k, v in (g.get("violations") or {}).items() if int(v or 0)}
    usage = rec.get("usage") or {}
    if not isinstance(usage, dict):
        usage = {}
    details = usage.get("completion_tokens_details") if isinstance(usage.get("completion_tokens_details"), dict) else {}
    reasoning_tokens = int(details.get("reasoning_tokens") or 0) if details else 0
    risk_candidates = list(g.get("risk_candidates") or [])
    finish_l = str(finish or "").strip().lower()
    truncated = finish_l in {"length", "max_tokens", "truncated"} or g.get("status") == "truncated"
    gw_candidates = [{
        "risk_type": c.get("risk_type"), "decision": c.get("decision"),
        "reasons": list(c.get("reasons") or []), "confirmed": c.get("confirmed"),
        "verification_required": c.get("verification_required"),
        "a4_status": c.get("a4_status", ""), "tier_hint": c.get("tier_hint"),
    } for c in (gw.get("candidates") or [])]
    gw_summary = gw.get("summary") or {}
    gw_invariants = gw.get("invariants") or {}
    sample = {
        "sample_id": sid,
        "pilot": sid in PILOT_IDS,
        "logical_no": logical_no,
        "csv_index": None,
        "group": "normal",
        "label_origin": "user_confirmed_normal (normal30_secondopinion_labels.csv split=clean_real_normal)",
        "file_path": row["file_path"].replace("\\", "/"),
        "file_path_source": row["file_path"],
        "file_bytes": len(img_bytes),
        "file_sha256": hashlib.sha256(img_bytes).hexdigest(),
        "label_notes": row.get("notes") or "",
        "started_at": started_at,
        "finished_at": finished_at,
        "http_status": rec.get("status"),
        "http_ok": bool(rec.get("ok")),
        "attempts": int(rec.get("attempts") or 0),
        "attempt_statuses": list(rec.get("attempt_statuses") or []),
        "error": rec.get("error"),
        "elapsed_ms": rec.get("elapsed_ms"),
        "finish_reason": finish,
        "raw_chars": len(raw),
        "raw_sha256_16": hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16] if raw else None,
        "usage": usage,
        "reasoning_tokens": reasoning_tokens,
        "parse_ok": bool(parse_ok),
        "strict_json": bool(strict),
        "truncated": bool(truncated),
        "downgraded_response_format": bool(rec.get("downgraded_response_format", False)),
        "retry_waits_s": list(rec.get("retry_waits_s") or []),
        "guard_status": g.get("status"),
        "guard_reason": g.get("reason"),
        "guard_parse_ok": bool(g.get("parse_ok")),
        "guard_complete": bool(g.get("complete")),
        "guard_accepted": bool(g.get("accepted")),
        "inventory_count": len(g.get("inventory") or []),
        "risk_candidates": risk_candidates,
        "candidate_slot_count": len(risk_candidates),
        "guard_violations": violations,
        "needs_human_review": bool(g.get("needs_human_review")),
        "class_checks": class_checks,
        "class_checks_complete": all(rt in cc_full for rt in RISK_TYPES),
        "class_state_counts": _ordered_counts([class_checks[rt]["state"] for rt in RISK_TYPES], CLASS_STATES),
        "gateway": {
            "enabled": bool(gw.get("enabled")),
            "guard_status": gw.get("guard_status"),
            "decision": gw.get("decision"),
            "candidates": gw_candidates,
            "summary": gw_summary,
            "invariants": gw_invariants,
            "notes": list(gw.get("notes") or []),
        },
        "gateway_decision": gw.get("decision"),
        "gateway_confirmed_findings": int(gw_summary.get("confirmed_findings") or 0),
        "gateway_confirmed_emitted": bool(gw_invariants.get("confirmed_emitted")),
        "gateway_inputs_modified": bool(gw_invariants.get("inputs_modified")),
    }
    sample["frame_ok"] = bool(sample["http_ok"] and sample["parse_ok"] and sample["strict_json"]
                              and sample["guard_status"] == "ok" and not sample["truncated"])
    return sample, {"raw": raw, "parsed": parsed, "guard": g, "gateway": gw}


def frame_ok_map(state):
    return {sid: bool(s.get("frame_ok")) for sid, s in state["samples"].items()}


def compute_pilot_gate(state):
    samples = state["samples"]
    executed = [sid for sid in PILOT_IDS if sid in samples]
    failed = [sid for sid in executed if not samples[sid].get("frame_ok")]
    ok = len(executed) == len(PILOT_IDS) and not failed
    return {
        "ok": bool(ok),
        "criteria": "5/5 pilot frames: HTTP 200 + strict JSON parse + guard status ok + no truncation",
        "required": len(PILOT_IDS),
        "executed": len(executed),
        "http_ok": sum(1 for sid in executed if samples[sid].get("http_ok")),
        "parse_ok": sum(1 for sid in executed if samples[sid].get("parse_ok")),
        "strict_json": sum(1 for sid in executed if samples[sid].get("strict_json")),
        "guard_ok": sum(1 for sid in executed if samples[sid].get("guard_status") == "ok"),
        "truncated": sum(1 for sid in executed if samples[sid].get("truncated")),
        "failed_ids": failed,
        "reason": "ok" if ok else (f"incomplete:{len(executed)}/{len(PILOT_IDS)}" if len(executed) < len(PILOT_IDS)
                                   else "failed:" + ",".join(failed)),
    }


def budget_stop_reason(state):
    n = len(state["samples"])
    h = len(state["http_log"])
    if n >= LOGICAL_BUDGET:
        return f"logical_budget_reached:{n}>={LOGICAL_BUDGET}"
    if h >= HTTP_BUDGET:
        return f"http_budget_exhausted:{h}>={HTTP_BUDGET}"
    return None


def threshold_stop_reason(state):
    samples = state["samples"]
    order = [sid for sid in state["execution_order_all"] if sid in samples]
    failed = [sid for sid in order if not samples[sid].get("frame_ok")]
    consec_failed = 0
    for sid in reversed(order):
        if samples[sid].get("frame_ok"):
            break
        consec_failed += 1
    attempts429 = sum(1 for a in state["http_log"] if a.get("status") == 429)
    consec_429 = 0
    for sid in reversed(order):
        s = samples[sid]
        if str(s.get("http_status")) == "429" and not s.get("http_ok"):
            consec_429 += 1
        else:
            break
    reasons = []
    if len(failed) >= MAX_FAILED_FRAMES:
        reasons.append(f"failed_frames={len(failed)}>={MAX_FAILED_FRAMES}")
    if consec_failed >= MAX_CONSEC_FAILED:
        reasons.append(f"consecutive_failed_frames={consec_failed}>={MAX_CONSEC_FAILED}")
    if attempts429 >= MAX_429_ATTEMPTS:
        reasons.append(f"http_429_attempts={attempts429}>={MAX_429_ATTEMPTS}")
    if consec_429 >= MAX_CONSEC_429_FRAMES:
        reasons.append(f"consecutive_exhausted_429_frames={consec_429}>={MAX_CONSEC_429_FRAMES}")
    return "; ".join(reasons) or None


def save_all(state, raw_dumps, log_path=None):
    state["updated_at"] = utcnow()
    _write_json(WORK / "http_log.json", state["http_log"])
    _write_json(WORK / "raw_responses.json", raw_dumps)
    _write_json(WORK / "state.json", state)


def run_ids(state, raw_dumps, rows_by_id, api_key, ids, stage_label, log_path):
    for sid in ids:
        if sid in state["samples"]:
            continue
        if state["run"].get("stopped"):
            break
        pre = budget_stop_reason(state)
        if pre:
            state["run"]["stopped"] = True
            state["run"]["stopped_reason"] = pre
            append_log(f"[stop] {pre}", log_path)
            break
        row = rows_by_id[sid]
        img = (ROOT / row["file_path"].replace("\\", "/")).resolve()
        if not img.exists():
            # Should not happen (prevalidated); treat as a failed frame without HTTP.
            logical_no = len(state["samples"]) + 1
            started = finished = utcnow()
            rec = {"tag": sid, "attempts": 0, "status": None, "error": "missing_image", "ok": False,
                   "sent_max_tokens": False, "downgraded_response_format": False, "retry_waits_s": [],
                   "attempt_statuses": []}
            sample, dump = make_sample(rec, row, sid, logical_no, started, finished, img, b"")
            sample["csv_index"] = state["csv_ids"].index(sid)
            state["samples"][sid] = sample
            raw_dumps[sid] = {"sample_id": sid, "http_status": None, "finish_reason": None,
                              "received_at": utcnow(), "http_error": "missing_image", **dump}
            save_all(state, raw_dumps)
            append_log(f"[{stage_label} {len(state['samples'])}/{len(state['execution_order_all'])}] {sid} MISSING_IMAGE", log_path)
            continue
        img_bytes = img.read_bytes()
        logical_no = len(state["samples"]) + 1
        started = utcnow()
        rec = http_call(sid, logical_no, img, img_bytes, api_key, state["http_log"], log_path)
        finished = utcnow()
        sample, dump = make_sample(rec, row, sid, logical_no, started, finished, img, img_bytes)
        sample["csv_index"] = state["csv_ids"].index(sid)
        state["samples"][sid] = sample
        raw_dumps[sid] = {
            "sample_id": sid, "http_status": rec.get("status"), "finish_reason": rec.get("finish_reason"),
            "received_at": utcnow(), "http_error": rec.get("error"), **dump,
        }
        n = len(state["samples"])
        total = len(state["execution_order_all"])
        save_all(state, raw_dumps)
        cn = ",".join(sample["risk_candidates"]) or "-"
        gw_cn = ",".join(f"{c['risk_type']}:{c['decision']}" for c in sample["gateway"]["candidates"]) or "-"
        append_log(
            f"[{stage_label} {n}/{total}] {sid} http={sample['http_status']} attempts={sample['attempts']} "
            f"parse={sample['parse_ok']} strict={sample['strict_json']} guard={sample['guard_status']} "
            f"fin={sample['finish_reason']} compl={(sample['usage'] or {}).get('completion_tokens')} "
            f"ms={sample['elapsed_ms']} cands={cn} slots={sample['candidate_slot_count']} "
            f"human={sample['needs_human_review']} viol={sample['guard_violations'] or '{}'} "
            f"gw={sample['gateway_decision']}[{gw_cn}]", log_path)
        if n in MILESTONES:
            ss = list(state["samples"].values())
            cand_frames = sum(1 for s in ss if s["risk_candidates"])
            ok_frames = sum(1 for s in ss if s.get("frame_ok"))
            milestone = {
                "executed": n, "total": total, "http_attempts": len(state["http_log"]),
                "http_429_attempts": sum(1 for a in state["http_log"] if a.get("status") == 429),
                "frame_ok": ok_frames, "parse_ok": sum(1 for s in ss if s["parse_ok"]),
                "candidate_frames": cand_frames, "candidate_slots": sum(s["candidate_slot_count"] for s in ss),
                "needs_human": sum(1 for s in ss if s["needs_human_review"]),
                "gateway_candidate_decisions": dict(Counter(c["decision"] for s in ss for c in s["gateway"]["candidates"])),
            }
            append_log(f"[milestone] {json.dumps(milestone, ensure_ascii=False)}", log_path)
        if n < total:
            post = threshold_stop_reason(state)
            if post:
                state["run"]["stopped"] = True
                state["run"]["stopped_reason"] = post
                append_log(f"[stop] {post}", log_path)
                save_all(state, raw_dumps)
                break


def _stage_begin(state, stage):
    if state["run"].get("started_at") is None:
        state["run"]["started_at"] = utcnow()
    rec = {"stage": stage, "started_at": utcnow(), "finished_at": None,
           "executed_at_start": len(state["samples"]), "executed_at_end": None,
           "stop_reason": None, "pilot_gate_ok": None}
    state["run"]["stages"].append(rec)
    return rec


def _stage_end(state, rec, gate=None):
    rec["finished_at"] = utcnow()
    rec["executed_at_end"] = len(state["samples"])
    rec["stop_reason"] = state["run"].get("stopped_reason") if state["run"].get("stopped") else None
    if gate is not None:
        rec["pilot_gate_ok"] = bool(gate.get("ok"))
    state["run"]["last_stage"] = rec["stage"]
    state["run"]["finished_at"] = utcnow()


def build_output(state, rows, raw_dumps):
    csv_ids = state["csv_ids"]
    smap = state["samples"]
    samples = [smap[sid] for sid in csv_ids if sid in smap]
    exec_ids = [sid for sid in state["execution_order_all"] if sid in smap]
    exec_set = set(csv_ids)
    remaining = [sid for sid in csv_ids if sid not in smap]
    n = len(samples)
    http_log = state["http_log"]
    ok_samples = [s for s in samples if s.get("http_ok")]
    usage_samples = [s for s in samples if (s.get("usage") or {})]
    frame_ok_n = sum(1 for s in samples if s.get("frame_ok"))
    gate = compute_pilot_gate(state)
    stopped_flag = bool(state["run"].get("stopped")) and n < len(csv_ids)
    stopped_reason = state["run"].get("stopped_reason") if stopped_flag else None
    stage = state["run"].get("last_stage")
    if n == len(csv_ids):
        status = "complete_30_of_30" + ("" if frame_ok_n == n else "_with_failed_frames")
    elif stage == "pilot" and gate.get("ok"):
        status = "pilot_complete_gate_ok_awaiting_full"
    elif stopped_flag:
        status = "stopped_partial"
    else:
        status = "incomplete_partial"

    # --- candidates
    cand_samples = [s for s in samples if s["risk_candidates"]]
    cand_frames = len(cand_samples)
    slots = sum(s["candidate_slot_count"] for s in samples)
    type_frame_counts = {rt: sum(1 for s in samples if rt in s["risk_candidates"]) for rt in RISK_TYPES}
    type_slot_counts = {rt: sum(1 for s in samples for x in s["risk_candidates"] if x == rt) for rt in RISK_TYPES}
    bound_refs_by_type = {rt: sum(len(c["object_ids"]) for s in samples
                                  for r2, c in s["class_checks"].items()
                                  if r2 == rt and c["state"] == "candidate_objects") for rt in RISK_TYPES}
    cand_cells = [(s, rt, s["class_checks"][rt]) for s in samples for rt in s["risk_candidates"]]
    weak_slots = sum(1 for _, _, c in cand_cells if c.get("weak_evidence"))
    dangling_slots = sum(1 for _, _, c in cand_cells if c.get("dangling_object_ids"))
    cand_slots_per_frame = _count(len(s["risk_candidates"]) for s in samples)

    # --- class checks (three states + missing for failed frames)
    class_totals = _ordered_counts(
        [s["class_checks"][rt]["state"] for s in samples for rt in RISK_TYPES], CLASS_STATES)
    class_by_type = {rt: _ordered_counts([s["class_checks"][rt]["state"] for s in samples], CLASS_STATES)
                     for rt in RISK_TYPES}
    all_checked = [s["sample_id"] for s in samples
                   if all(s["class_checks"][rt]["state"] == "checked_not_found" for rt in RISK_TYPES)]
    any_unable = [s["sample_id"] for s in samples
                  if any(s["class_checks"][rt]["state"] == "unable_to_check" for rt in RISK_TYPES)]
    any_checked = [s["sample_id"] for s in samples
                   if any(s["class_checks"][rt]["state"] == "checked_not_found" for rt in RISK_TYPES)]
    any_missing = [s["sample_id"] for s in samples
                   if any(s["class_checks"][rt]["state"] == "missing" for rt in RISK_TYPES)]

    # --- violations / guard
    viol_totals = Counter()
    for s in samples:
        for k, v in (s.get("guard_violations") or {}).items():
            viol_totals[str(k)] += int(v or 0)

    # --- tokens / latency
    tok = {k: sum(int((s.get("usage") or {}).get(k) or 0) for s in usage_samples)
           for k in ("prompt_tokens", "completion_tokens", "total_tokens")}
    completion_vals = [int((s.get("usage") or {}).get("completion_tokens") or 0) for s in usage_samples]
    reasoning_total = sum(int(s.get("reasoning_tokens") or 0) for s in samples)
    comp_max_sample = None
    if usage_samples:
        mx = max(int((s.get("usage") or {}).get("completion_tokens") or 0) for s in usage_samples)
        for s in usage_samples:
            if int((s.get("usage") or {}).get("completion_tokens") or 0) == mx:
                comp_max_sample = s["sample_id"]
                break
    tokens_mean = None
    if usage_samples:
        tokens_mean = {k: round(tok[k] / len(usage_samples), 1) for k in tok}

    # --- gateway aggregate
    gw_frames = dict(Counter(s["gateway_decision"] for s in samples))
    gw_cand_decs = dict(Counter(c["decision"] for s in samples for c in s["gateway"]["candidates"]))
    gw_reason_counts = dict(Counter(r for s in samples for c in s["gateway"]["candidates"] for r in c["reasons"]))
    gw_cands_total = sum(len(s["gateway"]["candidates"]) for s in samples)
    gw_conf_sum = sum(int(s.get("gateway_confirmed_findings") or 0) for s in samples)
    gw_conf_emitted_any = any(bool(s.get("gateway_confirmed_emitted")) for s in samples)
    gw_inputs_modified_any = any(bool(s.get("gateway_inputs_modified")) for s in samples)
    gw_any_confirmed_true = any(c.get("confirmed") is True for s in samples for c in s["gateway"]["candidates"])
    gw_second_used_any = any(bool((s["gateway"].get("summary") or {}).get("second_model_used")) for s in samples)
    gw_invariant_zero = bool(gw_conf_sum == 0 and not gw_conf_emitted_any and not gw_any_confirmed_true and not gw_inputs_modified_any)

    http_status_counts = Counter(str(a.get("status")) if a.get("status") is not None else "network_error" for a in http_log)
    http_by_status = {k: int(http_status_counts[k]) for k in sorted(http_status_counts)}
    attempts_with_retry = sum(1 for a in http_log if int(a.get("attempt_no") or 1) > 1)
    downgrade_attempts = sum(1 for a in http_log if a.get("dropped_response_format"))
    logical_with_retry = sum(1 for s in samples if int(s.get("attempts") or 0) > 1)
    attempt_latencies = [a.get("latency_ms") for a in http_log if isinstance(a.get("latency_ms"), (int, float))]

    summary = {
        "normal_frames_labeled": len(rows),
        "normal_frames_evaluated": n,
        "logical_calls": n,
        "logical_budget": LOGICAL_BUDGET,
        "http_attempts": len(http_log),
        "http_budget": HTTP_BUDGET,
        "http_by_status": http_by_status,
        "http_429_attempts": int(sum(1 for a in http_log if a.get("status") == 429)),
        "http_5xx_attempts": int(sum(1 for a in http_log if isinstance(a.get("status"), int) and 500 <= a["status"] < 600)),
        "http_retries_total": attempts_with_retry,
        "http_logical_calls_with_retry": logical_with_retry,
        "http_downgrade_attempts": downgrade_attempts,
        "http_attempt_latency_ms": _stats(attempt_latencies),
        "http_ok_frames": len(ok_samples),
        "frame_ok": frame_ok_n,
        "logical_failed_frames": n - frame_ok_n,
        "parse_ok": sum(1 for s in samples if s.get("parse_ok")),
        "strict_json": sum(1 for s in samples if s.get("strict_json")),
        "parse_failures": n - sum(1 for s in samples if s.get("parse_ok")),
        "truncated": sum(1 for s in samples if s.get("truncated")),
        "truncated_ids": [s["sample_id"] for s in samples if s.get("truncated")],
        "guard_status_counts": _count(s.get("guard_status") for s in samples),
        "guard_reason_counts": _count(s.get("guard_reason") for s in samples),
        "guard_ok_frames": sum(1 for s in samples if s.get("guard_status") == "ok"),
        "needs_human": sum(1 for s in samples if s.get("needs_human_review")),
        "needs_human_sample_ids": [s["sample_id"] for s in samples if s.get("needs_human_review")],
        "violation_totals": dict(sorted(viol_totals.items())),
        "samples_with_violations": sum(1 for s in samples if s.get("guard_violations")),
        "violation_sample_ids": [s["sample_id"] for s in samples if s.get("guard_violations")],
        "completion_max": max(completion_vals) if completion_vals else None,
        "completion_max_sample_id": comp_max_sample,
        "completion_min": min(completion_vals) if completion_vals else None,
        "completion_mean": round(sum(completion_vals) / len(completion_vals), 1) if completion_vals else None,
        "usage_frames": len(usage_samples),
        "tokens": tok,
        "tokens_per_usage_frame_mean": tokens_mean,
        "reasoning_tokens_total": reasoning_total,
        "reasoning_share_of_completion": (round(reasoning_total / tok["completion_tokens"], 4)
                                          if tok["completion_tokens"] else None),
        "latency_ms": _stats([s.get("elapsed_ms") for s in ok_samples]),
        "latency_ms_all_executed": _stats([s.get("elapsed_ms") for s in samples]),
        "normal_candidate_frames": cand_frames,
        "normal_non_candidate_frames": n - cand_frames,
        "candidate_frame_rate_evaluated": round(cand_frames / n, 4) if n else None,
        "candidate_frames_over_30": f"{cand_frames}/30",
        "candidate_frame_ids": [s["sample_id"] for s in cand_samples],
        "non_candidate_frame_ids": [s["sample_id"] for s in samples if not s["risk_candidates"]],
        "candidate_slot_count": slots,
        "candidate_slots_per_frame": dict(sorted(cand_slots_per_frame.items(), key=lambda kv: int(kv[0]))),
        "candidate_type_frame_counts": type_frame_counts,
        "candidate_type_slot_counts": type_slot_counts,
        "candidate_types_observed": [rt for rt in RISK_TYPES if type_frame_counts[rt] > 0],
        "candidate_bound_object_refs_total": sum(bound_refs_by_type.values()),
        "candidate_slots_weak_evidence": weak_slots,
        "candidate_slots_with_dangling_refs": dangling_slots,
        "class_state_totals": class_totals,
        "class_by_risk_type": class_by_type,
        "class_bound_object_refs_by_type": bound_refs_by_type,
        "class_bound_object_refs_total": sum(bound_refs_by_type.values()),
        "all_checked_not_found_frames": len(all_checked),
        "all_checked_not_found_ids": all_checked,
        "any_unable_to_check_frames": len(any_unable),
        "any_unable_to_check_ids": any_unable,
        "any_checked_not_found_frames": len(any_checked),
        "frames_with_missing_class_checks": len(any_missing),
        "frames_with_missing_class_checks_ids": any_missing,
        "gateway_shadow_only": True,
        "gateway_cfg": {"enabled": True, "a4_enabled": True, "a4_candidate_union": False, "second_guard_result": None},
        "gateway_frame_decision_counts": gw_frames,
        "gateway_candidate_decision_counts": gw_cand_decs,
        "gateway_candidates_total": gw_cands_total,
        "gateway_candidate_reason_counts": gw_reason_counts,
        "gateway_confirmed_findings_total": gw_conf_sum,
        "gateway_confirmed_findings_max": max([int(s.get("gateway_confirmed_findings") or 0) for s in samples], default=0),
        "gateway_confirmed_findings_nonzero_frames": [s["sample_id"] for s in samples if int(s.get("gateway_confirmed_findings") or 0) != 0],
        "gateway_confirmed_emitted_any": gw_conf_emitted_any,
        "gateway_inputs_modified_any": gw_inputs_modified_any,
        "gateway_any_candidate_confirmed_true": gw_any_confirmed_true,
        "gateway_second_model_used_any": gw_second_used_any,
        "gateway_invariant_confirmed_zero": gw_invariant_zero,
        "pilot_gate": gate,
    }

    # --- vs prior dev probe subset
    prior = json.loads(PRIOR_DEV_JSON.read_text(encoding="utf-8")) if PRIOR_DEV_JSON.exists() else {}
    prior_by = {s.get("sample_id"): s for s in (prior.get("samples") or [])}
    cmp_rows = []
    for sid in PRIOR_SUBSET_IDS:
        new = smap.get(sid)
        p = prior_by.get(sid)
        if new is None or p is None:
            cmp_rows.append({"sample_id": sid, "available": False, "prior_available": p is not None,
                             "current_available": new is not None})
            continue
        pc = list(p.get("risk_candidates") or [])
        nc = list(new.get("risk_candidates") or [])
        pguard = p.get("guard") or {}
        pcc = pguard.get("class_checks") or {}
        ncc = new.get("class_checks") or {}
        pstates = {rt: ((pcc.get(rt) or {}).get("state") or "missing") for rt in RISK_TYPES}
        nstates = {rt: ((ncc.get(rt) or {}).get("state") or "missing") for rt in RISK_TYPES}
        pids = {rt: list((pcc.get(rt) or {}).get("object_ids") or []) for rt in RISK_TYPES}
        nids = {rt: list((ncc.get(rt) or {}).get("object_ids") or []) for rt in RISK_TYPES}
        state_changed = [rt for rt in RISK_TYPES if pstates[rt] != nstates[rt]]
        binding_changed = [rt for rt in RISK_TYPES if pstates[rt] == nstates[rt] and pids[rt] != nids[rt]]
        pgw = _jsonable(gate_fact_candidates(pguard, second_guard_result=None, cfg={"enabled": True}))
        pgw_map = {c.get("risk_type"): c.get("decision") for c in pgw.get("candidates") or []}
        ngw_map = {c.get("risk_type"): c.get("decision") for c in new["gateway"]["candidates"]}
        cmp_rows.append({
            "sample_id": sid,
            "available": True,
            "prior_candidates": pc,
            "current_candidates": nc,
            "candidate_sets_equal": sorted(pc) == sorted(nc),
            "prior_candidate_slots": len(pc),
            "current_candidate_slots": len(nc),
            "prior_guard_status": p.get("guard_status") or pguard.get("status"),
            "current_guard_status": new.get("guard_status"),
            "prior_guard_reason": p.get("guard_reason") or pguard.get("reason"),
            "current_guard_reason": new.get("guard_reason"),
            "prior_needs_human_review": bool(p.get("needs_human_review")),
            "current_needs_human_review": bool(new.get("needs_human_review")),
            "prior_violations": dict(pguard.get("violations") or {}),
            "current_violations": dict(new.get("guard_violations") or {}),
            "prior_class_states": pstates,
            "current_class_states": nstates,
            "prior_candidate_object_ids": {rt: pids[rt] for rt in RISK_TYPES if pids[rt]},
            "current_candidate_object_ids": {rt: nids[rt] for rt in RISK_TYPES if nids[rt]},
            "class_state_changed_types": state_changed,
            "class_binding_changed_types": binding_changed,
            "prior_gateway_decision": pgw.get("decision"),
            "current_gateway_decision": new["gateway"]["decision"],
            "prior_gateway_candidate_decisions": pgw_map,
            "current_gateway_candidate_decisions": ngw_map,
            "gateway_candidate_decisions_equal": pgw_map == ngw_map,
            "prior_gateway_confirmed_findings": int((pgw.get("summary") or {}).get("confirmed_findings") or 0),
            "prior_gateway_confirmed_emitted": bool((pgw.get("invariants") or {}).get("confirmed_emitted")),
        })
    avail = [r for r in cmp_rows if r.get("available")]
    vs = {
        "prior_file": str(PRIOR_DEV_JSON.relative_to(ROOT)).replace("\\", "/"),
        "comparison_ids": PRIOR_SUBSET_IDS,
        "compared_frames": len(avail),
        "prior_prompt_chars": prior.get("prompt_chars"),
        "prior_prompt_sha256_16": prior.get("prompt_sha256_16"),
        "current_prompt_chars": len(PROMPT_B1F),
        "current_prompt_sha256_16": PROMPT_SHA16,
        "prompt_matches_prior": bool(prior.get("prompt_chars") == len(PROMPT_B1F)
                                     and prior.get("prompt_sha256_16") == PROMPT_SHA16),
        "prior_backend_masked": prior.get("backend_masked"),
        "prior_timeout_s": prior.get("timeout_s"),
        "current_timeout_s": TIMEOUT_S,
        "prior_logical_budget": prior.get("logical_budget"),
        "prior_http_budget": prior.get("http_budget"),
        "prior_dev_run": {"total_samples": len(prior.get("samples") or []),
                          "normal_frames": sum(1 for s in prior.get("samples") or [] if s.get("group") == "normal")},
        "prior_candidate_frames": sum(1 for r in avail if r["prior_candidates"]),
        "current_candidate_frames": sum(1 for r in avail if r["current_candidates"]),
        "prior_candidate_slots": sum(r["prior_candidate_slots"] for r in avail),
        "current_candidate_slots": sum(r["current_candidate_slots"] for r in avail),
        "candidate_sets_equal_frames": sum(1 for r in avail if r["candidate_sets_equal"]),
        "candidate_sets_changed_frames": sum(1 for r in avail if not r["candidate_sets_equal"]),
        "guard_status_changed_frames": sum(1 for r in avail if r["prior_guard_status"] != r["current_guard_status"]),
        "needs_human_changed_frames": sum(1 for r in avail if r["prior_needs_human_review"] != r["current_needs_human_review"]),
        "class_state_cells_compared": len(avail) * len(RISK_TYPES),
        "class_state_cells_changed": sum(len(r["class_state_changed_types"]) for r in avail),
        "class_binding_cells_changed": sum(len(r["class_binding_changed_types"]) for r in avail),
        "gateway_candidate_decisions_equal_frames": sum(1 for r in avail if r["gateway_candidate_decisions_equal"]),
        "prior_gateway_confirmed_findings_total": sum(r["prior_gateway_confirmed_findings"] for r in avail),
        "prior_gateway_confirmed_emitted_any": any(r["prior_gateway_confirmed_emitted"] for r in avail),
        "notes": [
            "Same prompt hash/model/temperature as prior dev probe; prior run used timeout 120s vs current 180s and smaller budgets.",
            "Repeated measurement of the same 4 non-blind normal dev frames; NOT an independent held-out set; temp=0 does not guarantee deterministic relay/model output.",
            "Prior dev probe contained 8 frames (4 source-labelled positive + 4 user-confirmed normal); only the 4 normal frames are compared here.",
            "Prior gateway decisions are recomputed zero-API from the prior stored guard using the same shadow cfg; current gateway is single independent guard, no second model.",
        ],
        "rows": cmp_rows,
    }

    out = {
        "schema": OUT_SCHEMA,
        "generated_at": utcnow(),
        "scope": ("Non-blind dev probe: 30 user-confirmed normal frames (normal30_secondopinion_labels.csv) "
                  "x Command Code deepseek/deepseek-v4.1-flash x same B1f prompt; normal-candidate direction only. "
                  "NOT blind_v1/v2, NOT acceptance, NOT accuracy/FPR evidence."),
        "boundaries": [
            "User-confirmed normal dev frames only; not gold-standard blind test; single temp0 run; no positive frames, no recall estimate.",
            "Normal candidate frames are directional counts of model guard candidates on user-confirmed normal DEV images; not verified false positives and not an FPR/accuracy acceptance result.",
            "Guard checks structural/evidence wording consistency, not pixel truth; gateway only routes candidates and never emits confirmed findings.",
            "Gateway cfg enabled=True is a shadow replay only; defaults, rules, weights and source were not modified. No git commit/push.",
            "B1f prompt imported unchanged from prompt_ab_compact_bb_evidence_f_pilot.py; prompt sha matches prior dev probe.",
        ],
        "backend_masked": backend_masked(state.get("backend_masked", {}).get("key_source", "unknown")),
        "prompt": {
            "source": "scripts/prompt_ab_compact_bb_evidence_f_pilot.py:PROMPT_B1F",
            "chars": len(PROMPT_B1F),
            "sha256_16": PROMPT_SHA16,
            "matches_prior_dev_probe": vs["prompt_matches_prior"],
            "risk_types": RISK_TYPES,
        },
        "config": state["config"],
        "run": {
            "stage": stage,
            "status": status,
            "total": len(csv_ids),
            "executed": n,
            "executed_ids": exec_ids,
            "remaining_ids": remaining,
            "complete_all_30": n == len(csv_ids),
            "pilot_only": bool(stage == "pilot" and n < len(csv_ids) and not stopped_flag),
            "stopped": stopped_flag,
            "stopped_reason": stopped_reason,
            "pilot_ids": PILOT_IDS,
            "pilot_gate": gate,
            "logical_calls": n,
            "logical_budget": LOGICAL_BUDGET,
            "http_attempts": len(http_log),
            "http_budget": HTTP_BUDGET,
            "run_started_at": state["run"].get("started_at"),
            "run_finished_at": state["run"].get("finished_at"),
            "stages": state["run"].get("stages") or [],
        },
        "http_log": http_log,
        "samples": samples,
        "summary": summary,
        "vs_prior_dev_subset": vs,
        "dumps": {
            "raw_responses": str((WORK / "raw_responses.json").relative_to(ROOT)).replace("\\", "/"),
            "http_log": str((WORK / "http_log.json").relative_to(ROOT)).replace("\\", "/"),
            "state": str((WORK / "state.json").relative_to(ROOT)).replace("\\", "/"),
            "run_log": str((WORK / "run.log").relative_to(ROOT)).replace("\\", "/"),
            "executed_sample_dumps": len([sid for sid in exec_ids if sid in raw_dumps]),
            "raw_key_written": False,
        },
    }
    return out


def _fmt_cands(cands):
    return ",".join(cands) if cands else "—"


def _cls_code(cell):
    st = cell.get("state")
    if st == "candidate_objects":
        ids = cell.get("object_ids") or []
        return "C:" + (",".join(ids) if ids else "—")
    if st == "checked_not_found":
        return "N"
    if st == "unable_to_check":
        return "U"
    return "M"


def _fmt_gw_cands(sample, sep="; "):
    return sep.join(f"{c['risk_type']}:{c['decision']}" for c in sample["gateway"]["candidates"]) or "—"


def _fmt_viol(v):
    return ", ".join(f"{k}={val}" for k, val in v.items()) if v else "—"


def build_md(out):
    s = out["summary"]
    run = out["run"]
    cfg = out["config"]
    bm = out["backend_masked"]
    gate = run["pilot_gate"]
    vs = out["vs_prior_dev_subset"]
    samples = out["samples"]
    md = []
    md += [
        "# A4 独立视觉 normal30 扩大评估（Command Code DeepSeek V4.1 Flash，非盲 dev）",
        "",
        f"- 生成时间（UTC）：{out['generated_at']}；schema `{out['schema']}`。",
        "- **边界**：本报告是**非盲 dev** 方向性探针——30 张均为 `normal30_secondopinion_labels.csv` 中**用户确认正常**的 dev 图（split=`clean_real_normal`，用户最终判定 C001-C024 / C025-C048 全部正常）；同一 B1f 提示词，Command Code `deepseek/deepseek-v4.1-flash`，temperature 0，单次运行。",
        "- **不是** blind_v1/blind_v2、**不是**验收/准确率/FPR 结论；无正例帧，不能估计召回/漏报；不改变默认配置/规则/权重/源码；未 git commit/push。",
        "- 报告中的 normal candidate frame 只表示该模型在该批用户确认正常 dev 图上**产生了 guard 候选**，不等于经核实的误报，不能外推为线上 FPR。",
        "",
        "## 1. 运行设置与状态",
        "",
        f"- 后端：provider `{bm['provider']}`，base_url `{bm['base_url']}`，model `{bm['model']}`，image `{bm['image_format']}`，User-Agent `{bm['user_agent']}`。",
        f"- 请求：temperature `{cfg['temperature']}`，response_format `{cfg['response_format']}`，**不发 max_tokens**（`max_tokens_sent={cfg['max_tokens_sent']}`），timeout {cfg['timeout_s']}s，直连无代理 opener。",
        f"- 重试：仅 429/5xx/网络错误最多额外 {cfg['max_retries_429_5xx_network']} 次（backoff {cfg['retry_backoff_s']}s，Retry-After 上限 {cfg['max_retry_after_s']}s）；HTTP400 允许一次 response_format 降级；预算 {cfg['logical_budget']} 逻辑调用 / {cfg['http_budget']} HTTP。",
        f"- 提示词：`{out['prompt']['source']}`，{out['prompt']['chars']} 字，sha256_16 `{out['prompt']['sha256_16']}`，与 prior dev probe 一致 = **{out['prompt']['matches_prior_dev_probe']}**；7 类 risk_types：{', '.join(out['prompt']['risk_types'])}。",
        f"- 凭据：来自 `{bm['api_key_env']}`（Windows 用户环境变量，source=`{bm['key_source']}`），仅内存读取，未打印、未落盘（`key_present={bm['key_present']}`，`key_written_to_disk=False`）。",
        f"- 网关：`{json.dumps(s['gateway_cfg'], ensure_ascii=False)}`，second_guard_result=None；**仅 shadow 回放**，`DEFAULT_CFG.enabled=false` 保持不变；不修改 gateway/guard/策略。",
        f"- **运行状态**：`{run['status']}`；已执行 **{run['executed']}/{run['total']}** 帧；HTTP 尝试 **{run['http_attempts']}/{run['http_budget']}**；剩余 {len(run['remaining_ids'])} 帧{('（' + ', '.join(run['remaining_ids']) + '）') if run['remaining_ids'] else ''}。",
        f"- pilot 门槛：`ok={gate['ok']}`（{gate['criteria']}）；本轮 pilot 已执行 {gate['executed']}/{gate['required']}，HTTP ok {gate['http_ok']}、parse_ok {gate['parse_ok']}、strict_json {gate['strict_json']}、guard_ok {gate['guard_ok']}、truncated {gate['truncated']}；failed={gate['failed_ids'] or '—'}；reason=`{gate['reason']}`。",
        f"- 停止状态：`stopped={run['stopped']}`；`stopped_reason={run['stopped_reason']}`。停止规则：失败帧≥{cfg['stop_rules']['max_failed_frames']}、连续失败≥{cfg['stop_rules']['max_consecutive_failed_frames']}、HTTP 429 尝试≥{cfg['stop_rules']['max_http_429_attempts']}、连续以 429 结束的帧≥{cfg['stop_rules']['max_consecutive_exhausted_429_frames']}，或预算耗尽。",
    ]
    if run["pilot_only"]:
        md += ["- 说明：当前为 **pilot 阶段报告**（pilot 门槛已通过，剩余 25 帧待 `--stage full` 续跑）；以下全部指标分母为已执行帧数，不代表最终 30 帧结果。"]
    elif run["stopped"]:
        md += [f"- **部分报告**：运行因 `{run['stopped_reason']}` 停止；以下指标只覆盖已执行 {run['executed']} 帧，不可外推为全部 30 帧结果。"]
    md += [
        "",
        "## 2. 汇总指标",
        "",
        f"- **normal candidate frames**：**{s['normal_candidate_frames']}/{s['normal_frames_evaluated']}** 已执行帧（占已执行 {s['candidate_frame_rate_evaluated']}；标签总数 30，写作 {s['candidate_frames_over_30']}）；无候选帧 {s['normal_non_candidate_frames']}；候选槽 **{s['candidate_slot_count']}**；每帧候选数分布 `{json.dumps(s['candidate_slots_per_frame'], ensure_ascii=False)}`。",
        f"- 候选类型（帧数）：`{json.dumps(s['candidate_type_frame_counts'], ensure_ascii=False)}`；候选类型（槽数）：`{json.dumps(s['candidate_type_slot_counts'], ensure_ascii=False)}`；出现类型：{', '.join(s['candidate_types_observed']) or '—'}。",
        f"- 候选绑定对象引用总数：{s['candidate_bound_object_refs_total']}；弱证据候选槽 {s['candidate_slots_weak_evidence']}；含悬空对象引用候选槽 {s['candidate_slots_with_dangling_refs']}。",
        f"- **HTTP/解析**：HTTP ok {s['http_ok_frames']}/{s['normal_frames_evaluated']}；HTTP 状态分布 `{json.dumps(s['http_by_status'], ensure_ascii=False)}`；parse_ok **{s['parse_ok']}/{s['normal_frames_evaluated']}**；strict_json {s['strict_json']}；parse_failures {s['parse_failures']}；truncated **{s['truncated']}**；重试 {s['http_retries_total']} 次（{s['http_logical_calls_with_retry']} 个逻辑调用有重试），429 尝试 {s['http_429_attempts']}，5xx 尝试 {s['http_5xx_attempts']}，response_format 降级尝试 {s['http_downgrade_attempts']}。",
        f"- **guard/人审**：guard status `{json.dumps(s['guard_status_counts'], ensure_ascii=False)}`，reason `{json.dumps(s['guard_reason_counts'], ensure_ascii=False)}`；guard ok {s['guard_ok_frames']}/{s['normal_frames_evaluated']}；needs_human **{s['needs_human']}**（{s['needs_human_sample_ids'] or '无'}）；含 violation 帧 {s['samples_with_violations']}（{s['violation_sample_ids'] or '无'}）；violation 累计 `{json.dumps(s['violation_totals'], ensure_ascii=False)}`。",
        f"- **Tokens**：prompt {s['tokens']['prompt_tokens']}，completion {s['tokens']['completion_tokens']}，total **{s['tokens']['total_tokens']}**（usage 帧 {s['usage_frames']}；均/帧 `{json.dumps(s['tokens_per_usage_frame_mean'], ensure_ascii=False)}`）；completion max **{s['completion_max']}**（{s['completion_max_sample_id']}），min {s['completion_min']}，mean {s['completion_mean']}；hidden reasoning tokens {s['reasoning_tokens_total']}（占 completion {round((s['reasoning_share_of_completion'] or 0) * 100, 2)}%）。",
        f"- **延迟（HTTP ok 帧）**：n={s['latency_ms']['n']}，mean {s['latency_ms']['mean']}ms，median {s['latency_ms']['median']}ms，min {s['latency_ms']['min']}ms，max {s['latency_ms']['max']}ms，p95 {s['latency_ms']['p95']}ms；上中位 {s['latency_ms']['upper_median']}ms；全执行帧（含失败）`{json.dumps(s['latency_ms_all_executed'], ensure_ascii=False)}`；HTTP 单次尝试延迟 `{json.dumps(s['http_attempt_latency_ms'], ensure_ascii=False)}`。耗时含网络与服务端排队/重试等待。",
        f"- **Gateway 不变式**：confirmed_findings 合计 **{s['gateway_confirmed_findings_total']}**（max {s['gateway_confirmed_findings_max']}）；confirmed_emitted_any **{s['gateway_confirmed_emitted_any']}**；任一候选 confirmed=true **{s['gateway_any_candidate_confirmed_true']}**；inputs_modified_any **{s['gateway_inputs_modified_any']}**；`gateway_invariant_confirmed_zero=**{s['gateway_invariant_confirmed_zero']}**`；`second_model_used_any={s['gateway_second_model_used_any']}`。",
        "",
        "### Tokens 与延迟明细",
        "",
        "| 项目 | 值 |",
        "|---|---|",
        f"| prompt_tokens 合计 | {s['tokens']['prompt_tokens']} |",
        f"| completion_tokens 合计 | {s['tokens']['completion_tokens']} |",
        f"| total_tokens 合计 | {s['tokens']['total_tokens']} |",
        f"| completion max / 样本 | {s['completion_max']} / {s['completion_max_sample_id']} |",
        f"| completion mean / min | {s['completion_mean']} / {s['completion_min']} |",
        f"| hidden reasoning tokens（占 completion） | {s['reasoning_tokens_total']}（{round((s['reasoning_share_of_completion'] or 0) * 100, 2)}%） |",
        f"| latency mean / median | {s['latency_ms']['mean']}ms / {s['latency_ms']['median']}ms |",
        f"| latency min / max | {s['latency_ms']['min']}ms / {s['latency_ms']['max']}ms |",
        f"| latency p95 / upper median | {s['latency_ms']['p95']}ms / {s['latency_ms']['upper_median']}ms |",
        "",
        "## 3. 逐图结果（按 CSV 顺序）",
        "",
        "| sample | pilot | HTTP | 尝试 | parse | strict | finish | compl | ms | 候选 | 槽 | guard | violations | human | cls C/N/U/M | gateway 帧决策 | gateway 候选决策 |",
        "|---|---|---|---:|---|---|---|---:|---:|---|---:|---|---|---|---|---|---|",
    ]
    for smp in samples:
        cc = smp["class_state_counts"]
        cls_short = f"C{cc.get('candidate_objects', 0)}/N{cc.get('checked_not_found', 0)}/U{cc.get('unable_to_check', 0)}/M{cc.get('missing', 0)}"
        md.append(
            f"| {smp['sample_id']} | {'Y' if smp['pilot'] else 'N'} | {smp.get('http_status')} | {smp.get('attempts')} | "
            f"{'Y' if smp.get('parse_ok') else 'N'} | {'Y' if smp.get('strict_json') else 'N'} | {smp.get('finish_reason')} | "
            f"{(smp.get('usage') or {}).get('completion_tokens')} | {smp.get('elapsed_ms')} | {_fmt_cands(smp.get('risk_candidates') or [])} | "
            f"{smp.get('candidate_slot_count')} | {smp.get('guard_status')}/{smp.get('guard_reason')} | {_fmt_viol(smp.get('guard_violations') or {})} | "
            f"{'Y' if smp.get('needs_human_review') else 'N'} | {cls_short} | {smp.get('gateway_decision')} | {_fmt_gw_cands(smp)} |")
    md += [
        "",
        "### class_checks 三态逐图（C=候选对象，N=checked_not_found，U=unable_to_check，M=缺失）",
        "",
        "> 单元格 `C:oX,oY` 为候选绑定的对象 id；`N` 仅表示模型自称已检查且未发现，不是人工核清；`U` 表示模型自称看不清/无法检查；`M` 为 guard 未拿到该类型检查（解析/截断/失败）。",
        "",
        "| sample | " + " | ".join(RISK_TYPES) + " |",
        "|---|" + "|".join(["---"] * len(RISK_TYPES)) + "|",
    ]
    for smp in samples:
        md.append(f"| {smp['sample_id']} | " + " | ".join(_cls_code(smp["class_checks"][rt]) for rt in RISK_TYPES) + " |")
    md += [
        "",
        "### 候选明细（候选槽 → 绑定对象 / gateway）",
        "",
        "| sample | risk_type | 绑定对象 ids | valid ids | dangling ids | weak_evidence | gateway decision | gateway reasons |",
        "|---|---|---|---|---|---|---|---|",
    ]
    any_cand = False
    for smp in samples:
        gw_by = {c["risk_type"]: c for c in smp["gateway"]["candidates"]}
        for rt in smp["risk_candidates"]:
            any_cand = True
            cell = smp["class_checks"].get(rt) or {}
            gwc = gw_by.get(rt) or {}
            md.append(
                f"| {smp['sample_id']} | {rt} | {','.join(cell.get('object_ids') or []) or '—'} | "
                f"{','.join(cell.get('valid_object_ids') or []) or '—'} | {','.join(cell.get('dangling_object_ids') or []) or '—'} | "
                f"{'Y' if cell.get('weak_evidence') else 'N'} | {gwc.get('decision') or '—'} | {', '.join(gwc.get('reasons') or []) or '—'} |")
    if not any_cand:
        md += ["| — | — | — | — | — | — | — | — |"]
    md += [
        "",
        "## 4. Gateway 决策（shadow replay；confirmed=0 不变式）",
        "",
        f"- 回放配置：`{json.dumps(s['gateway_cfg'], ensure_ascii=False)}`；输入=本轮独立模型 guard，无 second guard、无候选并集。**仅 shadow 回放**；`DEFAULT_CFG` 未改（`enabled=false`），不修改 src/gateway/guard/默认配置。",
        f"- 帧级 gateway decision：`{json.dumps(s['gateway_frame_decision_counts'], ensure_ascii=False)}`（`no_candidate`=guard ok 且无候选；`abstain`=guard 非 ok；`candidates_processed`=有候选进入逐候选路由）。",
        f"- 候选级 decision：`{json.dumps(s['gateway_candidate_decision_counts'], ensure_ascii=False)}`；候选总数 {s['gateway_candidates_total']}；reason 累计 `{json.dumps(s['gateway_candidate_reason_counts'], ensure_ascii=False)}`。",
        f"- **confirmed_findings 合计 {s['gateway_confirmed_findings_total']} / max {s['gateway_confirmed_findings_max']}**；`confirmed_emitted_any={s['gateway_confirmed_emitted_any']}`；任一候选 `confirmed=true={s['gateway_any_candidate_confirmed_true']}`；`inputs_modified_any={s['gateway_inputs_modified_any']}`；**确认不变式通过 = {s['gateway_invariant_confirmed_zero']}**。",
        "- 解读：gateway 仅把候选路由到 `rule_reentry_required` / `human_review` / `blocked`，永不直接 confirmed；`confirmed=0` 是设计不变式，不是“模型没有误报”的证据。`rule_reentry_required` 也不等于风险成立。",
        "",
        "## 5. class_checks 三态汇总",
        "",
        "| risk_type | candidate_objects 帧 | 候选槽 | 绑定对象引用 | checked_not_found 帧 | unable_to_check 帧 | missing 帧 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for rt in RISK_TYPES:
        bt = s["class_by_risk_type"][rt]
        md.append(
            f"| {rt} | {bt.get('candidate_objects', 0)} | {s['candidate_type_slot_counts'][rt]} | "
            f"{s['class_bound_object_refs_by_type'][rt]} | {bt.get('checked_not_found', 0)} | "
            f"{bt.get('unable_to_check', 0)} | {bt.get('missing', 0)} |")
    ct = s["class_state_totals"]
    md += [
        f"| **合计（{s['normal_frames_evaluated']} 帧×7 类）** | **{ct.get('candidate_objects', 0)}** | **{s['candidate_slot_count']}** | **{s['class_bound_object_refs_total']}** | **{ct.get('checked_not_found', 0)}** | **{ct.get('unable_to_check', 0)}** | **{ct.get('missing', 0)}** |",
        "",
        f"- 全部 7 类均为 `checked_not_found` 的帧：**{s['all_checked_not_found_frames']}/{s['normal_frames_evaluated']}**（{s['all_checked_not_found_ids'] or '无'}）；至少一类 `unable_to_check` 的帧：{s['any_unable_to_check_frames']}（{s['any_unable_to_check_ids'] or '无'}）；至少一类 `checked_not_found` 的帧：{s['any_checked_not_found_frames']}；含缺失 class_check 的帧：{s['frames_with_missing_class_checks']}（{s['frames_with_missing_class_checks_ids'] or '无'}）。",
        "- 三态均为**模型自述的检查状态**：`checked_not_found` 只表示模型声称看到了且该类未成立，不是人工核清，也不是“这张图无风险”的已验证结论；`unable_to_check` 不等于正常；`candidate_objects` 只是模型候选，须经 guard/gateway/下游复核，永不直接 confirmed。",
        "",
        "## 6. 与 prior dev probe 的 4 帧子集对比（006/016/021/042）",
        "",
        f"- 对比来源：`{vs['prior_file']}` 中 4 张 normal 帧（prior 共 {vs['prior_dev_run']['total_samples']} 帧：4 张来源标签正例 + 4 张用户确认正常；只比较这 4 张 normal）。",
        f"- 同提示词校验：prior {vs['prior_prompt_chars']} 字 / sha `{vs['prior_prompt_sha256_16']}` vs 本轮 {vs['current_prompt_chars']} 字 / sha `{vs['current_prompt_sha256_16']}`，**一致={vs['prompt_matches_prior']}**；同 model/provider/temperature/no-max_tokens；prior timeout {vs['prior_timeout_s']}s、预算 {vs['prior_logical_budget']}逻辑/{vs['prior_http_budget']}HTTP；本轮 timeout {vs['current_timeout_s']}s、预算 30/45。",
        f"- **候选帧**：prior **{vs['prior_candidate_frames']}/4** vs 本轮 **{vs['current_candidate_frames']}/4**（已对比 {vs['compared_frames']}/4）；候选槽 prior {vs['prior_candidate_slots']} → 本轮 {vs['current_candidate_slots']}；候选集合相同的帧 {vs['candidate_sets_equal_frames']}/{vs['compared_frames']}；变化帧 {vs['candidate_sets_changed_frames']}/{vs['compared_frames']}。",
        f"- guard status 变化帧 {vs['guard_status_changed_frames']}；needs_human 变化帧 {vs['needs_human_changed_frames']}；class_check 状态格变化 {vs['class_state_cells_changed']}/{vs['class_state_cells_compared']}；同状态但绑定对象变化格 {vs['class_binding_cells_changed']}；gateway 候选决策集合相同的帧 {vs['gateway_candidate_decisions_equal_frames']}/{vs['compared_frames']}；prior gateway confirmed_findings 合计 {vs['prior_gateway_confirmed_findings_total']}、confirmed_emitted_any {vs['prior_gateway_confirmed_emitted_any']}。",
        "",
        "| sample | prior 候选 | 本轮候选 | 集合相同 | 槽 prior→本轮 | guard prior→本轮 | human prior→本轮 | 状态变化类 | 绑定对象变化类 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in vs["rows"]:
        if not r.get("available"):
            md.append(f"| {r['sample_id']} | {'—' if not r.get('prior_available') else '见 prior'} | {'—' if not r.get('current_available') else '见本轮'} | — | — | — | — | — | — |")
            continue
        md.append(
            f"| {r['sample_id']} | {_fmt_cands(r['prior_candidates'])} | {_fmt_cands(r['current_candidates'])} | "
            f"{'是' if r['candidate_sets_equal'] else '否'} | {r['prior_candidate_slots']}→{r['current_candidate_slots']} | "
            f"{r['prior_guard_status']}/{r['prior_guard_reason']}→{r['current_guard_status']}/{r['current_guard_reason']} | "
            f"{'Y' if r['prior_needs_human_review'] else 'N'}→{'Y' if r['current_needs_human_review'] else 'N'} | "
            f"{','.join(r['class_state_changed_types']) or '—'} | {','.join(r['class_binding_changed_types']) or '—'} |")
    changed_bind = [r for r in vs["rows"] if r.get("available") and (r.get("class_binding_changed_types") or r.get("class_state_changed_types"))]
    if changed_bind:
        md += ["", "候选绑定对象 / 状态变化明细（prior → 本轮）："]
        for r in changed_bind:
            for rt in r["class_state_changed_types"] + r["class_binding_changed_types"]:
                pids = (r["prior_candidate_object_ids"] or {}).get(rt, [])
                nids = (r["current_candidate_object_ids"] or {}).get(rt, [])
                ps = r["prior_class_states"].get(rt)
                ns = r["current_class_states"].get(rt)
                md.append(f"- {r['sample_id']} `{rt}`：{ps} [{','.join(pids) or '—'}] → {ns} [{','.join(nids) or '—'}]")
    pw = {r["sample_id"]: r["prior_gateway_candidate_decisions"] for r in vs["rows"] if r.get("available")}
    nw = {r["sample_id"]: r["current_gateway_candidate_decisions"] for r in vs["rows"] if r.get("available")}
    md += [
        "",
        f"- prior gateway 候选决策（由 prior guard 零 API 重算，single independent guard）：`{json.dumps(pw, ensure_ascii=False)}`",
        f"- 本轮 gateway 候选决策：`{json.dumps(nw, ensure_ascii=False)}`",
        "",
        "**对比解读边界**：这 4 帧是同一批非盲 dev 帧的重复测量，不是独立留出集；prior 与本轮 timeout/预算略不同，且 relay/模型在 temp=0 下也不保证逐字节确定；因此差异只能描述为“本轮相对 prior 的方向性变化”，不能归因为模型升级/退化或用于验收。prior normal 4/4 有候选、本轮子集候选帧/槽如上；两轮都没有 confirmed findings（gateway 不变式）。",
        "",
        "## 7. 边界、caveats 与不可声称项",
        "",
        "1. **非盲 dev only**：30 张均为既有 normal30 标签中用户确认正常（clean_real_normal）的 dev 图，非金标盲测；不是 blind_v1/v2；不触碰 blind 数据。",
        "2. **不能宣称 FPR/准确率/验收**：normal candidate frame 只是该模型+提示词在该批 dev 图上的方向性候选计数；候选尚未经人工逐条复核，可能来自 policy 边界、弱依据、距离/标签不清等；n=30 单次 temp0 运行，无重复、无置信区间、无正例/召回对照，不可外推线上分布。",
        "3. **不是与旧方案/其他模型的对照胜负**：本轮只跑一个模型、一个 prompt、一个 arm（无 GLM/clean v2 同批对照）；prior 4 帧仅为同模型历史重复测量，不能推出“更好/更差”。",
        "4. **guard/gateway 的边界**：guard 校验结构/措辞/证据一致性，不验证像素内容；gateway 仅做保守路由（candidates → human/reentry/blocked），永不 confirmed；`confirmed_findings=0` 是设计不变式，不能当作“无误报/正确”的证明。gateway `enabled=true` 仅用于本报告的 shadow 回放，默认配置未改。",
        "5. **class_checks 三态是模型自述**：`checked_not_found` 不是人工核清；`unable_to_check` 不是正常；`missing` 出现在解析失败/截断帧。候选绑定对象/弱证据计数用于方向性观察，不构成风险认定。",
        "6. **成本与延迟**：tokens 含 hidden reasoning（completion_tokens 包含 reasoning_tokens）；耗时含网络、重试 backoff 与服务端排队；失败/截断帧的 usage 可能缺失或为空，tokens 合计只覆盖有 usage 的帧。",
        "7. **无默认改动**：未改任务/规则/权重/源码/配置；未 git commit/push；只写本任务约定产物路径。B1f 提示词原样 import，sha 与 prior 一致。",
        "",
        "## 8. 产物与复现",
        "",
        f"- 主 JSON：`{str(OUT_JSON.relative_to(ROOT)).replace(chr(92), '/')}`；本报告：`{str(OUT_MD.relative_to(ROOT)).replace(chr(92), '/')}`。",
        f"- 工作目录 `{str(WORK.relative_to(ROOT)).replace(chr(92), '/')}/`：`state.json`（可恢复状态/参数/停止规则）、`raw_responses.json`（{out['dumps']['executed_sample_dumps']}/{run['executed']} 帧原始 content/parsed/guard/gateway，已执行帧全量）、`http_log.json`（{run['http_attempts']} 次 HTTP 尝试：HTTP 号/状态/错误摘要/延迟/重试等待，无 headers/key）、`run.log`（逐帧与里程碑日志）。",
        "- 复现（PowerShell，Key 只从 Windows 用户环境变量注入进程，不打印）：",
        "```powershell",
        "$env:COMMANDCODE_API_KEY = [Environment]::GetEnvironmentVariable('COMMANDCODE_API_KEY','User')",
        "$py = 'C:\\Users\\25486\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe'",
        "& $py scripts/a4_normal30_independent_probe.py --stage pilot   # 5 张 pilot + 门槛报告",
        "& $py scripts/a4_normal30_independent_probe.py --stage full    # 校验 pilot 门槛后续跑余 25 张",
        "& $py scripts/a4_normal30_independent_probe.py --stage report  # 零 API 重建 JSON/MD",
        "```",
        "- 脚本亦可直接读取 Windows 用户环境变量（winreg）而不依赖已存在的进程 env；任何路径都不写 key。",
        "",
        "## 附录：summary JSON",
        "",
        "```json",
        json.dumps(out["summary"], ensure_ascii=False, indent=2),
        "```",
        "",
    ]
    return "\n".join(md)


def write_reports(state, rows, raw_dumps, log_path):
    out = build_output(state, rows, raw_dumps)
    _write_json(OUT_JSON, out)
    md = build_md(out)
    OUT_MD.write_text(md, encoding="utf-8")
    append_log(
        f"[report] wrote {OUT_JSON.relative_to(ROOT)} ({OUT_JSON.stat().st_size}B) and "
        f"{OUT_MD.relative_to(ROOT)} ({OUT_MD.stat().st_size}B); status={out['run']['status']} "
        f"executed={out['run']['executed']}/{out['run']['total']} "
        f"cand_frames={out['summary']['normal_candidate_frames']}/{out['summary']['normal_frames_evaluated']} "
        f"parse={out['summary']['parse_ok']} tokens={out['summary']['tokens']['total_tokens']}", log_path)
    return out


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description="A4 independent vision normal30 non-blind dev probe (Command Code)")
    ap.add_argument("--stage", choices=["pilot", "full", "report"], default="pilot",
                    help="pilot: run 5 pilot frames; full: gate then run remaining; report: zero-API rebuild")
    args = ap.parse_args()
    rows, rows_by_id = load_labels()
    csv_ids = [r["sample_id"] for r in rows]
    WORK.mkdir(parents=True, exist_ok=True)
    log_path = WORK / "run.log"
    state_path = WORK / "state.json"
    raw_path = WORK / "raw_responses.json"

    if args.stage == "report":
        if not state_path.exists():
            raise SystemExit(f"state not found: {state_path} (run --stage pilot first)")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        raw_dumps = json.loads(raw_path.read_text(encoding="utf-8")) if raw_path.exists() else {}
        state["pilot_gate"] = compute_pilot_gate(state)
        save_all(state, raw_dumps)
        write_reports(state, rows, raw_dumps, log_path)
        return

    api_key, key_source = load_api_key()
    if not api_key:
        raise SystemExit(f"COMMANDCODE_API_KEY not available (source={key_source}); value not printed")

    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        raw_dumps = json.loads(raw_path.read_text(encoding="utf-8")) if raw_path.exists() else {}
        if state.get("prompt_sha256_16") != PROMPT_SHA16 or state.get("prompt_chars") != len(PROMPT_B1F):
            raise SystemExit("saved state prompt differs from current PROMPT_B1F; refusing to mix runs")
        if state.get("csv_ids") != csv_ids:
            raise SystemExit("saved state csv_ids differ from current labels CSV; refusing to mix runs")
        state["backend_masked"] = backend_masked(key_source)
        state["config"]["key_source"] = key_source
    else:
        state = new_state(key_source, csv_ids)
        raw_dumps = {}
        append_log(f"[init] state created; prompt_chars={len(PROMPT_B1F)} sha16={PROMPT_SHA16} "
                   f"pilot_ids={PILOT_IDS} logical_budget={LOGICAL_BUDGET} http_budget={HTTP_BUDGET} "
                   f"key_source={key_source}", log_path)

    if args.stage == "pilot":
        if state["run"].get("stopped") and not state["samples"]:
            append_log(f"[pilot] skipped: state already stopped without samples ({state['run'].get('stopped_reason')})", log_path)
        else:
            rec = _stage_begin(state, "pilot")
            run_ids(state, raw_dumps, rows_by_id, api_key,
                    [sid for sid in PILOT_IDS if sid not in state["samples"]], "pilot", log_path)
            gate = compute_pilot_gate(state)
            state["pilot_gate"] = gate
            if not gate["ok"] and not state["run"].get("stopped"):
                state["run"]["stopped"] = True
                state["run"]["stopped_reason"] = "pilot_gate_failed: " + gate["reason"]
                append_log(f"[stop] {state['run']['stopped_reason']}", log_path)
            _stage_end(state, rec, gate)
            save_all(state, raw_dumps)
            if gate["ok"]:
                append_log(f"[pilot-gate] OK 5/5 http/parse/strict/guard/no-truncation; remaining=25; "
                           f"next: --stage full", log_path)
            else:
                append_log(f"[pilot-gate] NOT OK: {gate['reason']}; full stage blocked; partial report only", log_path)
            write_reports(state, rows, raw_dumps, log_path)
        return

    # args.stage == "full"
    if state["run"].get("stopped"):
        append_log(f"[full] state already stopped: {state['run'].get('stopped_reason')}; no new API calls", log_path)
        state["pilot_gate"] = compute_pilot_gate(state)
        save_all(state, raw_dumps)
        write_reports(state, rows, raw_dumps, log_path)
        return
    gate = compute_pilot_gate(state)
    if not gate["ok"]:
        rec = _stage_begin(state, "full")
        # pilot not complete yet: run pilot first, then re-check gate
        run_ids(state, raw_dumps, rows_by_id, api_key,
                [sid for sid in PILOT_IDS if sid not in state["samples"]], "pilot", log_path)
        gate = compute_pilot_gate(state)
        state["pilot_gate"] = gate
        if not gate["ok"]:
            if not state["run"].get("stopped"):
                state["run"]["stopped"] = True
                state["run"]["stopped_reason"] = "pilot_gate_failed: " + gate["reason"]
            append_log(f"[full] pilot gate not ok: {gate['reason']}; full run blocked; partial report only", log_path)
            _stage_end(state, rec, gate)
            save_all(state, raw_dumps)
            write_reports(state, rows, raw_dumps, log_path)
            return
        append_log(f"[full] pilot gate OK after running pilot; continuing with remaining 25 frames", log_path)
        state["pilot_gate"] = gate
        remaining = [sid for sid in state["execution_order_all"] if sid not in state["samples"]]
        run_ids(state, raw_dumps, rows_by_id, api_key, remaining, "full", log_path)
        _stage_end(state, rec, gate)
    else:
        rec = _stage_begin(state, "full")
        state["pilot_gate"] = gate
        remaining = [sid for sid in state["execution_order_all"] if sid not in state["samples"]]
        append_log(f"[full] pilot gate already OK; remaining={len(remaining)}", log_path)
        run_ids(state, raw_dumps, rows_by_id, api_key, remaining, "full", log_path)
        _stage_end(state, rec, gate)
    state["pilot_gate"] = compute_pilot_gate(state)
    save_all(state, raw_dumps)
    write_reports(state, rows, raw_dumps, log_path)


if __name__ == "__main__":
    main()
