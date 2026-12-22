"""End-to-end SHADOW risk orchestrator v2 (r750 / task-110).

SHADOW-ONLY prototype that connects the existing shadow building blocks:

    structured frame record (candidate fields + optional heat observation)
        -> per-track HeatActivityState (r749, 15s residual heat, user 3B)
        -> heat-field merge for ``flammable_near_heat`` (conflict => conservative human_review)
        -> risk_policy_gate.evaluate_candidate (r747, config/risk_policy_r746.json)
        -> frame-level decision: no_candidate | risk_candidate | human_review | suppressed
        -> per-track debounce state machine + human-review queue
        -> append-only hash-chained evidence ledger (sha256(prev_hash + canonical record))

Hard guarantees (by construction, asserted on every frame and every ledger record):
    confirmed_findings == 0
    auto_confirm_allowed is False
    auto_confirm is False
    shadow_only is True
    wired_into_default_pipeline is False

The input is a *structured candidate record*. Raw pixels, detectors and evidence
extraction are NOT connected here; this module does not write findings to any
production store, does not touch the default pipeline and does not edit
config/blind/old data. Synthetic unit tests are not real-video acceptance.

Public API
----------
ShadowRiskOrchestrator(policy=None, window_s=None, debounce_frames=2)
    .process_frame(record) -> dict            frame result (also appends one ledger record)
    .process_frames(records) -> list[dict]
    .ledger                                   EvidenceLedger
    .human_review_queue                       list[dict] (deep copy; pending human review only)
    .track_states                             per-track state snapshot
    .rollback_to(record_index)                ledger prefix truncation + runtime state restore (optional)
EvidenceLedger(entries=None)
    .append(record) -> entry                  index/seq, prev_hash, record, record_hash
    .verify() -> dict                         {"ok", "n_records", "head_hash", "errors", "first_bad_index"}
    .rollback_to(record_index) -> dict        verify prefix + truncate; refuses tampered prefix
    .entries / .snapshot() / .head_hash / .to_json()
verify_ledger(entries) -> dict                pure verifier (also for persisted/exported JSON)
canonical_json(value) -> str                  sort_keys, compact separators, UTF-8, no NaN
orchestrate(frames, policy=None, window_s=None, debounce_frames=2) -> dict

Hash definition (see report)::
    record_hash = sha256( (prev_hash + canonical_json(record)).encode("utf-8") ).hexdigest()
where ``record`` is the entry's ``record`` mapping (without record_hash) and the
genesis ``prev_hash`` is 64 zeros. ``record.seq == entry.index`` is part of verification.

Input record (all fields except timestamp/track are optional)::
    {
      "timestamp_s": 12.5,                 # or "ts_ms": 12500; finite, non-negative, non-bool
      "frame_id": "f-0012",
      "camera_id": "cam-a", "track_id": "t-1",   # per (camera_id, track_id) state
      "candidates": [ {"risk_type": "flammable_near_heat",
                       "distinct_flammable": true, "same_bench": true,
                       "no_barrier": true, "distance_cm": 20,
                       "evidence": {...}} ],
      "heat_observation": {"heat_observed": true}  # optional; timestamp defaults to the frame ts
    }

Fail-closed policy for malformed input (negative/missing/NaN timestamp, timestamp
regression per track, non-list candidates, non-mapping candidate/heat observation,
non-mapping record): never raise, never advance heat state, never increment the
debounce streak. Frames that could contain a candidate become ``human_review``
(+ queue entry + error); frames that are provably candidate-free become
``no_candidate`` (+ error). Both are appended to the ledger with ``fail_closed=True``.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from typing import Any, Mapping, Sequence

try:  # package import (src.autonomous_risk_orchestrator)
    from .heat_activity_state import HeatActivityState
    from .risk_policy_gate import (
        DECISIONS as GATE_DECISIONS,
        HUMAN as GATE_HUMAN,
        RISK as GATE_RISK,
        SUPPRESSED as GATE_SUPPRESSED,
        evaluate_candidate,
    )
    from .risk_policy_profile import effective_policy_hash, load_policy, validate_policy
except ImportError:  # pragma: no cover - direct src/ on sys.path
    from heat_activity_state import HeatActivityState
    from risk_policy_gate import (
        DECISIONS as GATE_DECISIONS,
        HUMAN as GATE_HUMAN,
        RISK as GATE_RISK,
        SUPPRESSED as GATE_SUPPRESSED,
        evaluate_candidate,
    )
    from risk_policy_profile import effective_policy_hash, load_policy, validate_policy

MODULE_SCHEMA = "autonomous-risk-orchestrator-v2"
FRAME_SCHEMA = MODULE_SCHEMA + "-frame"
LEDGER_SCHEMA = "autonomous-risk-evidence-ledger-v1"
LEDGER_RECORD_SCHEMA = MODULE_SCHEMA + "-ledger-record"
RUN_SCHEMA = MODULE_SCHEMA + "-run"
LEDGER_HASH_ALGORITHM = "sha256(prev_hash + canonical_json(record))"

GENESIS_HASH = "0" * 64
FLAMMABLE = "flammable_near_heat"
HEAT_FIELDS = ("heat_active", "residual_heat", "last_heat_off_age_s")

FRAME_NO_CANDIDATE = "no_candidate"
FRAME_RISK = "risk_candidate"
FRAME_HUMAN = "human_review"
FRAME_SUPPRESSED = "suppressed"
FRAME_DECISIONS = (FRAME_NO_CANDIDATE, FRAME_RISK, FRAME_HUMAN, FRAME_SUPPRESSED)

QUEUE_STATUS_PENDING = "pending_human_review"
ALERT_STATUS_PENDING = "pending_human_confirmation"
ALERT_AFTER_DEBOUNCE = "alert_candidate_after_debounce"

DEBOUNCE_IDLE = "idle"
DEBOUNCE_ACCUMULATING = "accumulating"
DEBOUNCE_ALERT = ALERT_AFTER_DEBOUNCE
DEBOUNCE_HUMAN = "human_review"
DEBOUNCE_RESET = "reset"

# every frame result / ledger record / queue entry carries these constants
SAFETY_FLAGS = {
    "shadow_only": True,
    "confirmed": False,
    "confirmed_findings": 0,
    "auto_confirm_allowed": False,
    "auto_confirm": False,
}


# --------------------------------------------------------------------------- #
# canonical JSON / json-safe copying (never mutate caller data, never crash)
# --------------------------------------------------------------------------- #
def canonical_json(value: Any) -> str:
    """Deterministic canonical JSON: sorted keys, compact, UTF-8, NaN forbidden."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _json_safe(value: Any, _depth: int = 0, _stack: set[int] | None = None) -> Any:
    """Deep-copy arbitrary evidence into JSON-safe deterministic structures.

    Non-finite floats become strings ("nan"/"inf"/"-inf"), unknown objects become
    "<TypeName>", mapping keys become strings, sets are sorted deterministically,
    cycles/depth overflow become markers. Never mutates the input and never raises.
    """
    try:
        if _stack is None:
            _stack = set()
        if _depth > 48:
            return "<max_depth_exceeded>"
        if value is None or isinstance(value, bool):
            return value
        if isinstance(value, int):
            try:
                return int(value)
            except Exception:
                return "<int_overflow>"
        if isinstance(value, float):
            return value if math.isfinite(value) else repr(value)
        if isinstance(value, str):
            return str(value)
        if isinstance(value, Mapping):
            oid = id(value)
            if oid in _stack:
                return "<cycle>"
            _stack.add(oid)
            try:
                out: dict[str, Any] = {}
                for k, v in value.items():
                    try:
                        sk = k if isinstance(k, str) else str(k)
                    except Exception:
                        sk = "<unprintable-key>"
                    out[sk] = _json_safe(v, _depth + 1, _stack)
                return out
            finally:
                _stack.discard(oid)
        if isinstance(value, (list, tuple)):
            oid = id(value)
            if oid in _stack:
                return "<cycle>"
            _stack.add(oid)
            try:
                return [_json_safe(v, _depth + 1, _stack) for v in value]
            finally:
                _stack.discard(oid)
        if isinstance(value, (set, frozenset)):
            oid = id(value)
            if oid in _stack:
                return "<cycle>"
            _stack.add(oid)
            try:
                items = [_json_safe(v, _depth + 1, _stack) for v in value]
                items.sort(key=lambda item: canonical_json(item))
                return items
            finally:
                _stack.discard(oid)
        try:
            return f"<{type(value).__name__}>"
        except Exception:
            return "<object>"
    except Exception as exc:  # pragma: no cover - defensive
        try:
            return f"<unserializable:{type(exc).__name__}>"
        except Exception:
            return "<unserializable>"


