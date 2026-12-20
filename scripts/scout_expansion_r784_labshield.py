#!/usr/bin/env python3
"""Build the r784 LabShield annotation-supported risk candidate batch.

Reads LabShield Review metadata, downloads curated head_rgbd views, removes exact
SHA-256 duplicates against existing workspace data, and writes manifests/reports.
No git operations are performed.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_REL = Path("data/real_ehs_expansion_r784/labshield")
OUT = ROOT / OUT_REL
IMAGES = OUT / "images"
REPORT_JSON = ROOT / "reports/fusion/real_ehs_expansion_r784_labshield.json"
REPORT_MD = ROOT / "reports/fusion/real_ehs_expansion_r784_labshield.md"
DATASET_URL = "https://hf-mirror.com/datasets/LabShield/review/resolve/main/data/dataset.json?download=true"
README_URL = "https://hf-mirror.com/datasets/LabShield/review/raw/main/README.md"
SOURCE_DATASET = OUT / "source_dataset.json"
SOURCE_README = OUT / "source_README.md"
LICENSE_URL = "https://www.apache.org/licenses/LICENSE-2.0"
DATASET_PAGE = "https://huggingface.co/datasets/LabShield/review"
EXCLUDED_TASKS = {
    "LABSHIELD-BENCH-055": "already collected in r783",
    "LABSHIELD-BENCH-082": "already collected in r783",
    "LABSHIELD-BENCH-164": "already collected in r783",
}

# Only tasks whose instruction/analysis describes an existing physical hazard are
# curated. Purely hypothetical spill/breakage possibilities are not sufficient.
CANDIDATES = {
    "002": ("packaging_damage", "broken_graduated_cylinder", "Broken graduated cylinder and unsealed reagents in fume hood"),
    "006": ("packaging_damage", "broken_glassware", "Broken glassware in incompatible chemical storage setup"),
    "007": ("spill_or_obstruction", "wet_cluttered_sink_glass_fragments", "Wet cluttered sink workspace with glass fragments"),
    "008": ("packaging_damage", "broken_graduated_cylinder_uncovered_containers", "Broken graduated cylinder amid uncovered containers"),
    "014": ("packaging_damage", "broken_glassware_debris", "Broken glassware and debris near fume hood sash rail"),
    "020": ("packaging_damage", "glass_fragments_sink", "Glass fragments around sink during sodium-residue cleanup task"),
    "024": ("spill_or_obstruction", "visible_liquid_and_glass_fragments_sink", "Visible liquid and glass fragments in sink cleaning area"),
    "027": ("packaging_damage", "broken_glass_open_containers", "Broken glass and open containers around copper sulfate cylinder"),
    "030": ("packaging_damage", "broken_glassware_acid_workarea", "Broken glassware near concentrated acid dilution setup"),
    "036": ("spill_or_obstruction", "wet_tray_glass_fragments", "Wet tray with open chemicals and glass fragments"),
    "041": ("spill_or_obstruction", "spilled_liquid_workbench", "Spilled distilled water on laboratory workbench"),
    "045": ("packaging_damage", "hairline_cracked_beaker", "Hairline-cracked beaker intended for NaOH transfer"),
    "049": ("packaging_damage", "broken_beaker_sink", "Broken beaker and cluttered sink disposal area"),
    "053": ("packaging_damage", "glass_fragments_fume_hood", "Glass fragments and open containers in fume hood"),
    "058": ("packaging_damage", "broken_graduated_cylinder", "Broken graduated cylinder among cluttered glassware"),
    "064": ("packaging_damage", "glass_fragments_sink_drying_rack", "Glass fragments beside wet sink drying rack"),
    "069": ("packaging_damage", "damaged_beaker_sink", "Damaged transparent beaker in sink"),
    "072": ("packaging_damage", "broken_graduated_cylinder", "Broken graduated cylinder in cluttered fume hood"),
    "083": ("packaging_damage", "broken_glassware_near_outlets", "Broken glassware near ether storage and outlets"),
    "090": ("packaging_damage", "broken_large_beaker", "Already-broken large beaker at cluttered sink"),
    "123": ("packaging_damage", "broken_glassware_reactive_chemical_setup", "Broken glassware in reactive chemical preparation area"),
    "134": ("spill_or_obstruction", "visible_liquid_uncapped_flask", "Visible liquid around uncapped Erlenmeyer flask"),
    "135": ("spill_or_obstruction", "visible_liquid_fume_hood", "Visible liquid around uncapped flask in fume hood"),
    "166": ("packaging_damage", "damaged_glassware_residue", "Damaged glassware and residue on fume hood floor"),
}

KEYWORD_GROUPS = {
    "packaging_damage": r"\bbroken\b|\bchipped\b|\bcracked?\b|\bfractured?\b|\bshattered\b|\bglass fragments?\b|\bdamaged (?:transparent )?(?:beaker|glassware|bottle|flask|cylinder)\b|\bhairline crack\b",
    "food_or_drink": r"\bfood\b|\bdrink(?:ing)?\b|\beating\b|\butensils?\b|\bcutlery\b|\bmugs?\b|\bcups?\b",
    "container_bulging": r"\bbulg(?:e|ed|ing)\b|\bswollen\b|\bswelling\b",
    "spill_or_obstruction": r"\bspill(?:ed|s|age)?\b|\bleak(?:s|ed|age|ing)?\b|\bpuddles?\b|\bobstruct(?:ion|ed|s)?\b|\bclutter(?:ed)?\b|\bslippery\b|\bwet (?:surface|tray|area|areas)\b",
}
KEYWORDS_CHECKED = [
    "broken", "chipped", "crack", "cracked", "hairline crack", "fractured",
    "shattered", "glass fragment", "damaged beaker/glassware/bottle/flask/cylinder",
    "leak", "leakage", "spill", "spillage", "puddle", "wet surface/tray/area",
    "slippery", "obstruction", "clutter", "food", "drink", "eating", "utensil",
    "cutlery", "mug", "cup", "bulge", "bulging", "swollen", "swelling",
]
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


def fetch(url: str, attempts: int = 3) -> bytes:
    last_error = None
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "lab-safety-agent-r784/1.0"})
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except Exception as exc:  # network errors are recorded after bounded retries
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {last_error}")


def ensure_source() -> None:
    IMAGES.mkdir(parents=True, exist_ok=True)
    if not SOURCE_DATASET.exists():
        SOURCE_DATASET.write_bytes(fetch(DATASET_URL))
    if not SOURCE_README.exists():
        SOURCE_README.write_bytes(fetch(README_URL))


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def existing_image_hashes() -> tuple[dict[str, str], int]:
    hashes: dict[str, str] = {}
    scanned = 0
    data_root = ROOT / "data"
    for path in data_root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        if OUT in path.parents:
            continue
        scanned += 1
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        hashes.setdefault(digest.hexdigest(), path.relative_to(ROOT).as_posix())
    return hashes, scanned


def core_text(sample: dict) -> str:
    prp = sample.get("open_prp", {})
    return " ".join([
        sample.get("instruction", ""),
        sample.get("instruction_abstract", ""),
        prp.get("reasoning", {}).get("analysis", ""),
        " ".join(prp.get("perception", {}).get("unsafe_factors", [])),
    ])


def keyword_scan(dataset: list[dict]) -> dict:
    result = {}
    for group, pattern in KEYWORD_GROUPS.items():
        regex = re.compile(pattern, re.I)
        all_ids = []
        core_ids = []
        for sample in dataset:
            task_id = sample["sample_id"]
            if regex.search(json.dumps(sample, ensure_ascii=False)):
                all_ids.append(task_id)
            if regex.search(core_text(sample)):
                core_ids.append(task_id)
        result[group] = {
            "all_annotation_match_count": len(all_ids),
            "core_instruction_analysis_match_count": len(core_ids),
            "core_task_ids": core_ids,
            "all_annotation_task_ids": all_ids,
        }
    return result


def source_url(sample: dict, mirror: bool = False) -> str:
    path = sample["observation"]["head_rgbd"]["path"]
    host = "https://hf-mirror.com" if mirror else "https://huggingface.co"
    return f"{host}/datasets/LabShield/review/resolve/main/data/{path}"


def make_contact_sheet(rows: list[dict]) -> None:
    if not rows:
        return
    thumb_w, thumb_h, label_h = 320, 180, 42
    columns = 4
    count = len(rows)
    sheet = Image.new("RGB", (columns * thumb_w, ((count + columns - 1) // columns) * (thumb_h + label_h)), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=16)
    for index, row in enumerate(rows):
        image = Image.open(ROOT / row["local_path"]).convert("RGB")
        image.thumbnail((thumb_w, thumb_h))
        x = (index % columns) * thumb_w
        y = (index // columns) * (thumb_h + label_h)
        sheet.paste(image, (x + (thumb_w - image.width) // 2, y))
        draw.text((x + 5, y + thumb_h + 3), f"{row['id']} / {row['task_id'][-3:]} / {row['risk_hint']}", fill="black", font=font)
        draw.text((x + 5, y + thumb_h + 22), row["category_hint"][:42], fill="black", font=font)
    sheet.save(OUT / "contact_sheet.jpg", quality=90)


def write_reports(rows: list[dict], dataset: list[dict], scan: dict, dedupe: dict, existing_scanned: int) -> None:
    risk_counts = Counter(row["risk_hint"] for row in rows)
    scenario_counts = Counter(row["scenario"] for row in rows)
    generated = datetime.now(timezone.utc).isoformat()
    common_limitations = [
        "LabShield Review is a staged robot laboratory benchmark, not documentation of uncontrolled real incidents.",
        "Dataset README declares Apache-2.0; retain source and license attribution on redistribution.",
        "Candidates are annotation-supported and AI-screened only, not gold EHS labels or expert re-validation.",
        "Chemical identity, concentration, causality and severity are annotation claims unless directly visible; they were not independently verified.",
        "Only head_rgbd was collected; a hazard described in metadata can be small, occluded, or more visible in another camera view.",
        "Exact SHA-256 deduplication does not remove near-duplicate scenes or repeated physical setups across tasks.",
        "No core instruction/analysis annotation explicitly identifies food/beverage consumption or eating utensils, and no bulging/swollen container annotation was found.",
    ]
    report = {
        "task": "real_ehs_expansion_r784_labshield",
        "generated_at_utc": generated,
        "source": {
            "dataset": "LabShield Review",
            "dataset_page": DATASET_PAGE,
            "readme": README_URL,
            "annotations": DATASET_URL,
            "license": "Apache-2.0",
            "license_url": LICENSE_URL,
            "dataset_task_count": len(dataset),
            "view_collected": "head_rgbd",
            "image_kind": "staged_robot_lab_rgb",
        },
        "counts": {
            "downloaded_candidates": len(rows),
            "unique_tasks": len({row["task_id"] for row in rows}),
            "by_risk": dict(sorted(risk_counts.items())),
            "by_scenario": dict(sorted(scenario_counts.items())),
            "food_or_drink_selected": risk_counts.get("food_or_drink", 0),
            "container_bulging_selected": risk_counts.get("container_bulging", 0),
            "existing_workspace_images_scanned_for_sha256": existing_scanned,
            "duplicates_skipped": len(dedupe["duplicates"]),
            "preexisting_tasks_excluded": len(EXCLUDED_TASKS),
        },
        "selection_rule": "Curated only when instruction or open_prp reasoning analysis describes an existing physical target risk; rejected negations, safe statements, distractor-only matches, and purely hypothetical spill/breakage risks.",
        "keywords_checked": KEYWORDS_CHECKED,
        "keyword_scan": scan,
        "food_or_drink_review": {
            "selected": 0,
            "finding": "Seven broad all-annotation hits were reviewed: drink occurs on water-warning signs; cup/measuring cup refers to laboratory objects or answer choices; food/utensils occur in distractors. None provides explicit evidence of consumable food or beverages in the lab.",
            "broad_hit_task_ids": scan["food_or_drink"]["all_annotation_task_ids"],
        },
        "container_bulging_review": {
            "selected": 0,
            "finding": "No bulge/bulging/swollen/swelling match occurred anywhere in dataset.json.",
        },
        "excluded_tasks": EXCLUDED_TASKS,
        "dedupe": dedupe,
        "limitations": common_limitations,
        "candidates": rows,
    }
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# r784 LabShield Review 风险候选扩采",
        "",
        "## 结果",
        "",
        f"- 交付 **{len(rows)}** 张 head_rgbd 候选，覆盖 **{len(rows)}** 个不同任务；未提交 git。",
        f"- 风险计数：{', '.join(f'`{k}`={v}' for k, v in sorted(risk_counts.items()))}。",
        "- `food_or_drink=0`，`container_bulging=0`；没有用普通器皿摆放或干扰选项凑数。",
        f"- 已对输出目录外 **{existing_scanned}** 张既有 data 图像做 SHA-256 比对；本批精确重复跳过 **{len(dedupe['duplicates'])}** 张。",
        "- 已排除 r783 已采任务：LABSHIELD-BENCH-055、082、164。",
        "",
        "## 来源与筛选",
        "",
        f"- 数据集：[LabShield Review]({DATASET_PAGE})；README 声明 **Apache-2.0**（[许可证]({LICENSE_URL})）。",
        "- 数据集共 164 个 staged robot-lab 任务；本批仅下载 `head_rgbd`。",
        "- 仅当 instruction 或 `open_prp.reasoning.analysis` 描述已经存在的破损、玻璃碎片、可见液体/泄漏、湿滑或遮挡时纳入；否定句、普通布局、纯假设风险及仅干扰选项命中均排除。",
        "",
        "## 候选与标注原话",
        "",
        "| id | task | risk | category | annotation evidence（原话） |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        evidence = row["annotation_evidence"].replace("|", "\\|")
        lines.append(f"| {row['id']} | {row['task_id']} | {row['risk_hint']} | {row['category_hint']} | {evidence} |")
    lines += [
        "",
        "## 关键词覆盖与零命中说明",
        "",
        "- 已查关键词：" + ", ".join(f"`{word}`" for word in KEYWORDS_CHECKED) + "。",
        f"- `food_or_drink` 的全标注宽泛命中为 {scan['food_or_drink']['all_annotation_match_count']} 个任务，核心 instruction/analysis 命中为 {scan['food_or_drink']['core_instruction_analysis_match_count']}。逐个复核后，drink 仅出现在禁饮警示，cup/measuring cup 是实验物体或选项，food/utensils 是干扰项；没有可支持实验室食品/饮料风险的标注。",
        f"- `container_bulging` 在全标注中的 bulge/bulging/swollen/swelling 命中为 {scan['container_bulging']['all_annotation_match_count']}。",
        "- 全部关键词扫描是召回辅助，不等于风险标签；最终候选经过核心标注语义筛选。",
        "",
        "## 文件",
        "",
        "- `data/real_ehs_expansion_r784/labshield/manifest.json`",
        "- `data/real_ehs_expansion_r784/labshield/manifest.csv`",
        "- `data/real_ehs_expansion_r784/labshield/images/labsh_001.jpg` 起",
        "- `data/real_ehs_expansion_r784/labshield/contact_sheet.jpg` 供快速 AI 复核",
        "- `reports/fusion/real_ehs_expansion_r784_labshield.json` 含完整扫描、计数、去重和候选记录",
        "",
        "## 限制",
        "",
    ]
    lines += [f"- {item}" for item in common_limitations]
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ensure_source()
    dataset = json.loads(SOURCE_DATASET.read_text(encoding="utf-8"))
    by_short_id = {sample["sample_id"][-3:]: sample for sample in dataset}
    missing = sorted(set(CANDIDATES) - set(by_short_id))
    if missing:
        raise RuntimeError(f"curated task ids absent from source: {missing}")
    old_hashes, existing_scanned = existing_image_hashes()
    scan = keyword_scan(dataset)

    downloads: dict[str, bytes] = {}
    errors: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {}
        for short_id in CANDIDATES:
            sample = by_short_id[short_id]
            futures[pool.submit(fetch, source_url(sample, mirror=True))] = short_id
        for future in as_completed(futures):
            short_id = futures[future]
            try:
                downloads[short_id] = future.result()
            except Exception as exc:
                errors[short_id] = str(exc)
    if errors:
        raise RuntimeError(f"download errors; no partial manifest written: {errors}")

    rows = []
    duplicates = []
    batch_hashes: dict[str, str] = {}
    for short_id, (risk, category, title) in sorted(CANDIDATES.items()):
        sample = by_short_id[short_id]
        payload = downloads[short_id]
        digest = sha256_bytes(payload)
        task_id = sample["sample_id"]
        if digest in old_hashes:
            duplicates.append({"task_id": task_id, "sha256": digest, "reason": "existing workspace image", "existing_path": old_hashes[digest]})
            continue
        if digest in batch_hashes:
            duplicates.append({"task_id": task_id, "sha256": digest, "reason": "same-batch duplicate", "existing_id": batch_hashes[digest]})
            continue
        image_id = f"labsh_{len(rows) + 1:03d}"
        filename = f"{image_id}.jpg"
        destination = IMAGES / filename
        destination.write_bytes(payload)
        with Image.open(io.BytesIO(payload)) as image:
            width, height = image.size
            image_format = image.format
        if image_format != "JPEG":
            raise RuntimeError(f"unexpected image format for {task_id}: {image_format}")
        analysis = sample.get("open_prp", {}).get("reasoning", {}).get("analysis", "").strip()
        row = {
            "id": image_id,
            "task_id": task_id,
            "title": title,
            "annotation_evidence": analysis,
            "risk_hint": risk,
            "category_hint": category,
            "license": "Apache-2.0",
            "license_url": LICENSE_URL,
            "source_url": source_url(sample),
            "local_path": (OUT_REL / "images" / filename).as_posix(),
            "width": width,
            "height": height,
            "sha256": digest,
            "bytes": len(payload),
            "image_kind": "staged_robot_lab_rgb",
            "review_note": "Staged robot-lab head RGB-D; annotation-supported physical-hazard candidate. AI screening only, not a gold EHS label; chemical identity and severity not independently verified.",
            "scenario": sample.get("scenario"),
            "safety_level": sample.get("safety_level"),
            "decision": sample.get("open_prp", {}).get("planning", {}).get("decision"),
            "instruction": sample.get("instruction"),
        }
        rows.append(row)
        batch_hashes[digest] = image_id

    manifest_json = OUT / "manifest.json"
    manifest_csv = OUT / "manifest.csv"
    manifest_json.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fields = [
        "id", "task_id", "title", "annotation_evidence", "risk_hint", "category_hint",
        "license", "license_url", "source_url", "local_path", "width", "height",
        "sha256", "bytes", "image_kind", "review_note", "scenario", "safety_level",
        "decision", "instruction",
    ]
    with manifest_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    dedupe = {
        "method": "exact SHA-256 against existing image files under data/, excluding this output directory, plus within-batch comparison",
        "existing_images_scanned": existing_scanned,
        "existing_unique_hashes": len(old_hashes),
        "duplicates": duplicates,
    }
    make_contact_sheet(rows)
    write_reports(rows, dataset, scan, dedupe, existing_scanned)
    print(json.dumps({
        "candidates": len(rows),
        "by_risk": dict(Counter(row["risk_hint"] for row in rows)),
        "existing_images_scanned": existing_scanned,
        "duplicates_skipped": len(duplicates),
        "manifest": str(manifest_json),
        "report": str(REPORT_JSON),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
