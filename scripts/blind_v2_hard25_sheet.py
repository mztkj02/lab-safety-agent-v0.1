"""Build contact sheets for the 25 hard-disagreement blind_v2 samples for human review."""
import csv
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
OUT = ROOT / "reports/real_ehs_blind_v2_adjudication"
FIRST = ROOT / "reports/real_ehs_blind_v2_candidates/first_pass_labels.csv"
K31 = OUT / "kimi_k31pro_hard25.jsonl"

first = {r["sample_id"]: r for r in csv.DictReader(FIRST.open(encoding="utf-8-sig"))}
hard = list(csv.DictReader((OUT / "kimi_hard_disagreements.csv").open(encoding="utf-8-sig")))
k31 = {}
import json
for line in K31.read_text(encoding="utf-8").splitlines():
    d = json.loads(line)
    k31[d["sample_id"]] = d

font = None
for fp in [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\arial.ttf"]:
    if Path(fp).exists():
        try:
            font = ImageFont.truetype(fp, 18)
            small = ImageFont.truetype(fp, 13)
            break
        except Exception:
            pass
if font is None:
    font = ImageFont.load_default(); small = font

def label(row):
    sid = row["sample_id"]
    k = k31.get(sid, {}).get("k31pro") or {}
    return f"{sid} | 1st:{row['first']} 2nd:{row['second']} | for-coding:{row['kimi']} | k3.1:{k.get('visual_status','?')}"

CELL_W, CELL_H, COLS, ROWS = 360, 320, 5, 5
sheet = Image.new("RGB", (CELL_W*COLS, CELL_H*ROWS), "white")
draw = ImageDraw.Draw(sheet)
for idx, row in enumerate(hard):
    sid = row["sample_id"]
    p = ROOT / first[sid]["file_path"]
    x, y = (idx % COLS)*CELL_W, (idx // COLS)*CELL_H
    try:
        im = Image.open(p).convert("RGB")
        im.thumbnail((CELL_W-12, CELL_H-48))
        sheet.paste(im, (x+6, y+30))
    except Exception:
        pass
    draw.rectangle([x, y, x+CELL_W-1, y+CELL_H-1], outline="#cccccc")
    draw.text((x+6, y+6), label(row), fill="black", font=small)

out_path = OUT / "hard25_contact_sheet.png"
sheet.save(out_path)
print(out_path, sheet.size, len(hard))
