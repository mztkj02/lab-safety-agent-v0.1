"""Replayable candidate-only mainpath adapter (r788).

Per-frame VLM/detector candidates are normalized, routed by conservative
priority, debounced per track, and emitted as alert *candidates*.  The existing
EvidenceLedger and mock AlertEscalationManager provide evidence/alert audits.
No model, network, UI, server, or production finding store is called.

Frame route priority: human_review_required > no_candidate_with_abstention >
auto_candidate > no_candidate.  ``auto_candidate`` is not a confirmed finding.
Latency values are deterministic orchestration estimates, not measured FPS.
"""
from __future__ import annotations

import copy
import csv
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence

try:
    from .alert_escalation import AlertEscalationManager, RecordingNotifier
    from .autonomous_risk_orchestrator import EvidenceLedger, canonical_json, sha256_hex
except ImportError:  # direct src/ on sys.path
    from alert_escalation import AlertEscalationManager, RecordingNotifier
    from autonomous_risk_orchestrator import EvidenceLedger, canonical_json, sha256_hex

SCHEMA = "mainpath-orchestrator-r788-v1"
AUTO = "auto_candidate"
HUMAN = "human_review_required"
ABSTAIN = "no_candidate_with_abstention"
NONE = "no_candidate"
SUPPRESSED = "suppressed"
ROUTES = (HUMAN, ABSTAIN, AUTO, NONE)
SUPPORTED_RISK_TYPES = frozenset({
    "ppe_missing", "reagent_management", "flammable_near_heat", "food_or_drink",
    "spill_or_obstruction", "packaging_damage", "container_bulging",
})
GAP_RISK_TYPES = frozenset({"food_or_drink", "container_bulging"})
DEFAULT_LATENCY_MS = {
    "receive": 0.02, "normalize": 0.05, "route_candidates": 0.03,
    "resolve_priority": 0.01, "debounce": 0.02, "human_review": 0.01,
    "alert_candidate": 0.01, "evidence_commit": 0.15,
}


