"""打包：① 整个项目（不含外部训练图，约 27MB）② 外部训练图单独一包。

外部图 93MB，和项目放一起会超过微信单文件 100MB 上限，所以拆成两个包。
"""

import datetime
import zipfile
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
OUT_DIR = Path(r"D:\XHHinfo\tmp")
STAMP = f"{datetime.date.today():%Y%m%d}"

EXCLUDE_DIRS = {".venv", ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
EXCLUDE_FILES = {".env"}
EXCLUDE_SUFFIX = {".pyc", ".pyo"}


def zip_tree(out: Path, skip_roots: set[str]) -> None:
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in ROOT.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT)
            if set(rel.parts) & EXCLUDE_DIRS or path.name in EXCLUDE_FILES or path.suffix in EXCLUDE_SUFFIX:
                continue
            if skip_roots and any(rel.as_posix().startswith(root + "/") for root in skip_roots):
                continue
            zf.write(path, rel.as_posix())
            count += 1
    print(f"{out.name}  文件 {count} 个  {out.stat().st_size/1024/1024:.1f} MB")


def zip_dir(out: Path, directory: Path, prefix: str) -> None:
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in directory.rglob("*"):
            if path.is_file():
                zf.write(path, f"{prefix}/{path.relative_to(directory).as_posix()}")
                count += 1
    print(f"{out.name}  文件 {count} 个  {out.stat().st_size/1024/1024:.1f} MB")


def main() -> None:
    main_zip = OUT_DIR / f"lab-safety-agent-v0.1_{STAMP}.zip"
    zip_tree(main_zip, skip_roots={"data/external", "data/detect/images",
                                   "data/detect/train", "data/detect/val",
                                   "models/lab_detector/run", "weights/clip"})

    external = ROOT / "data" / "external"
    external_zip = OUT_DIR / f"lab-safety-agent-external-images_{STAMP}.zip"
    if external.exists():
        zip_dir(external_zip, external, "data/external")


if __name__ == "__main__":
    main()
