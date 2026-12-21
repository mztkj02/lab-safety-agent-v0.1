#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scout a fresh, untouched bbox test pool of open-license lab images (r801).

Stages (offline after `search`; no LLM calls):
  index    : build SHA256/title/page exclusion index from ALL existing data/ + reports/
             images and JSON manifests (incl. the r785/r786/r789/r784/r795/r789-wave5 files).
  search   : Wikimedia Commons generator=search, filetype:bitmap, gsrnamespace=6,
             gsrlimit=50, iiprop=url|size|mime|extmetadata, iiurlwidth=1024, 2 pages/query.
  screen   : CC0 / Public domain / CC BY / CC BY-SA only (NC/ND rejected), bitmap only,
             minimum original dimensions, title-level illustration/off-topic filters,
             existing SHA256 + Commons title/page exclusion.
  download : 1024px-class thumbnails (Wikimedia bucket may return 1280px) to _scout/staging,
             >=8000 bytes, Pillow validation, SHA256 re-check against exclusion index.
  sheets   : contact sheets for visual review (container-rich bench photos preferred).
  finalize : copy selected images to images/fresh_001... and write manifest.json + report.

Nothing here annotates bounding boxes. Candidates only; no labels, not gold.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
POOL = ROOT / "data" / "real_ehs_fresh_test_r801"
IMAGES = POOL / "images"
SCOUT = POOL / "_scout"
STAGING = SCOUT / "staging"
CACHE = SCOUT / "search_cache"
SHEETS = SCOUT / "contact_sheets"
EXCLUSION = SCOUT / "exclusion_index.json"
API = "https://commons.wikimedia.org/w/api.php"
UA = ("LabSafetyDataset/1.0 (academic lab-safety image research; "
      "open-license Wikimedia Commons candidates; contact: local project)")
TZ = timezone(timedelta(hours=8))
MIN_API_INTERVAL = 2.0
MIN_DOWNLOAD_INTERVAL = 1.1
MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024
SEARCH_LIMIT = 50
SEARCH_PAGES = 2
MIN_DOWNLOADED_BYTES = 8000
MIN_SIDE = 480
MIN_LONG = 800
MAX_ASPECT = 4.5

QUERIES = [
    {"qidx": 1,  "query": "laboratory glassware",           "group": "container"},
    {"qidx": 2,  "query": "reagent bottle",                 "group": "container"},
    {"qidx": 3,  "query": "chemistry laboratory bench",     "group": "container"},
    {"qidx": 4,  "query": "volumetric flask",               "group": "container"},
    {"qidx": 5,  "query": "beaker laboratory",              "group": "container"},
    {"qidx": 6,  "query": "test tubes rack laboratory",     "group": "container"},
    {"qidx": 7,  "query": "fume hood chemicals",            "group": "container"},
    {"qidx": 8,  "query": "Bunsen burner",                  "group": "heat_source"},
    {"qidx": 9,  "query": "hot plate laboratory",           "group": "heat_source"},
    {"qidx": 10, "query": "heating mantle",                 "group": "heat_source"},
    {"qidx": 11, "query": "alcohol lamp",                   "group": "heat_source"},
    {"qidx": 12, "query": "water bath laboratory",          "group": "container"},
]

# Review download caps: gives visual review enough material per query while keeping
# container-rich queries (1-7, 12) ahead of heat-source-only close-ups (8-11).
DOWNLOAD_CAPS = {1: 10, 2: 10, 3: 8, 4: 10, 5: 10, 6: 10, 7: 3, 8: 8, 9: 2, 10: 1, 11: 2, 12: 3}

# For the four sparse heat/water-bath queries the raw search relevance is noisy (sparrows,
# meteorites, bar bottles, lakes). Restrict pre-download candidates to title-relevant hits.
QUERY_TITLE_FILTERS = {
    9: re.compile(r"stirrer|hot ?plate|hotplate|magnetic|heating plate", re.I),
    10: re.compile(r"mantle|heating", re.I),
    11: re.compile(r"(пирохим|pyro|burner|spirit|lamp|flame)", re.I),
    12: re.compile(r"(extraktion|water ?bath|bath|வாட்டர்|Wiki21039739)", re.I),
}

# Supplementary same-topic queries (run in a second search stage only if needed).
SUPPLEMENTARY_QUERIES = [
    {"qidx": 13, "query": "chemistry lab bench glassware", "group": "container"},
    {"qidx": 14, "query": "fume hood laboratory", "group": "container"},
    {"qidx": 15, "query": "reagent bottles laboratory shelf", "group": "container"},
    {"qidx": 16, "query": "hot plate chemistry laboratory", "group": "heat_source"},
    {"qidx": 17, "query": "heating mantle chemistry", "group": "heat_source"},
    {"qidx": 18, "query": "alcohol burner laboratory", "group": "heat_source"},
    {"qidx": 19, "query": "water bath chemistry laboratory", "group": "heat_source"},
    {"qidx": 20, "query": "Bunsen burner heating flask", "group": "heat_source"},
]

SUPPLEMENTARY_CAPS = {13: 5, 14: 5, 15: 5, 16: 5, 17: 5, 18: 5, 19: 5, 20: 5}


def all_queries() -> list[dict]:
    return QUERIES + SUPPLEMENTARY_QUERIES


def query_map() -> dict[int, dict]:
    return {q["qidx"]: q for q in all_queries()}

ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}

TITLE_BAD_RE = re.compile(
    r"(diagram|illustration|drawing|schematic|chart|graph|logo|icon|symbol|signage|poster|"
    r"book cover|stamp|painting|engraving|lithograph|woodcut|cartoon|sketch|blueprint|"
    r"3d render|rendering|animation|screenshot|clipart|vector|tattoo|jewelry|necklace|"
    r"earring|pendant|brooch|stained glass|flow ?chart|infographic|map of|floor ?plan)", re.I)
TITLE_OFFTOPIC_RE = re.compile(
    r"(kitchen|restaurant|cooking|food plate|winery|brewery|vineyard|perfume|candle|hookah|"
    r"\bvape\b|smoking|wedding|garden|farm|silo|refinery|pipeline|power plant|wastewater|"
    r"hospital|dentist|operating room|military|weapon|ammunition|spacecraft|rocket|"
    r"aircraft|motorcycle|solar panel|wind turbine|toy |doll |fashion model)", re.I)

