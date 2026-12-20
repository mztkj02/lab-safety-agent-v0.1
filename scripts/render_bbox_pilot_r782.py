"""Merge Kimi Code bbox pilot partA/B/C and render overlays for Lead review (r782).
AI pre-annotation only; not GT; not acceptance. Output: merged_boxes_r782.json/csv, overlays/*.jpg, overlay_sheet_*.jpg
"""
from __future__ import annotations
import csv, json, sys
from collections import Counter
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "reports" / "fusion" / "independent_bbox_pilot_r782"
H = ROOT / "data" / "real_ehs_independent_holdout_r781" / "manifest.json"
FR = r"C:\Windows\Fonts\msyh.ttc"; FB = r"C:\Windows\Fonts\msyhbd.ttc"
COL = {"container": (0, 190, 255), "heat_source": (255, 140, 0)}


def main():
    manifest = {x["sample_id"]: x for x in json.loads(H.read_text(encoding="utf-8"))["items"]}
    roster = json.loads((PILOT / "roster.json").read_text(encoding="utf-8"))["items"]
    merged = []; problems = []
    for part in ("A", "B", "C"):
        p = PILOT / f"part{part}_boxes.json"
        if not p.exists(): continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for it in d["items"]:
            sid = it["sample_id"]; img = ROOT / manifest[sid]["image"]
            ok, im = True, None
            try: im = Image.open(img).convert("RGB")
            except Exception as e: problems.append((sid, "open:" + str(e))); continue
            w, h = im.size
            for b in it.get("boxes", []):
                x1, y1, x2, y2 = b["xyxy"]
                if not (0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h): problems.append((sid, "oob:" + str(b["box_id"])))
                if b["label"] not in COL: problems.append((sid, "label:" + str(b["label"])))
                b["_w"], b["_h"] = w, h
            merged.append({"sample_id": sid, "part": part, "image": manifest[sid]["image"], "width": w, "height": h, "gold_status": manifest[sid]["gold_status"], "gold_risk_types": manifest[sid].get("gold_risk_types", ""), "boxes": it.get("boxes", []), "uncertain": it.get("uncertain", []), "notes": it.get("notes", "")})
    # sort per roster
    order = {x["sample_id"]: i for i, x in enumerate(roster)}; merged.sort(key=lambda x: order.get(x["sample_id"], 99))
    counts = Counter(b["label"] for m in merged for b in m["boxes"])
    unc = sum(len(m["uncertain"]) for m in merged)
    # overlay images
    ovdir = PILOT / "overlays"; ovdir.mkdir(exist_ok=True)
    ft = ImageFont.truetype(FB, 20); fs = ImageFont.truetype(FR, 14)
    for m in merged:
        im = Image.open(ROOT / m["image"]).convert("RGB"); w, h = im.size
        # scale for viewing
        sc = min(1.0, 1200.0 / w); ow, oh = int(w * sc), int(h * sc)
        can = im.resize((ow, oh), Image.LANCZOS); dr = ImageDraw.Draw(can)
        for b in m["boxes"]:
            x1, y1, x2, y2 = [int(round(v * sc)) for v in b["xyxy"]]; c = COL.get(b["label"], (255, 0, 255))
            dr.rectangle((x1, y1, x2, y2), outline=c, width=3)
            tag = f"{b.get('label','?')[:1].upper()} {b.get('type','')}"[:38]
            tw = dr.textlength(tag, font=fs)
            ty = max(0, y1 - 18); dr.rectangle((x1, ty, x1 + tw + 6, ty + 18), fill=(0, 0, 0)); dr.text((x1 + 3, ty + 1), tag, font=fs, fill=c)
        for u in m["uncertain"]:
            if u.get("approx_xyxy"):
                x1, y1, x2, y2 = [int(round(v * sc)) for v in u["approx_xyxy"]]; dr.rectangle((x1, y1, x2, y2), outline=(255, 255, 0), width=1)
        # header
        dr.rectangle((0, 0, ow, 26), fill=(0, 0, 0)); dr.text((4, 2), f"{m['sample_id']} | boxes:{len(m['boxes'])} | {dict(Counter(b['label'] for b in m['boxes']))} | uncertain:{len(m['uncertain'])} | AI pre-label ONLY", font=fs, fill=(0, 255, 120))
        can.save(ovdir / f"{m['sample_id']}_boxes.jpg", quality=88)
    # overlay sheets (5 per sheet, 2 cols)
    cw, ch = 900, 760
    for si in range(0, len(merged), 5):
        sub = merged[si:si + 5]; rows = (len(sub) + 1) // 2
        sheet = Image.new("RGB", (2 * cw, rows * ch), (20, 24, 28)); dr = ImageDraw.Draw(sheet)
        for i, m in enumerate(sub):
            r, c = divmod(i, 2); x0, y0 = c * cw, r * ch
            pic = Image.open(ovdir / f"{m['sample_id']}_boxes.jpg"); pic.thumbnail((cw - 8, ch - 30)); sheet.paste(pic, (x0 + (cw - pic.width) // 2, y0 + 28))
            dr.text((x0 + 5, y0 + 4), f"{m['sample_id']} · {len(m['boxes'])} boxes · {dict(Counter(b['label'] for b in m['boxes']))} · uncertain {len(m['uncertain'])}", font=ft, fill=(0, 255, 140))
        sheet.save(PILOT / f"overlay_sheet_{si//5+1}.jpg", quality=86)
    out = {"schema": "independent-bbox-pilot-r782-merged-v1", "created_at": "2026-12-20T19:10:00+08:00", "status": "AI_preannotation_pending_Lead_overlay_and_user_confirmation", "not_gold": True, "parts_present": sorted({m['part'] for m in merged}), "n_images": len(merged), "total_boxes": sum(len(m['boxes']) for m in merged), "counts_by_label": dict(counts), "uncertain_total": unc, "coordinate_problems": problems, "items": merged, "limits": ["Kimi K3.1 Pro vision pre-annotation; NOT human GT; NOT acceptance; do NOT train on these.", "Needs Lead overlay check + user/human confirmation (boxes may be missed/wrong; many crowded bottles uncertain).", "If confirmed, this pilot can seed independent bbox GT; full independent test still needs expansion beyond 15 images."]}
    (PILOT / "merged_boxes_r782.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    with (PILOT / "merged_boxes_r782.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["sample_id", "box_id", "label", "x1", "y1", "x2", "y2", "type", "confidence", "desc"])
        for m in merged:
            for b in m["boxes"]: w.writerow([m["sample_id"], b.get("box_id"), b.get("label"), *b["xyxy"], b.get("type", ""), b.get("confidence", ""), b.get("desc", "")])
    print(json.dumps({"images": len(merged), "boxes": out["total_boxes"], "labels": dict(counts), "uncertain": unc, "problems": problems, "parts": out["parts_present"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
