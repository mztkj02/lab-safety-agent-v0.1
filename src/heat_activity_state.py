"""Temporal active-heat / 15-second residual-heat state machine (user policy 3B).

User-confirmed r746 rule 3B: active heat includes a just-extinguished hot source;
after the last visible active-heat indication (flame / powered heating / heat
indicator) the state remains active for up to ``residual_heat_active_window_s``
(default 15s, user-adjustable via the risk policy profile). Beyond that window
the state becomes inactive unless new active-heat evidence arrives.

SHADOW-ONLY prototype. It never emits confirmed findings and is not wired into the
default pipeline. A static image cannot measure the 15s window; observations must
be timestamped (video/stream). Unknown/missing/corrupt observations fail closed to
``unclear`` so downstream policy gate routes to human review.
"""
from __future__ import annotations

import copy
from typing import Any, Mapping, Sequence

try:  # package import
    from .risk_policy_profile import get_rule, load_policy, effective_policy_hash
except ImportError:  # pragma: no cover
    from risk_policy_profile import get_rule, load_policy, effective_policy_hash

SCHEMA = "heat-activity-state-v1"
DEFAULT_WINDOW_S = 15.0


def _window_from_policy(policy: Mapping[str, Any], override: float | None = None) -> tuple[float, str]:
    if override is not None:
        w = float(override)
        if not (0.0 <= w <= 300.0):
            raise ValueError("window_s must be within 0..300")
        return w, "explicit_override"
    if policy is not None:
        rule = get_rule(policy, "flammable_near_heat")
        w = float((rule.get("params") or {}).get("residual_heat_active_window_s", DEFAULT_WINDOW_S))
        if not (0.0 <= w <= 300.0):
            raise ValueError("policy residual window out of range 0..300")
        return w, "policy"
    return DEFAULT_WINDOW_S, "default"


def _timestamp(obs: Mapping[str, Any]) -> float | None:
    """Accept timestamp_s or ts_ms; reject booleans/strings/invalid numbers."""
    if "timestamp_s" in obs:
        v = obs.get("timestamp_s")
    elif "ts_ms" in obs:
        v = obs.get("ts_ms")
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return None
        v = v / 1000.0
    elif "timestamp" in obs:
        v = obs.get("timestamp")
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return None
        # heuristic: >1e11 treated as ms
        v = v / 1000.0 if v > 1e11 else float(v)
    else:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        f = float(v)
    except Exception:
        return None
    if f != f or f in (float("inf"), float("-inf")):
        return None
    return f


def _heat_signal(obs: Mapping[str, Any]) -> tuple[bool | None, str]:
    """Combine available heat fields conservatively.

    Returns (True, reason) if any field is explicitly True;
    (False, reason) if fields were provided and all provided are False;
    (None, reason) if absent/unknown/malformed.
    """
    fields = [k for k in ("heat_observed", "active_indicator", "heat_active") if k in obs]
    if not fields:
        return None, "no_heat_signal_field"
    has_true = False
    has_unknown = False
    for k in fields:
        v = obs.get(k)
        if v is True:
            has_true = True
        elif v is False:
            pass
        else:
            has_unknown = True  # None or malformed -> unknown, never guessed
    if has_true:
        # Explicit positive dominates (re-ignition / fresh indication).
        return True, "explicit_heat_true:" + ",".join(fields)
    if has_unknown:
        return None, "heat_signal_unknown_or_malformed"
    return False, "explicit_negative:" + ",".join(fields)


