#!/usr/bin/env python3
"""A1-D real OCR crop feasibility probe (zero API, non-blind dev only).

Crops every unique risk-bound object from the A4 independent vision guard inventory
(normalized bboxes validated inside the original image), runs local RapidOCR on raw crops,
and reports readable text/lines. No GT inference, no blind_v1, no model tuning.
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from crop_ocr_reentry import RapidOCRCropReader, _normalize_ocr_result  # noqa: E402

FUS = ROOT / "reports/fusion"
A4 = FUS / "a4_independent_vision_dev_probe.json"
GLM = FUS / "dev_prompt_guard_shadow.json"
OUT_JSON = FUS / "a1_d_real_ocr_crop_probe.json"
OUT_MD = FUS / "a1_d_real_ocr_crop_probe.md"
MAX_CROPS = 200


def main():
    t0 = time.time()
    a4 = json.loads(A4.read_text(encoding="utf-8"))
    glm = json.loads(GLM.read_text(encoding="utf-8"))
    img_map = {s["sample_id"]: s["image"]["path"] for s in glm.get("samples") or []}
    reader = RapidOCRCropReader()
    out = {"schema": "a1-d-real-ocr-crop-probe-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "scope": "Non-blind A4 dev 8 frames; crops = A4 independent guard risk-bound objects; raw crop only, no upscaling/tuning; local RapidOCR zero API; feasibility only, not recall/accuracy.",
           "a4_source": str(A4.relative_to(ROOT)), "reader": "RapidOCRCropReader (RapidOCR lazy)", "max_crops": MAX_CROPS,
           "samples": [], "blocks": [], "summary": {}}
    blocks = out["blocks"]
    total_crops = accepted_crops = total_lines = 0
    for s in a4.get("samples") or []:
        sid = s["sample_id"]; g = s.get("guard") or {}
        img_path = Path(img_map.get(sid, ""))
        entry = {"sample_id": sid, "group": s.get("group"), "risk_candidates": list(s.get("risk_candidates") or []), "objects": []}
        if not img_path.exists():
            entry["error"] = "missing_image"; out["samples"].append(entry); continue
        with Image.open(img_path) as im0:
            im = im0.convert("RGB")
        w, h = im.size
        inv = {str(o.get("id")): o for o in g.get("inventory") or [] if isinstance(o, dict)}
        used = set()
        for rt in g.get("risk_candidates") or []:
            cell = (g.get("class_checks") or {}).get(rt) or {}
            for oid in cell.get("valid_object_ids") or []:
                oid = str(oid)
                if oid in used or oid not in inv or total_crops >= MAX_CROPS:
                    continue
                used.add(oid); o = inv[oid]; bb = o.get("bb")
                obj = {"item_id": oid, "risk_types": [rt], "category": o.get("category"), "label_claimed": o.get("label"),
                       "evidence_claimed": str(o.get("evidence") or "")[:100], "bb_norm": bb}
                if not (isinstance(bb, list) and len(bb) == 4 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in bb)):
                    obj["status"] = "rejected_bbox_invalid"; entry["objects"].append(obj); continue
                x1, y1, x2, y2 = [float(v) for v in bb]
                if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
                    obj["status"] = "rejected_bbox_out_of_bounds"; entry["objects"].append(obj); continue
                box = (int(math.floor(x1 * w)), int(math.floor(y1 * h)), int(math.ceil(x2 * w)), int(math.ceil(y2 * h)))
                if box[2] - box[0] < 2 or box[3] - box[1] < 2:
                    obj["status"] = "rejected_too_small"; entry["objects"].append(obj); continue
                total_crops += 1
                try:
                    t1 = time.time(); raw_res = reader(im.crop(box)); ms = int((time.time() - t1) * 1000)
                except Exception as exc:  # noqa: BLE001
                    obj.update({"status": "ocr_error", "error": f"{type(exc).__name__}:{str(exc)[:160]}"}); entry["objects"].append(obj); continue
                lines, rejected, err = _normalize_ocr_result(raw_res, 0.70)
                obj.update({"bbox_px": list(box), "crop_w": box[2] - box[0], "crop_h": box[3] - box[1], "elapsed_ms": ms,
                            "raw_rows": len(raw_res) if isinstance(raw_res, (list, tuple)) else None,
                            "accepted_lines": lines, "rejected_counts": rejected, "normalize_error": err})
                if lines:
                    accepted_crops += 1; total_lines += len(lines); obj["status"] = "accepted_readable_text"
                else:
                    obj["status"] = "no_readable_ocr_text"
                entry["objects"].append(obj)
                print(f"[{total_crops}] {sid} {rt} {oid} {o.get('category')} box={box} ms={ms} raw={obj['raw_rows']} accepted={len(lines)} text={' | '.join(l['text'] for l in lines)[:60]}", flush=True)
        out["samples"].append(entry)
    out["summary"] = {"samples": len(out["samples"]), "crops_attempted": total_crops, "crops_with_readable_text": accepted_crops,
                      "accepted_lines": total_lines, "elapsed_s": round(time.time() - t0, 2),
                      "object_status_counts": _counts(o.get("status") for e in out["samples"] for o in e["objects"]),
                      "risk_types": _counts(rt for e in out["samples"] for o in e["objects"] for rt in o["risk_types"])}
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# A1-D 真实 RapidOCR crop 可行性探针（零 API，非盲 dev 8 图）", "",
          f"- 日期：{out['generated_at']}；裁图来源：A4 独立视觉 guard 的 risk-bound objects（原图归一化bb边界校验）；raw crop，无放大/无调阈值；本地 RapidOCR；**只验D原料是否可读，不是召回/准确率**。",
          f"- 汇总：**{out['summary']}**", "",
          "| sample | 组 | 绑定对象候选 | 有可读文字 | 读出行 |", "|---|---|---:|---:|---|"]
    for e in out["samples"]:
        objs = e.get("objects") or []
        md.append(f"| {e['sample_id']} | {e.get('group')} | {len(objs)} | {sum(1 for o in objs if o.get('accepted_lines'))} | {sum(len(o.get('accepted_lines') or []) for o in objs)} |")
    md += ["", "## 有可读文字的 crop（若有）", ""]
    any_read = False
    for e in out["samples"]:
        for o in e.get("objects") or []:
            if o.get("accepted_lines"):
                any_read = True
                md.append(f"- {e['sample_id']} / {o['item_id']} / {','.join(o['risk_types'])} / {o.get('category')} / label_claimed={o.get('label_claimed')} / evidence_claimed={o.get('evidence_claimed')}: " + "; ".join(f"{l['text']}({l['confidence']})" for l in o["accepted_lines"]))
    if not any_read:
        md.append("- **无**：所有候选对象 raw crop 经 RapidOCR 均无通过 ≥0.70/非占位过滤的可读文字。")
    md += ["", "## 逐对象状态", "", "| sample | item | risk_types | category | claimed label | bb_px | crop | ms | status | raw rows | readable |", "|---|---|---|---|---|---|---|---:|---|---:|---|"]
    for e in out["samples"]:
        for o in e.get("objects") or []:
            md.append(f"| {e['sample_id']} | {o['item_id']} | {','.join(o['risk_types'])} | {o.get('category')} | {o.get('label_claimed')} | {o.get('bbox_px')} | {o.get('crop_w')}x{o.get('crop_h')} | {o.get('elapsed_ms')} | {o.get('status')} | {o.get('raw_rows')} | {len(o.get('accepted_lines') or [])} |")
    md += ["", "## 结论边界",
           "- 这是**A4独立模型候选区域**的 crop OCR，不等于最优标签区域 crop；若读不出，D用这些box无料；可尝试让第二意见专门给标签bbox或更高清原图，但不能把读不出当标签缺失。",
           "- 不修改任何配置/默认/规则/权重；未碰blind_v1；不是准确率验收。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT), "summary", json.dumps(out["summary"], ensure_ascii=False), flush=True)


def _counts(values):
    d = {}
    for v in values:
        k = str(v); d[k] = d.get(k, 0) + 1
    return d


if __name__ == "__main__":
    main()
