"""Targeted external scout r775-A: missing 4 zero-coverage risk types from Wikimedia Commons.
Lead fallback after DS scout produced no files. Outputs only to data/real_ehs_expansion_r775/missing/
and reports/fusion/real_ehs_expansion_r775_missing.{json,md}; never overwrites existing pools.
Candidates only (not gold; need screen+consensus).
"""
from __future__ import annotations
import csv, hashlib, io, json, re, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "real_ehs_expansion_r775" / "missing"
IMGS = OUT / "images"; CACHE = OUT / "search_cache"
REP = ROOT / "reports" / "fusion"
UA = "LabSafetyResearchBot/1.0 (internal course research; contact: local)"
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": UA}
ACCEPT = ("cc0", "public domain", "cc by", "cc-by", "cc by-sa", "cc-by-sa", "cc by 2.0", "cc by 3.0", "cc by 4.0", "cc by-sa 2.0", "cc by-sa 3.0", "cc by-sa 4.0")
REJECT = ("nc", "nd", "noncommercial", "no derivative", "fair use", "all rights reserved")

# (category, query) — 4 zero-coverage risk types
QUERIES = [
    ("food_drink", "eating in laboratory"), ("food_drink", "food in laboratory"), ("food_drink", "drinking in laboratory"),
    ("food_drink", "coffee in laboratory"), ("food_drink", "snack laboratory"),
    ("spill_obstruction", "chemical spill laboratory"), ("spill_obstruction", "acid spill laboratory"),
    ("spill_obstruction", "liquid spill laboratory"), ("spill_obstruction", "spill kit laboratory"),
    ("spill_obstruction", "wet floor sign laboratory"), ("spill_obstruction", "blocked exit laboratory"),
    ("packaging_damage", "damaged reagent bottle"), ("packaging_damage", "broken reagent bottle laboratory"),
    ("packaging_damage", "leaking container laboratory"), ("packaging_damage", "damaged packaging laboratory"),
    ("container_bulging", "swollen pouch"), ("container_bulging", "bulging container"), ("container_bulging", "puffed packaging"),
    ("container_bulging", "inflated package"), ("container_bulging", "bulging bottle"),
]
ILLUS = ("diagram", "drawing", "illustration", "cartoon", "logo", "icon", "graph", "chart", "poster", "sign", "schematic", "clipart", "svg", "map")
MAX_PER_QUERY = 8
TARGET = 55


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:46]


def strip_html(s):
    return re.sub(r"<[^>]+>", "", s or "").replace("&amp;", "&").strip()[:200]


def lic_ok(name):
    n = (name or "").strip().lower()
    if not n or n in ("unknown",): return False
    if any(x in n for x in ("nc", "nd", "noncommercial", "no derivative", "fair use", "all rights reserved")): return False
    return n.startswith("cc0") or n.startswith("cc by") or "public domain" in n or n in ("pd", "pd-usgov", "pd-old")


def api(params, cache_path):
    if cache_path.exists():
        try: return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception: pass
    q = {"action": "query", "generator": "search", "gsrnamespace": 6, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1024, "format": "json", "formatversion": 2}
    q.update(params)
    for attempt in range(4):
        try:
            r = requests.get(API, params=q, headers=HEADERS, timeout=30)
            if r.status_code == 429:
                time.sleep(8 * (attempt + 1)); continue
            r.raise_for_status(); d = r.json()
            cache_path.parent.mkdir(parents=True, exist_ok=True); cache_path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8"); time.sleep(1.3); return d
        except Exception as e:
            if attempt == 3: print("APIERR", slug(str(params)), type(e).__name__, str(e)[:80], flush=True)
            time.sleep(3 * (attempt + 1))
    return {}


def existing_hashes():
    hs = set(); n = 0
    for p in (ROOT / "data").rglob("*"):
        if "real_ehs_expansion_r775" in p.parts: continue
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
            try: hs.add(hashlib.sha256(p.read_bytes()).hexdigest()); n += 1
            except Exception: pass
    return hs, n