CONTAINER_CUES = ["glassware", "beaker", "flask", "bottle", "vial", "test tube", "test-tube",
                  "cylinder", "reagent", "container", "jar", "dish", "rack", "funnel", "tube"]
BENCH_CUES = ["laboratory", "lab ", " lab", "bench", "workbench", "chemistry", "chemical",
              "fume hood", "fume cupboard", "experiment", "apparatus", "setup"]
HEAT_CUES = ["bunsen", "burner", "hot ?plate", "hotplate", "mantle", "alcohol lamp",
             "spirit lamp", "water bath", "waterbath", "heating", "flame"]

MANIFEST_SOURCES = [
    "data/real_ehs_independent_holdout_r785/manifest.json",
    "data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json",
    "reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json",
    "reports/fusion/clean_bbox_annotation_r789/pool.json",
    "data/real_ehs_expansion_r784/labshield_extra/manifest.json",
    "data/real_ehs_expansion_r795/heat2/manifest.json",
]
BATCH_GLOB = "reports/fusion/clean_bbox_annotation_r789/wave*/batch_*.json"


def now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def strip_html(value) -> str:
    if not value:
        return ""
    if isinstance(value, dict):
        value = value.get("value", "")
    text = re.sub(r"<[^>]+>", " ", str(value))
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def norm_title(t: str) -> str:
    if not t:
        return ""
    t = unquote(str(t)).strip()
    t = re.sub(r"^(file|image|datei|fichier):", "", t, flags=re.I)
    t = t.replace("_", " ")
    t = re.sub(r"\s+", " ", t).strip().lower()
    return t


def norm_page(p: str) -> str:
    if not p or not isinstance(p, str):
        return ""
    u = p.split("?")[0].split("#")[0]
    u = unquote(u)
    if "commons.wikimedia.org/wiki/" in u:
        tail = u.split("/wiki/", 1)[1]
        return norm_title(tail)
    return ""


def iter_dicts(obj):
    stack = [obj]
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            yield o
            stack.extend(o.values())
        elif isinstance(o, list):
            stack.extend(o)


# ----------------------------------------------------------------------------- index
def build_index(refresh: bool = False) -> dict:
    if EXCLUSION.exists() and not refresh:
        idx = json.loads(EXCLUSION.read_text(encoding="utf-8"))
        return idx
    t0 = time.time()
    sha_src: dict[str, str] = {}
    titles: dict[str, str] = {}
    pages: dict[str, str] = {}

    def add_sha(s, src):
        if isinstance(s, str) and re.fullmatch(r"[0-9a-fA-F]{64}", s.strip()):
            sha_src.setdefault(s.strip().lower(), src)

    def add_title(t, src):
        n = norm_title(t)
        if n:
            titles.setdefault(n, src)

    def add_page(p, src):
        n = norm_page(p)
        if n:
            pages.setdefault(n, src)

    n_img = 0
    for base in ("data", "reports"):
        for p in (ROOT / base).rglob("*"):
            if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                rel = str(p.relative_to(ROOT)).replace("\\", "/")
                if rel.startswith("data/real_ehs_fresh_test_r801/"):
                    continue
                add_sha(sha256_file(p), rel)
                n_img += 1

    n_json = 0
    bad_json = 0
    for base in ("data", "reports"):
        for p in (ROOT / base).rglob("*.json"):
            rel = str(p.relative_to(ROOT)).replace("\\", "/")
            if rel.startswith("data/real_ehs_fresh_test_r801/"):
                continue
            n_json += 1
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                bad_json += 1
                continue
            for d in iter_dicts(obj):
                for k in ("sha256", "sha256_hex", "image_sha256"):
                    add_sha(d.get(k), rel)
                for k in ("title", "file_title"):
                    v = d.get(k)
                    if isinstance(v, str) and v.strip():
                        if v.lower().startswith("file:") or k == "file_title":
                            add_title(v, rel)
                for k in ("page", "page_url", "descriptionurl", "description_url", "file_page"):
                    v = d.get(k)
                    if isinstance(v, str) and "commons.wikimedia.org/wiki/" in v:
                        add_page(v, rel)
                # explicit image paths in manifests (covers entries without sha field)
                for k in ("image", "local_path", "file", "path"):
                    v = d.get(k)
                    if isinstance(v, str) and v.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                        fp = ROOT / v if not Path(v).is_absolute() else Path(v)
                        if fp.exists() and fp.is_file():
                            try:
                                add_sha(sha256_file(fp), rel)
                            except Exception:
                                pass

    # ---- explicit required sources stats
    required = []
    for rel in MANIFEST_SOURCES:
        fp = ROOT / rel
        rec = {"path": rel, "exists": fp.exists(), "items": 0, "unique_sha256": 0, "via": []}
        shas = set()
        if fp.exists():
            obj = json.loads(fp.read_text(encoding="utf-8"))
            items = obj.get("items", obj if isinstance(obj, list) else [])
            rec["items"] = len(items)
            for it in items:
                if not isinstance(it, dict):
                    continue
                s = it.get("sha256")
                if isinstance(s, str) and re.fullmatch(r"[0-9a-fA-F]{64}", s.strip()):
                    shas.add(s.strip().lower())
                img = it.get("image") or it.get("local_path")
                if isinstance(img, str):
                    ip = ROOT / img if not Path(img).is_absolute() else Path(img)
                    if ip.exists() and ip.is_file():
                        shas.add(sha256_file(ip))
                        rec["via"].append("image_sha")
        rec["unique_sha256"] = len(shas)
        for s in shas:
            sha_src.setdefault(s, rel)
        required.append(rec)

    batch_shas = set()
    batch_items = 0
    batch_files = sorted(ROOT.glob(BATCH_GLOB))
    for fp in batch_files:
        rel = str(fp.relative_to(ROOT)).replace("\\", "/")
        obj = json.loads(fp.read_text(encoding="utf-8"))
        items = obj.get("items", [])
        batch_items += len(items)
        for it in items:
            if not isinstance(it, dict):
                continue
            img = it.get("image")
            if isinstance(img, str):
                ip = ROOT / img if not Path(img).is_absolute() else Path(img)
                if ip.exists() and ip.is_file():
                    s = sha256_file(ip)
                    batch_shas.add(s)
                    sha_src.setdefault(s, rel)
            s = it.get("sha256")
            if isinstance(s, str) and re.fullmatch(r"[0-9a-fA-F]{64}", s.strip()):
                batch_shas.add(s.strip().lower())
                sha_src.setdefault(s.strip().lower(), rel)
    required.append({"path": BATCH_GLOB, "exists": len(batch_files) > 0, "batch_files": len(batch_files),
                     "items": batch_items, "unique_sha256": len(batch_shas)})

    idx = {
        "schema": "fresh-testset-r801-exclusion-index-v1",
        "created_at": now_iso(),
        "scope": "every image file under data/ and reports/ (SHA256) + every JSON under data/ and reports/ (sha256/title/page fields)",
        "n_image_files_hashed": n_img,
        "n_json_files_scanned": n_json,
        "n_bad_json": bad_json,
        "n_unique_sha256": len(sha_src),
        "n_unique_titles": len(titles),
        "n_unique_pages": len(pages),
        "required_sources": required,
        "sha256": sorted(sha_src.keys()),
        "titles": sorted(titles.keys()),
        "pages": sorted(pages.keys()),
        "build_seconds": round(time.time() - t0, 1),
    }
    write_json(EXCLUSION, idx)
    print("[index] images=%d json=%d bad=%d unique_sha=%d titles=%d pages=%d in %.1fs" % (
        n_img, n_json, bad_json, len(sha_src), len(titles), len(pages), idx["build_seconds"]))
    for r in required:
        print("[index] required %-78s items=%-4s unique_sha=%s" % (r["path"], r.get("items"), r.get("unique_sha256")))
    return idx


