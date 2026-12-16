import json
import sys
from pathlib import Path

import torch
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate_clip_rerank import build_text_features, classify_crops, load_local_clip

meta_path = ROOT / "reports/commons_lab_candidates/metadata.json"
meta = json.loads(meta_path.read_text(encoding="utf-8"))["items"]
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model, preprocess = load_local_clip(Path(r"D:\XHHinfo\relate-sandbox\weights\clip\ViT-B-32.pt"), device)
names = ["real laboratory scene", "laboratory equipment", "scientist portrait", "poster or magazine cover", "diagram or illustration", "outdoor scene"]
text = build_text_features(model, names, device)
images = [Image.open(ROOT / item["file"]).convert("RGB") for item in meta]
probs = classify_crops(model, preprocess, images, text, device, batch_size=16)
kept = []
for item, prob in zip(meta, probs):
    lab = float(prob[0]) + float(prob[1])
    bad = float(prob[3]) + float(prob[4]) + float(prob[5])
    if lab >= 0.45 and bad <= 0.55:
        kept.append({**item, "clip_lab": lab, "clip_bad": bad})
out = ROOT / "reports/commons_lab_candidates/filtered_metadata.json"
out.write_text(json.dumps({"count": len(kept), "items": kept}, ensure_ascii=False, indent=2), encoding="utf-8")
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
tw, th, lh = 300, 220, 48
for batch, start in enumerate(range(0, len(kept), 20), 1):
    subset = kept[start:start + 20]
    sheet = Image.new("RGB", (tw * 5, (th + lh) * 4), "white")
    draw = ImageDraw.Draw(sheet)
    for pos, item in enumerate(subset):
        image = Image.open(ROOT / item["file"]).convert("RGB")
        image.thumbnail((tw, th))
        x = (pos % 5) * tw
        y = (pos // 5) * (th + lh)
        sheet.paste(image, (x + (tw - image.width) // 2, y + (th - image.height) // 2))
        draw.rectangle((x, y + th, x + tw, y + th + lh), fill="#111827")
        draw.text((x + 5, y + th + 4), f"{start+pos+1}. {item['query'][:24]}", font=font, fill="white")
        draw.text((x + 5, y + th + 26), item["title"][5:38], font=font, fill="#cbd5e1")
    sheet.save(ROOT / f"reports/commons_lab_candidates/filtered_contact_{batch:02d}.jpg", quality=88)
print(json.dumps({"total": len(meta), "kept": len(kept), "out": str(out)}, ensure_ascii=False))
