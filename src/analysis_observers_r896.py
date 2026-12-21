"""Post-analyze producers for IncidentService and RiskLedger (PREFS-10, r896 P2 handoff).

Called by app/server.py only after a new report has been written + imported into
EventStore.  Every operation is best-effort: failures are collected and never
propagate to the analyze response.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha1
from typing import Any, Mapping

try:  # 包内 / src 在 sys.path
    from .events import EventStore
    from .incidents import event_store_observation
    from .risk_ledger import fingerprint
except ImportError:  # pragma: no cover
    from events import EventStore  # type: ignore
    from incidents import event_store_observation  # type: ignore
    from risk_ledger import fingerprint  # type: ignore


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def observe_incidents(payload: Mapping[str, Any], event_store: EventStore,
                      incidents: Any) -> dict[str, Any]:
    """Feed this report's fresh EventStore rows into IncidentService.observe()."""
    report_id = str(payload.get("report_id") or "")
    out: dict[str, Any] = {"ok": True, "report_id": report_id, "seen_events": 0,
                           "actions": {}, "errors": []}
    if not report_id:
        out.update({"ok": False, "error": "missing_report_id"})
        return out
    try:
        sample_id = str(payload.get("sample_id") or "")
        rows = (event_store.list_events(sample_id=sample_id, limit=1000) if sample_id
                else event_store.list_events(limit=1000))
    except Exception as exc:  # noqa: BLE001
        out.update({"ok": False, "error": type(exc).__name__, "errors": [str(exc)[:200]]})
        return out
    rows = [row for row in rows
            if isinstance(row, Mapping) and str(row.get("report_id") or "") == report_id]
    out["seen_events"] = len(rows)
    if incidents is None:
        out.update({"ok": False, "error": "incident_service_unavailable"})
        return out
    for row in rows:
        if str(row.get("risk_type") or "") == "analysis_failed":
            continue
        try:
            result = incidents.observe(event_store_observation(row))
            action = str(result.get("action") or "unknown")
            out["actions"][action] = out["actions"].get(action, 0) + 1
        except Exception as exc:  # noqa: BLE001
            out["errors"].append(f"{type(exc).__name__}: {str(exc)[:120]}")
    if out["errors"]:
        out["ok"] = False
    return out


def _decision_for(finding: Mapping[str, Any], payload: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "report_id": str(payload.get("report_id") or ""),
        "risk_type": str(finding.get("risk_type") or ""),
        "status": str(finding.get("status") or ""),
        "severity": str(finding.get("severity") or ""),
        "frame_decision": str(finding.get("frame_decision") or finding.get("decision") or ""),
        "needs_human_review": bool(finding.get("needs_human_review")),
        "decided_at": str(payload.get("generated_at") or ""),
    }


def observe_risk_ledger(payload: Mapping[str, Any], ledger: Any) -> dict[str, Any]:
    """Add the report's visible image evidence to RiskLedger (not registered facts)."""
    report_id = str(payload.get("report_id") or "")
    out: dict[str, Any] = {"ok": True, "report_id": report_id, "observed": 0,
                           "skipped": 0, "errors": []}
    if ledger is None:
        out.update({"ok": False, "error": "risk_ledger_unavailable"})
        return out
    if not report_id:
        out.update({"ok": False, "error": "missing_report_id"})
        return out
    generated_at = str(payload.get("generated_at") or "") or _now_iso()
    findings = payload.get("findings") if isinstance(payload.get("findings"), list) else []
    for index, finding in enumerate(findings):
        if not isinstance(finding, Mapping):
            continue
        risk_type = str(finding.get("risk_type") or "")
        status = str(finding.get("status") or "").strip().lower()
        if risk_type == "analysis_failed" or status in ("simulated", "rejected"):
            out["skipped"] += 1
            continue
        instance = str(finding.get("instance_id") or finding.get("track_id") or "").strip()
        bbox = finding.get("bbox") or finding.get("bbox_xyxy") or finding.get("xyxy")
        if not instance and not bbox:
            out["skipped"] += 1
            continue
        ident = instance or f"idx{index}"
        cid = f"{report_id}:{ident}"
        if len(cid) > 128:
            cid = "rpt_" + sha1(cid.encode("utf-8")).hexdigest()[:40]
        evidence = {
            "fingerprint": fingerprint({
                "report_id": report_id, "container": cid, "risk_type": risk_type,
                "bbox": bbox or [], "status": status, "observed_at": generated_at,
            }),
            "summary": str(finding.get("evidence") or risk_type)[:300],
            "observed_at": generated_at,
            "notes": f"risk_type={risk_type}; status={status}; severity={finding.get('severity') or ''}",
        }
        if bbox:
            evidence["bbox"] = bbox
        try:
            ledger.merge_observation(cid, visible_image_evidence=[evidence],
                                     last_decision=_decision_for(finding, payload))
            out["observed"] += 1
        except Exception as exc:  # noqa: BLE001
            out["errors"].append(f"{type(exc).__name__}: {str(exc)[:120]}")
    if out["errors"]:
        out["ok"] = False
    return out


def observe_after_analyze(payload: Mapping[str, Any], event_store: EventStore,
                          incidents: Any, ledger: Any) -> dict[str, Any]:
    """Run both producers; never raises. Each side reports its own result/error."""
    out: dict[str, Any] = {}
    try:
        out["incidents"] = observe_incidents(payload, event_store, incidents)
    except Exception as exc:  # noqa: BLE001
        out["incidents"] = {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:120]}"}
    try:
        out["ledger"] = observe_risk_ledger(payload, ledger)
    except Exception as exc:  # noqa: BLE001
        out["ledger"] = {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:120]}"}
    return out


__all__ = ["observe_incidents", "observe_risk_ledger", "observe_after_analyze"]