def load_index() -> tuple[set[str], set[str], set[str], dict]:
    idx = build_index()
    return set(idx["sha256"]), set(idx["titles"]), set(idx["pages"]), idx


# ----------------------------------------------------------------------------- search
def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:50]


_last_api = [0.0]
BACKOFF = [4, 8, 12, 20, 30, 40, 50, 60]
RETRYABLE_CODES = {"cirrussearch-too-busy-error", "ratelimited", "readonly", "maxlag",
                   "timeout", "internal_api_error", "badgateway"}


def api_get(session: requests.Session, params: dict, context: str) -> dict:
    last = None
    for attempt in range(1, len(BACKOFF) + 2):
        wait = MIN_API_INTERVAL - (time.monotonic() - _last_api[0])
        if wait > 0:
            time.sleep(wait)
        _last_api[0] = time.monotonic()
        try:
            r = session.get(API, params=params, timeout=45)
        except requests.RequestException as exc:
            last = f"{type(exc).__name__}: {str(exc)[:160]}"
            print("[search] %s attempt %d request error: %s" % (context, attempt, last), flush=True)
            time.sleep(BACKOFF[min(attempt - 1, len(BACKOFF) - 1)] + random.uniform(0, 1.5))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            last = f"HTTP {r.status_code}"
            try:
                ra = float(r.headers.get("Retry-After", "0") or 0)
            except Exception:
                ra = 0.0
            sleep = max(ra, BACKOFF[min(attempt - 1, len(BACKOFF) - 1)])
            print("[search] %s attempt %d %s sleep %.0fs" % (context, attempt, last, sleep), flush=True)
            time.sleep(sleep + random.uniform(0, 1.5))
            continue
        try:
            obj = r.json()
        except Exception:
            last = f"non-json HTTP {r.status_code}: {r.text[:120]}"
            time.sleep(BACKOFF[min(attempt - 1, len(BACKOFF) - 1)])
            continue
        if "error" in obj:
            code = str(obj["error"].get("code", ""))
            last = f"api error {code}: {str(obj['error'].get('info', ''))[:140]}"
            if code in RETRYABLE_CODES or "too busy" in code:
                sleep = BACKOFF[min(attempt - 1, len(BACKOFF) - 1)]
                print("[search] %s attempt %d %s sleep %.0fs" % (context, attempt, last, sleep), flush=True)
                time.sleep(sleep + random.uniform(0, 1.5))
                continue
            raise RuntimeError(last)
        return obj
    raise RuntimeError(f"{context}: exhausted retries ({last})")


def _search_specs(specs: list[dict], refresh: bool = False) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = UA
    session.headers["Accept"] = "application/json"
    for spec in specs:
        qidx = spec["qidx"]
        base = f"q{qidx:02d}_{slugify(spec['query'])}"
        cont = None
        for pno in range(1, SEARCH_PAGES + 1):
            fp = CACHE / f"{base}_p{pno}.json"
            if fp.exists() and not refresh:
                cached = json.loads(fp.read_text(encoding="utf-8"))
                if cached.get("status") == "ok":
                    cont = cached.get("continue")
                    print("[search] cached q%02d p%d pages=%d %s" % (qidx, pno, len(cached.get("pages", [])), spec["query"]), flush=True)
                    if not cont:
                        break
                    continue
            params = {
                "action": "query", "generator": "search",
                "gsrsearch": spec["query"] + " filetype:bitmap",
                "gsrnamespace": 6, "gsrlimit": SEARCH_LIMIT,
                "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
                "iiurlwidth": 1024, "format": "json", "formatversion": 2,
            }
            if cont:
                params.update(cont)
            t0 = time.time()
            started = now_iso()
            try:
                obj = api_get(session, params, f"q{qidx:02d} p{pno}")
            except Exception as exc:
                rec = {"qidx": qidx, "query": spec["query"], "page_num": pno, "status": "failed",
                       "error": str(exc), "started_at": started, "pages": [], "continue": None}
                write_json(fp, rec)
                print("[search] FAILED q%02d p%d: %s" % (qidx, pno, exc), flush=True)
                break
            pages = obj.get("query", {}).get("pages", []) or []
            if isinstance(pages, dict):
                pages = list(pages.values())
            cont = obj.get("continue")
            rec = {"qidx": qidx, "query": spec["query"], "page_num": pno, "status": "ok",
                   "started_at": started, "elapsed_s": round(time.time() - t0, 2),
                   "gsrsearch": spec["query"] + " filetype:bitmap", "gsrlimit": SEARCH_LIMIT,
                   "continue": cont, "pages": pages}
            write_json(fp, rec)
            print("[search] q%02d p%d pages=%d cont=%s %.1fs %s" % (
                qidx, pno, len(pages), "yes" if cont else "no", time.time() - t0, spec["query"]), flush=True)
            if not cont or not pages:
                break


