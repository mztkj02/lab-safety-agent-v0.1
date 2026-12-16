import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
meta = json.loads((ROOT / "reports/commons_lab_candidates/filtered_metadata.json").read_text(encoding="utf-8"))["items"]
BAD = re.compile(r"painting|watercolour|watercolor|engraving|illustration|drawing|sketch|schematic|diagram|emblem|logo|exterior|building|monument|plaque|sign|tunnel|tesla|vintage|antique|\bold\b|19\d\d|archive|historical|museum|\bart\b|cover|poster|cartoon|comic|internals|dpla|wellcome|book page", re.I)
MANUAL_EXCLUDE = {"commons_004.jpg", "commons_009.jpg", "commons_036.jpg", "commons_010.jpg", "commons_032.jpg", "commons_038.jpg", "commons_039.jpg", "commons_040.jpg", "commons_050.jpg"}

def dhash(path):
    pixels = np.asarray(Image.open(path).convert("L").resize((9, 8), Image.Resampling.LANCZOS), dtype=np.uint8)
    value = 0
    for bit in (pixels[:, 1:] > pixels[:, :-1]).flat:
        value = (value << 1) | int(bit)
    return value

kept = []
hashes = []
for item in meta:
    if BAD.search(item["title"]):
        continue
    if Path(item["file"]).name in MANUAL_EXCLUDE:
        continue
    if item.get("clip_lab", 0) < 0.55 or item.get("clip_bad", 1) > 0.35:
        continue
    value = dhash(ROOT / item["file"])
    if any((value ^ old).bit_count() <= 3 for old in hashes):
        continue
    hashes.append(value)
    kept.append(item)
out = ROOT / "reports/commons_lab_candidates/curated_metadata.json"
out.write_text(json.dumps({"count": len(kept), "items": kept}, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"kept": len(kept), "out": str(out)}, ensure_ascii=False))
