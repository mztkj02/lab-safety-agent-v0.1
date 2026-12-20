"""r776 missing-risk open-license scout.

Phase 1 (`discover`) searches new multilingual Commons terms/categories and EPA OSC
pages, downloads small review thumbnails, and builds contact sheets. Phase 2
(`finalize`) copies only explicitly reviewed candidates into images/ and writes the
required manifest. Review files are internal scouting material, not a dataset.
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
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urljoin

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "real_ehs_expansion_r776" / "missing_kimi"
REVIEW = OUT / "review"
IMAGES = OUT / "images"
REPORTS = ROOT / "reports" / "fusion"
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "LabSafetyResearchBot/1.0 (internal course research; open-license scouting)"}
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Deliberately different from the three earlier English/general-category rounds.
SPECS = [
    ("search", "Laborunfall", "spill_or_obstruction"),
    ("search", "Chemieunfall Labor", "spill_or_obstruction"),
    ("search", "Säureunfall Labor", "spill_or_obstruction"),
    ("search", "Quecksilberverschüttung Labor", "spill_or_obstruction"),
    ("search", "verschüttete Chemikalien Labor", "spill_or_obstruction"),
    ("search", "zerbrochenes Becherglas Labor", "packaging_damage"),
    ("search", "beschädigte Reagenzflasche", "packaging_damage"),
    ("search", "undichte Chemikalienflasche Labor", "packaging_damage"),
    ("search", "Essen im Labor", "food_or_drink"),
    ("search", "Trinken im Labor", "food_or_drink"),
    ("search", "Kaffeetasse Labor", "food_or_drink"),
    ("search", "aufgeblähter Akku Labor", "container_bulging"),
    ("search", "aufgeblähte Batterie", "container_bulging"),
    ("search", "实验室 泄漏", "spill_or_obstruction"),
    ("search", "实验室 饮食", "food_or_drink"),
    ("search", "试剂瓶 破损", "packaging_damage"),
    ("search", "电池 鼓包", "container_bulging"),
    ("search", "実験室 事故", "spill_or_obstruction"),
    ("search", "試薬 漏れ", "spill_or_obstruction"),
    ("search", "実験室 飲食", "food_or_drink"),
    ("search", "電池 膨張", "container_bulging"),
    ("search", "déversement produit chimique laboratoire", "spill_or_obstruction"),
    ("search", "verrerie cassée laboratoire", "packaging_damage"),
    ("search", "nourriture boisson laboratoire", "food_or_drink"),
    ("search", "batterie gonflée laboratoire", "container_bulging"),
    ("search", "derrame químico laboratorio", "spill_or_obstruction"),
    ("search", "material vidrio roto laboratorio", "packaging_damage"),
    ("search", "comida bebida laboratorio", "food_or_drink"),
    ("search", "batería hinchada laboratorio", "container_bulging"),
    ("search", "swollen reagent bottle", "container_bulging"),
    ("search", "swollen chemical container", "container_bulging"),
    ("search", "expanded bottle chemistry laboratory", "container_bulging"),
    ("category", "Category:Chemical accidents", "spill_or_obstruction"),
    ("category", "Category:Laboratory accidents", "spill_or_obstruction"),
    ("category", "Category:Mercury spills", "spill_or_obstruction"),
    ("category", "Category:Broken laboratory glassware", "packaging_damage"),
    ("category", "Category:Swollen lithium-ion batteries", "container_bulging"),
    ("category", "Category:Battery swelling", "container_bulging"),
    ("category", "Category:Food in laboratories", "food_or_drink"),
]
# Looser inflected forms plus an explicit raster filter; avoids PDFs/DjVu and the
# German false friend "Essen" (city) that dominated the first pass.
for target, risk in [
    ("Laborunfall filetype:bitmap", "spill_or_obstruction"),
    ("Chemieunfall filetype:bitmap", "spill_or_obstruction"),
    ("Säureunfall filetype:bitmap", "spill_or_obstruction"),
    ("Quecksilberverschüttung filetype:bitmap", "spill_or_obstruction"),
    ("Becherglas zerbrochen filetype:bitmap", "packaging_damage"),
    ("Reagenzflasche beschädigt filetype:bitmap", "packaging_damage"),
    ("Labor Kaffee filetype:bitmap", "food_or_drink"),
    ("Labor Kaffeetasse filetype:bitmap", "food_or_drink"),
    ("Labor Getränk filetype:bitmap", "food_or_drink"),
    ("Akku aufgebläht filetype:bitmap", "container_bulging"),
    ("Batterie aufgebläht filetype:bitmap", "container_bulging"),
    ("実験室 飲食 filetype:bitmap", "food_or_drink"),
    ("実験室 コーヒー filetype:bitmap", "food_or_drink"),
    ("実験室 漏洩 filetype:bitmap", "spill_or_obstruction"),
    ("試薬 瓶 破損 filetype:bitmap", "packaging_damage"),
    ("電池 膨張 filetype:bitmap", "container_bulging"),
    ("derrame laboratorio filetype:bitmap", "spill_or_obstruction"),
    ("roto laboratorio filetype:bitmap", "packaging_damage"),
    ("comida laboratorio filetype:bitmap", "food_or_drink"),
    ("bebida laboratorio filetype:bitmap", "food_or_drink"),
    ("batería hinchada filetype:bitmap", "container_bulging"),
    ("laboratoire déversement filetype:bitmap", "spill_or_obstruction"),
    ("laboratoire verrerie cassée filetype:bitmap", "packaging_damage"),
    ("laboratoire café filetype:bitmap", "food_or_drink"),
    ("batterie gonflée filetype:bitmap", "container_bulging"),
    ("laboratório derramamento filetype:bitmap", "spill_or_obstruction"),
    ("laboratório vidro quebrado filetype:bitmap", "packaging_damage"),
    ("laboratório comida filetype:bitmap", "food_or_drink"),
    ("bateria inchada filetype:bitmap", "container_bulging"),
    ("laboratorio fuoriuscita filetype:bitmap", "spill_or_obstruction"),
    ("laboratorio vetro rotto filetype:bitmap", "packaging_damage"),
    ("laboratorio cibo filetype:bitmap", "food_or_drink"),
    ("batteria gonfia filetype:bitmap", "container_bulging"),
    ("лаборатория пролив filetype:bitmap", "spill_or_obstruction"),
    ("лаборатория еда filetype:bitmap", "food_or_drink"),
    ("разбитая колба filetype:bitmap", "packaging_damage"),
    ("вздувшийся аккумулятор filetype:bitmap", "container_bulging"),
    ("laboratorium morsen filetype:bitmap", "spill_or_obstruction"),
    ("laboratorium eten filetype:bitmap", "food_or_drink"),
    ("gebroken bekerglas filetype:bitmap", "packaging_damage"),
    ("opgezwollen batterij filetype:bitmap", "container_bulging"),
]:
    SPECS.append(("search", target, risk))

EPA_SPECS = [
    {
        "title": "Mercury spilled in an NIH lab",
        "query": "EPA OSC Mercury Response Resources / Site Photo",
        "risk_hint": "spill_or_obstruction",
        "page_url": "https://response.epa.gov/site/image_zoom.aspx?site_id=2402&counter=140780&category=&ReturnURL=image_listview.aspx",
        "original_url": "https://response.epa.gov/site/GetSlideShowImage.ashx?counter=140780",
        "thumb_url": "https://response.epa.gov/sites/2402/files/thumbnails/mercuryvacuum2.jpg",
    },
    {
        "title": "Broken Thermometer (EPA mercury response resource)",
        "query": "EPA OSC Mercury Response Resources / Broken Thermometer",
        "risk_hint": "packaging_damage",
        "page_url": "https://response.epa.gov/site/image_zoom.aspx?site_id=2402&counter=140785&category=&ReturnURL=image_listview.aspx",
        "original_url": "https://response.epa.gov/site/GetSlideShowImage.ashx?counter=140785",
        "thumb_url": "https://response.epa.gov/sites/2402/files/thumbnails/Thermometer_broken_Final_217161_7.jpg",
    },
    {
        "title": "Broken Thermometer (EPA site photo)",
        "query": "EPA OSC Mercury Response Resources / Site Photo",
        "risk_hint": "packaging_damage",
        "page_url": "https://response.epa.gov/site/image_zoom.aspx?site_id=2402&counter=140774&category=&ReturnURL=image_listview.aspx",
        "original_url": "https://response.epa.gov/site/GetSlideShowImage.ashx?counter=140774",
        "thumb_url": "https://response.epa.gov/sites/2402/files/thumbnails/hhw_therm.jpg",
    },
]

# A different government-source angle: an actual high-school mercury incident.
# These are review candidates only; only visibly relevant source-room images will be retained.
for counter, filename, description in [
    (94712, "IMG00866-20091216-2206.jpg", "Last screening prior to application of epoxy / sealant"),
    (94711, "IMG00863-20091216-2122.jpg", "Room 421, staged computers from Room 419"),
    (94710, "IMG00862-20091216-2122.jpg", "Final heating and venting of room 419"),
    (94709, "IMG00861-20091216-2122.jpg", "Final heating and vent of room 419"),
    (94660, "IMG00853-20091216-1318.jpg", "Personal item clearing / screening"),
    (94583, "IMG_1161.jpg", "Mercury vacuum being used in 510"),
    (94449, "PC120571.jpg", "Up close of potential mercury bead"),
    (94448, "PC120570.jpg", "Location of potential mercury beads"),
    (94436, "PC110558.jpg", "Screening outside door of source room"),
]:
    EPA_SPECS.append({
        "title": f"Oglethorpe County High School Mercury Spill — {description}",
        "query": "EPA OSC Oglethorpe County High School Mercury Spill / Site Photo",
        "risk_hint": "spill_or_obstruction",
        "page_url": f"https://response.epa.gov/site/image_zoom.aspx?site_id=5672&counter={counter}&category=&ReturnURL=image_listview.aspx",
        "original_url": f"https://response.epa.gov/site/GetSlideShowImage.ashx?counter={counter}",
        "thumb_url": f"https://response.epa.gov/sites/5672/files/thumbnails/{quote(filename)}",
    })
EPA_SPECS.append({
    "title": "Hampton Lumber Mills Acid Spill — Water Quality Laboratory",
    "query": "EPA OSC Hampton Lumber Mills Acid Spill / Water Quality Laboratory",
    "risk_hint": "spill_or_obstruction",
    "page_url": "https://response.epa.gov/site/image_zoom.aspx?site_id=2767&counter=40357&category=&ReturnURL=image_listview.aspx",
    "original_url": "https://response.epa.gov/site/GetSlideShowImage.ashx?counter=40357",
    "thumb_url": "https://response.epa.gov/sites/2767/files/thumbnails/dsc01405.jpg",
})


def clean(value: str | None, limit: int = 1200) -> str:
    text = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()[:limit]


def license_ok(name: str) -> bool:
    n = (name or "").strip().lower()
    if not n or any(x in n for x in ("nc", "nd", "noncommercial", "no derivative", "fair use", "all rights reserved")):
        return False
    return n.startswith("cc0") or n.startswith("cc by") or "public domain" in n or n in {"pd", "pd-usgov"}


def api(mode: str, target: str, cache: Path) -> dict:
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    params = {
        "action": "query", "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 640, "format": "json", "formatversion": 2,
    }
    if mode == "category":
        params.update({"generator": "categorymembers", "gcmtitle": target, "gcmtype": "file", "gcmlimit": 30})
    else:
        params.update({"generator": "search", "gsrsearch": target, "gsrnamespace": 6, "gsrlimit": 8})
    for attempt in range(3):
        try:
            response = requests.get(API, params=params, headers=HEADERS, timeout=35)
            if response.status_code == 429:
                time.sleep(8 * (attempt + 1))
                continue
            response.raise_for_status()
            data = response.json()
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            time.sleep(1.5)
            return data
        except Exception as exc:
            print("API_ERROR", target, type(exc).__name__, str(exc)[:100], flush=True)
            time.sleep(3 * (attempt + 1))
    return {}


def save_review_image(raw: bytes, path: Path) -> tuple[int, int, str]:
    image = Image.open(io.BytesIO(raw)).convert("RGB")
    image.thumbnail((640, 640))
    image.save(path, "JPEG", quality=85)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return image.width, image.height, digest


def commons_rows() -> list[dict]:
    rows, seen = [], set()
    for index, (mode, target, risk) in enumerate(SPECS, 1):
        slug = re.sub(r"[^a-z0-9]+", "_", target.lower()).strip("_")[:45]
        data = api(mode, target, REVIEW / "search_cache" / f"{index:02d}_{slug}.json")
        pages = (data.get("query") or {}).get("pages") or []
        print("SPEC", index, mode, target, "pages", len(pages), flush=True)
        for page in pages:
            pageid = str(page.get("pageid", ""))
            if not pageid or pageid in seen:
                continue
            info = (page.get("imageinfo") or [{}])[0]
            mime = (info.get("mime") or "").lower()
            if not mime.startswith("image/") or "svg" in mime:
                continue
            metadata = info.get("extmetadata") or {}
            license_name = clean((metadata.get("LicenseShortName") or {}).get("value"), 100)
            if not license_ok(license_name):
                continue
            url = info.get("thumburl") or info.get("url")
            if not url:
                continue
            seen.add(pageid)
            rows.append({
                "review_id": f"rev_{len(rows) + 1:03d}", "source": "Wikimedia Commons",
                "title": page.get("title", ""), "query": target, "source_mode": mode,
                "risk_hint": risk, "license": license_name,
                "license_url": clean((metadata.get("LicenseUrl") or {}).get("value"), 500),
                "author": clean((metadata.get("Artist") or {}).get("value"), 400) or "unknown",
                "page_url": info.get("descriptionurl") or "https://commons.wikimedia.org/wiki/" + quote(page.get("title", "").replace(" ", "_")),
                "original_url": info.get("url", ""), "download_url": url,
                "description": clean((metadata.get("ImageDescription") or {}).get("value")),
                "credit": clean((metadata.get("Credit") or {}).get("value"), 400),
                "original_width": info.get("width"), "original_height": info.get("height"),
            })
    return rows


def download_review(rows: list[dict]) -> list[dict]:
    (REVIEW / "thumbs").mkdir(parents=True, exist_ok=True)
    kept = []
    for row in rows:
        path = REVIEW / "thumbs" / f"{row['review_id']}.jpg"
        try:
            if not path.exists():
                response = requests.get(row["download_url"], headers=HEADERS, timeout=35)
                response.raise_for_status()
                save_review_image(response.content, path)
                time.sleep(0.15)
            with Image.open(path) as im:
                row["width"], row["height"] = im.size
            row["review_path"] = str(path.relative_to(ROOT)).replace("\\", "/")
            row["review_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            kept.append(row)
        except Exception as exc:
            row["review_error"] = type(exc).__name__
            print("DOWNLOAD_ERROR", row["review_id"], type(exc).__name__, flush=True)
    return kept


def make_sheets(rows: list[dict], prefix: str = "contact") -> None:
    font = ImageFont.load_default()
    for start in range(0, len(rows), 24):
        group = rows[start:start + 24]
        sheet = Image.new("RGB", (4 * 320, 6 * 250), "white")
        draw = ImageDraw.Draw(sheet)
        for cell, row in enumerate(group):
            x, y = (cell % 4) * 320, (cell // 4) * 250
            image = Image.open(ROOT / row["review_path"]).convert("RGB")
            image.thumbnail((310, 205))
            sheet.paste(image, (x + (320 - image.width) // 2, y + 2))
            draw.text((x + 4, y + 210), f"{row['review_id']} {row['risk_hint']}", fill="black", font=font)
            title = row["title"].replace("File:", "")
            draw.text((x + 4, y + 225), title[:48], fill="black", font=font)
            draw.text((x + 4, y + 238), title[48:96], fill="black", font=font)
        sheet.save(REVIEW / f"{prefix}_{start // 24 + 1:02d}.jpg", quality=90)


def discover() -> None:
    REVIEW.mkdir(parents=True, exist_ok=True)
    rows = commons_rows()
    (REVIEW / "commons_metadata.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    kept = download_review(rows)
    epa_rows = []
    for i, spec in enumerate(EPA_SPECS, 1):
        row = dict(spec)
        row["original_url"] = spec["thumb_url"].replace("/thumbnails/", "/")
        row.update({"review_id": f"epa_{i:03d}", "source": "US EPA OSC", "download_url": spec["thumb_url"],
                    "license": "Public domain (provisional US EPA source; verify per item)", "license_url": "https://www.epa.gov/web-policies-and-procedures/epa-disclaimers",
                    "author": "US EPA OSC; no individual photographer listed", "description": spec["title"], "source_mode": "government_site"})
        epa_rows.append(row)
    epa_kept = download_review(epa_rows)
    all_kept = kept + epa_kept
    (REVIEW / "review_index.json").write_text(json.dumps(all_kept, ensure_ascii=False, indent=2), encoding="utf-8")
    make_sheets(all_kept)
    print("DISCOVERED", len(all_kept), "contact sheets", (len(all_kept) + 23) // 24, flush=True)


def index_cdc_frames() -> None:
    """Index frames extracted separately from two CDC/ATSDR school mercury videos."""
    configs = [
        ("cdc_spill_frames", "cdc_spill", "Mercury Spill Cleanup", "spill_or_obstruction",
         "https://archive.cdc.gov/www_atsdr_cdc_gov/dontmesswithmercury/videos.html",
         "https://www.atsdr.cdc.gov/dontmesswithmercury/videos/spillcleanup/low-res/1-9_Spill-CleanUp-English-COMBINED_226p.mp4",
         "CDC/ATSDR school-staff mercury-spill cleanup training"),
        ("cdc_student_frames", "cdc_student", "Don't Mess with Mercury", "packaging_damage",
         "https://commons.wikimedia.org/wiki/File:Don%27t_Mess_with_Mercury.webm",
         "https://www.atsdr.cdc.gov/wcms/videos/low-res/ATSDR/DMWM/Dont_Mess_with_Mercury-English_youtube.mp4",
         "CDC middle-school mercury-safety video; Commons marks the CDC video public domain"),
    ]
    all_rows = []
    for directory, prefix, video_title, risk, page_url, original_url, description in configs:
        rows = []
        for path in sorted((REVIEW / directory).glob(f"{prefix}_*.jpg")):
            seconds = int(path.stem.rsplit("_", 1)[1])
            with Image.open(path) as im:
                width, height = im.size
            rows.append({
                "review_id": path.stem, "source": "CDC/ATSDR",
                "title": f"{video_title} — video frame at {seconds // 60:02d}:{seconds % 60:02d}",
                "query": f"CDC/ATSDR {video_title} (school mercury-safety training)",
                "source_mode": "government_video_frame", "risk_hint": risk,
                "license": "Public domain (CDC/ATSDR)", "license_url": "https://www.cdc.gov/other/agencymaterials.html",
                "author": "CDC/ATSDR", "page_url": page_url, "original_url": original_url,
                "download_url": path.as_uri(), "description": description + "; frame timestamp " + str(seconds),
                "credit": "CDC/ATSDR", "width": width, "height": height,
                "review_path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "review_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "timestamp_seconds": seconds,
            })
        make_sheets(rows, prefix=prefix + "_contact")
        all_rows.extend(rows)
    (REVIEW / "cdc_index.json").write_text(json.dumps(all_rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("CDC_FRAMES", len(all_rows), flush=True)


def finalize(selection_file: Path) -> None:
    selection = json.loads(selection_file.read_text(encoding="utf-8"))
    review = {r["review_id"]: r for r in json.loads((REVIEW / "review_index.json").read_text(encoding="utf-8"))}
    cdc_index = REVIEW / "cdc_index.json"
    if cdc_index.exists():
        review.update({r["review_id"]: r for r in json.loads(cdc_index.read_text(encoding="utf-8"))})
    IMAGES.mkdir(parents=True, exist_ok=True)
    for old in IMAGES.glob("extkimi_*.jpg"):
        old.unlink()
    rows = []
    for i, choice in enumerate(selection, 1):
        source = review[choice["review_id"]]
        source_path = ROOT / source["review_path"]
        image_id = f"extkimi_{i:03d}"
        dest = IMAGES / f"{image_id}.jpg"
        if source["source"] == "US EPA OSC":
            response = requests.get(source["original_url"], headers=HEADERS, timeout=40)
            response.raise_for_status()
            image = Image.open(io.BytesIO(response.content)).convert("RGB")
            image.save(dest, "JPEG", quality=95)
        else:
            shutil.copyfile(source_path, dest)
        with Image.open(dest) as im:
            width, height = im.size
        rows.append({
            "id": image_id, "title": source["title"].replace("File:", ""),
            "query": source["query"], "source": source["source"], "license": choice.get("license", source["license"]),
            "license_url": source["license_url"], "author": choice.get("author", source["author"]), "page_url": source["page_url"],
            "original_url": source["original_url"], "local_path": str(dest.relative_to(ROOT)).replace("\\", "/"),
            "width": width, "height": height, "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
            "bytes": dest.stat().st_size, "risk_hint": choice.get("risk_hint", source["risk_hint"]),
            "category_hint": choice["category_hint"], "image_kind": choice.get("image_kind", "real_photo"),
            "review_note": choice["review_note"], "review_id": source["review_id"],
            "description": source.get("description", ""), "candidate_status": "scout_visual_pass_not_gold",
            "timestamp_seconds": source.get("timestamp_seconds"), "source_mode": source.get("source_mode", ""),
        })
    fields = ["id", "title", "query", "source", "license", "license_url", "author", "page_url", "original_url",
              "local_path", "width", "height", "sha256", "bytes", "risk_hint", "category_hint", "image_kind",
              "review_note", "review_id", "description", "candidate_status", "timestamp_seconds", "source_mode"]
    with (OUT / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)
    baseline_path = ROOT / "data" / "real_ehs_expansion_r775" / "heat" / "baseline_hashes.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.exists() else {"hashes": {}}
    baseline_hashes = set((baseline.get("hashes") or {}).keys())
    extra_hashes = set()
    extra_path = ROOT / "data" / "real_ehs_expansion_r775"
    if extra_path.exists():
        for path in extra_path.rglob("*"):
            if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
                try:
                    extra_hashes.add(hashlib.sha256(path.read_bytes()).hexdigest())
                except OSError:
                    pass
    duplicate_rows = [r["id"] for r in rows if r["sha256"] in baseline_hashes | extra_hashes]
    prior_manifests = [ROOT / "data" / "real_ehs_expansion_r766" / "manifest.json"]
    prior_manifests += list(extra_path.glob("missing*/manifest.json")) if extra_path.exists() else []
    prior_text = "\n".join(p.read_text(encoding="utf-8") for p in prior_manifests if p.exists())
    source_url_duplicates = [r["id"] for r in rows if r["page_url"] and r["page_url"] in prior_text]
    manifest = {
        "schema": "real-ehs-expansion-r776-missing-kimi-v1", "created_at": datetime.now(timezone.utc).isoformat(),
        "n": len(rows), "counts_by_risk": dict(Counter(r["risk_hint"] for r in rows)),
        "counts_by_source": dict(Counter(r["source"] for r in rows)),
        "counts_by_license": dict(Counter(r["license"] for r in rows)),
        "dedupe": {"method": "exact sha256 against r775 heat baseline (16,130 existing data image files plus manifest hashes), all r775 raster files, and prior source page URLs",
                   "baseline_unique_sha256": len(baseline_hashes), "extra_r775_unique_sha256": len(extra_hashes),
                   "duplicate_ids": duplicate_rows, "source_page_url_duplicate_ids": source_url_duplicates},
        "candidate_status": "open-license scout candidates; visual pass by scout only; not gold; consensus/human review required",
        "items": rows,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("FINALIZED", len(rows), dict(Counter(r["risk_hint"] for r in rows)), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["discover", "cdc", "finalize"])
    parser.add_argument("--selection", type=Path)
    args = parser.parse_args()
    if args.mode == "discover":
        discover()
    elif args.mode == "cdc":
        index_cdc_frames()
    else:
        if not args.selection:
            parser.error("finalize requires --selection")
        finalize(args.selection)


if __name__ == "__main__":
    main()