def stage_search(refresh: bool = False) -> None:
    _search_specs(QUERIES, refresh=refresh)


def stage_search_supp(refresh: bool = False) -> None:
    _search_specs(SUPPLEMENTARY_QUERIES, refresh=refresh)


def load_search_records() -> list[dict]:
    out = []
    for spec in all_queries():
        base = f"q{spec['qidx']:02d}_{slugify(spec['query'])}"
        for pno in range(1, SEARCH_PAGES + 1):
            fp = CACHE / f"{base}_p{pno}.json"
            if not fp.exists():
                continue
            try:
                rec = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if rec.get("status") == "ok":
                out.append(rec)
    return out


# ----------------------------------------------------------------------------- license
def classify_license(em: dict) -> tuple[str | None, str | None, str, str]:
    """Return (license display, license family, license url, raw short name)."""
    short = strip_html(em.get("LicenseShortName", {}))
    lic = strip_html(em.get("License", {}))
    raw = short or lic
    if not raw:
        return None, None, "", ""
    l = raw.lower().replace("_", " ").strip()
    tokens = set(re.split(r"[^a-z0-9]+", l))
    if tokens & {"nc", "nd"}:
        return None, None, "", raw
    url = strip_html(em.get("LicenseUrl", {}))
    if url.startswith("//"):
        url = "https:" + url
    if l.startswith("cc0") or l in {"cc zero", "cc-zero", "cc0 1.0"}:
        return "CC0", "CC0", url or "https://creativecommons.org/publicdomain/zero/1.0/", raw
    if "public domain" in l or l.startswith("pd-") or l in {"pd", "pdm", "pdm-owner"}:
        disp = short if short else "Public domain"
        return disp, "Public domain", url or "https://creativecommons.org/publicdomain/mark/1.0/", raw
    m = re.match(r"^cc[ -]?by(?:[ -]?sa)?(?:[ -]?(\d\.\d))?(?:\b|$)", l)
    if m:
        fam = "CC BY-SA" if "sa" in l[:8] else "CC BY"
        ver = m.group(1) or ""
        if not url:
            slug = "by-sa" if fam == "CC BY-SA" else "by"
            url = "https://creativecommons.org/licenses/%s/%s/" % (slug, ver or "4.0")
        return (short or raw), fam, url, raw
    return None, None, "", raw


# ----------------------------------------------------------------------------- screen
def title_score(title: str) -> int:
    tl = " " + title.lower() + " "
    s = 0
    for c in CONTAINER_CUES:
        if re.search(c, tl):
            s += 3
    for c in BENCH_CUES:
        if re.search(c, tl):
            s += 4
    for c in HEAT_CUES:
        if re.search(c, tl):
            s += 2
    return s


