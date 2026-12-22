"""Local JSONL persistence for shadow evidence ledger + human review queue (prototype).

Local-file store: append-only files, idempotency by record_hash / queue_id,
tamper verification, torn-tail quarantine, prefix rollback with backup, and
append-only human review status events. Writers are serialized across store
instances by a process-shared RLock + an OS file lock (single machine only).
Never auto-confirms a finding; not wired into default/default storage.
"""
from __future__ import annotations
import copy, hashlib, json, os, shutil, sqlite3, threading, time, uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Mapping, Optional

try:  # Windows cross-process writer lock
    import msvcrt
except ImportError:  # pragma: no cover - non-Windows
    msvcrt = None
try:  # POSIX cross-process writer lock (CI / dev outside Windows)
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None

try:
    from .autonomous_risk_orchestrator import verify_ledger as _orch_verify_ledger, compute_record_hash as _orch_compute_record_hash
except Exception:  # pragma: no cover
    try:
        from autonomous_risk_orchestrator import verify_ledger as _orch_verify_ledger, compute_record_hash as _orch_compute_record_hash
    except Exception:
        _orch_verify_ledger = None
        _orch_compute_record_hash = None

SCHEMA = "shadow-evidence-store-v1"
GENESIS = "0" * 64
HR_STATUSES = ("pending", "in_review", "closed")
# r841: review/feedback mirror record types appended to the SAME hash chain.
REVIEW_MIRROR_TYPE = "review_action_mirror_r841"
FEEDBACK_MIRROR_TYPE = "feedback_mirror_r841"
MIRROR_TYPES = (REVIEW_MIRROR_TYPE, FEEDBACK_MIRROR_TYPE)
EVENT_STATE_COLUMNS = (
    "event_id", "report_id", "sample_id", "risk_type", "severity", "status",
    "evidence", "bbox", "track_id", "created_at", "reviewer", "review_note",
    "resolution", "finding_json", "reviewed_at",
)
CASE_CORE_FIELDS = (
    "case_id", "report_sample_id", "original_risk_type", "correct_risk_type",
    "correct_risk_types", "note", "reviewer", "created_at", "source",
    "review_id", "event_id", "feedback_id", "review_action", "origin",
)


def _canon(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _chain_hash(prev: str, body: Mapping[str, Any]) -> str:
    return _sha(prev + _canon(body))


def alert_record_digest(row: Mapping[str, Any]) -> str:
    """Canonical digest of an AlertDebouncer alert row (EA-08 run <-> alert binding).

    ``record_digest`` (if embedded later) and the transient ``notification`` field are
    excluded so the digest can be stored both in the row and in the ledger run record.
    """
    body = {k: v for k, v in row.items() if k not in ("record_digest", "notification")}
    return _sha(_canon(body))


def _record_hash_fallback(prev: str, record: Mapping[str, Any]) -> str:
    """Same formula as orchestrator.compute_record_hash (JSON-safe records).

    Used only when the orchestrator import is unavailable; append and verify
    MUST use this single helper (the old verify hashed index+record instead).
    """
    return _sha(prev + _canon(record))


def row_state_digest(state: Mapping[str, Any]) -> str:
    """Canonical digest of the event-row state that a review mirror binds to."""
    return _sha(_canon({key: state.get(key) for key in EVENT_STATE_COLUMNS}))


def case_core_digest(case: Mapping[str, Any]) -> str:
    """Digest of the stable part of a case (withdrawal bookkeeping excluded)."""
    return _sha(_canon({key: case.get(key) for key in CASE_CORE_FIELDS}))


_STORE_PATH_LOCKS: dict[str, threading.RLock] = {}
_STORE_PATH_LOCKS_GUARD = threading.Lock()
_STORE_LOCK_DEPTH = threading.local()


def _lock_store_handle(fh: Any) -> None:
    fh.seek(0)
    if msvcrt is not None:
        msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
    elif fcntl is not None:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)


def _unlock_store_handle(fh: Any) -> None:
    fh.seek(0)
    if msvcrt is not None:
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
    elif fcntl is not None:
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


@contextmanager
def _exclusive_store_lock(root: str | os.PathLike[str]):
    """Serialize writers across instances/processes; re-entrant per thread.

    ``self._lock`` alone is per-instance. A process-wide RLock keyed by the
    store root serializes threads using different instances, and a one-byte OS
    lock on ``.shadow_evidence_store.lock`` serializes other processes. The
    thread-local depth makes nested calls (append_mirror_record ->
    append_ledger_entry) acquire the file lock only once.
    """
    lock_path = Path(root) / ".shadow_evidence_store.lock"
    key = os.path.normcase(os.path.abspath(str(lock_path)))
    with _STORE_PATH_LOCKS_GUARD:
        thread_lock = _STORE_PATH_LOCKS.get(key)
        if thread_lock is None:
            thread_lock = threading.RLock()
            _STORE_PATH_LOCKS[key] = thread_lock
    with thread_lock:
        depths = getattr(_STORE_LOCK_DEPTH, "depths", None)
        if depths is None:
            depths = {}
            _STORE_LOCK_DEPTH.depths = depths
        depth = depths.get(key, 0)
        fh = None
        if depth == 0:
            fh = open(lock_path, "a+b")
            try:
                fh.seek(0, os.SEEK_END)
                if fh.tell() == 0:
                    fh.write(b"\0")
                    fh.flush()
                _lock_store_handle(fh)
            except Exception:
                fh.close()
                raise
        depths[key] = depth + 1
        try:
            yield
        finally:
            depths[key] = depth
            if depth == 0 and fh is not None:
                try:
                    _unlock_store_handle(fh)
                finally:
                    fh.close()


