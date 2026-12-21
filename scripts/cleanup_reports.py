#!/usr/bin/env python3
"""清理运行产物：默认只看不删，确认后再 --apply。

用法：
    .venv/Scripts/python.exe scripts/cleanup_reports.py              # 预览（dry-run，不删任何东西）
    .venv/Scripts/python.exe scripts/cleanup_reports.py --apply       # 真的删
    .venv/Scripts/python.exe scripts/cleanup_reports.py --days 30     # 报告保留最近 30 天（默认 7）
    .venv/Scripts/python.exe scripts/cleanup_reports.py --json        # 机器可读（CI/测试用）

只碰白名单里的东西：
    __pycache__/          任意深度（.venv/.git 内不动）
    .pytest_cache/        同上
    顶层 tmp*/            仓库根目录的临时工作目录/文件（按天数）
    reports/ 下的超期产物  按天数，reports/logs/ 永远保留
    *.bak* 备份文件       reports/ 与 tmp*/ 下的，按天数

绝不删：代码（src/app/ui/scripts/tests）、配置（configs/**、.env）、权重（models/**、
weights/**）、数据（data/**、dataset/**、knowledge/**）、git 跟踪的文件、reports/logs/。

说明文档：docs/OPS_r875.md
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DAYS = 7

#: 扫描时直接跳过的目录名（这些里面不会有我们要清理的东西，也不该被误扫）。
PRUNE_DIRS = {".git", ".venv", "venv", "env", "node_modules", "__pytest_tmp__"}

#: reports/ 下永远不删的名字（运行态数据库、审计日志、日志目录）。
KEEP_REPORT_NAMES = {"logs", "events.sqlite3", "tool_calls.jsonl"}

#: 顶层不当作 tmp 的入口（tmp 前缀匹配但要排除这些真实目录）。
TMP_EXCLUDE = {"tmp"}

KINDS = {
    "cache": "__pycache__ / .pytest_cache",
    "tmp": "顶层 tmp* 临时目录",
    "report": "reports/ 超期报告",
    "bak": "旧 *.bak 备份",
}


# --------------------------------------------------------------------------- 基础工具
def _now() -> float:
    return time.time()


def _human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} TB"


def _path_size(path: Path) -> int:
    """目录递归求和；文件直接取大小。失败一律当 0（清理不该因为个别文件报错而中断）。"""
    try:
        if path.is_symlink() or path.is_file():
            return path.stat().st_size
    except OSError:
        return 0
    total = 0
    for dirpath, dirnames, filenames in os.walk(path, onerror=lambda _e: None):
        dirnames[:] = [d for d in dirnames if d not in PRUNE_DIRS]
        for name in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, name))
            except OSError:
                continue
    return total


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return float("inf")


def _rel(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _inside(root: Path, path: Path) -> bool:
    try:
        resolved = path.resolve()
    except OSError:
        return False
    root_resolved = root.resolve()
    return resolved == root_resolved or root_resolved in resolved.parents


def _tracked_files(root: Path) -> set[str]:
    """git 跟踪的文件（相对 root 的 posix 路径）。拿不到就返回空集合。"""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True, timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode != 0:
        return set()
    raw = proc.stdout.decode("utf-8", "replace")
    return {item for item in raw.split("\0") if item}


# --------------------------------------------------------------------------- 候选收集
def _cache_candidates(root: Path) -> Iterable[Tuple[Path, str, str]]:
    for dirpath, dirnames, _filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in PRUNE_DIRS]
        for name in list(dirnames):
            if name in ("__pycache__", ".pytest_cache"):
                target = Path(dirpath) / name
                dirnames.remove(name)
                yield target, "cache", "Python 缓存，删了会自动重建"


def _root_tmp_candidates(root: Path, cutoff: float) -> Iterable[Tuple[Path, str, str]]:
    try:
        entries = sorted(root.iterdir(), key=lambda item: item.name)
    except OSError:
        return
    for entry in entries:
        name = entry.name
        if not name.lower().startswith("tmp"):
            continue
        if name in TMP_EXCLUDE:
            # `tmp/` 是长期工作目录：只清它里面的缓存，不整体删
            continue
        if _mtime(entry) >= cutoff:
            continue
        yield entry, "tmp", f"临时目录/文件，最后修改早于保留期限（{name}）"


def _bak_candidates(root: Path, cutoff: float) -> Iterable[Tuple[Path, str, str]]:
    """reports/ 与 tmp*/ 下的 *.bak*；configs/ 等代码配置区的备份一律不动。"""
    scan_roots: List[Path] = []
    reports = root / "reports"
    if reports.is_dir():
        scan_roots.append(reports)
    try:
        scan_roots.extend(entry for entry in root.iterdir()
                          if entry.is_dir() and entry.name.lower().startswith("tmp"))
    except OSError:
        pass
    for base in scan_roots:
        for dirpath, dirnames, filenames in os.walk(base, onerror=lambda _e: None):
            dirnames[:] = [name for name in dirnames if name not in PRUNE_DIRS]
            for name in filenames:
                if ".bak" not in name.lower():
                    continue
                target = Path(dirpath) / name
                if _mtime(target) >= cutoff:
                    continue
                yield target, "bak", "旧备份文件（.bak），原文件仍在"


def _report_candidates(root: Path, cutoff: float,
                       tracked: set[str]) -> Iterable[Tuple[Path, str, str]]:
    reports = root / "reports"
    if not reports.is_dir():
        return
    stack: List[Path] = [reports]
    while stack:
        current = stack.pop()
        try:
            entries = sorted(os.scandir(current), key=lambda item: item.name)
        except OSError:
            continue
        for entry in entries:
            target = Path(entry.path)
            name = entry.name
            if name in KEEP_REPORT_NAMES:
                continue
            rel = _rel(root, target)
            if rel in tracked or any(item.startswith(rel + "/") for item in tracked):
                continue  # git 跟踪的文件/目录：删了会让工作区变脏
            try:
                is_dir = entry.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if _mtime(target) >= cutoff:
                if is_dir:
                    stack.append(target)
                continue
            yield target, "report", "reports/ 下超过保留期限的产物"


def collect(root: Path, days: int) -> List[Tuple[Path, str, str, int]]:
    """返回去重后的候选（路径, 类别, 原因, 字节数），父子不重复。"""
    root = Path(root).resolve()
    cutoff = _now() - max(days, 1) * 86400
    tracked = _tracked_files(root)

    raw: List[Tuple[Path, str, str]] = []
    raw.extend(_cache_candidates(root))
    raw.extend(_root_tmp_candidates(root, cutoff))
    raw.extend(_bak_candidates(root, cutoff))
    raw.extend(_report_candidates(root, cutoff, tracked))

    # 去重 + 去掉「父路径已在计划里」的子项：按层级从浅到深挑，浅的赢
    chosen: List[Tuple[Path, str, str]] = []
    chosen_resolved: List[Path] = []
    for path, kind, reason in sorted(raw, key=lambda item: (len(item[0].parts), str(item[0]))):
        if not _inside(root, path) or path.resolve() == root:
            continue
        try:
            resolved = path.resolve()
        except OSError:
            continue
        if any(resolved == parent or parent in resolved.parents for parent in chosen_resolved):
            continue
        chosen.append((path, kind, reason))
        chosen_resolved.append(resolved)

    result: List[Tuple[Path, str, str, int]] = []
    for path, kind, reason in chosen:
        result.append((path, kind, reason, _path_size(path)))
    result.sort(key=lambda item: (item[1], _rel(root, item[0])))
    return result


# --------------------------------------------------------------------------- 删除
def _force_remove(func, path, _exc_info) -> None:
    """Windows 上只读文件会让 rmtree 失败，去掉只读位再试一次。"""
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        func(path)
    except OSError:
        pass


def _delete(path: Path) -> bool:
    try:
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path, onerror=_force_remove)
        else:
            os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
            path.unlink()
        return True
    except OSError:
        return False


def run(root: Path, days: int = DEFAULT_DAYS, apply: bool = False) -> Dict[str, Any]:
    root = Path(root).resolve()
    plan = collect(root, days)

    kinds: Dict[str, Dict[str, int]] = {}
    items: List[Dict[str, Any]] = []
    failures: List[str] = []
    freed = 0
    deleted = 0

    for path, kind, reason, size in plan:
        entry = {
            "path": _rel(root, path),
            "kind": kind,
            "bytes": size,
            "reason": reason,
        }
        bucket = kinds.setdefault(kind, {"items": 0, "bytes": 0})
        bucket["items"] += 1
        bucket["bytes"] += size
        if apply:
            if _inside(root, path) and _delete(path):
                entry["deleted"] = True
                freed += size
                deleted += 1
            else:
                entry["deleted"] = False
                failures.append(entry["path"])
        items.append(entry)

    total_bytes = sum(item["bytes"] for item in items)
    return {
        "schema_version": 1,
        "root": str(root),
        "apply": bool(apply),
        "days": days,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "total_items": len(items),
        "total_bytes": total_bytes,
        "freed_bytes": freed if apply else 0,
        "deleted_items": deleted if apply else 0,
        "kinds": kinds,
        "items": items,
        "failures": failures,
    }


# --------------------------------------------------------------------------- 输出
def render_text(report: Dict[str, Any], show: int = 6) -> None:
    apply = report["apply"]
    title = "== 清理运行产物 ==" if apply else "== 清理预览（dry-run，未删除任何文件）=="
    print(title)
    print(f"   项目根目录：{report['root']}")
    print(f"   保留期限：最近 {report['days']} 天（--days 可调）")
    print("")

    if not report["items"]:
        print(" ✔ 没有可清理的东西，干净。")
        return

    for kind, label in KINDS.items():
        bucket = report["kinds"].get(kind)
        if not bucket:
            continue
        print(f" [{label}] {bucket['items']} 项 / {_human(bucket['bytes'])}")
        shown = [item for item in report["items"] if item["kind"] == kind][:show]
        for item in shown:
            print(f"    - {item['path']}（{_human(item['bytes'])}）")
        rest = bucket["items"] - len(shown)
        if rest > 0:
            print(f"    … 另有 {rest} 项（--show N 可多列）")
    print("")
    if apply:
        print(f" 已删除 {report['deleted_items']} 项，释放 {_human(report['freed_bytes'])}")
        if report["failures"]:
            print(f" {len(report['failures'])} 项删除失败（可能被占用）：")
            for path in report["failures"][:5]:
                print(f"    - {path}")
    else:
        print(f" 合计可释放：{_human(report['total_bytes'])}（{report['total_items']} 项）")
        print(" 确认没问题后加 --apply 执行；只想改保留期限用 --days N。")
    print(" 白名单之外的东西（代码/配置/权重/数据/git 跟踪文件）一律不动。")
    print(" 说明：docs/OPS_r875.md")


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cleanup_reports",
        description="清理运行产物（默认 dry-run；--apply 才真删；只碰白名单目录）",
    )
    parser.add_argument("--root", default=str(PROJECT_ROOT), help="项目根目录（默认本仓库）")
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS,
                        help=f"报告/临时目录/备份的保留天数（默认 {DEFAULT_DAYS}，最小 1）")
    parser.add_argument("--apply", action="store_true", help="真的删除（默认只预览）")
    parser.add_argument("--json", action="store_true", help="输出 JSON（CI / 测试用）")
    parser.add_argument("--show", type=int, default=6, help="每类最多列几项（默认 6）")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"[ERROR] 目录不存在：{root}", file=sys.stderr)
        return 2
    if args.days < 1:
        print("[ERROR] --days 至少 1（不允许一次清空所有产物）", file=sys.stderr)
        return 2

    report = run(root, days=args.days, apply=args.apply)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        render_text(report, show=max(args.show, 1))

    return 1 if report["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
