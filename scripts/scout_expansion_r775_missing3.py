"""Targeted external scout r775-A3: lab-specific queries for spill/obstruction, broken labware, lab accidents, food/drink in lab.
Slow pacing 4s; candidates only; not gold. Writes data/real_ehs_expansion_r775/missing3 + reports.
"""
from __future__ import annotations
import csv, hashlib, io, json, re, time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "real_ehs_expansion_r775" / "missing3"
IMGS = OUT / "images"; CACHE = OUT / "search_cache"; REP = ROOT / "reports" / "fusion"
UA = "LabSafetyResearchBot/1.0 (internal course research)"; H = {"User-Agent": UA}
API = "https://commons.wikimedia.org/w/api.php"
# (query, hint_category)
QUERIES = [
    ("chemical spill", "spill_obstruction"), ("chemical spill cleanup", "spill_obstruction"), ("laboratory spill", "spill_obstruction"),
    ("lab spill", "spill_obstruction"), ("acid spill", "spill_obstruction"), ("mercury spill", "spill_obstruction"),
    ("spilled chemical", "spill_obstruction"), ("chemical leak laboratory", "spill_obstruction"), ("leaking bottle laboratory", "spill_obstruction"),
    ("broken beaker", "broken_labware"), ("broken flask laboratory", "broken_labware"), ("broken glassware", "broken_labware"),
    ("broken test tube", "broken_labware"), ("broken laboratory glassware", "broken_labware"), ("shattered beaker", "broken_labware"),
    ("laboratory accident", "lab_accident"), ("chemistry lab accident", "lab_accident"), ("lab accident", "lab_accident"),
    ("eating in lab", "food_drink"), ("food in lab", "food_drink"), ("drinking in lab", "food_drink"), ("lunch in laboratory", "food_drink"),
]
ILLUS = ("diagram", "drawing", "illustration", "cartoon", "logo", "icon", "graph", "chart", "poster", "schematic", "clipart", "svg", "map")
TARGET = 45
PER_QUERY = 20


def slug(s): return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:42]


def strip_html(s): return re.sub(r"<[^>]+>", "", s or "").replace("&amp;", "&").strip()[:200]


def lic_ok(name):
    n = (name or "").strip().lower()
    if not n or any(x in n for x in ("nc", "nd", "noncommercial", "no derivative", "fair use", "all rights reserved")): return False
    return n.startswith("cc0") or n.startswith("cc by") or "public domain" in n or n in ("pd",)


def api(query, cache_path):
    if cache_path.exists():
        try: return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception: pass
    q = {"action": "query", "generator": "search", "gsrsearch": query, "gsrnamespace": 6, "gsrlimit": PER_QUERY, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1024, "format": "json", "formatversion": 2}
    for attempt in range(4):
        try:
            r = requests.get(API, params=q, headers=H, timeout=40)
            if r.status_code == 429: time.sleep(15 + 10 * attempt); continue
            r.raise_for_status(); d = r.json()
            if "error" in d and d["error"].get("code") == "cirrussearch-too-busy-error": time.sleep(15 + 10 * attempt); continue
            cache_path.parent.mkdir(parents=True, exist_ok=True); cache_path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8"); time.sleep(4.0); return d
        except Exception as e:
            print("APIERR", query, type(e).__name__, str(e)[:60], flush=True); time.sleep(8 + 6 * attempt)
    return {}


