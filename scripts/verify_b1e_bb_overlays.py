#!/usr/bin/env python3
"""Render B1e pilot bboxes over source images and replay through facts_v2_guard."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from facts_v2_guard import guard_facts_response  # noqa: E402

RAW = ROOT / "reports/fusion/prompt_ab_compact_bb_evidence_pilot_work/raw_responses.json"
OUT_DIR = ROOT / "reports/fusion/prompt_ab_compact_bb_evidence_pilot_work/overlays"
REPORT_JSON = ROOT / "reports/fusion/prompt_ab_compact_bb_evidence_spotcheck.json"
SYNTH = ROOT / "data/synth"
COLORS = ["#ff3030", "#00a651", "#0066ff", "#ff9900", "#aa33cc", "#00bcd4", "#cc3366", "#666600"]
SAMPLES = ["synth_flammable_near_heat_02", "synth_reagent_management_01", "synth_confuse_03", "synth_confuse_02"]


def main():
    data = json.loads(RAW.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for sample in SAMPLES:
        for rnd in (1, 2):
            tag = f"B1e_{sample}_r{rnd}"
            rec = data.get(tag) or {}
            obj = rec.get("parsed") if isinstance(rec, dict) else None
            if not isinstance(obj, dict):
                text = rec.get("raw") if isinstance(rec, dict) else None
                try:
                    obj = json.loads(text) if isinstance(text, str) else None
                except Exception:
                    obj = None
            if not isinstance(obj, dict):
                rows.append({"tag": tag, "status": "missing_or_unparsed"})
                continue
            guard = guard_facts_response(json.dumps(obj, ensure_ascii=False), finish_reason="stop")
            item = {"tag": tag, "sample": sample, "round": rnd, "guard_status": guard["status"],
                    "parse_ok": guard["parse_ok"], "risk_candidates": guard["risk_candidates"],
                    "needs_human_review": guard["needs_human_review"],
                    "violations_nonzero": {k: v for k, v in guard["violations"].items() if v},
                    "objects": []}
            for i, ob in enumerate(guard["inventory"]):
                item["objects"].append({k: ob.get(k) for k in ("id", "region", "category", "flags", "label", "bb", "evidence_missing", "evidence")})
            rows.append(item)
            if rnd != 2:
                continue
            src = SYNTH / f"{sample}.jpg"
            if not src.exists():
                item["overlay_error"] = "image_missing"
                continue
            with Image.open(src) as im:
                base = im.convert("RGB")
                w, h = base.size
                scale = 2 if max(w, h) < 800 else 1
                canvas = base.resize((w * scale, h * scale)) if scale != 1 else base.copy()
            draw = ImageDraw.Draw(canvas)
            try:
                font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 18 if scale == 2 else 13)
            except Exception:
                font = ImageFont.load_default()
            for i, ob in enumerate(guard["inventory"]):
                bb = ob.get("bb")
                if not bb:
                    continue
                x1, y1, x2, y2 = [int(round(v * (w if j % 2 == 0 else h) * scale)) for j, v in enumerate(bb)]
                color = COLORS[i % len(COLORS)]
                draw.rectangle([x1, y1, x2, y2], outline=color, width=4 if scale == 2 else 3)
                label = f'{ob["id"]} {ob["region"]} {ob["category"]}'[:36]
                ty = max(0, y1 - 22)
                tw = draw.textlength(label, font=font)
                draw.rectangle([x1, ty, x1 + tw + 6, ty + 21], fill=color)
                draw.text((x1 + 3, ty + 1), label, fill="white", font=font)
            out = OUT_DIR / f"{sample}_r2_overlay.png"
            canvas.save(out)
            item["overlay"] = str(out.relative_to(ROOT))
            # bbox area occupancy summary (normalized)
            item["bb_area_fracs"] = {ob["id"]: round((ob["bb"][2] - ob["bb"][0]) * (ob["bb"][3] - ob["bb"][1]), 4) for ob in guard["inventory"] if ob.get("bb")}
    report = {
        "schema": "b1d-bb-spotcheck-v1", "generated_at": "2026-12-19",
        "scope": "Overlay B1e round2 bb on 4 synthetic images + facts_v2_guard replay on both rounds; visual alignment assessment is manual/informational, no localization gold.",
        "overlays_dir": str(OUT_DIR.relative_to(ROOT)), "rows": rows,
    }
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", REPORT_JSON.relative_to(ROOT))
    for item in rows:
        print(item["tag"], item.get("guard_status"), "candidates", item.get("risk_candidates"),
              "objs", len(item.get("objects", [])), "viol", item.get("violations_nonzero"), "overlay", item.get("overlay"))


if __name__ == "__main__":
    main()
