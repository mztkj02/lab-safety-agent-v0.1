"""A7 risk-ledger v0 prototype (default off, pure code, optional SQLite).

Two evidence lanes stay separate: ledger_registered_facts (site registration)
vs visible_image_evidence (image-observable fingerprints/summaries). Ledger
facts are priors only, never image evidence and never a confirmation. Expired
entries are marked stale and not usable as a prior. No pipeline/API wiring.
"""
from __future__ import annotations

_UNSET = object()  # R2-EV-06：区分“未提供 last_decision”与显式 None

import copy
import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Mapping, Optional

LEDGER_FACT_KEYS = {
    "name", "hazard_class", "location", "storage_location", "verified", "aliases",
    "cas", "quantity", "note", "source",
}
EVIDENCE_KEYS = {"fingerprint", "image_sha256", "summary", "observed_at", "bbox", "notes"}
CONCLUSION_KEYS = {
    "status", "severity", "confidence", "confirmed", "is_risk", "risk_type",
    "rule_id", "rule_ids", "finding", "findings", "rule_status", "review_verdict",
    "needs_human_review", "arbitration",
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    if not isinstance(dt, datetime):
        raise ValueError("timestamp must be datetime")
    if dt.tzinfo is None:
        raise ValueError("timestamp must be timezone-aware")
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse_ts(value: Any) -> datetime:
    text = str(value or "").strip()
    if not text or "T" not in text:
        raise ValueError("timestamp must be ISO-8601 UTC with timezone")
    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timestamp must be timezone-aware")
    return dt.astimezone(timezone.utc)


def fingerprint(value: Any, length: int = 16) -> str:
    """Stable short sha256 for an evidence/registration value; no raw PII stored."""
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:length]


def _check_container_id(cid: Any) -> str:
    if not isinstance(cid, str) or not cid.strip() or len(cid) > 128:
        raise ValueError("container_id must be a non-empty string <=128 chars")
    return cid.strip()