class HeatActivityState:
    """Per-camera/per-track temporal state machine for the 3B residual-heat rule."""

    def __init__(self, policy: Mapping[str, Any] | None = None, *, window_s: float | None = None):
        self.policy = copy.deepcopy(policy) if policy is not None else load_policy()
        self.policy_hash = effective_policy_hash(self.policy)
        self.window_s, self.window_source = _window_from_policy(self.policy, window_s)
        self.last_heat_seen_ts: float | None = None
        self.last_ts: float | None = None
        self.last_state: dict[str, Any] | None = None
        self.seen_any = False

    def _emit(self, state: str, reason: str, ts: float | None, *, age: float | None = None,
              residual: bool = False, frame_id: Any = None, evidence: str | None = None,
              error: str | None = None) -> dict[str, Any]:
        out: dict[str, Any] = {
            "schema": SCHEMA,
            "active_state": state,
            "reason": reason,
            "timestamp_s": ts,
            "last_heat_seen_ts": self.last_heat_seen_ts,
            "age_since_last_heat_s": age,
            "residual_heat": residual,
            "window_s": self.window_s,
            "window_source": self.window_source,
            "frame_id": frame_id,
            "evidence": evidence,
            "policy_hash": self.policy_hash,
            "shadow_only": True,
            "confirmed": False,
            "confirmed_findings": 0,
        }
        if error:
            out["error"] = error
        self.last_state = out
        return out

    def update(self, obs: Any) -> dict[str, Any]:
        """Consume one observation; never mutates obs; fail closed to unclear."""
        try:
            if not isinstance(obs, Mapping):
                return self._emit("unclear", "invalid_observation_not_mapping", None, error="invalid_observation")
            ts = _timestamp(obs)
            if ts is None:
                return self._emit("unclear", "missing_or_invalid_timestamp", None, frame_id=obs.get("frame_id"), error="missing_timestamp")
            if self.last_ts is not None and ts < self.last_ts:
                return self._emit("unclear", "timestamp_regression_fail_closed", ts, frame_id=obs.get("frame_id"), error="timestamp_regression")
            sig, sig_reason = _heat_signal(obs)
            frame_id = obs.get("frame_id")
            evidence = obs.get("evidence") if isinstance(obs.get("evidence"), str) else None
            self.seen_any = True
            # advance time only after validity checks (keeps state auditable)
            self.last_ts = ts
            if sig is True:
                self.last_heat_seen_ts = ts
                return self._emit("active", "visible_active_heat_evidence", ts, age=0.0, residual=False, frame_id=frame_id, evidence=evidence)
            if sig is None:
                # unknown/missing observation never auto-confirms or auto-clears
                age = (ts - self.last_heat_seen_ts) if self.last_heat_seen_ts is not None else None
                return self._emit("unclear", sig_reason, ts, age=age, residual=False, frame_id=frame_id, evidence=evidence)
            # explicit negative
            if self.last_heat_seen_ts is None:
                return self._emit("inactive", "no_heat_observed_yet", ts, age=None, residual=False, frame_id=frame_id, evidence=evidence)
            age = ts - self.last_heat_seen_ts
            if age <= self.window_s:
                return self._emit("active", f"residual_heat_within_{self._fmt_window()}s", ts, age=round(age, 6), residual=True, frame_id=frame_id, evidence=evidence)
            return self._emit("inactive", f"residual_heat_expired_after_{self._fmt_window()}s", ts, age=round(age, 6), residual=False, frame_id=frame_id, evidence=evidence)
        except Exception as exc:  # fail closed
            return self._emit("unclear", "state_machine_exception_fail_closed", None, error=type(exc).__name__)

    def _fmt_window(self) -> str:
        return str(int(self.window_s)) if float(self.window_s).is_integer() else f"{self.window_s:g}"

    def to_gate_fields(self, state: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Convert the latest state to fields expected by risk_policy_gate."""
        st = state or self.last_state
        if not st:
            return {"heat_active": None, "residual_heat": None, "last_heat_off_age_s": None, "evidence": "no_state"}
        if st["active_state"] == "active" and st.get("residual_heat"):
            return {"heat_active": False, "residual_heat": True, "last_heat_off_age_s": st.get("age_since_last_heat_s"), "evidence": st.get("reason")}
        if st["active_state"] == "active":
            return {"heat_active": True, "residual_heat": False, "last_heat_off_age_s": 0.0, "evidence": st.get("reason")}
        if st["active_state"] == "inactive":
            return {"heat_active": False, "residual_heat": False, "last_heat_off_age_s": st.get("age_since_last_heat_s"), "evidence": st.get("reason")}
        # unclear: leave active/residual unknown so policy gate routes to human review
        out = {"heat_active": None, "residual_heat": None, "evidence": st.get("reason")}
        if st.get("age_since_last_heat_s") is not None:
            out["last_heat_off_age_s"] = st.get("age_since_last_heat_s")
        return out


def process_sequence(observations: Sequence[Any], policy: Mapping[str, Any] | None = None,
                     *, window_s: float | None = None) -> list[dict[str, Any]]:
    """Run a sequence of observations through one HeatActivityState."""
    sm = HeatActivityState(policy, window_s=window_s)
    return [sm.update(o) for o in observations]


if __name__ == "__main__":  # pragma: no cover - tiny manual smoke
    import json
    obs = [
        {"timestamp_s": 0.0, "heat_observed": True, "frame_id": 1},
        {"timestamp_s": 10.0, "heat_observed": False, "frame_id": 2},
        {"timestamp_s": 16.0, "heat_observed": False, "frame_id": 3},
    ]
    print(json.dumps(process_sequence(obs), ensure_ascii=False, indent=2))
