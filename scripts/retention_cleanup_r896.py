"""r896 UI1-02: conservative retention cleanup for session reports/uploads.

Safety invariants (also covered by tests):
- only direct, real directories under reports/sessions and reports/uploads are touched;
- a session must have exactly one top-level *_report.json that parses and yields a report_id;
- whole-tree mtime must be older than retention_days; symlinks/junctions abort the candidate;
- report_id referenced by reports/events.sqlite3 OR reports/review_ledger/*.jsonl is protected;
- git-tracked paths and caller-supplied active paths are protected;
- uploads are deleted only when they belong to a deleted session and no surviving session references them;
- deletion happens by atomic rename into reports/logs/retention_trash_r896 first; unknown dirs are skipped;
- state/audit live under reports/logs/ (legacy cleanup_reports never deletes that directory).
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
from events import report_id_for_path  # noqa: E402

SCHEMA = "retention-cleanup-r896-v1"
STATE_REL = Path("reports/logs/retention_r896_state.json")
AUDIT_REL = Path("reports/logs/retention_r896.jsonl")
TRASH_REL = Path("reports/logs/retention_trash_r896")
_RUN_LOCK = threading.RLock()


class RetentionError(Exception):
    pass


class _UnsafeTree(RetentionError):
    pass


def _now_iso(t: float | None = None) -> str:
    if t is None:
        return datetime.now().astimezone().isoformat(timespec="seconds")
    return datetime.fromtimestamp(float(t)).astimezone().isoformat(timespec="seconds")


def _is_link(entry: Any) -> bool:
    try:
        if entry.is_symlink():
            return True
        fn = getattr(entry, "is_junction", None)
        return bool(fn()) if callable(fn) else False
    except OSError:
        return True


def _tree_info(path: Path) -> Tuple[float, int, int]:
    """Return (newest mtime in whole tree, file count, bytes); reject links."""
    try:
        if path.is_symlink():
            raise _UnsafeTree("symlink")
        if not path.is_dir():
            raise RetentionError("not_a_directory")
        newest = path.stat().st_mtime
        files = 0
        size = 0
        stack = [path]
        while stack:
            current = stack.pop()
            try:
                with os.scandir(current) as it:
                    for entry in it:
                        if _is_link(entry):
                            raise _UnsafeTree("symlink_or_junction")
                        try:
                            st = entry.stat(follow_symlinks=False)
                        except OSError as exc:
                            raise RetentionError("stat_failed") from exc
                        newest = max(newest, float(st.st_mtime))
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            files += 1
                            size += int(st.st_size)
                        else:
                            raise _UnsafeTree("non_regular_entry")
            except _UnsafeTree:
                raise
            except OSError as exc:
                raise RetentionError("scan_failed") from exc
        return newest, files, size
    except _UnsafeTree:
        raise
    except RetentionError:
        raise
    except OSError as exc:
        raise RetentionError("scan_failed") from exc


def _collect_report_ids(obj: Any, out: Set[str]) -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == "report_id" and isinstance(value, str) and value.strip():
                out.add(value.strip())
            else:
                _collect_report_ids(value, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_report_ids(item, out)


def _load_references(root: Path) -> Set[str]:
    """Return report_ids referenced by events DB or evidence ledger; fail closed on read errors."""
    refs: Set[str] = set()
    db = root / "reports" / "events.sqlite3"
    if db.exists():
        if db.is_symlink():
            raise RetentionError("events_db_symlink")
        try:
            conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=1.0)
            try:
                for row in conn.execute("SELECT DISTINCT report_id FROM events"):
                    if row and isinstance(row[0], str) and row[0].strip():
                        refs.add(row[0].strip())
            finally:
                conn.close()
        except Exception as exc:  # noqa: BLE001 - fail closed
            raise RetentionError(f"events_reference_read_failed:{type(exc).__name__}") from exc
    ledger_dir = root / "reports" / "review_ledger"
    if ledger_dir.is_dir() and not ledger_dir.is_symlink():
        for path in sorted(ledger_dir.rglob("*.jsonl")):
            if path.is_symlink():
                raise RetentionError("ledger_symlink")
            try:
                text = path.read_text(encoding="utf-8")
            except OSError as exc:
                raise RetentionError("ledger_read_failed") from exc
            for line in text.splitlines():
                if not line.strip():
                    continue
                try:
                    doc = json.loads(line)
                except (ValueError, TypeError) as exc:
                    raise RetentionError("ledger_parse_failed") from exc
                _collect_report_ids(doc, refs)
    return refs


def _git_tracked(root: Path) -> Set[str]:
    """Git tracked paths under reports/sessions|uploads. Non-git roots simply have none."""
    if not (root / ".git").exists():
        return set()
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "--", "reports/sessions", "reports/uploads"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, check=False,
        )
    except Exception as exc:  # noqa: BLE001
        raise RetentionError("git_check_failed") from exc
    if proc.returncode != 0:
        raise RetentionError("git_check_failed")
    return {p for p in proc.stdout.decode("utf-8", "replace").split("\0") if p}


def _upload_dir_for_input(root: Path, raw: Any) -> Optional[Path]:
    """Resolve a report input_path to a direct child dir of reports/uploads (or None)."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        p = Path(raw).expanduser()
        if not p.is_absolute():
            p = root / p
        rp = p.resolve()
        uploads_root = (root / "reports" / "uploads").resolve()
        if not rp.is_relative_to(uploads_root):
            return None
        parts = rp.relative_to(uploads_root).parts
        if len(parts) < 2:
            return None
        upl = uploads_root / parts[0]
        if upl.is_symlink() or not upl.is_dir():
            return None
        return upl
    except (OSError, RuntimeError, ValueError):
        return None


