#!/usr/bin/env python3
"""r875 CLI：把一份分析结果打成「给领导看的一页纸 PDF 报告」。

只读既有报告，不写数据库、不改服务端。

常用：

    # 最近一次分析 → PDF
    python scripts/make_report_pdf_r875.py --latest --out reports/fusion/qa/demo_report_r875.pdf

    # 指定记录 id（「我的分析记录」里的那串）
    python scripts/make_report_pdf_r875.py --id 20261221_140426_812753_flammable_01 --out out.pdf

    # 直接给报告 JSON
    python scripts/make_report_pdf_r875.py \
        --report "reports/sessions/20261129_153326_台面丙酮_高锰酸钾/台面丙酮_高锰酸钾_report.json" --out out.pdf

    # 看有哪些记录可打
    python scripts/make_report_pdf_r875.py --list --limit 20

    # 只出 HTML（不依赖 Edge；可自己再「另存为 PDF」）
    python scripts/make_report_pdf_r875.py --latest --no-pdf --html-out report.html

退出码：0 成功；2 找不到记录/报告；3 PDF 生成失败。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import report_pdf_r875 as rpt  # noqa: E402


def _default_out(record_id: str) -> Path:
    safe = "".join(ch if ch.isalnum() or ch in "-_. " else "_" for ch in record_id).strip() or "report"
    return PROJECT_ROOT / "reports" / "fusion" / "qa" / f"report_{safe}_{rpt.MODULE_VERSION}.pdf"


def _print_records(records: List[Dict[str, Any]]) -> None:
    if not records:
        print("没有找到任何分析记录（reports/sessions 为空）。")
        return
    print(f"{'时间':<20} {'id':<34} {'样例':<26} {'风险':<8} 摘要")
    print("-" * 120)
    for item in records:
        sample = item.get("title") or item.get("sample_id") or "-"
        print(
            f"{item.get('time', '-')[:19]:<20} {str(item.get('id', ''))[:34]:<34} "
            f"{sample[:26]:<26} {str(item.get('severity', '-'))[:8]:<8} {item.get('summary', '')}"
        )


def _load_target(args: argparse.Namespace) -> tuple[Dict[str, Any], Dict[str, Any] | None, Path | None]:
    """按 --report / --id / --latest 取一份报告，返回 (report, record_meta, report_path)。"""
    if args.report:
        path = Path(args.report).expanduser()
        if not path.is_absolute():
            path = (Path.cwd() / path).resolve()
        if not path.is_file():
            raise SystemExit(f"[error] 报告 JSON 不存在：{path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        try:
            session_root = path.resolve().parent.parent
            meta = rpt._meta_from_report(path.resolve(), session_root, data, PROJECT_ROOT)
        except Exception:
            meta = None
        return data, meta, path.resolve()

    if args.id:
        loaded = rpt.load_analysis_record(args.id, PROJECT_ROOT)
        return loaded["report"], loaded["record"], Path(loaded["record"]["report_path"])

    records = rpt.list_analysis_records(PROJECT_ROOT, limit=1)
    if not records:
        raise SystemExit("[error] 还没有任何分析记录，先跑一次分析（或改用 --report 指定 JSON）。")
    loaded = rpt.load_analysis_record(records[0]["id"], PROJECT_ROOT)
    return loaded["report"], loaded["record"], Path(loaded["record"]["report_path"])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="LabScope 一页纸 PDF 报告生成（r875）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--latest", action="store_true", help="用最近一次分析结果（默认）")
    target.add_argument("--id", help="按「我的分析记录」的 id 取")
    target.add_argument("--report", help="直接指定 *_report.json 路径")
    parser.add_argument("--list", action="store_true", help="只列可用记录，不出报告")
    parser.add_argument("--limit", type=int, default=20, help="--list 时最多显示多少条（默认 20）")
    parser.add_argument("--out", help="输出 PDF 路径（默认 reports/fusion/qa/report_<id>_r875.pdf）")
    parser.add_argument("--html-out", help="同时保留 HTML（默认不留，用临时文件）")
    parser.add_argument("--no-pdf", action="store_true", help="只生成 HTML，不调用 Edge")
    parser.add_argument("--no-image", action="store_true", help="不嵌入原图（纯文字报告）")
    parser.add_argument("--edge", help="Edge 可执行文件路径（默认自动探测）")
    parser.add_argument("--json", action="store_true", help="只输出 JSON 结果（便于脚本调用）")
    return parser


def main(argv: List[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list:
        records = rpt.list_analysis_records(PROJECT_ROOT, limit=args.limit)
        if args.json:
            print(json.dumps(records, ensure_ascii=False, indent=2))
        else:
            _print_records(records)
        return 0

    try:
        report, meta, report_path = _load_target(args)
    except SystemExit as err:  # 统一退出码
        print(str(err.code))
        return 2
    except KeyError as err:
        print(f"[error] {err.args[0] if err.args else err}")
        return 2

    record_id = (meta or {}).get("id") or rpt._record_id(report, report_path)
    out_pdf = Path(args.out).expanduser() if args.out else _default_out(str(record_id))
    if not out_pdf.is_absolute():
        out_pdf = (Path.cwd() / out_pdf).resolve()
    html_kwargs = {
        "root": PROJECT_ROOT,
        "report_path": report_path,
        "include_image": not args.no_image,
    }

    if args.no_pdf:
        out_html = Path(args.html_out).expanduser() if args.html_out else out_pdf.with_suffix(".html")
        if not out_html.is_absolute():
            out_html = (Path.cwd() / out_html).resolve()
        html_path = rpt.write_report_html(report, out_html, **html_kwargs)
        payload: Dict[str, Any] = {
            "ok": True, "html": str(html_path), "bytes": html_path.stat().st_size,
            "record": meta, "pdf": "",
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"[ok] HTML: {html_path}（{payload['bytes']} B）")
            print("     用浏览器打开后 Ctrl+P 即可另存为 PDF。")
        return 0

    result = rpt.render_report_pdf(
        report,
        out_pdf,
        out_html=args.html_out,
        edge=args.edge,
        **html_kwargs,
    )
    result["record"] = meta
    if result.get("ok"):
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            pages = result.get("pages")
            print(f"[ok] PDF: {result['path']}")
            print(f"     大小：{result['bytes']} B｜页数：{pages if pages is not None else '未知'}"
                  f"｜Edge：{Path(result.get('edge') or '').name}")
            if result.get("html"):
                print(f"     HTML：{result['html']}")
            if meta:
                print(f"     记录：{meta.get('id')}｜{meta.get('time')}｜{meta.get('summary')}")
        return 0

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[fail] {result.get('error') or '未知错误'}")
        if result.get("stderr"):
            print(f"       Edge stderr: {result['stderr']}")
        print("       兜底：加 --no-pdf --html-out report.html 先出 HTML。")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
