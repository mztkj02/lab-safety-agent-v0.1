"""把 dataset/ 的换行统一成 LF，并同步刷新 manifest 里的 bytes / sha256。

背景：仓库在 Windows 上开启了 core.autocrlf=true，三个 .jsonl 被转成 CRLF 入库，
文件比 manifest 里记录的多出「行数」个字节（sft_dev 41 行 → +41），
`tests/test_experience_dataset.py::test_manifest_matches_files` 因此失败。
修法不是改测试，而是把数据与 manifest 一起归一到 LF。

用法：python scripts/normalize_dataset_eol.py [--check]
"""

import argparse
import hashlib
import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
DATA = PROJECT / "dataset"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="只看差异，不写文件")
    args = parser.parse_args()

    manifest_path = DATA / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    changed_files, changed_meta = [], []

    for name, meta in manifest.get("files", {}).items():
        path = DATA / name
        if not path.exists():
            continue
        raw = path.read_bytes()
        if b"\r\n" in raw:
            if not args.check:
                path.write_bytes(raw.replace(b"\r\n", b"\n"))
            changed_files.append(name)
            raw = raw.replace(b"\r\n", b"\n")
        new_meta = {"bytes": len(raw), "sha256": sha256_from(raw)}
        if meta.get("bytes") != new_meta["bytes"] or meta.get("sha256") != new_meta["sha256"]:
            meta.update(new_meta)
            changed_meta.append(name)

    if not args.check and changed_meta:
        # Write canonical LF bytes even on Windows (avoid re-introducing CRLF into manifest).
        manifest_path.write_bytes((json.dumps(manifest, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))

    print("换行改为 LF:", changed_files or "无")
    print("manifest 刷新:", changed_meta or "无")


def sha256_from(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()[:16]


if __name__ == "__main__":
    main()
