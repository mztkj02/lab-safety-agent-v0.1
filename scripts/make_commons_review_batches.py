import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
REPORTS = ROOT / "reports" / "commons_lab_candidates"
items = json.loads((REPORTS / "curated_metadata.json").read_text(encoding="utf-8"))["items"]
selected = items[:24]
rows = []
for pos, item in enumerate(selected, 1):
    rows.append({
        "index": f"C{pos:03d}",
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
with (REPORTS / "human_labels_batch01.csv").open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 16)
tw, th, lh = 320, 240, 54
for batch, start in enumerate(range(0, len(rows), 12), 1):
    subset = rows[start:start + 12]
    sheet = Image.new("RGB", (tw * 4, (th + lh) * 3), "white")
    draw = ImageDraw.Draw(sheet)
    for pos, row in enumerate(subset):
        image = Image.open(ROOT / row["file"]).convert("RGB")
        image.thumbnail((tw, th))
        x = (pos % 4) * tw
        y = (pos // 4) * (th + lh)
        sheet.paste(image, (x + (tw - image.width) // 2, y + (th - image.height) // 2))
        draw.rectangle((x, y + th, x + tw, y + th + lh), fill="#111827")
        draw.text((x + 8, y + th + 6), f"{row['index']} {row['source_category'][:22]}", font=font, fill="white")
        draw.text((x + 8, y + th + 30), row["file"].split("\\")[-1][:34], font=font, fill="#cbd5e1")
    out = REPORTS / f"review_batch01_{batch:02d}.jpg"
    sheet.save(out, quality=92)
    print(out)
