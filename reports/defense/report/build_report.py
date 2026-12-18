#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the final Chinese defense-report PDF from report.html.

What it does
------------
1. Renders report.html with headless Microsoft Edge/Chromium (A4, print CSS).
2. Reads the draft PDF with PyMuPDF, locates every TOC target page by text,
   fills the page numbers in the TOC, re-renders the final PDF.
3. Stamps a footer (report label + 第 X / N 页) on every page except the cover,
   and writes PDF bookmarks for all sections.
4. Saves the final PDF, refreshes report.html with real TOC page numbers,
   renders every page to preview/page-XX.png for visual inspection, and runs
   the acceptance checks (size > 500 KB, 15-25 pages, key strings present).

Nothing outside reports/defense/report/ is written. No source/test/config is
touched, no model API / GPU / blind_v1 run is invoked.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pymupdf as fitz

HERE = Path(__file__).resolve().parent
REPORT_HTML = HERE / "report.html"
FINAL_PDF = HERE / "lab-safety-agent-defense-report-1218noon.pdf"
PREVIEW_DIR = HERE / "preview"

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

# TOC target -> (bookmark title, searchable heading text, level)
TOC_TARGETS = {
    "summary": ("执行摘要：先给结论，再给证据", "执行摘要：先给结论，再给证据"),
    "s1": ("01 项目目标与验收线", "项目目标与验收线"),
    "s2": ("02 系统架构：从像素到可审计结论", "系统架构：从像素到可审计结论"),
    "s3": ("03 关键实测指标：达到了什么、没达到什么", "关键实测指标：达到了什么、没达到什么"),
    "s4": ("04 研发问题与解决：八个真实案例", "研发问题与解决：八个真实案例"),
    "s5": ("05 Teamwork / Swarm：如何把效率拉高", "Teamwork / Swarm：如何把效率拉高"),
    "s6": ("06 局限、未达标边界与下一步", "局限、未达标边界与下一步"),
    "s7": ("07 团队分工与交付清单", "团队分工与交付清单"),
    "sa": ("附录 A：数字出处与口径对照", "附录 A：数字出处与口径对照"),
    "sb": ("附录 B：关键提交、验证记录与证据索引", "附录 B：关键提交、验证记录与证据索引"),
    "sc": ("附录 C：未采信、无法核实与省略项", "附录 C：未采信、无法核实与省略项"),
}

BODY_LABEL = "实验室安全风险识别与自进化 Agent · 结题报告 · 1218noon / f942752"
REQUIRED_TEXT = [
    "执行摘要", "项目目标与验收线", "系统架构", "关键实测指标", "研发问题与解决",
    "Teamwork / Swarm", "团队分工", "附录 A", "附录 B", "附录 C",
]
REQUIRED_NUMBERS = [
    "0.9859", "9.711", "42.11%", "1044", "14.59%", "13.33%", "0.7333",
    "57.89%", "0.949", "0.963", "29.67", "3.3%", "19.71%", "67.38%",
    "0.7790", "0.6856", "1044 passed",
]


def find_edge() -> str:
    for p in EDGE_CANDIDATES:
        if Path(p).exists():
            return p
    found = shutil.which("msedge") or shutil.which("chrome") or shutil.which("chromium")
    if found:
        return found
    raise SystemExit("No Edge/Chrome executable found. Install Edge or pass --edge <path>.")


def render_pdf(html_path: Path, pdf_path: Path, edge: str, timeout: int = 180) -> None:
    """Render local HTML to PDF via headless Chromium print-to-pdf."""
    with tempfile.TemporaryDirectory(prefix="defense-edge-") as profile:
        cmd = [
            edge,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--allow-file-access-from-files",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=6000",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile}",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
        if proc.returncode != 0 or not pdf_path.exists() or pdf_path.stat().st_size < 10_000:
            err = (proc.stderr or b"").decode("utf-8", "replace")[-1200:]
            raise SystemExit(f"Edge PDF render failed (rc={proc.returncode}, exists={pdf_path.exists()}):\n{err}")


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def locate_targets(pdf_path: Path) -> dict[str, int]:
    """Return {data-ref: 1-based page number} by matching heading text."""
    doc = fitz.open(pdf_path)
    pages_text = [norm(page.get_text("text")) for page in doc]
    # TOC page: the page that contains the toc subtitle.
    toc_idx = next((i for i, t in enumerate(pages_text) if "页码由生成脚本" in t), 1)
    result: dict[str, int] = {}
    for ref, (_, needle) in TOC_TARGETS.items():
        n = norm(needle)
        if ref == "summary":
            idx = next((i for i, t in enumerate(pages_text) if n in t), None)
        else:
            idx = next((i for i, t in enumerate(pages_text) if i > toc_idx and n in t), None)
        if idx is None:
            raise SystemExit(f"TOC target not found in rendered PDF: {ref} / {needle}")
        result[ref] = idx + 1  # 1-based
    doc.close()
    return result


