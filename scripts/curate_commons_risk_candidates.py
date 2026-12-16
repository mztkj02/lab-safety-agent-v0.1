import json
import re
import sys
from pathlib import Path

import torch
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
REPORTS = ROOT / "reports/commons_lab_risk_candidates"
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate_clip_rerank import build_text_features, classify_crops, load_local_clip

BAD = re.compile(r"poster|magazine|cover|drawing|diagram|logo|stamp|cartoon|illustration|painting|watercolour|watercolor|sketch|map|document|pdf|svg|scan|manuscript|newspaper|comic|label$|schematic|engraving|emblem|exterior|building|monument|plaque|sign|tunnel|tesla|vintage|antique|\bold\b|19\d\d|archive|historical|museum|\bart\b|internals|dpla|wellcome|book page|bundesarchiv|edison|george washington|salvatore", re.I)
MANUAL_EXCLUDE = {"risk_066.jpg", "risk_069.jpg", "risk_073.jpg", "risk_082.jpg", "risk_084.jpg", "risk_085.jpg", "risk_087.jpg", "risk_092.jpg", "risk_093.jpg", "risk_097.jpg", "risk_103.jpg"}
meta = json.loads((REPORTS / "filtered_metadata.json").read_text(encoding="utf-8"))["items"]
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model, preprocess = load_local_clip(Path(r"D:\XHHinfo\relate-sandbox\weights\clip\ViT-B-32.pt"), device)
text = build_text_features(model, ["modern color laboratory photo", "old historical black and white laboratory photo", "vintage laboratory equipment"], device)
images = [Image.open(ROOT / item["file"]).convert("RGB") for item in meta]
probs = classify_crops(model, preprocess, images, text, device, batch_size=16)
kept = []
for item, prob in zip(meta, probs):
    old = float(prob[1]) + float(prob[2])
    if BAD.search(item["title"]) or old > 0.5 or Path(item["file"]).name in MANUAL_EXCLUDE:
        continue
    kept.append({**item, "clip_old": old})
(REPORTS / "curated_metadata.json").write_text(json.dumps({"count": len(kept), "items": kept}, ensure_ascii=False, indent=2), encoding="utf-8")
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
        draw.text((x + 5, y + th + 4), f"R{start+pos+1:03d} {item['query'][:22]}", font=font, fill="white")
        draw.text((x + 5, y + th + 26), item["title"][5:38], font=font, fill="#cbd5e1")
    sheet.save(REPORTS / f"curated_contact_{batch:02d}.jpg", quality=88)
print(json.dumps({"kept": len(kept)}, ensure_ascii=False))
