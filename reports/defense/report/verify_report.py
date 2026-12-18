#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent acceptance checks for the defense report PDF + HTML sync.

Run:  .venv\\Scripts\\python.exe reports\\defense\\report\\verify_report.py
Read-only; writes only verification_report.txt next to this file.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pymupdf as fitz

HERE = Path(__file__).resolve().parent
PDF = HERE / "lab-safety-agent-defense-report-1218noon.pdf"
HTML = HERE / "report.html"
OUT = HERE / "verification_report.txt"

KEYWORDS = [
    "执行摘要", "项目目标与验收线", "系统架构", "关键实测指标", "研发问题与解决",
    "Teamwork / Swarm", "局限、未达标边界与下一步", "团队分工与交付清单",
    "附录 A", "附录 B", "附录 C",
]
NUMBERS = [
    "0.9859", "9.711", "42.11%", "1044", "14.59%", "13.33%", "0.7333",
    "57.89%", "0.949", "0.963", "29.67", "3.3%", "19.71%", "67.38%",
    "0.7790", "0.6856", "1044 passed", "105/105", "52,296", "13.33%",
]
FORBIDDEN = ["交办", "接活", "可接活", "派工", "派活", "197?", "“197”", "待核"]
TOC_REFS = ["summary", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "sa", "sb", "sc"]


def main() -> int:
    lines: list[str] = []
    ok = True

    def emit(s: str = "") -> None:
        print(s)
        lines.append(s)

    def check(cond: bool, label: str, detail: str = "") -> bool:
        nonlocal ok
        if not cond:
            ok = False
        emit(f"[{'PASS' if cond else 'FAIL'}] {label}{(' — ' + detail) if detail else ''}")
        return cond

    size = PDF.stat().st_size
    doc = fitz.open(PDF)
    pages = doc.page_count
    text = "\n".join(page.get_text("text") for page in doc)
    compact = re.sub(r"\s+", "", text)
    emit(f"PDF : {PDF}")
    emit(f"SIZE: {size:,} bytes ({size/1024:.1f} KiB)")
    check(size > 500 * 1024, "size > 500 KB", f"{size/1024:.1f} KiB")
    check(15 <= pages <= 25, "pages in 15-25", str(pages))
    emit(f"TEXT: {len(text):,} chars ({len(compact):,} non-space)")

    emit("\n-- sections --")
    for kw in KEYWORDS:
        check(re.sub(r"\s+", "", kw) in compact, kw)
    emit("\n-- numbers --")
    for kw in NUMBERS:
        check(re.sub(r"\s+", "", kw) in compact, kw)
    emit("\n-- forbidden internal wording / placeholders (expect 0) --")
    for kw in FORBIDDEN:
        n = text.count(kw)
        check(n == 0, f"absent: {kw}", f"count={n}")
    emit("\n-- typography / images --")
    check(text.count("\ufffd") == 0, "no U+FFFD replacement characters")
    img_pages = [i + 1 for i, p in enumerate(doc) if p.get_images(full=True)]
    total_imgs = sum(len(p.get_images(full=True)) for p in doc)
    check(total_imgs >= 3, "embedded real screenshots >= 3", f"pages={img_pages}, images={total_imgs}")
    for needed in [
        "desktop_1440x1000_firstscreen.png", "mobile_390x844_fullpage.png", "desktop_1440x1000_advanced_open.png",
    ]:
        check((HERE / "assets" / needed).exists(), f"asset exists: {needed}")

    emit("\n-- bookmarks / TOC sync with HTML --")
    toc = doc.get_toc()
    bookmarks = {t for _, t, _ in toc}
    html = HTML.read_text(encoding="utf-8")
    refs = dict(re.findall(r'<td class="toc-p" data-ref="([a-z0-9]+)">([^<]*)</td>', html))
    check(len(toc) == 11, "bookmark count == 11", str(len(toc)))
    for ref in TOC_REFS:
        if ref not in refs:
            check(False, f"TOC ref present: {ref}")
            continue
        val = refs[ref].strip()
        # find bookmark whose page equals val: verify val is numeric and matches an actual section start
        check(val.isdigit(), f"HTML TOC '{ref}' numeric", val)
    # verify each HTML TOC number equals the corresponding PDF bookmark page, in order
    html_nums = [int(refs[r]) for r in TOC_REFS if refs.get(r, "").isdigit()]
    pdf_nums = [pg for _, _, pg in toc]
    check(len(html_nums) == len(pdf_nums) and sorted(html_nums) == sorted(pdf_nums),
          "HTML TOC page numbers == PDF bookmark pages",
          f"html={html_nums} pdf={pdf_nums}")
    # check section headings actually occur on stated pages
    pages_text = [re.sub(r"\s+", "", p.get_text("text")) for p in doc]
    checks = [
        ("summary", "执行摘要：先给结论，再给证据"), ("s1", "项目目标与验收线"),
        ("s2", "系统架构：从像素到可审计结论"), ("s3", "关键实测指标：达到了什么、没达到什么"),
        ("s4", "研发问题与解决：八个真实案例"), ("s5", "Teamwork/Swarm：如何把效率拉高"),
        ("s6", "局限、未达标边界与下一步"), ("s7", "团队分工与交付清单"),
        ("sa", "附录A：数字出处与口径对照"), ("sb", "附录B：关键提交、验证记录与证据索引"),
        ("sc", "附录C：未采信、无法核实与省略项"),
    ]
    for ref, heading in checks:
        stated = int(refs.get(ref, "0") or 0)
        hit = 1 <= stated <= pages and heading in pages_text[stated - 1]
        check(hit, f"heading on TOC page: {ref} -> p.{stated}", heading[:24])

    emit("\n-- preview / outputs --")
    previews = sorted((HERE / "preview").glob("page-*.png"))
    check(len(previews) == pages, "preview PNG count == pages", f"{len(previews)} vs {pages}")
    emit("deliverables:")
    for f in sorted(HERE.iterdir()):
        if f.is_file() and f.suffix in {".pdf", ".html", ".py", ".txt"}:
            emit(f"  {f.name}  {f.stat().st_size:,} bytes")
    emit("\nFINAL: " + ("PASS" if ok else "FAIL"))
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    doc.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
