from __future__ import annotations

import json
import re
import time
from pathlib import Path

import requests
import torch
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
OUT = ROOT / "data" / "commons_lab_risk_candidates"
REPORTS = ROOT / "reports" / "commons_lab_risk_candidates"
QUERIES = [
    "laboratory spill", "chemical spill laboratory", "broken glass laboratory", "laboratory accident",
    "bunsen burner laboratory", "hot plate laboratory", "flammable cabinet laboratory", "gas cylinder laboratory",
    "chemical storage laboratory", "reagent bottle laboratory", "reagent label", "hazardous waste laboratory",
    "sharps container laboratory", "eyewash station laboratory", "safety shower laboratory", "fire extinguisher laboratory",
    "safety goggles laboratory", "lab coat scientist", "gloves laboratory", "fume hood laboratory",
    "biosafety cabinet", "autoclave laboratory", "centrifuge laboratory", "pipette laboratory",
]
BAD = re.compile(r"poster|magazine|book cover|cover art|drawing|diagram|logo|stamp|cartoon|illustration|painting|watercolour|watercolor|sketch|map|document|pdf|svg|scan|manuscript|newspaper|comic|label$|schematic|engraving|emblem|exterior|building|monument|plaque|sign|tunnel|tesla|vintage|antique|\bold\b|19\d\d|archive|historical|museum|\bart\b|internals|dpla|wellcome|book page", re.I)
API = "https://commons.wikimedia.org/w/api.php"


def collect():
    OUT.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    items, seen = [], set()
    for query in QUERIES:
        params = {"action": "query", "generator": "search", "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 30, "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 400, "format": "json"}
        for attempt in range(5):
            response = requests.get(API, params=params, headers={"User-Agent": "LabSafetyDataset/1.0"}, timeout=60)
            if response.status_code == 200 and response.text.strip().startswith("{"):
                data = response.json()
                break
            time.sleep(2 ** attempt)
        else:
            print("skip", query, response.status_code)
            continue
        for page in data.get("query", {}).get("pages", {}).values():
            title = page.get("title", "")
            if title in seen or BAD.search(title):
                continue
            info = page.get("imageinfo", [{}])[0]
            thumb = info.get("thumburl") or info.get("url")
            if not thumb:
                continue
            seen.add(title)
            items.append({"query": query, "title": title, "thumb": thumb, "page": info.get("descriptionurl", ""), "license": info.get("extmetadata", {}).get("LicenseShortName", {}).get("value", ""), "artist": info.get("extmetadata", {}).get("Artist", {}).get("value", "")})
    downloaded = []
    for idx, item in enumerate(items, 1):
        try:
            response = requests.get(item["thumb"], headers={"User-Agent": "LabSafetyDataset/1.0"}, timeout=60)
            response.raise_for_status()
            path = OUT / f"risk_{idx:03d}.jpg"
            path.write_bytes(response.content)
            downloaded.append({**item, "file": str(path.relative_to(ROOT))})
        except Exception:
            continue
    (REPORTS / "metadata.json").write_text(json.dumps({"count": len(downloaded), "items": downloaded}, ensure_ascii=False, indent=2), encoding="utf-8")
    return downloaded


def clip_filter(items):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from evaluate_clip_rerank import build_text_features, classify_crops, load_local_clip
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, preprocess = load_local_clip(Path(r"D:\XHHinfo\relate-sandbox\weights\clip\ViT-B-32.pt"), device)
    names = ["real laboratory scene", "laboratory equipment", "scientist portrait", "poster or magazine cover", "diagram or illustration", "outdoor scene"]
    text = build_text_features(model, names, device)
    images = [Image.open(ROOT / item["file"]).convert("RGB") for item in items]
    probs = classify_crops(model, preprocess, images, text, device, batch_size=16)
    kept = []
    for item, prob in zip(items, probs):
        lab = float(prob[0]) + float(prob[1])
        bad = float(prob[3]) + float(prob[4]) + float(prob[5])
        if lab >= 0.55 and bad <= 0.35:
            kept.append({**item, "clip_lab": lab, "clip_bad": bad})
    (REPORTS / "filtered_metadata.json").write_text(json.dumps({"count": len(kept), "items": kept}, ensure_ascii=False, indent=2), encoding="utf-8")
    return kept


def sheets(items):
    font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
    tw, th, lh = 300, 220, 48
    for batch, start in enumerate(range(0, len(items), 20), 1):
        subset = items[start:start + 20]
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
        sheet.save(REPORTS / f"contact_{batch:02d}.jpg", quality=88)


def main():
    items = collect()
    kept = clip_filter(items)
    sheets(kept)
    print(json.dumps({"downloaded": len(items), "kept": len(kept)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
