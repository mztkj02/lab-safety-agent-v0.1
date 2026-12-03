"""把整个项目打成 zip（排除 .venv / .git / 缓存 / .env），供交付。"""

import zipfile
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
EXCLUDE_DIRS = {".venv", ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
EXCLUDE_FILES = {".env"}
EXCLUDE_SUFFIX = {".pyc", ".pyo"}


def main() -> None:
    out = Path(r"D:\XHHinfo\tmp") / f"lab-safety-agent-v0.1_{__import__('datetime').date.today():%Y%m%d}.zip"
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in ROOT.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT)
            if set(rel.parts) & EXCLUDE_DIRS or path.name in EXCLUDE_FILES or path.suffix in EXCLUDE_SUFFIX:
                continue
            zf.write(path, rel.as_posix())
            count += 1
    size_mb = out.stat().st_size / 1024 / 1024
    print(f"{out}  文件 {count} 个  {size_mb:.1f} MB")


if __name__ == "__main__":
    main()
