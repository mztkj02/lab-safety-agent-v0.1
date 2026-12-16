import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
REPORTS = ROOT / "reports" / "commons_lab_candidates"
items = json.loads((REPORTS / "curated_metadata.json").read_text(encoding="utf-8"))["items"]
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 16)
tw, th, lh = 320, 240, 54
for batch, start in enumerate(range(24, len(items), 24), 2):
    subset = items[start:start + 24]
    rows = []
    for offset, item in enumerate(subset, 1):
        rows.append({
            "index": f"C{start + offset:03d}",
            "file": item["file"],
            "source_category": item["query"],
            "human_label": "",
            "risk_type": "",
            "notes": "",
            "annotator": "",
            "adjudication": "",
            "source_page": item["page"],
            "license": item["license"],
        })
    csv_path = REPORTS / f"human_labels_batch{batch:02d}.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for part, part_start in enumerate(range(0, len(rows), 12), 1):
        part_rows = rows[part_start:part_start + 12]
        sheet = Image.new("RGB", (tw * 4, (th + lh) * 3), "white")
        draw = ImageDraw.Draw(sheet)
        for pos, row in enumerate(part_rows):
            image = Image.open(ROOT / row["file"]).convert("RGB")
            image.thumbnail((tw, th))
            x = (pos % 4) * tw
            y = (pos // 4) * (th + lh)
            sheet.paste(image, (x + (tw - image.width) // 2, y + (th - image.height) // 2))
            draw.rectangle((x, y + th, x + tw, y + th + lh), fill="#111827")
            draw.text((x + 8, y + th + 6), f"{row['index']} {row['source_category'][:22]}", font=font, fill="white")
            draw.text((x + 8, y + th + 30), row["file"].split("\\")[-1][:34], font=font, fill="#cbd5e1")
        sheet.save(REPORTS / f"review_batch{batch:02d}_{part:02d}.jpg", quality=92)
    print(batch, rows[0]["index"], rows[-1]["index"])