# --------------------------------------------------------------------------- #
# hash-chained append-only evidence ledger
# --------------------------------------------------------------------------- #
def compute_record_hash(prev_hash: str, record: Mapping[str, Any]) -> str:
    """record_hash = sha256(prev_hash + canonical_json(record)), lowercase hex."""
    if not isinstance(prev_hash, str):
        raise TypeError("prev_hash must be a string")
    if not isinstance(record, Mapping):
        raise TypeError("record must be a mapping")
    body = _json_safe(record)
    return sha256_hex(prev_hash + canonical_json(body))


def verify_ledger(entries: Any) -> dict[str, Any]:
    """Pure verifier for a ledger (list of entries or exported JSON). Never raises."""
    errors: list[dict[str, Any]] = []
    first_bad: int | None = None
    if isinstance(entries, EvidenceLedger):  # accept the ledger object as a convenience
        entries = entries.entries
    if not isinstance(entries, (list, tuple)):
        return {
            "ok": False,
            "n_records": 0,
            "head_hash": None,
            "errors": [{"index": None, "error": "ledger_not_a_list"}],
            "first_bad_index": None,
            "hash_algorithm": LEDGER_HASH_ALGORITHM,
            "ledger_schema": LEDGER_SCHEMA,
        }
    expected_prev: str | None = GENESIS_HASH

    def bad(index: int, code: str, detail: Any = None) -> None:
        nonlocal first_bad
        if first_bad is None:
            first_bad = index
        item: dict[str, Any] = {"index": index, "error": code}
        if detail is not None:
            item["detail"] = detail
        errors.append(item)

    for i, entry in enumerate(entries):
        if not isinstance(entry, Mapping):
            bad(i, "entry_not_mapping")
            expected_prev = None
            continue
        idx = entry.get("index")
        prev = entry.get("prev_hash")
        rec_hash = entry.get("record_hash")
        body = entry.get("record")
        if isinstance(idx, bool) or not isinstance(idx, int) or idx != i:
            bad(i, "index_mismatch")
        if not isinstance(prev, str):
            bad(i, "prev_hash_missing")
        elif expected_prev is not None and prev != expected_prev:
            bad(i, "prev_hash_mismatch")
        if not isinstance(rec_hash, str):
            bad(i, "record_hash_missing")
        if not isinstance(body, Mapping):
            bad(i, "record_not_mapping")
        else:
            if body.get("seq") != i:
                bad(i, "record_seq_mismatch")
            if isinstance(prev, str) and isinstance(rec_hash, str):
                try:
                    expected_hash = compute_record_hash(prev, body)
                except Exception as exc:  # non-canonicalizable body
                    bad(i, "record_not_canonicalizable", type(exc).__name__)
                else:
                    if expected_hash != rec_hash:
                        bad(i, "record_hash_mismatch")
        expected_prev = rec_hash if isinstance(rec_hash, str) else None

    head = GENESIS_HASH
    if entries:
        last = entries[-1]
        if isinstance(last, Mapping) and isinstance(last.get("record_hash"), str):
            head = last["record_hash"]
        else:
            head = None
    return {
        "ok": not errors,
        "n_records": len(entries),
        "head_hash": head,
        "errors": errors,
        "first_bad_index": first_bad,
        "hash_algorithm": LEDGER_HASH_ALGORITHM,
        "ledger_schema": LEDGER_SCHEMA,
    }


class EvidenceLedger:
    """Append-only hash-chained evidence ledger (in-memory, never writes production).

    Each entry: ``{"index": i, "prev_hash": ..., "record": body, "record_hash": ...}``
    with ``record_hash = sha256(prev_hash + canonical_json(body))`` and
    ``body["seq"] == index``. Genesis ``prev_hash`` is ``GENESIS_HASH`` (64 zeros).

    ``entries`` exposes the live list so callers/tests can serialize it or simulate
    tampering; normal code must treat it as read-only and use ``snapshot()`` /
    ``to_json()``. ``verify()`` detects modified/added/removed/reordered entries.
    """

    def __init__(self, entries: Sequence[Mapping[str, Any]] | None = None):
        if entries is None:
            self._entries: list[dict[str, Any]] = []
        else:
            if not isinstance(entries, (list, tuple)):
                raise TypeError("entries must be a list of ledger entries")
            self._entries = copy.deepcopy(list(entries))

    # -- read-only views ---------------------------------------------------- #
    @property
    def entries(self) -> list[dict[str, Any]]:
        """Live internal list (treat as read-only; use snapshot() to export)."""
        return self._entries

    @property
    def next_index(self) -> int:
        return len(self._entries)

    @property
    def head_hash(self) -> str | None:
        if not self._entries:
            return GENESIS_HASH
        head = self._entries[-1].get("record_hash") if isinstance(self._entries[-1], Mapping) else None
        # r896 ORCH-04: a corrupt tail must not masquerade as the valid GENESIS
        # head of an empty ledger (verify() also reports None in this case).
        return head if isinstance(head, str) else None

    def snapshot(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self._entries)

    def to_json(self, *, indent: int | None = 2) -> str:
        return json.dumps(self._entries, ensure_ascii=False, indent=indent, allow_nan=False)

    @classmethod
    def from_json(cls, text: str) -> "EvidenceLedger":
        loaded = json.loads(text)
        if not isinstance(loaded, list):
            raise ValueError("ledger JSON must be a list of entries")
        return cls(loaded)

    def __len__(self) -> int:
        return len(self._entries)

    def __getitem__(self, index: int) -> dict[str, Any]:
        """Live entry by index (treat as read-only; tampering is detected by verify())."""
        return self._entries[index]

    def __iter__(self):
        return iter(self._entries)

    # -- write operations ---------------------------------------------------- #
    def append(self, record: Mapping[str, Any]) -> dict[str, Any]:
        """Append a new record; sets record.seq=index, chains to previous hash.

        Returns a deep copy of the new entry. Does not verify older entries; call
        verify() for integrity checks (the orchestrator calls it on demand via
        ``verify_ledger`` / ``ledger.verify()``).
        """
        if not isinstance(record, Mapping):
            raise TypeError("ledger record must be a mapping")
        body = _json_safe(record)
        if not isinstance(body, dict):
            raise TypeError("ledger record must be a mapping")
        index = len(self._entries)
        body["seq"] = index
        if self._entries:
            last = self._entries[-1]
            prev = last.get("record_hash") if isinstance(last, Mapping) else None
            if not isinstance(prev, str):
                raise ValueError("corrupt ledger head: cannot append without a valid head hash")
        else:
            prev = GENESIS_HASH
        rec_hash = compute_record_hash(prev, body)
        entry: dict[str, Any] = {
            "index": index,
            "prev_hash": prev,
            "record": body,
            "record_hash": rec_hash,
        }
        self._entries.append(entry)
        return copy.deepcopy(entry)

    def verify(self) -> dict[str, Any]:
        return verify_ledger(self._entries)

    def rollback_to(self, record_index: int) -> dict[str, Any]:
        """Optional explicit truncation: keep entries[0..record_index] inclusive.

        Refuses unless the kept prefix verifies A cleanly. This EvidenceLedger method
        is ledger-level only; ``ShadowRiskOrchestrator.rollback_to`` additionally
        restores heat/debounce/human-review-queue from its runtime checkpoint.
        Appends after a rollback continue from the kept head hash.
        """
        if isinstance(record_index, bool) or not isinstance(record_index, int):
            raise TypeError("record_index must be an int")
        if record_index < 0 or record_index >= len(self._entries):
            raise ValueError(f"record_index out of range 0..{len(self._entries) - 1}")
        prefix = self._entries[: record_index + 1]
        state = verify_ledger(prefix)
        if not state["ok"]:
            raise ValueError("ledger prefix failed verification; rollback refused")
        removed = len(self._entries) - len(prefix)
        self._entries = prefix
        return {
            "ok": True,
            "record_index": record_index,
            "kept": len(prefix),
            "removed": removed,
            "head_hash": state["head_hash"],
            "ledger_verify": state,
            "runtime_state_rewound": False,
        }


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def _norm_id(value: Any, default: str) -> str:
    if value is None:
        return default
    if isinstance(value, str):
        s = value.strip()
        return s if s else default
    try:
        s = str(value)
    except Exception:
        return default
    return s if s else default


