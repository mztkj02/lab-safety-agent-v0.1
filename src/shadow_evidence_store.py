"""Local JSONL persistence for shadow evidence ledger + human review queue (prototype).

Local-file, single-writer prototype: append-only files, idempotency by record_hash /
queue_id, tamper verification, torn-tail quarantine, prefix rollback with backup,
and append-only human review status events. Never auto-confirms a finding; not wired
into default/default storage; no multi-machine guarantees.
"""
from __future__ import annotations
import copy, hashlib, json, os, shutil, threading, time
from pathlib import Path
from typing import Any, Mapping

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


def _canon(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _chain_hash(prev: str, body: Mapping[str, Any]) -> str:
    return _sha(prev + _canon(body))


class ShadowEvidenceStore:
    def __init__(self, root: str | os.PathLike[str], *, fsync: bool = True):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.fsync = bool(fsync)
        self.ledger_path = self.root / "ledger.jsonl"
        self.queue_path = self.root / "human_review_queue.jsonl"
        self.queue_events_path = self.root / "human_review_events.jsonl"
        self.audit_path = self.root / "store_audit.jsonl"
        self.quarantine_dir = self.root / "quarantine"
        self.backup_dir = self.root / "rollback_backups"
        self._lock = threading.RLock()
        for p in (self.ledger_path, self.queue_path, self.queue_events_path, self.audit_path):
            if not p.exists():
                p.write_bytes(b"")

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
        with self._lock:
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
                calc = _sha(expected_prev + _canon(entry["record"]))
            if calc != rh:
                return {"ok": False, "error": "record_hash_mismatch"}
            self._append_line(self.ledger_path, entry)
            self._audit("ledger_entry_appended", {"index": expected_idx, "record_hash": rh})
            return {"ok": True, "idempotent": False, "record_hash": rh, "index": expected_idx}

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

    def verify_ledger(self) -> dict[str, Any]:
        try:
            entries, info = self.load_ledger(recover_tail=True)
        except Exception as exc:
            return {"ok": False, "error": str(exc), "n": 0}
        if _orch_verify_ledger is not None:
            v = _orch_verify_ledger(entries)
            v["store_recovery"] = info
            return v
        # fallback own verification
        prev = GENESIS
        for i, e in enumerate(entries):
            body = {k: v for k, v in e.items() if k not in ("record_hash", "prev_hash")}
            if e.get("index") != i or e.get("prev_hash") != prev or e.get("record_hash") != _chain_hash(prev, body):
                return {"ok": False, "n": len(entries), "first_bad_index": i, "store_recovery": info}
            prev = e["record_hash"]
        return {"ok": True, "n_records": len(entries), "head_hash": prev, "store_recovery": info}

    def rollback_to(self, record_index: int) -> dict[str, Any]:
        """Keep ledger entries with index <= record_index (inclusive); backup old file; audit rollback."""
        with self._lock:
            try:
                entries, _ = self.load_ledger(recover_tail=True)
            except Exception as exc:
                return {"ok": False, "error": str(exc)}
            if not isinstance(record_index, int) or isinstance(record_index, bool) or record_index < -1:
                return {"ok": False, "error": "invalid_record_index"}
            if record_index >= len(entries):
                return {"ok": False, "error": "record_index_out_of_range", "n": len(entries)}
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            bak = self.backup_dir / f"ledger_before_rollback_{int(time.time()*1000)}.jsonl"
            shutil.copy2(self.ledger_path, bak)
            keep = [e for e in entries if e.get("index", -1) <= record_index]
            tmp = self.ledger_path.with_suffix(".jsonl.tmp")
            tmp.write_bytes(b"".join(_canon(e).encode("utf-8") + b"\n" for e in keep)); os.replace(tmp, self.ledger_path)
            self._audit("ledger_rolled_back", {"record_index": record_index, "kept": len(keep), "backup": str(bak)})
            return {"ok": True, "kept": len(keep), "backup": str(bak), "verify": self.verify_ledger()}

    # ---------------- human review queue -----------------------------------
    def append_queue_entry(self, q: Mapping[str, Any]) -> dict[str, Any]:
        with self._lock:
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
            ev = latest.get(item.get("queue_id"))
            if ev:
                item["status"] = ev.get("status")
                item["reviewer"] = ev.get("reviewer")
                item["review_note"] = ev.get("note")
                item["review_updated_at"] = ev.get("time")
            item["confirmed"] = False; item["confirmed_findings"] = 0; item["auto_confirm"] = False
            out.append(item)
        return out

    def mark_human_review_status(self, queue_id: str, status: str, reviewer: str, note: str = "", now_s: float | None = None) -> dict[str, Any]:
        with self._lock:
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
            ev = {"queue_id": queue_id, "status": status, "reviewer": str(reviewer), "note": note, "time": t,
                  "confirmed": False, "confirmed_findings": 0, "auto_confirm": False}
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
