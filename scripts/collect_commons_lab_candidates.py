from __future__ import annotations

import json
import re
import time
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
OUT = ROOT / "data" / "commons_lab_candidates"
META = ROOT / "reports" / "commons_lab_candidates" / "metadata.json"
QUERIES = [
    "chemistry laboratory",
    "laboratory equipment",
    "laboratory glassware",
    "laboratory technician",
    "chemist laboratory",
    "analytical chemistry laboratory",
    "clinical laboratory",
    "research laboratory",
    "biosafety cabinet",
    "autoclave laboratory",
    "incubator laboratory",
    "microscope laboratory",
    "pipette laboratory",
    "chemical storage laboratory",
    "gas cylinder laboratory",
    "laboratory safety shower",
    "laboratory eyewash",
    "fire extinguisher laboratory",
    "lab coat scientist",
    "safety goggles scientist",
    "fume hood",
    "centrifuge laboratory",
    "water bath laboratory",
    "hot plate laboratory",
    "magnetic stirrer laboratory",
    "pH meter laboratory",
    "spectrophotometer laboratory",
    "chromatography laboratory",
    "mass spectrometer laboratory",
    "NMR laboratory",
]
BAD = re.compile(r"poster|magazine|book cover|cover art|drawing|diagram|logo|stamp|cartoon|illustration|painting|sketch|map|document|pdf|svg|scan|manuscript|newspaper|comic|label$", re.I)
API = "https://commons.wikimedia.org/w/api.php"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    items = []
    seen = set()
    for query in QUERIES:
        params = {
            "action": "query", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
            "gsrnamespace": 6, "gsrlimit": 30, "prop": "imageinfo", "iiprop": "url|extmetadata",
            "iiurlwidth": 400, "format": "json",
        }
        for attempt in range(5):
            response = requests.get(API, params=params, headers={"User-Agent": "LabSafetyDataset/1.0"}, timeout=60)
            if response.status_code == 200 and response.text.strip().startswith("{"):
                data = response.json()
                break
            time.sleep(2 ** attempt)
        else:
            print("skip query", query, response.status_code, response.text[:120])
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
            path = OUT / f"commons_{idx:03d}.jpg"
            path.write_bytes(response.content)
            downloaded.append({**item, "file": str(path.relative_to(ROOT))})
        except Exception:
            continue
    META.parent.mkdir(parents=True, exist_ok=True)
    META.write_text(json.dumps({"count": len(downloaded), "items": downloaded}, ensure_ascii=False, indent=2), encoding="utf-8")
    font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
    tw, th, lh = 300, 220, 48
    for batch, start in enumerate(range(0, len(downloaded), 20), 1):
        subset = downloaded[start:start + 20]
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
        sheet.save(META.parent / f"contact_{batch:02d}.jpg", quality=88)
    print(json.dumps({"downloaded": len(downloaded), "meta": str(META)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
