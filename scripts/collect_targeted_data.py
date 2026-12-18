"""Collect unlabeled, freely licensed Wikimedia candidates for targeted lab classes.

This script only writes:
  - data/targeted_candidates/
  - reports/targeted_data/

It never edits the original dataset, never creates annotations, and never mixes
candidates into train/val/test. Query matches are retrieval hints, not labels.

Usage:
  python scripts/collect_targeted_data.py --per-class 10
  python scripts/collect_targeted_data.py --self-test
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageOps

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "targeted_candidates"
REPORT_DIR = PROJECT_ROOT / "reports" / "targeted_data"
MANIFEST_PATH = DATA_DIR / "manifest.json"
JSONL_PATH = DATA_DIR / "manifest.jsonl"

API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = (
    "LabSafetyAgentTargetedCollector/0.1 "
    "(academic research; Wikimedia Commons API; no private data collection)"
)
ALLOWED_URL_HOSTS = {
    "commons.wikimedia.org",
    "upload.wikimedia.org",
    "thumb.wikimedia.org",
}
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_LICENSE_PREFIXES = (
    "cc0",
    "public domain",
    "pd-",
    "cc by",
    "cc-by",
)
FORBIDDEN_LICENSE_TOKENS = ("-nc", "-nd", "non-commercial", "noncommercial", "all rights reserved")
MAX_SOURCE_BYTES = 20 * 1024 * 1024
MAX_DOWNLOAD_BYTES = 12 * 1024 * 1024
MIN_DOWNLOAD_BYTES = 8 * 1024
MIN_SOURCE_SIDE = 480
MIN_DECODED_SIDE = 320
MAX_DECODED_PIXELS = 40_000_000
NEAR_DUPLICATE_HAMMING = 5
NON_PHOTO_TITLE_TERMS = (
    "diagram", "drawing", "illustration", "painting", "engraving", "sketch",
    "cartoon", "logo", "icon", "animation", "render", "3d model",
)

# required_any is deliberately broad: final class membership is a human decision.
TARGETS: dict[str, dict[str, Any]] = {
    "sand_core_funnel": {
        "queries": ["sand funnel", "Labortrichter sand", "foundry sand funnel", "sand core funnel"],
        "required_any": ["sand funnel", "sandbefüllung", "sand core", "core sand", "labortrichter"],
        "context_any": ["sand", "foundry", "laboratory", "lab", "funnel", "trichter"],
        "exclude_any": ["military", "convoy", "helmand", "silo"],
    },
    "narrow_mouth_bottle": {
        "queries": ["DURAN bottle", "amber glass reagent bottle", "narrow neck reagent bottle", "laboratory reagent bottle"],
        "required_any": ["narrow mouth", "narrow-mouth", "narrow neck", "narrow-neck", "reagent bottle", "laboratory bottle", "duran"],
        "context_any": ["laboratory", "reagent", "chemical", "bottle", "duran"],
    },
    "spatula": {
        "queries": ["laboratory spatula", "intitle:spatula laboratory", "microspatula"],
        "required_any": ["spatula", "microspatula", "laboratory spoon"],
        "context_any": ["laboratory", "chemistry", "chemical", "science", "microspatula"],
        "exclude_any": ["kitchen", "cooking", "wooden", "putty", "painting", "makeup"],
    },
    "pear_shaped_separatory_funnel": {
        "queries": ["separatory funnel", "intitle:separatory funnel", "separating funnel"],
        "required_any": ["separatory funnel", "separating funnel", "separatory", "dropping funnel", "scheidetrichter", "ampoule à décanter"],
        "context_any": ["laboratory", "chemistry", "chemical", "funnel", "separatory", "scheidetrichter"],
    },
    "centrifuge_tube": {
        "queries": ["Eppendorf tube", "microcentrifuge tube rack", "conical centrifuge tube", "microtube rack"],
        "required_any": ["centrifuge tube", "centrifuge tubes", "microcentrifuge tube", "microcentrifuge tubes", "eppendorf", "microtube"],
        "context_any": ["laboratory", "tube", "centrifuge", "biology", "medical"],
    },
    "culture_dish": {
        "queries": ["Petri dishes", "Petri dish", "culture dish laboratory", "cell culture dish"],
        "required_any": ["petri", "culture dish", "cell culture dish", "culture plate"],
        "context_any": ["laboratory", "culture", "biology", "bacteria", "agar", "dish"],
    },
    "person": {
        "queries": ["laboratory worker", "scientist in laboratory", "chemist laboratory safety"],
        "required_any": ["person", "people", "worker", "scientist", "chemist", "researcher", "technician", "student", "man", "woman"],
        "context_any": ["laboratory", "lab", "scientist", "chemist", "research"],
    },
    "goggles": {
        "queries": ["safety goggles", "laboratory goggles", "chemical splash goggles"],
        "required_any": ["goggles", "goggle", "safety glasses", "eye protection"],
        "context_any": ["laboratory", "chemical", "safety", "science"],
        "exclude_any": ["astronaut", "spacewalk", "welding", "swimming", "military", "soldier", "army", "paintball", "hockey"],
    },
    "gloves": {
        "queries": ["laboratory gloves", "nitrile gloves", "latex gloves laboratory"],
        "required_any": ["glove", "gloves", "nitrile", "latex"],
        "context_any": ["laboratory", "chemical", "science", "medical"],
        "exclude_any": ["airport", "vaccination", "food handling", "astronaut", "spacewalk", "oyster", "fishery", "factory", "manufacturing"],
    },
    "lab_coat": {
        "queries": ["lab coat", "laboratory coat", "white coat laboratory"],
        "required_any": ["lab coat", "laboratory coat", "white coat", "whitecoat"],
        "context_any": ["laboratory", "scientist", "chemist", "doctor", "coat"],
    },
    "smoke": {
        "queries": ["smoke chemistry experiment", "smoke laboratory experiment", "intitle:smoke experiment"],
        "required_any": ["smoke", "smoky", "fumes", "vapour", "vapor"],
        "context_any": ["laboratory", "chemistry", "experiment"],
        "exclude_any": ["nasa", "aircraft", "airport", "rocket", "space shuttle", "nebula", "wind tunnel", "flight test", "chemical company", "chemical co.", "industrial", "community", "pasture", "nnsa", "solar", "stairwell", "kymograph", "magic smoke", "solidified smoke", "burning picaso", "ventilation"],
    },
    "flame": {
        "queries": ["Bunsen burner flame", "intitle:flame laboratory", "alcohol lamp flame"],
        "required_any": ["flame", "flaming", "fire", "burning"],
        "context_any": ["laboratory", "bunsen", "burner", "chemistry", "alcohol lamp", "science"],
        "exclude_any": ["rocket", "space shuttle", "nebula", "launch", "star birth", "stellar", "sun"],
    },
    "fume_hood": {
        "queries": ["laboratory fume hood", "chemical fume cupboard", "laboratory exhaust hood"],
        "required_any": ["fume hood", "fume cupboard", "exhaust hood", "通风柜", "通风橱"],
        "context_any": ["laboratory", "chemical", "lab", "chemistry"],
    },
    "powder_funnel": {
        "queries": ["powder funnel", "wide mouth funnel laboratory", "laboratory powder funnel"],
        "required_any": ["powder funnel", "powder funnel", "wide mouth funnel", "粉末漏斗"],
        "context_any": ["laboratory", "chemistry", "chemical", "lab", "funnel"],
    },
    "eyewash": {
        "queries": ["laboratory eyewash station", "emergency eyewash laboratory", "chemical eyewash"],
        "required_any": ["eyewash", "eye wash", "洗眼器", "洗眼器"],
        "context_any": ["laboratory", "chemical", "lab", "emergency", "safety"],
    },
    "first_aid_kit": {
        "queries": ["laboratory first aid kit", "first aid kit chemical laboratory", "lab first aid kit"],
        "required_any": ["first aid kit", "first-aid kit", "急救箱"],
        "context_any": ["laboratory", "chemical", "lab", "safety", "first aid"],
    },
    "heating_mantle": {
        "queries": ["heating mantle laboratory", "electrothermal heating mantle", "lab heating mantle"],
        "required_any": ["heating mantle", "heating block", "电热套", "加热套"],
        "context_any": ["laboratory", "chemistry", "chemical", "lab", "heating"],
    },
    "hot_plate": {
        "queries": ["laboratory hot plate", "magnetic hotplate stirrer laboratory", "lab hot plate"],
        "required_any": ["hot plate", "hotplate", "magnetic stirrer", "加热板", "磁力搅拌器"],
        "context_any": ["laboratory", "chemistry", "chemical", "lab", "heating"],
    },
    "respirator": {
        "queries": ["laboratory respirator", "chemical respirator mask", "lab safety respirator"],
        "required_any": ["respirator", "respirator mask", "防毒面具", "呼吸防护器"],
        "context_any": ["laboratory", "chemical", "lab", "safety", "respirator"],
        "exclude_any": ["military", "soldier", "army", "war", "combat"],
    },
}

_class_lock = threading.Lock()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean_text(value: Any, limit: int = 500) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email removed]", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def normalize_license(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower().replace("_", " "))


def license_allowed(value: str) -> bool:
    normalized = normalize_license(value)
    if not normalized or any(token in normalized for token in FORBIDDEN_LICENSE_TOKENS):
        return False
    if "gfdl" in normalized or "gnu free documentation" in normalized:
        return False
    return normalized.startswith(ALLOWED_LICENSE_PREFIXES)


def validate_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_URL_HOSTS:
        raise ValueError(f"URL is not an allowed HTTPS Wikimedia URL: {url}")
    if parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError(f"URL contains credentials or an unexpected port: {url}")


def metadata_restricted(meta: dict[str, Any]) -> bool:
    for key in ("Restrictions", "NonFree"):
        value = normalize_license(clean_text((meta.get(key) or {}).get("value", ""), 200))
        if value and value not in {"none", "no", "false", "0", "n/a"}:
            return True
    return False


def metadata_value(meta: dict[str, Any], key: str, limit: int = 500) -> str:
    return clean_text((meta.get(key) or {}).get("value", ""), limit)


def matches_target(target: str, text: str) -> bool:
    spec = TARGETS[target]
    lowered = text.lower()
    return (
        any(term in lowered for term in spec["required_any"])
        and any(term in lowered for term in spec["context_any"])
        and not any(term in lowered for term in spec.get("exclude_any", []))
    )


def source_series_key(title: str) -> str:
    name = re.sub(r"\.(?:jpe?g|png|webp)$", "", title, flags=re.IGNORECASE)
    match = re.search(r"\s*part\s*(?:[ivxlcdm]+|\d+)\s*$", name, flags=re.IGNORECASE)
    if not match:
        return ""
    return re.sub(r"\s+", " ", name[:match.start()]).strip().casefold()


def hamming(a: str, b: str) -> int:
    return (int(a, 16) ^ int(b, 16)).bit_count()


def dhash(image: Image.Image) -> str:
    small = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = small.tobytes()
    bits = 0
    for y in range(8):
        row = y * 9
        for x in range(8):
            bits = (bits << 1) | (pixels[row + x] > pixels[row + x + 1])
    return f"{bits:016x}"


def sha256_bytes(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def validate_image_bytes(blob: bytes) -> tuple[str, int, int, str]:
    if len(blob) < MIN_DOWNLOAD_BYTES or len(blob) > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"download size {len(blob)} outside allowed range")
    if blob.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif blob.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif blob.startswith(b"RIFF") and blob[8:12] == b"WEBP":
        mime = "image/webp"
    else:
        raise ValueError("unsupported image magic bytes")
    with Image.open(io.BytesIO(blob)) as image:
        image.verify()
    with Image.open(io.BytesIO(blob)) as image:
        width, height = image.size
        if min(width, height) < MIN_DECODED_SIDE:
            raise ValueError(f"decoded image too small: {width}x{height}")
        if width * height > MAX_DECODED_PIXELS:
            raise ValueError(f"decoded image too large: {width}x{height}")
        phash = dhash(image)
    return mime, width, height, phash


def file_hash_and_dhash(path: Path) -> tuple[str, str] | None:
    try:
        blob = path.read_bytes()
        _, _, _, phash = validate_image_bytes(blob)
        return sha256_bytes(blob), phash
    except Exception:
        return None


class CommonsClient:
    def __init__(self, api_delay: float = 1.5):
        self.api_delay = api_delay
        self.last_call = 0.0
        self.lock = threading.Lock()

    def _wait(self) -> None:
        with self.lock:
            wait = self.api_delay - (time.monotonic() - self.last_call)
            if wait > 0:
                time.sleep(wait)
            self.last_call = time.monotonic()

    def search(self, query: str, limit: int) -> tuple[list[dict[str, Any]], str]:
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {query}",
            "gsrnamespace": "6",
            "gsrlimit": str(min(max(limit, 1), 50)),
            "prop": "imageinfo",
            "iiprop": "url|size|mime|sha1|extmetadata",
            "iiurlwidth": "960",
            "format": "json",
            "formatversion": "2",
        }
        api_url = f"{API_URL}?{urllib.parse.urlencode(params)}"
        last_error: Exception | None = None
        for attempt in range(4):
            self._wait()
            try:
                request = urllib.request.Request(api_url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(request, timeout=45) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                pages = (payload.get("query") or {}).get("pages") or []
                return sorted(pages, key=lambda page: page.get("index", 0)), api_url
            except urllib.error.HTTPError as error:
                last_error = error
                if error.code not in (429, 500, 502, 503, 504) or attempt == 3:
                    raise
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
                last_error = error
                if attempt == 3:
                    raise
            time.sleep(5 * (attempt + 1))
        raise last_error or RuntimeError("Wikimedia API request failed")


def page_to_candidate(page: dict[str, Any], target: str, query: str, api_url: str) -> dict[str, Any] | None:
    info = (page.get("imageinfo") or [{}])[0]
    meta = info.get("extmetadata") or {}
    title = clean_text(page.get("title", ""), 300)
    if any(term in title.lower() for term in NON_PHOTO_TITLE_TERMS):
        return None
    description = metadata_value(meta, "ImageDescription", 1200)
    categories = metadata_value(meta, "Categories", 1200)
    text = " ".join([title, description, categories])
    mime = info.get("mime") or ""
    width = int(info.get("width") or 0)
    height = int(info.get("height") or 0)
    source_bytes = int(info.get("size") or 0)
    license_name = metadata_value(meta, "LicenseShortName", 120)
    if mime not in ALLOWED_MIME:
        return None
    if min(width, height) < MIN_SOURCE_SIDE or max(width, height) < 640:
        return None
    if source_bytes <= 0 or source_bytes > MAX_SOURCE_BYTES:
        return None
    if not license_allowed(license_name) or metadata_restricted(meta):
        return None
    if not matches_target(target, text):
        return None
    image_url = info.get("thumburl") or info.get("url") or ""
    page_url = info.get("descriptionurl") or ""
    try:
        validate_url(image_url)
        validate_url(page_url)
    except ValueError:
        return None
    return {
        "target_classes": [target],
        "match_basis": {"query": query, "matched_text": clean_text(text, 1000)},
        "source": "Wikimedia Commons",
        "source_page_url": page_url,
        "source_image_url": image_url,
        "source_api_url": api_url,
        "source_sha1": info.get("sha1") or "",
        "title": title,
        "author": metadata_value(meta, "Artist", 240),
        "license": license_name,
        "license_url": metadata_value(meta, "LicenseUrl", 500),
        "source_width": width,
        "source_height": height,
        "source_bytes": source_bytes,
        "label_status": "unlabeled",
        "weak_match_only": True,
        "human_review_required": True,
        "privacy_review_required": target in {"person", "goggles", "gloves", "lab_coat"},
    }


def preflight(url: str) -> None:
    validate_url(url)
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            final_url = response.geturl()
            validate_url(final_url)
            content_type = (response.headers.get("Content-Type") or "").split(";", 1)[0].lower()
            content_length = int(response.headers.get("Content-Length") or 0)
            if content_type and content_type not in ALLOWED_MIME:
                raise ValueError(f"unexpected Content-Type: {content_type}")
            if content_length > MAX_DOWNLOAD_BYTES:
                raise ValueError(f"Content-Length exceeds limit: {content_length}")
    except urllib.error.HTTPError as error:
        if error.code not in (405, 501):
            raise
    except urllib.error.URLError:
        # GET below still enforces final URL, streamed size, MIME and magic bytes.
        pass


def fetch_candidate(item: dict[str, Any]) -> dict[str, Any]:
    url = item["source_image_url"]
    preflight(url)
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=60) as response:
                final_url = response.geturl()
                validate_url(final_url)
                content_type = (response.headers.get("Content-Type") or "").split(";", 1)[0].lower()
                if content_type and content_type not in ALLOWED_MIME:
                    raise ValueError(f"unexpected Content-Type: {content_type}")
                content_length = int(response.headers.get("Content-Length") or 0)
                if content_length > MAX_DOWNLOAD_BYTES:
                    raise ValueError(f"Content-Length exceeds limit: {content_length}")
                chunks: list[bytes] = []
                total = 0
                while True:
                    chunk = response.read(128 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise ValueError("streamed download exceeds limit")
                    chunks.append(chunk)
            blob = b"".join(chunks)
            mime, width, height, phash = validate_image_bytes(blob)
            return {**item, "blob": blob, "mime": mime, "width": width, "height": height, "dhash": phash,
                    "sha256": sha256_bytes(blob), "bytes": len(blob)}
        except urllib.error.HTTPError as error:
            last_error = error
            if error.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            if attempt == 3:
                raise
        time.sleep(4 * (attempt + 1))
    raise last_error or RuntimeError("download failed")


def load_test_and_existing() -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, list[str]], list[str]]:
    test_hashes: dict[str, list[str]] = defaultdict(list)
    test_dhashes: dict[str, list[str]] = defaultdict(list)
    existing_hashes: dict[str, list[str]] = defaultdict(list)
    existing_dhashes: dict[str, list[str]] = defaultdict(list)
    test_files: set[Path] = set()

    for csv_path in sorted((PROJECT_ROOT / "data").glob("*labels*test*.csv")):
        try:
            with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    if (row.get("split") or "").lower() != "test":
                        continue
                    path = PROJECT_ROOT / (row.get("file_path") or "")
                    if path.is_file():
                        test_files.add(path.resolve())
        except OSError:
            continue
    for split_dir in (PROJECT_ROOT / "data" / "detect").glob("test*"):
        if split_dir.is_dir():
            test_files.update(path.resolve() for path in split_dir.rglob("*") if path.suffix.lower() in ALLOWED_MIME)

    existing_roots = [
        PROJECT_ROOT / "data" / "web_raw",
        PROJECT_ROOT / "data" / "synth",
        PROJECT_ROOT / "data" / "detect" / "images",
        PROJECT_ROOT / "data" / "detect" / "train" / "images",
        PROJECT_ROOT / "data" / "detect" / "val" / "images",
        PROJECT_ROOT / "data" / "dev",
    ]
    for root in existing_roots:
        if root.is_dir():
            for path in root.rglob("*"):
                if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
                    hashed = file_hash_and_dhash(path)
                    if not hashed:
                        continue
                    sha, phash = hashed
                    rel = path.relative_to(PROJECT_ROOT).as_posix()
                    existing_hashes[sha].append(rel)
                    existing_dhashes[phash].append(rel)
                    if path.resolve() in test_files:
                        test_hashes[sha].append(rel)
                        test_dhashes[phash].append(rel)

    # Include any test-labelled files outside the usual image roots.
    for path in sorted(test_files):
        if any(path == (PROJECT_ROOT / rel).resolve() for rels in existing_hashes.values() for rel in rels):
            continue
        hashed = file_hash_and_dhash(path)
        if hashed:
            sha, phash = hashed
            rel = path.relative_to(PROJECT_ROOT).as_posix()
            test_hashes[sha].append(rel)
            test_dhashes[phash].append(rel)
    return test_hashes, test_dhashes, existing_hashes, existing_dhashes


def find_near(mapping: dict[str, list[str]], phash: str) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    for other, paths in mapping.items():
        if hamming(phash, other) <= NEAR_DUPLICATE_HAMMING:
            hits.extend((other, path) for path in paths)
    return hits


def load_existing_candidates() -> list[dict[str, Any]]:
    if not MANIFEST_PATH.exists():
        return []
    try:
        payload = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    records = []
    for record in payload.get("images", []):
        path = PROJECT_ROOT / record.get("file", "")
        if path.is_file():
            records.append(record)
    return records


def make_contact_sheets(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sheets: list[dict[str, Any]] = []
    per_sheet = 12
    thumb_w, image_h, header_h = 300, 220, 52
    for start in range(0, len(records), per_sheet):
        group = records[start:start + per_sheet]
        sheet = Image.new("RGB", (thumb_w * 4, (image_h + header_h) * 3), (250, 250, 252))
        draw = ImageDraw.Draw(sheet)
        index: dict[str, str] = {}
        for offset, record in enumerate(group):
            path = PROJECT_ROOT / record["file"]
            row, col = divmod(offset, 4)
            x, y = col * thumb_w, row * (image_h + header_h)
            draw.rectangle([x, y, x + thumb_w - 1, y + header_h - 1], fill=(28, 32, 40))
            classes = ",".join(record.get("target_classes", []))
            draw.text((x + 6, y + 5), f"{record['id']}  {classes[:35]}", fill=(255, 255, 255))
            try:
                with Image.open(path) as image:
                    rgb = ImageOps.contain(image.convert("RGB"), (thumb_w - 12, image_h - 10))
                    sheet.paste(rgb, (x + (thumb_w - rgb.width) // 2, y + header_h + (image_h - rgb.height) // 2))
            except Exception:
                draw.text((x + 10, y + header_h + 10), "IMAGE UNREADABLE", fill=(180, 0, 0))
            draw.rectangle([x, y, x + thumb_w - 1, y + image_h + header_h - 1], outline=(195, 200, 210))
            index[record["id"]] = record["file"]
        sheet_path = REPORT_DIR / f"contact_sheet_{len(sheets) + 1:02d}.png"
        sheet.save(sheet_path, "PNG")
        sheets.append({"file": sheet_path.relative_to(PROJECT_ROOT).as_posix(), "count": len(group), "index": index})
    return sheets


def write_reports(records: list[dict[str, Any]], dedup: dict[str, Any], test_hashes: dict[str, list[str]],
                  test_dhashes: dict[str, list[str]], sheets: list[dict[str, Any]], args: argparse.Namespace) -> dict[str, Any]:
    by_class = Counter()
    by_license = Counter()
    by_source = Counter()
    by_query = Counter()
    for record in records:
        by_class.update(record.get("target_classes", []))
        by_license[record["license"]] += 1
        by_source[record["source"]] += 1
        by_query[record.get("match_basis", {}).get("query", "")] += 1

    stats = {
        "generated_at": utc_now(),
        "candidate_count": len(records),
        "counts_are_retrieval_hints_not_labels": True,
        "by_class": dict(sorted(by_class.items())),
        "by_license": dict(sorted(by_license.items())),
        "by_source": dict(sorted(by_source.items())),
        "by_query": dict(sorted(by_query.items())),
        "per_class_target": args.per_class,
        "class_gaps": {name: max(0, args.per_class - by_class[name]) for name in TARGETS if by_class[name] < args.per_class},
    }
    (REPORT_DIR / "category_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    with (REPORT_DIR / "category_stats.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["target_class", "candidate_count", "target_count", "gap"])
        for name in TARGETS:
            writer.writerow([name, by_class[name], args.per_class, max(0, args.per_class - by_class[name])])

    test_matches = [item for item in records if item.get("test_match")]
    test_report = {
        "generated_at": utc_now(),
        "policy": "Exclude exact SHA-256 and near-dHash matches against every test-labelled local image before writing candidates.",
        "test_image_count": len({path for paths in test_hashes.values() for path in paths}),
        "candidate_count": len(records),
        "candidate_test_matches": test_matches,
        "status": "pass" if not test_matches else "fail",
    }
    (REPORT_DIR / "test_exclusion_report.json").write_text(json.dumps(test_report, ensure_ascii=False, indent=2), encoding="utf-8")
    (REPORT_DIR / "dedup_report.json").write_text(json.dumps(dedup, ensure_ascii=False, indent=2), encoding="utf-8")
    (REPORT_DIR / "contact_sheet_index.json").write_text(json.dumps(sheets, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Targeted real-data candidates",
        "",
        f"- Generated: {stats['generated_at']}",
        f"- Unique candidate images: **{len(records)}**",
        f"- Source: **Wikimedia Commons MediaWiki API** ({len(by_source)} source)",
        f"- Licenses: {', '.join(f'{name}={count}' for name, count in sorted(by_license.items())) or 'none'}",
        "- Label status: **unlabeled**. Query/class fields are retrieval hints only.",
        "- Test exclusion: **" + test_report["status"] + "** (exact SHA-256 plus near-dHash screening).",
        "",
        "## Class counts (not annotations)",
        "",
        "| Class | Candidates | Target | Gap |",
        "|---|---:|---:|---:|",
    ]
    lines.extend(f"| {name} | {by_class[name]} | {args.per_class} | {max(0, args.per_class - by_class[name])} |" for name in TARGETS)
    lines.extend([
        "",
        "## Human review and next annotation round",
        "",
        "1. Review the contact sheets and full-resolution files; reject irrelevant, unsafe-to-use, identifiable-person, or trademark-sensitive images.",
        "2. For accepted images, draw one box per visible target instance. Do not infer hidden objects or copy query terms as labels.",
        "3. Double-annotate at least 20%; adjudicate disagreements. Mark occluded/tiny instances only when the class is still visually supportable.",
        "4. Split by source page/photo session after review to prevent near-duplicate leakage. Keep the existing test set frozen and excluded.",
        "5. Only after review should approved files be copied into a new versioned training working set; this collector does not perform that step.",
        "",
        "## Class-specific checks",
        "",
        "- `sand_core_funnel`: distinguish from ordinary funnels/beakers; require foundry/sand-core context.",
        "- `narrow_mouth_bottle`: require a visibly narrow neck; reject beverage bottles and unreadable private labels.",
        "- `spatula`: distinguish laboratory spatulas/microspatulas from kitchen utensils.",
        "- `pear_shaped_separatory_funnel`: require pear-shaped body and usually a stopcock; distinguish from dropping funnels.",
        "- `centrifuge_tube`: distinguish conical centrifuge/microcentrifuge tubes from test tubes.",
        "- `culture_dish`: require a shallow Petri/culture dish; distinguish from lids, plates, and packaging.",
        "- `person`: privacy review; do not record identity or infer sensitive attributes.",
        "- `goggles`: distinguish safety goggles from ordinary eyeglasses; check straps and coverage.",
        "- `gloves`: confirm gloves are visible, not bare hands or generic white objects.",
        "- `lab_coat`: distinguish lab coats from medical coats/ordinary white jackets using context.",
        "- `smoke`: distinguish smoke/vapor from steam, reflections, and background haze.",
        "- `flame`: confirm a visible flame and its source; reject reflections and glowing surfaces without flame.",
        "",
        "## Compliance boundary",
        "",
        "Only freely licensed Commons files are accepted (CC0/public domain/CC BY/CC BY-SA). NC/ND, GFDL-only, non-free, and explicitly restricted metadata are rejected. Public artist metadata is retained only for attribution; emails are stripped. No private accounts, personal pages, cookies, or restricted APIs are accessed.",
        "",
    ])
    (REPORT_DIR / "review_guide.md").write_text("\n".join(lines), encoding="utf-8")
    return stats


def reset_output() -> None:
    for path, expected in (
        (DATA_DIR, PROJECT_ROOT / "data" / "targeted_candidates"),
        (REPORT_DIR, PROJECT_ROOT / "reports" / "targeted_data"),
    ):
        if path.resolve() != expected.resolve():
            raise RuntimeError(f"refusing to reset unexpected path: {path}")
        if path.exists():
            shutil.rmtree(path)


def run_collection(args: argparse.Namespace) -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    test_hashes, test_dhashes, existing_hashes, existing_dhashes = load_test_and_existing()
    records = load_existing_candidates()
    record_by_page = {record["source_page_url"]: record for record in records}
    candidate_hashes = {record["sha256"]: record for record in records}
    candidate_dhashes = {record.get("dhash", ""): record for record in records if record.get("dhash")}
    candidate_series = {key: record for record in records if (key := source_series_key(record.get("title", "")))}
    class_counts = Counter(name for record in records for name in record.get("target_classes", []))

    dedup: dict[str, Any] = {
        "generated_at": utc_now(),
        "thresholds": {"near_dhash_hamming": NEAR_DUPLICATE_HAMMING},
        "counts": Counter(),
        "exact_sha256_duplicates": [],
        "source_duplicates": [],
        "series_duplicates": [],
        "near_duplicates": [],
        "test_exact_matches": [],
        "test_near_matches": [],
        "existing_dataset_matches": [],
        "license_or_policy_rejections": [],
        "invalid_downloads": [],
        "search_errors": [],
    }
    client = CommonsClient(args.api_delay)
    pending: dict[str, dict[str, Any]] = {}

    for target, spec in TARGETS.items():
        needed = max(0, args.per_class - class_counts[target])
        if needed == 0:
            continue
        eligible = 0
        for query in spec["queries"]:
            if eligible >= needed * 3:
                break
            try:
                pages, api_url = client.search(query, args.search_limit)
            except Exception as error:
                dedup["search_errors"].append({"target": target, "query": query, "error": str(error)[:300]})
                continue
            print(f"[{target}] {query}: {len(pages)} API results")
            for page in pages:
                if eligible >= needed * 2:
                    break
                item = page_to_candidate(page, target, query, api_url)
                if not item:
                    continue
                page_url = item["source_page_url"]
                if page_url in record_by_page:
                    record = record_by_page[page_url]
                    if target not in record["target_classes"]:
                        record["target_classes"].append(target)
                        class_counts[target] += 1
                    continue
                if page_url in pending:
                    if target not in pending[page_url]["target_classes"]:
                        pending[page_url]["target_classes"].append(target)
                    eligible += 1
                    continue
                pending[page_url] = item
                eligible += 1
        print(f"[{target}] pending eligible metadata: {eligible}")

    pending_items = list(pending.values())
    fetched: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fetch_candidate, item): item for item in pending_items}
        for future in as_completed(futures):
            item = futures[future]
            try:
                fetched.append(future.result())
            except Exception as error:
                dedup["invalid_downloads"].append({
                    "source_page_url": item["source_page_url"],
                    "target_classes": item["target_classes"],
                    "error": f"{type(error).__name__}: {error}"[:500],
                })
                dedup["counts"]["invalid_downloads"] += 1
            finally:
                time.sleep(args.download_delay)

    fetched.sort(key=lambda item: (item["target_classes"][0], item["source_page_url"]))
    next_id = len(records) + 1
    for item in fetched:
        sha, phash = item["sha256"], item["dhash"]
        page_url = item["source_page_url"]
        if sha in test_hashes or find_near(test_dhashes, phash):
            dedup["test_exact_matches" if sha in test_hashes else "test_near_matches"].append({
                "source_page_url": page_url, "sha256": sha,
                "local_test_files": test_hashes.get(sha) or [path for _, path in find_near(test_dhashes, phash)],
            })
            dedup["counts"]["test_exact_matches" if sha in test_hashes else "test_near_matches"] += 1
            continue
        if sha in existing_hashes or find_near(existing_dhashes, phash):
            dedup["existing_dataset_matches"].append({
                "source_page_url": page_url, "sha256": sha,
                "local_files": existing_hashes.get(sha) or [path for _, path in find_near(existing_dhashes, phash)],
            })
            dedup["counts"]["existing_dataset_matches"] += 1
            continue
        if page_url in record_by_page:
            record = record_by_page[page_url]
            for target in item["target_classes"]:
                if target not in record["target_classes"]:
                    record["target_classes"].append(target)
                    class_counts[target] += 1
            dedup["source_duplicates"].append({"source_page_url": page_url, "action": "merged_target_hints"})
            dedup["counts"]["source_duplicates"] += 1
            continue
        if sha in candidate_hashes:
            record = candidate_hashes[sha]
            for target in item["target_classes"]:
                if target not in record["target_classes"]:
                    record["target_classes"].append(target)
                    class_counts[target] += 1
            dedup["exact_sha256_duplicates"].append({"source_page_url": page_url, "kept": record["id"]})
            dedup["counts"]["exact_sha256_duplicates"] += 1
            continue
        series_key = source_series_key(item["title"])
        if series_key and series_key in candidate_series:
            dedup["series_duplicates"].append({
                "source_page_url": page_url, "sha256": sha,
                "kept": candidate_series[series_key]["id"], "series_key": series_key,
            })
            dedup["counts"]["series_duplicates"] += 1
            continue
        near = find_near(candidate_dhashes, phash)
        if near:
            dedup["near_duplicates"].append({
                "source_page_url": page_url, "sha256": sha,
                "kept": candidate_dhashes[near[0][0]]["id"], "hamming": hamming(phash, near[0][0]),
            })
            dedup["counts"]["near_duplicates"] += 1
            continue

        primary = item["target_classes"][0]
        extension = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[item["mime"]]
        dest_dir = DATA_DIR / "images" / primary
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"cand_{next_id:04d}_{sha[:12]}{extension}"
        temp = dest.with_suffix(dest.suffix + ".part")
        temp.write_bytes(item.pop("blob"))
        temp.replace(dest)
        record = {
            **item,
            "id": f"cand_{next_id:04d}",
            "file": dest.relative_to(PROJECT_ROOT).as_posix(),
            "downloaded_at": utc_now(),
        }
        records.append(record)
        record_by_page[page_url] = record
        candidate_hashes[sha] = record
        candidate_dhashes[phash] = record
        if series_key:
            candidate_series[series_key] = record
        for target in record["target_classes"]:
            class_counts[target] += 1
        next_id += 1

    records.sort(key=lambda record: record["id"])
    manifest = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "purpose": "Unlabeled real-image candidates for the next human-annotated training round.",
        "source_api": API_URL,
        "license_policy": ["CC0", "Public domain", "CC BY", "CC BY-SA"],
        "test_exclusion_policy": "Exact SHA-256 and near-dHash matches against test-labelled local images are rejected.",
        "warning": "target_classes and match_basis are retrieval hints, not annotations. Do not train directly on this manifest.",
        "counts": {
            "total": len(records),
            "by_class": dict(sorted(class_counts.items())),
            "by_license": dict(sorted(Counter(record["license"] for record in records).items())),
        },
        "images": records,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with JSONL_PATH.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    sheets = make_contact_sheets(records)
    stats = write_reports(records, dedup, test_hashes, test_dhashes, sheets, args)
    print(f"\nSaved {len(records)} unique unlabeled candidates")
    print(f"Manifest: {MANIFEST_PATH}")
    print(f"Reports: {REPORT_DIR}")
    print("Class counts:", json.dumps(stats["by_class"], ensure_ascii=False))
    return 0


def self_test() -> int:
    assert license_allowed("CC BY-SA 4.0")
    assert license_allowed("CC0")
    assert license_allowed("Public domain")
    assert not license_allowed("CC BY-NC 4.0")
    assert not license_allowed("GFDL")
    assert not license_allowed("All rights reserved")
    validate_url("https://commons.wikimedia.org/wiki/File:Example.jpg")
    for bad in ("http://commons.wikimedia.org/a.jpg", "https://example.com/a.jpg", "https://user:pass@commons.wikimedia.org/a.jpg"):
        try:
            validate_url(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"unsafe URL accepted: {bad}")
    assert clean_text("<b>Alice</b> alice@example.com") == "Alice [email removed]"
    assert hamming("0000000000000000", "0000000000000001") == 1
    assert not hamming("0000000000000000", "000000000000003f") <= NEAR_DUPLICATE_HAMMING
    assert source_series_key("File:Experiment partI.jpg") == source_series_key("File:Experiment partII.jpg")
    assert source_series_key("File:Experiment partI.jpg") != source_series_key("File:Other partI.jpg")
    image = Image.effect_noise((480, 320), 100).convert("RGB")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    mime, width, height, phash = validate_image_bytes(buffer.getvalue())
    assert (mime, width, height) == ("image/png", 480, 320)
    assert len(phash) == 16
    print("self-test: PASS")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-class", type=int, default=10)
    parser.add_argument("--search-limit", type=int, default=40)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--api-delay", type=float, default=1.5)
    parser.add_argument("--download-delay", type=float, default=0.2)
    parser.add_argument("--reset", action="store_true", help="clear only this collector's candidate/report directories before running")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if args.per_class <= 0 or args.workers <= 0:
        parser.error("--per-class and --workers must be positive")
    if args.reset:
        reset_output()
    return run_collection(args)


if __name__ == "__main__":
    raise SystemExit(main())
