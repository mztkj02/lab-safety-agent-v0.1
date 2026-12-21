#!/usr/bin/env python3
"""按用户偏好的 ``retention_days`` 清理运行产物（r885）。

读取 ``configs/ux_preferences.json`` 的 ``retention_days``（默认 1 天，范围 1-365），
然后委托既有的 ``scripts/cleanup_reports.py`` 执行清理；白名单、git 跟踪保护、
``reports/logs/`` 永不删等规则全部沿用 cleanup_reports，本脚本不另写删除逻辑。

用法：
    .venv/Scripts/python.exe scripts/cleanup_by_prefs_r885.py              # 预览（dry-run，不删任何东西）
    .venv/Scripts/python.exe scripts/cleanup_by_prefs_r885.py --apply      # 真的删（按 prefs 的 retention_days）
    .venv/Scripts/python.exe scripts/cleanup_by_prefs_r885.py --json       # 机器可读（JSON；dry-run 除非加 --apply）
    .venv/Scripts/python.exe scripts/cleanup_by_prefs_r885.py --root D:\\tmp\\demo --prefs D:\\tmp\\prefs.json

习惯上先用 dry-run 看清单，确认后再加 --apply。默认行为永远是「只看不删」。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
for _path in (PROJECT_ROOT / "src", SCRIPTS_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import cleanup_reports  # noqa: E402  (existing whitelist-based cleanup)
import preferences_r885 as prefs_mod  # noqa: E402

DEFAULT_PREFS_PATH = PROJECT_ROOT / "configs" / "ux_preferences.json"


def resolve_retention(prefs_path: Any = None) -> tuple[int, List[str]]:
    """Read ``retention_days`` from prefs; invalid/missing fields fall back to 1."""
    target = Path(prefs_path) if prefs_path is not None else DEFAULT_PREFS_PATH
    prefs, warnings = prefs_mod.load_with_warnings(target)
    return int(prefs["retention_days"]), warnings


def run(root: Any = None, prefs_path: Any = None, *, apply: bool = False) -> Dict[str, Any]:
    """Run cleanup_reports with the pref retention; dry-run unless ``apply=True``."""
    root_path = Path(root) if root is not None else PROJECT_ROOT
    days, warnings = resolve_retention(prefs_path)
    report = cleanup_reports.run(root_path, days=days, apply=bool(apply))
    report["retention_source"] = {
        "prefs_path": str(Path(prefs_path) if prefs_path is not None else DEFAULT_PREFS_PATH),
        "retention_days": days,
        "warnings": warnings,
    }
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cleanup_by_prefs_r885",
        description="按 configs/ux_preferences.json 的 retention_days 清理运行产物（默认 dry-run；--apply 才真删）",
    )
    parser.add_argument("--root", default=str(PROJECT_ROOT), help="项目根目录（默认本仓库）")
    parser.add_argument("--prefs", default=None, help="偏好 JSON 路径（默认 configs/ux_preferences.json）")
    parser.add_argument("--apply", action="store_true", help="真的删除（默认只预览）")
    parser.add_argument("--json", action="store_true", help="输出 JSON（CI / 测试用）")
    parser.add_argument("--show", type=int, default=6, help="文本模式每类最多列几项（默认 6）")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"[ERROR] 目录不存在：{root}", file=sys.stderr)
        return 2
    prefs_path = Path(args.prefs) if args.prefs else DEFAULT_PREFS_PATH
    if args.prefs and not prefs_path.is_file():
        print(f"[ERROR] 偏好文件不存在：{prefs_path}", file=sys.stderr)
        return 2

    try:
        days, warnings = resolve_retention(prefs_path)
    except Exception as exc:  # noqa: BLE001 - surface a clear CLI error
        print(f"[ERROR] 读取偏好失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if days < 1:
        print(f"[ERROR] retention_days 必须 >= 1（当前 {days}）", file=sys.stderr)
        return 2

    report = cleanup_reports.run(root, days=days, apply=bool(args.apply))
    report["retention_source"] = {
        "prefs_path": str(prefs_path),
        "retention_days": days,
        "warnings": warnings,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for warning in warnings:
            print(f"[prefs] {warning}", file=sys.stderr)
        print(f"偏好：{prefs_path} → retention_days={days}")
        cleanup_reports.render_text(report, show=max(args.show, 1))

    return 1 if report.get("failures") else 0


if __name__ == "__main__":
    raise SystemExit(main())
