#!/usr/bin/env python3
"""Verify package hashes and frozen commit binding; never an acceptance test."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path, PurePosixPath


RELEASE = Path(__file__).resolve().parent
ROOT = RELEASE.parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_bytes(command: list[str]) -> bytes:
    return subprocess.run(command, cwd=ROOT, capture_output=True, check=True).stdout


def safe_relative(value: str) -> bool:
    path = PurePosixPath(value)
    return bool(value) and not path.is_absolute() and ".." not in path.parts


def main() -> int:
    failures: list[str] = []
    manifest_path = RELEASE / "release_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    release_rows = manifest.get("release_files", [])

    for row in release_rows:
        relative = row["path"]
        path = RELEASE / relative
        if not safe_relative(relative) or not path.is_file():
            failures.append(f"missing or unsafe release file: {relative}")
        elif path.stat().st_size != row["bytes"] or sha256(path) != row["sha256"]:
            failures.append(f"release file hash/size mismatch: {relative}")

    for row in manifest.get("evidence", []):
        path = RELEASE / row["snapshot"]
        if not safe_relative(row["snapshot"]) or not path.is_file():
            failures.append(f"missing or unsafe evidence snapshot: {row['snapshot']}")
        elif sha256(path) != row["sha256"]:
            failures.append(f"evidence snapshot mismatch: {row['snapshot']}")

    sums_path = RELEASE / "SHA256SUMS.txt"
    sums: dict[str, str] = {}
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        digest, separator, relative = line.partition("  ")
        if not separator or len(digest) != 64 or not safe_relative(relative) or relative in sums:
            failures.append(f"invalid SHA256SUMS row: {line}")
            continue
        sums[relative] = digest
        path = RELEASE / relative
        if not path.is_file() or sha256(path) != digest:
            failures.append(f"SHA256SUMS mismatch: {relative}")
    expected_sums = {row["path"] for row in release_rows} | {"release_manifest.json"}
    if (RELEASE / "VERIFICATION.md").is_file():
        expected_sums.add("VERIFICATION.md")
    if set(sums) != expected_sums:
        failures.append(f"SHA256SUMS coverage mismatch: missing={sorted(expected_sums - set(sums))}, extra={sorted(set(sums) - expected_sums)}")

    allowed_unlisted = {"SHA256SUMS.txt", "VERIFICATION.md", "verification_result.json"}
    actual = {path.relative_to(RELEASE).as_posix() for path in RELEASE.rglob("*") if path.is_file() and "__pycache__" not in path.parts}
    unexpected = actual - set(sums) - allowed_unlisted
    if unexpected:
        failures.append(f"unlisted package files: {sorted(unexpected)}")

    source = manifest["source"]
    patch_path = RELEASE / source["incremental_patch"]
    source_binding = "FAIL"
    try:
        commit = source["commit"]
        base = source["base_commit"]
        scope = source["incremental_scope"]
        if git_bytes(["git", "rev-parse", source["base_tag"]]).decode().strip() != base:
            failures.append("base tag moved")
        git_bytes(["git", "cat-file", "-e", f"{commit}^{{commit}}"])
        expected_patch = git_bytes([
            "git", "diff", "--binary", "--full-index", "--no-ext-diff", "--no-textconv", "--no-color",
            base, commit, "--", *scope,
        ])
        if not patch_path.is_file() or patch_path.read_bytes() != expected_patch:
            failures.append("incremental patch does not equal the frozen commit-to-commit diff")
        if sha256(patch_path) != source["incremental_patch_sha256"]:
            failures.append("incremental patch digest differs from source manifest")
        changed = git_bytes(["git", "diff", "--name-status", base, commit, "--", *scope]).decode("utf-8").splitlines()
        if changed != manifest.get("incremental_changed_files"):
            failures.append("incremental changed-file list mismatch")
        source_binding = "PASS" if not any("patch" in item or "base tag" in item or "changed-file" in item for item in failures) else "FAIL"
    except (OSError, subprocess.CalledProcessError) as exc:
        failures.append(f"frozen Git source verification failed: {exc}")

    semantic_checks = {
        "NO-GO": manifest.get("release_decision") == "NO-GO",
        "overall_acceptance_passed=false": manifest.get("overall_acceptance_passed") is False,
        "blind_v1 FAIL": manifest.get("blind_v1", {}).get("status") == "FAIL",
        "blind_v1 not rerun": manifest.get("blind_v1", {}).get("rerun_by_this_packaging") is False,
        "blind_v2 pending": manifest.get("blind_v2", {}).get("status") == "pending",
        "blind_v2 freeze=false": manifest.get("blind_v2", {}).get("freeze") is False,
        "blind_v2 not gold": manifest.get("blind_v2", {}).get("is_gold") is False,
        "forecast default off": manifest.get("feature_flags", {}).get("RISK_FORECAST_ENABLED", {}).get("default") == "off",
        "reagent exemption default off": manifest.get("feature_flags", {}).get("SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION", {}).get("default") == "off",
        "874/2/2 regression": (manifest.get("regression", {}).get("passed"), manifest.get("regression", {}).get("skipped"), manifest.get("regression", {}).get("xfailed")) == (874, 2, 2),
        "dirty state recorded": manifest.get("source", {}).get("dirty") is True,
    }
    failures.extend(f"semantic check failed: {name}" for name, passed in semantic_checks.items() if not passed)

    result = {
        "release_id": manifest.get("release_id"),
        "source_commit": source.get("commit"),
        "repository_head_at_packaging": source.get("repository_head_at_packaging"),
        "dirty_at_packaging": source.get("dirty"),
        "manifest_release_files": len(release_rows),
        "evidence_snapshots": len(manifest.get("evidence", [])),
        "incremental_changed_files": len(manifest.get("incremental_changed_files", [])),
        "sha256_entries_checked": len(sums),
        "semantic_checks_passed": sum(bool(value) for value in semantic_checks.values()),
        "semantic_checks_total": len(semantic_checks),
        "source_binding": source_binding,
        "package_verification": "PASS" if not failures else "FAIL",
        "regression": manifest.get("regression", {}),
        "blind_v1": manifest.get("blind_v1", {}).get("status"),
        "blind_v2": {"status": manifest.get("blind_v2", {}).get("status"), "freeze": manifest.get("blind_v2", {}).get("freeze")},
        "release_decision": "NO-GO",
        "overall_acceptance_passed": False,
        "failures": failures,
        "note": "Hash and frozen-source verification only. Runtime HEAD may advance with documentation-only commits. This is not real-world risk acceptance.",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
