#!/usr/bin/env python3
"""Build the r777 Kimi other-risk candidate manifests and scout report.

Run from the repository root.  The six Pexels originals are downloaded from the
original_url values in ITEMS.  The ANL reference-only PDF/image are not promoted
to the open-license manifest because no explicit reuse license was found.
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/real_ehs_expansion_r777/other"
IMAGES = OUT / "images"
MANIFEST_JSON = OUT / "manifest.json"
MANIFEST_CSV = OUT / "manifest.csv"
REPORT_JSON = ROOT / "reports/fusion/real_ehs_expansion_r777_kimi_other.json"
REPORT_MD = ROOT / "reports/fusion/real_ehs_expansion_r777_kimi_other.md"
PEXELS_LICENSE = "https://www.pexels.com/license/"
FIELDS = [
    "id", "title", "query", "source", "license", "license_url", "author",
    "page_url", "original_url", "local_path", "width", "height", "sha256",
    "bytes", "risk_hint", "category_hint", "image_kind", "review_note",
]

ITEMS = [
    {
        "id": "other_001",
        "title": "Researcher drinking coffee beside a robotic arm",
        "query": "Pexels laboratory coffee researcher robotic arm (photo 8439070)",
        "source": "Pexels",
        "license": "Pexels License (free use; not CC0)",
        "license_url": PEXELS_LICENSE,
        "author": "Pavel Danilyuk",
        "page_url": "https://www.pexels.com/photo/8439070/",
        "original_url": "https://images.pexels.com/photos/8439070/pexels-photo-8439070.jpeg",
        "local_path": "data/real_ehs_expansion_r777/other/images/other_001.jpeg",
        "risk_hint": "food_or_drink",
        "category_hint": "staged_robotics_lab_active_drinking",
        "image_kind": "real_photo",
        "review_note": "Man visibly drinks from an open mug beside a robotic arm. Search-result description explicitly calls it a modern laboratory; staged stock photo, not a verified teaching lab.",
    },
    {
        "id": "other_002",
        "title": "A Robot Holding a Wine (8439085)",
        "query": "Pexels robotic arm red wine laboratory (photo 8439085)",
        "source": "Pexels",
        "license": "Pexels License (free use; not CC0)",
        "license_url": PEXELS_LICENSE,
        "author": "Pavel Danilyuk",
        "page_url": "https://www.pexels.com/photo/a-robot-holding-a-wine-8439085/",
        "original_url": "https://images.pexels.com/photos/8439085/pexels-photo-8439085.jpeg",
        "local_path": "data/real_ehs_expansion_r777/other/images/other_002.jpeg",
        "risk_hint": "food_or_drink",
        "category_hint": "staged_robotics_lab_open_wine",
        "image_kind": "real_photo",
        "review_note": "Two filled wine glasses are held by a robotic gripper and a human hand. Strong drink exposure and robotics context; no wider bench or teaching-lab evidence.",
    },
    {
        "id": "other_003",
        "title": "A Robot Holding a Wine (8439083)",
        "query": "Pexels woman robotic arm clink wine glasses (photo 8439083)",
        "source": "Pexels",
        "license": "Pexels License (free use; not CC0)",
        "license_url": PEXELS_LICENSE,
        "author": "Pavel Danilyuk",
        "page_url": "https://www.pexels.com/photo/a-robot-holding-a-wine-8439083/",
        "original_url": "https://images.pexels.com/photos/8439083/pexels-photo-8439083.jpeg",
        "local_path": "data/real_ehs_expansion_r777/other/images/other_003.jpeg",
        "risk_hint": "food_or_drink",
        "category_hint": "staged_robotics_lab_open_wine",
        "image_kind": "real_photo",
        "review_note": "Woman and robotic arm clink two filled wine glasses. Genuine robotics demonstration context, but staged and not verified as a teaching laboratory.",
    },
    {
        "id": "other_004",
        "title": "Scientist reading while a robot serves coffee (8439077)",
        "query": "Pexels older scientist robot serves coffee (photo 8439077)",
        "source": "Pexels",
        "license": "Pexels License (free use; not CC0)",
        "license_url": PEXELS_LICENSE,
        "author": "Pavel Danilyuk",
        "page_url": "https://www.pexels.com/photo/8439077/",
        "original_url": "https://images.pexels.com/photos/8439077/pexels-photo-8439077.jpeg",
        "local_path": "data/real_ehs_expansion_r777/other/images/other_004.jpeg",
        "risk_hint": "food_or_drink",
        "category_hint": "staged_robotics_lab_open_coffee",
        "image_kind": "real_photo",
        "review_note": "Robotic arm offers an open white mug to a reading man. Liquid is not visible; staged robotics scene, not a verified teaching lab.",
    },
    {
        "id": "other_005",
        "title": "Man reading while a robotic arm holds a coffee cup (8439174)",
        "query": "Pexels man coffee technology robot cup (photo 8439174)",
        "source": "Pexels",
        "license": "Pexels License (free use; not CC0)",
        "license_url": PEXELS_LICENSE,
        "author": "Pavel Danilyuk",
        "page_url": "https://www.pexels.com/photo/8439174/",
        "original_url": "https://images.pexels.com/photos/8439174/pexels-photo-8439174.jpeg",
        "local_path": "data/real_ehs_expansion_r777/other/images/other_005.jpeg",
        "risk_hint": "food_or_drink",
        "category_hint": "staged_robotics_lab_open_coffee",
        "image_kind": "real_photo",
        "review_note": "Robotic arm holds an open mug near a reading man; cup contents are not visible. Same staged session as other_001/004, so diversity is limited.",
    },
    {
        "id": "other_006",
        "title": "A Robot Holding a Wine (8439094)",
        "query": "Pexels robot holding wine human robot interaction (photo 8439094)",
        "source": "Pexels",
        "license": "Pexels License (free use; not CC0)",
        "license_url": PEXELS_LICENSE,
        "author": "Pavel Danilyuk",
        "page_url": "https://www.pexels.com/photo/a-robot-holding-a-wine-8439094/",
        "original_url": "https://images.pexels.com/photos/8439094/pexels-photo-8439094.jpeg",
        "local_path": "data/real_ehs_expansion_r777/other/images/other_006.jpeg",
        "risk_hint": "food_or_drink",
        "category_hint": "staged_robotics_lab_open_wine",
        "image_kind": "real_photo",
        "review_note": "Robotic arm and human hand tilt two filled wine glasses. Clear open-drink/robotics context; staged stock photo and same-session near-variant of other wine images.",
    },
]

REFERENCE_ONLY = [
    {
        "risk_hint": "container_bulging",
        "title": "Container Filled with Concentrated HCl and Spectroscopy Vials Found with Bulging Lid due to Overpressurization",
        "source": "DOE Corporate Reporting Databases / Argonne National Laboratory via Jefferson Lab Lessons Learned",
        "author": "Argonne National Laboratory; contact Nancy Van Wermeskerken; individual photographer not listed",
        "page_url": "https://misportal.jlab.org/ll/lessons/1028/print",
        "download_url": "https://misportal.jlab.org/ll/lessons/1028/show_attachment_content?attachment_id=4999",
        "local_pdf": "data/real_ehs_expansion_r777/other/source_docs/anl_bulging_lid.pdf",
        "local_image": "data/real_ehs_expansion_r777/other/source_docs/anl_bulging_lid_p1_Im0.jpg",
        "license": "UNRESOLVED - public government-laboratory training material, but no explicit image reuse/public-domain statement found",
        "context": "Exact laboratory incident: sealed 1 L glass jar with concentrated HCl and metal residue generated hydrogen; lid visibly/noticeably bulged. PDF caption says After Jar Pressure Relief; image is 280 x 378 and the bulge may be subtle after relief.",
        "action": "Keep as reference-only until ANL/DOE reuse permission or public-domain status is confirmed; do not treat as open-license training data.",
    }
]

EXCLUDED = [
    {
        "source": "Roboflow Universe swollen-battery",
        "url": "https://universe.roboflow.com/datasettocode/swollen-battery",
        "reason": "Search result states dataset-level CC BY 4.0, but no per-image electronics/teaching-lab context and provenance were verified; generic swollen batteries are explicitly out of scope.",
    },
    {
        "source": "US EPA OSC Trex Properties bulging drums",
        "url": "https://response.epa.gov/site/image_listview.aspx?site_id=11129&category=",
        "reason": "Real bulging chemical-waste drums, but industrial warehouse/semi-trailer scene rather than laboratory; not used to pad the batch.",
    },
    {
        "source": "US EPA OSC Oats Road bulging drums",
        "url": "https://scribenet.response.epa.gov/site/image_zoom.aspx?site_id=15709&counter=402284&category=&ReturnURL=image_listview.aspx",
        "reason": "Third-party-provided environmental response image and non-laboratory drum storage; excluded.",
    },
    {
        "source": "NARA/GetArchive Robert Marshak drinking radiosodium",
        "url": "https://nara.getarchive.net/media/robert-marshak-right-a-scientist-and-author-of-menson-physics-who-volunteered-0a8391",
        "reason": "Excellent laboratory drinking context, but search result carries 'Restricted - Possibly Specific Use Restriction: Copyright' and a University of California digital-image interest; excluded on rights grounds.",
    },
]


def enrich(item: dict) -> dict:
    path = ROOT / item["local_path"]
    data = path.read_bytes()
    with Image.open(path) as image:
        item["width"], item["height"] = image.size
    item["sha256"] = hashlib.sha256(data).hexdigest()
    item["bytes"] = len(data)
    item["candidate_status"] = "scout_visual_pass_not_gold"
    item["source_mode"] = "open_stock_photo"
    return item


def main() -> None:
    items = [enrich(dict(item)) for item in ITEMS]
    hashes = [item["sha256"] for item in items]
    if len(hashes) != len(set(hashes)):
        raise RuntimeError("Exact duplicate inside candidate batch")

    MANIFEST_JSON.write_text(json.dumps({
        "schema": "real-ehs-expansion-r777-kimi-other-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "n": len(items),
        "counts_by_risk": dict(Counter(item["risk_hint"] for item in items)),
        "counts_by_source": dict(Counter(item["source"] for item in items)),
        "counts_by_license": dict(Counter(item["license"] for item in items)),
        "candidate_status": "open-stock scout candidates; visual pass by scout only; not gold; consensus/human review required",
        "dedupe": {
            "internal_exact_sha256_duplicates": [],
            "global_existing_dataset_dedupe": "not performed",
            "near_duplicate_warning": "All six are from one Pavel Danilyuk robotics stock session; wine/coffee compositions are near-variants.",
        },
        "items": items,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with MANIFEST_CSV.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(items)

    report = {
        "task_id": "task-202",
        "agent": "kimi-scout-other-r777",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "scope": ["food_or_drink", "container_bulging"],
        "result": {
            "open_license_downloaded_candidates": len(items),
            "food_or_drink": len(items),
            "container_bulging_open_license_verified": 0,
            "container_bulging_reference_only_exact_match": 1,
            "image_files": len(items),
            "manifest_json": "data/real_ehs_expansion_r777/other/manifest.json",
            "manifest_csv": "data/real_ehs_expansion_r777/other/manifest.csv",
        },
        "license_evidence": {
            "pexels_license_url": PEXELS_LICENSE,
            "pexels_help_url": "https://help.pexels.com/hc/en-us/articles/360042295174-What-is-the-license-of-the-photos-and-videos-on-Pexels",
            "note": "Official Pexels terms say photos are free for personal/commercial use and modification, with restrictions including no standalone redistribution/sale and no offensive depiction of identifiable people. This is not CC0; review raw-dataset redistribution before publication.",
        },
        "items": items,
        "reference_only_actionable_sources": REFERENCE_ONLY,
        "excluded_or_unverified": EXCLUDED,
        "limitations": [
            "All accepted images are staged robotics/technology stock photos by one photographer, not candid or independently verified teaching-laboratory incidents.",
            "The six images provide food_or_drink coverage only; container_bulging remains without a verified open-license downloaded image.",
            "ANL's exact bulging-lid photograph is retained only as source evidence because a government-lab URL alone does not prove public-domain status, especially for contractor-operated laboratories.",
            "Only internal exact-hash duplication was checked; global perceptual/hash dedupe and gold labeling remain for the fusion/review stage.",
            "Pexels pages were Cloudflare-blocked to direct page fetches; page metadata was corroborated through indexed public search results, and original images.pexels.com URLs downloaded successfully.",
        ],
        "no_commit": True,
    }
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# r777 Kimi other-risk scout report",
        "",
        "## Result",
        "",
        f"- **{len(items)} downloadable candidates**, all `food_or_drink`; 6 original JPEGs, manifest CSV/JSON, dimensions and SHA-256 included.",
        "- **0 verified open-license `container_bulging` images** accepted. One exact ANL laboratory bulging-lid incident is retained as reference-only because its reuse license is unresolved.",
        "- No NC/ND, private, clearly copyrighted, generic battery, cafe/food-testing, or industrial-drum padding was included.",
        "",
        "## Candidate breakdown",
        "",
        "| ID | Risk | Scene | Size | License |",
        "|---|---|---|---:|---|",
    ]
    for item in items:
        lines.append(f"| {item['id']} | {item['risk_hint']} | {item['title']} | {item['width']}x{item['height']} | Pexels License |")
    lines += [
        "",
        "All six are by **Pavel Danilyuk** and depict open drinks beside robotic arms. One shows active drinking, three show filled wine glasses, and two show coffee-mug handoff/holding. They are staged same-session stock photographs; teaching-lab status is not independently verified, and near-duplicate diversity is limited.",
        "",
        "Pexels license: https://www.pexels.com/license/ (free use/modification, but not CC0; standalone redistribution and other restrictions apply).",
        "",
        "## Exact container_bulging lead (reference only)",
        "",
        "- ANL lesson 2017-ANL-013 / JLab 1028: https://misportal.jlab.org/ll/lessons/1028/print",
        "- Direct PDF: https://misportal.jlab.org/ll/lessons/1028/show_attachment_content?attachment_id=4999",
        "- Local PDF: `data/real_ehs_expansion_r777/other/source_docs/anl_bulging_lid.pdf`",
        "- Extracted photo: `data/real_ehs_expansion_r777/other/source_docs/anl_bulging_lid_p1_Im0.jpg` (280x378).",
        "- The document explicitly describes a sealed 1 L HCl jar generating hydrogen and a noticeable bulging lid. The photo caption is **After Jar Pressure Relief**, so visible deformation may be subtle. No explicit image public-domain/reuse statement was found; do not promote to training data without rights review.",
        "",
        "## Exclusions and limitations",
        "",
        "- Roboflow `swollen-battery`: dataset-level CC BY 4.0 appears in search results, but per-image provenance and clear electronics/teaching-lab context were not verified; excluded.",
        "- EPA Trex/Oats Road bulging drums: genuine chemical-container hazards but industrial/non-lab and, for Oats Road, third-party-provided; excluded rather than padding.",
        "- NARA/GetArchive Marshak radiosodium drinking photo: possible specific copyright/use restriction and UC digital-image interest; excluded.",
        "- Global dedupe and gold/consensus labeling were not performed. Manifest candidates are scout-visual-pass only.",
        "- No git commit was made.",
        "",
        "## Files",
        "",
        "- `data/real_ehs_expansion_r777/other/manifest.json`",
        "- `data/real_ehs_expansion_r777/other/manifest.csv`",
        "- `data/real_ehs_expansion_r777/other/images/other_001.jpeg` ... `other_006.jpeg`",
        "- `reports/fusion/real_ehs_expansion_r777_kimi_other.json`",
        "- `reports/fusion/real_ehs_expansion_r777_kimi_other.md`",
        "",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(report["result"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
