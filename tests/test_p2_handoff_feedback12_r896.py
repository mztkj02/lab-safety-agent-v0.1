# -*- coding: utf-8 -*-
"""r896 handoff R883-P2-12: cross-process serialization for self_evolution write paths.

Each test spawns real child Python processes on one temp project.  On the
pre-fix tree the in-process RLock does not protect them: concurrent
record_feedback / record_review_case lose cases, and next_version allocates the
same version twice.  A slow-save/slow-next_version hook in the children keeps
the read→write overlap deterministic.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

_CHILD_PREFIX = r"""
import json, os, sys, time
from pathlib import Path
ready, go, src = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, src)
import self_evolution as se
(Path(ready) / str(os.getpid())).write_text("1", encoding="utf-8")
go_path = Path(go)
deadline = time.time() + 25
while not go_path.exists():
    if time.time() > deadline:
        raise SystemExit("go timeout")
    time.sleep(0.005)
args = sys.argv[4:]
root = Path(args[0])
"""


def _run_children(tmp_path: Path, body: str, arg_rows: list[list[str]], timeout: float = 60.0):
    """Start all child processes, wait for every ready marker, release, collect."""
    ready = tmp_path / "ready"
    go = tmp_path / "go"
    ready.mkdir()
    procs = []
    for args in arg_rows:
        cmd = [sys.executable, "-X", "utf8", "-c", _CHILD_PREFIX + body,
               str(ready), str(go), str(SRC), *args]
        procs.append(subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))

    deadline = time.time() + 20
    while len(list(ready.iterdir())) < len(procs):
        if time.time() > deadline:
            break
        early = [p for p in procs if p.poll() is not None]
        if early:
            break
        time.sleep(0.01)
    if len(list(ready.iterdir())) < len(procs):
        outputs = []
        for p in procs:
            if p.poll() is None:
                p.kill()
            out, err = p.communicate()
            outputs.append((p.returncode, out[-500:], err[-1000:]))
        pytest.fail(f"children did not reach the start barrier: {outputs}")

    go.write_text("1", encoding="utf-8")
    results = []
    for p in procs:
        out, err = p.communicate(timeout=timeout)
        results.append((p.returncode, out, err))
    assert all(rc == 0 for rc, _out, _err in results), results
    return results


_BODY_FEEDBACK = r"""
orig_save = se._save_cases
def slow_save(project_root, cases):
    time.sleep(0.35)
    return orig_save(project_root, cases)
se._save_cases = slow_save
se.record_feedback(root, root / "report.json", "ppe_missing", "normal", None,
                   "cross-process", "alice", feedback_id=args[1])
"""

_BODY_REVIEW_CASE = r"""
orig_save = se._save_cases
def slow_save(project_root, cases):
    time.sleep(0.35)
    return orig_save(project_root, cases)
se._save_cases = slow_save
rid = args[1]
before = {"event_id": "e-" + rid, "sample_id": "s-" + rid, "risk_type": "ppe_missing",
          "severity": "high", "status": "pending",
          "finding_json": json.dumps({"risk_type": "ppe_missing", "severity": "high",
                                      "status": "pending", "confidence": 0.8})}
se.record_review_case(root, dict(before), dict(before), "confirm", rid, "alice", "")
"""

_BODY_NEXT_VERSION = r"""
orig_next = se.next_version
def slow_next(project_root):
    value = orig_next(project_root)
    time.sleep(0.4)
    return value
se.next_version = slow_next
se.propose_strategy_version(root, root / "configs" / "strategy_current.json",
                            "cross-process version allocation", None)
"""


def test_p212_record_feedback_multiprocess_keeps_all_cases(tmp_path):
    root = tmp_path / "proj"
    (root / "memory").mkdir(parents=True)
    (root / "report.json").write_text(json.dumps({
        "sample_id": "s1", "input_path": "data/x.jpg",
        "findings": [{"risk_type": "ppe_missing", "severity": "high",
                      "status": "pending", "confidence": 0.8}],
    }, ensure_ascii=False), encoding="utf-8")
    arg_rows = [[str(root), f"fb{i}"] for i in range(4)]
    _run_children(tmp_path, _BODY_FEEDBACK, arg_rows)

    cases = json.loads((root / "memory" / "cases.json").read_text(encoding="utf-8"))
    assert {c.get("feedback_id") for c in cases} == {"fb0", "fb1", "fb2", "fb3"}
    assert len(cases) == 4, "one process's read-modify-write overwrote another's case"


def test_p212_record_review_case_multiprocess_keeps_all_cases(tmp_path):
    root = tmp_path / "proj"
    (root / "configs").mkdir(parents=True)
    (root / "configs" / "strategy_current.json").write_text(
        json.dumps({"version": "v0.9-rules-fast"}), encoding="utf-8"
    )
    arg_rows = [[str(root), f"rid{i}"] for i in range(4)]
    _run_children(tmp_path, _BODY_REVIEW_CASE, arg_rows)

    cases = json.loads((root / "memory" / "cases.json").read_text(encoding="utf-8"))
    assert {c.get("review_id") for c in cases} == {"rid0", "rid1", "rid2", "rid3"}
    assert len(cases) == 4, "record_review_case (ensure_review_feedback path) lost a concurrent case"


def test_p212_next_version_multiprocess_allocates_distinct_drafts(tmp_path):
    root = tmp_path / "proj"
    (root / "configs").mkdir(parents=True)
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs" / "strategy_current.json")
    _run_children(tmp_path, _BODY_NEXT_VERSION, [[str(root)], [str(root)]])

    files = sorted(p.name for p in (root / "versions").glob("strategy_v*.json"))
    assert len(files) == 2, f"both processes allocated the same version and one draft was overwritten: {files}"
    assert len(set(files)) == 2
    for name in files:
        data = json.loads((root / "versions" / name).read_text(encoding="utf-8"))
        assert data.get("change_log"), name