def stage_screen() -> dict:
    exclusion_sha, exclusion_titles, exclusion_pages, idx = load_index()
    records = load_search_records()
    found: dict[str, dict] = {}
    for rec in records:
        spec = query_map()[rec["qidx"]]
        for rank, page in enumerate(rec.get("pages", [])):
            title = page.get("title", "")
            if not title:
                continue
            key = norm_title(title)
            if key not in found:
                found[key] = {"title": title, "page": page, "qidx": rec["qidx"],
                              "query": rec["query"], "group": spec["group"],
                              "other_queries": [], "rank": (rec["page_num"] - 1) * SEARCH_LIMIT + rank}
            if rec["query"] not in found[key]["other_queries"]:
                found[key]["other_queries"].append(rec["query"])

    eligible, rejected, duplicates = [], [], []
    for key, c in found.items():
        page = c["page"]
        ii = (page.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata", {}) or {}
        base = {"title": c["title"], "normalized_title": key, "query": c["query"], "qidx": c["qidx"],
                "group": c["group"], "pageid": page.get("pageid"), "rank": c["rank"]}
        mime = ii.get("mime", "")
        if mime not in ALLOWED_MIMES:
            rejected.append({**base, "reason": "mime_not_bitmap_jpeg_png_webp", "detail": mime})
            continue
        license_disp, license_family, license_url, raw = classify_license(em)
        if not license_disp:
            rejected.append({**base, "reason": "license_not_allowed", "detail": raw or "missing"})
            continue
        w, h = int(ii.get("width") or 0), int(ii.get("height") or 0)
        if min(w, h) < MIN_SIDE or max(w, h) < MIN_LONG:
            rejected.append({**base, "reason": "original_too_small", "detail": f"{w}x{h}"})
            continue
        if max(w, h) / max(1, min(w, h)) > MAX_ASPECT:
            rejected.append({**base, "reason": "extreme_aspect", "detail": f"{w}x{h}"})
            continue
        if TITLE_BAD_RE.search(c["title"]):
            rejected.append({**base, "reason": "title_illustration_or_artifact",
                             "detail": "title pattern (diagram/illustration/art/logo/etc.)"})
            continue
        if TITLE_OFFTOPIC_RE.search(c["title"]):
            rejected.append({**base, "reason": "off_topic_title",
                             "detail": "title pattern outside lab glassware/heat scope"})
            continue
        page_norm = norm_page(ii.get("descriptionurl", "") or ii.get("descriptionurl", ""))
        if key in exclusion_titles or (page_norm and page_norm in exclusion_pages):
            duplicates.append({**base, "dup_kind": "source_title_or_page_in_existing_pool",
                               "page_norm": page_norm,
                               "detail": "same Commons file already referenced by an existing dataset/pool/manifest"})
            continue
        artist = strip_html(em.get("Artist", {})) or strip_html(em.get("Credit", {}))
        if not artist:
            artist = "Unknown/unspecified (no Artist or Credit in Commons extmetadata)"
        desc = strip_html(em.get("ImageDescription", {}))[:600]
        item = {
            "title": c["title"], "normalized_title": key, "pageid": page.get("pageid"),
            "query": c["query"], "qidx": c["qidx"], "group": c["group"],
            "other_queries": c["other_queries"], "rank": c["rank"],
            "title_score": title_score(c["title"]),
            "license": license_disp, "license_family": license_family, "license_raw": raw,
            "license_url": license_url, "artist": artist,
            "page": ii.get("descriptionurl", ""), "original_url": ii.get("url", ""),
            "thumb_url": ii.get("thumburl") or ii.get("url", ""),
            "original_width": w, "original_height": h,
            "thumb_width_api": ii.get("thumbwidth"), "thumb_height_api": ii.get("thumbheight"),
            "mime": mime, "description": desc,
        }
        eligible.append(item)

    # per-query ordering: title cue score first, then search rank
    eligible.sort(key=lambda x: (x["qidx"], -x["title_score"], x["rank"]))
    by_q = Counter(x["qidx"] for x in eligible)
    by_reason = Counter(x["reason"] for x in rejected)
    screening = {
        "schema": "fresh-testset-r801-screening-v1",
        "created_at": now_iso(),
        "queries": QUERIES,
        "unique_titles_returned": len(found),
        "eligible_after_screen": len(eligible),
        "eligible_by_query": {str(s["qidx"]): by_q.get(s["qidx"], 0) for s in QUERIES},
        "rejected": len(rejected),
        "rejected_by_reason": dict(by_reason),
        "source_duplicates": len(duplicates),
        "duplicate_examples": duplicates[:30],
        "eligible": eligible,
        "rejected_items": rejected,
    }
    write_json(SCOUT / "screening.json", screening)
    print("[screen] titles=%d eligible=%d rejected=%s source_dups=%d" % (
        len(found), len(eligible), dict(by_reason), len(duplicates)), flush=True)
    for s in QUERIES:
        print("[screen] q%02d eligible=%3d group=%-11s %s" % (
            s["qidx"], by_q.get(s["qidx"], 0), s["group"], s["query"]), flush=True)
    return screening


# ----------------------------------------------------------------------------- download
_last_dl = [0.0]


def download_one(session: requests.Session, url: str) -> tuple[bytes, str]:
    last = None
    for attempt in range(1, 5):
        wait = MIN_DOWNLOAD_INTERVAL - (time.monotonic() - _last_dl[0])
        if wait > 0:
            time.sleep(wait)
        _last_dl[0] = time.monotonic()
        try:
            r = session.get(url, timeout=60)
        except requests.RequestException as exc:
            last = f"{type(exc).__name__}: {str(exc)[:120]}"
            time.sleep(3 * attempt + random.uniform(0, 1))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            last = f"HTTP {r.status_code}"
            time.sleep(5 * attempt + random.uniform(0, 1))
            continue
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        ct = r.headers.get("Content-Type", "")
        if not ct.startswith("image/"):
            raise RuntimeError(f"non-image content-type {ct}")
        if len(r.content) > MAX_DOWNLOAD_BYTES:
            raise RuntimeError(f"too large {len(r.content)}")
        return r.content, ct
    raise RuntimeError(f"download failed after retries: {last}")


def stage_download(refresh: bool = False) -> dict:
    exclusion_sha, exclusion_titles, exclusion_pages, idx = load_index()
    screening = stage_screen()
    eligible = screening["eligible"]
    STAGING.mkdir(parents=True, exist_ok=True)
    staging_path = SCOUT / "staging.json"
    if staging_path.exists() and not refresh:
        state = json.loads(staging_path.read_text(encoding="utf-8"))
    else:
        state = {"schema": "fresh-testset-r801-staging-v1", "created_at": now_iso(),
                 "items": [], "rejected": [], "failures": []}
    done_pageids = {str(it["pageid"]) for it in state["items"]}
    staged_sha = {it["sha256"]: it["staging"] for it in state["items"]}
    session = requests.Session()
    session.headers["User-Agent"] = UA
    session.headers["Accept"] = "image/*"

    by_q = defaultdict(list)
    for it in eligible:
        by_q[it["qidx"]].append(it)
    qm = query_map()
    for spec in all_queries():
        qidx = spec["qidx"]
        cap = DOWNLOAD_CAPS.get(qidx, SUPPLEMENTARY_CAPS.get(qidx, 0))
        if cap <= 0:
            continue
        have = sum(1 for it in state["items"] if it["qidx"] == qidx)
        candidates = [it for it in by_q[qidx] if str(it["pageid"]) not in done_pageids]
        pat = QUERY_TITLE_FILTERS.get(qidx)
        if pat is not None:
            before = len(candidates)
            candidates = [it for it in candidates if pat.search(it["title"])]
            print("[download] q%02d title filter %d -> %d candidates" % (qidx, before, len(candidates)), flush=True)
        print("[download] q%02d cap=%d have=%d candidates=%d %s" % (qidx, cap, have, len(candidates), spec["query"]), flush=True)
        for it in candidates:
            if have >= cap:
                break
            pid = str(it["pageid"])
            url = it["thumb_url"]
            if not url:
                state["failures"].append({**it, "error": "empty thumb_url"})
                continue
            try:
                data, ct = download_one(session, url)
            except Exception as exc:
                state["failures"].append({**it, "error": str(exc)})
                write_json(staging_path, state)
                print("[download] FAIL q%02d %s: %s" % (qidx, it["title"][:60], exc), flush=True)
                continue
            if len(data) < MIN_DOWNLOADED_BYTES:
                rec = {**it, "bytes": len(data), "reason": "downloaded_bytes_lt_8000"}
                state["rejected"].append(rec)
                done_pageids.add(pid)
                write_json(staging_path, state)
                print("[download] skip <8000B q%02d %s (%d B)" % (qidx, it["title"][:50], len(data)), flush=True)
                continue
            try:
                im = Image.open(io.BytesIO(data))
                im.load()
                fmt = (im.format or "").upper()
                w, h = im.size
                if fmt not in ("JPEG", "PNG", "WEBP"):
                    raise ValueError(f"unsupported decoded format {fmt}")
            except Exception as exc:
                state["rejected"].append({**it, "bytes": len(data), "reason": "pillow_invalid", "detail": str(exc)})
                done_pageids.add(pid)
                write_json(staging_path, state)
                print("[download] skip invalid q%02d %s: %s" % (qidx, it["title"][:50], exc), flush=True)
                continue
            # Normalise non-JPEG to RGB JPEG so downstream tooling can assume .jpg.
            if fmt != "JPEG":
                buf = io.BytesIO()
                im.convert("RGB").save(buf, format="JPEG", quality=94)
                data = buf.getvalue()
                w, h = Image.open(io.BytesIO(data)).size
                fmt = "JPEG"
            sha = sha256_bytes(data)
            if sha in exclusion_sha:
                state["rejected"].append({**it, "bytes": len(data), "sha256": sha,
                                          "reason": "sha256_in_exclusion_index_post_download"})
                done_pageids.add(pid)
                write_json(staging_path, state)
                print("[download] skip EXISTING sha q%02d %s" % (qidx, it["title"][:55]), flush=True)
                continue
            if sha in staged_sha:
                state["rejected"].append({**it, "bytes": len(data), "sha256": sha,
                                          "reason": "sha256_duplicate_within_staging", "dup_of": staged_sha[sha]})
                done_pageids.add(pid)
                write_json(staging_path, state)
                print("[download] skip in-pool dup q%02d %s" % (qidx, it["title"][:55]), flush=True)
                continue
            if min(w, h) < MIN_SIDE or max(w, h) < MIN_LONG:
                state["rejected"].append({**it, "bytes": len(data), "sha256": sha,
                                          "reason": "thumb_too_small", "detail": f"{w}x{h}"})
                done_pageids.add(pid)
                write_json(staging_path, state)
                continue
            fname = f"q{qidx:02d}_p{pid}.jpg"
            fp = STAGING / fname
            fp.write_bytes(data)
            item = {
                **it, "staging": str(fp.relative_to(ROOT)).replace("\\", "/"), "staging_file": fname,
                "sha256": sha, "bytes": len(data), "width": w, "height": h,
                "format": fmt, "content_type": ct, "downloaded_at": now_iso(),
                "title_score": it.get("title_score", 0),
            }
            state["items"].append(item)
            done_pageids.add(pid)
            staged_sha[sha] = item["staging"]
            have += 1
            write_json(staging_path, state)
            print("[download] OK q%02d %2d/%d %-9s %4dx%-4d %7d B %s" % (
                qidx, have, cap, it["license"][:9], w, h, len(data), it["title"][:62]), flush=True)
    state["updated_at"] = now_iso()
    write_json(staging_path, state)
    print("[download] DONE staged=%d rejected=%d failures=%d" % (
        len(state["items"]), len(state["rejected"]), len(state["failures"])), flush=True)
    return state


# ----------------------------------------------------------------------------- contact sheets
def _font(size: int):
    for cand in (r"C:\Windows\Fonts\DejaVuSans.ttf", r"C:\Windows\Fonts\arial.ttf",
                 r"C:\Windows\Fonts\segoeui.ttf"):
        try:
            return ImageFont.truetype(cand, size)
        except Exception:
            pass
    return ImageFont.load_default()


def stage_sheets(cols: int = 5, rows: int = 4, cell_w: int = 360, cell_h: int = 310) -> list[str]:
    state = json.loads((SCOUT / "staging.json").read_text(encoding="utf-8"))
    items = state["items"]
    SHEETS.mkdir(parents=True, exist_ok=True)
    for old in SHEETS.glob("sheet_*.jpg"):
        old.unlink()
    f_big = _font(15)
    f_small = _font(11)
    paths = []
    per = cols * rows
    for si in range(0, len(items), per):
        chunk = items[si:si + per]
        sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (24, 24, 28))
        dr = ImageDraw.Draw(sheet)
        for k, it in enumerate(chunk):
            idx = si + k + 1
            r, c = divmod(k, cols)
            x0, y0 = c * cell_w, r * cell_h
            try:
                im = Image.open(ROOT / it["staging"]).convert("RGB")
                im.thumbnail((cell_w - 8, cell_h - 68), Image.LANCZOS)
                ox = x0 + (cell_w - im.width) // 2
                oy = y0 + 4 + (cell_h - 68 - im.height) // 2
                sheet.paste(im, (ox, oy))
            except Exception as exc:
                dr.text((x0 + 8, y0 + 30), f"ERR {exc}"[:45], font=f_small, fill=(255, 80, 80))
            dr.text((x0 + 6, y0 + cell_h - 62), f"#{idx}  {it['staging_file']}  q{it['qidx']:02d}  {it['width']}x{it['height']}  {it['license'][:16]}",
                    font=f_big, fill=(255, 210, 90))
            title = it["title"].replace("File:", "")
            dr.text((x0 + 6, y0 + cell_h - 42), title[:58], font=f_small, fill=(210, 215, 225))
            dr.text((x0 + 6, y0 + cell_h - 26), title[58:116], font=f_small, fill=(210, 215, 225))
            dr.rectangle([x0, y0, x0 + cell_w - 1, y0 + cell_h - 1], outline=(60, 60, 68))
        fp = SHEETS / f"sheet_{si // per + 1:02d}.jpg"
        sheet.save(fp, quality=88)
        paths.append(str(fp))
        print("[sheets] %s  items %d-%d of %d" % (fp.name, si + 1, si + len(chunk), len(items)), flush=True)
    return paths


