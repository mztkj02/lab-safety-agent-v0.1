#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UI4-18 / UX-05：对旧会话报告幂等回填「风险分析 Agent」的 LLM 状态字段。

只做**可证实**的回填：
- mode == "mock" 且「风险分析 Agent」trace 没有任何 llm_status/llm_attempted 字段：
  补充 llm_status="skipped_not_enabled", llm_attempted=false,
  llm_status_source="backfill_legacy_mock"。
- 其它（含 mode == "api" 缺字段）：不动 JSON，只在 manifest 里记 action="unknown"。
- 已有 llm_status/llm_attempted 的报告（新报告）：不动，action="already_annotated"。

不修改 verdict / confidence / findings / 原始 conflicts 文本。
默认只 dry-run；`--apply` 才备份 + 写回 + 写 manifest；重复跑不重写已回填文件。
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TARGET_AGENT = "风险分析 Agent"
BACKFILL_SOURCE = "backfill_legacy_mock"
BACKFILL_FIELDS = {
    "llm_status": "skipped_not_enabled",
    "llm_attempted": False,
    "llm_status_source": BACKFILL_SOURCE,
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def discover_reports(sessions_root: Path) -> List[Path]:
    return sorted(p for p in Path(sessions_root).rglob("*_report.json") if p.is_file())


def find_target_traces(report: Dict[str, Any]) -> List[Tuple[int, Dict[str, Any]]]:
    out: List[Tuple[int, Dict[str, Any]]] = []
    for idx, trace in enumerate(report.get("traces") or []):
        if isinstance(trace, dict) and trace.get("agent") == TARGET_AGENT:
            out.append((idx, trace))
    return out


def backfill_report(report: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """返回 (新报告副本, 新增字段清单)；不修改入参。只有 mode == mock 才写字段。"""
    out = copy.deepcopy(report)
    added: List[Dict[str, Any]] = []
    if not isinstance(out, dict) or out.get("mode") != "mock":
        return out, added
    for idx, trace in find_target_traces(out):
        if any(key in trace for key in ("llm_status", "llm_attempted", "llm_status_source")):
            continue
        fields = dict(BACKFILL_FIELDS)
        trace.update(copy.deepcopy(fields))
        added.append({"trace_index": idx, "agent": TARGET_AGENT, "fields_added": fields})
    return out, added


def _report_action(report: Dict[str, Any], added: List[Dict[str, Any]]) -> str:
    if added:
        return "backfilled"
    targets = find_target_traces(report)
    if not targets:
        return "no_risk_trace"
    if any("llm_status" in t or "llm_attempted" in t for _, t in targets):
        return "already_annotated"
    return "unknown"


def _rel(path: Path, base: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def run_backfill(
    sessions_root: Path | str,
    *,
    backup_dir: Optional[Path | str] = None,
    manifest_path: Optional[Path | str] = None,
    apply: bool = False,
    project_root: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """扫描会话目录并可选写回。返回可直接 json.dumps 的统计/清单。"""
    sessions = Path(sessions_root)
    root_base = Path(project_root) if project_root else sessions.parent.parent
    backup = Path(backup_dir) if backup_dir else (Path(root_base) / "reports" / "fusion" / "qa" / "ui418_backfill_backup_r896")
    manifest_file = Path(manifest_path) if manifest_path else (Path(root_base) / "reports" / "fusion" / "qa" / "UI418_BACKFILL_MANIFEST_r896.json")

    counts = {"backfilled": 0, "would_backfill": 0, "already_annotated": 0, "unknown": 0,
              "no_risk_trace": 0, "errors": 0}
    rows: List[Dict[str, Any]] = []
    reports = discover_reports(sessions)

    for path in reports:
        try:
            before_bytes = path.read_bytes()
            data = json.loads(before_bytes.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("report JSON root is not an object")
        except Exception as err:  # noqa: BLE001
            counts["errors"] += 1
            rows.append({
                "path": _rel(path, root_base), "mode": None, "action": "error",
                "error": f"{type(err).__name__}: {str(err)[:200]}",
            })
            continue

        before_hash = _sha256(before_bytes)
        out, added = backfill_report(data)
        action = _report_action(data, added)
        changed = bool(added)
        after_bytes = before_bytes
        if apply and changed:
            after_bytes = (json.dumps(out, ensure_ascii=False, indent=2).rstrip() + "\n").encode("utf-8")
            path.write_bytes(after_bytes)

        backup_rel = None
        if apply:
            backup_path = backup / path.relative_to(sessions)
            backup_path = backup_path.with_name(backup_path.name + ".bak")
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            if not backup_path.exists():
                backup_path.write_bytes(before_bytes)
            backup_rel = _rel(backup_path, root_base)

        if not apply:
            if changed:
                counts["would_backfill"] += 1
            elif action in counts:
                counts[action] += 1
        elif changed:
            counts["backfilled"] += 1
        elif action in counts:
            counts[action] += 1

        rows.append({
            "path": _rel(path, root_base),
            "relative_to_sessions": path.relative_to(sessions).as_posix(),
            "mode": data.get("mode"),
            "action": "would_backfill" if (not apply and changed) else action,
            "target_trace_indices": [idx for idx, _ in find_target_traces(data)],
            "fields_added": added,
            "before_sha256": before_hash,
            "after_sha256": _sha256(after_bytes),
            "backup": backup_rel,
            "evidence": "mode=mock + risk trace lacked llm_status" if changed else (
                "missing llm_status and mode is not mock: left unknown" if action == "unknown" else
                "already has llm_status; untouched" if action == "already_annotated" else
                "no risk-analysis trace"
            ),
        })

    summary: Dict[str, Any] = {
        "schema": "ui418-backfill-r896-v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "sessions_root": str(sessions),
        "backup_dir": str(backup),
        "dry_run": not apply,
        "scanned": len(reports),
        **counts,
        "reports": rows,
    }

    if apply and (counts["backfilled"] > 0 or not manifest_file.exists()):
        manifest_file.parent.mkdir(parents=True, exist_ok=True)
        manifest_file.write_text(json.dumps({
            "schema": "ui418-backfill-manifest-r896-v1",
            "generated_at": summary["generated_at"],
            "sessions_root": str(sessions),
            "backup_dir": str(backup),
            "stats": {k: counts[k] for k in ("backfilled", "would_backfill", "already_annotated", "unknown", "no_risk_trace", "errors")},
            "reports": rows,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        summary["manifest"] = str(manifest_file)
    return summary


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="UI4-18/UX-05 legacy session report llm_status backfill (safe, idempotent).")
    ap.add_argument("--sessions-root", default=str(PROJECT_ROOT / "reports" / "sessions"))
    ap.add_argument("--backup-dir", default=str(PROJECT_ROOT / "reports" / "fusion" / "qa" / "ui418_backfill_backup_r896"))
    ap.add_argument("--manifest", default=str(PROJECT_ROOT / "reports" / "fusion" / "qa" / "UI418_BACKFILL_MANIFEST_r896.json"))
    ap.add_argument("--apply", action="store_true", help="backup original files, write fields and manifest")
    ap.add_argument("--dry-run", action="store_true", help="show what would change; never writes (default)")
    args = ap.parse_args(argv)
    if args.apply and args.dry_run:
        ap.error("--apply and --dry-run are mutually exclusive")
    summary = run_backfill(
        args.sessions_root, backup_dir=args.backup_dir,
        manifest_path=args.manifest, apply=bool(args.apply),
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