def main():
    OUT.mkdir(parents=True, exist_ok=True); IMGS.mkdir(exist_ok=True); CACHE.mkdir(exist_ok=True)
    old, scan_n = existing_hashes(); print("existing image hashes", len(old), "scanned", scan_n, flush=True)
    rows = []; seen_pages = set(); seen_hash = set(); skipped = []
    cat_counts = {}; qcounts = {}
    serial = 0
    for qi, (cat, query) in enumerate(QUERIES, 1):
        cp = CACHE / f"q{qi:02d}_{slug(query)}.json"
        d = api({"gsrsearch": query, "gsrlimit": 12}, cp)
        pages = (d.get("query") or {}).get("pages") or []
        qcounts[query] = qcounts.get(query, 0) + len(pages)
        for pg in pages:
            if len(rows) >= TARGET: break
            title = pg.get("title", ""); pageid = str(pg.get("pageid", ""))
            if pageid in seen_pages: continue
            ii = (pg.get("imageinfo") or [{}])[0]; mime = (ii.get("mime") or "").lower()
            if not mime.startswith("image/") or "svg" in mime: skipped.append((title, "not_raster")); continue
            if (ii.get("width") or 0) < 500: skipped.append((title, "too_small")); continue
            em = ii.get("extmetadata") or {}
            lic = strip_html((em.get("LicenseShortName") or {}).get("value", "")); licurl = strip_html((em.get("LicenseUrl") or {}).get("value", ""))
            if not lic_ok(lic): skipped.append((title, "license:" + (lic or "unknown"))); continue
            url = ii.get("thumburl") or ii.get("url");
            if not url: skipped.append((title, "no_url")); continue
            page_url = ii.get("descriptionurl") or ("https://commons.wikimedia.org/wiki/" + title.replace(" ", "_"))
            # download
            try:
                rr = requests.get(url, headers=HEADERS, timeout=40); rr.raise_for_status()
                raw = rr.content
                im = Image.open(io.BytesIO(raw)); im = im.convert("RGB"); w, h = im.size
                if w < 400 or h < 300: skipped.append((title, "downloaded_too_small")); continue
                sha = hashlib.sha256(raw).hexdigest()
                if sha in old or sha in seen_hash: skipped.append((title, "duplicate")); continue
                serial += 1; ext = "jpg"; fn = f"extmiss_{serial:03d}.{ext}"; dst = IMGS / fn
                im.save(dst, "JPEG", quality=88); sha2 = hashlib.sha256(dst.read_bytes()).hexdigest()
                seen_pages.add(pageid); seen_hash.add(sha); seen_hash.add(sha2)
                artist = strip_html((em.get("Artist") or {}).get("value", "")) or "unknown"
                desc = strip_html((em.get("ImageDescription") or {}).get("value", ""))
                tlow = (title + " " + desc).lower(); kind = "illustration_or_diagram" if any(k in tlow for k in ILLUS) else "real_photo"
                rows.append({"id": f"extmiss_{serial:03d}", "title": title.replace("File:", ""), "category": cat, "query": query, "license": lic, "license_url": licurl, "author": artist, "page_url": page_url, "original_url": ii.get("url", ""), "downloaded_url": url, "width": w, "height": h, "sha256": sha2, "bytes": dst.stat().st_size, "local_path": str(dst.relative_to(ROOT)).replace("\\", "/"), "risk_hint_from_title": desc[:180], "image_kind": kind})
                cat_counts[cat] = cat_counts.get(cat, 0) + 1
            except Exception as e:
                skipped.append((title, "download_error:" + type(e).__name__))
                time.sleep(0.6)
            time.sleep(0.25)
        if len(rows) >= TARGET: break
    cols = list(rows[0].keys()) if rows else ["id"]
    (OUT / "manifest.csv").write_text("", encoding="utf-8")
    with (OUT / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n"); w.writeheader(); w.writerows(rows)
    manifest = {"schema": "real-ehs-expansion-r775-missing-v1", "created_at": datetime.now(timezone.utc).isoformat(), "purpose": "fill 4 zero-coverage risk types: food_drink, spill_obstruction, packaging_damage, container_bulging", "source": "Wikimedia Commons API (open license only)", "n": len(rows), "counts_by_category": cat_counts, "counts_by_query": qcounts, "counts_by_license": {}, "counts_by_kind": {}, "existing_hash_pool_scanned": scan_n, "skipped_count": len(skipped), "skipped_sample": skipped[:60], "skipped_reason_counts": {}, "items": rows, "limits": ["Candidates only; NOT gold; need first screen + 3-model consensus/human review.", "Not acceptance; not for public release of originals; attribution/license metadata recorded as-is from Commons.", "Automatic relevance is query-based; many candidates may turn out normal/out-of-scope; expect low yield for 4 rare types."]}
    from collections import Counter
    manifest["counts_by_license"] = dict(Counter(r["license"] for r in rows)); manifest["counts_by_kind"] = dict(Counter(r["image_kind"] for r in rows)); manifest["skipped_reason_counts"] = dict(Counter(str(x[1]).split(":")[0] for x in skipped))
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (REP / "real_ehs_expansion_r775_missing.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 外部采集 r775-A：缺失4类（Lead fallback）", "", f"- 来源：Wikimedia Commons API；许可白名单CC0/PD/CC BY/CC BY-SA；1024缩略图；与已有data图哈希去重（扫描{scan_n}张）。", f"- 下载 **{len(rows)}** 张：{dict(cat_counts)}；许可{dict(manifest['counts_by_license'])}；类型{dict(manifest['counts_by_kind'])}。", f"- 查询{len(QUERIES)}个；跳过{len(skipped)}条（重复/许可/非raster/下载失败等）。", "- **候选，不是gold**；需Kimi首筛+共识/人审；4个罕见类型命中率可能低；非验收；不公开原图。", "", "| id | category | title | license | kind |", "|---|---|---|---|---|"]
    for r in rows[:70]: md.append(f"| {r['id']} | {r['category']} | {r['title'][:80].replace('|','/')} | {r['license']} | {r['image_kind']} |")
    (REP / "real_ehs_expansion_r775_missing.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("DONE", len(rows), dict(cat_counts), "skipped", len(skipped), flush=True)


if __name__ == "__main__":
    main()