def _track_key(camera_id: str, track_id: str) -> str:
    """Injective, readable track key: escape '%' and ':' before joining with '::'.

    r896 ORCH-05: plain f"{camera}::{track}" lets ("a::b", "c") collide with
    ("a", "b::c"). Normal IDs keep the historical "cam-a::ta" shape.
    """
    def esc(text: str) -> str:
        return text.replace("%", "%25").replace(":", "%3A")
    return f"{esc(camera_id)}::{esc(track_id)}"


def _frame_cache_key(frame_id: Any) -> str | None:
    """Canonical idempotency key for a frame_id; None means 'do not dedupe'."""
    if frame_id is None:
        return None
    try:
        return canonical_json(_json_safe(frame_id))
    except Exception:
        return None


def _extract_timestamp(record: Mapping[str, Any]) -> tuple[float | None, str | None]:
    """Return (timestamp_s, error_code). Accepts timestamp_s or ts_ms only."""
    divide = False
    if "timestamp_s" in record and record.get("timestamp_s") is not None:
        raw = record.get("timestamp_s")
    elif "ts_ms" in record and record.get("ts_ms") is not None:
        raw = record.get("ts_ms")
        divide = True
    else:
        return None, "missing_timestamp"
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None, "invalid_timestamp_type"
    try:
        f = float(raw)
    except Exception:
        return None, "invalid_timestamp_type"
    if not math.isfinite(f):
        return None, "non_finite_timestamp"
    if divide:
        f = f / 1000.0
    if f < 0:
        return None, "negative_timestamp"
    if f == 0.0:
        f = 0.0  # normalise -0.0
    return f, None


def _evidence_digest(evidence: Any) -> str | None:
    if evidence is None:
        return None
    try:
        return sha256_hex(canonical_json(_json_safe(evidence)))
    except Exception:
        return None


def _aggregate_frame(candidate_results: Sequence[Mapping[str, Any]]) -> tuple[str, list[str]]:
    """Frame decision priority: human_review > risk_candidate > suppressed > no_candidate."""
    if not candidate_results:
        return FRAME_NO_CANDIDATE, ["no_candidates_in_frame"]
    counts = {k: sum(1 for r in candidate_results if r.get("decision") == k) for k in GATE_DECISIONS}
    counts_txt = f"candidate_counts:risk_candidate={counts[GATE_RISK]},human_review={counts[GATE_HUMAN]},suppressed={counts[GATE_SUPPRESSED]}"
    if counts[GATE_HUMAN] > 0:
        return FRAME_HUMAN, [counts_txt, "frame_decision_rule:human_review_dominates_risk_candidate_and_suppressed"]
    if counts[GATE_RISK] > 0:
        return FRAME_RISK, [counts_txt, "frame_decision_rule:at_least_one_risk_candidate_and_no_human_review"]
    return FRAME_SUPPRESSED, [counts_txt, "frame_decision_rule:all_candidates_suppressed"]


def _ledger_candidate_summary(result: Mapping[str, Any]) -> dict[str, Any]:
    keys = (
        "candidate_index",
        "risk_type",
        "routed_risk_type",
        "decision",
        "gate_decision",
        "reasons",
        "policy_hash",
        "evidence_used",
        "heat_conflict",
        "heat",
        "input_evidence_summary",
        "input_evidence_sha256",
        "error",
    )
    return _json_safe({k: result.get(k) for k in keys if k in result})


# --------------------------------------------------------------------------- #
# orchestrator
# --------------------------------------------------------------------------- #
class _QueueSnapshot(list):
    """R10-A：human_review_queue 快照的 O(1) 懒深拷贝视图。

    只存 (源列表, 当时长度)：构造 O(1)（R9 的 list(...) 头部拷贝仍是 O(n²) 总量）；
    每次读取才 copy 前 n 项。list 子类的常用语义都显式实现（reversed/count/index/*/+ 等）。
    """

    __slots__ = ("_src", "_n")

    def __init__(self, src: list, n: int | None = None) -> None:
        super().__init__()
        self._src = src
        self._n = len(src) if n is None else int(n)

    def __len__(self) -> int:
        return self._n

    def _norm(self, i: int) -> int:
        if isinstance(i, bool) or not isinstance(i, int):
            raise TypeError("list indices must be integers or slices")
        if i < 0:
            i += self._n
        if i < 0 or i >= self._n:
            raise IndexError("list index out of range")
        return i

    def __getitem__(self, index):
        if isinstance(index, slice):
            return [copy.deepcopy(x) for x in self._src[:self._n][index]]
        return copy.deepcopy(self._src[self._norm(index)])

    def __iter__(self):
        for x in self._src[:self._n]:
            yield copy.deepcopy(x)

    def __reversed__(self):
        return [copy.deepcopy(x) for x in reversed(self._src[:self._n])]

    def __eq__(self, other):
        if isinstance(other, (list, tuple)):
            return [x for x in self] == list(other)
        return NotImplemented

    def __ne__(self, other):
        r = self.__eq__(other)
        return NotImplemented if r is NotImplemented else not r

    def __repr__(self) -> str:
        return repr([x for x in self])

    def __bool__(self) -> bool:
        return self._n > 0

    def __contains__(self, item) -> bool:
        return any(x == item for x in self)

    def __add__(self, other):
        return [x for x in self] + list(other)

    def __radd__(self, other):
        return list(other) + [x for x in self]

    def __mul__(self, n):
        return [x for x in self] * n

    __rmul__ = __mul__

    def count(self, value) -> int:
        return sum(1 for x in self if x == value)

    def index(self, value, start: int = 0, stop: int | None = None) -> int:
        items = [x for x in self]
        if stop is None:
            return items.index(value, start)
        return items.index(value, start, stop)

    def copy(self):
        return [x for x in self]

    def __deepcopy__(self, memo):
        # R10-A：deepcopy 默认走 append 重建 → 被只读拦下；直接返回普通 list 副本
        return [copy.deepcopy(x, memo) for x in self]

    def __reduce__(self):
        return (list, ([x for x in self],))

    def _readonly(self, *args, **kwargs):
        raise TypeError("_QueueSnapshot is read-only")

    append = extend = insert = remove = pop = clear = sort = reverse = _readonly
    __iadd__ = __imul__ = _readonly  # R11-CORE-06：`+=`/`*=` 也走只读拦截