def _safe(value: Any, depth: int = 0) -> Any:
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if depth >= 8:
        return "<max_depth>"
    if isinstance(value, Mapping):
        return {str(k): _safe(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(v, depth + 1) for v in value]
    return str(value)


def _bool(value: Any) -> bool:
    if value is True:
        return True
    return isinstance(value, str) and value.strip().lower() in {"1", "true", "yes", "on"}


def _timestamp(frame: Mapping[str, Any]) -> float:
    if frame.get("timestamp_s") is not None:
        raw, scale = frame["timestamp_s"], 1.0
    elif frame.get("ts_ms") is not None:
        raw, scale = frame["ts_ms"], 1000.0
    else:
        raise ValueError("missing_timestamp")
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError("invalid_timestamp")
    value = float(raw) / scale
    if not math.isfinite(value) or value < 0:
        raise ValueError("invalid_timestamp")
    return value


def _candidate(raw: Any, index: int) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        return {"candidate_index": index, "risk_type": "unknown", "decision": HUMAN,
                "reasons": ["candidate_not_mapping"], "confirmed": False}
    risk_type = str(raw.get("risk_type") or "").strip()
    status = str(raw.get("prediction_status", raw.get("status", "yes"))).strip().lower()
    source = str(raw.get("source") or "unknown")
    auto_allowed = _bool(raw.get("auto_decision_allowed"))
    confidence = raw.get("confidence")
    confidence_valid = confidence is None or (
        not isinstance(confidence, bool) and isinstance(confidence, (int, float))
        and math.isfinite(float(confidence)) and 0.0 <= float(confidence) <= 1.0
    )
    evidence = _safe(raw.get("evidence") if isinstance(raw.get("evidence"), Mapping) else {})
    reasons: list[str] = []
    if status in {"abstain", "abstention"}:
        decision, reasons = ABSTAIN, ["upstream_abstention"]
    elif status in {"partial", "uncertain", "human", "human_review"}:
        decision, reasons = HUMAN, [f"upstream_{status}"]
    elif status == "no" and not risk_type:
        decision, reasons = SUPPRESSED, ["upstream_no_candidate"]
    elif status != "yes":
        decision, reasons = HUMAN, ["status_and_candidate_inconsistent"]
    elif risk_type not in SUPPORTED_RISK_TYPES:
        decision, reasons = HUMAN, ["unknown_or_missing_risk_type"]
    elif risk_type in GAP_RISK_TYPES:
        decision, reasons = HUMAN, ["coverage_gap_no_auto_candidate"]
    elif not auto_allowed:
        decision, reasons = HUMAN, ["auto_decision_not_allowed"]
    elif not confidence_valid:
        decision, reasons = HUMAN, ["invalid_confidence"]
    else:
        decision, reasons = AUTO, ["upstream_auto_allowed_candidate_only"]
    return {
        "candidate_index": index, "candidate_id": str(raw.get("candidate_id") or f"c{index}"),
        "risk_type": risk_type or "unknown", "source": source, "status": status,
        "decision": decision, "reasons": reasons,
        "confidence": float(confidence) if confidence_valid and confidence is not None else None,
        "auto_decision_allowed": auto_allowed, "evidence": evidence,
        "evidence_sha256": sha256_hex(canonical_json(evidence)),
        "verification_required": True, "confirmed": False, "confirmed_findings": 0,
    }


class MainpathOrchestrator:
    """Stateful, deterministic replay adapter; all notifications remain mock-only."""

    def __init__(self, *, debounce_frames: int = 2,
                 latency_ms: Mapping[str, float] | None = None,
                 notifier: Any | None = None):
        if isinstance(debounce_frames, bool) or not isinstance(debounce_frames, int) or debounce_frames < 1:
            raise ValueError("debounce_frames must be an integer >= 1")
        self.debounce_frames = debounce_frames
        costs = dict(DEFAULT_LATENCY_MS)
        if latency_ms:
            costs.update(latency_ms)
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)) or v < 0
               for v in costs.values()):
            raise ValueError("latency estimates must be finite non-negative numbers")
        self.latency_ms = {k: float(v) for k, v in costs.items()}
        self.ledger = EvidenceLedger()
        self.alert_manager = AlertEscalationManager(notifier or RecordingNotifier())
        self._tracks: dict[str, dict[str, Any]] = {}
        self._queue: list[dict[str, Any]] = []
        self._frames: list[dict[str, Any]] = []
        self._checkpoints: list[dict[str, Any]] = []
        self._rollbacks: list[dict[str, Any]] = []

    def _trace(self, step: str, detail: Mapping[str, Any], cost: float | None = None) -> dict[str, Any]:
        return {"step": step, "estimated_ms": self.latency_ms[step] if cost is None else cost,
                "detail": _safe(detail)}

    def _checkpoint(self) -> None:
        self._checkpoints.append({
            "tracks": copy.deepcopy(self._tracks), "queue": copy.deepcopy(self._queue),
            "alert_manager": copy.deepcopy(self.alert_manager),
        })

    def _fail_closed(self, raw: Any, error: str) -> dict[str, Any]:
        frame = raw if isinstance(raw, Mapping) else {}
        camera = str(frame.get("camera_id") or "unknown_camera")
        track = str(frame.get("track_id") or "unknown_track")
        candidates = [_candidate({"risk_type": "unknown", "status": "invalid"}, 0)]
        return self._emit(frame, None, camera, track, candidates, HUMAN,
                          ["fail_closed", error], error=error)

    def process_frame(self, raw: Any) -> dict[str, Any]:
        """Normalize and commit one frame; malformed input fails closed to human review."""
        try:
            if not isinstance(raw, Mapping):
                raise ValueError("frame_not_mapping")
            frame = copy.deepcopy(raw)
            ts = _timestamp(frame)
            camera = str(frame.get("camera_id") or "unknown_camera")
            track = str(frame.get("track_id") or "unknown_track")
            key = (camera, track)  # R2-ORCH-03：tuple key 避免 camera/track 里含 "::" 时碰撞
            state = self._tracks.setdefault(key, {"last_ts": None, "streak": 0, "alert_active": False})
            if state["last_ts"] is not None and ts < state["last_ts"]:
                raise ValueError("timestamp_regression")
            raw_candidates = frame.get("candidates", [])
            if not isinstance(raw_candidates, (list, tuple)):
                raise ValueError("candidates_not_list")
            candidates = [_candidate(c, i) for i, c in enumerate(raw_candidates)]
            decisions = {c["decision"] for c in candidates}
            if HUMAN in decisions:
                route = HUMAN
            elif ABSTAIN in decisions:
                route = ABSTAIN
            elif AUTO in decisions:
                route = AUTO
            else:
                route = NONE
            return self._emit(frame, ts, camera, track, candidates, route, [])
        except Exception as exc:
            code = str(exc) if str(exc) in {
                "missing_timestamp", "invalid_timestamp", "timestamp_regression",
                "candidates_not_list", "frame_not_mapping",
            } else f"orchestrator_exception:{type(exc).__name__}"
            return self._fail_closed(raw, code)

    def _emit(self, frame: Mapping[str, Any], ts: float | None, camera: str, track: str,
              candidates: list[dict[str, Any]], route: str, reasons: list[str],
              error: str | None = None) -> dict[str, Any]:
        key = (camera, track)  # R2-ORCH-03：与 process_frame 一致的 tuple key
        state = self._tracks.setdefault(key, {"last_ts": None, "streak": 0, "alert_active": False})
        previous = {"streak": state["streak"], "alert_active": state["alert_active"]}
        current_auto_types = sorted({c["risk_type"] for c in candidates if c["decision"] == AUTO})
        prev_types = {str(x) for x in (state.get("streak_risk_types") or []) if str(x).strip()}
        current_types = set(current_auto_types)
        # R2-ORCH-01：字符串 "false" 不能被 bool() 当 True（否则 streak 永不增长）。
        _ev_raw = frame.get("evidence_reused")
        evidence_reused = (_ev_raw.strip().lower() in ("1", "true", "yes", "on")
                           if isinstance(_ev_raw, str) else bool(_ev_raw))
        # R2-ORCH-02：同一帧（同 frame_id + 同 timestamp）重放不是新的连续帧，不得再加 streak。
        _fid = frame.get("frame_id")
        _replay = (_fid is not None and str(_fid) == str(state.get("last_frame_id") or "")
                   and ts is not None and ts == state.get("last_ts"))
        if evidence_reused and route == AUTO:
            pass  # reused evidence neither extends nor resets the streak
        elif _replay and route == AUTO:
            pass  # idempotent replay: do not extend the streak
        elif route == AUTO and ts is not None:
            # r896 PIPE-05：streak 与本轮风险类型并集绑定；两个互不相交的风险类型
            # 各自的一次 auto 不能拼成连续 2 帧（空类型按旧调用的通配处理）。
            if (state["streak"] > 0 and current_types and prev_types
                    and current_types.isdisjoint(prev_types)):
                state["streak"] = 1
                state["streak_risk_types"] = sorted(current_types)
            else:
                state["streak"] += 1
                state["streak_risk_types"] = (
                    sorted(prev_types | current_types) if state["streak"] > 1 else sorted(current_types)
                )
        else:
            state["streak"] = 0
            state["streak_risk_types"] = []
        alert_active = bool(route == AUTO and state["streak"] >= self.debounce_frames)
        triggered = bool(alert_active and not state["alert_active"])
        state["alert_active"] = alert_active
        if ts is not None:
            state["last_ts"] = ts
        if _fid is not None:
            state["last_frame_id"] = str(_fid)
        debounce = {
            "required_frames": self.debounce_frames, "consecutive_auto_frames": state["streak"],
            "previous_streak": previous["streak"], "alert_candidate_after_debounce": alert_active,
            "alert_triggered_this_frame": triggered,
            "state": "alert_candidate" if alert_active else ("accumulating" if state["streak"] else "reset"),
            "evidence_reused": evidence_reused,
            "streak_credit": "not_counted_evidence_reused" if (evidence_reused and route == AUTO) else "counted",
        }
        trace = [
            self._trace("receive", {"frame_id": frame.get("frame_id"), "n_raw_candidates": len(frame.get("candidates", []))
                                    if isinstance(frame.get("candidates", []), (list, tuple)) else None}),
            self._trace("normalize", {"n_candidates": len(candidates)},
                        self.latency_ms["normalize"] + 0.01 * len(candidates)),
            self._trace("route_candidates", {"decisions": dict(Counter(c["decision"] for c in candidates))},
                        self.latency_ms["route_candidates"] + 0.01 * len(candidates)),
            self._trace("resolve_priority", {"frame_decision": route,
                        "rule": "human > abstain > auto_candidate > no_candidate"}),
            self._trace("debounce", debounce),
        ]
        queue_id = None
        if route in (HUMAN, ABSTAIN):
            queue_id = f"mpq-{len(self._queue) + 1:04d}"
        trace.append(self._trace("human_review", {"enqueued": queue_id is not None, "queue_id": queue_id},
                                 self.latency_ms["human_review"] + (0.04 if queue_id else 0.0)))
        # 告警候选/追踪里带上本轮贡献过的类型并集（不再是只取当帧）。
        risk_types = sorted(set(state.get("streak_risk_types") or [])) if route == AUTO else []
        alert_candidate = None
        if alert_active:
            alert_candidate = {"status": "pending_human_confirmation", "risk_types": risk_types,
                               "confirmed": False, "confirmed_findings": 0, "auto_confirm": False}
        trace.append(self._trace("alert_candidate", {"active": alert_active, "triggered": triggered,
                                                       "risk_types": risk_types},
                                 self.latency_ms["alert_candidate"] + (0.04 if alert_active else 0.0)))
        reasons = list(reasons) + [f"frame_route:{route}"]
        record = {
            "schema": SCHEMA + "-record", "timestamp_s": ts, "frame_id": _safe(frame.get("frame_id")),
            "camera_id": camera, "track_id": track, "frame_decision": route, "reasons": reasons,
            "error": error, "fail_closed": error is not None, "candidates": candidates,
            "debounce": debounce, "human_review_queue_id": queue_id, "alert_candidate": alert_candidate,
            "latency": {"kind": "deterministic_estimate", "estimated_ms": 0.0},
            "trace": trace, "mode": "replay_candidate_only", "confirmed": False,
            "confirmed_findings": 0, "auto_confirm": False, "auto_confirm_allowed": False,
            "wired_into_default_pipeline": False,
        }
        trace.append(self._trace("evidence_commit", {"ledger_index": len(self.ledger)}))
        record["latency"]["estimated_ms"] = round(sum(float(s["estimated_ms"]) for s in trace), 4)
        entry = self.ledger.append(record)
        if queue_id:
            self._queue.append({
                "queue_id": queue_id, "status": "pending_human_review", "frame_id": _safe(frame.get("frame_id")),
                "timestamp_s": ts, "camera_id": camera, "track_id": track, "frame_decision": route,
                "reasons": reasons, "ledger_index": entry["index"], "record_hash": entry["record_hash"],
                "candidate_summaries": [{"risk_type": c["risk_type"], "decision": c["decision"],
                                         "reasons": c["reasons"]} for c in candidates],
                "confirmed": False, "confirmed_findings": 0, "auto_confirm": False, "shadow_only": True,
            })
        delivery = None
        if alert_active and ts is not None:
            handoff = {
                "camera_id": camera, "track_id": track, "record_hash": entry["record_hash"],
                "ledger_index": entry["index"], "reasons": reasons,
                "alert_triggered_this_frame": triggered, "alert_candidate_after_debounce": alert_active,
                "candidate_results": [{"risk_type": rt, "decision": "risk_candidate"} for rt in risk_types],
            }
            delivery = self.alert_manager.ingest_frame(handoff, now_s=ts)
            alert_candidate["alert_id"] = delivery.get("alert_id")
            alert_candidate["delivery"] = delivery
        result = {
            "schema": SCHEMA + "-frame", "timestamp_s": ts, "frame_id": _safe(frame.get("frame_id")),
            "camera_id": camera, "track_id": track, "frame_decision": route, "decision": route,
            "reasons": reasons, "candidate_results": candidates, "debounce": debounce,
            "alert_candidate_after_debounce": alert_active, "alert_triggered_this_frame": triggered,
            "alert_candidate": alert_candidate, "human_review_enqueued": queue_id is not None,
            "human_review_queue_id": queue_id, "ledger_index": entry["index"],
            "prev_hash": entry["prev_hash"], "record_hash": entry["record_hash"],
            "latency": copy.deepcopy(record["latency"]), "trace": copy.deepcopy(trace),
            "error": error, "fail_closed": error is not None, "mode": "replay_candidate_only",
            "confirmed": False, "confirmed_findings": 0, "auto_confirm": False,
            "auto_confirm_allowed": False, "wired_into_default_pipeline": False,
        }
        self._frames.append(result)
        self._checkpoint()
        return copy.deepcopy(result)

    def process_frames(self, frames: Sequence[Any]) -> list[dict[str, Any]]:
        return [self.process_frame(frame) for frame in frames]

    def rollback_to(self, record_index: int) -> dict[str, Any]:
        """Restore ledger, debounce, queue, and mock-alert state to an inclusive frame index."""
        result = self.ledger.rollback_to(record_index)  # verifies prefix; refuses tampering
        checkpoint = copy.deepcopy(self._checkpoints[record_index])
        self._tracks = checkpoint["tracks"]
        self._queue = checkpoint["queue"]
        self.alert_manager = checkpoint["alert_manager"]
        self._frames = self._frames[:record_index + 1]
        self._checkpoints = self._checkpoints[:record_index + 1]
        result.update({"runtime_state_rewound": True, "frame_count": len(self._frames),
                       "alert_audit_verify": self.alert_manager.verify_audit()})
        self._rollbacks.append(copy.deepcopy(result))
        return result

    def verify(self) -> dict[str, Any]:
        evidence = self.ledger.verify()
        alerts = self.alert_manager.verify_audit()
        return {"ok": evidence["ok"] and alerts["ok"], "evidence": evidence, "alerts": alerts}

    def snapshot(self) -> dict[str, Any]:
        route_counts = Counter(f["frame_decision"] for f in self._frames)
        latencies = [float(f["latency"]["estimated_ms"]) for f in self._frames]
        return {
            "schema": SCHEMA + "-run", "n_frames": len(self._frames), "frames": copy.deepcopy(self._frames),
            "summary": {"route_counts": {route: route_counts.get(route, 0) for route in ROUTES},
                        "human_review_items": len(self._queue), "alert_candidates": len(self.alert_manager.alerts),
                        "estimated_total_ms": round(sum(latencies), 4),
                        "estimated_mean_frame_ms": round(sum(latencies) / len(latencies), 4) if latencies else 0.0,
                        "latency_excludes": ["VLM", "detector", "image_io", "persistence", "network"]},
            "debounce_frames": self.debounce_frames, "ledger": self.ledger.snapshot(),
            "human_review_queue": copy.deepcopy(self._queue), "alerts": self.alert_manager.alerts,
            "alert_summary": self.alert_manager.summary(), "audit": self.verify(),
            "rollbacks": copy.deepcopy(self._rollbacks), "mode": "replay_candidate_only",
            "confirmed": False, "confirmed_findings": 0, "auto_confirm": False,
            "auto_confirm_allowed": False, "wired_into_default_pipeline": False,
        }


