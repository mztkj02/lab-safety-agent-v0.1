#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scout open-license real lab heat-source & teaching-scene photos from Wikimedia Commons (r775-B).

Pipeline (all offline after stage `search`; zero model/LLM calls):
  1. search   : generator=search over 15 targeted queries, gsrnamespace=6, gsrlimit=50,
                iiprop=url|size|mime|extmetadata, iiurlwidth=1024. ~2s request spacing,
                retry with backoff on HTTP 429/5xx and JSON `cirrussearch-too-busy-error`.
                Raw hits are cached per query under data/real_ehs_expansion_r775/heat/search_cache/.
  2. download : screen license (CC0 / PD / CC BY / CC BY-SA only), bitmap mime, minimum size,
                title-level illustration/product filters; download 1024px thumbnail;
                sha256-dedupe against every existing image under data/ (excluding this pool)
                and against the r766 expansion manifest + r772/r773/r774 holdout manifests;
                validate with Pillow; write manifest.csv/json + duplicates/rejected/failures logs.
  3. report   : aggregate counts by query / license / category / image_kind, dedupe + rejection
                stats, limitations, into reports/fusion/real_ehs_expansion_r775_heat.{json,md}.

Candidates only. No risk labels, not gold, not acceptance, not training-ready; originals are not
published/redistributed. Visual review of image_kind is a light manual pass and remains provisional.
"""
from __future__ import annotations

import argparse
import csv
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
from urllib.parse import urlparse

import requests
from PIL import Image

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
POOL = ROOT / "data" / "real_ehs_expansion_r775" / "heat"
IMAGES = POOL / "images"
CACHE = POOL / "search_cache"
REPORTS = ROOT / "reports" / "fusion"
REPORT_BASE = REPORTS / "real_ehs_expansion_r775_heat"
API = "https://commons.wikimedia.org/w/api.php"
UA = ("LabSafetyDataset/1.0 (academic lab-safety image research; "
      "open-license Wikimedia Commons candidates; contact: local project)")
TZ = timezone(timedelta(hours=8))
MIN_API_INTERVAL = 2.0          # seconds between Commons API requests (task: ~1.5-2s)
MIN_DOWNLOAD_INTERVAL = 1.2     # polite gap between thumbnail downloads
MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024
SEARCH_LIMIT = 50

# Primary 15 queries are exactly the r775-B brief. Supplementary queries (q16+) are same-topic
# fallbacks added after the primary hits proved sparse/off-topic for several axes (lit Bunsen,
# reflux, flame test, alcohol/spirit burner, student hands-on scenes); they are reported separately.
QUERIES = [
    # A. active heat sources (primary)
    {"qidx": 1,  "category": "A_active_heat",   "topic": "bunsen_burner",   "query": "Bunsen burner laboratory", "primary": True},
    {"qidx": 2,  "category": "A_active_heat",   "topic": "lit_bunsen",      "query": "lit Bunsen burner", "primary": True},
    {"qidx": 3,  "category": "A_active_heat",   "topic": "hot_plate",       "query": "hot plate laboratory", "primary": True},
    {"qidx": 4,  "category": "A_active_heat",   "topic": "heating_mantle",  "query": "heating mantle laboratory", "primary": True},
    {"qidx": 5,  "category": "A_active_heat",   "topic": "alcohol_lamp",    "query": "alcohol lamp laboratory", "primary": True},
    {"qidx": 6,  "category": "A_active_heat",   "topic": "spirit_burner",   "query": "spirit burner laboratory", "primary": True},
    {"qidx": 7,  "category": "A_active_heat",   "topic": "reflux_apparatus", "query": "reflux apparatus laboratory", "primary": True},
    {"qidx": 8,  "category": "A_active_heat",   "topic": "distillation",    "query": "distillation apparatus laboratory", "primary": True},
    {"qidx": 9,  "category": "A_active_heat",   "topic": "water_bath",      "query": "water bath laboratory", "primary": True},
    {"qidx": 10, "category": "A_active_heat",   "topic": "flame_test",      "query": "flame test laboratory", "primary": True},
    # B. real teaching / undergraduate hands-on scenes (primary)
    {"qidx": 11, "category": "B_teaching_scene", "topic": "chem_lab_students", "query": "chemistry laboratory students", "primary": True},
    {"qidx": 12, "category": "B_teaching_scene", "topic": "teaching_lab",      "query": "teaching laboratory students", "primary": True},
    {"qidx": 13, "category": "B_teaching_scene", "topic": "students_pipetting", "query": "students pipetting laboratory", "primary": True},
    {"qidx": 14, "category": "B_teaching_scene", "topic": "undergrad_chem",    "query": "undergraduate chemistry lab", "primary": True},
    {"qidx": 15, "category": "B_teaching_scene", "topic": "ppe_students",      "query": "lab coat safety goggles gloves students laboratory", "primary": True},
    # --- supplementary same-topic queries (reported separately; see report) ---
    {"qidx": 16, "category": "A_active_heat",   "topic": "lit_bunsen",      "query": "Bunsen burner flame", "primary": False},
    {"qidx": 17, "category": "A_active_heat",   "topic": "lit_bunsen",      "query": "Bunsen burner heating flask", "primary": False},
    {"qidx": 18, "category": "A_active_heat",   "topic": "reflux_apparatus", "query": "reflux apparatus", "primary": False},
    {"qidx": 19, "category": "A_active_heat",   "topic": "reflux_apparatus", "query": "reflux condenser laboratory", "primary": False},
    {"qidx": 20, "category": "A_active_heat",   "topic": "flame_test",      "query": "flame test chemistry", "primary": False},
    {"qidx": 21, "category": "A_active_heat",   "topic": "alcohol_lamp",    "query": "alcohol lamp", "primary": False},
    {"qidx": 22, "category": "A_active_heat",   "topic": "spirit_burner",   "query": "spirit burner", "primary": False},
    {"qidx": 23, "category": "B_teaching_scene", "topic": "chem_lab_students", "query": "chemistry students experiment", "primary": False},
    {"qidx": 24, "category": "B_teaching_scene", "topic": "chem_lab_students", "query": "high school chemistry laboratory students", "primary": False},
    {"qidx": 25, "category": "B_teaching_scene", "topic": "students_pipetting", "query": "students pipetting", "primary": False},
    {"qidx": 26, "category": "B_teaching_scene", "topic": "ppe_students",      "query": "chemistry students safety goggles", "primary": False},
    {"qidx": 27, "category": "B_teaching_scene", "topic": "ppe_students",      "query": "students in laboratory coats", "primary": False},
    {"qidx": 28, "category": "B_teaching_scene", "topic": "undergrad_chem",    "query": "undergraduate chemistry laboratory", "primary": False},
    {"qidx": 29, "category": "B_teaching_scene", "topic": "undergrad_chem",    "query": "university chemistry lab students", "primary": False},
    {"qidx": 30, "category": "B_teaching_scene", "topic": "teaching_lab",      "query": "science laboratory students", "primary": False},
    {"qidx": 31, "category": "B_teaching_scene", "topic": "ppe_students",      "query": "lab coat safety goggles", "primary": False},
    {"qidx": 32, "category": "B_teaching_scene", "topic": "teaching_lab",      "query": "students chemistry laboratory practical", "primary": False},
]

QUERY_BY_TEXT = {q["query"]: q for q in QUERIES}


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


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:60]


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = []
        for row in rows:
            for k in row:
                if k not in fieldnames:
                    fieldnames.append(k)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fieldnames})


def strip_html(value: str | None) -> str:
    if not value:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(value))
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


# --------------------------------------------------------------------------------------
# Stage 1: Wikimedia Commons search (throttled, retry on busy/429)
# --------------------------------------------------------------------------------------
_LAST_CALL = [0.0]
BACKOFF = [5, 8, 12, 16, 22, 30, 40, 50, 60, 60, 60, 60]
RETRYABLE_ERROR_CODES = {
    "cirrussearch-too-busy-error", "cirrussearch-too-busy-error", "ratelimited",
    "readonly", "maxlag", "timeout", "internal_api_error", "badgateway",
}


def _pace(min_interval: float) -> None:
    wait = min_interval - (time.monotonic() - _LAST_CALL[0])
    if wait > 0:
        time.sleep(wait)


def _retry_after_seconds(resp: requests.Response) -> float:
    raw = resp.headers.get("Retry-After", "")
    try:
        return float(raw)
    except Exception:
        return 0.0


def search_one(session: requests.Session, spec: dict, refresh: bool = False) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    slug = f"q{spec['qidx']:02d}_{slugify(spec['query'])}"
    cache_path = CACHE / f"{slug}.json"
    if cache_path.exists() and not refresh:
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if cached.get("status") == "ok" and "pages" in cached:
                return cached
        except Exception:
            pass

    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": spec["query"],
        "gsrnamespace": 6,
        "gsrlimit": SEARCH_LIMIT,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1024,
        "format": "json",
        "formatversion": 1,
    }
    started = now_iso()
    errors: list[dict] = []
    pages: list[dict] | None = None
    status = "failed"
    for attempt in range(1, len(BACKOFF) + 2):
        _pace(MIN_API_INTERVAL)
        t0 = time.monotonic()
        _LAST_CALL[0] = t0
        try:
            resp = session.get(API, params=params, timeout=45)
        except requests.RequestException as exc:
            errors.append({"attempt": attempt, "at": now_iso(), "kind": "request_exception",
                           "detail": f"{type(exc).__name__}: {str(exc)[:180]}"})
            time.sleep(BACKOFF[min(attempt - 1, len(BACKOFF) - 1)] + random.uniform(0, 1.5))
            continue
        elapsed = round(time.monotonic() - t0, 2)
        if resp.status_code == 429:
            wait = max(_retry_after_seconds(resp), BACKOFF[min(attempt - 1, len(BACKOFF) - 1)])
            errors.append({"attempt": attempt, "at": now_iso(), "kind": "http_429",
                           "http": 429, "elapsed_s": elapsed, "sleep_s": round(wait, 1)})
            time.sleep(wait + random.uniform(0, 1.5))
            continue
        if resp.status_code >= 500:
            wait = BACKOFF[min(attempt - 1, len(BACKOFF) - 1)]
            errors.append({"attempt": attempt, "at": now_iso(), "kind": "http_5xx",
                           "http": resp.status_code, "elapsed_s": elapsed, "sleep_s": wait})
            time.sleep(wait + random.uniform(0, 1.5))
            continue
        if resp.status_code != 200:
            errors.append({"attempt": attempt, "at": now_iso(), "kind": "http_other",
                           "http": resp.status_code, "elapsed_s": elapsed,
                           "body_head": resp.text[:160]})
            time.sleep(BACKOFF[min(attempt - 1, len(BACKOFF) - 1)])
            continue
        try:
            data = resp.json()
        except Exception as exc:
            errors.append({"attempt": attempt, "at": now_iso(), "kind": "non_json",
                           "http": resp.status_code, "elapsed_s": elapsed,
                           "detail": resp.text[:160].replace("\n", " ")})
            time.sleep(BACKOFF[min(attempt - 1, len(BACKOFF) - 1)] + random.uniform(0, 1.5))
            continue
        if "error" in data:
            code = str(data["error"].get("code", ""))
            retryable = any(code == c or code.startswith(c) for c in RETRYABLE_ERROR_CODES)
            errors.append({"attempt": attempt, "at": now_iso(), "kind": "api_error",
                           "code": code, "info": str(data["error"].get("info", ""))[:180],
                           "elapsed_s": elapsed})
            if retryable:
                time.sleep(BACKOFF[min(attempt - 1, len(BACKOFF) - 1)] + random.uniform(0, 1.5))
                continue
            break
        raw_pages = data.get("query", {}).get("pages", {})
        pages = sorted(raw_pages.values(), key=lambda p: p.get("index", 9999))
        status = "ok"
        break
    else:
        errors.append({"attempt": len(BACKOFF) + 1, "at": now_iso(), "kind": "exhausted"})

    record = {
        "qidx": spec["qidx"],
        "query": spec["query"],
        "category": spec["category"],
        "topic": spec["topic"],
        "status": status,
        "fetched_at": now_iso(),
        "attempts": len(errors) + (1 if status == "ok" else 0),
        "errors": errors,
        "n_pages": len(pages) if pages is not None else 0,
        "pages": pages or [],
    }
    write_json(cache_path, record)
    return record


def stage_search(session: requests.Session, refresh: bool = False) -> None:
    print("[search] starting %d Wikimedia Commons queries" % len(QUERIES))
    all_ok = True
    for spec in QUERIES:
        rec = search_one(session, spec, refresh=refresh)
        if rec["status"] == "ok":
            print("[search] q%02d ok  pages=%3d attempts=%2d  %s" % (
                spec["qidx"], rec["n_pages"], rec["attempts"], spec["query"]))
        else:
            all_ok = False
            codes = Counter(e.get("code") or e.get("kind") for e in rec["errors"])
            print("[search] q%02d FAIL pages=%3d attempts=%2d errors=%s  %s" % (
                spec["qidx"], rec["n_pages"], rec["attempts"], dict(codes), spec["query"]))
    print("[search] done ok=%s" % all_ok)


# --------------------------------------------------------------------------------------
# Dedupe baseline
# --------------------------------------------------------------------------------------
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
BASELINE_EXTRA_MANIFESTS = [
    "data/real_ehs_expansion_r766/manifest.json",
    "data/real_ehs_independent_holdout_r772/manifest.json",
    "data/real_ehs_independent_holdout_r773/manifest.json",
    "data/real_ehs_independent_holdout_r774/manifest.json",
    "data/external_manifest.json",
]


def _collect_sha_from_json(obj, out: set[str]) -> int:
    n = 0
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "sha256" and isinstance(v, str) and re.fullmatch(r"[0-9a-fA-F]{64}", v):
                out.add(v.lower()); n += 1
            elif isinstance(v, (dict, list)):
                n += _collect_sha_from_json(v, out)
    elif isinstance(obj, list):
        for v in obj:
            n += _collect_sha_from_json(v, out)
    return n


def build_baseline() -> dict:
    """sha256 of every existing image under data/ (excluding this pool) + manifest sha256 values."""
    data = ROOT / "data"
    hashes: dict[str, str] = {}
    by_dir: Counter = Counter()
    n_files = 0
    for dp, dn, fn in os.walk(data):
        p = Path(dp)
        rel = p.relative_to(data)
        if rel.parts and rel.parts[0] == "real_ehs_expansion_r775":
            dn[:] = []
            continue
        for f in sorted(fn):
            if Path(f).suffix.lower() not in IMAGE_EXTS:
                continue
            fp = p / f
            try:
                digest = sha256_file(fp)
            except OSError:
                continue
            n_files += 1
            top = rel.parts[0] if rel.parts else "."
            by_dir[top] += 1
            if digest not in hashes:
                hashes[digest] = f"image:{fp.relative_to(ROOT).as_posix()}"
    manifest_hashes: dict[str, set[str]] = {}
    for rel in BASELINE_EXTRA_MANIFESTS:
        fp = ROOT / rel
        if not fp.exists():
            continue
        try:
            obj = json.loads(fp.read_text(encoding="utf-8"))
        except Exception as exc:
            print("[baseline] WARN cannot parse %s: %s" % (rel, exc))
            continue
        found: set[str] = set()
        _collect_sha_from_json(obj, found)
        manifest_hashes[rel] = found
        for h in found:
            if h not in hashes:
                hashes[h] = f"manifest:{rel}"
    # Also read sha256 columns of holdout/r766 CSV manifests explicitly as a belt-and-braces check.
    manifest_csvs = [
        "data/real_ehs_expansion_r766/manifest.csv",
        "data/real_ehs_independent_holdout_r772/manifest.csv",
        "data/real_ehs_independent_holdout_r773/manifest.csv",
        "data/real_ehs_independent_holdout_r774/manifest.csv",
    ]
    for rel in manifest_csvs:
        fp = ROOT / rel
        if not fp.exists():
            continue
        found = set()
        with open(fp, encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                h = (row.get("sha256") or "").strip().lower()
                if re.fullmatch(r"[0-9a-f]{64}", h):
                    found.add(h)
        manifest_hashes[rel] = found
        for h in found:
            if h not in hashes:
                hashes[h] = f"manifest:{rel}"
    summary = {
        "generated_at": now_iso(),
        "data_image_files_hashed": n_files,
        "data_image_files_by_top_dir": dict(sorted(by_dir.items())),
        "extra_manifest_sha256_counts": {k: len(v) for k, v in manifest_hashes.items()},
        "unique_baseline_sha256": len(hashes),
        "excluded_pool_from_walk": "data/real_ehs_expansion_r775",
    }
    write_json(POOL / "baseline_hashes.json", {"summary": summary, "hashes": hashes})
    print("[baseline] files=%d unique_sha=%d manifests=%s" % (
        n_files, len(hashes), summary["extra_manifest_sha256_counts"]))
    return hashes


# --------------------------------------------------------------------------------------
# Screening helpers
# --------------------------------------------------------------------------------------
ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}
EXT_BY_FORMAT = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
MIN_SIDE = 480
MIN_LONG = 800
PREVIEW_DIR = POOL / "staging"
SHEET_DIR = POOL / "review_sheets"
PREVIEW_INDEX = POOL / "preview_index.json"
VISUAL_REVIEW = POOL / "visual_review.json"
SCREENING = POOL / "screening.json"
FAILURES = POOL / "failures.json"

TITLE_BAD_RE = re.compile(
    r"(diagram|drawing|illustration|painting|watercolou?r|sketch|engraving|etching|lithograph|woodcut|"
    r"cartoon|comic|clipart|clip art|logo|\bicon\b|coat of arms|emblem|\bstamp\b|poster|schematic|infographic|"
    r"\bchart\b|\bmap\b|fig(?:ure)?\.?\s*\d|numbered|scheme|DPLA|Wellcome|Smart-Servier|Pearson|\bPSF\b|"
    r"Opfindelsernes|catalog|manual|handbook|textbook|encyclopedia|dictionary|journal|bulletin|volume|vol\.|"
    r"\barchive|manuscript|newspaper|magazine|\bbook\b|history of|\bIA\b|\(IA |18\d\d|19[0-5]\d|Fortepan|\bPSM\b)", re.I)

TITLE_OFFTOPIC_RE = re.compile(
    r"(okonomiyaki|\boden\b|cooking|cuisine|kitchen|küche|\bnaha\b|\bnagoya\b|electric cooker|tabletop burner|"
    r"やきまる|こんろ|コンロ|restaurant|\bmeal\b|hot dog|kochplatte|cu2003|fukui|fresno hot topic|sumburgh|"
    r"meloncolic|picaso|blue money|saphire|aerogelflower|rocket|flame tube|flame arrester|detonation|"
    r"dynamometer|jet engine|jet static|test cell|child at lab|campus\b|complex at|new science building|"
    r"looking e up w grant|stockroom|machine shop|gas chromatograph|mass spectrometer|screenshot)", re.I)

HEAT_CUES = [
    ("bunsen burner", "bunsen burner"), ("bunsen", "bunsen"), ("meker", "meker burner"),
    ("flame", "flame"), ("hot plate", "hot plate"), ("hotplate", "hot plate"),
    ("heating mantle", "heating mantle"), ("topné hnízdo", "heating mantle (cs)"),
    ("alcohol lamp", "alcohol lamp"), ("spirit lamp", "spirit lamp"), ("spirit burner", "spirit burner"),
    ("reflux", "reflux"), ("distill", "distillation"), ("water bath", "water bath"),
    ("waterbath", "water bath"), ("heat", "heating"), ("burning", "burning"), ("boil", "boiling"),
    ("incandesc", "incandescence"), ("tripod", "tripod"), ("flamb", "flammability test"),
    ("flamability", "flammability test"), ("glass-blowing", "glass-blowing"),
]
TEACH_CUES = [
    ("student", "students"), ("pupil", "pupils"), ("undergrad", "undergraduate"), ("class", "class/classroom"),
    ("teaching", "teaching"), ("school", "school"), ("practical", "practical"), ("pipett", "pipetting"),
    ("goggle", "safety goggles"), ("glove", "gloves"), ("lab coat", "lab coat"), ("experiment", "experiment"),
    ("inspecting", "inspecting sample"), ("cooling", "cooling sample"), ("genchem", "GenChem lab"),
    ("turner lab", "Turner Lab"), ("competition", "chemistry competition"),
]


def risk_hint_from_title(title: str, category: str) -> str:
    low = title.lower()
    heat = list(dict.fromkeys(label for key, label in HEAT_CUES if key in low))
    teach = list(dict.fromkeys(label for key, label in TEACH_CUES if key in low))
    parts = []
    if heat:
        parts.append("active_heat:" + "+".join(heat))
    if teach:
        parts.append("teaching/PPE:" + "+".join(teach))
    if not parts:
        parts.append("no explicit heat/teaching cue in title")
    return "; ".join(parts) + " (title-only, visually unverified)"


def classify_license(em: dict) -> tuple[str | None, str | None, str]:
    """Return (normalized license or None, rejection detail, raw short name)."""
    short = strip_html(em.get("LicenseShortName", {}).get("value", ""))
    lic_field = strip_html(em.get("License", {}).get("value", ""))
    raw = short or lic_field
    if not raw:
        return None, "missing_license", ""
    l = raw.lower().replace("_", " ").strip()
    tokens = set(re.split(r"[^a-z0-9]+", l))
    if tokens & {"nc", "nd"}:
        return None, f"nc_or_nd:{raw}", raw
    if l.startswith("cc0") or l in {"cc zero", "cc-zero", "cc0 1.0"}:
        return ("CC0" if short.upper().startswith("CC0") else "CC0"), None, raw
    if "public domain" in l or l.startswith("pd-") or l in {"pd", "pdm", "pdm-owner"}:
        return (short if short else "Public domain"), None, raw
    if re.match(r"^cc[ -]?by(?:[ -]?sa)?(?:[ -]?\d\.\d)?(?:\b|$)", l):
        return (short if short else raw), None, raw
    return None, f"not_open_license:{raw}", raw


def derive_license_url(em: dict, norm_license: str) -> str:
    url = strip_html(em.get("LicenseUrl", {}).get("value", ""))
    if url.startswith("http"):
        return url
    l = norm_license.lower()
    if l.startswith("cc0"):
        return "https://creativecommons.org/publicdomain/zero/1.0/"
    if "public domain" in l or l.startswith("pd"):
        return "https://creativecommons.org/publicdomain/mark/1.0/"
    m = re.match(r"cc[ -]?by(?P<sa>[ -]?sa)?[ -]?(?P<ver>\d\.\d)", l)
    if m:
        return "https://creativecommons.org/licenses/%s/%s/" % (
            "by-sa" if m.group("sa") else "by", m.group("ver"))
    return ""


def normalize_page_url(url: str) -> str:
    from urllib.parse import unquote
    if not url:
        return ""
    u = url.split("?")[0].split("#")[0]
    u = unquote(u).replace(" ", "_").rstrip("/")
    return u.lower()


def load_existing_source_index() -> tuple[dict[str, str], dict[str, str]]:
    """Commons titles / page URLs already present in existing data pools (source-level dedupe).

    Existing thumbnails were downloaded at 500px, ours are 1024px, so byte sha256 alone cannot
    catch the same Commons file at another resolution; title/page identity closes that gap.
    """
    titles: dict[str, str] = {}
    pages: dict[str, str] = {}

    def add(t: str, p: str, src: str) -> None:
        if t:
            titles.setdefault(t, src)
            titles.setdefault(t.lower(), src)
        n = normalize_page_url(p or "")
        if n:
            pages.setdefault(n, src)

    mf = ROOT / "data" / "real_ehs_expansion_r766" / "manifest.json"
    if mf.exists():
        for it in json.loads(mf.read_text(encoding="utf-8")).get("items", []):
            add(it.get("title", ""), it.get("page", ""), "r766_manifest:" + (it.get("pool", "") or "") + ":" + (it.get("file", "") or ""))
    for sub in ("commons_lab_candidates", "commons_lab_incident_candidates", "commons_lab_risk_candidates"):
        for fn in ("metadata.json", "filtered_metadata.json", "curated_metadata.json"):
            fp = ROOT / "reports" / sub / fn
            if not fp.exists():
                continue
            try:
                obj = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            for it in obj.get("items", obj if isinstance(obj, list) else []):
                add(it.get("title", ""), it.get("page", ""), f"{sub}/{fn}:{it.get('file', '')}")
    return titles, pages


def load_search_results() -> list[dict]:
    out = []
    for spec in QUERIES:
        fp = CACHE / f"q{spec['qidx']:02d}_{slugify(spec['query'])}.json"
        if not fp.exists():
            out.append({"qidx": spec["qidx"], "query": spec["query"], "status": "missing", "pages": [], "errors": [], "attempts": 0})
            continue
        try:
            out.append(json.loads(fp.read_text(encoding="utf-8")))
        except Exception as exc:
            out.append({"qidx": spec["qidx"], "query": spec["query"], "status": "unreadable", "pages": [],
                        "errors": [{"kind": "unreadable", "detail": str(exc)}], "attempts": 0})
    return out


def _base_meta(c: dict, ii: dict) -> dict:
    return {
        "title": c["title"], "query": c["query"], "qidx": c["qidx"], "category": c["category"],
        "topic": c["topic"], "primary_query": bool(c["primary"]), "other_queries": c.get("other_queries", []),
        "page_url": ii.get("descriptionurl", ""), "original_url": ii.get("url", ""),
    }


def screen_all() -> dict:
    """Group unique titles across all cached queries and apply pre-download screening."""
    records = load_search_results()
    found: dict[str, dict] = {}
    for rec in records:
        if rec.get("status") != "ok":
            continue
        spec = next(s for s in QUERIES if s["qidx"] == rec["qidx"])
        for page in rec.get("pages", []):
            title = page.get("title", "")
            if not title:
                continue
            if title not in found:
                found[title] = {"title": title, "page": page, "qidx": rec["qidx"], "query": rec["query"],
                                "category": spec["category"], "topic": spec["topic"], "primary": spec["primary"],
                                "other_queries": []}
            if rec["query"] not in found[title]["other_queries"]:
                found[title]["other_queries"].append(rec["query"])

    existing_titles, existing_pages = load_existing_source_index()
    baseline = build_baseline()
    BASELINE_CACHE.clear()
    BASELINE_CACHE.update(baseline)
    eligible: list[dict] = []
    rejected: list[dict] = []
    duplicates: list[dict] = []
    for title, c in found.items():
        page = c["page"]
        ii = (page.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata", {})
        bm = _base_meta(c, ii)
        mime = ii.get("mime", "")
        if mime not in ALLOWED_MIMES:
            rejected.append({**bm, "license": strip_html(em.get("LicenseShortName", {}).get("value", "")),
                             "reason": "mime_not_bitmap_photo", "detail": mime})
            continue
        norm_lic, why, raw_short = classify_license(em)
        if not norm_lic:
            rejected.append({**bm, "license": raw_short, "reason": "license_not_allowed", "detail": why})
            continue
        w, h = int(ii.get("width") or 0), int(ii.get("height") or 0)
        if min(w, h) < MIN_SIDE or max(w, h) < MIN_LONG:
            rejected.append({**bm, "license": norm_lic, "reason": "too_small", "detail": f"{w}x{h}"})
            continue
        if TITLE_BAD_RE.search(title):
            rejected.append({**bm, "license": norm_lic, "reason": "title_illustration_or_archival",
                             "detail": "title pattern (diagram/illustration/archival/book/date)"})
            continue
        if TITLE_OFFTOPIC_RE.search(title):
            rejected.append({**bm, "license": norm_lic, "reason": "off_topic_title",
                             "detail": "title pattern outside lab heat/teaching scope (cooking/art/rocket/building etc.)"})
            continue
        page_norm = normalize_page_url(ii.get("descriptionurl", ""))
        if title in existing_titles or title.lower() in existing_titles or (page_norm and page_norm in existing_pages):
            matched = existing_titles.get(title) or existing_titles.get(title.lower()) or existing_pages.get(page_norm)
            duplicates.append({**bm, "license": norm_lic, "dup_kind": "source_title_or_page_match_existing_pool",
                               "matched_source": matched, "detail": "same Commons file already indexed in an existing data pool (different thumbnail width -> source-level dedupe)"})
            continue
        author = strip_html(em.get("Artist", {}).get("value", "")) or strip_html(em.get("Credit", {}).get("value", ""))
        if not author:
            author = "Unknown/unspecified (no Artist or Credit in Commons extmetadata)"
        credit = strip_html(em.get("Credit", {}).get("value", ""))
        desc = strip_html(em.get("ImageDescription", {}).get("value", ""))
        item = {
            "title": title,
            "query": c["query"],
            "qidx": c["qidx"],
            "category": c["category"],
            "topic": c["topic"],
            "primary_query": bool(c["primary"]),
            "other_queries": c["other_queries"],
            "_search_index": page.get("index", 9999),
            "license": norm_lic,
            "license_raw": raw_short,
            "license_url": derive_license_url(em, norm_lic),
            "author": author,
            "credit": credit,
            "page_url": ii.get("descriptionurl", ""),
            "original_url": ii.get("url", ""),
            "thumb_url": ii.get("thumburl") or ii.get("url", ""),
            "thumb_width": ii.get("thumbwidth"),
            "thumb_height": ii.get("thumbheight"),
            "original_width": w,
            "original_height": h,
            "mime": mime,
            "description": desc[:500],
            "risk_hint_from_title": risk_hint_from_title(title, c["category"]),
        }
        eligible.append(item)

    screening = {
        "generated_at": now_iso(),
        "unique_titles_across_queries": len(found),
        "eligible_before_preview_cap": len(eligible),
        "n_rejected": len(rejected),
        "n_duplicates_source_level": len(duplicates),
        "rejected_by_reason": dict(Counter(r["reason"] for r in rejected)),
        "eligible": eligible,
        "rejected": rejected,
        "duplicates": duplicates,
        "existing_source_index": {"titles": len(existing_titles), "pages": len(existing_pages)},
        "baseline_unique_sha256": len(baseline),
    }
    write_json(SCREENING, screening)
    return screening


def stage_screen() -> None:
    s = screen_all()
    print("[screen] unique_titles=%d eligible=%d rejected=%d source_dups=%d" % (
        s["unique_titles_across_queries"], s["eligible_before_preview_cap"], s["n_rejected"], s["n_duplicates_source_level"]))
    print("[screen] rejected_by_reason=%s" % s["rejected_by_reason"])
    byq = Counter(e["qidx"] for e in s["eligible"])
    for spec in QUERIES:
        print("[screen] q%02d %-5s eligible=%3d %s" % (
            spec["qidx"], "P" if spec["primary"] else "S", byq.get(spec["qidx"], 0), spec["query"]))


# --------------------------------------------------------------------------------------
# Download stage (1024px thumbnails -> staging) and contact sheets for visual review
# --------------------------------------------------------------------------------------
_LAST_DOWNLOAD = [0.0]
# Preview caps per query; tuned to keep the visual-review workload bounded while covering
# primary heat-source queries and the supplementary teaching-scene queries with new hits.
PREVIEW_CAPS = {
    1: 14, 3: 7, 4: 8, 5: 3, 6: 2, 7: 2, 8: 11, 9: 9, 10: 5, 11: 9, 12: 2, 13: 2, 14: 12, 15: 2,
    16: 5, 18: 7, 19: 6, 20: 8, 21: 6, 22: 0,
    23: 8, 24: 8, 25: 7, 26: 7, 27: 7, 28: 8, 29: 8, 30: 7, 31: 7, 32: 8,
}
PREVIEW_DEFAULT_CAP = 5
PREVIEW_MAX_TOTAL = 132


def _priority_key(item: dict) -> tuple:
    """Higher-priority candidates first within a query (search index breaks ties)."""
    title = item["title"].lower()
    high = ["pipett", "goggle", "glove", "lab coat", "student", "pupil", "undergrad", "teaching", "class",
            "genchem", "inspecting", "cooling", "safety form", "competition"]
    specific = ["bunsen", "meker", "flame", "hot plate", "hotplate", "mantle", "topné", "alcohol", "spirit",
                "reflux", "distill", "water bath", "waterbath", "turner lab", "experiment", "practical",
                "apparatus", "condenser"]
    rank = 0
    for k in high:
        if k in title:
            rank -= 2
    for k in specific:
        if k in title:
            rank -= 1
    if "heating" in title or "flamb" in title or "flamability" in title:
        rank -= 1
    return (rank, item.get("_search_index", 9999))


def select_preview_items(screening: dict) -> list[dict]:
    by_q: dict[int, list[dict]] = defaultdict(list)
    for it in screening["eligible"]:
        by_q[it["qidx"]].append(it)
    selected: list[dict] = []
    for spec in QUERIES:
        q = spec["qidx"]
        items = sorted(by_q.get(q, []), key=_priority_key)
        cap = PREVIEW_CAPS.get(q, PREVIEW_DEFAULT_CAP)
        selected.extend(items[:cap])
    # preserve global ordering: primary qidx asc then supplementary qidx asc
    selected.sort(key=lambda it: (it["qidx"], it.get("_search_index", 9999)))
    return selected[:PREVIEW_MAX_TOTAL]


def download_binary(session: requests.Session, url: str, timeout: int = 35) -> tuple[bytes | None, dict]:
    info = {"url": url, "status": None, "content_type": None, "attempts": 0, "errors": []}
    if not url:
        info["errors"].append({"kind": "empty_url"})
        return None, info
    timeouts = 0
    for attempt in range(1, 7):
        info["attempts"] = attempt
        wait = MIN_DOWNLOAD_INTERVAL - (time.monotonic() - _LAST_DOWNLOAD[0])
        if wait > 0:
            time.sleep(wait)
        _LAST_DOWNLOAD[0] = time.monotonic()
        try:
            resp = session.get(url, timeout=timeout, headers={
                "Accept": "image/jpeg,image/png;q=0.9,image/webp;q=0.8,*/*;q=0.5",
                "Referer": "https://commons.wikimedia.org/",
            })
        except requests.RequestException as exc:
            info["errors"].append({"attempt": attempt, "kind": "request_exception", "detail": f"{type(exc).__name__}: {str(exc)[:160]}"})
            if isinstance(exc, requests.Timeout):
                timeouts += 1
                if timeouts >= 2:
                    info["errors"].append({"kind": "fail_fast_after_timeouts"})
                    return None, info
            time.sleep(min(3 * attempt, 10))
            continue
        info["status"] = resp.status_code
        info["content_type"] = resp.headers.get("Content-Type", "").split(";")[0].strip()
        if resp.status_code == 429:
            ra = _retry_after_seconds(resp)
            info["errors"].append({"attempt": attempt, "kind": "http_429", "sleep_s": max(ra, 3 * attempt)})
            time.sleep(min(max(ra, 3 * attempt), 20) + random.uniform(0, 1))
            continue
        if resp.status_code >= 500 or resp.status_code in (408,):
            info["errors"].append({"attempt": attempt, "kind": f"http_{resp.status_code}"})
            time.sleep(min(3 * attempt, 12))
            continue
        if resp.status_code != 200:
            info["errors"].append({"attempt": attempt, "kind": f"http_{resp.status_code}"})
            return None, info
        data = resp.content
        if len(data) < 1000:
            info["errors"].append({"attempt": attempt, "kind": "tiny_body", "bytes": len(data)})
            return None, info
        if len(data) > MAX_DOWNLOAD_BYTES:
            info["errors"].append({"attempt": attempt, "kind": "too_large", "bytes": len(data)})
            return None, info
        if not info["content_type"].startswith("image/"):
            info["errors"].append({"attempt": attempt, "kind": "non_image_content_type", "content_type": info["content_type"]})
            return None, info
        return data, info
    return None, info


def validate_image(data: bytes) -> tuple[dict | None, str | None]:
    from PIL import Image as _Image
    try:
        im = _Image.open(io.BytesIO(data))
        im.verify()
        im2 = _Image.open(io.BytesIO(data))
        fmt = (im2.format or "").upper()
        w, h = im2.size
        im2.load()
    except Exception as exc:
        return None, f"pil_invalid:{type(exc).__name__}:{str(exc)[:120]}"
    if fmt not in EXT_BY_FORMAT:
        return None, f"unsupported_format:{fmt}"
    return {"format": fmt, "width": w, "height": h, "ext": EXT_BY_FORMAT[fmt]}, None


def thumb_download_url(item: dict) -> str:
    """Prefer the 1280px bucket on thumb.wikimedia.org.

    For files whose original is smaller than the requested width the API returns the original
    upload.wikimedia.org URL directly; that host aggressively rate-limits scripted clients (429).
    The standard 1280px thumbnail on thumb.wikimedia.org is the same image, served fast.
    """
    from urllib.parse import urlsplit, urlunsplit
    u = (item.get("thumb_url") or item.get("original_url") or "").split("?")[0]
    if not u:
        return u
    parts = urlsplit(u)
    path = parts.path
    if "/wikipedia/commons/thumb/" in path:
        return urlunsplit(("https", "thumb.wikimedia.org", path, "", ""))
    m = re.match(r"^/wikipedia/commons/([0-9a-fA-F])/([0-9a-fA-F]{2})/(.+)$", path)
    if m and parts.netloc.endswith("wikimedia.org") and m.group(3).lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        a, b, name = m.groups()
        return f"https://thumb.wikimedia.org/wikipedia/commons/thumb/{a}/{b}/{name}/1280px-{name}"
    return u


def stage_download(session: requests.Session) -> None:
    screening = screen_all()
    items_by_title = {it["title"]: it for it in screening["eligible"]}
    existing: dict[str, dict] = {}
    if PREVIEW_INDEX.exists():
        try:
            existing = {it["title"]: it for it in json.loads(PREVIEW_INDEX.read_text(encoding="utf-8")).get("items", [])}
        except Exception:
            existing = {}
    # keep previously previewed items eligible (even if caps changed) + capped new selection
    plan_titles: list[str] = []
    for title, it in existing.items():
        if title in items_by_title:
            plan_titles.append(title)
    for it in select_preview_items(screening):
        if it["title"] not in plan_titles:
            plan_titles.append(it["title"])
    plan_titles = sorted(set(plan_titles), key=lambda t: (items_by_title[t]["qidx"], items_by_title[t].get("_search_index", 9999)))

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    failures: list[dict] = []
    next_ord = 1
    for it in existing.values():
        m = re.match(r"p(\d+)\.", Path(it.get("staged_file", "")).name)
        if m:
            next_ord = max(next_ord, int(m.group(1)) + 1)

    preview_items: list[dict] = []
    downloaded = 0
    for title in plan_titles:
        it = items_by_title[title]
        prev = existing.get(title)
        if prev and (ROOT / prev.get("staged_file", "")).exists() and prev.get("staged_sha256"):
            preview_items.append(prev)
            continue
        url = thumb_download_url(it)
        data, dinfo = download_binary(session, url)
        if data is None:
            failures.append({"stage": "download", "title": title, "query": it["query"], "url": url,
                             "reason": "download_failed", "detail": json.dumps(dinfo, ensure_ascii=False)})
            continue
        # drop utm query for a stable downloaded_url record (same resource; keep path)
        clean_url = url
        vinfo, verr = validate_image(data)
        if verr:
            failures.append({"stage": "validate", "title": title, "query": it["query"], "url": url,
                             "reason": verr, "bytes": len(data)})
            continue
        sha = sha256_bytes(data)
        if sha in BASELINE_CACHE:
            # exact byte duplicate of an existing pool image (unexpected at 1024px, but checked)
            it_dup = {"stage": "sha256", "title": title, "query": it["query"], "sha256": sha,
                      "matched": BASELINE_CACHE[sha]}
            failures.append({"stage": "dedupe_exact", "title": title, "reason": "sha256_duplicate_existing_pool", "sha256": sha, "matched": BASELINE_CACHE[sha], "url": url})
            continue
        ordinal = next_ord
        next_ord += 1
        filename = f"p{ordinal:03d}{vinfo['ext']}"
        dest = PREVIEW_DIR / filename
        dest.write_bytes(data)
        entry = {**{k: v for k, v in it.items() if not k.startswith("_")},
                 "preview_id": f"P{ordinal:03d}", "staged_file": dest.relative_to(ROOT).as_posix(),
                 "staged_sha256": sha, "staged_bytes": len(data), "downloaded_url": clean_url,
                 "width": vinfo["width"], "height": vinfo["height"], "image_format": vinfo["format"],
                 "download_attempts": dinfo["attempts"], "downloaded_at": now_iso()}
        preview_items.append(entry)
        downloaded += 1
        if downloaded % 10 == 0:
            write_json(PREVIEW_INDEX, {"schema": "r775-heat-preview-v1", "updated_at": now_iso(), "n": len(preview_items), "items": preview_items})
            write_json(FAILURES, {"updated_at": now_iso(), "download_failures": failures})
            print("[download] ... %d previewed (%d new)" % (len(preview_items), downloaded))

    preview_items.sort(key=lambda x: x.get("preview_id", ""))
    write_json(PREVIEW_INDEX, {"schema": "r775-heat-preview-v1", "updated_at": now_iso(), "n": len(preview_items), "items": preview_items})
    write_json(FAILURES, {"updated_at": now_iso(), "download_failures": failures})
    print("[download] done previewed=%d new=%d failed=%d" % (len(preview_items), downloaded, len(failures)))


def stage_sheets() -> None:
    from PIL import Image as PILImage, ImageDraw, ImageFont
    if not PREVIEW_INDEX.exists():
        print("[sheets] no preview index; run --stage download first")
        return
    items = json.loads(PREVIEW_INDEX.read_text(encoding="utf-8")).get("items", [])
    SHEET_DIR.mkdir(parents=True, exist_ok=True)
    for old in SHEET_DIR.glob("sheet_*.jpg"):
        old.unlink()
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
        font_small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 12)
    except Exception:
        font = ImageFont.load_default()
        font_small = font
    cols, rows = 4, 3
    cw, ch = 380, 300
    lh = 46
    for b, start in enumerate(range(0, len(items), cols * rows), 1):
        subset = items[start:start + cols * rows]
        sheet = PILImage.new("RGB", (cw * cols, (ch + lh) * rows), "#111827")
        draw = ImageDraw.Draw(sheet)
        for pos, it in enumerate(subset):
            x = (pos % cols) * cw
            y = (pos // cols) * (ch + lh)
            try:
                im = PILImage.open(ROOT / it["staged_file"]).convert("RGB")
                im.thumbnail((cw - 8, ch - 8))
                sheet.paste(im, (x + (cw - im.width) // 2, y + (ch - im.height) // 2))
            except Exception:
                draw.rectangle((x + 4, y + 4, x + cw - 4, y + ch - 4), outline="#ef4444")
                draw.text((x + 12, y + 12), "LOAD ERROR", font=font, fill="#ef4444")
            draw.rectangle((x, y + ch, x + cw, y + ch + lh), fill="#030712")
            draw.text((x + 5, y + ch + 2), f"{it.get('preview_id','?')} | q{it.get('qidx',0):02d} | {it.get('license','')[:18]} | {it.get('width')}x{it.get('height')}", font=font, fill="#fbbf24")
            t = it.get("title", "")
            t = t[5:] if t.startswith("File:") else t
            draw.text((x + 5, y + ch + 23), t[:52], font=font_small, fill="#e5e7eb")
            if len(t) > 52:
                draw.text((x + 5, y + ch + 37), t[52:100], font=font_small, fill="#9ca3af")
        out = SHEET_DIR / f"sheet_{b:02d}.jpg"
        sheet.save(out, quality=84)
    print("[sheets] wrote %d sheets for %d preview items -> %s" % (len(list(SHEET_DIR.glob("sheet_*.jpg"))), len(items), SHEET_DIR))


# --------------------------------------------------------------------------------------
# Stage 3: apply visual review -> final images extheat_001... + manifests + logs
# --------------------------------------------------------------------------------------
REQUIRED_FIELDS = [
    "id", "title", "query", "license", "license_url", "author", "page_url", "original_url",
    "downloaded_url", "width", "height", "sha256", "bytes", "local_path", "risk_hint_from_title", "image_kind",
]
EXTRA_FIELDS = [
    "category", "topic", "primary_query", "other_queries", "qidx", "original_width", "original_height",
    "mime", "license_raw", "description", "credit", "review_note", "review_status",
]


def stage_assemble() -> None:
    global BASELINE_CACHE
    screening = json.loads(SCREENING.read_text(encoding="utf-8")) if SCREENING.exists() else screen_all()
    baseline = build_baseline()
    BASELINE_CACHE = baseline
    pinfo = json.loads(PREVIEW_INDEX.read_text(encoding="utf-8")) if PREVIEW_INDEX.exists() else {"items": []}
    preview_items = pinfo.get("items", [])
    review = json.loads(VISUAL_REVIEW.read_text(encoding="utf-8")) if VISUAL_REVIEW.exists() else {"decisions": {}}
    decisions = review.get("decisions", {})
    failures = json.loads(FAILURES.read_text(encoding="utf-8")) if FAILURES.exists() else {"download_failures": []}
    download_failures = failures.get("download_failures", [])

    rejected_rows: list[dict] = []
    # screening-stage rejections
    for r in screening.get("rejected", []):
        rejected_rows.append({"stage": "screening", "title": r["title"], "query": r["query"], "qidx": r.get("qidx", ""),
                              "category": r.get("category", ""), "license": r.get("license", ""),
                              "reason": r["reason"], "detail": r.get("detail", "")})
    for r in screening.get("duplicates", []):
        rejected_rows.append({"stage": "dedupe_source", "title": r["title"], "query": r["query"], "qidx": r.get("qidx", ""),
                              "category": r.get("category", ""), "license": r.get("license", ""),
                              "reason": "source_duplicate_existing_pool", "detail": r.get("matched_source", "")})
    duplicates_rows: list[dict] = []
    for r in screening.get("duplicates", []):
        duplicates_rows.append({"title": r["title"], "query": r["query"], "qidx": r.get("qidx", ""),
                                "dup_kind": r["dup_kind"], "matched_source": r.get("matched_source", ""),
                                "sha256": "", "detail": r.get("detail", "")})

    accepted: list[dict] = []
    seen_final_sha: dict[str, str] = {}
    for it in preview_items:
        title = it["title"]
        dec = decisions.get(title)
        if dec is None:
            rejected_rows.append({"stage": "visual_review", "title": title, "query": it["query"], "qidx": it.get("qidx", ""),
                                  "category": it.get("category", ""), "license": it.get("license", ""),
                                  "reason": "not_visually_reviewed", "detail": ""})
            continue
        if dec.get("decision") == "reject":
            rejected_rows.append({"stage": "visual_review", "title": title, "query": it["query"], "qidx": it.get("qidx", ""),
                                  "category": it.get("category", ""), "license": it.get("license", ""),
                                  "reason": "visual_review_reject:" + (dec.get("reject_class") or dec.get("image_kind") or "unsuitable"),
                                  "detail": dec.get("note", "")})
            continue
        if dec.get("decision") != "keep":
            rejected_rows.append({"stage": "visual_review", "title": title, "query": it["query"], "qidx": it.get("qidx", ""),
                                  "category": it.get("category", ""), "license": it.get("license", ""),
                                  "reason": "visual_review_decision_invalid", "detail": str(dec.get("decision"))})
            continue
        staged = ROOT / it.get("staged_file", "")
        if not staged.exists():
            rejected_rows.append({"stage": "assemble", "title": title, "query": it["query"], "qidx": it.get("qidx", ""),
                                  "category": it.get("category", ""), "license": it.get("license", ""),
                                  "reason": "staged_file_missing", "detail": it.get("staged_file", "")})
            continue
        data = staged.read_bytes()
        sha = sha256_bytes(data)
        if sha != it.get("staged_sha256"):
            rejected_rows.append({"stage": "assemble", "title": title, "query": it["query"], "qidx": it.get("qidx", ""),
                                  "category": it.get("category", ""), "license": it.get("license", ""),
                                  "reason": "staged_sha_mismatch", "detail": f"{sha} != {it.get('staged_sha256')}"})
            continue
        if sha in baseline:
            duplicates_rows.append({"title": title, "query": it["query"], "qidx": it.get("qidx", ""),
                                    "dup_kind": "exact_sha256_existing_pool", "matched_source": baseline[sha], "sha256": sha,
                                    "detail": "byte-identical to existing data image"})
            rejected_rows.append({"stage": "dedupe_sha256", "title": title, "query": it["query"], "qidx": it.get("qidx", ""),
                                  "category": it.get("category", ""), "license": it.get("license", ""),
                                  "reason": "sha256_duplicate_existing_pool", "detail": baseline[sha]})
            continue
        if sha in seen_final_sha:
            duplicates_rows.append({"title": title, "query": it["query"], "qidx": it.get("qidx", ""),
                                    "dup_kind": "within_pool_sha256", "matched_source": seen_final_sha[sha], "sha256": sha, "detail": ""})
            continue
        vinfo, verr = validate_image(data)
        if verr:
            rejected_rows.append({"stage": "assemble", "title": title, "query": it["query"], "qidx": it.get("qidx", ""),
                                  "category": it.get("category", ""), "license": it.get("license", ""),
                                  "reason": "validation_failed", "detail": verr})
            continue
        seen_final_sha[sha] = title
        accepted.append({**it, "sha256": sha, "bytes": len(data), "width": vinfo["width"], "height": vinfo["height"],
                         "ext": vinfo["ext"], "image_kind_reviewed": dec.get("image_kind", "uncertain"),
                         "review_note": dec.get("note", ""), "raw_bytes_path": staged})

    # deterministic final order: primary queries first (qidx asc), then supplementary; within query search index.
    accepted.sort(key=lambda x: (0 if x.get("primary_query") else 1, x.get("qidx", 99), x.get("_search_index", 9999), x["title"]))
    if len(accepted) > 50:
        for x in accepted[50:]:
            rejected_rows.append({"stage": "quota", "title": x["title"], "query": x["query"], "qidx": x.get("qidx", ""),
                                  "category": x.get("category", ""), "license": x.get("license", ""),
                                  "reason": "quota_cap_50", "detail": "kept out to respect 35-50 target"})
        accepted = accepted[:50]

    # rebuild images dir (only extheat_* inside this pool)
    IMAGES.mkdir(parents=True, exist_ok=True)
    for old in IMAGES.glob("extheat_*"):
        old.unlink()
    final_items: list[dict] = []
    for n, x in enumerate(accepted, 1):
        ext = x["ext"]
        dest = IMAGES / f"extheat_{n:03d}{ext}"
        dest.write_bytes(x["raw_bytes_path"].read_bytes())
        # verify copy
        assert sha256_file(dest) == x["sha256"]
        item = {
            "id": f"extheat_{n:03d}",
            "title": x["title"],
            "query": x["query"],
            "license": x["license"],
            "license_url": x.get("license_url", ""),
            "author": x.get("author") or "Unknown/unspecified (no Artist or Credit in Commons extmetadata)",
            "page_url": x.get("page_url", ""),
            "original_url": x.get("original_url", ""),
            "downloaded_url": x.get("downloaded_url", ""),
            "width": x["width"],
            "height": x["height"],
            "sha256": x["sha256"],
            "bytes": x["bytes"],
            "local_path": dest.relative_to(ROOT).as_posix(),
            "risk_hint_from_title": x.get("risk_hint_from_title", ""),
            "image_kind": x["image_kind_reviewed"],
            "category": x.get("category", ""),
            "topic": x.get("topic", ""),
            "primary_query": bool(x.get("primary_query")),
            "other_queries": x.get("other_queries", []),
            "qidx": x.get("qidx", ""),
            "original_width": x.get("original_width", ""),
            "original_height": x.get("original_height", ""),
            "mime": x.get("mime", ""),
            "license_raw": x.get("license_raw", ""),
            "description": x.get("description", ""),
            "credit": x.get("credit", ""),
            "review_note": x.get("review_note", ""),
            "review_status": "provisional_visual_pass_by_scout",
        }
        final_items.append(item)

    # persist artifacts
    write_csv(POOL / "manifest.csv", final_items, fieldnames=REQUIRED_FIELDS + EXTRA_FIELDS)
    kinds = Counter(it["image_kind"] for it in final_items)
    licenses = Counter(it["license"] for it in final_items)
    cats = Counter(it["category"] for it in final_items)
    manifest = {
        "schema": "real-ehs-expansion-r775-heat-v1",
        "generated_at": now_iso(),
        "n": len(final_items),
        "source": "Wikimedia Commons API (generator=search, gsrnamespace=6, gsrlimit=50, iiprop=url|size|mime|extmetadata, iiurlwidth=1024)",
        "candidate_status": "open-license candidates only; provisional title+visual pass; NOT gold, NOT accepted, no risk labels; Kimi screen + multi-model consensus still required",
        "note": "Files are 1024px-class Wikimedia thumbnails downloaded for internal review. Do not publish/redistribute originals; attribution/license terms must be honored per item. Not training-ready and not an independent test set.",
        "counts": {"total": len(final_items), "by_image_kind": dict(kinds), "by_license": dict(licenses), "by_category": dict(cats)},
        "fields": {k: "required" for k in REQUIRED_FIELDS} | {k: "extra" for k in EXTRA_FIELDS},
        "items": final_items,
    }
    write_json(POOL / "manifest.json", manifest)
    write_csv(POOL / "rejected.csv", rejected_rows, fieldnames=["stage", "title", "query", "qidx", "category", "license", "reason", "detail"])
    write_json(POOL / "rejected.json", {"generated_at": now_iso(), "n": len(rejected_rows), "items": rejected_rows})
    write_csv(POOL / "duplicates.csv", duplicates_rows, fieldnames=["title", "query", "qidx", "dup_kind", "matched_source", "sha256", "detail"])
    write_json(POOL / "duplicates.json", {"generated_at": now_iso(), "n": len(duplicates_rows), "items": duplicates_rows})
    write_json(POOL / "failed_downloads.json", {"generated_at": now_iso(), "items": download_failures})
    vr_rows = []
    for it in preview_items:
        dec = decisions.get(it["title"], {})
        vr_rows.append({"preview_id": it.get("preview_id", ""), "title": it["title"], "query": it["query"],
                        "qidx": it.get("qidx", ""), "decision": dec.get("decision", "unreviewed"),
                        "reject_class": dec.get("reject_class", ""), "image_kind": dec.get("image_kind", ""),
                        "note": dec.get("note", "")})
    write_csv(POOL / "visual_review.csv", vr_rows, fieldnames=["preview_id", "title", "query", "qidx", "decision", "reject_class", "image_kind", "note"])
    print("[assemble] final=%d kinds=%s licenses=%s categories=%s rejected_rows=%d duplicates=%d download_failures=%d" % (
        len(final_items), dict(kinds), dict(licenses), dict(cats), len(rejected_rows), len(duplicates_rows), len(download_failures)))


# --------------------------------------------------------------------------------------
# Stage 4: fusion report (.json + .md)
# --------------------------------------------------------------------------------------
def build_report() -> dict:
    manifest = json.loads((POOL / "manifest.json").read_text(encoding="utf-8"))
    items = manifest["items"]
    screening = json.loads(SCREENING.read_text(encoding="utf-8")) if SCREENING.exists() else {"rejected": [], "duplicates": [], "eligible": []}
    rejected = json.loads((POOL / "rejected.json").read_text(encoding="utf-8")).get("items", []) if (POOL / "rejected.json").exists() else []
    duplicates = json.loads((POOL / "duplicates.json").read_text(encoding="utf-8")).get("items", []) if (POOL / "duplicates.json").exists() else []
    failures = json.loads((POOL / "failed_downloads.json").read_text(encoding="utf-8")).get("items", []) if (POOL / "failed_downloads.json").exists() else []
    baseline = json.loads((POOL / "baseline_hashes.json").read_text(encoding="utf-8")) if (POOL / "baseline_hashes.json").exists() else {"summary": {}, "hashes": {}}
    visual_review = json.loads(VISUAL_REVIEW.read_text(encoding="utf-8")) if VISUAL_REVIEW.exists() else {"decisions": {}}
    preview_items = json.loads(PREVIEW_INDEX.read_text(encoding="utf-8")).get("items", []) if PREVIEW_INDEX.exists() else []

    # search health from caches
    recs = load_search_results()
    health = {"queries_in_spec": len(QUERIES), "queries_ok": 0, "queries_failed": [], "total_attempts": 0,
              "busy_retry_events": 0, "http_429_retry_events": 0, "other_retry_events": 0,
              "queries_with_retries": [], "pages_returned": 0}
    query_stats = {}
    eligible_by_q = Counter(e["qidx"] for e in screening.get("eligible", []))
    preview_by_q = Counter(p["qidx"] for p in preview_items)
    delivered_by_q = Counter(it["qidx"] for it in items)
    for spec in QUERIES:
        rec = next((r for r in recs if r.get("qidx") == spec["qidx"]), None)
        errs = rec.get("errors", []) if rec else []
        busy = sum(1 for e in errs if e.get("code") == "cirrussearch-too-busy-error")
        r429 = sum(1 for e in errs if e.get("kind") == "http_429")
        other = len(errs) - busy - r429
        health["total_attempts"] += rec.get("attempts", 0) if rec else 0
        health["pages_returned"] += len(rec.get("pages", [])) if rec else 0
        if rec and rec.get("status") == "ok":
            health["queries_ok"] += 1
        else:
            health["queries_failed"].append(spec["query"])
        health["busy_retry_events"] += busy
        health["http_429_retry_events"] += r429
        health["other_retry_events"] += max(0, other)
        if errs:
            health["queries_with_retries"].append({"qidx": spec["qidx"], "query": spec["query"], "attempts": rec.get("attempts", 0), "errors": [e.get("code") or e.get("kind") for e in errs]})
        n_elig = eligible_by_q.get(spec["qidx"], 0)
        n_prev = preview_by_q.get(spec["qidx"], 0)
        n_deliv = delivered_by_q.get(spec["qidx"], 0)
        query_stats[spec["query"]] = {"qidx": spec["qidx"], "category": spec["category"], "topic": spec["topic"],
                                      "primary": bool(spec["primary"]), "status": rec.get("status") if rec else "missing",
                                      "pages_returned": len(rec.get("pages", [])) if rec else 0,
                                      "attempts": rec.get("attempts", 0) if rec else 0,
                                      "eligible_after_screening": n_elig, "previewed": n_prev, "delivered": n_deliv}

    kinds = Counter(it["image_kind"] for it in items)
    real_count = kinds.get("real_photo", 0)
    cats = Counter(it["category"] for it in items)
    licenses = Counter(it["license"] for it in items)
    types = Counter()
    for it in items:
        l = it["license"].lower()
        if l.startswith("cc0"):
            types["CC0"] += 1
        elif "public domain" in l or l.startswith("pd"):
            types["Public domain"] += 1
        elif "by-sa" in l:
            types["CC BY-SA"] += 1
        elif "by" in l:
            types["CC BY"] += 1
        else:
            types["other"] += 1
    rej_reason = Counter(r["reason"] for r in rejected)
    dup_kind = Counter(d["dup_kind"] for d in duplicates)
    delivered_titles = {it["title"] for it in items}
    source_rejected = [r for r in rejected if r["stage"] == "screening"]
    review_rejected = [r for r in rejected if r["stage"] == "visual_review"]
    dec_map = visual_review.get("decisions", {})
    preview_id_by_title = {p["title"]: p.get("preview_id", "") for p in preview_items}
    vrej_by_class = Counter(d.get("reject_class", "unspecified") for d in dec_map.values() if d.get("decision") == "reject")
    vrej_examples = {}
    for cls in ("product", "illustration", "near_duplicate", "off_topic_or_not_relevant"):
        vrej_examples[cls] = [
            {"preview_id": preview_id_by_title.get(t, ""), "title": t, "note": d.get("note", "")}
            for t, d in dec_map.items() if d.get("decision") == "reject" and d.get("reject_class") == cls
        ][:25]

    report = {
        "schema": "real-ehs-expansion-r775-heat-report-v1",
        "task": "task-196 / r775-B (ext-scout-heat-r775)",
        "generated_at": now_iso(),
        "status": "candidates_collected_pending_screening",
        "target": {"min_real_photos": 35, "max_total": 50, "reached": real_count >= 35},
        "delivered": {
            "manifest_total": len(items),
            "real_photo": real_count,
            "by_image_kind": dict(kinds),
            "by_category": dict(cats),
            "by_license": dict(licenses),
            "by_license_family": dict(types),
            "all_licenses_open": all(it["license"] for it in items),
        },
        "source": {
            "api": API,
            "params": {"generator": "search", "gsrnamespace": 6, "gsrlimit": SEARCH_LIMIT, "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1024},
            "user_agent": UA,
            "pacing": {"min_api_interval_s": MIN_API_INTERVAL, "min_download_interval_s": MIN_DOWNLOAD_INTERVAL, "backoff_s": BACKOFF},
            "primary_queries": [q["query"] for q in QUERIES if q["primary"]],
            "supplementary_queries": [q["query"] for q in QUERIES if not q["primary"]],
            "supplementary_note": "Primary 15 queries are exactly the task brief. Supplementary same-topic queries were added only after primary hits were sparse/off-topic for lit Bunsen, reflux, flame test, alcohol/spirit burner and real student hands-on scenes; results are reported separately by primary/supplementary.",
        },
        "search_health": health,
        "counts_by_query": query_stats,
        "counts_by_category": dict(cats),
        "counts_by_license": dict(licenses),
        "counts_by_license_family": dict(types),
        "counts_by_image_kind": dict(kinds),
        "counts_by_topic": dict(Counter(it.get("topic", "") for it in items)),
        "dedupe": {
            "baseline": baseline.get("summary", {}),
            "baseline_unique_sha256": len(baseline.get("hashes", {})),
            "source_title_page_duplicates_skipped": sum(1 for d in duplicates if d["dup_kind"] == "source_title_or_page_match_existing_pool"),
            "exact_sha256_duplicates_skipped": sum(1 for d in duplicates if d["dup_kind"] in ("exact_sha256_existing_pool", "within_pool_sha256")),
            "duplicates_by_kind": dict(dup_kind),
            "duplicate_examples": [d["title"] for d in duplicates if d["dup_kind"] == "source_title_or_page_match_existing_pool"][:20],
        },
        "screening": {
            "unique_titles_across_queries": screening.get("unique_titles_across_queries"),
            "eligible_before_preview_cap": screening.get("eligible_before_preview_cap"),
            "preview_downloaded": len(preview_items),
            "eligible_not_previewed": max(0, (screening.get("eligible_before_preview_cap") or 0) - len([p for p in preview_items if p["title"] in {e["title"] for e in screening.get("eligible", [])}])),
            "rejected_total_rows": len(rejected),
            "rejected_by_reason": dict(rej_reason),
            "screening_rejected_by_reason": dict(Counter(r["reason"] for r in source_rejected)),
            "visual_review": {"previewed": len(preview_items), "reviewed": len(visual_review.get("decisions", {})),
                              "kept": sum(1 for d in visual_review.get("decisions", {}).values() if d.get("decision") == "keep"),
                              "rejected": sum(1 for d in visual_review.get("decisions", {}).values() if d.get("decision") == "reject"),
                              "keep_by_image_kind": dict(Counter(d.get("image_kind", "?") for d in visual_review.get("decisions", {}).values() if d.get("decision") == "keep")),
                              "reject_by_class": dict(vrej_by_class),
                              "product_or_illustration_examples": vrej_examples.get("product", [])[:8] + vrej_examples.get("illustration", [])[:8],
                              "near_duplicate_examples": vrej_examples.get("near_duplicate", [])[:8],
                              "reviewer": visual_review.get("reviewer", ""), "reviewed_at": visual_review.get("reviewed_at", ""),
                              "method": visual_review.get("method", "")},
            "download_failures": len(failures),
            "download_failure_examples": [{"title": f.get("title", ""), "reason": f.get("reason", "")} for f in failures[:10]],
        },
        "manual_notes": visual_review.get("summary_notes", []),
        "limitations": [
            "候选（candidates）而非金标：没有风险标签，未经 Kimi 视觉复核与多模型共识，不构成验收，不可当训练金标/独立测试集。",
            "image_kind 由 scout 对 contact sheet 的一次轻量人工目检给出（provisional），可能存在误判；risk_hint_from_title 仅是标题关键词提示，不是视觉事实。",
            "部分热源候选是仪器/装置特写而非‘起火/加热中’的动作场景；是否属于‘活性热源’需 Kimi/共识按统一标准判定。",
            "补充了同主题检索（见 supplementary_queries）；primary 15 条查询已按原样执行，但 lit Bunsen burner、reflux apparatus laboratory、flame test laboratory、alcohol lamp laboratory、spirit burner laboratory 原始命中大量 PDF/插画/无关物，有效真实照片主要来自补充检索与少数主查询。",
            "去重同时做 sha256（字节级，对全部 data/ 现有图像 + r766 manifest + r772-774 holdout manifest）与同源 title/page 去重：旧池缩略图多为 500px、本池为 1024px 级缩略图，字节哈希无法捕获同源不同分辨率，故同源命中也计为 dup 并记录。",
            "下载的是 Wikimedia 1024px 级缩略图（API 返回的 thumburl，部分桶为 1280px），不是原图；本地保留仅作内部候选审查，不得公开再分发原图，使用须逐项遵守署名/许可。",
            "所有候选仅 CC0 / Public domain / CC BY / CC BY-SA；已拒绝 NC/ND/unknown/No restrictions/FAL 等。许可信息取自 Commons extmetadata，未逐项打开许可模板核验，正式使用前需复核。",
            "未做 CLIP/去重感知哈希或内容重复近邻检测；同源去重以 title/page 精确匹配现有池 manifest/metadata。",
            "补充查询 q31 `lab coat safety goggles` 一次失败（API 错误 urlparamnormal，重试 3 次后放弃）；15/15 主查询与其余 16/17 补充查询成功，该失败不影响交付量。",
            "`risk_hint_from_title` 对标题未含热源关键词的候选（如 A lab apparatus、Wiki2103975 等）会写 no explicit cue；这是字段命名所限（只读标题），不代表图像无热源，最终以 Kimi 视觉证据为准。",
        ],
        "files": {
            "manifest_csv": "data/real_ehs_expansion_r775/heat/manifest.csv",
            "manifest_json": "data/real_ehs_expansion_r775/heat/manifest.json",
            "images_dir": "data/real_ehs_expansion_r775/heat/images/",
            "rejected_csv": "data/real_ehs_expansion_r775/heat/rejected.csv",
            "duplicates_csv": "data/real_ehs_expansion_r775/heat/duplicates.csv",
            "preview_index": "data/real_ehs_expansion_r775/heat/preview_index.json",
            "visual_review": "data/real_ehs_expansion_r775/heat/visual_review.json",
            "visual_review_csv": "data/real_ehs_expansion_r775/heat/visual_review.csv",
            "screening": "data/real_ehs_expansion_r775/heat/screening.json",
            "baseline_hashes": "data/real_ehs_expansion_r775/heat/baseline_hashes.json",
            "search_cache": "data/real_ehs_expansion_r775/heat/search_cache/",
            "review_sheets": "data/real_ehs_expansion_r775/heat/review_sheets/",
            "script": "scripts/scout_expansion_r775_heat.py",
            "report_json": "reports/fusion/real_ehs_expansion_r775_heat.json",
            "report_md": "reports/fusion/real_ehs_expansion_r775_heat.md",
        },
    }
    return report


def stage_report() -> None:
    rep = build_report()
    write_json(REPORT_BASE.with_suffix(".json"), rep)
    d = rep["delivered"]
    lines = []
    lines.append("# r775-B 外部采集报告：活性热源 + 真实教学实验室动手场景（Wikimedia Commons 开放许可候选）")
    lines.append("")
    lines.append("- **任务**：task-196（ext-scout-heat-r775）；生成时间：%s（Asia/Shanghai）" % rep["generated_at"])
    lines.append("- **状态**：candidates only，待 Kimi 视觉复核 + 多模型共识；**不是 gold、不是验收、未打风险标签**。")
    lines.append("- **交付量**：manifest **%d** 张（目标 35–50 张真实照片）；其中 `image_kind=real_photo` **%d** 张 → **%s**" % (
        d["manifest_total"], d["real_photo"], "达到 35–50 真实照片目标" if d["real_photo"] >= 35 else "未达 35 张真实照片目标"))
    lines.append("- **image_kind**：%s" % ", ".join(f"{k}={v}" for k, v in d["by_image_kind"].items()))
    lines.append("- **类别**：%s" % ", ".join(f"{k}={v}" for k, v in d["by_category"].items()))
    lines.append("- **许可族**：%s" % ", ".join(f"{k}={v}" for k, v in d["by_license_family"].items()))
    lines.append("- **实际许可**：%s" % ", ".join(f"{k}={v}" for k, v in sorted(d["by_license"].items(), key=lambda kv: (-kv[1], kv[0]))))
    lines.append("")
    lines.append("## 1. 检索与采集（真实证据）")
    lines.append("")
    h = rep["search_health"]
    lines.append("- API：`%s`；`generator=search`, `gsrnamespace=6`, `gsrlimit=%d`, `iiprop=url|size|mime|extmetadata`, `iiurlwidth=1024`；带学术研究用 User-Agent。" % (API, SEARCH_LIMIT))
    lines.append("- 节流：API 请求最小间隔 %.1fs + 下载间隔 %.1fs；遇到 HTTP 429 / 5xx / JSON `cirrussearch-too-busy-error` 时按 %s 秒退避重试（带抖动）。" % (MIN_API_INTERVAL, MIN_DOWNLOAD_INTERVAL, BACKOFF))
    n_primary = sum(1 for q in QUERIES if q["primary"])
    n_supp = len(QUERIES) - n_primary
    ok_primary = sum(1 for q in QUERIES if q["primary"] and query_stats_status_ok(rep, q["qidx"]))
    ok_supp = sum(1 for q in QUERIES if not q["primary"] and query_stats_status_ok(rep, q["qidx"]))
    lines.append("- 查询：primary %d 条（题面原样）成功 %d/%d；补充同主题 %d 条成功 %d/%d；合计成功 %d/%d。" % (
        n_primary, ok_primary, n_primary, n_supp, ok_supp, n_supp, h["queries_ok"], len(QUERIES)))
    lines.append("- 返回页数合计 %d；API 重试事件：cirrussearch-too-busy %d 次、HTTP 429 %d 次、其他 %d 次；发生重试的查询 %d 条。" % (
        h["pages_returned"], h["busy_retry_events"], h["http_429_retry_events"], h["other_retry_events"], len(h["queries_with_retries"])))
    lines.append("- 搜索原始命中常见大量 PDF/书页/DPLA/插画（mime 非 bitmap 被筛掉）；q15 仅 9 条返回。补充查询仅用于补足稀疏轴（lit Bunsen、reflux、flame test、alcohol/spirit burner、student hands-on/PPE），主/补在表中分列；q31 失败原因 urlparamnormal 见限制。")
    lines.append("")
    lines.append("## 2. 按 query 计数")
    lines.append("")
    lines.append("| qidx | 类型 | 类别 | query | API状态 | 返回页 | 尝试 | 筛后合格 | 预览下载 | 最终交付 |")
    lines.append("|---|---|---|---|---|---:|---:|---:|---:|---:|")
    for q, s in rep["counts_by_query"].items():
        lines.append("| %d | %s | %s | %s | %s | %d | %d | %d | %d | %d |" % (
            s["qidx"], "primary" if s["primary"] else "supp", s["category"], q, s["status"], s["pages_returned"], s["attempts"], s["eligible_after_screening"], s["previewed"], s["delivered"]))
    lines.append("")
    lines.append("## 3. 许可 / 类别 / 主题 / 图像类型")
    lines.append("")
    lines.append("- **许可（manifest）**：" + "；".join(f"{k}: {v}" for k, v in sorted(d["by_license"].items(), key=lambda kv: (-kv[1], kv[0]))))
    lines.append("- **类别（manifest）**：" + "；".join(f"{k}: {v}" for k, v in d["by_category"].items()))
    lines.append("- **topic（manifest）**：" + "；".join(f"{k}: {v}" for k, v in sorted(rep["counts_by_topic"].items(), key=lambda kv: (-kv[1], kv[0]))))
    lines.append("- **image_kind（manifest）**：" + "；".join(f"{k}: {v}" for k, v in d["by_image_kind"].items()))
    lines.append("- 接受的许可族仅 CC0 / Public domain / CC BY / CC BY-SA；NC、ND、unknown、No restrictions、FAL、缺失许可一律拒绝。")
    lines.append("")
    lines.append("## 4. 去重（sha256 + 同源）")
    lines.append("")
    dm = rep["dedupe"]
    bs = dm.get("baseline", {})
    lines.append("- 基线：`data/` 下（排除 `data/real_ehs_expansion_r775`）现有图像 **%d** 个文件、去重后 **%d** 个 sha256；另纳入 r766 manifest.json + r772/r773/r774 holdout manifest.json 及 CSV 的 sha256 值；基线唯一 sha256 合计 **%d**。" % (
        bs.get("data_image_files_hashed", 0), bs.get("unique_baseline_sha256", 0), dm.get("baseline_unique_sha256", 0)))
    lines.append("- 跳过重复：**同源 title/page 匹配现有池 %d 条**（旧池缩略图 500px、本池 1024px 级，字节 sha256 不同，必须同源去重）；**字节级 sha256 重复 %d 条**（含池内重复）。" % (
        dm["source_title_page_duplicates_skipped"], dm["exact_sha256_duplicates_skipped"]))
    lines.append("- 去重明细见 `duplicates.csv`（字段 dup_kind / matched_source / sha256）；筛选拒绝见 `rejected.csv`；下载失败见 `failed_downloads.json`。")
    if dm.get("duplicate_examples"):
        lines.append("- 同源跳过示例：" + "；".join(dm["duplicate_examples"][:12]))
    lines.append("")
    lines.append("## 5. 筛选 / 预览 / 视觉复核")
    lines.append("")
    sm = rep["screening"]
    lines.append("- 全部查询去重后唯一 Commons 文件 **%d** 个；预筛后合格候选 **%d** 个；从合格候选中下载预览缩略图 **%d** 张（per-query 配额截断，未预览的仍保留在 `screening.json` 的 eligible 里可供后续扩展）。" % (
        sm.get("unique_titles_across_queries") or 0, sm.get("eligible_before_preview_cap") or 0, sm.get("preview_downloaded") or 0))
    lines.append("- 预筛拒绝原因（前筛，含重复计数）：" + "；".join(f"{k}: {v}" for k, v in sorted(sm.get("screening_rejected_by_reason", {}).items(), key=lambda kv: (-kv[1], kv[0]))) + "。")
    vr = sm.get("visual_review", {})
    lines.append("- 视觉复核：对 **%d** 张预览做了一次 contact sheet 人工目检（reviewer: %s；method: %s）；reviewed=%d, kept=%d, rejected=%d；保留中 image_kind=%s。" % (
        vr.get("previewed", 0), vr.get("reviewer", ""), vr.get("method", ""), vr.get("reviewed", 0), vr.get("kept", 0), vr.get("rejected", 0), ", ".join(f"{k}={v}" for k, v in vr.get("keep_by_image_kind", {}).items())))
    lines.append("- 目检淘汰分类（非配额）：" + "；".join(f"{k}={v}" for k, v in sorted(vr.get("reject_by_class", {}).items(), key=lambda kv: (-kv[1], kv[0]))) + "。其中 product/illustration 被单独标记并在 `rejected.csv` / `visual_review.csv` 记录，不进入 manifest。")
    if vr.get("product_or_illustration_examples"):
        lines.append("- 被排除的 product/illustration 示例：" + "；".join(f"{e['preview_id']} {e['title'][5:48]}（{e['note'][:34]}）" for e in vr["product_or_illustration_examples"][:10]))
    if vr.get("near_duplicate_examples"):
        lines.append("- 近重复/次优帧示例：" + "；".join(f"{e['preview_id']} {e['title'][5:44]}" for e in vr["near_duplicate_examples"][:6]))
    lines.append("- 预览/复核拒绝原因（含目检淘汰与配额）：" + "；".join(f"{k}: {v}" for k, v in sorted(sm.get("rejected_by_reason", {}).items(), key=lambda kv: (-kv[1], kv[0]))) + "。")
    lines.append("- 下载失败 %d 条。" % sm.get("download_failures", 0))
    if rep.get("manual_notes"):
        lines.append("- 目检记录：" + "；".join(rep["manual_notes"]))
    lines.append("")
    lines.append("## 6. 交付物")
    lines.append("")
    for label, path in [
        ("脚本（可复现）", "scripts/scout_expansion_r775_heat.py"),
        ("清单 CSV", "data/real_ehs_expansion_r775/heat/manifest.csv"),
        ("清单 JSON", "data/real_ehs_expansion_r775/heat/manifest.json"),
        ("图片目录", "data/real_ehs_expansion_r775/heat/images/ （extheat_001…）"),
        ("去重明细", "data/real_ehs_expansion_r775/heat/duplicates.csv"),
        ("拒绝明细", "data/real_ehs_expansion_r775/heat/rejected.csv"),
        ("下载失败", "data/real_ehs_expansion_r775/heat/failed_downloads.json"),
        ("预览索引", "data/real_ehs_expansion_r775/heat/preview_index.json"),
        ("目检判定", "data/real_ehs_expansion_r775/heat/visual_review.json"),
        ("目检判定 CSV", "data/real_ehs_expansion_r775/heat/visual_review.csv"),
        ("筛后全量候选", "data/real_ehs_expansion_r775/heat/screening.json"),
        ("基线哈希", "data/real_ehs_expansion_r775/heat/baseline_hashes.json"),
        ("搜索缓存", "data/real_ehs_expansion_r775/heat/search_cache/"),
        ("contact sheets", "data/real_ehs_expansion_r775/heat/review_sheets/"),
        ("本报告 JSON", "reports/fusion/real_ehs_expansion_r775_heat.json"),
    ]:
        lines.append(f"- {label}：`{path}`")
    lines.append("")
    lines.append("## 7. 限制（必须读）")
    lines.append("")
    for x in rep["limitations"]:
        lines.append(f"- {x}")
    lines.append("")
    lines.append("## 8. 下一步建议")
    lines.append("")
    lines.append("- 先由 Kimi 对 `manifest.csv` 的 35–50 张逐张做视觉筛查（核实是否真是 laboratory / active heat / teaching hands-on scene，以及标题风险提示是否成立），记录 evidence；再由多模型共识决定去留与风险类型。")
    lines.append("- 若需扩量，`screening.json` 里还有未预览的合格候选（特别是补充查询命中）；可调高 `PREVIEW_CAPS` 重跑 `--stage download` 后继续目检。")
    lines.append("- 正式发布任何图片前逐项核对 Commons 页面许可、署名（author）与许可 URL；不发布原图。")
    REPORT_BASE.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("[report] wrote %s (.json/.md); delivered total=%d real_photo=%d" % (REPORT_BASE, d["manifest_total"], d["real_photo"]))


def query_stats_status_ok(rep: dict, qidx: int) -> bool:
    for q, s in rep.get("counts_by_query", {}).items():
        if s.get("qidx") == qidx:
            return s.get("status") == "ok"
    return False


BASELINE_CACHE: dict[str, str] = {}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["search", "screen", "download", "sheets", "assemble", "report", "all"], default="all")
    ap.add_argument("--refresh-search", action="store_true")
    args = ap.parse_args()
    for p in (POOL, IMAGES, CACHE, REPORTS):
        p.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"User-Agent": UA, "Accept": "*/*"})
    if args.stage in ("search", "all"):
        stage_search(session, refresh=args.refresh_search)
    if args.stage == "screen":
        stage_screen()
        return
    if args.stage in ("download", "all"):
        stage_download(session)
    if args.stage in ("sheets", "all"):
        stage_sheets()
    if args.stage in ("assemble", "all"):
        stage_assemble()
    if args.stage in ("report", "all"):
        stage_report()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
