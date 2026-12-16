import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
REPORTS = ROOT / "reports" / "commons_lab_incident_candidates"
items = json.loads((REPORTS / "filtered_metadata.json").read_text(encoding="utf-8"))["items"]
keep = {"incident_002.jpg", "incident_023.jpg", "incident_048.jpg", "incident_055.jpg", "incident_065.jpg", "incident_085.jpg", "incident_090.jpg"}
selected = [item for item in items if Path(item["file"]).name in keep]
(REPORTS / "curated_metadata.json").write_text(json.dumps({"count": len(selected), "items": selected}, ensure_ascii=False, indent=2), encoding="utf-8")
rows = []
for idx, item in enumerate(selected, 1):
    rows.append({"index": f"I{idx:03d}", "file": item["file"], "source_category": item["query"], "human_label": "", "risk_type": "", "notes": "", "annotator": "", "adjudication": "", "source_page": item["page"], "license": item["license"]})
with (REPORTS / "human_labels.csv").open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 16)
sheet = Image.new("RGB", (320 * 4, 294 * 2), "white")
draw = ImageDraw.Draw(sheet)
for pos, row in enumerate(rows):
    image = Image.open(ROOT / row["file"]).convert("RGB")
    image.thumbnail((320, 240))
    x = (pos % 4) * 320
    y = (pos // 4) * 294
    sheet.paste(image, (x + (320 - image.width) // 2, y + (240 - image.height) // 2))
    draw.rectangle((x, y + 240, x + 320, y + 294), fill="#111827")
    draw.text((x + 8, y + 246), f"{row['index']} {row['source_category'][:22]}", font=font, fill="white")
sheet.save(REPORTS / "curated_incidents.jpg", quality=92)
print(len(rows))