def main():
    OUT.mkdir(parents=True, exist_ok=True); IMGS.mkdir(exist_ok=True); CACHE.mkdir(exist_ok=True)
    old = set()
    for pool in (ROOT / "data" / "real_ehs_expansion_r775" / "missing" / "images", ROOT / "data" / "real_ehs_expansion_r775" / "missing2" / "images"):
        if pool.exists():
            for p in pool.glob("*"): old.add(hashlib.sha256(p.read_bytes()).hexdigest())
    for p in (ROOT / "data").rglob("*"):
        if "real_ehs_expansion_r775" in p.parts: continue
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
            try: old.add(hashlib.sha256(p.read_bytes()).hexdigest())
            except Exception: pass
    print("existing hashes", len(old), flush=True)
    rows = []; seen = set(); skipped = []; serial = 0
    for qi, (query, cat) in enumerate(QUERIES, 1):
        d = api(query, CACHE / f"q{qi:02d}_{slug(query)}.json"); pages = (d.get("query") or {}).get("pages") or []
        got = 0
        for pg in pages:
            if got >= PER_QUERY or len(rows) >= TARGET: break
            title = pg.get("title", ""); pid = str(pg.get("pageid", ""))
            if pid in seen: continue
            ii = (pg.get("imageinfo") or [{}])[0]; mime = (ii.get("mime") or "").lower()
            if not mime.startswith("image/") or "svg" in mime: skipped.append((title, "not_raster")); continue
            if (ii.get("width") or 0) < 500: skipped.append((title, "too_small")); continue
            em = ii.get("extmetadata") or {}; lic = strip_html((em.get("LicenseShortName") or {}).get("value", "")); licurl = strip_html((em.get("LicenseUrl") or {}).get("value", ""))
            if not lic_ok(lic): skipped.append((title, "license")); continue
            url = ii.get("thumburl") or ii.get("url");
            if not url: continue
            try:
                rr = requests.get(url, headers=H, timeout=40); rr.raise_for_status(); raw = rr.content
                im = Image.open(io.BytesIO(raw)).convert("RGB"); w, h = im.size
                if w < 400 or h < 300: skipped.append((title, "dl_small")); continue
                sha = hashlib.sha256(raw).hexdigest()
                if sha in old: skipped.append((title, "dup")); continue
                serial += 1; dst = IMGS / f"extmiss3_{serial:03d}.jpg"; im.save(dst, "JPEG", quality=88); sha2 = hashlib.sha256(dst.read_bytes()).hexdigest(); old.add(sha); old.add(sha2); seen.add(pid); got += 1
                desc = strip_html((em.get("ImageDescription") or {}).get("value", "")); artist = strip_html((em.get("Artist") or {}).get("value", "")) or "unknown"
                tlow = (title + " " + desc).lower(); kind = "illustration_or_diagram" if any(k in tlow for k in ILLUS) else "real_photo"
                rows.append({"id": f"extmiss3_{serial:03d}", "title": title.replace("File:", ""), "category": cat, "query": query, "license": lic, "license_url": licurl, "author": artist, "page_url": ii.get("descriptionurl") or ("https://commons.wikimedia.org/wiki/" + quote(title.replace(" ", "_"))), "original_url": ii.get("url", ""), "downloaded_url": url, "width": w, "height": h, "sha256": sha2, "bytes": dst.stat().st_size, "local_path": str(dst.relative_to(ROOT)).replace("\\", "/"), "risk_hint_from_title": desc[:180], "image_kind": kind})
                time.sleep(0.7)
            except Exception as e:
                skipped.append((title, "dl_err:" + type(e).__name__)); time.sleep(0.5)
        print("q", qi, query[:36], "pages", len(pages), "rows", len(rows), flush=True)
        if len(rows) >= TARGET: break
    cols = list(rows[0].keys()) if rows else ["id"]
    with (OUT / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n"); w.writeheader(); w.writerows(rows)
    man = {"schema": "real-ehs-expansion-r775-missing3-v1", "created_at": datetime.now(timezone.utc).isoformat(), "purpose": "lab-specific queries for spill/obstruction, broken labware, lab accidents, food/drink in lab", "n": len(rows), "counts_by_category": dict(Counter(r["category"] for r in rows)), "counts_by_query": dict(Counter(r["query"] for r in rows)), "counts_by_license": dict(Counter(r["license"] for r in rows)), "counts_by_kind": dict(Counter(r["image_kind"] for r in rows)), "skipped_reason_counts": dict(Counter(str(x[1]).split(":")[0] for x in skipped)), "items": rows, "limits": ["Candidates only; NOT gold; need first screen+consensus.", "Not acceptance; after 429, pacing 4s per query."]}
    (OUT / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    (REP / "real_ehs_expansion_r775_missing3.json").write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 外部采集 r775-A3：实验室专用词（spill/broken labware/accident/food in lab）", "", f"- 下载 **{len(rows)}** 张：{dict(man['counts_by_category'])}；许可{dict(man['counts_by_license'])}；kind{dict(man['counts_by_kind'])}。", f"- 查询：{dict(man['counts_by_query'])}", "- 候选非gold；需首筛+共识；非验收。", "", "| id | cat | title | license |", "|---|---|---|---|"]
    for r in rows[:60]: md.append(f"| {r['id']} | {r['category']} | {r['title'][:80].replace('|','/')} | {r['license']} |")
    (REP / "real_ehs_expansion_r775_missing3.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("DONE3", len(rows), dict(Counter(r["category"] for r in rows)), "skip", len(skipped), flush=True)


if __name__ == "__main__":
    main()