def fill_toc(html: str, pages: dict[str, int]) -> str:
    out = html
    for ref, pg in pages.items():
        pattern = re.compile(r'(<td class="toc-p" data-ref="' + re.escape(ref) + r'">)[^<]*(</td>)')
        out, n = pattern.subn(lambda m: f"{m.group(1)}{pg}{m.group(2)}", out)
        if n != 1:
            raise SystemExit(f"TOC placeholder for {ref} replaced {n} times (expected 1)")
    return out


def stamp_pdf(src: Path, dst: Path, pages: dict[str, int]) -> dict:
    """Add footer + bookmarks. Footer for every page except the cover."""
    doc = fitz.open(src)
    n = doc.page_count
    fontfile = Path(r"C:\Windows\Fonts\msyh.ttc")
    use_font = fontfile.exists()
    fname = "msyhfooter" if use_font else "china-s"
    footer_color = (0.36, 0.45, 0.42)
    line_color = (0.72, 0.84, 0.80)
    for i in range(1, n):  # skip cover (index 0)
        page = doc[i]
        w, h = page.rect.width, page.rect.height
        y_line = h - 37.0
        y_text = h - 26.5
        page.draw_line(fitz.Point(42.5, y_line), fitz.Point(w - 42.5, y_line), color=line_color, width=0.55)
        kw = dict(fontname=fname, fontsize=7.2, color=footer_color)
        if use_font:
            kw["fontfile"] = str(fontfile)
        page.insert_text(fitz.Point(42.5, y_text), BODY_LABEL, **kw)
        pn = f"第 {i + 1} / {n} 页"
        tw = fitz.get_text_length(pn, fontname="helv", fontsize=7.2)
        # insert right-aligned page number with the same CJK font
        page.insert_text(fitz.Point(w - 42.5 - tw - 2, y_text), pn, **kw)
    toc = []
    for ref, (title, _) in TOC_TARGETS.items():
        if ref in pages:
            toc.append([1, title, pages[ref]])
    doc.set_toc(toc)
    doc.set_metadata({
        "title": "实验室安全风险识别与自进化 Agent · 结题报告（1218noon / f942752）",
        "author": "LabScope team / lead + sub-agents",
        "subject": "结题报告：诚实呈现成果、未达标边界与 Teamwork/Swarm 效率机制",
        "keywords": "LabScope, blind_v1 FAIL, NO-GO, ChemEq25, streaming, teamwork, swarm",
        "creator": "reports/defense/report/build_report.py (Edge headless + PyMuPDF)",
        "producer": "Microsoft Edge print-to-pdf + PyMuPDF footer/bookmarks",
    })
    doc.save(dst, garbage=3, deflate=True)
    doc.close()
    return {"pages": n, "bookmarks": len(toc)}


