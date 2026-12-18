#!/usr/bin/env python3
"""Verify release file, model, config and evidence hashes; not an acceptance test."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


RELEASE = Path(__file__).resolve().parent
ROOT = RELEASE.parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    manifest_path = RELEASE / "release_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    failures: list[str] = []
    checked = 0

    for row in manifest.get("release_files", []):
        path = RELEASE / row["path"]
        checked += 1
        if not path.is_file():
            failures.append(f"missing release file: {row['path']}")
        elif sha256(path) != row["sha256"]:
            failures.append(f"release file hash mismatch: {row['path']}")

    for group in ("models", "configs", "plugin_files"):
        for row in manifest.get(group, []):
            path = ROOT / row["path"]
            checked += 1
            if not path.is_file():
                failures.append(f"missing {group} file: {row['path']}")
            elif sha256(path) != row["sha256"]:
                failures.append(f"{group} hash mismatch: {row['path']}")

    evidence_manifest = json.loads((RELEASE / "evidence/manifest.json").read_text(encoding="utf-8"))
    for row in evidence_manifest.get("evidence", []):
        path = ROOT / row["path"]
        checked += 1
        if not path.is_file():
            failures.append(f"missing evidence file: {row['path']}")
        elif sha256(path) != row["sha256"]:
            failures.append(f"evidence hash mismatch: {row['path']}")

    result = {
        "release_id": manifest.get("release_id"),
        "source_commit": manifest.get("source", {}).get("commit"),
        "dirty_at_packaging": manifest.get("source", {}).get("dirty"),
        "checked_files": checked,
        "failures": failures,
        "hash_verification": "PASS" if not failures else "FAIL",
        "overall_acceptance_passed": False,
        "note": "Hash verification only; blind_v1 remains FAIL and overall safety acceptance is NO-GO.",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
