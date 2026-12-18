#!/usr/bin/env python3
"""Zero-API dry-run of uncertainty-driven active evidence over the 189 existing dev reports."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "src"))
from active_evidence import plan_active_evidence  # noqa: E402

GROUPS = [
    ("clean", "reports/risk_parallel/clean_synthetic_dev_eval_final/multi", 140),
    ("normal", "reports/risk_parallel/normal30_final2/multi", 30),
    ("real_ehs", "reports/risk_parallel/real_ehs_clear_verified_final2/multi", 19),
]
OUT_JSON = ROOT / "reports/fusion/active_evidence_dev_dry_run.json"
OUT_MD = ROOT / "reports/fusion/active_evidence_dev_dry_run.md"
CFG = {"enabled": True}  # module defaults: max_requests=2, uncertain + low_conf(high,<.85) + boundary/occlusion


def load_report(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data.get("findings")
    if not isinstance(rows, list):
        rows = []
        for fr in (data.get("config") or {}).get("rule_findings") or []:
            if isinstance(fr, dict):
                rows.extend(x for x in fr.get("findings") or [] if isinstance(x, dict))
    return data, rows


def summarize(rows, rf, skipped):
    return {
        "findings": len(rows),
        "requests": len(rf),
        "skipped": len(skipped),
        "trigger_rate": round(len(rf) / len(rows), 4) if rows else 0.0,
        "request_reason_codes": dict(Counter(r["reason_code"] for r in rf)),
        "request_risk_types": dict(Counter(r["risk_type"] for r in rf)),
        "skip_reason_codes": dict(Counter(r["reason_code"] for r in skipped)),
    }


def main():
    all_reports = []
    total = {"samples": 0, "samples_with_requests": 0, "findings": 0, "requests": 0, "skipped": 0,
             "images_read": 0, "images_missing": 0,
             "request_reason_codes": Counter(), "request_risk_types": Counter(), "skip_reason_codes": Counter()}
    groups = {}
    per_risk = defaultdict(Counter)
    nobbx_by_risk_status = Counter()
    nobbx_by_group = Counter()
    nobbx_locations = defaultdict(Counter)
    for name, rel, expected in GROUPS:
        files = sorted((ROOT / rel).glob("*_report.json"))
        g = {"expected": expected, "reports": len(files), "samples": 0, "samples_with_requests": 0, "findings": 0,
             "requests": 0, "skipped": 0, "images_read": 0, "images_missing": 0,
             "request_reason_codes": Counter(), "request_risk_types": Counter(), "skip_reason_codes": Counter()}
        for p in files:
            data, rows = load_report(p)
            sid = data.get("sample_id") or p.stem
            ip = Path(str(data.get("input_path") or ""))
            size = None
            try:
                with Image.open(ip) as im:
                    size = list(im.size)
                g["images_read"] += 1
            except Exception:
                g["images_missing"] += 1
            if size is None:
                # No pixel dimensions: planner itself will skip unlocatable items;
                # passing a sentinel would make normalized boxes invalid, so use None and keep no requests.
                plan = plan_active_evidence(rows, None, cfg=CFG)
            else:
                plan = plan_active_evidence(rows, size, cfg=CFG)
            rf, skipped = plan["requests"], plan["skipped"]
            g["samples"] += 1
            g["findings"] += len(rows)
            g["samples_with_requests"] += bool(rf)
            g["requests"] += len(rf)
            g["skipped"] += len(skipped)
            g["request_reason_codes"].update(r["reason_code"] for r in rf)
            g["request_risk_types"].update(r["risk_type"] for r in rf)
            g["skip_reason_codes"].update(x["reason_code"] for x in skipped)
            for x in skipped:
                if x["reason_code"] != "no_reliable_bbox":
                    continue
                ref = x["finding_ref"]
                row = rows[ref["index"]] if ref.get("index", -1) < len(rows) else {}
                rt = str(ref.get("risk_type") or "?")
                st = str(row.get("status") or "?")
                nobbx_by_risk_status[(rt, st)] += 1
                nobbx_by_group[(name, rt, st)] += 1
                nobbx_locations[rt][str(row.get("location") or "?")] += 1
            for r in rf:
                per_risk[r["risk_type"]].update({"requests": 1, "reason_" + r["reason_code"]: 1})
            all_reports.append({"group": name, "sample_id": sid, "image_read": size is not None,
                                "findings": len(rows), "requests": [{k: r.get(k) for k in ("request_id", "reason_code", "risk_type", "bbox")} for r in rf],
                                "skipped_reason_codes": dict(Counter(x["reason_code"] for x in skipped))})
        groups[name] = g
        for k, v in g.items():
            if isinstance(v, Counter):
                total[k].update(v)
            elif k in ("samples", "samples_with_requests", "findings", "requests", "skipped", "images_read", "images_missing"):
                total[k] += v

    def export(d):
        out = {}
        for k, v in d.items():
            if isinstance(v, Counter):
                out[k] = dict(v)
            elif k == "per_risk":
                out[k] = {rk: dict(rv) for rk, rv in v.items()}
            else:
                out[k] = v
        if isinstance(d, dict) and "samples" in d and d["samples"]:
            out["requests_per_100_samples"] = round(d["requests"] / d["samples"] * 100, 2)
            out["samples_with_requests_rate"] = round(d["samples_with_requests"] / d["samples"], 4)
        return out

    results = {
        "schema_version": "active-evidence-dev-dry-run-v1",
        "generated_at": "2026-12-19",
        "scope": "Read-only zero-API dry-run of src.active_evidence.plan_active_evidence on 189 existing dev reports. Enabled=true in memory only; no model calls, no image crop/OCR, no pipeline change. Trigger counts are planning counts, not recall/FPR.",
        "config": CFG,
        "module_defaults": {"max_requests": 2, "max_calls": 4, "max_tokens": 1200, "timeout_s": 8.0, "max_retries_per_request": 1, "low_confidence_threshold": 0.85},
        "groups": {k: export(v) for k, v in groups.items()},
        "overall": export(total),
        "by_risk_type": {k: dict(v) for k, v in sorted(per_risk.items())},
        "no_reliable_bbox_breakdown": {
            "total": sum(nobbx_by_risk_status.values()),
            "by_risk_status": {f"{rt}|{st}": n for (rt, st), n in sorted(nobbx_by_risk_status.items(), key=lambda kv: (-kv[1], kv[0]))},
            "by_group_risk_status": {f"{g}|{rt}|{st}": n for (g, rt, st), n in sorted(nobbx_by_group.items(), key=lambda kv: (-kv[1], kv[0]))},
            "locations_top10_by_risk": {rt: dict(c.most_common(10)) for rt, c in sorted(nobbx_locations.items())},
            "note": "no_reliable_bbox means finding had no usable bbox/bbox_xyxy/zone_bbox/numeric zone; location strings like '图片中心' are NOT treated as reliable geometry. Counts are plan-level diagnostics, not recall/FPR.",
        },
        "samples": all_reports,
        "boundaries": [
            "零 API、零图片裁剪、零 OCR；仅执行纯规划函数 plan_active_evidence。",
            "真实 dev 报告里大量 finding 的 bbox 为空/不合法，因此 no_reliable_bbox 被如实计入；本 dry-run 没有伪造 bbox。",
            "触发/请求数不是收益：没有调用第二意见，也不知道会否带来 ΔTP/ΔFPR。",
            "blind_v1 已冻结 FAIL（42.11% 漏报），不可重跑/调参；blind_v2 临时标签不是金标；shelf 仍 HOLD。",
        ],
    }
    OUT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# 主动取证 dev 零 API dry-run（task-36 follow-up）", "",
        "- 日期：2026-12-19；基线 `73cd3fd` + `6482f0e`", "- 范围：189 份既有 dev 报告只读重放 `plan_active_evidence`；**未调用模型/未裁剪/未改报告/未跑 blind_v1**。", "- 内存配置：`enabled=true`（模块默认 max_requests=2, max_calls=4, max_tokens=1200, timeout_s=8.0, retries=1, low_conf<0.85）；默认仓库配置不变。", "",
        "## 总览", "",
        "| 指标 | 数值 |", "|---|---:|",
    ]
    o = total
    lines += [f"| 报告/样本 | {o['samples']} |", f"| finding 总数 | {o['findings']} |", f"| 产生 ≥1 请求的样本 | {o['samples_with_requests']} ({o['samples_with_requests']/o['samples']*100:.1f}%) |",
              f"| 生成请求（待取证） | {o['requests']}（每100样本 {o['requests']/o['samples']*100:.1f}） |", f"| skipped finding | {o['skipped']} |",
              f"| 成功读取图像尺寸 | {o['images_read']} 份；缺图 {o['images_missing']} 份 |", "", "### 请求触发原因", "", "| reason_code | 请求数 |", "|---|---:|"]
    for k, v in sorted(o["request_reason_codes"].items()): lines.append(f"| {k} | {v} |")
    lines += ["", "### 跳过原因", "", "| reason_code | finding 数 |", "|---|---:|"]
    for k, v in sorted(o["skip_reason_codes"].items()): lines.append(f"| {k} | {v} |")
    lines += ["", "### 请求按风险类型", "", "| risk_type | 请求数 |", "|---|---:|"]
    for k, v in sorted(o["request_risk_types"].items()): lines.append(f"| {k} | {v} |")
    lines += ["", "## 逐组", "", "| 组 | 报告 | finding | 有请求样本 | 请求数 | requests/100样本 | skipped | no_reliable_bbox | max_requests | not_triggered |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name in ("clean", "normal", "real_ehs"):
        g = groups[name]; sk = g["skip_reason_codes"]
        lines.append(f"| {name} | {g['reports']} | {g['findings']} | {g['samples_with_requests']} | {g['requests']} | {g['requests']/g['samples']*100:.1f} | {g['skipped']} | {sk.get('no_reliable_bbox',0)} | {sk.get('max_requests',0)} | {sk.get('not_triggered',0)} |")
    nb = results["no_reliable_bbox_breakdown"]
    lines += ["", "## `no_reliable_bbox` 分布（为什么主动取证还不够）", "", f"合计 **{nb['total']}** 条 finding；按风险类型/状态：", "", "| risk_type | status | 条数 |", "|---|---|---:|"]
    for key, n in nb["by_risk_status"].items():
        rt, st = key.split("|", 1)
        lines.append(f"| {rt} | {st} | {n} |")
    lines += ["", "按样本组：", "", "| 组 | risk_type | status | 条数 |", "|---|---|---|---:|"]
    for key, n in nb["by_group_risk_status"].items():
        part = key.split("|")
        if len(part) == 3:
            lines.append(f"| {part[0]} | {part[1]} | {part[2]} | {n} |")
    lines += ["", "高频 location（仅作诊断，**不当 bbox/zone 使用**）：", ""]
    for rt, locs in nb["locations_top10_by_risk"].items():
        items = "、".join(f"{k}×{v}" for k, v in list(locs.items())[:7])
        lines.append(f"- **{rt}**：{items}")
    lines += ["", "## 结论与边界", "",
              "- 该 dry-run 能回答“有多少不确定项**可定位**且值得定向重问”；不能回答“重问后提升多少召回”。",
              "- 大量 `no_reliable_bbox` 意味着 real 报告的 finding 多数没有可用坐标；接入时靠检测/人员框或明确 zone 才能主动裁剪，不能盲裁。",
              "- 本 dry-run 未使用 API、未改配置；主动取证仍默认 off，待独立 dev shadow A/B 与人工评审（预注册指标：增量 TP/FP、ΔFPR、uncertain转化、调用/token/耗时；建议 ΔTP<2 或 ΔFP>0 即停；不碰 blind_v1）。",
              "", f"- JSON（逐样本请求明细）：`{OUT_JSON.relative_to(ROOT)}`", f"- 脚本：`scripts/active_evidence_dev_dry_run.py`"]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT))
    print("overall", json.dumps({k: (dict(v) if isinstance(v, Counter) else v) for k, v in total.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