def render_previews(pdf_path: Path, out_dir: Path, dpi: int = 108) -> list[int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("page-*.png"):
        old.unlink()
    doc = fitz.open(pdf_path)
    image_pages = []
    for i, page in enumerate(doc):
        pm = page.get_pixmap(dpi=dpi, alpha=False)
        pm.save(str(out_dir / f"page-{i + 1:02d}.png"))
        if page.get_images(full=True):
            image_pages.append(i + 1)
    n = doc.page_count
    doc.close()
    return image_pages, n


def validate(pdf_path: Path) -> int:
    doc = fitz.open(pdf_path)
    size = pdf_path.stat().st_size
    n = doc.page_count
    text = "\n".join(page.get_text("text") for page in doc)
    compact = re.sub(r"\s+", "", text)
    print("=" * 68)
    print(f"PDF  : {pdf_path}")
    print(f"SIZE : {size:,} bytes ({size / 1024:.1f} KiB)  [require > 500 KB: {'PASS' if size > 500 * 1024 else 'FAIL'}]")
    print(f"PAGES: {n}  [require 15-25: {'PASS' if 15 <= n <= 25 else 'FAIL'}]")
    print(f"TEXT : {len(text):,} chars extracted; {len(compact):,} non-space chars")
    missing = []
    print("-- required section keywords --")
    for kw in REQUIRED_TEXT:
        ok = norm(kw) in compact
        print(f"  [{'OK' if ok else 'MISS'}] {kw}")
        if not ok:
            missing.append(kw)
    print("-- required numbers --")
    for kw in REQUIRED_NUMBERS:
        ok = norm(kw) in compact
        print(f"  [{'OK' if ok else 'MISS'}] {kw}")
        if not ok:
            missing.append(kw)
    print(f"BOOKMARKS: {len(doc.get_toc())}")
    for lvl, title, pg in doc.get_toc():
        print(f"  p.{pg:>2}  {title}")
    print("-- fonts (page 1 / sample) --")
    for f in doc[0].get_fonts(full=True)[:5]:
        print("  ", f)
    # garbled-text heuristic: replacement char or U+FFFD
    bad = text.count("\ufffd")
    print(f"REPLACEMENT CHARS: {bad}")
    doc.close()
    if size <= 500 * 1024 or not (15 <= n <= 25) or missing or bad:
        print("VALIDATION: FAIL ->", "size/pages/missing/bad:", missing)
        return 1
    print("VALIDATION: PASS")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--edge", default=None, help="path to msedge.exe/chrome.exe")
    ap.add_argument("--dpi", type=int, default=108, help="preview PNG dpi")
    ap.add_argument("--no-previews", action="store_true")
    args = ap.parse_args()
    edge = args.edge or find_edge()
    if not REPORT_HTML.exists():
        raise SystemExit(f"missing {REPORT_HTML}")
    t0 = time.time()
    html = REPORT_HTML.read_text(encoding="utf-8")
    tmp_dir = HERE / "_build_tmp"
    tmp_dir.mkdir(exist_ok=True)
    # NOTE: the intermediate HTML files MUST live next to assets/ so that the
    # relative <img src="assets/..."> URLs resolve under file://.
    draft_html = HERE / "_draft.html"
    draft_pdf = tmp_dir / "draft.pdf"
    final_html = HERE / "_final.html"
    final_raw = tmp_dir / "final_raw.pdf"

    # pass 1: draft with placeholders
    draft_html.write_text(html, encoding="utf-8")
    render_pdf(draft_html, draft_pdf, edge)
    pages = locate_targets(draft_pdf)
    print("TOC pages (1-based):", pages)

    # pass 2: final HTML with TOC numbers
    filled = fill_toc(html, pages)
    final_html.write_text(filled, encoding="utf-8")
    render_pdf(final_html, final_raw, edge)

    # confirm page map stable after filling TOC
    pages2 = locate_targets(final_raw)
    if pages2 != pages:
        print("Page map changed after TOC fill; re-filling and re-rendering:", pages2)
        pages = pages2
        filled = fill_toc(html, pages)
        final_html.write_text(filled, encoding="utf-8")
        render_pdf(final_html, final_raw, edge)

    # footer + bookmarks
    info = stamp_pdf(final_raw, FINAL_PDF, pages)
    REPORT_HTML.write_text(filled, encoding="utf-8")

    # previews
    img_pages, n = ([], info["pages"])
    if not args.no_previews:
        img_pages, n = render_previews(FINAL_PDF, PREVIEW_DIR, dpi=args.dpi)
        print(f"Preview PNGs written to {PREVIEW_DIR} (all {n} pages rendered)")
        print("Pages containing raster images:", img_pages)

    rc = validate(FINAL_PDF)
    for leftover in (draft_html, final_html):
        try:
            leftover.unlink()
        except FileNotFoundError:
            pass
    print(f"DONE in {time.time() - t0:.1f}s")
    return rc


if __name__ == "__main__":
    sys.exit(main())