class ShadowEvidenceStore:
    def __init__(self, root: str | os.PathLike[str], *, fsync: bool = True,
                 event_db: Optional[str | os.PathLike[str]] = None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.fsync = bool(fsync)
        self.ledger_path = self.root / "ledger.jsonl"
        self.queue_path = self.root / "human_review_queue.jsonl"
        self.queue_events_path = self.root / "human_review_events.jsonl"
        self.audit_path = self.root / "store_audit.jsonl"
        self.quarantine_dir = self.root / "quarantine"
        self.backup_dir = self.root / "rollback_backups"
        self.bindings_path = self.root / "bindings.json"
        self.event_db: Optional[Path] = Path(event_db).resolve() if event_db else None
        self.project_root: Optional[Path] = (
            self.event_db.parent.parent if self.event_db is not None else None
        )
        self._lock = threading.RLock()
        for p in (self.ledger_path, self.queue_path, self.queue_events_path, self.audit_path):
            if not p.exists():
                p.write_bytes(b"")
        if self.event_db is not None:
            try:
                self.bindings_path.write_text(
                    json.dumps({"event_db": str(self.event_db),
                                "project_root": str(self.project_root)}, ensure_ascii=False),
                    encoding="utf-8",
                )
            except OSError:
                pass
        elif self.bindings_path.exists():
            try:
                binding = json.loads(self.bindings_path.read_text(encoding="utf-8"))
                bound = binding.get("event_db")
                if bound:
                    self.event_db = Path(bound)
                if binding.get("project_root"):
                    self.project_root = Path(binding["project_root"])
            except (OSError, json.JSONDecodeError, AttributeError):
                pass

    # ---------------- low-level append / read -----------------------------
    def _append_line(self, path: Path, obj: Mapping[str, Any]) -> None:
        line = _canon(obj) + "\n"
        with path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(line)
            fh.flush()
            if self.fsync:
                try:
                    os.fsync(fh.fileno())
                except OSError:
                    pass

    def _read_lines(self, path: Path, *, recover_tail: bool = True) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Parse JSONL; a torn/invalid *tail* line is quarantined; invalid middle lines raise."""
        raw = path.read_bytes() if path.exists() else b""
        info: dict[str, Any] = {"path": str(path), "bytes": len(raw), "torn_tail_recovered": False, "quarantine_file": None, "valid_lines": 0}
        if not raw:
            return [], info
        lines = raw.split(b"\n")
        # if file ends with newline, last element is b'' -> ignore
        trailing_newline = raw.endswith(b"\n")
        if trailing_newline:
            lines = lines[:-1]
        entries: list[dict[str, Any]] = []
        for i, ln in enumerate(lines):
            try:
                if not ln.strip():
                    raise ValueError("empty line")
                obj = json.loads(ln.decode("utf-8"))
                if not isinstance(obj, dict):
                    raise ValueError("not an object")
                entries.append(obj)
            except Exception as exc:
                is_last = (i == len(lines) - 1)
                if is_last and recover_tail:
                    self.quarantine_dir.mkdir(parents=True, exist_ok=True)
                    qf = self.quarantine_dir / f"{path.stem}_torn_{int(time.time()*1000)}.log"
                    qf.write_bytes(ln + (b"\n" if not trailing_newline else b""))
                    # rewrite file with only valid prefix
                    good = b"".join(_canon(e).encode("utf-8") + b"\n" for e in entries)
                    tmp = path.with_suffix(path.suffix + ".tmp")
                    tmp.write_bytes(good); os.replace(tmp, path)
                    info.update({"torn_tail_recovered": True, "quarantine_file": str(qf), "torn_error": f"{type(exc).__name__}: {exc}", "valid_lines": len(entries)})
                    return entries, info
                raise ValueError(f"corrupt JSONL at line {i}: {exc}") from exc
        info["valid_lines"] = len(entries)
        return entries, info

    def _audit(self, kind: str, data: Mapping[str, Any]) -> dict[str, Any]:
        prev = GENESIS
        try:
            ev, _ = self._read_lines(self.audit_path, recover_tail=False)
            if ev:
                prev = ev[-1].get("record_hash", GENESIS)
        except Exception:
            prev = GENESIS
        body = {"kind": kind, "time": time.time(), "data": dict(data)}
        rec = {"prev_hash": prev, **body, "record_hash": _chain_hash(prev, body)}
        self._append_line(self.audit_path, rec)
        return rec

    def verify_audit(self) -> dict[str, Any]:
        try:
            ev, _ = self._read_lines(self.audit_path, recover_tail=False)
        except Exception as exc:
            return {"ok": False, "error": str(exc), "n": None}
        prev = GENESIS
        for i, e in enumerate(ev):
            body = {k: e.get(k) for k in ("kind", "time", "data")}
            calc = _chain_hash(prev, body)
            if e.get("prev_hash") != prev or e.get("record_hash") != calc:
                return {"ok": False, "n": len(ev), "first_bad": i, "error": "audit_hash_mismatch"}
            prev = e["record_hash"]
        return {"ok": True, "n": len(ev), "head_hash": prev}

    # ---------------- ledger ------------------------------------------------
    def load_ledger(self, *, recover_tail: bool = True) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        return self._read_lines(self.ledger_path, recover_tail=recover_tail)

    def append_ledger_entry(self, entry: Mapping[str, Any]) -> dict[str, Any]:
        with self._lock, _exclusive_store_lock(self.root):
            if not isinstance(entry, Mapping):
                return {"ok": False, "error": "entry_not_mapping"}
            if not all(k in entry for k in ("index", "prev_hash", "record", "record_hash")):
                return {"ok": False, "error": "entry_missing_required_keys"}
            try:
                existing, _ = self.load_ledger(recover_tail=False)
            except Exception as exc:
                return {"ok": False, "error": f"ledger_corrupt:{exc}"}
            rh = entry.get("record_hash")
            if any(e.get("record_hash") == rh for e in existing):
                return {"ok": True, "idempotent": True, "record_hash": rh, "n": len(existing)}
            expected_idx = len(existing)
            expected_prev = existing[-1]["record_hash"] if existing else GENESIS
            if entry.get("index") != expected_idx or entry.get("prev_hash") != expected_prev:
                return {"ok": False, "error": "non_contiguous_or_prev_hash_mismatch", "expected_index": expected_idx, "expected_prev": expected_prev}
            # orchestrator formula: sha256(prev_hash + canonical_json(record))
            if _orch_compute_record_hash is not None:
                calc = _orch_compute_record_hash(expected_prev, entry["record"])
            else:
                calc = _record_hash_fallback(expected_prev, entry["record"])
            if calc != rh:
                return {"ok": False, "error": "record_hash_mismatch"}
            self._append_line(self.ledger_path, entry)
            self._audit("ledger_entry_appended", {"index": expected_idx, "record_hash": rh})
            return {"ok": True, "idempotent": False, "record_hash": rh, "index": expected_idx}

    def append_mirror_record(self, record: Mapping[str, Any]) -> dict[str, Any]:
        """Append a review/feedback mirror record to the SAME hash chain (r841).

        The record gets ``seq`` = next index so it verifies under the existing
        ``verify_ledger`` rules; audit entries remember which review/feedback
        ids were ever mirrored so a later missing mirror is detectable.
        """
        with self._lock, _exclusive_store_lock(self.root):
            if not isinstance(record, Mapping):
                return {"ok": False, "error": "record_not_mapping"}
            try:
                existing, _ = self.load_ledger(recover_tail=False)
            except Exception as exc:
                return {"ok": False, "error": f"ledger_corrupt:{exc}"}
            idx = len(existing)
            prev = existing[-1]["record_hash"] if existing else GENESIS
            rec = copy.deepcopy(dict(record))
            rec["seq"] = idx
            try:
                if _orch_compute_record_hash is not None:
                    rh = _orch_compute_record_hash(prev, rec)
                else:
                    rh = _record_hash_fallback(prev, rec)
            except Exception as exc:
                return {"ok": False, "error": f"record_not_canonicalizable:{exc}"}
            entry = {"index": idx, "prev_hash": prev, "record": rec, "record_hash": rh}
            res = self.append_ledger_entry(entry)
            if res.get("ok") and not res.get("idempotent"):
                rtype = rec.get("record_type")
                if rtype == REVIEW_MIRROR_TYPE and rec.get("action") not in ("undo", "withdraw"):
                    self._audit("review_mirror_appended", {
                        "review_id": rec.get("review_id"), "event_id": rec.get("event_id"),
                        "action": rec.get("action"), "ledger_index": idx,
                    })
                elif rtype == FEEDBACK_MIRROR_TYPE:
                    self._audit("feedback_mirror_appended", {
                        "feedback_id": rec.get("feedback_id"), "case_id": rec.get("case_id"),
                        "ledger_index": idx,
                    })
                res.update({"index": idx, "record_hash": rh, "entry": entry})
            return res

    def append_run(self, run_result: Mapping[str, Any]) -> dict[str, Any]:
        """Persist all ledger entries + human_review_queue entries from an orchestrate()/ShadowRiskOrchestrator result."""
        if not isinstance(run_result, Mapping):
            return {"ok": False, "error": "run_result_not_mapping"}
        res = {"ok": True, "ledger": {"added": 0, "idempotent": 0, "errors": []}, "queue": {"added": 0, "idempotent": 0, "errors": []}}
        for e in run_result.get("ledger", []) or []:
            r = self.append_ledger_entry(e)
            if r.get("ok"):
                res["ledger"]["idempotent" if r.get("idempotent") else "added"] += 1
            else:
                res["ledger"]["errors"].append(r)
        for q in run_result.get("human_review_queue", []) or []:
            r = self.append_queue_entry(q)
            if r.get("ok"):
                res["queue"]["idempotent" if r.get("idempotent") else "added"] += 1
            else:
                res["queue"]["errors"].append(r)
        if res["ledger"]["errors"] or res["queue"]["errors"]:
            res["ok"] = False
        return res

    def append_frame_result(self, frame_result: Mapping[str, Any]) -> dict[str, Any]:
        """Convenience: persist the human-review queue entry referenced by one frame result.

        For full ledger entries pass an orchestrator ledger entry to append_ledger_entry()
        or use append_run(); frame results alone do not carry the nested full ledger record.
        """
        if not isinstance(frame_result, Mapping):
            return {"ok": False, "error": "frame_result_not_mapping"}
        if frame_result.get("human_review_enqueued"):
            qid = frame_result.get("human_review_queue_id")
            qlist = frame_result.get("human_review_queue") or []
            q = None
            for x in qlist:
                if not isinstance(x, Mapping):
                    continue
                if (qid is not None and x.get("queue_id") == qid) or (
                    frame_result.get("record_hash") is not None and x.get("record_hash") == frame_result.get("record_hash")
                ) or (
                    frame_result.get("ledger_index") is not None and x.get("ledger_index") == frame_result.get("ledger_index")
                ):
                    q = x
                    break
            if q is None:
                return {"ok": False, "error": "queue_entry_not_found_in_frame_result"}
            return self.append_queue_entry(q)
        return {"ok": True, "noop": True, "reason": "no_human_review_enqueued"}

    def verify_ledger(self, *, event_db: Optional[str | os.PathLike[str]] = None,
                      verify_bindings: bool = True, recover_tail: bool = False) -> dict[str, Any]:
        """Verify the hash chain without rewriting the ledger by default.

        A torn tail is corruption evidence for verification. Callers that really
        want the legacy quarantine/repair behaviour must opt in with
        ``recover_tail=True`` (``load_ledger(recover_tail=True)`` does that).
        """
        try:
            entries, info = self.load_ledger(recover_tail=recover_tail)
        except Exception as exc:
            return {"ok": False, "error": str(exc), "n": 0}
        if _orch_verify_ledger is not None:
            v = _orch_verify_ledger(entries)
            v["store_recovery"] = info
        else:
            # fallback own verification
            prev = GENESIS
            v = {"ok": True, "n_records": len(entries), "head_hash": prev,
                 "errors": [], "first_bad_index": None, "store_recovery": info}
            for i, e in enumerate(entries):
                rec = e.get("record")
                hash_ok = (isinstance(rec, Mapping)
                           and e.get("record_hash") == _record_hash_fallback(prev, rec))
                if (e.get("index") != i or e.get("prev_hash") != prev
                        or not hash_ok or (isinstance(rec, Mapping) and rec.get("seq") != i)):
                    v.update({"ok": False, "first_bad_index": i,
                              "errors": [{"index": i, "error": "record_hash_mismatch"}]})
                    break
                prev = e["record_hash"]
            v["head_hash"] = prev
        if verify_bindings:
            try:
                rb = self.verify_review_bindings(event_db=event_db, entries=entries)
            except Exception as exc:  # never let binding check crash verify
                rb = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "errors": []}
            v["review_bindings"] = rb
            if not rb.get("ok"):
                v["ok"] = False
                if v.get("first_bad_index") is None and rb.get("first_bad_index") is not None:
                    v["first_bad_index"] = rb["first_bad_index"]
                v.setdefault("errors", [])
                for item in rb.get("errors") or []:
                    v["errors"].append({**item, "scope": "review_bindings"})
        return v

    # ---------------- review / feedback binding verification ----------------
    @staticmethod
    def _load_event_tables(event_db: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
        uri = event_db.resolve().as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            events = ({row["event_id"]: dict(row) for row in conn.execute("SELECT * FROM events")}
                      if "events" in tables else {})
            actions = ({row["action_id"]: dict(row)
                        for row in conn.execute("SELECT * FROM human_review_actions")}
                       if "human_review_actions" in tables else {})
            # EA-05: independent tail-truncation anchor. Older DBs do not have this table;
            # absent table means legacy reviews are classified exactly as before.
            anchors = ({row["review_id"]: dict(row) for row in conn.execute("SELECT * FROM evidence_review_anchors")}
                       if "evidence_review_anchors" in tables else {})
        finally:
            conn.close()
        return events, actions, anchors

    def verify_review_bindings(self, *, event_db: Optional[str | os.PathLike[str]] = None,
                               entries: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
        """Verify the review/feedback mirror records against the live EventStore.

        Covers: mirror fields, before/after state digests vs ``human_review_actions``,
        the current ``events`` row digest vs the latest mirror for that event
        (tampering a reviewed row -> fail), undo linkage, action coverage and
        existence/linkage of the produced case + strategy draft.
        """
        res: dict[str, Any] = {
            "ok": True, "checked": 0, "review_mirrors": 0, "feedback_mirrors": 0,
            "events_covered": 0, "errors": [], "first_bad_index": None,
            "coverage": {}, "event_db": None, "note": "",
        }
        if entries is None:
            try:
                entries, _ = self.load_ledger(recover_tail=False)
            except Exception as exc:
                res.update({"ok": False, "error": f"ledger_corrupt:{exc}"})
                return res
        mirrors: list[tuple[int, dict[str, Any]]] = []
        for e in entries or []:
            if not isinstance(e, Mapping):
                continue
            rec = e.get("record")
            if isinstance(rec, Mapping) and rec.get("record_type") in MIRROR_TYPES:
                mirrors.append((int(e.get("index", -1)), dict(rec)))
        review_mirrors = [(i, r) for i, r in mirrors if r.get("record_type") == REVIEW_MIRROR_TYPE]
        feedback_mirrors = [(i, r) for i, r in mirrors if r.get("record_type") == FEEDBACK_MIRROR_TYPE]
        res.update({"checked": len(mirrors), "review_mirrors": len(review_mirrors),
                    "feedback_mirrors": len(feedback_mirrors)})

        def bad(index: Optional[int], code: str, detail: Any = None) -> None:
            res["ok"] = False
            if index is not None and res["first_bad_index"] is None:
                res["first_bad_index"] = index
            item: dict[str, Any] = {"index": index, "error": code}
            if detail is not None:
                item["detail"] = detail
            res["errors"].append(item)

        audit_rows: list[dict[str, Any]] = []
        audit_error: Optional[str] = None
        try:
            audit_rows, _ = self._read_lines(self.audit_path, recover_tail=False)
        except Exception as exc:
            audit_rows = []
            audit_error = f"{type(exc).__name__}: {exc}"
        ever_appended = {str((e.get("data") or {}).get("review_id") or "")
                         for e in audit_rows if e.get("kind") == "review_mirror_appended"} - {""}
        ever_fb = {str((e.get("data") or {}).get("feedback_id") or "")
                   for e in audit_rows if e.get("kind") == "feedback_mirror_appended"} - {""}
        rolled_back: set[str] = set()
        rolled_back_fb: set[str] = set()
        for e in audit_rows:
            if e.get("kind") == "ledger_rolled_back":
                data = e.get("data") or {}
                rolled_back.update(str(x) for x in (data.get("removed_review_ids") or []))
                rolled_back_fb.update(str(x) for x in (data.get("removed_feedback_ids") or []))

        if audit_error is not None:
            # Audit is the only history used to detect deleted mirrors. If it
            # is unreadable we cannot silently treat every action as legacy.
            bad(None, "audit_read_failed", detail=audit_error)
            return res

        # EA-06: the audit log grants rollback waivers and mirror-existence history,
        # so validate its hash chain before trusting either. A forged trailing
        # ledger_rolled_back row must never turn a missing mirror into "legally rolled back".
        audit_check = self.verify_audit()
        if not audit_check.get("ok"):
            bad(None, "audit_hash_mismatch", detail=audit_check)

        db_path = Path(event_db).resolve() if event_db else self.event_db
        res["event_db"] = str(db_path) if db_path else None
        events: Optional[dict[str, dict[str, Any]]] = None
        actions: Optional[dict[str, dict[str, Any]]] = None
        anchors: dict[str, dict[str, Any]] = {}
        if not db_path or not Path(db_path).exists():
            if not mirrors and not ever_appended and not ever_fb:
                res["note"] = "no review/feedback mirror records in ledger"
                return res
            bad(None, "event_db_missing", detail=str(db_path))
        else:
            try:
                events, actions, anchors = self._load_event_tables(db_path)
            except Exception as exc:
                bad(None, "event_db_unreadable", detail=f"{type(exc).__name__}: {exc}")
            if not mirrors and not ever_appended and not ever_fb and not anchors:
                res["note"] = "no review/feedback mirror records in ledger"
                return res
        res["anchors"] = len(anchors)

        by_event: dict[str, list[tuple[int, dict[str, Any]]]] = {}
        for idx, rec in review_mirrors:
            action = str(rec.get("action") or "")
            event_id = str(rec.get("event_id") or "")
            if action == "withdraw":
                # administrative withdrawal of a feedback draft: touches draft/case files only
                # (an empty review_id is legitimate here; validate withdraw fields)
                for key in ("reviewer", "reviewed_at", "draft_version"):
                    if not rec.get(key):
                        bad(idx, "withdraw_mirror_missing_field", detail=key)
                if not (rec.get("withdrawn_review_id") or rec.get("feedback_id") or rec.get("case_ids")):
                    bad(idx, "withdraw_mirror_missing_target")
                continue
            by_event.setdefault(event_id, []).append((idx, rec))
            for key in ("event_id", "review_id", "action", "before_sha256", "after_sha256", "reviewed_at"):
                if not rec.get(key):
                    bad(idx, "mirror_missing_field", detail=key)
            if actions is None:
                continue
            if action == "undo":
                target = str(rec.get("undone_review_id") or "")
                act = actions.get(target)
                if act is None:
                    bad(idx, "undo_target_action_missing", detail=target)
                    continue
                if str(act.get("undo_review_id") or "") != str(rec.get("review_id") or ""):
                    bad(idx, "undo_review_id_mismatch")
                if act.get("event_id") != event_id:
                    bad(idx, "undo_event_mismatch")
                if act.get("undone_at") != rec.get("reviewed_at"):
                    bad(idx, "undo_time_mismatch")
                try:
                    if row_state_digest(json.loads(act.get("after_json") or "{}")) != rec.get("before_sha256"):
                        bad(idx, "undo_before_digest_mismatch")
                    if row_state_digest(json.loads(act.get("before_json") or "{}")) != rec.get("after_sha256"):
                        bad(idx, "undo_after_digest_mismatch")
                except (TypeError, ValueError, json.JSONDecodeError):
                    bad(idx, "undo_action_json_corrupt")
            else:
                act = actions.get(str(rec.get("review_id") or ""))
                if act is None:
                    bad(idx, "review_action_missing", detail=rec.get("review_id"))
                    continue
                if act.get("event_id") != event_id:
                    bad(idx, "review_event_mismatch")
                if act.get("action") != action:
                    bad(idx, "review_action_mismatch")
                if act.get("reviewer") != rec.get("reviewer"):
                    bad(idx, "review_reviewer_mismatch")
                if act.get("created_at") != rec.get("reviewed_at"):
                    bad(idx, "review_time_mismatch")
                try:
                    if row_state_digest(json.loads(act.get("before_json") or "{}")) != rec.get("before_sha256"):
                        bad(idx, "before_digest_mismatch")
                    if row_state_digest(json.loads(act.get("after_json") or "{}")) != rec.get("after_sha256"):
                        bad(idx, "after_digest_mismatch")
                except (TypeError, ValueError, json.JSONDecodeError):
                    bad(idx, "action_json_corrupt")

        # current events row must equal the latest mirror's after-state for that event
        if events is not None:
            res["events_covered"] = len(by_event)
            for event_id, items in by_event.items():
                latest_idx, latest = max(items, key=lambda item: item[0])
                live = events.get(event_id)
                if live is None:
                    bad(latest_idx, "event_missing", detail=event_id)
                    continue
                try:
                    if row_state_digest(live) != latest.get("after_sha256"):
                        bad(latest_idx, "live_event_digest_mismatch",
                            detail={"event_id": event_id,
                                    "message": "events row changed after the last mirrored review"})
                except Exception as exc:  # noqa: BLE001
                    bad(latest_idx, "live_event_digest_error", detail=str(exc))

        # action coverage: every human_review_actions row needs a submit mirror,
        # unless it predates the mirror feature (legacy) or was removed by an
        # audited ShadowEvidenceStore.rollback_to.
        if actions is not None:
            mirror_action_ids = {str(rec.get("review_id") or "") for _, rec in review_mirrors
                                 if rec.get("action") not in ("undo", "withdraw")}
            covered, legacy, missing, rolled = 0, [], [], []
            anchored_ids = set(anchors)
            for aid, act in actions.items():
                if aid in mirror_action_ids:
                    covered += 1
                elif aid in rolled_back:
                    rolled.append(aid)
                elif aid in anchored_ids:
                    # EA-05: DB-side anchor says this review was mirrored. Even if both
                    # local tails were truncated, its missing mirror must fail verification.
                    missing.append(aid)
                elif aid in ever_appended:
                    missing.append(aid)
                else:
                    legacy.append(aid)
            res["coverage"] = {
                "actions_in_db": len(actions), "actions_covered": covered,
                "rolled_back_by_store": len(rolled), "legacy_unmirrored": len(legacy),
                "missing_mirrors": missing,
            }
            for aid in missing:
                bad(None, "action_mirror_missing", detail=aid)
            # EA-05: an anchor must still point at the exact record_hash that was mirrored.
            mirror_hash_by_index = {e.get("index"): e.get("record_hash") for e in entries or []
                                    if isinstance(e, Mapping)}
            for aid, anchor in anchors.items():
                if aid in rolled_back:
                    continue
                hits = [(i, rec) for i, rec in review_mirrors
                        if str(rec.get("review_id") or "") == aid]
                if not hits:
                    # For review actions the coverage loop above already reports it; anchors
                    # for undo/review ids without an action row intentionally stay advisory.
                    continue
                expected_hash = str(anchor.get("record_hash") or "")
                expected_idx = anchor.get("ledger_index")
                if expected_hash and not any(str(mirror_hash_by_index.get(i) or "") == expected_hash
                                              for i, _ in hits):
                    bad(hits[0][0], "anchor_hash_mismatch", detail=aid)
                if expected_idx is not None and not any(i == expected_idx for i, _ in hits):
                    bad(hits[0][0], "anchor_index_mismatch", detail=aid)
            # undo mirrors also need to be accounted for: an undo_review_id in
            # event_reviews that is not in the ledger is suspicious when its
            # target action is mirrored and not listed as rolled back.
            try:
                conn = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True, timeout=10)
                conn.row_factory = sqlite3.Row
                try:
                    undo_rows = [dict(r) for r in conn.execute(
                        "SELECT review_id,event_id,reviewed_at FROM event_reviews WHERE action='undo'")]
                finally:
                    conn.close()
                mirror_undo_ids = {str(rec.get("review_id") or "") for _, rec in review_mirrors
                                   if rec.get("action") == "undo"}
                for row in undo_rows:
                    if row["review_id"] in mirror_undo_ids:
                        continue
                    if row["review_id"] in rolled_back:
                        continue
                    target = next((a for a in actions.values()
                                   if a.get("undo_review_id") == row["review_id"]), None)
                    if target is not None and (target.get("action_id") in mirror_action_ids
                                               and target.get("action_id") not in rolled_back):
                        bad(None, "undo_mirror_missing", detail=row["review_id"])
            except Exception:
                pass

        # produced assets (case + draft) must still exist and stay linked
        # assets (cases / versions) live under the bound project root even when the
        # caller verifies against a COPY of events.sqlite3 from another directory
        root = self.project_root or (db_path.parent.parent if db_path else None)
        cases_by_id: dict[str, dict[str, Any]] = {}
        if root is not None:
            try:
                loaded = json.loads((root / "memory" / "cases.json").read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    cases_by_id = {str(c.get("case_id")): c for c in loaded if isinstance(c, dict)}
            except (OSError, json.JSONDecodeError):
                pass

            def check_draft(idx: int, version: str, *, review_id: str = "",
                            feedback_id: str = "", case_id: str = "") -> None:
                if not version or not (review_id or feedback_id or case_id):
                    return
                path = root / "versions" / f"strategy_{version}.json"
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    bad(idx, "feedback_draft_missing", detail={"version": version})
                    return
                linked = False
                for e in (data.get("change_log") or []):
                    if not isinstance(e, dict) or e.get("to") != version:
                        continue
                    if review_id and e.get("review_id") == review_id:
                        linked = True
                    if feedback_id and e.get("feedback_id") == feedback_id:
                        linked = True
                    if case_id and case_id in (e.get("case_ids") or []):
                        linked = True
                    if linked:
                        break
                if not linked:
                    bad(idx, "feedback_draft_link_mismatch", detail={"version": version})

            def check_case(idx: int, case_id: str, review_id: str = "", feedback_id: str = "",
                           digest: str = "") -> None:
                if not case_id:
                    return
                case = cases_by_id.get(case_id)
                if case is None:
                    bad(idx, "feedback_case_missing", detail=case_id)
                    return
                if review_id and case.get("review_id") not in (None, "", review_id):
                    bad(idx, "feedback_case_review_mismatch", detail=case_id)
                if feedback_id and case.get("feedback_id") not in (None, "", feedback_id):
                    bad(idx, "feedback_case_id_mismatch", detail=case_id)
                if digest and case_core_digest(case) != digest:
                    bad(idx, "feedback_case_digest_mismatch", detail=case_id)

            for idx, rec in review_mirrors:
                fb = rec.get("feedback")
                if not isinstance(fb, dict) or not fb.get("ok", True):
                    continue
                check_case(idx, str(fb.get("case_id") or ""), review_id=str(rec.get("review_id") or ""),
                           digest=str(fb.get("case_sha256") or ""))
                check_draft(idx, str(fb.get("draft_version") or ""),
                            review_id=str(rec.get("review_id") or ""),
                            case_id=str(fb.get("case_id") or ""))
            for idx, rec in review_mirrors:
                if rec.get("action") != "withdraw":
                    continue
                version = str(rec.get("draft_version") or "")
                path = root / "versions" / f"strategy_{version}.json"
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    bad(idx, "withdraw_draft_missing", detail={"version": version})
                    data = None
                if data is not None:
                    entry = next((e for e in (data.get("change_log") or [])
                                  if isinstance(e, dict) and e.get("to") == version), {})
                    if entry.get("status") != "withdrawn":
                        bad(idx, "withdraw_draft_not_withdrawn", detail={"version": version})
                for cid in rec.get("case_ids") or []:
                    case = cases_by_id.get(str(cid))
                    if case is None or not case.get("withdrawn"):
                        bad(idx, "withdraw_case_not_withdrawn", detail={"case_id": cid})
            for idx, rec in feedback_mirrors:
                for key in ("feedback_id", "case_id"):
                    if not rec.get(key):
                        bad(idx, "feedback_mirror_missing_field", detail=key)
                check_case(idx, str(rec.get("case_id") or ""), feedback_id=str(rec.get("feedback_id") or ""),
                           digest=str(rec.get("case_sha256") or ""))
                if rec.get("draft_version"):
                    check_draft(idx, str(rec.get("draft_version") or ""),
                                feedback_id=str(rec.get("feedback_id") or ""),
                                case_id=str(rec.get("case_id") or ""))
            fb_mirror_ids = {str(rec.get("feedback_id") or "") for _, rec in feedback_mirrors}
            missing_fb = sorted(x for x in (ever_fb - fb_mirror_ids - rolled_back_fb) if x)
            for fid in missing_fb:
                bad(None, "feedback_mirror_missing", detail=fid)

        return res

    def verify_alert_bindings(self, *, entries: Optional[list[dict[str, Any]]] = None,
                              alerts_path: Optional[str | os.PathLike[str]] = None) -> dict[str, Any]:
        """EA-08: bind ledger run records to the online AlertDebouncer alert rows.

        The run record contains the alert_id + canonical digest of the alert row at trigger
        time. A missing/tampered/deleted alert row therefore fails evidence verification.
        Every reference must carry a matching digest (R11-EVAL-03; digest-less refs fail).
        """
        res: dict[str, Any] = {"ok": True, "checked": 0, "referenced_alerts": 0, "errors": []}
        if entries is None:
            try:
                entries, _ = self.load_ledger(recover_tail=False)
            except Exception as exc:
                return {**res, "ok": False, "errors": [{"error": "ledger_corrupt", "detail": str(exc)}]}
        refs: dict[str, list[tuple[Any, str]]] = {}
        for e in entries or []:
            if not isinstance(e, Mapping):
                continue
            rec = e.get("record")
            if not isinstance(rec, Mapping) or rec.get("record_type") != "analysis_run_r884":
                continue
            alert = rec.get("alert")
            if not isinstance(alert, Mapping):
                continue
            aid = str(alert.get("alert_id") or "").strip()
            if not aid:
                continue
            refs.setdefault(aid, []).append((e.get("index"), str(alert.get("record_digest") or "")))
        res["referenced_alerts"] = len(refs)
        if alerts_path is None:
            root = self.project_root or (self.event_db.parent.parent if self.event_db else None)
            if root is None:
                # No local alerts file can be inspected. Keep the old success for a legacy
                # store with no event_db, but an explicit reference still needs a path.
                if refs:
                    res["ok"] = False
                    res["errors"].append({"error": "alerts_path_unavailable"})
                return res
            alerts_path = Path(root) / "reports" / "alerts_r884" / "alerts.jsonl"
        else:
            alerts_path = Path(alerts_path)
        rows: dict[str, dict[str, Any]] = {}
        if alerts_path.exists():
            try:
                for line_no, line in enumerate(alerts_path.read_text(encoding="utf-8").splitlines(), 1):
                    if not line.strip():
                        continue
                    row = json.loads(line)
                    if not isinstance(row, dict) or not str(row.get("alert_id") or "").strip():
                        res["ok"] = False
                        res["errors"].append({"error": "alert_row_invalid", "detail": f"line:{line_no}"})
                        continue
                    aid = str(row["alert_id"]).strip()
                    if aid in rows:
                        # The alerts file is append-only; two rows with the same id would let
                        # one forged copy ride on the other's ledger reference/digest.
                        res["ok"] = False
                        res["errors"].append({"error": "alert_duplicate", "detail": aid})
                        continue
                    rows[aid] = row
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                res["ok"] = False
                res["errors"].append({"error": "alerts_read_failed", "detail": f"{type(exc).__name__}: {exc}"})
                return res
        for aid, ref_list in refs.items():
            row = rows.get(aid)
            if row is None:
                res["ok"] = False
                res["errors"].append({"error": "alert_missing", "detail": aid})
                continue
            res["checked"] += 1
            actual = alert_record_digest(row)
            # R11-EVAL-03：逐条引用核对 digest（之前任一匹配就全过 → good+wrong 也能过）
            for _, digest in ref_list:
                if not digest:
                    res["ok"] = False
                    res["errors"].append({"error": "alert_digest_missing", "detail": aid})
                    break
                if digest != actual:
                    res["ok"] = False
                    res["errors"].append({"error": "alert_digest_mismatch", "detail": aid})
                    break
        # EA-11: reverse direction. Every alert row must be referenced by at least one
        # analysis_run_r884 ledger record; a fresh forged row (or a preseeded file with
        # no ledger at all) is never evidence and must not be reported as trusted.
        for aid in rows:
            if aid not in refs:
                res["ok"] = False
                res["errors"].append({"error": "alert_unreferenced", "detail": aid})
        return res

    def _plan_alert_rewind(self, removed: list[Mapping[str, Any]]) -> dict[str, Any]:
        """EA-09: compute the AlertDebouncer alerts/state rewind for removed run records."""
        root = self.project_root
        if root is None:
            return {"needed": False}
        removed_alert_ids: set[str] = set()
        removed_cameras: set[str] = set()
        for entry in removed:
            rec = entry.get("record") if isinstance(entry, Mapping) else None
            if not isinstance(rec, Mapping) or rec.get("record_type") != "analysis_run_r884":
                continue
            alert = rec.get("alert")
            if not isinstance(alert, Mapping):
                continue
            aid = str(alert.get("alert_id") or "").strip()
            if aid:
                removed_alert_ids.add(aid)
            cam = str(alert.get("camera_id") or "").strip()
            if cam:
                removed_cameras.add(cam)
        if not removed_alert_ids and not removed_cameras:
            return {"needed": False}
        base = root / "reports" / "alerts_r884"
        alerts_path, state_path = base / "alerts.jsonl", base / "state.json"
        rows: list[dict[str, Any]] = []
        if alerts_path.exists():
            rows = [json.loads(line) for line in alerts_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        new_rows = [row for row in rows if str(row.get("alert_id") or "") not in removed_alert_ids]
        state: Optional[dict[str, Any]] = None
        changed: list[str] = []
        if state_path.exists():
            loaded = json.loads(state_path.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("alert state is not an object")
            state = loaded
            cameras = state.get("cameras") if isinstance(state.get("cameras"), dict) else {}
            for cid, cam in cameras.items():
                if not isinstance(cam, dict):
                    continue
                aid = str(cam.get("active_alert_id") or "")
                if cid in removed_cameras or (aid and aid in removed_alert_ids):
                    cam.update({
                        "streak": 0, "alert_active": False, "active_alert_id": None,
                        "active_alert_digest": None, "last_report_id": "", "last_decision": "",
                        "last_frame_hash": "", "streak_risk_types": [],
                    })
                    changed.append(str(cid))
        return {"needed": True, "alerts_path": str(alerts_path), "state_path": str(state_path),
                "new_rows": new_rows, "state": state, "changed_cameras": changed,
                "removed_alert_ids": sorted(removed_alert_ids)}

    def _apply_alert_rewind(self, plan: Mapping[str, Any]) -> dict[str, Any]:
        if not plan.get("needed"):
            return {"skipped": True}
        alerts_path = Path(str(plan["alerts_path"]))
        state_path = Path(str(plan["state_path"]))
        state = plan.get("state")
        # Stage both renderings first; do not leave a half-written state.json.
        alerts_tmp = alerts_path.with_name(alerts_path.name + ".rewind.tmp")
        state_tmp = state_path.with_name(state_path.name + ".rewind.tmp")
        try:
            alerts_path.parent.mkdir(parents=True, exist_ok=True)
            text = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                           for row in plan.get("new_rows") or [])
            alerts_tmp.write_text(text, encoding="utf-8")
            if isinstance(state, Mapping):
                state_tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if alerts_path.exists() or alerts_tmp.exists():
                os.replace(alerts_tmp, alerts_path)
            if isinstance(state, Mapping):
                os.replace(state_tmp, state_path)
        except OSError as exc:
            for tmp in (alerts_tmp, state_tmp):
                try:
                    tmp.unlink()
                except OSError:
                    pass
            return {"ok": False, "error": f"alert_rewind_failed:{exc}"}
        return {"ok": True, "changed_cameras": list(plan.get("changed_cameras") or []),
                "removed_alert_ids": list(plan.get("removed_alert_ids") or [])}

    def rollback_to(self, record_index: int) -> dict[str, Any]:
        """Keep ledger entries with index <= record_index (inclusive); backup old file; audit rollback.

        r841 G3: the human-review queue + append-only status events are rewound to
        the same point (entries/status marks anchored to a ledger index beyond the
        cut are dropped), and a tampered current ledger is refused instead of
        being truncated (EA-01). Backups are unique per call (EA-02).
        """
        with self._lock, _exclusive_store_lock(self.root):
            try:
                entries, _ = self.load_ledger(recover_tail=False)
            except Exception as exc:
                return {"ok": False, "error": str(exc)}
            if not isinstance(record_index, int) or isinstance(record_index, bool) or record_index < -1:
                return {"ok": False, "error": "invalid_record_index"}
            if record_index >= len(entries):
                return {"ok": False, "error": "record_index_out_of_range", "n": len(entries)}
            old_head = len(entries) - 1
            chain = self.verify_ledger(verify_bindings=False)
            if not chain.get("ok"):
                # EA-01: never "repair" a broken chain by silently truncating it.
                return {"ok": False, "error": "ledger_verify_failed", "verify": chain,
                        "note": "refusing to roll back a ledger that does not verify"}
            # Read + validate every input before touching any live file. A
            # corrupt queue used to return an error after the ledger had
            # already been truncated, leaving ledger/queue inconsistent.
            try:
                q_before, _ = self._read_lines(self.queue_path, recover_tail=False)
                ev_before, _ = self._read_lines(self.queue_events_path, recover_tail=False)
            except Exception as exc:
                return {"ok": False, "error": f"queue_read_failed:{exc}", "verify": chain}

            keep = [e for e in entries if e.get("index", -1) <= record_index]
            removed = [e for e in entries if e.get("index", -1) > record_index]
            removed_review_ids = sorted({
                str(e["record"].get("review_id")) for e in removed
                if isinstance(e.get("record"), Mapping)
                and e["record"].get("record_type") == REVIEW_MIRROR_TYPE
                and e["record"].get("action") != "undo" and e["record"].get("review_id")
            })
            removed_feedback_ids = sorted({
                str(e["record"].get("feedback_id")) for e in removed
                if isinstance(e.get("record"), Mapping)
                and e["record"].get("record_type") == FEEDBACK_MIRROR_TYPE
                and e["record"].get("feedback_id")
            })
            # EA-09: also rewind the online AlertDebouncer alert rows + per-camera state
            # for the run records being removed. Plan/read before touching any live file.
            try:
                alert_plan = self._plan_alert_rewind(removed)
            except Exception as exc:
                return {"ok": False, "error": f"alert_state_read_failed:{type(exc).__name__}: {exc}",
                        "verify": chain}
            # ---- rewind human-review queue + status events to the same point ----
            def _anchor(item: Mapping[str, Any], default: int) -> int:
                for key in ("_ledger_head_index", "ledger_index"):
                    value = item.get(key)
                    if isinstance(value, int) and not isinstance(value, bool):
                        return value
                return default

            q_keep = [q for q in q_before if _anchor(q, old_head) <= record_index]
            ev_keep = [e for e in ev_before if _anchor(e, old_head) <= record_index]

            stamp = f"{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"
            bak = self.backup_dir / f"ledger_before_rollback_{stamp}.jsonl"
            q_bak = self.backup_dir / f"queue_before_rollback_{stamp}.jsonl"
            ev_bak = self.backup_dir / f"queue_events_before_rollback_{stamp}.jsonl"
            try:
                self.backup_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(self.ledger_path, bak)
                shutil.copy2(self.queue_path, q_bak)
                shutil.copy2(self.queue_events_path, ev_bak)
            except OSError as exc:
                return {"ok": False, "error": f"backup_failed:{exc}", "verify": chain}

            # Stage all three replacements first, then swap them in. This
            # keeps read/parse failures from partially rolling back the store.
            staged = [
                (self.ledger_path, self.ledger_path.with_suffix(".jsonl.tmp"), keep),
                (self.queue_path, self.queue_path.with_suffix(".jsonl.tmp"), q_keep),
                (self.queue_events_path, self.queue_events_path.with_suffix(".jsonl.tmp"), ev_keep),
            ]
            try:
                for _path, tmp, rows in staged:
                    tmp.write_bytes(b"".join(_canon(r).encode("utf-8") + b"\n" for r in rows))
            except OSError as exc:
                for _path, tmp, _rows in staged:
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
                return {"ok": False, "error": f"rollback_stage_failed:{exc}", "verify": chain}
            try:
                for path, tmp, _rows in staged:
                    os.replace(tmp, path)
            except OSError as exc:
                for src, dst in ((bak, self.ledger_path), (q_bak, self.queue_path),
                                 (ev_bak, self.queue_events_path)):
                    try:
                        shutil.copy2(src, dst)
                    except OSError:
                        pass
                for _path, tmp, _rows in staged:
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
                return {"ok": False, "error": f"rollback_replace_failed:{exc}", "verify": chain}
            alert_rewind = self._apply_alert_rewind(alert_plan)
            self._audit("ledger_rolled_back", {
                "record_index": record_index, "kept": len(keep), "backup": str(bak),
                "removed_review_ids": removed_review_ids,
                "removed_feedback_ids": removed_feedback_ids,
                "queue_before": len(q_before), "queue_kept": len(q_keep),
                "queue_events_before": len(ev_before), "queue_events_kept": len(ev_keep),
                "queue_backup": str(q_bak), "queue_events_backup": str(ev_bak),
                "removed_alert_ids": list(alert_plan.get("removed_alert_ids") or []),
                "alert_rewind": alert_rewind,
            })
            if isinstance(alert_rewind, Mapping) and alert_rewind.get("ok") is False:
                # R2-EV-08：ledger 已截断但 alert 状态没回卷 → 顶层必须 ok=False，调用方才知道要重试/告警。
                return {
                    "ok": False, "partial": True,
                    "error": f"alert_rewind_failed:{alert_rewind.get('error') or 'unknown'}",
                    "kept": len(keep), "backup": str(bak),
                    "verify": self.verify_ledger(),
                    "queue": {"before": len(q_before), "kept": len(q_keep),
                              "dropped": len(q_before) - len(q_keep)},
                    "queue_events": {"before": len(ev_before), "kept": len(ev_keep),
                                     "dropped": len(ev_before) - len(ev_keep)},
                    "queue_backup": str(q_bak), "queue_events_backup": str(ev_bak),
                    "removed_review_ids": removed_review_ids,
                    "removed_feedback_ids": removed_feedback_ids,
                    "alert_rewind": alert_rewind,
                }
            return {
                "ok": True, "kept": len(keep), "backup": str(bak),
                "verify": self.verify_ledger(),
                "queue": {"before": len(q_before), "kept": len(q_keep),
                          "dropped": len(q_before) - len(q_keep)},
                "queue_events": {"before": len(ev_before), "kept": len(ev_keep),
                                 "dropped": len(ev_before) - len(ev_keep)},
                "queue_backup": str(q_bak), "queue_events_backup": str(ev_bak),
                "removed_review_ids": removed_review_ids,
                "removed_feedback_ids": removed_feedback_ids,
                "alert_rewind": alert_rewind,
            }

    # ---------------- human review queue -----------------------------------
    def append_queue_entry(self, q: Mapping[str, Any]) -> dict[str, Any]:
        with self._lock, _exclusive_store_lock(self.root):
            if not isinstance(q, Mapping) or not q.get("queue_id"):
                return {"ok": False, "error": "invalid_queue_entry"}
            try:
                existing, _ = self._read_lines(self.queue_path, recover_tail=False)
            except Exception as exc:
                return {"ok": False, "error": f"queue_corrupt:{exc}"}
            qid = q["queue_id"]
            if any(e.get("queue_id") == qid for e in existing):
                return {"ok": True, "idempotent": True, "queue_id": qid}
            saved = copy.deepcopy(dict(q))
            # anchor to the frame's ledger index (or current ledger head) so
            # rollback_to() can rewind queue entries together with the ledger.
            if "_ledger_head_index" not in saved:
                sv = saved.get("ledger_index")
                if isinstance(sv, int) and not isinstance(sv, bool):
                    saved["_ledger_head_index"] = sv
                else:
                    try:
                        saved["_ledger_head_index"] = len(self.load_ledger(recover_tail=False)[0]) - 1
                    except Exception:
                        saved["_ledger_head_index"] = 0
            saved.setdefault("status", "pending")
            if saved.get("status") == "pending_human_review":
                saved["original_status"] = "pending_human_review"
                saved["status"] = "pending"
            saved["confirmed"] = False
            saved["confirmed_findings"] = 0
            saved["auto_confirm"] = False
            saved["shadow_only"] = True
            self._append_line(self.queue_path, saved)
            self._audit("human_review_queue_appended", {"queue_id": qid})
            return {"ok": True, "idempotent": False, "queue_id": qid}

    def _queue_events(self) -> list[dict[str, Any]]:
        ev, _ = self._read_lines(self.queue_events_path, recover_tail=True)
        return ev

    def export_human_review_queue(self) -> list[dict[str, Any]]:
        """Queue entries merged with latest append-only human status events (never auto-confirms)."""
        base, _ = self._read_lines(self.queue_path, recover_tail=True)
        events = self._queue_events()
        latest: dict[str, dict[str, Any]] = {}
        for e in events:
            latest[e.get("queue_id")] = e
        out = []
        for q in base:
            item = copy.deepcopy(q)
            item.pop("_ledger_head_index", None)
            ev = latest.get(item.get("queue_id"))
            if ev:
                item["status"] = ev.get("status")
                item["reviewer"] = ev.get("reviewer")
                item["review_note"] = ev.get("note")
                item["review_updated_at"] = ev.get("time")
            item["confirmed"] = False; item["confirmed_findings"] = 0; item["auto_confirm"] = False
            out.append(item)
        return out

    def mark_human_review_status(self, queue_id: str, status: str, reviewer: str, note: str = "",
                                 now_s: float | None = None,
                                 ledger_index: int | None = None) -> dict[str, Any]:
        with self._lock, _exclusive_store_lock(self.root):
            if status not in HR_STATUSES:
                return {"ok": False, "error": "invalid_status", "allowed": list(HR_STATUSES)}
            if not reviewer or not str(reviewer).strip():
                return {"ok": False, "error": "reviewer_required"}
            base, _ = self._read_lines(self.queue_path, recover_tail=False)
            if not any(q.get("queue_id") == queue_id for q in base):
                return {"ok": False, "error": "unknown_queue_id"}
            t = time.time() if now_s is None else float(now_s)
            if t != t:
                return {"ok": False, "error": "invalid_time"}
            if isinstance(ledger_index, int) and not isinstance(ledger_index, bool):
                head_index = ledger_index
            else:
                try:
                    head_index = len(self.load_ledger(recover_tail=False)[0]) - 1
                except Exception:
                    head_index = 0
            ev = {"queue_id": queue_id, "status": status, "reviewer": str(reviewer), "note": note, "time": t,
                  "confirmed": False, "confirmed_findings": 0, "auto_confirm": False,
                  "_ledger_head_index": head_index}
            self._append_line(self.queue_events_path, ev)
            self._audit("human_review_status_marked", {"queue_id": queue_id, "status": status, "reviewer": str(reviewer)})
            return {"ok": True, "queue_id": queue_id, "status": status}

    def summary(self) -> dict[str, Any]:
        from collections import Counter
        try:
            led, _ = self.load_ledger(recover_tail=False)
        except Exception:
            led = []
        try:
            q = self.export_human_review_queue()
        except Exception:
            q = []
        return {"ledger_entries": len(led), "human_review_items": len(q), "human_review_status_counts": dict(Counter(x.get("status") for x in q)),
                "confirmed_findings": 0, "auto_confirm": False, "shadow_only": True, "wired_into_default_pipeline": False}