# ----------------------------------------------------------------------------- finalize
def stage_finalize(selected_file: str) -> dict:
    exclusion_sha, exclusion_titles, exclusion_pages, idx = load_index()
    state = json.loads((SCOUT / "staging.json").read_text(encoding="utf-8"))
    by_file = {it["staging_file"]: it for it in state["items"]}
    sel = json.loads(Path(selected_file).read_text(encoding="utf-8"))
    if isinstance(sel, dict):
        sel = sel.get("selected", [])
    files = [s["staging_file"] if isinstance(s, dict) else s for s in sel]
    if len(set(files)) != len(files):
        raise RuntimeError("duplicate staging files in selection")
    missing = [f for f in files if f not in by_file]
    if missing:
        raise RuntimeError(f"selection contains unknown staging files: {missing[:5]}")
    IMAGES.mkdir(parents=True, exist_ok=True)
    # Clean only this pool's own fresh_*.jpg files before writing.
    for old in IMAGES.glob("fresh_*.jpg"):
        old.unlink()
    items = []
    seen_sha = set()
    for n, fname in enumerate(files, 1):
        it = by_file[fname]
        src = ROOT / it["staging"]
        data = src.read_bytes()
        sha = sha256_bytes(data)
        if sha in exclusion_sha:
            raise RuntimeError(f"selected {fname} sha256 unexpectedly in exclusion index")
        if sha in seen_sha:
            raise RuntimeError(f"selected {fname} duplicates another selected image")
        seen_sha.add(sha)
        im = Image.open(io.BytesIO(data))
        w, h = im.size
        sid = f"fresh_{n:03d}"
        out = IMAGES / f"{sid}.jpg"
        out.write_bytes(data)
        items.append({
            "sample_id": sid,
            "image": str(out.relative_to(ROOT)).replace("\\", "/"),
            "title": it["title"],
            "license": it["license"],
            "license_family": it["license_family"],
            "license_url": it["license_url"],
            "artist": it["artist"],
            "page": it["page"],
            "sha256": sha,
            "query": it["query"],
            "query_group": it["group"],
            "width": w,
            "height": h,
            "bytes": len(data),
            "original_width": it["original_width"],
            "original_height": it["original_height"],
            "description": it.get("description", ""),
            "other_queries": it.get("other_queries", []),
        })
    by_lic = Counter(i["license"] for i in items)
    by_fam = Counter(i["license_family"] for i in items)
    by_q = Counter(i["query"] for i in items)
    by_group = Counter(i["query_group"] for i in items)
    manifest = {
        "schema": "fresh-testset-r801-manifest-v1",
        "created_at": now_iso(),
        "status": "fresh_untouched_candidate_pool_for_bbox_testing_NOT_YET_ANNOTATED",
        "source": "Wikimedia Commons API (generator=search, filetype:bitmap, gsrnamespace=6, gsrlimit=50, iiprop=url|size|mime|extmetadata, iiurlwidth=1024)",
        "n": len(items),
        "counts_by_license": dict(by_lic),
        "counts_by_license_family": dict(by_fam),
        "counts_by_query": dict(by_q),
        "counts_by_query_group": dict(by_group),
        "exclusion": {
            "images_hashed": idx["n_image_files_hashed"],
            "json_scanned": idx["n_json_files_scanned"],
            "unique_sha256": idx["n_unique_sha256"],
            "unique_titles": idx["n_unique_titles"],
            "unique_pages": idx["n_unique_pages"],
            "required_sources": idx["required_sources"],
        },
        "notes": [
            "Every image is a fresh 1024px-class Wikimedia thumbnail (some buckets 1280px) from a Commons file NOT referenced by any existing dataset/pool/manifest and with sha256 not in the exclusion index.",
            "width/height are the ACTUAL downloaded image pixel dimensions (bbox coordinate space); original_width/original_height are the source dimensions reported by the Commons API.",
            "Licenses are CC0 / Public domain / CC BY / CC BY-SA only; NC and ND rejected. Attribution/license terms must be honored per item; thumbnails are for internal research only.",
            "No bounding boxes annotated yet; not gold. Next step: bbox annotation in a separate wave.",
        ],
        "items": items,
    }
    write_json(POOL / "manifest.json", manifest)
    write_json(SCOUT / "final_summary.json", {k: v for k, v in manifest.items() if k != "items"})
    print("[finalize] n=%d licenses=%s queries=%s" % (len(items), dict(by_fam), dict(by_q)), flush=True)
    return manifest