def holdout_r785_frames(csv_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Project 71 independent still predictions onto synthetic 1-second ticks.

    Each sample gets its own track: unrelated stills must not satisfy temporal
    debounce or create an alert.  The CSV has no confidence, bbox, or rule facts.
    """
    path = Path(csv_path) if csv_path else Path(__file__).resolve().parents[1] / \
        "reports/fusion/vlm_mainpath_baseline_r787/predictions_r785.csv"
    frames = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for index, row in enumerate(csv.DictReader(handle)):
            sample = str(row.get("sample_id") or "").strip()
            if not sample:
                raise ValueError("holdout row missing sample_id")
            status = str(row.get("prediction_status") or "").strip().lower()
            risk_types = [x.strip() for x in str(row.get("predicted_risk_types") or "").split(";") if x.strip()]
            auto = _bool(row.get("auto_decision_allowed"))
            candidates = [{"risk_type": risk_type, "source": "vlm_holdout_r785", "prediction_status": status,
                           "auto_decision_allowed": auto, "evidence": {"sample_id": sample, "prediction_status": status}}
                          for risk_type in risk_types]
            if not candidates and status != "no":
                candidates = [{"risk_type": "", "source": "vlm_holdout_r785", "prediction_status": status,
                               "auto_decision_allowed": auto, "evidence": {"sample_id": sample, "prediction_status": status}}]
            frames.append({"timestamp_s": float(index), "frame_id": sample, "camera_id": "holdout_r785",
                           "track_id": sample, "candidates": candidates})
    return frames


def replay_holdout_r785(csv_path: str | Path | None = None, *, debounce_frames: int = 2) -> dict[str, Any]:
    """Zero-API deterministic holdout routing replay; stills are not video evidence."""
    orchestrator = MainpathOrchestrator(debounce_frames=debounce_frames)
    orchestrator.process_frames(holdout_r785_frames(csv_path))
    result = orchestrator.snapshot()
    result["replay"] = {
        "source": "reports/fusion/vlm_mainpath_baseline_r787/predictions_r785.csv",
        "timing": "ordered stills on synthetic 1-second ticks; independent track per sample",
        "api_calls": 0, "alert_expectation": "none: independent stills cannot satisfy temporal debounce",
        "acceptance": False, "measured_fps": None,
    }
    return result


def main() -> int:
    run = replay_holdout_r785()
    print(json.dumps({"n_frames": run["n_frames"], "summary": run["summary"],
                      "audit_ok": run["audit"]["ok"], "replay": run["replay"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
