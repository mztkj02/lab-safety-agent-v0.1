#!/usr/bin/env python3
"""Package release documents plus the self-contained team-chat plugin.

Run only after lead declares the final code freeze. This script does not build
or modify project core code and does not rerun acceptance.
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path


RELEASE = Path(__file__).resolve().parent
ROOT = RELEASE.parents[1]
ARCHIVE = RELEASE / "lab-safety-agent-week1-release-20261218.zip"
CHECKSUM = RELEASE / "lab-safety-agent-week1-release-20261218.zip.sha256"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def release_sources() -> list[tuple[Path, str]]:
    rows: list[tuple[Path, str]] = []
    for path in sorted(RELEASE.rglob("*")):
        if not path.is_file():
            continue
        if path in {ARCHIVE, CHECKSUM}:
            continue
        if "rollback_backup" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix.lower() == ".pyc":
            continue
        rows.append((path, path.relative_to(RELEASE).as_posix()))
    return rows


def plugin_sources() -> list[tuple[Path, str]]:
    plugin_root = ROOT / "plugins" / "dsh-team-chat"
    rows: list[tuple[Path, str]] = []
    for path in sorted(plugin_root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in {"node_modules", ".git", "__pycache__"} for part in path.parts):
            continue
        if path.suffix.lower() == ".pyc":
            continue
        rows.append((path, path.relative_to(ROOT).as_posix()))
    return rows


def main() -> int:
    manifest = json.loads((RELEASE / "release_manifest.json").read_text(encoding="utf-8"))
    for row in manifest.get("plugin_files", []):
        path = ROOT / row["path"]
        if not path.is_file() or sha256(path) != row["sha256"]:
            raise SystemExit(f"plugin hash mismatch: {row['path']}")

    sources = release_sources() + plugin_sources()
    temp_archive = ARCHIVE.with_name(ARCHIVE.name + ".tmp")
    try:
        with zipfile.ZipFile(temp_archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path, arcname in sources:
                archive.write(path, arcname)

        with zipfile.ZipFile(temp_archive, "r") as archive:
            names = archive.namelist()
            nested = [name for name in names if name.endswith(".zip")]
            if nested:
                raise SystemExit(f"nested archives found: {nested}")
            plugin_entries = [name for name in names if name.startswith("plugins/dsh-team-chat/")]
            if not plugin_entries:
                raise SystemExit("plugin source missing from archive")

        temp_archive.replace(ARCHIVE)
    finally:
        if temp_archive.exists():
            temp_archive.unlink()

    digest = sha256(ARCHIVE)
    CHECKSUM.write_text(f"{digest}  {ARCHIVE.name}\n", encoding="utf-8")

    print(json.dumps({
        "archive": str(ARCHIVE),
        "bytes": ARCHIVE.stat().st_size,
        "sha256": digest,
        "entries": len(names),
        "plugin_entries": len(plugin_entries),
        "overall_acceptance_passed": False,
        "note": "Archive integrity only; blind_v1 remains FAIL and overall safety acceptance is NO-GO.",
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