def _active_overlap(path: Path, active: Set[Path]) -> bool:
    try:
        p = path.resolve()
    except (OSError, RuntimeError):
        return True
    for item in active:
        try:
            if p == item or p.is_relative_to(item) or item.is_relative_to(p):
                return True
        except (OSError, ValueError):
            continue
    return False


def _tracked_overlap(rel: str, tracked: Set[str]) -> bool:
    return any(t == rel or t.startswith(rel + "/") for t in tracked)


def _build_plan(root: Path, days: int, cutoff: float, active_paths: Iterable[Any]):
    root = root.resolve()
    refs = _load_references(root)
    tracked = _git_tracked(root)
    active: Set[Path] = set()
    for raw in active_paths or ():
        try:
            active.add(Path(raw).resolve())
        except (OSError, RuntimeError, ValueError):
            continue

    sessions_root = root / "reports" / "sessions"
    uploads_root = root / "reports" / "uploads"
    candidates: List[Dict[str, Any]] = []
    protected: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    upload_refs: Dict[str, Set[str]] = {}
    session_upload: Dict[str, Optional[str]] = {}

    if sessions_root.is_dir() and not sessions_root.is_symlink():
        try:
            entries = list(os.scandir(sessions_root))
        except OSError as exc:
            raise RetentionError("sessions_scan_failed") from exc
        for entry in entries:
            dpath = Path(entry.path)
            rel = dpath.relative_to(root).as_posix()
            if _is_link(entry) or not entry.is_dir(follow_symlinks=False):
                skipped.append({"path": rel, "reason": "not_real_directory"})
                continue
            report_files = []
            try:
                for f in dpath.iterdir():
                    if f.name.endswith("_report.json") and f.is_file() and not f.is_symlink():
                        report_files.append(f)
            except OSError:
                skipped.append({"path": rel, "reason": "scan_failed"})
                continue
            if len(report_files) != 1:
                skipped.append({"path": rel, "reason": "no_or_ambiguous_report"})
                continue
            report_file = report_files[0]
            try:
                data = json.loads(report_file.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("not object")
            except Exception:  # noqa: BLE001
                skipped.append({"path": rel, "reason": "report_unreadable"})
                continue
            try:
                rid = report_id_for_path(report_file, sessions_root.resolve(), data)
            except Exception:  # noqa: BLE001
                skipped.append({"path": rel, "reason": "report_id_unavailable"})
                continue
            if not rid:
                skipped.append({"path": rel, "reason": "report_id_unavailable"})
                continue
            upl = _upload_dir_for_input(root, data.get("input_path"))
            upl_ref = upl.relative_to(root).as_posix() if upl else None
            session_upload[rel] = upl_ref
            if upl_ref:
                upload_refs.setdefault(upl_ref, set()).add(rel)
            try:
                newest, nfiles, nbytes = _tree_info(dpath)
            except _UnsafeTree:
                skipped.append({"path": rel, "reason": "symlink_or_unsafe_tree", "report_id": rid})
                continue
            except RetentionError as exc:
                skipped.append({"path": rel, "reason": str(exc), "report_id": rid})
                continue
            if newest >= cutoff:
                skipped.append({"path": rel, "reason": "not_expired", "report_id": rid})
                continue
            block_reason = None
            if rid in refs:
                block_reason = "referenced_by_events_or_ledger"
            elif _active_overlap(dpath, active):
                block_reason = "active_run"
            elif _tracked_overlap(rel, tracked):
                block_reason = "git_tracked"
            if block_reason:
                protected.append({"path": rel, "reason": block_reason, "report_id": rid})
                continue
            candidates.append({
                "kind": "session", "path": rel, "report_id": rid,
                "files": nfiles, "bytes": nbytes, "newest_mtime": newest,
            })

    # Uploads only for sessions that are actually going to be deleted, and only if no
    # surviving session still references that upload directory.
    candidate_rels = {c["path"] for c in candidates}
    upload_candidates: List[Dict[str, Any]] = []
    upl_dict: Dict[str, Dict[str, Any]] = {}
    if uploads_root.is_dir() and not uploads_root.is_symlink():
        upl_rel_paths = set()
        for rel in candidate_rels:
            u = session_upload.get(rel)
            if u:
                upl_rel_paths.add(u)
        for urel in sorted(upl_rel_paths):
            try:
                updir = root / urel
                if updir.parent.resolve() != uploads_root.resolve():
                    skipped.append({"path": urel, "reason": "upload_escape"})
                    continue
                if updir.is_symlink() or not updir.is_dir():
                    skipped.append({"path": urel, "reason": "upload_not_real_directory"})
                    continue
                owners = upload_refs.get(urel) or set()
                if any(owner not in candidate_rels for owner in owners):
                    protected.append({"path": urel, "reason": "referenced_by_surviving_session"})
                    continue
                if _active_overlap(updir, active):
                    protected.append({"path": urel, "reason": "active_run"})
                    continue
                if _tracked_overlap(urel, tracked):
                    protected.append({"path": urel, "reason": "git_tracked"})
                    continue
                newest, nfiles, nbytes = _tree_info(updir)
                if newest >= cutoff:
                    skipped.append({"path": urel, "reason": "not_expired"})
                    continue
                if urel not in upl_dict:
                    upl_dict[urel] = {"kind": "upload", "path": urel, "files": nfiles,
                                      "bytes": nbytes, "newest_mtime": newest}
                    upload_candidates.append(upl_dict[urel])
            except _UnsafeTree:
                skipped.append({"path": urel, "reason": "symlink_or_unsafe_tree"})
            except RetentionError as exc:
                skipped.append({"path": urel, "reason": str(exc)})

    delete_sessions = require_sorted(candidates)
    delete_uploads = require_sorted(upload_candidates)
    counts = {
        "sessions_to_delete": len(delete_sessions),
        "uploads_to_delete": len(delete_uploads),
        "files_to_delete": sum(x["files"] for x in delete_sessions + delete_uploads),
        "bytes_to_delete": sum(x["bytes"] for x in delete_sessions + delete_uploads),
        "protected": len(protected),
        "skipped": len(skipped),
    }
    public = {
        "ok": True,
        "schema": SCHEMA,
        "days": days,
        "cutoff": cutoff,
        "cutoff_iso": _now_iso(cutoff),
        "counts": counts,
        "delete": {"sessions": delete_sessions, "uploads": delete_uploads},
        "protected": protected,
        "skipped": skipped,
    }
    return public, ([root / c["path"] for c in delete_sessions]
                     + [root / c["path"] for c in delete_uploads])


def require_sorted(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(items, key=lambda x: str(x.get("path") or ""))


def _stamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _write_state(root: Path, state: Dict[str, Any]) -> None:
    p = root / STATE_REL
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + f".{uuid.uuid4().hex[:8]}.tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


def _append_audit(root: Path, entry: Dict[str, Any]) -> None:
    p = root / AUDIT_REL
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def read_state(root: Any) -> Dict[str, Any]:
    try:
        data = json.loads((Path(root) / STATE_REL).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _delete_one(root: Path, target: Path, expected_rel: str, cutoff: float) -> Tuple[int, int, Optional[str]]:
    """Validate again, atomically move to a logs trash dir, then delete. Returns files, bytes, error."""
    try:
        if target.is_symlink():
            return 0, 0, "symlink"
        target = target.resolve()
        if target.relative_to(root).as_posix() != expected_rel:
            return 0, 0, "path_changed"
        if target.is_symlink() or not target.is_dir():
            return 0, 0, "not_real_directory"
        newest, nfiles, nbytes = _tree_info(target)
        if newest >= cutoff:
            return 0, 0, "not_expired_after_plan"
        trash_root = root / TRASH_REL
        trash_root.mkdir(parents=True, exist_ok=True)
        moved = trash_root / f"{uuid.uuid4().hex}_{target.name}"
        os.replace(target, moved)
        # The atomic rename gives us a private path for the same object; remove it there.
        shutil.rmtree(moved)
        return nfiles, nbytes, None
    except _UnsafeTree:
        return 0, 0, "symlink_or_unsafe_tree"
    except (OSError, RetentionError) as exc:
        return 0, 0, f"{type(exc).__name__}: {exc}"[:200]


def run(root: Any, days: Any, *, apply: bool = False, now: Optional[float] = None,
        active_paths: Iterable[Any] = (), trigger: str = "manual",
        expected_delete_paths: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """Preview (apply=False) or apply retention cleanup. Never raises to API callers."""
    root_p = Path(root).resolve()
    try:
        days_i = int(days)
    except (TypeError, ValueError):
        days_i = 0
    if days_i < 1 or days_i > 365:
        return {"ok": False, "error": "retention_days 必须在 1..365 之间", "dry_run": not apply}
    now_f = float(time.time() if now is None else now)
    cutoff = now_f - days_i * 86400.0
    with _RUN_LOCK:
        try:
            public, targets = _build_plan(root_p, days_i, cutoff, active_paths)
        except RetentionError as exc:
            public = {"ok": False, "error": f"retention preflight failed: {exc}",
                      "schema": SCHEMA, "days": days_i, "cutoff": cutoff,
                      "counts": {}, "delete": {"sessions": [], "uploads": []},
                      "protected": [], "skipped": []}
            targets = []
        if apply and public.get("ok") and expected_delete_paths is not None:
            actual = sorted(x["path"] for x in
                            public["delete"]["sessions"] + public["delete"]["uploads"])
            if actual != sorted(str(x) for x in expected_delete_paths):
                # R2-RET-01：在同一 _RUN_LOCK 内、任何 rename/delete 之前绑定 preview。
                public["ok"] = False
                public["error"] = "retention_candidates_changed"
                public["code"] = "retention_candidates_changed"
                targets = []
        started = time.time()
        public.update({"dry_run": not apply, "trigger": str(trigger or "manual"),
                       "started_at": _now_iso(now_f), "duration_ms": None,
                       "deleted": {"sessions": 0, "uploads": 0, "files": 0, "bytes": 0},
                       "errors": []})
        if apply and public.get("ok") and targets:
            by_rel = {x["path"]: x["kind"] for x in
                      (public["delete"]["sessions"] + public["delete"]["uploads"])}
            for target in targets:
                rel = target.resolve().relative_to(root_p).as_posix()
                kind = by_rel.get(rel)
                files, nbytes, err = _delete_one(root_p, target, rel, cutoff)
                if err:
                    public["errors"].append({"path": rel, "error": err})
                    continue
                if kind == "session":
                    public["deleted"]["sessions"] += 1
                elif kind == "upload":
                    public["deleted"]["uploads"] += 1
                public["deleted"]["files"] += files
                public["deleted"]["bytes"] += nbytes
            if public["errors"]:
                public["ok"] = False
                public["partial"] = bool(public["deleted"]["files"])
        public["duration_ms"] = int((time.time() - started) * 1000)
        # Auditable state (reports/logs is never auto-deleted by the legacy cleaner).
        state = read_state(root_p)
        key = "last_run" if apply else "last_preview"
        state[key] = {
            "at": _now_iso(), "trigger": public.get("trigger"), "ok": bool(public.get("ok")),
            "dry_run": not apply, "days": days_i,
            "counts": public.get("counts") or {},
            "deleted": public.get("deleted") if apply else None,
            "errors": public.get("errors") or [],
        }
        _write_state(root_p, state)
        _append_audit(root_p, {
            "ts": _now_iso(), "schema": SCHEMA, "trigger": public.get("trigger"),
            "apply": bool(apply), "ok": bool(public.get("ok")), "days": days_i,
            "cutoff": cutoff, "counts": public.get("counts") or {},
            "deleted": public.get("deleted") if apply else None,
            "deleted_paths": ([x["path"] for x in public["delete"]["sessions"]]
                              + [x["path"] for x in public["delete"]["uploads"]]) if apply else [],
            "protected_count": len(public.get("protected") or []),
            "errors": public.get("errors") or [],
        })
        return public