class ShadowRiskOrchestrator:
    """Shadow end-to-end orchestrator v2: heat state + policy gate + debounce + ledger.

    Args:
        policy: r746 policy mapping. ``None`` loads the repository default profile
            (read-only). Validated; deep-copied; never mutated.
        window_s: optional explicit residual-heat window override (0..300). ``None``
            uses ``policy.rules.flammable_near_heat.params.residual_heat_active_window_s``
            (default 15). An explicit override is applied to an internal copy of the
            policy (so heat state and gate agree on the window) and policy_hash
            reflects that effective internal profile; the caller's policy is untouched.
        debounce_frames: consecutive ``risk_candidate`` frames required before
            ``alert_candidate_after_debounce`` becomes True (int >= 1; default 2).

    Semantics (also documented in reports/fusion/autonomous_risk_orchestrator_r750.md):
      * per (camera_id, track_id) HeatActivityState; heat observations update it even
        on frames without candidates; non-decreasing timestamp per track is enforced.
      * only ``flammable_near_heat`` candidates get heat-field merging, using tracked
        heat state projected forward to the frame timestamp when heat_observation
        is absent on a candidate frame (residual age = ts - last_heat_seen_ts; a
        residual beyond its window is expired, a stale visible-active indication
        beyond the window without a newer observation is unclear -> human_review):
          - candidate lacks both heat_active and residual_heat -> fill from projected
            state fields (no usable state => None/None => gate human_review);
          - candidate has explicit heat fields -> keep them, fill only missing heat
            fields from projected state; if the projected state is clearly
            active/inactive and disagrees with the candidate's explicit
            active/inactive signal, OR the tracked state is unclear/stale while the
            candidate is explicit -> conservative human_review with reason
            heat_state_candidate_conflict...; the original gate decision is
            preserved in ``gate_decision``.
          - a candidate with explicit heat fields on a track that has no tracked
            heat state at all is evaluated on its own fields (no conflict).
      * frame decision priority: human_review > risk_candidate > suppressed > no_candidate.
      * debounce per track: consecutive risk_candidate frames increment the streak;
        at >= debounce_frames the frame is flagged alert_candidate_after_debounce
        (status pending_human_confirmation; NOT a confirmed finding). Any
        non-risk_candidate frame resets the streak; a trailing no_candidate/suppressed
        frame after activity reports debounce_state "reset"; human_review frames report
        "human_review" and enqueue the frame in ``human_review_queue``.
      * every processed frame (including fail-closed malformed input) appends one
        ledger record with policy_hash, window, candidate evidence summaries /
        reasons / heat info, debounce and queue metadata.
    """

    def __init__(self, policy: Mapping[str, Any] | None = None, window_s: float | None = None, debounce_frames: int = 2):
        if policy is None:
            base_policy = load_policy()
        else:
            if not isinstance(policy, Mapping):
                raise TypeError("policy must be a mapping or None")
            validate_policy(policy)  # raises PolicyValidationError for invalid profiles
            base_policy = policy
        self._policy: dict[str, Any] = _json_safe(base_policy)  # isolated deep copy
        if not isinstance(self._policy, dict):  # pragma: no cover - defensive
            raise TypeError("policy must be a mapping")
        if window_s is not None:
            if isinstance(window_s, bool) or not isinstance(window_s, (int, float)):
                raise ValueError("window_s must be a number within 0..300 or None")
            try:
                w = float(window_s)
            except Exception:
                raise ValueError("window_s must be a number within 0..300 or None")
            if not math.isfinite(w) or not (0.0 <= w <= 300.0):
                raise ValueError("window_s must be within 0..300")
            window_override: float | None = w
        else:
            window_override = None
        self._window_override = window_override

        # An explicit window_s override is applied to an INTERNAL copy of the policy
        # (residual_heat_active_window_s) so the heat state machine and the policy
        # gate agree on the same window. The caller's policy object is never mutated;
        # policy_hash reflects the effective internal profile actually used.
        if window_override is not None:
            window_value: int | float = int(window_override) if float(window_override).is_integer() else window_override
            self._policy["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] = window_value
            validate_policy(self._policy)
        self.policy_hash: str = effective_policy_hash(self._policy)

        if isinstance(debounce_frames, bool) or not isinstance(debounce_frames, int) or debounce_frames < 1:
            raise ValueError("debounce_frames must be an integer >= 1")
        self.debounce_frames: int = debounce_frames

        # prototype state resolves the effective window + source from policy/override
        prototype = HeatActivityState(self._policy, window_s=window_override)
        self.window_s: float = prototype.window_s
        self.window_source: str = prototype.window_source

        self._tracks: dict[str, dict[str, Any]] = {}
        self._ledger = EvidenceLedger()
        self._human_review_queue: list[dict[str, Any]] = []
        # R8-A-04：每帧结果里的 human_review_queue 快照共享这份「已拷贝」条目列表（浅拷贝列表头），
        # 避免每帧 deepcopy 整个队列 → O(n²) 内存。外部改动结果快照不会触达内部队列。
        self._queue_snapshot_cache: list[dict[str, Any]] = []
        # r896 ORCH-01: snapshot of mutable runtime state after each ledger record.
        # Keyed by ledger index so a ledger rollback can restore heat/debounce/queue
        # together with the truncated evidence chain.
        self._runtime_checkpoints: dict[int, dict[str, Any]] = {}
        # r896 ORCH-03: bounded per-track replay cache, keyed by canonical frame_id.
        # It is not part of the rollback checkpoint; rollback clears it.
        self._recent_frames: dict[str, dict[str, dict[str, Any]]] = {}

    # -- read-only views ---------------------------------------------------- #
    @property
    def ledger(self) -> EvidenceLedger:
        return self._ledger

    @property
    def human_review_queue(self) -> list[dict[str, Any]]:
        """Deep copy of the pending human-review queue (append-only by frame)."""
        return copy.deepcopy(self._human_review_queue)

    @property
    def track_states(self) -> dict[str, dict[str, Any]]:
        """Snapshot of per-track debounce + latest heat state."""
        out: dict[str, Any] = {}
        for key, track in self._tracks.items():
            hs = track["heat_state"]
            out[key] = _json_safe(
                {
                    "track_key": track["track_key"],
                    "camera_id": track["camera_id"],
                    "track_id": track["track_id"],
                    "last_frame_ts": track["last_frame_ts"],
                    "consecutive_risk_frames": track["consecutive_risk_frames"],
                    "debounce_state": track["debounce_state"],
                    "alert_candidate_after_debounce": track["alert_candidate_after_debounce"],
                    "window_s": hs.window_s,
                    "heat_state": hs.last_state,
                }
            )
        return out  # type: ignore[return-value]

    def verify_ledger(self) -> dict[str, Any]:
        return self._ledger.verify()

    # -- runtime checkpoints for rollback ------------------------------------ #
    def _capture_runtime_state(self) -> dict[str, Any]:
        """Copy only the mutable per-track/queue fields (not the shared policy)."""
        tracks: dict[str, dict[str, Any]] = {}
        for key, track in self._tracks.items():
            heat_state = track["heat_state"]
            tracks[key] = {
                "track_key": track["track_key"],
                "camera_id": track["camera_id"],
                "track_id": track["track_id"],
                "last_frame_ts": track["last_frame_ts"],
                "consecutive_risk_frames": track["consecutive_risk_frames"],
                "debounce_state": track["debounce_state"],
                "alert_candidate_after_debounce": track["alert_candidate_after_debounce"],
                "heat": {
                    "last_heat_seen_ts": heat_state.last_heat_seen_ts,
                    "last_ts": heat_state.last_ts,
                    "last_state": copy.deepcopy(heat_state.last_state),
                    "seen_any": heat_state.seen_any,
                },
            }
        return {
            "tracks": tracks,
            # R2-AUX-03：队列只 append；存长度即可（回滚按前缀截断），不再每帧深拷贝整队列 O(n²)。
            "human_review_queue_len": len(self._human_review_queue),
        }

    def _restore_runtime_state(self, checkpoint: Mapping[str, Any]) -> None:
        tracks: dict[str, dict[str, Any]] = {}
        for key, saved in checkpoint["tracks"].items():
            heat_state = HeatActivityState(self._policy, window_s=self._window_override)
            heat = saved["heat"]
            heat_state.last_heat_seen_ts = heat["last_heat_seen_ts"]
            heat_state.last_ts = heat["last_ts"]
            heat_state.last_state = copy.deepcopy(heat["last_state"])
            heat_state.seen_any = bool(heat["seen_any"])
            tracks[key] = {
                "track_key": saved["track_key"],
                "camera_id": saved["camera_id"],
                "track_id": saved["track_id"],
                "heat_state": heat_state,
                "last_frame_ts": saved["last_frame_ts"],
                "consecutive_risk_frames": saved["consecutive_risk_frames"],
                "debounce_state": saved["debounce_state"],
                "alert_candidate_after_debounce": saved["alert_candidate_after_debounce"],
            }
        self._tracks = tracks
        if "human_review_queue_len" in checkpoint:
            self._human_review_queue = copy.deepcopy(
                self._human_review_queue[:int(checkpoint["human_review_queue_len"])])
        else:
            self._human_review_queue = copy.deepcopy(checkpoint.get("human_review_queue", []))
        self._queue_snapshot_cache = [copy.deepcopy(e) for e in self._human_review_queue]

    # -- internal track helpers --------------------------------------------- #
    def _get_track(self, key: str, camera_id: str, track_id: str) -> dict[str, Any]:
        track = self._tracks.get(key)
        if track is None:
            track = {
                "track_key": key,
                "camera_id": camera_id,
                "track_id": track_id,
                "heat_state": HeatActivityState(self._policy, window_s=self._window_override),
                "last_frame_ts": None,
                "consecutive_risk_frames": 0,
                "debounce_state": DEBOUNCE_IDLE,
                "alert_candidate_after_debounce": False,
            }
            self._tracks[key] = track
        return track

    def _remember_frame_result(self, key: str, frame_id: Any, result: dict[str, Any]) -> None:
        """Remember one processed frame so a same-frame replay is a no-op (ORCH-03)."""
        frame_key = _frame_cache_key(frame_id)
        if frame_key is None:
            return
        bucket = self._recent_frames.setdefault(key, {})
        # R9-A-01：不要把懒快照整个 deepcopy 进去（会遍历全部条目）；先摘掉 queue 再深拷贝其余字段
        _qlen = len(result.get("human_review_queue") or []) if isinstance(result, dict) else 0
        cached = (copy.deepcopy({k: v for k, v in result.items() if k != "human_review_queue"})
                  if isinstance(result, dict) else copy.deepcopy(result))
        if isinstance(cached, dict):
            cached["human_review_queue_len"] = _qlen
            cached["human_review_queue"] = []  # R7-A-07：幂等缓存不存整队列深拷贝
        bucket[frame_key] = cached
        # R2-AUX-02：不再按 64 条 FIFO 逐出 —— 被挤出的 frame_id 重放会重新计 debounce 造假告警。
        # 幂等记录保留（每帧一个小 dict；长流内存可控，远小于误告警代价）。

    def _transition_debounce(self, track: dict[str, Any], frame_decision: str,
                             evidence_reused: bool = False) -> dict[str, Any]:
        prev_state = track["debounce_state"]
        prev_alert = track["alert_candidate_after_debounce"]
        reused_risk = bool(evidence_reused and frame_decision == FRAME_RISK)
        if reused_risk:
            # cache / neardup-coalesced verdict: neutral, neither +1 nor reset
            count = track["consecutive_risk_frames"]
            alert = count >= self.debounce_frames
            state = (DEBOUNCE_ALERT if alert else DEBOUNCE_ACCUMULATING) if count else prev_state
        elif frame_decision == FRAME_RISK:
            track["consecutive_risk_frames"] += 1
            count = track["consecutive_risk_frames"]
            alert = count >= self.debounce_frames
            state = DEBOUNCE_ALERT if alert else DEBOUNCE_ACCUMULATING
        else:
            count = 0
            alert = False
            if frame_decision == FRAME_HUMAN:
                state = DEBOUNCE_HUMAN
            elif prev_state in (DEBOUNCE_ACCUMULATING, DEBOUNCE_ALERT, DEBOUNCE_HUMAN):
                state = DEBOUNCE_RESET
            else:
                state = DEBOUNCE_IDLE
        track["consecutive_risk_frames"] = count
        track["alert_candidate_after_debounce"] = alert
        track["debounce_state"] = state
        return {
            "debounce_frames_required": self.debounce_frames,
            "consecutive_risk_frames": count,
            "alert_candidate_after_debounce": alert,
            "debounce_state": state,
            "previous_debounce_state": prev_state,
            "previous_alert_candidate_after_debounce": prev_alert,
            "alert_triggered_this_frame": bool(alert and not prev_alert),
            "evidence_reused": bool(evidence_reused),
            "streak_credit": "not_counted_evidence_reused" if reused_risk else "counted",
        }

    # -- projected heat fields (time-aware) ---------------------------------- #
    def _project_heat_fields(self, heat_state: HeatActivityState, ts: float) -> tuple[dict[str, Any], bool | None]:
        """Project the track's latest heat state to frame timestamp ``ts``.

        Candidate frames may omit ``heat_observation``. The tracked residual state is
        then projected forward to the frame clock:

          * no state, raw ``unclear``, or malformed -> unknown fields (gate -> human_review);
          * raw ``active`` with ``last_heat_seen_ts``; ``age_now = ts - last_seen``:
              - visible-active at exactly the observation timestamp -> heat_active True;
              - age_now <= window -> residual active with projected age_now;
              - age_now > window and raw was residual (explicit off was observed) ->
                expired inactive (gate -> suppressed);
              - age_now > window and raw was visible-active with no newer observation ->
                stale/unclear (None) -> human_review (neither still-burning nor off proven);
          * raw ``inactive`` -> inactive with projected age_now.
        """
        state = heat_state.last_state
        if state is None:
            return {"heat_active": None, "residual_heat": None, "last_heat_off_age_s": None, "evidence": "no_state"}, None
        raw_state = state.get("active_state")
        last_seen = state.get("last_heat_seen_ts")
        window = float(heat_state.window_s)
        txt = str(int(window)) if float(window).is_integer() else f"{window:g}"
        if raw_state == "unclear":
            out: dict[str, Any] = {"heat_active": None, "residual_heat": None, "evidence": state.get("reason")}
            if state.get("age_since_last_heat_s") is not None:
                out["last_heat_off_age_s"] = state.get("age_since_last_heat_s")
            return out, None
        if raw_state == "inactive":
            if last_seen is not None:
                age = ts - float(last_seen)
            else:
                age = state.get("age_since_last_heat_s")
            return {"heat_active": False, "residual_heat": False, "last_heat_off_age_s": _json_safe(age), "evidence": state.get("reason")}, False
        if raw_state != "active":
            return {"heat_active": None, "residual_heat": None, "last_heat_off_age_s": None, "evidence": "unknown_heat_state"}, None
        if last_seen is None:
            return {"heat_active": None, "residual_heat": None, "last_heat_off_age_s": None, "evidence": "active_state_without_last_heat_ts"}, None
        age_now = ts - float(last_seen)
        if age_now < 0:
            return {"heat_active": None, "residual_heat": None, "last_heat_off_age_s": None, "evidence": "projected_age_negative_fail_closed"}, None
        if age_now <= window:
            if not state.get("residual_heat") and age_now <= 0.0:
                return {"heat_active": True, "residual_heat": False, "last_heat_off_age_s": 0.0, "evidence": state.get("reason")}, True
            return {"heat_active": False, "residual_heat": True, "last_heat_off_age_s": _json_safe(age_now), "evidence": f"projected_residual_heat_within_{txt}s"}, True
        if state.get("residual_heat"):
            return {"heat_active": False, "residual_heat": False, "last_heat_off_age_s": _json_safe(age_now), "evidence": f"projected_residual_heat_expired_after_{txt}s"}, False
        return {"heat_active": None, "residual_heat": None, "last_heat_off_age_s": _json_safe(age_now), "evidence": "stale_visible_heat_beyond_window_without_observation"}, None

    # -- candidate evaluation ------------------------------------------------ #
    def _eval_candidate(self, index: int, raw_candidate: Mapping[str, Any], heat_state: HeatActivityState, ts: float) -> dict[str, Any]:
        cand = _json_safe(dict(raw_candidate))
        if not isinstance(cand, dict):  # pragma: no cover - defensive
            cand = {}
        risk_type = cand.get("risk_type")
        evidence_summary = _json_safe(cand.get("evidence"))
        evidence_sha = _evidence_digest(cand.get("evidence"))

        heat_meta: dict[str, Any] = {
            "applicable": False,
            "source": None,
            "candidate_explicit_heat": False,
            "merged_fields_filled_from_state": [],
            "state_active_state": None,
            "state_active": None,
            "projected_heat_fields": None,
            "conflict": False,
            "conflict_reason": None,
            "gate_heat_fields": None,
            "heat_state_reason": None,
        }
        gate_input: dict[str, Any] = cand

        if risk_type == FLAMMABLE:
            state = heat_state.last_state
            gate_fields, projected_active = self._project_heat_fields(heat_state, ts)
            candidate_explicit = any(cand.get(k) is not None for k in ("heat_active", "residual_heat"))
            merged = dict(cand)
            filled: list[str] = []
            if not candidate_explicit:
                for k in HEAT_FIELDS:
                    if gate_fields.get(k) is not None:
                        merged[k] = gate_fields[k]
                        filled.append(k)
                source = "state_merged" if filled else "state_unavailable"
            else:
                for k in HEAT_FIELDS:
                    if merged.get(k) is None and gate_fields.get(k) is not None:
                        merged[k] = gate_fields[k]
                        filled.append(k)
                source = "candidate_explicit"

            state_active = projected_active
            explicit_active = False
            explicit_inactive = False
            conflict = False
            conflict_reason: str | None = None
            if candidate_explicit:
                ca = cand.get("heat_active")
                cr = cand.get("residual_heat")
                explicit_active = (ca is True) or (cr is True)
                explicit_inactive = not explicit_active  # at least one explicit field, none True
                if state is None:
                    conflict = False
                elif state_active is None:
                    # tracked heat state is unclear/stale while the candidate asserts its
                    # own heat status -> do not auto-risk; conservative human review.
                    conflict = True
                    conflict_reason = "heat_state_candidate_conflict:state=unclear,candidate_explicit_heat"
                elif state_active and explicit_inactive:
                    conflict = True
                    conflict_reason = "heat_state_candidate_conflict:state=active,candidate_explicit_inactive"
                elif (not state_active) and explicit_active:
                    conflict = True
                    conflict_reason = "heat_state_candidate_conflict:state=inactive,candidate_explicit_active"

            heat_meta = {
                "applicable": True,
                "source": source,
                "candidate_explicit_heat": bool(candidate_explicit),
                "merged_fields_filled_from_state": list(filled),
                "state_active_state": state.get("active_state") if state is not None else None,
                "state_active": state_active,
                "projected_heat_fields": _json_safe(gate_fields),
                "conflict": bool(conflict),
                "conflict_reason": conflict_reason,
                "gate_heat_fields": {k: _json_safe(merged.get(k)) for k in HEAT_FIELDS},
                "heat_state_reason": state.get("reason") if state is not None else "no_state",
            }
            gate_input = merged

        result = copy.deepcopy(evaluate_candidate(self._policy, gate_input))
        gate_decision = result.get("decision")
        if heat_meta.get("conflict"):
            result["decision"] = GATE_HUMAN
            reasons = list(result.get("reasons") or [])
            reasons.extend([heat_meta["conflict_reason"], "heat_conflict_conservative_human_review"])
            result["reasons"] = reasons
            result["heat_conflict"] = True
        else:
            result["heat_conflict"] = False
        result["gate_decision"] = gate_decision
        result["candidate_index"] = index
        result["heat"] = heat_meta
        result["input_evidence_summary"] = evidence_summary
        result["input_evidence_sha256"] = evidence_sha
        result["auto_confirm_allowed"] = False
        result["auto_confirm"] = False
        result["confirmed"] = False
        result["confirmed_findings"] = 0
        result["shadow_only"] = True
        return _json_safe(result)

    # -- frame emission ------------------------------------------------------ #
    def _emit_frame(
        self,
        *,
        timestamp_s: float | None,
        frame_id: Any,
        camera_id: str,
        track_id: str,
        candidate_results: list[dict[str, Any]],
        frame_decision: str,
        reasons: list[str],
        error: str | None = None,
        fail_closed: bool = False,
        heat_state: Mapping[str, Any] | None = None,
        evidence_reused: bool = False,
    ) -> dict[str, Any]:
        key = _track_key(camera_id, track_id)
        track = self._get_track(key, camera_id, track_id)
        debounce = self._transition_debounce(track, frame_decision, evidence_reused)
        alert = bool(debounce["alert_candidate_after_debounce"])
        alert_triggered = bool(debounce["alert_triggered_this_frame"])
        queue_id: str | None = None
        if frame_decision == FRAME_HUMAN:
            queue_id = f"hrq-{len(self._human_review_queue) + 1:04d}"
        queue_length_after = len(self._human_review_queue) + (1 if frame_decision == FRAME_HUMAN else 0)

        clean_frame_id = _json_safe(frame_id)
        clean_ts = timestamp_s
        ledger_record: dict[str, Any] = {
            "schema": LEDGER_RECORD_SCHEMA,
            "policy_hash": self.policy_hash,
            "window_s": self.window_s,
            "window_source": self.window_source,
            "timestamp_s": clean_ts,
            "frame_id": clean_frame_id,
            "camera_id": camera_id,
            "track_id": track_id,
            "track_key": key,
            "frame_decision": frame_decision,
            "reasons": list(reasons),
            "error": error,
            "fail_closed": bool(fail_closed),
            "candidates": [_ledger_candidate_summary(r) for r in candidate_results],
            "heat_state": _json_safe(heat_state) if heat_state is not None else None,
            "debounce": dict(debounce),
            "alert_candidate_after_debounce": alert,
            "alert_triggered_this_frame": alert_triggered,
            "alert_status": ALERT_STATUS_PENDING if alert else None,
            "human_review_enqueued": frame_decision == FRAME_HUMAN,
            "human_review_queue_id": queue_id,
            "human_review_queue_length": queue_length_after,
            "shadow_only": True,
            "confirmed": False,
            "confirmed_findings": 0,
            "auto_confirm_allowed": False,
            "auto_confirm": False,
            "wired_into_default_pipeline": False,
        }
        entry = self._ledger.append(ledger_record)

        if frame_decision == FRAME_HUMAN:
            queue_entry: dict[str, Any] = {
                "queue_id": queue_id,
                "status": QUEUE_STATUS_PENDING,
                "frame_id": clean_frame_id,
                "timestamp_s": clean_ts,
                "camera_id": camera_id,
                "track_id": track_id,
                "track_key": key,
                "frame_decision": frame_decision,
                "reasons": list(reasons),
                "error": error,
                "ledger_index": entry["index"],
                "record_hash": entry["record_hash"],
                "candidate_summaries": [
                    {
                        "candidate_index": r.get("candidate_index"),
                        "risk_type": r.get("risk_type"),
                        "decision": r.get("decision"),
                        "gate_decision": r.get("gate_decision"),
                        "reasons": _json_safe(r.get("reasons")),
                        "heat_conflict": bool(r.get("heat_conflict")),
                    }
                    for r in candidate_results
                ],
                "shadow_only": True,
                "confirmed": False,
                "confirmed_findings": 0,
                "auto_confirm": False,
            }
            self._human_review_queue.append(queue_entry)
            self._queue_snapshot_cache.append(copy.deepcopy(queue_entry))

        # Capture AFTER the ledger entry and any queue append so index i describes
        # the runtime state immediately after record i.
        self._runtime_checkpoints[entry["index"]] = self._capture_runtime_state()

        result: dict[str, Any] = {
            "schema": FRAME_SCHEMA,
            "module_schema": MODULE_SCHEMA,
            "policy_hash": self.policy_hash,
            "window_s": self.window_s,
            "window_source": self.window_source,
            "timestamp_s": clean_ts,
            "frame_id": clean_frame_id,
            "camera_id": camera_id,
            "track_id": track_id,
            "track_key": key,
            "frame_decision": frame_decision,
            "decision": frame_decision,
            "reasons": list(reasons),
            "n_candidates": len(candidate_results),
            "candidate_results": copy.deepcopy(candidate_results),
            "candidates": copy.deepcopy(candidate_results),
            "heat_state": _json_safe(heat_state) if heat_state is not None else None,
            "debounce": dict(debounce),
            "alert_candidate_after_debounce": alert,
            "alert_triggered_this_frame": alert_triggered,
            "alert_status": ALERT_STATUS_PENDING if alert else None,
            "human_review_enqueued": frame_decision == FRAME_HUMAN,
            "human_review_queue": [],
            "ledger_index": entry["index"],
            "prev_hash": entry["prev_hash"],
            "record_hash": entry["record_hash"],
            "error": error,
            "fail_closed": bool(fail_closed),
            "shadow_only": True,
            "confirmed": False,
            "confirmed_findings": 0,
            "auto_confirm_allowed": False,
            "auto_confirm": False,
            "wired_into_default_pipeline": False,
        }
        safe = _json_safe(result)
        # R9-A-01：_json_safe 的深拷贝会复制整队列（O(n²)）；最后挂懒快照视图（读取时才 copy）
        safe["human_review_queue"] = _QueueSnapshot(self._queue_snapshot_cache, len(self._queue_snapshot_cache))
        return safe

    # -- fail-closed path ---------------------------------------------------- #
    def _fail_closed(self, record: Any, error: str, timestamp_s: float | None = None) -> dict[str, Any]:
        """Fail-closed frame: never raises, never advances heat state, never risks."""
        is_mapping = isinstance(record, Mapping)
        frame_id = record.get("frame_id") if is_mapping else None
        camera_id = _norm_id(record.get("camera_id"), "unknown_camera") if is_mapping else "unknown_camera"
        track_id = _norm_id(record.get("track_id"), "unknown_track") if is_mapping else "unknown_track"

        raw_candidates = record.get("candidates") if is_mapping else None
        candidates_is_list = isinstance(raw_candidates, (list, tuple))
        candidate_entries = list(raw_candidates) if candidates_is_list else []
        if candidates_is_list:
            could_contain_risk = len(candidate_entries) > 0
        elif raw_candidates is None and is_mapping:
            could_contain_risk = False  # provably candidate-free frame (e.g. heat-only)
        else:
            could_contain_risk = True  # malformed candidates field or unparseable record

        frame_decision = FRAME_HUMAN if could_contain_risk else FRAME_NO_CANDIDATE
        candidate_results: list[dict[str, Any]] = []
        if frame_decision == FRAME_HUMAN:
            reasons = ["fail_closed_frame", f"error:{error}", "fail_closed_conservative_no_risk_candidate"]
        else:
            reasons = ["fail_closed_frame_no_candidates", f"error:{error}"]
        for i, c in enumerate(candidate_entries):
            if isinstance(c, Mapping):
                rt_raw = c.get("risk_type")
                rt = rt_raw if isinstance(rt_raw, str) else _json_safe(rt_raw)
                placeholder: dict[str, Any] = {
                    "schema": MODULE_SCHEMA + "-gate-fail-closed",
                    "risk_type": rt if rt is not None else "unknown",
                    "routed_risk_type": rt if isinstance(rt, str) else "unknown",
                    "decision": GATE_HUMAN,
                    "gate_decision": None,
                    "reasons": [f"frame_fail_closed:{error}"],
                    "evidence_used": {},
                    "audit": ["shadow_only=true", "confirmed_findings=0", "fail_closed_not_evaluated"],
                    "policy_hash": self.policy_hash,
                    "candidate_index": i,
                    "heat_conflict": False,
                    "heat": {"applicable": rt == FLAMMABLE, "evaluated": False, "source": "not_evaluated_fail_closed"},
                    "input_evidence_summary": _json_safe(c.get("evidence")),
                    "input_evidence_sha256": _evidence_digest(c.get("evidence")),
                    "error": error,
                    "shadow_only": True,
                    "confirmed": False,
                    "confirmed_findings": 0,
                    "auto_confirm_allowed": False,
                    "auto_confirm": False,
                }
            else:
                placeholder = {
                    "schema": MODULE_SCHEMA + "-gate-fail-closed",
                    "risk_type": "unknown",
                    "routed_risk_type": "unknown",
                    "decision": GATE_HUMAN,
                    "gate_decision": None,
                    "reasons": [f"frame_fail_closed:{error}", "candidate_not_mapping"],
                    "evidence_used": {},
                    "audit": ["shadow_only=true", "confirmed_findings=0", "fail_closed_not_evaluated"],
                    "policy_hash": self.policy_hash,
                    "candidate_index": i,
                    "heat_conflict": False,
                    "heat": {"applicable": False, "evaluated": False, "source": "not_evaluated_fail_closed"},
                    "input_evidence_summary": None,
                    "input_evidence_sha256": None,
                    "error": error,
                    "shadow_only": True,
                    "confirmed": False,
                    "confirmed_findings": 0,
                    "auto_confirm_allowed": False,
                    "auto_confirm": False,
                }
            candidate_results.append(_json_safe(placeholder))

        key = _track_key(camera_id, track_id)
        existing = self._tracks.get(key)
        heat_state = existing["heat_state"].last_state if existing is not None else None

        return self._emit_frame(
            timestamp_s=timestamp_s,
            frame_id=frame_id,
            camera_id=camera_id,
            track_id=track_id,
            candidate_results=candidate_results,
            frame_decision=frame_decision,
            reasons=reasons,
            error=error,
            fail_closed=True,
            heat_state=heat_state,
        )

    # -- main entry points --------------------------------------------------- #
    def _process_frame(self, record: Any) -> dict[str, Any]:
        if not isinstance(record, Mapping):
            return self._fail_closed(record, "record_not_mapping")
        frame_id = record.get("frame_id")
        ts, ts_err = _extract_timestamp(record)
        if ts_err is not None:
            return self._fail_closed(record, ts_err, timestamp_s=None)

        raw_candidates = record.get("candidates", [])
        if raw_candidates is None:
            raw_candidates = []
        if not isinstance(raw_candidates, (list, tuple)):
            return self._fail_closed(record, "candidates_not_list", timestamp_s=ts)
        if any(not isinstance(c, Mapping) for c in raw_candidates):
            return self._fail_closed(record, "candidate_not_mapping", timestamp_s=ts)

        heat_obs = record.get("heat_observation")
        if heat_obs is not None and not isinstance(heat_obs, Mapping):
            return self._fail_closed(record, "invalid_heat_observation", timestamp_s=ts)

        evidence_reused = record.get("evidence_reused", False)
        if evidence_reused is None:
            evidence_reused = False
        if not isinstance(evidence_reused, bool):
            # "false"/"0"/1 are not bools; never let a serialization error silence
            # the debounce counter. r896 ORCH-02.
            return self._fail_closed(record, "invalid_evidence_reused", timestamp_s=ts)

        camera_id = _norm_id(record.get("camera_id"), "unknown_camera")
        track_id = _norm_id(record.get("track_id"), "unknown_track")
        key = _track_key(camera_id, track_id)
        track = self._get_track(key, camera_id, track_id)

        # r896 ORCH-03: replay of an already-seen (camera, track, frame_id) is
        # idempotent: return the previous result, do not append a ledger record
        # and do not increment/reset the debounce streak.
        frame_key = _frame_cache_key(frame_id)
        if frame_key is not None:
            cached = self._recent_frames.get(key, {}).get(frame_key)
            if cached is not None:
                duplicate = copy.deepcopy(cached)
                _qlen = duplicate.pop("human_review_queue_len", None)
                if isinstance(_qlen, int):
                    # R8-A-06：重放要还原「当时的」队列快照（队列只 append，取前缀即可），
                    # 不能拿当前更长的队列（同输入输出不再一致）。
                    duplicate["human_review_queue"] = _QueueSnapshot(self._queue_snapshot_cache, _qlen)
                else:
                    duplicate["human_review_queue"] = _QueueSnapshot(self._queue_snapshot_cache, len(self._queue_snapshot_cache))
                duplicate["duplicate_ignored"] = True
                duplicate["duplicate_of_ledger_index"] = cached.get("ledger_index")
                duplicate["alert_triggered_this_frame"] = False
                return duplicate

        # per-track non-decreasing timeline (frame clock + heat clock)
        last_ts = track["last_frame_ts"]
        if last_ts is None:
            last_ts = track["heat_state"].last_ts
        if last_ts is not None and ts < last_ts:
            return self._fail_closed(record, "timestamp_regression", timestamp_s=ts)

        heat_state_summary: Mapping[str, Any] | None = None
        if heat_obs is not None:
            obs = _json_safe(dict(heat_obs))
            if not isinstance(obs, dict):  # pragma: no cover - defensive
                obs = {}
            # frame timestamp/frame_id are authoritative for the per-track timeline
            obs.pop("ts_ms", None)
            obs["timestamp_s"] = ts
            obs["frame_id"] = _json_safe(frame_id)
            heat_result = track["heat_state"].update(obs)
            if isinstance(heat_result, Mapping) and heat_result.get("error"):
                return self._fail_closed(record, "heat_state_error:" + str(heat_result.get("error")), timestamp_s=ts)
        track["last_frame_ts"] = ts
        heat_state_summary = track["heat_state"].last_state

        candidate_results: list[dict[str, Any]] = []
        for i, raw_candidate in enumerate(raw_candidates):
            candidate_results.append(self._eval_candidate(i, raw_candidate, track["heat_state"], ts))

        frame_decision, reasons = _aggregate_frame(candidate_results)
        result = _emit_safe(
            self,
            timestamp_s=ts,
            frame_id=frame_id,
            camera_id=camera_id,
            track_id=track_id,
            candidate_results=candidate_results,
            frame_decision=frame_decision,
            reasons=reasons,
            error=None,
            fail_closed=False,
            heat_state=heat_state_summary,
            evidence_reused=evidence_reused,
        )
        self._remember_frame_result(key, frame_id, result)
        return result

    def process_frame(self, record: Any) -> dict[str, Any]:
        """Process one structured frame record. Never raises; fail-closed on malformed input."""
        try:
            return self._process_frame(record)
        except Exception as exc:  # ultimate fail-closed guard
            err = f"orchestrator_exception:{type(exc).__name__}"
            try:
                return self._fail_closed(record, err, timestamp_s=None)
            except Exception as exc2:  # pragma: no cover - last resort
                return _last_resort_frame(self, record, f"{err};fallback_exception:{type(exc2).__name__}")

    def process_frames(self, records: Sequence[Any]) -> list[dict[str, Any]]:
        """Process a sequence of structured frame records in order."""
        if isinstance(records, (str, bytes, Mapping)):
            raise TypeError("records must be a sequence of frame records")
        return [self.process_frame(record) for record in records]

    # -- optional ledger-level rollback -------------------------------------- #
    def verify(self) -> dict[str, Any]:
        """Alias for verify_ledger() (ledger integrity check)."""
        return self._ledger.verify()

    def ingest_frame(self, record: Any) -> dict[str, Any]:
        """Alias for process_frame()."""
        return self.process_frame(record)

    def rollback_to(self, record_index: int) -> dict[str, Any]:
        """Truncate the ledger to ``record_index`` inclusive AND restore runtime state.

        r896 ORCH-01: heat/debounce/queue are restored from the checkpoint captured
        after record ``record_index``. Appends after rollback reuse the truncated
        index range consistently, and removed human-review queue entries no longer
        keep dangling ledger_index/record_hash anchors.
        """
        if isinstance(record_index, bool) or not isinstance(record_index, int):
            raise TypeError("record_index must be an int")
        if record_index < 0 or record_index >= len(self._ledger):
            raise ValueError(f"record_index out of range 0..{len(self._ledger) - 1}")
        checkpoint = self._runtime_checkpoints.get(record_index)
        if checkpoint is None:
            raise ValueError(
                f"no runtime checkpoint for record {record_index}; refusing rollback without state restore"
            )
        result = self._ledger.rollback_to(record_index)
        self._restore_runtime_state(checkpoint)
        self._recent_frames.clear()
        for index in [i for i in self._runtime_checkpoints if i > record_index]:
            del self._runtime_checkpoints[index]
        result["runtime_state_rewound"] = True
        result["runtime_state_note"] = (
            f"heat/debounce/human_review_queue restored from runtime checkpoint at record {record_index}"
        )
        result["shadow_only"] = True
        result["confirmed_findings"] = 0
        result["auto_confirm"] = False
        return result


def _emit_safe(orch: ShadowRiskOrchestrator, **kwargs: Any) -> dict[str, Any]:
    """Call _emit_frame; if it unexpectedly fails, let process_frame's guard handle it."""
    return orch._emit_frame(**kwargs)


def _last_resort_frame(orch: ShadowRiskOrchestrator, record: Any, error: str) -> dict[str, Any]:
    """Absolute last-resort frame result if even the fail-closed path threw."""
    return {
        "schema": FRAME_SCHEMA,
        "module_schema": MODULE_SCHEMA,
        "policy_hash": getattr(orch, "policy_hash", "unknown"),
        "window_s": getattr(orch, "window_s", None),
        "window_source": getattr(orch, "window_source", None),
        "timestamp_s": None,
        "frame_id": None,
        "camera_id": "unknown_camera",
        "track_id": "unknown_track",
        "track_key": "unknown_camera::unknown_track",
        "frame_decision": FRAME_HUMAN,
        "decision": FRAME_HUMAN,
        "reasons": ["fail_closed_last_resort", f"error:{error}"],
        "n_candidates": 0,
        "candidate_results": [],
        "heat_state": None,
        "debounce": {"debounce_frames_required": getattr(orch, "debounce_frames", None), "consecutive_risk_frames": 0, "alert_candidate_after_debounce": False, "debounce_state": DEBOUNCE_HUMAN},
        "alert_candidate_after_debounce": False,
        "alert_status": None,
        "alert_triggered_this_frame": False,
        "human_review_enqueued": False,
        "human_review_queue": [],
        "ledger_index": None,
        "prev_hash": None,
        "record_hash": None,
        "error": error,
        "fail_closed": True,
        "shadow_only": True,
        "confirmed": False,
        "confirmed_findings": 0,
        "auto_confirm_allowed": False,
        "auto_confirm": False,
        "wired_into_default_pipeline": False,
    }


def orchestrate(
    frames: Sequence[Any],
    policy: Mapping[str, Any] | None = None,
    window_s: float | None = None,
    debounce_frames: int = 2,
) -> dict[str, Any]:
    """Run a fresh shadow orchestrator over structured frames and return an audit bundle."""
    orch = ShadowRiskOrchestrator(policy=policy, window_s=window_s, debounce_frames=debounce_frames)
    results = orch.process_frames(frames)
    ledger_state = orch.verify_ledger()
    return {
        "schema": RUN_SCHEMA,
        "module_schema": MODULE_SCHEMA,
        "policy_hash": orch.policy_hash,
        "window_s": orch.window_s,
        "window_source": orch.window_source,
        "debounce_frames": orch.debounce_frames,
        "frames": results,
        "n_frames": len(results),
        "ledger": orch.ledger.snapshot(),
        "ledger_verify": ledger_state,
        "human_review_queue": orch.human_review_queue,
        "track_states": orch.track_states,
        "shadow_only": True,
        "confirmed": False,
        "confirmed_findings": 0,
        "auto_confirm_allowed": False,
        "auto_confirm": False,
        "wired_into_default_pipeline": False,
    }


__all__ = [
    "ShadowRiskOrchestrator",
    "EvidenceLedger",
    "verify_ledger",
    "compute_record_hash",
    "canonical_json",
    "sha256_hex",
    "orchestrate",
    "GENESIS_HASH",
    "MODULE_SCHEMA",
    "FRAME_SCHEMA",
    "LEDGER_SCHEMA",
    "RUN_SCHEMA",
    "LEDGER_HASH_ALGORITHM",
    "FRAME_DECISIONS",
    "FRAME_NO_CANDIDATE",
    "FRAME_RISK",
    "FRAME_HUMAN",
    "FRAME_SUPPRESSED",
    "ALERT_AFTER_DEBOUNCE",
    "ALERT_STATUS_PENDING",
    "QUEUE_STATUS_PENDING",
]