def stage_report(manifest: dict) -> str:
    idx = json.loads(EXCLUSION.read_text(encoding="utf-8"))
    screening = json.loads((SCOUT / "screening.json").read_text(encoding="utf-8"))
    state = json.loads((SCOUT / "staging.json").read_text(encoding="utf-8"))
    items = manifest["items"]
    by_lic = Counter(i["license"] for i in items)
    by_fam = Counter(i["license_family"] for i in items)
    by_q = Counter(i["query"] for i in items)
    by_group = Counter(i["query_group"] for i in items)
    qgroup = {q["query"]: q["group"] for q in QUERIES}
    dims = Counter((i["width"], i["height"]) for i in items)
    sizes = [i["bytes"] for i in items]
    lines = []
    A = lines.append
    A("# Fresh untouched bbox test pool r801 — Wikimedia Commons scout")
    A("")
    A("- Generated: %s (Asia/Shanghai)" % manifest["created_at"])
    A("- Pool: `data/real_ehs_fresh_test_r801/` — `images/` + `manifest.json`")
    A("- Status: **fresh candidate pool for bbox testing; NOT yet annotated, no gold boxes, no risk labels**")
    A("- Script: `scripts/scout_fresh_testset_r801.py` (search → screen → download → visual review → finalize); no LLM calls.")
    A("")
    A("## Counts")
    A("")
    A("- **Final images: %d** (unique Commons files, unique sha256, unique titles; all >= %d bytes)" % (len(items), MIN_DOWNLOADED_BYTES))
    A("- **By query group**: " + ", ".join(f"{k}={v}" for k, v in by_group.items()))
    A("- **By license family**: " + ", ".join(f"{k}={v}" for k, v in sorted(by_fam.items(), key=lambda kv: (-kv[1], kv[0]))))
    A("- **By exact license**: " + ", ".join(f"{k}={v}" for k, v in sorted(by_lic.items(), key=lambda kv: (-kv[1], kv[0]))))
    A("- **By query**: " + "; ".join(f"{q}={by_q.get(q, 0)}" for q in [x["query"] for x in QUERIES]))
    A("- **Dimensions (actual downloaded pixels)**: " + ", ".join(f"{w}x{h}×{c}" for (w, h), c in dims.most_common()))
    A("- **Bytes**: min=%d, median=%d, max=%d, total=%.1f MB" % (
        min(sizes), sorted(sizes)[len(sizes) // 2], max(sizes), sum(sizes) / 1e6))
    A("")
    A("## Search & license screening")
    A("")
    A("- API: `https://commons.wikimedia.org/w/api.php`, `generator=search`, `gsrsearch=<query> filetype:bitmap`, `gsrnamespace=6`, `gsrlimit=50`, `iiprop=url|size|mime|extmetadata`, `iiurlwidth=1024`; up to 2 pages/query; User-Agent header set; 2.0 s API pacing; retry/backoff on 429/5xx/`cirrussearch-too-busy-error`.")
    A("- Queries (12): " + "; ".join(f"q{q['qidx']:02d} {q['query']}" for q in QUERIES))
    A("- License filter: only **CC0 / Public domain / CC BY / CC BY-SA**; `NC` / `ND` rejected; other licenses (GFDL etc.) rejected.")
    A("- Bitmap only (`image/jpeg|png|webp`), original min side >= %d, long side >= %d, aspect <= %.1f; title-level diagram/illustration/artifact and off-topic filters." % (MIN_SIDE, MIN_LONG, MAX_ASPECT))
    A("- Thumbnails are 1024px-class (`iiurlwidth=1024`); Wikimedia's bucket returned 1024 or 1280 px on the long side. Saved bytes are the actual download; non-JPEG formats were converted to RGB JPEG.")
    A("- **Screening results**: unique titles returned=%d; eligible after source/license/title screen=%d; rejected=%d (%s); source duplicates=%d." % (
        screening["unique_titles_returned"], screening["eligible_after_screen"], screening["rejected"],
        ", ".join(f"{k}={v}" for k, v in screening["rejected_by_reason"].items()), screening["source_duplicates"]))
    A("- **Download stage**: staged=%d; post-download rejected=%d (%s); failures=%d." % (
        len(state["items"]), len(state["rejected"]),
        ", ".join(f"{k}={v}" for k, v in Counter(r["reason"] for r in state["rejected"]).items()) or "none",
        len(state["failures"])))
    A("")
    A("## SHA256 / existing-pool exclusion")
    A("")
    A("Before searching, an exclusion index was built over **every image file under `data/` and `reports/`** (SHA256) and **every JSON under `data/` and `reports/`** (sha256 / title / page fields):")
    A("")
    A("- image files hashed: **%d**; JSON files scanned: **%d** (unreadable: %d)" % (idx["n_image_files_hashed"], idx["n_json_files_scanned"], idx["n_bad_json"]))
    A("- unique SHA256: **%d**; unique Commons titles: **%d**; unique Commons page keys: **%d**" % (idx["n_unique_sha256"], idx["n_unique_titles"], idx["n_unique_pages"]))
    A("- Required manifests/files explicitly read:")
    A("")
    A("| source | items | unique sha256 |")
    A("| --- | ---: | ---: |")
    for r in idx["required_sources"]:
        A("| `%s` | %s | %s |" % (r["path"], r.get("items", "-"), r.get("unique_sha256", "-")))
    A("")
    A("- Every candidate was excluded if its normalized Commons **title or page URL** appeared in any existing manifest/pool (same file at another thumbnail width), and every downloaded file was re-checked by **SHA256** against the exclusion index and against other staged downloads.")
    A("- Additional batch manifest detail: `reports/fusion/clean_bbox_annotation_r789/wave*/batch_*.json` — %d files, %d item rows, %d unique sha256 computed from referenced images." % (
        next(r for r in idx["required_sources"] if r["path"] == BATCH_GLOB)["batch_files"],
        next(r for r in idx["required_sources"] if r["path"] == BATCH_GLOB)["items"],
        next(r for r in idx["required_sources"] if r["path"] == BATCH_GLOB)["unique_sha256"]))
    A("- Internal index path: `data/real_ehs_fresh_test_r801/_scout/exclusion_index.json` (not a deliverable dataset file).")
    A("")
    A("## Visual review & selection")
    A("")
    A("- Downloaded %d candidates into `_scout/staging/`, built 5×4 contact sheets (`_scout/contact_sheets/sheet_*.jpg`) and inspected them; selected **%d** real lab photos, preferring benches/glassware/reagent containers with multiple vessels, plus a share of heat-source scenes (Bunsen burner, hot plate, heating mantle, alcohol lamp)." % (len(state["items"]), len(items)))
    A("- Dropped candidates were off-topic product shots, single-object macro/isolated vessel shots, diagrams/illustrations, historical/museum scenes, or heat close-ups without containers; a few were kept as heat-source-only examples. No bounding boxes were drawn.")
    A("")
    A("## Final items")
    A("")
    A("| sample_id | query | license | dims | bytes | title |")
    A("| --- | --- | --- | --- | ---: | --- |")
    for i in items:
        title = i["title"].replace("|", "\\|")
        A("| %s | %s | %s | %dx%d | %d | %s |" % (i["sample_id"], i["query"], i["license"], i["width"], i["height"], i["bytes"], title))
    A("")
    A("## Limits")
    A("")
    A("- Freshness is proven against the local corpus snapshot at scout time (every image under `data/`+`reports/` and every JSON title/page field), not against any future dataset version or external collection.")
    A("- Licenses were read from Commons `extmetadata` at search time; no independent legal review. CC BY / CC BY-SA require attribution and share-alike compliance; Public domain / CC0 have fewer conditions. Thumbnails are local research copies, not for redistribution.")
    A("- Title-level screening is heuristic; visual review is a single light pass, not a double annotation. Heat/container presence and image quality per item are not gold labels.")
    A("- `width`/`height` are actual saved thumbnail pixel dimensions for bbox coordinates; `original_width`/`original_height` are the Commons original dimensions.")
    A("- Pool is **not yet annotated** and must not be used as a labeled test set until a separate bbox annotation + human confirmation wave is done.")
    A("")
    text = "\n".join(lines)
    out = ROOT / "reports" / "fusion" / "fresh_testset_r801_scout.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print("[report] wrote %s (%d bytes)" % (out.relative_to(ROOT), len(text.encode("utf-8"))), flush=True)
    return str(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["index", "search", "screen", "download", "sheets", "finalize", "report", "all-scout"])
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--selected", default=str(SCOUT / "selected.json"))
    args = ap.parse_args()
    POOL.mkdir(parents=True, exist_ok=True)
    if args.stage == "index":
        build_index(refresh=args.refresh)
    elif args.stage == "search":
        stage_search(refresh=args.refresh)
    elif args.stage == "screen":
        stage_screen()
    elif args.stage == "download":
        stage_download(refresh=args.refresh)
    elif args.stage == "sheets":
        stage_sheets()
    elif args.stage == "all-scout":
        build_index(refresh=args.refresh)
        stage_search(refresh=args.refresh)
        stage_screen()
        stage_download(refresh=args.refresh)
        stage_sheets()
    elif args.stage == "finalize":
        manifest = stage_finalize(args.selected)
        stage_report(manifest)
    elif args.stage == "report":
        manifest = json.loads((POOL / "manifest.json").read_text(encoding="utf-8"))
        stage_report(manifest)


if __name__ == "__main__":
    main()
