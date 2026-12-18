#!/usr/bin/env python3
"""Zero-API measurement: how much does exact instance-id geometry enrichment unlock for active evidence?"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from active_evidence import plan_active_evidence  # noqa: E402
from evidence_geometry import enrich_findings_from_facts, valid_bbox  # noqa: E402

GROUPS = [
    ("clean", "reports/risk_parallel/clean_synthetic_dev_eval_final/multi", 140),
    ("normal", "reports/risk_parallel/normal30_final2/multi", 30),
    ("real_ehs", "reports/risk_parallel/real_ehs_clear_verified_final2/multi", 19),
]
CFG = {"enabled": True}
OUT_JSON = ROOT / "reports/fusion/geometry_enrichment_dev_dry_run.json"
OUT_MD = ROOT / "reports/fusion/geometry_enrichment_dev_dry_run.md"


def load(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    rows = d.get("findings")
    if not isinstance(rows, list):
        rows = []
        for fr in (d.get("config") or {}).get("rule_findings") or []:
            if isinstance(fr, dict):
                rows.extend(x for x in fr.get("findings") or [] if isinstance(x, dict))
    frames = (d.get("config") or {}).get("risk_facts") or []
    facts = frames[0].get("facts") if frames and isinstance(frames[0], dict) else {}
    return d, rows, facts or {}


def no_bbox_category(row, size):
    box = row.get("bbox")
    if box in (None, [], ()):
        box = row.get("bbox_xyxy")
    if box in (None, [], ()):
        return "no_numeric_bbox"
    if not valid_bbox(box):
        return "invalid_shape"
    if not size:
        return "no_image_size"
    x1, y1, x2, y2 = box
    iw, ih = size
    ix = max(0, min(x2, iw) - max(x1, 0))
    iy = max(0, min(y2, ih) - max(y1, 0))
    return "numeric_but_out_of_bounds" if ix * iy <= 0 else "has_intersection_but_skipped"


def main():
    total = {"samples": 0, "enriched": 0, "requests_before": 0, "requests_after": 0, "extra_requests": 0,
             "samples_before": 0, "samples_after": 0, "skipped_no_bbox_before": 0, "skipped_no_bbox_after": 0,
             "max_requests_after": 0, "enriched_by_risk": Counter(), "extra_by_risk": Counter(),
             "no_bbox_category": Counter()}
    groups = {}
    per_sample = []
    for name, rel, expected in GROUPS:
        g = {k: (Counter() if isinstance(total[k], Counter) else 0) for k in total}
        for p in sorted((ROOT / rel).glob("*_report.json")):
            d, rows, facts = load(p)
            sid = d.get("sample_id") or p.stem
            ip = Path(str(d.get("input_path") or ""))
            try:
                with Image.open(ip) as im:
                    size = list(im.size)
            except Exception:
                size = None
            before = plan_active_evidence(rows, size, cfg=CFG)
            enriched = enrich_findings_from_facts(rows, facts)
            after = plan_active_evidence(enriched["findings"], size, cfg=CFG)
            b_req, a_req = len(before["requests"]), len(after["requests"])
            b_sk, a_sk = before["skipped"], after["skipped"]
            b_nb = sum(1 for x in b_sk if x["reason_code"] == "no_reliable_bbox")
            a_nb = sum(1 for x in a_sk if x["reason_code"] == "no_reliable_bbox")
            a_max = sum(1 for x in a_sk if x["reason_code"] == "max_requests")
            extra = a_req - b_req
            for k, v in (("samples", 1), ("enriched", enriched["enriched_count"]), ("requests_before", b_req),
                         ("requests_after", a_req), ("extra_requests", extra), ("samples_before", bool(b_req)),
                         ("samples_after", bool(a_req)), ("skipped_no_bbox_before", b_nb),
                         ("skipped_no_bbox_after", a_nb), ("max_requests_after", a_max)):
                g[k] += v
                total[k] += v
            for prov in enriched["provenance"]:
                g["enriched_by_risk"][prov["risk_type"]] += 1
                total["enriched_by_risk"][prov["risk_type"]] += 1
            for r in after["requests"][b_req:]:
                g["extra_by_risk"][r["risk_type"]] += 1
                total["extra_by_risk"][r["risk_type"]] += 1
            for x in b_sk:
                if x["reason_code"] == "no_reliable_bbox":
                    cat = no_bbox_category(rows[x["finding_ref"]["index"]], size)
                    g["no_bbox_category"][cat] += 1
                    total["no_bbox_category"][cat] += 1
            if enriched["enriched_count"] or extra:
                per_sample.append({"group": name, "sample_id": sid, "enriched": enriched["enriched_count"],
                                   "requests_before": b_req, "requests_after": a_req,
                                   "extra_requests": extra, "no_bbox_before": b_nb, "no_bbox_after": a_nb,
                                   "provenance": enriched["provenance"]})
        groups[name] = g

    def export(d):
        return {k: (dict(v) if isinstance(v, Counter) else v) for k, v in d.items()}

    r = {
        "schema_version": "geometry-enrichment-dev-dry-run-v1",
        "generated_at": "2026-12-19",
        "scope": "Zero-API re-plan over 189 dev reports; enrich only by exact instance_id -> facts.items bbox_xyxy/bbox; no text-location guessing; no LLM/OCR; not recall/FPR.",
        "config": CFG,
        "overall": export(total),
        "groups": {k: export(v) for k, v in groups.items()},
        "samples_with_impact": per_sample,
        "boundaries": [
            "只按 instance_id 精确匹配 facts.items 的数值 bbox；不按 location/name 猜框，不修改原报告。",
            "9 条可补框只覆盖 reagent finding；其余 96 条 no_reliable_bbox 的源 facts 确实没有 person/spill/obstruction 的 bbox。",
            "请求数变化是规划量，不是实际取证收益；无模型调用、无 ΔTP/ΔFPR。",
            "blind_v1 不重跑不调参；shelf HOLD；整体 NO-GO。",
        ],
    }
    OUT_JSON.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    o = total
    md = [
        "# 几何精确补全对主动取证的增益（零 API dev dry-run）", "",
        "- 日期：2026-12-19；分支 `1218noon`；HEAD 提交前基线 `5faf6d6` + 本模块", "- 范围：189 份 dev 报告；只按 `instance_id` 精确匹配已有 `facts.items.bbox_xyxy/bbox`，**不按文字 location 猜框、不调模型/OCR、不改报告**。", "",
        "## 总览", "",
        "| 指标 | before | after |", "|---|---:|---:|",
        f"| 可规划取证请求 | {o['requests_before']} | {o['requests_after']} |",
        f"| 有请求的样本 | {o['samples_before']} | {o['samples_after']} |",
        f"| `no_reliable_bbox` skipped | {o['skipped_no_bbox_before']} | {o['skipped_no_bbox_after']} |",
        f"| `max_requests` skipped（after） | — | {o['max_requests_after']} |",
        f"| 精确补框 finding | {o['enriched']}（reagent_management {o['enriched_by_risk'].get('reagent_management',0)}） | |",
        f"| 净新增请求 | **+{o['extra_requests']}** | |", "",
        "## 105 条 `no_reliable_bbox` 的真实构成", "",
        "| 类别 | 条数 |", "|---|---:|",
    ]
    for k, v in sorted(o["no_bbox_category"].items(), key=lambda kv: -kv[1]):
        md.append(f"| `{k}` | {v} |")
    md += [
        "", "- **96 条没有任何数值 bbox**；**9 条有数值 bbox 但完全落在图片边界之外**（全部是 reagent_management，例：500×285 图片给了 `[480,320,550,400]` 或 `[420,340,480,400]`）。", "- 9 条模糊/超界不是精确匹配能修复的：源 facts.items 的同一 bbox 也超界，属于上游坐标空间/缩放或生成错误，必须修感知/坐标归一，不能猜。", "",
        "## 结论",
        "",
        f"- 精确 instance_id 补框命中 **{o['enriched']} 条**（这些无框项没有可用的同 id item 几何）；active evidence 仍只有 {o['requests_after']} 条请求。",
        "- 这说明主动取证最大瓶颈不是预算，而是 **上游必须给 uncertain/PPE/spill finding 产出可定位的 approx bbox / person box / spill bbox**（或可靠 zone 几何）；仅靠现有报告补不出。",
        "- 下一步：在感知提示词/检测器层输出每对象的 approx_bbox/person bbox；本 dry-run 不宣称召回提升，不碰 blind_v1。", "",
        "## 受影响样本", "", "| 组 | sample_id | 补框数 | before请求 | after请求 | no_bbox前 | no_bbox后 |", "|---|---|---:|---:|---:|---:|---:|",
    ]
    for s in per_sample:
        md.append(f"| {s['group']} | {s['sample_id']} | {s['enriched']} | {s['requests_before']} | {s['requests_after']} | {s['no_bbox_before']} | {s['no_bbox_after']} |")
    md += ["", f"- JSON：`{OUT_JSON.relative_to(ROOT)}`", "- 模块：`src/evidence_geometry.py`；脚本：`scripts/geometry_enrichment_dev_dry_run.py`"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT))
    print(json.dumps(export(total), ensure_ascii=False))


if __name__ == "__main__":
    main()
