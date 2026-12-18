#!/usr/bin/env python3
"""Build labeled contact sheets from A3 labeling template (non-blind real EHS dev; no labels prefilled)."""
from __future__ import annotations

import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "reports/fusion/a3_labeling_template.csv"
OUT_DIR = ROOT / "reports/fusion/a3_labeling_contact_sheets"
COLS, ROWS, CELL_W, CELL_H = 5, 3, 360, 360


def main():
    assert "blind" not in TEMPLATE.read_text(encoding="utf-8-sig").lower() or "blind_template" not in TEMPLATE.name
    with TEMPLATE.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 45, len(rows)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 18)
    except Exception:
        font = ImageFont.load_default()
    for sheet_i in range(3):
        chunk = rows[sheet_i * 15:(sheet_i + 1) * 15]
        canvas = Image.new("RGB", (COLS * CELL_W, ROWS * CELL_H), "white")
        draw = ImageDraw.Draw(canvas)
        for j, row in enumerate(chunk):
            idx = sheet_i * 15 + j + 1
            c, r = j % COLS, j // COLS
            x0, y0 = c * CELL_W, r * CELL_H
            p = ROOT / row["image_path"]
            with Image.open(p) as im:
                im = im.convert("RGB")
                im.thumbnail((CELL_W - 12, CELL_H - 62), Image.LANCZOS)
                ox = x0 + (CELL_W - im.width) // 2
                oy = y0 + 34 + (CELL_H - 62 - im.height) // 2
                canvas.paste(im, (ox, oy))
            draw.rectangle([x0, y0, x0 + CELL_W - 1, y0 + CELL_H - 1], outline="#888888", width=1)
            label = f"#{idx:02d} {row['image_id'][:38]}"
            draw.rectangle([x0 + 1, y0 + 1, x0 + CELL_W - 2, y0 + 30], fill="#111111")
            draw.text((x0 + 8, y0 + 5), label, fill="white", font=font)
            draw.text((x0 + 8, y0 + CELL_H - 23), f"{row['width']}x{row['height']}  (template row {idx})", fill="#333333", font=font)
        out = OUT_DIR / f"a3_contact_{sheet_i + 1:02d}.png"
        canvas.save(out, optimize=True)
        print(out.relative_to(ROOT), len(chunk))


if __name__ == "__main__":
    main()
