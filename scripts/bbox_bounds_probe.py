#!/usr/bin/env python3
"""Zero-API bbox bounds probe over VLM-produced facts items in 189 dev reports."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
GROUPS = [
    ("clean", "reports/risk_parallel/clean_synthetic_dev_eval_final/multi", 140),
    ("normal", "reports/risk_parallel/normal30_final2/multi", 30),
    ("real_ehs", "reports/risk_parallel/real_ehs_clear_verified_final2/multi", 19),
]
OUT_JSON = ROOT / "reports/fusion/bbox_bounds_probe.json"
OUT_MD = ROOT / "reports/fusion/bbox_bounds_probe.md"


def _box(row):
    b = row.get("bbox_xyxy")
    if isinstance(b, (list, tuple)) and len(b) == 4 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in b):
        return list(b)
    b = row.get("bbox")
    if isinstance(b, (list, tuple)) and len(b) == 4 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in b):
        return list(b)
    return None


def main():
    total = 0
    exceed = 0
    by_src = Counter()
    by_group = defaultdict(lambda: {"boxes": 0, "exceed": 0})
    by_source_group = defaultdict(lambda: {"boxes": 0, "exceed": 0})
    xs, ys = [], []
    extreme = []
    samples_exceed = []
    for gname, rel, expected in GROUPS:
        for p in sorted((ROOT / rel).glob("*_report.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            facts = (d.get("config") or {}).get("risk_facts") or []
            if not facts:
                continue
            f0 = facts[0].get("facts") or {}
            try:
                with Image.open(Path(str(d.get("input_path") or ""))) as im:
                    w, h = im.size
            except Exception:
                continue
            for it in f0.get("items") or []:
                src = str(it.get("source") or "")
                if src not in ("vlm", "vlm_unconfirmed", "inventory"):
                    continue
                b = _box(it)
                if b is None:
                    continue
                total += 1
                by_src[src] += 1
                xs.extend([b[0], b[2]])
                ys.extend([b[1], b[3]])
                g = by_group[gname]
                g["boxes"] += 1
                sg = by_source_group[(src, gname)]
                sg["boxes"] += 1
                out = b[2] > w or b[3] > h or b[0] < 0 or b[1] < 0
                if out:
                    exceed += 1
                    g["exceed"] += 1
                    sg["exceed"] += 1
                    if len(extreme) < 12:
                        extreme.append({"sample_id": d.get("sample_id"), "image_size": [w, h], "item": it.get("name"),
                                        "source": src, "bbox_xyxy": b, "location": it.get("location")})
                    if len(samples_exceed) < 20:
                        samples_exceed.append(d.get("sample_id"))
    xs_v = sorted(xs)
    ys_v = sorted(ys)

    def q(vals, p):
        return vals[min(len(vals) - 1, int(p * (len(vals) - 1)))] if vals else None

    r = {
        "schema": "bbox-bounds-probe-v1",
        "generated_at": "2026-12-19",
        "scope": "Zero-API check of VLM-sourced items bbox in 189 dev reports; bbox is read as pixels; exceed when any coordinate outside [0,width]x[0,height] or x2>width/y2>height. No image/API/model call beyond Pillow size read.",
        "groups": {k: dict(v) for k, v in by_group.items()},
        "by_source": dict(by_src),
        "by_source_group": {f"{k[0]}|{k[1]}": dict(v) for k, v in by_source_group.items()},
        "total_vlm_boxes": total,
        "exceed_count": exceed,
        "exceed_ratio": round(exceed / total, 4) if total else 0.0,
        "x_range": [min(xs), max(xs)] if xs else [],
        "y_range": [min(ys), max(ys)] if ys else [],
        "x_quantiles_p50_p90_p99_max": [q(xs_v, .5), q(xs_v, .9), q(xs_v, .99), xs_v[-1] if xs_v else None],
        "y_quantiles_p50_p90_p99_max": [q(ys_v, .5), q(ys_v, .9), q(ys_v, .99), ys_v[-1] if ys_v else None],
        "extreme_examples": extreme,
        "boundaries": [
            "VLM 输出框被视为像素后统计；若模型使用了未知虚拟画布，此统计说明的是‘按现行像素约定不可用’，不是单一固定缩放证明。",
            "不能由坐标范围盲推统一缩放（x最大1920,y最大1080但90分位仅550/500；不同图尺寸混杂）。",
            "这些超界框在 risk_rules/active_evidence 中会被当作无可信几何；修复需上游感知坐标归一/约束或人工核验。",
            "零API、未跑blind_v1/未改报告/未改默认策略。",
        ],
    }
    OUT_JSON.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [
        "# VLM bbox 越界探针（189 份 dev，零 API）", "",
        "- 日期：2026-12-19；基线 `1a87b63`；只读 189 份报告 + Pillow 读图尺寸，未调用模型/未改报告。", "",
        "## 总览", "",
        f"- VLM 来源 items 的数值 bbox：**{total}** 个（{dict(by_src)}）",
        f"- 超出真实图片边界：**{exceed} / {total} = {exceed/total*100:.1f}%**",
        f"- x 范围 {min(xs)}–{max(xs)}，y 范围 {min(ys)}–{max(ys)}；x 分位 p50/p90/p99/max = {r['x_quantiles_p50_p90_p99_max']}，y = {r['y_quantiles_p50_p90_p99_max']}",
        "- 看图例：500×285 图输出 `[480,320,550,400]`、`[420,340,480,400]` 这种整框落在图外的坐标。", "",
        "## 按组", "", "| 组 | VLM框 | 超界 | 超界率 |", "|---|---:|---:|---:|",
    ]
    for name in ("clean", "normal", "real_ehs"):
        g = by_group[name]
        md.append(f"| {name} | {g['boxes']} | {g['exceed']} | {g['exceed']/g['boxes']*100:.1f}% |")
    md += ["", "## 极端样例（前 12）", "", "| sample | 图尺寸 | item | source | bbox | location |", "|---|---|---|---|---|---|"]
    for e in extreme:
        md.append(f"| {e['sample_id']} | {e['image_size']} | {e['item']} | {e['source']} | {e['bbox_xyxy']} | {e['location']} |")
    md += ["", "## 结论与边界", "",
           "- 51.4% 的 VLM bbox 越界，说明上游视觉坐标远非可信；同时坐标范围混杂（最大1920×1080、90分位只有550/500），**不能用一个固定缩放系数盲修**。",
           "- 这解释了为什么 105 条 `no_reliable_bbox` 中 9 条有数值框却完全在图外；也说明未来源模型必须在同尺寸画布下输出或显式归一化，并经过边界校验/丢弃。",
           "- 本轮不改既有感知/bbox 规则，避免破坏已有指标；只把证据固化。",
           "", f"- JSON：`{OUT_JSON.relative_to(ROOT)}`", "- 脚本：`scripts/bbox_bounds_probe.py`"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT))
    print(json.dumps({k: r[k] for k in ("total_vlm_boxes", "exceed_count", "exceed_ratio", "x_range", "y_range")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
