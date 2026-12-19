#!/usr/bin/env python3
"""Run A3 local lanes on user-labeled #01-#15 images (numeric container/heat labels) and evaluate vs human counts.

Zero API, existing weights, same lane settings as a3_container_recall_baseline (default conf).
Writes reports/fusion/a3_labeled_lanes_13.json and a3_labeled_scene_eval_15.json; does NOT overwrite original baseline.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import a3_container_recall_baseline as base  # noqa: E402
from a3_eval_container_recall import evaluate  # noqa: E402

FUS = ROOT / "reports/fusion"
LABELS = FUS / "a3_labeling_filled.csv"
LANES_OUT = FUS / "a3_labeled_lanes_43.json"
EVAL_OUT = FUS / "a3_labeled_scene_eval_45.json"
EVAL_MD = FUS / "a3_labeled_scene_eval_45.md"


def numeric(v):
    s = str(v or "").strip().lower()
    if s in ("", "unknown", "na", "n/a", "none", "null"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def main():
    rows = list(csv.DictReader(LABELS.open(encoding="utf-8-sig")))
    selected = []
    for r in rows:
        c = numeric(r.get("container_count_gt")); h = numeric(r.get("heat_source_count_gt"))
        if c is not None or h is not None:
            p = ROOT / r["image_path"]
            if p.exists():
                selected.append({"name": p.name, "source": "real_ehs_curated", "path": str(p), "exists": True,
                                 "contact_index": r["contact_index"], "container_gt": c, "heat_gt": h})
    print("selected", len(selected), [(x["contact_index"], x["name"]) for x in selected], flush=True)
    report = {"task": "round709 A3 labeled scene-count lane run (user #01-#15 numeric labels only)",
              "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "protection": {"blind_v1_touched": False, "cloud_api_called": False, "src_or_weights_modified": False, "read_only_inference": True},
              "images_selected": selected, "lanes": {}, "blocks": [], "notes": []}
    print("avail_gb_start", round(base.avail_gb(), 2), "min_avail_override", base.MIN_AVAIL_GB, flush=True)
    base.avail_gb  # ensure module loaded
    base.run_ocr_lane(selected, report)
    LANES_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("after ocr blocks", len(report["blocks"]), "avail", round(base.avail_gb(), 2), flush=True)
    base.run_yolo_lane(selected, report, "lab_items_yolo", ROOT / "models" / "lab_items_yolo.pt", None, "自训90+类实验室物品模型")
    LANES_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("after lab blocks", len(report["blocks"]), "avail", round(base.avail_gb(), 2), flush=True)
    base.run_yolo_lane(selected, report, "yolo11n_coco_proxy", ROOT / "models" / "yolo11n.pt", base.COCO_PROXY, "COCO 预训练，仅统计 bottle/cup/wine glass 作容器代理")
    LANES_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("after proxy blocks", len(report["blocks"]), "avail", round(base.avail_gb(), 2), flush=True)
    res = evaluate(LABELS, LANES_OUT)
    EVAL_OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print("eval status", res.get("status"), "labels", res.get("label_rows"), "labeled", res.get("labeled_rows"), flush=True)
    for k, v in (res.get("metrics") or {}).items():
        if isinstance(v, dict):
            print(k, {kk: v.get(kk) for kk in ("images_evaluated", "tp", "fp", "fn", "precision", "recall", "f1", "images_not_in_baseline")}, flush=True)
    _write_md(report, res)


def _write_md(report, res):
    md = ["# A3 人工标注 #01–#45 场景计数评估（本地lane补跑，零API）", "",
          f"- 日期：{report['generated_at']}；标注：`a3_labeling_filled.csv`（用户微信，非盲dev，#01–#45）；lane：lab_items_yolo / yolo11n COCO proxy / RapidOCR（同基线默认conf，不调阈值）；**场景计数粗评、非bbox IoU、非盲测验收**。",
          f"- 选中含数值标签的图：{len(report['images_selected'])}张；blocks={len(report['blocks'])}：{report['blocks']}", ""]
    for k, v in (res.get("metrics") or {}).items():
        if not isinstance(v, dict):
            md.append(f"- **{k}**：{v}"); continue
        md += [f"## {k}", "", f"- images_evaluated={v.get('images_evaluated')}；TP={v.get('tp')} FP={v.get('fp')} FN={v.get('fn')}；Precision={v.get('precision')} Recall={v.get('recall')} F1={v.get('f1')}",
               f"- images_not_in_baseline={v.get('images_not_in_baseline')}", "", "| image | gt | pred | tp | fp | fn |", "|---|---:|---:|---:|---:|---:|"]
        for row in v.get("per_image") or []:
            md.append(f"| {row['image']} | {row['gt']} | {row['pred']} | {row['tp']} | {row['fp']} | {row['fn']} |")
        md.append("")
    md += ["## 边界", "- 用户已标#01–#45：容器数值37行（其中7行≈为用户近似估计、approx_user_wechat）、热源数值43行（≈近似行亦计入）；container unknown行（#02/#04/#05/#06/#07/#12/#13）与无数值#15未参与；不是整体A3验收；active heat基线无输出仍未评测。", "- 不调阈值/不训练/不碰blind_v1；不把场景计数粗评当对象级mAP/召回。"]
    EVAL_MD.write_text("\n".join(md) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
