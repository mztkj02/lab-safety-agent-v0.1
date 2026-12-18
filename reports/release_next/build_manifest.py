#!/usr/bin/env python3
"""Freeze the 1218noon incremental candidate without touching source files."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


RELEASE = Path(__file__).resolve().parent
ROOT = RELEASE.parents[1]
RELEASE_ID = "1218noon-incremental-b0ac939"
BASE_TAG = "v0.1.0-week1-20261218"
BASE_COMMIT = "6e26ab237406e95cb5f152fc282ea5f69ce75a48"
SOURCE_COMMIT = "b0ac93970e8b19618ba842db98e3221e6563490a"
PATCH_NAME = "incremental_6e26ab2_to_b0ac939.patch"
SOURCE_PATHS = ["app", "src", "ui", "tests"]
EVIDENCE = [
    ("reports/fusion/POST_RELEASE_1218NOON.md", "post_release_notes.md", "post-tag change and rollback summary"),
    ("reports/fusion/GUI_MERGE_20261218.md", "labscope_gui_merge.md", "LabScope workstation merge and mobile smoke"),
    ("reports/fusion/labscope_a11y_fix.md", "labscope_a11y_fix.md", "drag/drop, tabpanel and event-detail focus evidence"),
    ("reports/fusion/labscope_behavior_smoke.json", "labscope_behavior_smoke.json", "real-browser LabScope behavior results"),
    ("reports/fusion/labscope_video_smoke.md", "labscope_video_smoke.md", "video drop, removal and replacement smoke"),
    ("reports/fusion/labscope_video_smoke.json", "labscope_video_smoke.json", "machine-readable video behavior results"),
    ("reports/fusion/event_review_keep_detail.md", "event_review_keep_detail.md", "event detail retained after review save"),
    ("reports/fusion/server_boundary_fix.md", "server_boundary_fix.md", "uploads-only original-image boundary"),
    ("reports/fusion/server_api_negative_review.md", "server_api_negative_review.md", "media/frame traversal negative tests and 874-test report"),
    ("reports/fusion/frames_junction_fix.md", "frames_junction_fix.md", "frames root junction and file symlink hardening"),
    ("reports/fusion/swarm_forecast_tests.md", "forecast_tests.md", "default-off risk forecast integration tests"),
    ("reports/fusion/narrow_unconfirmed_label_exemption_implementation.md", "narrow_reagent_exemption.md", "default-off narrow reagent exemption boundaries"),
    ("reports/fusion/unconfirmed_open_fix_verification.md", "unconfirmed_open_fix.md", "open/sealed candidate flush fix and regressions"),
    ("reports/fusion/swarm_blindv2_integrity.md", "blind_v2_integrity.md", "blind_v2 provisional, pending permission and freeze=false"),
    ("reports/fusion/blind_v2_authorization_contacts.md", "blind_v2_authorization_contacts.md", "official contact routes only; no authorization granted"),
    ("reports/risk_parallel/real_ehs_blind_v1/metrics.json", "blind_v1_metrics.json", "frozen blind_v1 FAIL metrics"),
    ("reports/risk_parallel/real_ehs_blind_v1/multi/run_manifest.json", "blind_v1_run_manifest.json", "blind_v1 provenance"),
]


def run(command: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(command, cwd=ROOT, capture_output=True, check=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def record(path: Path) -> dict:
    return {"path": path.relative_to(RELEASE).as_posix(), "bytes": path.stat().st_size, "sha256": sha256(path)}


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def source_snapshot() -> tuple[dict, list[str]]:
    head = run(["git", "rev-parse", "HEAD"]).stdout.decode().strip()
    branch = run(["git", "branch", "--show-current"]).stdout.decode().strip()
    if run(["git", "rev-parse", BASE_TAG]).stdout.decode().strip() != BASE_COMMIT:
        raise RuntimeError("base tag no longer resolves to the expected commit")
    run(["git", "cat-file", "-e", f"{SOURCE_COMMIT}^{{commit}}"])

    patch = run([
        "git", "diff", "--binary", "--full-index", "--no-ext-diff", "--no-textconv", "--no-color",
        BASE_COMMIT, SOURCE_COMMIT, "--", *SOURCE_PATHS,
    ]).stdout
    if not patch:
        raise RuntimeError("empty incremental source patch")
    (RELEASE / PATCH_NAME).write_bytes(patch)
    changed = run([
        "git", "diff", "--name-status", BASE_COMMIT, SOURCE_COMMIT, "--", *SOURCE_PATHS,
    ]).stdout.decode("utf-8").splitlines()

    status_bytes = run(["git", "status", "--porcelain=v1", "--untracked-files=normal"]).stdout
    status = status_bytes.decode("utf-8", errors="replace")
    (RELEASE / "source_status.txt").write_text(status, encoding="utf-8")
    status_lines = status.splitlines()
    tracked_diff = run(["git", "diff", "--binary", "--full-index", "--no-ext-diff", "--no-textconv", "--no-color", "HEAD"]).stdout
    staged_diff = run(["git", "diff", "--cached", "--binary", "--full-index", "--no-ext-diff", "--no-textconv", "--no-color", "HEAD"]).stdout
    untracked_files = len(run(["git", "ls-files", "--others", "--exclude-standard"]).stdout.splitlines())
    source_unstaged = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *SOURCE_PATHS], cwd=ROOT).returncode == 0
    source_staged = subprocess.run(["git", "diff", "--cached", "--quiet", "HEAD", "--", *SOURCE_PATHS], cwd=ROOT).returncode == 0
    code_head_match = subprocess.run(["git", "diff", "--quiet", SOURCE_COMMIT, head, "--", *SOURCE_PATHS], cwd=ROOT).returncode == 0
    if not (source_unstaged and source_staged and code_head_match):
        raise RuntimeError("app/src/ui/tests differ from the frozen source commit")

    snapshot = {
        "branch_at_packaging": branch,
        "commit": SOURCE_COMMIT,
        "repository_head_at_packaging": head,
        "base_tag": BASE_TAG,
        "base_commit": BASE_COMMIT,
        "dirty": bool(status_bytes or tracked_diff or staged_diff),
        "tracked_status_entries": sum(not line.startswith("??") for line in status_lines),
        "untracked_status_entries": sum(line.startswith("??") for line in status_lines),
        "untracked_files": untracked_files,
        "tracked_diff_sha256": hashlib.sha256(tracked_diff).hexdigest(),
        "staged_diff_sha256": hashlib.sha256(staged_diff).hexdigest(),
        "status_output_file": "source_status.txt",
        "status_output_sha256": sha256(RELEASE / "source_status.txt"),
        "source_paths_clean_at_packaging": True,
        "code_head_matches_frozen_commit": True,
        "incremental_patch": PATCH_NAME,
        "incremental_patch_sha256": sha256(RELEASE / PATCH_NAME),
        "incremental_scope": SOURCE_PATHS,
        "note": "The patch is commit-to-commit only. Dirty and untracked working-tree content is recorded but not delivered as source.",
        "later_documentation_note": "Later documentation-only commits do not change this frozen code baseline; rebuild for any app/src/ui/tests change.",
    }
    return snapshot, changed


def copy_evidence() -> list[dict]:
    target_dir = RELEASE / "evidence"
    target_dir.mkdir(exist_ok=True)
    rows = []
    for origin, snapshot, claim in EVIDENCE:
        source = ROOT / origin
        if not source.is_file():
            raise FileNotFoundError(origin)
        target = target_dir / snapshot
        shutil.copyfile(source, target)
        rows.append({"origin": origin, "snapshot": target.relative_to(RELEASE).as_posix(), "claim": claim, "bytes": target.stat().st_size, "sha256": sha256(target)})
    return rows


def regression_summary() -> dict:
    log = RELEASE / "pytest_full.txt"
    text = log.read_text(encoding="utf-8", errors="replace")
    matches = re.findall(r"(\d+) passed, (\d+) skipped, (\d+) xfailed", text)
    if not matches or tuple(map(int, matches[-1])) != (874, 2, 2):
        raise RuntimeError("pytest_full.txt does not contain the required 874 passed / 2 skipped / 2 xfailed result")
    passed, skipped, xfailed = map(int, matches[-1])
    return {
        "command": ".venv\\Scripts\\python.exe -m pytest -q -p no:cacheprovider",
        "passed": passed,
        "skipped": skipped,
        "xfailed": xfailed,
        "raw_log": "pytest_full.txt",
        "raw_log_sha256": sha256(log),
        "environment": "RISK_FORECAST_ENABLED and SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION unset; default-off paths",
        "scope": "Offline software regression only; not real-world risk acceptance and not a blind_v1 rerun.",
    }


def main() -> int:
    source, changed_files = source_snapshot()
    evidence = copy_evidence()
    regression = regression_summary()
    generated_at = datetime.now(timezone.utc).isoformat()
    excluded = {"release_manifest.json", "SHA256SUMS.txt", "VERIFICATION.md", "verification_result.json"}
    release_files = [
        record(path) for path in sorted(RELEASE.rglob("*"))
        if path.is_file() and path.name not in excluded and "__pycache__" not in path.parts
    ]
    manifest = {
        "release_id": RELEASE_ID,
        "package_type": "incremental_candidate",
        "generated_at": generated_at,
        "source": source,
        "incremental_changed_files": changed_files,
        "regression": regression,
        "feature_flags": {
            "RISK_FORECAST_ENABLED": {"default": "off", "acceptance": "not real-world risk acceptance tested"},
            "SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION": {"default": "off", "acceptance": "not validated on new blind data"},
        },
        "blind_v1": {
            "status": "FAIL", "frozen": True, "rerun_by_this_packaging": False,
            "sample_count": 19, "fn": 8, "sample_miss_rate": 0.4211,
            "risk_conditional_recall": 0.5789,
            "macro": {"precision": 0.9, "recall": 0.65, "f1": 0.7333},
            "evidence": "evidence/blind_v1_metrics.json",
        },
        "blind_v2": {
            "status": "pending", "authorization_status": "pending_permission", "freeze": False, "is_gold": False,
            "provisional_counts": {"yes": 89, "partial": 36, "no": 22}, "hard_disagreements": 25,
            "evidence": ["evidence/blind_v2_integrity.md", "evidence/blind_v2_authorization_contacts.md"],
        },
        "overall_acceptance_passed": False,
        "release_decision": "NO-GO",
        "evidence": evidence,
        "release_files": release_files,
        "notes": [
            "This package is independent of reports/release and does not replace or retag the week-1 release.",
            "874 passed / 2 skipped / 2 xfailed is a software regression result, never a substitute for blind risk acceptance.",
            "No model weights, credentials, blind_v2 gold labels or new blind result are included.",
            "Two local symlink tests skipped because Windows privilege was unavailable (WinError 1314); privileged validation remains open.",
        ],
    }
    write_json(RELEASE / "release_manifest.json", manifest)
    sum_rows = [f"{row['sha256']}  {row['path']}" for row in release_files]
    sum_rows.append(f"{sha256(RELEASE / 'release_manifest.json')}  release_manifest.json")
    (RELEASE / "SHA256SUMS.txt").write_text("\n".join(sorted(sum_rows)) + "\n", encoding="utf-8")
    print(json.dumps({
        "release_id": RELEASE_ID, "source_commit": SOURCE_COMMIT, "dirty": source["dirty"],
        "tracked_status_entries": source["tracked_status_entries"], "untracked_files": source["untracked_files"],
        "incremental_changed_files": len(changed_files), "release_files": len(release_files),
        "evidence_snapshots": len(evidence), "regression": regression,
        "release_decision": "NO-GO", "overall_acceptance_passed": False,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