class RiskLedger:
    def __init__(self, *, enabled: bool = False, path: Optional[str] = None,
                 ttl_days: float = 30.0, clock: Optional[Callable[[], datetime]] = None):
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be bool")
        if ttl_days <= 0:
            raise ValueError("ttl_days must be positive")
        self.enabled = enabled
        self.ttl = timedelta(days=float(ttl_days))
        self._clock = clock or _utcnow
        self._path = str(path) if path else ":memory:"
        self._db: Optional[sqlite3.Connection] = None
        self._lock = threading.RLock()
        if enabled:
            if self._path != ":memory:":
                Path(self._path).parent.mkdir(parents=True, exist_ok=True)
            # 跨线程使用由 self._lock 串行化；超时/轮询让多实例并发写等待而非报 locked。
            self._db = sqlite3.connect(self._path, timeout=10.0, check_same_thread=False)
            self._db.execute("PRAGMA busy_timeout = 10000")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS ledger_current (container_id TEXT PRIMARY KEY, version INTEGER NOT NULL, payload TEXT NOT NULL)"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS ledger_history (container_id TEXT NOT NULL, version INTEGER NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY (container_id, version))"
            )
            self._db.commit()

    def close(self) -> None:
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None

    def _now(self) -> datetime:
        value = self._clock()
        if not isinstance(value, datetime) or value.tzinfo is None:
            raise ValueError("clock must return timezone-aware datetime")
        return value.astimezone(timezone.utc)

    def _disabled(self) -> Dict[str, Any]:
        return {"enabled": False, "applied": False, "reason": "disabled", "entry": None}

    def _validate(self, registered: Optional[Mapping[str, Any]], evidence: Optional[Iterable[Any]]) -> tuple:
        reg = copy.deepcopy(dict(registered or {}))
        bad = sorted(set(reg) & (CONCLUSION_KEYS | {"visible_image_evidence"}))
        if bad:
            raise ValueError("registered facts cannot contain conclusion/image-evidence keys: " + ",".join(bad))
        unknown = sorted(set(reg) - LEDGER_FACT_KEYS)
        if unknown:
            raise ValueError("unknown registered fact keys: " + ",".join(unknown))
        ev: list = []
        if evidence is not None:
            if isinstance(evidence, (str, bytes, Mapping)):
                raise ValueError("visible_image_evidence must be a list of mappings")
            seen = set()
            for row in evidence:
                if not isinstance(row, Mapping):
                    raise ValueError("each visible evidence must be a mapping")
                item = copy.deepcopy(dict(row))
                bad = sorted(set(item) & CONCLUSION_KEYS)
                if bad:
                    raise ValueError("visible evidence cannot contain conclusion keys: " + ",".join(bad))
                unknown = sorted(set(item) - EVIDENCE_KEYS)
                if unknown:
                    raise ValueError("unknown evidence keys: " + ",".join(unknown))
                fp = str(item.get("fingerprint") or item.get("image_sha256") or "").strip()
                if not fp or len(fp) > 128:
                    raise ValueError("visible evidence requires fingerprint/image_sha256")
                item["fingerprint"] = fp
                if fp in seen:
                    continue
                seen.add(fp)
                ev.append(item)
        return reg, ev

    def put(self, container_id: str, *, ledger_registered_facts: Optional[Mapping[str, Any]] = None,
            visible_image_evidence: Optional[Iterable[Any]] = None,
            last_decision: Optional[Mapping[str, Any]] = None, expires_at: Any = None,
            ttl_days: Optional[float] = None) -> Dict[str, Any]:
        cid = _check_container_id(container_id)
        if not self.enabled or self._db is None:
            return self._disabled()
        reg, ev = self._validate(ledger_registered_facts, visible_image_evidence)
        now = self._now()
        if expires_at is not None:
            exp = _parse_ts(expires_at)
        else:
            days = (self.ttl.total_seconds() / 86400.0) if ttl_days is None else float(ttl_days)
            if days <= 0:
                raise ValueError("ttl_days must be positive")
            exp = now + timedelta(days=days)
        if last_decision is not None and not isinstance(last_decision, Mapping):
            raise ValueError("last_decision must be a mapping")
        with self._lock:
            db = self._db
            if db is None:
                return self._disabled()
            try:
                # 另一实例可能同时在写：拿写锁后再读 MAX(version)，保证版本不撞。
                db.execute("BEGIN IMMEDIATE")
                old_row = db.execute("SELECT version FROM ledger_current WHERE container_id=?", (cid,)).fetchone()
                hist_row = db.execute("SELECT MAX(version) FROM ledger_history WHERE container_id=?", (cid,)).fetchone()
                version = max(int(old_row[0]) if old_row else 0,
                              int(hist_row[0]) if hist_row and hist_row[0] is not None else 0) + 1
                payload = {
                    "container_id": cid, "ledger_registered_facts": reg, "visible_image_evidence": ev,
                    "last_decision": copy.deepcopy(dict(last_decision)) if last_decision is not None else None,
                    "registered_at": _iso(now), "expires_at": _iso(exp), "updated_at": _iso(now),
                    "version": version,
                }
                blob = json.dumps(payload, ensure_ascii=False, sort_keys=True)
                db.execute("INSERT INTO ledger_history(container_id,version,payload,created_at) VALUES(?,?,?,?)",
                           (cid, version, blob, _iso(now)))
                db.execute("INSERT OR REPLACE INTO ledger_current(container_id,version,payload) VALUES(?,?,?)",
                           (cid, version, blob))
                db.commit()
            except Exception:
                db.rollback()
                raise
        return {"enabled": True, "applied": True, "reason": "stored", "container_id": cid,
                "entry": copy.deepcopy(payload), "fingerprint": fingerprint(reg)}

    def get(self, container_id: str) -> Dict[str, Any]:
        cid = _check_container_id(container_id)
        with self._lock:
            if not self.enabled or self._db is None:
                return {"enabled": False, "status": "disabled", "entry": None, "stale": False,
                        "prior_usable": False, "warnings": ["ledger_disabled"]}
            row = self._db.execute("SELECT payload FROM ledger_current WHERE container_id=?", (cid,)).fetchone()
            if not row:
                return {"enabled": True, "container_id": cid, "status": "unknown", "entry": None, "stale": False,
                        "prior_usable": False, "warnings": ["not_registered_do_not_fabricate"]}
            entry = json.loads(row[0])
            stale = _parse_ts(entry["expires_at"]) <= self._now()
            warnings = ["ledger_entry_expired_prior_only"] if stale else []
            return {
                "enabled": True, "container_id": cid, "status": "stale" if stale else "ok",
                "entry": copy.deepcopy(entry), "stale": stale, "prior_usable": not stale,
                "visible_image_evidence": copy.deepcopy(entry.get("visible_image_evidence") or []),
                "ledger_registered_facts": copy.deepcopy(entry.get("ledger_registered_facts") or {}),
                "evidence_policy": {"ledger_facts_are_prior_only": True, "ledger_not_image_evidence": True,
                                    "usable_for_confirmation": False},
                "warnings": warnings,
            }

    def merge_observation(
        self,
        container_id: str,
        *,
        visible_image_evidence: Optional[Iterable[Any]] = None,
        last_decision: Optional[Mapping[str, Any]] = _UNSET,
    ) -> Dict[str, Any]:
        """Add image evidence to an entry **without wiping its registered facts**.

        ``put`` is a full replacement; this helper is the online producer entry:
        it keeps any ledger_registered_facts already on file, merges new evidence
        by fingerprint (first wins, stable order) and then writes one new version.
        """
        cid = _check_container_id(container_id)
        new_items = list(visible_image_evidence or [])
        if not new_items:
            return self.get(cid)
        with self._lock:
            if not self.enabled or self._db is None:
                return self._disabled()
            current = self.get(cid)
            reg = current.get("ledger_registered_facts") if current.get("status") in ("ok", "stale") else {}
            merged: list = []
            seen: set[str] = set()
            for item in list(current.get("visible_image_evidence") or []) + new_items:
                if not isinstance(item, Mapping):
                    continue
                fp = str(item.get("fingerprint") or item.get("image_sha256") or "").strip()
                if not fp or fp in seen:
                    continue
                seen.add(fp)
                merged.append(copy.deepcopy(dict(item)))
            if last_decision is _UNSET:
                # R2-EV-06：未传 last_decision 时保留当前最近决策，不能静默清成 None。
                last_decision = (current.get("entry") or {}).get("last_decision")
            return self.put(cid, ledger_registered_facts=dict(reg or {}),
                            visible_image_evidence=merged, last_decision=last_decision)

    def list_entries(self, *, include_stale: bool = True) -> Dict[str, Any]:
        with self._lock:
            if not self.enabled or self._db is None:
                return {"enabled": False, "entries": [], "count": 0}
            rows = self._db.execute("SELECT container_id FROM ledger_current ORDER BY container_id").fetchall()
            entries = []
            for (cid,) in rows:
                item = self.get(cid)  # RLock 可重入
                if item["status"] == "missing":
                    continue
                if include_stale or not item["stale"]:
                    entries.append({"container_id": cid, "status": item["status"], "stale": item["stale"],
                                    "version": item["entry"]["version"], "expires_at": item["entry"]["expires_at"],
                                    "fingerprint": fingerprint(item["entry"].get("ledger_registered_facts") or {})})
            return {"enabled": True, "entries": entries, "count": len(entries)}

    def check_conflicts(self, container_id: str, observed_facts: Mapping[str, Any]) -> Dict[str, Any]:
        cid = _check_container_id(container_id)
        if not isinstance(observed_facts, Mapping):
            raise ValueError("observed_facts must be a mapping")
        out = self.get(cid)
        conflicts = []
        entry = out.get("entry")
        if self.enabled and entry is not None:
            reg = entry.get("ledger_registered_facts") or {}
            warnings = list(out.get("warnings") or [])
            if out["stale"]:
                conflicts.append({"type": "stale_ledger", "message": "ledger prior expired; conflict check only informative"})
            for key in ("name", "hazard_class", "location", "storage_location"):
                a, b = reg.get(key), observed_facts.get(key)
                if a not in (None, "") and b not in (None, "") and str(a).strip().lower() != str(b).strip().lower():
                    conflicts.append({"type": "identity_or_location_conflict", "field": key,
                                      "ledger_value": a, "observed_value": b})
            out["conflicts"] = conflicts
            out["has_conflict"] = any(c["type"] == "identity_or_location_conflict" for c in conflicts)
            out["warnings"] = warnings + (["conflict_found_do_not_overwrite"] if out["has_conflict"] else [])
        else:
            out.update({"conflicts": [], "has_conflict": False})
        return out

    def rollback(self, container_id: str, version: int) -> Dict[str, Any]:
        cid = _check_container_id(container_id)
        if not self.enabled or self._db is None:
            return self._disabled()
        if not isinstance(version, int) or isinstance(version, bool) or version <= 0:
            raise ValueError("version must be positive int")
        with self._lock:
            db = self._db
            if db is None:
                return self._disabled()
            try:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT payload FROM ledger_history WHERE container_id=? AND version=?",
                                 (cid, version)).fetchone()
                if not row:
                    raise KeyError(f"no ledger snapshot for {cid} version {version}")
                snap = json.loads(row[0])
                cur = db.execute("SELECT version FROM ledger_current WHERE container_id=?", (cid,)).fetchone()
                hist_max = db.execute("SELECT MAX(version) FROM ledger_history WHERE container_id=?", (cid,)).fetchone()
                new_ver = max(int(cur[0]) if cur else 0,
                              int(hist_max[0]) if hist_max and hist_max[0] is not None else 0) + 1
                now = self._now()
                snap["version"] = new_ver
                snap["updated_at"] = _iso(now)
                snap["registered_at"] = _iso(now)
                snap["expires_at"] = _iso(now + self.ttl)
                blob = json.dumps(snap, ensure_ascii=False, sort_keys=True)
                db.execute("INSERT INTO ledger_history(container_id,version,payload,created_at) VALUES(?,?,?,?)",
                           (cid, new_ver, blob, _iso(now)))
                db.execute("INSERT OR REPLACE INTO ledger_current(container_id,version,payload) VALUES(?,?,?)",
                           (cid, new_ver, blob))
                db.commit()
            except Exception:
                db.rollback()
                raise
        return {"enabled": True, "applied": True, "reason": "rolled_back", "container_id": cid,
                "restored_from_version": version, "entry": copy.deepcopy(snap)}

    def delete(self, container_id: str) -> Dict[str, Any]:
        cid = _check_container_id(container_id)
        if not self.enabled or self._db is None:
            return self._disabled()
        with self._lock:
            if self._db is None:
                return self._disabled()
            cur = self._db.execute("DELETE FROM ledger_current WHERE container_id=?", (cid,))
            self._db.commit()
        return {"enabled": True, "applied": bool(cur.rowcount and cur.rowcount > 0), "reason": "deleted",
                "container_id": cid, "deleted": bool(cur.rowcount and cur.rowcount > 0),
                "history_preserved": True}


__all__ = ["LEDGER_FACT_KEYS", "EVIDENCE_KEYS", "RiskLedger", "fingerprint"]
