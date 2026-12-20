"""Fetch EPA OSC image metadata/originals and build review contact sheets.

Only the two assigned sites are crawled. Final curation is deliberately manual:
this script writes _review/index.json and contact sheets, not the final manifest.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import csv
import shutil
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from lxml import html
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "real_ehs_expansion_r783" / "epa_extra"
REVIEW = OUT / "_review"
STAGING = REVIEW / "staging"
SITES = {8452: "Big Piney Mercury Spill", 15895: "Mercury Spill in Lead, SD"}
SKIP_COUNTERS = {184214, 183728, 183727, 408741, 183640}
BASE = "https://response.epa.gov/site/"
LICENSE_URL = "https://www.epa.gov/web-policies-and-procedures/epa-disclaimers"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; lab-safety-dataset-research/1.0)"}
MANIFEST_FIELDS = [
    "id", "title", "source", "site_id", "counter", "license", "license_url",
    "page_url", "original_url", "local_path", "width", "height", "sha256",
    "bytes", "risk_hint", "category_hint", "image_kind", "evidence",
]
LICENSE = (
    "US EPA public domain unless otherwise specified (17 USC 105), provisional; "
    "no page-specific restriction observed"
)

# Manual AI visual review of every downloaded image, using EPA captions as context.
# Monitoring/cleanup images are incident-response candidates, not visible-spill gold.
CURATION = [
    (8452, 183594, "Unsealed bags of contaminated laboratory materials in Room 108",
     "packaging_damage", "unsealed_bags_of_mercury_contaminated_lab_materials",
     "real_incident_response_photo",
     "EPA caption says about 20 bags were removed from the storage closet and unsealed bags were placed on a tarp in Room 108. Visual review: bagged material and a tarp inside a school laboratory room; mercury itself is not visible."),
    (8452, 183616, "Shattered mercury bottle and spill location in school laboratory storage",
     "spill_or_obstruction|packaging_damage", "shattered_mercury_bottle_in_school_lab_storage",
     "real_incident_photo",
     "EPA caption says a mercury bottle fell from the top shelf, shattered and sprayed droplets. Visual review: chemical-storage shelves, floor debris and glass-like fragments; individual mercury droplets are not reliably separable at this resolution."),
    (8452, 183726, "Mercury container reportedly stored above laboratory eating utensils",
     "food_or_drink", "mercury_container_stored_above_lab_eating_utensils",
     "real_incident_photo",
     "EPA caption identifies one of four mercury containers found in a cabinet above a drain rack with eating utensils. Visual review: intact amber bottle labeled Mercury Metal held by gloved responders; utensils are documented by the caption but not shown in this frame."),
    (15895, 408735, "Pea-sized elemental mercury beads under Art Room desks",
     "spill_or_obstruction", "mercury_beads_under_art_room_desks", "real_incident_photo",
     "EPA caption identifies pea-sized and smaller elemental mercury beads under Art Room desks. Visual review: several reflective beads beside a desk leg on the teaching-studio floor."),
    (15895, 408736, "Mercury vapor screening in the high-school Art Room",
     "spill_or_obstruction", "mercury_vapor_screening_art_room", "real_incident_response_photo",
     "EPA caption identifies breathing-zone mercury-vapor screening near the Art Room teacher's desk. Visual review: protected responder with instrument among art tables and supplies; mercury itself is not visible."),
    (15895, 408737, "Floor-zone response where mercury spilled under Art Room desks",
     "spill_or_obstruction", "mercury_spill_response_under_art_room_desks", "real_incident_response_photo",
     "EPA caption says mercury spilled under desks and screening occurred near the Art Room floor. Visual review: responder kneeling beside student desks; no distinct bead is claimed from the image alone."),
    (15895, 408738, "Small elemental mercury beads across the Art Room floor",
     "spill_or_obstruction", "micro_mercury_beads_art_room_floor", "real_incident_photo",
     "EPA caption identifies small elemental mercury beads throughout the student desks in the Art Room. Visual review: numerous small reflective points on the wood floor; individual points require source-caption context."),
    (15895, 408739, "Mercury spill screening in Chemistry Laboratory storage room",
     "spill_or_obstruction", "mercury_spill_response_chemistry_storage_room", "real_incident_response_photo",
     "EPA caption identifies the Chemical Storage Room attached to the Chemistry Laboratory as an elemental-mercury spill location. Visual review: protected responder, reagent bottles and chemical-storage shelves; mercury itself is not visible."),
    (15895, 408740, "Initial mercury-vapor reading at Chemistry Laboratory entrance",
     "spill_or_obstruction", "initial_mercury_vapor_reading_chemistry_lab", "real_incident_response_photo",
     "EPA caption identifies an initial breathing-zone mercury-vapor reading at the Chemistry Laboratory door. Visual review: two protected responders at the laboratory entrance; no visible-spill claim."),
    (15895, 408742, "Mercury-vapor screening in the school Pottery Room",
     "spill_or_obstruction", "mercury_response_pottery_room", "real_incident_response_photo",
     "EPA caption identifies mercury-vapor screening in the Pottery Room attached to the Art Room. Visual review: protected responder among pottery wheels and teaching-studio equipment; mercury itself is not visible."),
    (15895, 409211, "Elemental mercury beads on a high-school Welding Workshop bench",
     "spill_or_obstruction", "mercury_beads_on_welding_shop_workbench", "real_incident_photo",
     "EPA caption identifies small elemental mercury beads on a Welding Workshop work bench at the high school. Visual review: multiple reflective beads and droplets on a metal workbench beside a pointer."),
    (15895, 409347, "Mercury-absorbing cleanup of a Welding Shop workbench",
     "spill_or_obstruction", "mercury_contaminated_workbench_cleanup", "real_incident_response_photo",
     "EPA caption says a mercury-absorbing solution was applied to the Welding Shop workbench. Visual review: protected worker wiping a wet workbench; the wet area is cleanup solution, not claimed to be visible elemental mercury."),
    (15895, 409348, "Welding Shop screening after visible mercury-bead removal",
     "spill_or_obstruction", "welding_shop_post_spill_screening", "real_incident_response_photo",
     "EPA caption says visible elemental mercury beads had been removed from a workbench area before screening. Visual review: responder working beside a welding bench; this is a post-removal response image."),
    (15895, 409391, "Art Room clearance sampling after the school mercury spill",
     "spill_or_obstruction", "art_room_clearance_monitoring_after_mercury_spill", "real_incident_response_photo",
     "EPA caption identifies clearance sampling in the Lead-Deadwood High School Art Room. Visual review: sampling equipment on a table in the art teaching room; no visible mercury is claimed."),
    (15895, 409404, "Welding Shop clearance sampling after mercury contamination",
     "spill_or_obstruction", "welding_shop_clearance_monitoring_after_mercury_spill", "real_incident_response_photo",
     "EPA caption identifies a clearance sampling location in the high-school Welding Shop. Visual review: sampling equipment on a workbench among welding tools; no visible mercury is claimed."),
]


def fetch(url: str, attempts: int = 3) -> bytes:
    last = None
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=45) as response:
                return response.read()
        except Exception as exc:  # network retry, surfaced after final attempt
            last = exc
            if attempt + 1 < attempts:
                time.sleep(1.0 + attempt)
    raise RuntimeError(f"fetch failed: {url}: {last}")


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def crawl_site(site_id: int) -> list[dict]:
    list_url = f"{BASE}image_list.aspx?site_id={site_id}"
    doc = html.fromstring(fetch(list_url))
    records = []
    seen = set()
    for anchor in doc.xpath('//a[contains(@href, "image_zoom.aspx")]'):
        href = anchor.get("href") or ""
        query = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
        if "counter" not in query:
            continue
        counter = int(query["counter"][0])
        if counter in seen:
            continue
        seen.add(counter)
        images = anchor.xpath(".//img")
        if not images:
            continue
        thumbnail = urllib.parse.urljoin(BASE, images[0].get("src"))
        alt = clean(images[0].get("alt"))
        title = clean(alt.split("Date Taken:")[0]) or f"EPA image {counter}"
        records.append({
            "source": "US EPA OSC Response",
            "dataset": SITES[site_id],
            "site_id": site_id,
            "counter": counter,
            "title": title,
            "page_url": f"{BASE}image_zoom.aspx?site_id={site_id}&counter={counter}&category=",
            "original_url": urllib.parse.urljoin(BASE, thumbnail.replace("/thumbnails/", "/")),
            "thumbnail_url": thumbnail,
            "excluded_preexisting_counter": counter in SKIP_COUNTERS,
        })
    return records


def add_zoom_metadata(record: dict) -> dict:
    doc = html.fromstring(fetch(record["page_url"]))
    text = clean(doc.text_content())
    description = re.search(r"Description:\s*(.*?)\s*Date Taken:", text)
    date_taken = re.search(r"Date Taken:\s*(.*?)\s*Category:", text)
    category = re.search(r"Category:\s*(.*?)\s*Latitude:", text)
    tags = re.search(r"Tags:\s*(.*?)\s*(?:Discover\.|$)", text)
    record["caption"] = clean(description.group(1)) if description else ""
    record["date_taken"] = clean(date_taken.group(1)) if date_taken else ""
    record["source_category"] = clean(category.group(1)) if category else ""
    record["tags"] = clean(tags.group(1)) if tags else ""
    # A page-local copyright notice would be captured here for manual review.
    record["page_specific_restriction_observed"] = bool(
        re.search(r"copyright|all rights reserved|permission required|not public domain", text, re.I)
    )
    return record


def existing_sizes() -> dict[int, list[Path]]:
    result: dict[int, list[Path]] = {}
    suffixes = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
    for path in (ROOT / "data").rglob("*"):
        if not path.is_file() or path.suffix.lower() not in suffixes or OUT in path.parents:
            continue
        try:
            result.setdefault(path.stat().st_size, []).append(path)
        except OSError:
            pass
    return result


def download_one(record: dict, sizes: dict[int, list[Path]]) -> dict:
    if record["excluded_preexisting_counter"]:
        record["download_status"] = "skipped_preexisting_counter"
        return record
    content = fetch(record["original_url"])
    with Image.open(io.BytesIO(content)) as image:
        image.load()
        record["width"], record["height"] = image.size
        record["format"] = image.format
    record["bytes"] = len(content)
    digest = hashlib.sha256(content).hexdigest()
    record["sha256"] = digest
    duplicates = []
    for path in sizes.get(len(content), []):
        try:
            if hashlib.sha256(path.read_bytes()).hexdigest() == digest:
                duplicates.append(str(path.relative_to(ROOT)).replace("\\", "/"))
        except OSError:
            pass
    record["existing_sha256_matches"] = duplicates
    suffix = Path(urllib.parse.unquote(urllib.parse.urlparse(record["original_url"]).path)).suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".tif", ".tiff"}:
        suffix = ".jpg"
    local = STAGING / f"{record['site_id']}_{record['counter']}{suffix}"
    local.write_bytes(content)
    record["staging_path"] = str(local.relative_to(ROOT)).replace("\\", "/")
    record["download_status"] = "downloaded"
    return record


def contact_sheets(records: list[dict]) -> None:
    usable = [r for r in records if r.get("download_status") == "downloaded" and not r.get("existing_sha256_matches")]
    usable.sort(key=lambda r: (r["site_id"], r["counter"]))
    font = ImageFont.load_default(size=20)
    small = ImageFont.load_default(size=15)
    cell_w, cell_h, cols, rows = 480, 390, 3, 3
    for sheet_index in range(0, len(usable), cols * rows):
        batch = usable[sheet_index:sheet_index + cols * rows]
        sheet = Image.new("RGB", (cell_w * cols, cell_h * rows), "white")
        draw = ImageDraw.Draw(sheet)
        for index, record in enumerate(batch):
            x = (index % cols) * cell_w
            y = (index // cols) * cell_h
            with Image.open(ROOT / record["staging_path"]) as image:
                thumb = ImageOps.contain(image.convert("RGB"), (cell_w - 16, 285))
            sheet.paste(thumb, (x + (cell_w - thumb.width) // 2, y + 44))
            draw.text((x + 8, y + 5), f"{record['site_id']} / {record['counter']}", fill="black", font=font)
            label = record["title"]
            if len(label) > 55:
                label = label[:52] + "..."
            draw.text((x + 8, y + 334), label, fill="black", font=small)
            caption = record.get("caption", "")
            if len(caption) > 85:
                caption = caption[:82] + "..."
            draw.text((x + 8, y + 357), caption, fill="black", font=small)
            draw.rectangle((x, y, x + cell_w - 1, y + cell_h - 1), outline="#888888", width=2)
        number = sheet_index // (cols * rows) + 1
        sheet.save(REVIEW / f"contact_{number:02d}.jpg", quality=92)


def main() -> None:
    REVIEW.mkdir(parents=True, exist_ok=True)
    STAGING.mkdir(parents=True, exist_ok=True)
    records = []
    for site_id in SITES:
        site_records = crawl_site(site_id)
        print(f"site {site_id}: {len(site_records)} indexed", flush=True)
        records.extend(site_records)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(add_zoom_metadata, r): r for r in records}
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as exc:
                futures[future]["metadata_error"] = str(exc)
    sizes = existing_sizes()
    print(f"existing data: {sum(map(len, sizes.values()))} images indexed by byte size", flush=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(download_one, r, sizes): r for r in records}
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as exc:
                futures[future]["download_status"] = "error"
                futures[future]["download_error"] = str(exc)
    records.sort(key=lambda r: (r["site_id"], r["counter"]))
    (REVIEW / "index.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    contact_sheets(records)
    downloaded = sum(r.get("download_status") == "downloaded" for r in records)
    dupes = sum(bool(r.get("existing_sha256_matches")) for r in records)
    errors = sum(r.get("download_status") == "error" for r in records)
    print(f"downloaded={downloaded} existing_hash_duplicates={dupes} errors={errors}", flush=True)


def finalize() -> None:
    """Materialize the manually reviewed batch and its machine-readable reports."""
    from collections import Counter

    records = json.loads((REVIEW / "index.json").read_text(encoding="utf-8"))
    by_key = {(r["site_id"], r["counter"]): r for r in records}
    images = OUT / "images"
    images.mkdir(parents=True, exist_ok=True)
    manifest = []
    for number, item in enumerate(CURATION, 1):
        site_id, counter, title, risk, category, kind, visual = item
        source = by_key[(site_id, counter)]
        assert source.get("download_status") == "downloaded", (site_id, counter)
        assert not source.get("existing_sha256_matches"), (site_id, counter, "existing duplicate")
        assert not source.get("page_specific_restriction_observed"), (site_id, counter, "license review")
        suffix = Path(source["staging_path"]).suffix
        image_id = f"epaextra_{number:03d}"
        destination = images / f"{image_id}{suffix}"
        shutil.copyfile(ROOT / source["staging_path"], destination)
        copied = destination.read_bytes()
        assert hashlib.sha256(copied).hexdigest() == source["sha256"]
        manifest.append({
            "id": image_id,
            "title": title,
            "source": "US EPA OSC Response",
            "site_id": site_id,
            "counter": counter,
            "license": LICENSE,
            "license_url": LICENSE_URL,
            "page_url": source["page_url"],
            "original_url": source["original_url"],
            "local_path": str(destination.relative_to(ROOT)).replace("\\", "/"),
            "width": source["width"],
            "height": source["height"],
            "sha256": source["sha256"],
            "bytes": source["bytes"],
            "risk_hint": risk,
            "category_hint": category,
            "image_kind": kind,
            "evidence": f"{source['page_url']} — {visual}",
        })
    assert len({r["sha256"] for r in manifest}) == len(manifest), "duplicate within curated batch"
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (OUT / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(manifest)

    source_counts = Counter(SITES[r["site_id"]] for r in manifest)
    risk_counts = Counter(risk for r in manifest for risk in r["risk_hint"].split("|"))
    kind_counts = Counter(r["image_kind"] for r in manifest)
    report = {
        "task_id": "task-208",
        "batch": "real_ehs_expansion_r783_epa_extra",
        "date": "2026-12-20",
        "selected_images": len(manifest),
        "counts_by_source": dict(source_counts),
        "counts_by_risk_multilabel": dict(risk_counts),
        "counts_by_image_kind": dict(kind_counts),
        "license": LICENSE,
        "license_url": LICENSE_URL,
        "crawl": {
            "indexed": len(records),
            "observed_site_image_counts": {"8452": 31, "15895": 41},
            "preexisting_counters_skipped": sorted(SKIP_COUNTERS),
            "downloaded": sum(r.get("download_status") == "downloaded" for r in records),
            "download_errors": [
                {"site_id": r["site_id"], "counter": r["counter"], "error": r.get("download_error")}
                for r in records if r.get("download_status") == "error"
            ],
            "existing_data_images_size_indexed": 16734,
            "existing_sha256_duplicates": 0,
            "downloaded_but_not_selected": 51,
        },
        "limitations": [
            "AI visual review only; these are candidates, not gold labels. Human EHS review is required before training or evaluation use.",
            "EPA public-domain status is provisional under 17 USC 105. EPA notes that individual documents can carry different copyright conditions; no page-specific restriction was observed on the selected photo pages.",
            "Only epaextra_004, epaextra_007 and epaextra_011 are direct mercury-bead close-ups. Monitoring, cleanup and clearance frames document real incident response but do not necessarily show mercury.",
            "Art Room, Pottery Room and Welding Shop are retained as school teaching-studio/workshop contexts. Ordinary classrooms, kitchens/cafeterias, hallways, homes and outdoor-only frames were excluded.",
            "Deduplication used exact SHA-256 against same-byte-size existing data images and within the curated batch; it is not a perceptual near-duplicate guarantee.",
            "Counter 183639 (a school active-work-area map, not a laboratory candidate) failed because its filename contains an unescaped percent sign; this does not reduce the usable candidate count.",
        ],
        "files": {
            "manifest_json": "data/real_ehs_expansion_r783/epa_extra/manifest.json",
            "manifest_csv": "data/real_ehs_expansion_r783/epa_extra/manifest.csv",
            "images_dir": "data/real_ehs_expansion_r783/epa_extra/images",
            "scout_script": "scripts/scout_expansion_r783_epa_extra.py",
        },
    }
    report_base = ROOT / "reports" / "fusion" / "real_ehs_expansion_r783_epa_extra"
    report_base.with_suffix(".json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# EPA extra real school/teaching-lab incident candidates",
        "",
        "Task `task-208`; curated 2026-12-20. **15 candidates**, all new by exact SHA-256.",
        "",
        "## Counts by source",
        "",
        "| EPA site | Candidates |",
        "|---|---:|",
    ]
    lines += [f"| {name} (site {site}) | {source_counts[name]} |" for site, name in SITES.items()]
    lines += [
        "",
        "## Counts by risk (multi-label)",
        "",
        "| Risk hint | Images |",
        "|---|---:|",
    ]
    lines += [f"| `{risk}` | {count} |" for risk, count in sorted(risk_counts.items())]
    lines += [
        "",
        f"Multi-label counts sum to more than 15. There are {kind_counts['real_incident_photo']} direct incident photos and {kind_counts['real_incident_response_photo']} incident-response/monitoring photos. Only `epaextra_004`, `epaextra_007`, and `epaextra_011` are direct mercury-bead close-ups.",
        "",
        "## Acquisition and dedupe",
        "",
        "- Indexed 72 photo pages: Big Piney 31; Lead SD 41 at crawl time (the assignment estimated 40).",
        "- Skipped the five assigned pre-existing counters; downloaded 66 of the remaining 67.",
        "- The sole error was counter 183639, a non-lab school work-area map with an unescaped `%` in its filename.",
        "- Exact SHA-256 checks used a 16,734-image existing-data size index; no existing or within-batch duplicates were found.",
        "- 51 downloaded images were not retained because they lacked a genuine lab/teaching-workshop context or showed only generic rooms, halls, homes, or outdoor response.",
        "",
        "## License",
        "",
        f"All rows use: {LICENSE}. See {LICENSE_URL}. EPA's disclaimer notes that individual documents may have different copyright conditions; no selected photo page displayed a separate restriction.",
        "",
        "## Limitations",
        "",
    ]
    lines += [f"- {item}" for item in report["limitations"]]
    lines += [
        "",
        "## Curated rows",
        "",
        "| ID | Site / counter | Risk | Category |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| `{r['id']}` | {r['site_id']} / {r['counter']} | `{r['risk_hint'].replace('|', chr(92) + '|')}` | {r['category_hint']} |"
        for r in manifest
    ]
    lines += [
        "",
        "Files: `data/real_ehs_expansion_r783/epa_extra/manifest.json`, `manifest.csv`, and `images/epaextra_001.jpg` through `epaextra_015.jpg`. Reproduction/crawl script: `scripts/scout_expansion_r783_epa_extra.py`.",
        "",
    ]
    report_base.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    print(f"finalized {len(manifest)} images; risks={dict(risk_counts)}; sources={dict(source_counts)}")


if __name__ == "__main__":
    if "--finalize" in sys.argv:
        finalize()
    else:
        main()
