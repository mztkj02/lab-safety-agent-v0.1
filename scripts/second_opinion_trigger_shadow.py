#!/usr/bin/env python3
"""Read-only trigger-rate shadow for a shadow-only second opinion on 189 dev reports.

No network, no models, no report mutation. Not an accuracy evaluation.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROUPS = [
    ("clean", "reports/risk_parallel/clean_synthetic_dev_eval_final/multi", 140),
    ("normal", "reports/risk_parallel/normal30_final2/multi", 30),
    ("real_ehs", "reports/risk_parallel/real_ehs_clear_verified_final2/multi", 19),
]
OUT_JSON = ROOT / "reports/fusion/second_opinion_trigger_shadow.json"
OUT_MD = ROOT / "reports/fusion/second_opinion_trigger_shadow.md"


def load_report(path: Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    findings = data.get("findings")
    if not isinstance(findings, list):
        findings = []
        for frame in (data.get("config") or {}).get("rule_findings") or []:
            if isinstance(frame, dict):
                findings.extend(x for x in frame.get("findings") or [] if isinstance(x, dict))
    return data, findings


def has_conflict(row):
    if str(row.get("disagreement") or "").strip():
        return True
    a, b = row.get("analysis_severity"), row.get("severity")
    return bool(a and b and a != b)


def has_boundary(row):
    if str(row.get("evidence_caveat") or "").strip():
        return True
    text = str(row.get("uncertainty") or "")
    return "证据边界" in text


def triggers(row):
    status = str(row.get("status") or "")
    severity = str(row.get("severity") or "")
    try:
        conf = float(row.get("confidence") or 0.0)
    except (TypeError, ValueError):
        conf = 0.0
    uncertain = status == "uncertain"
    conflict = has_conflict(row)
    boundary = has_boundary(row)
    low = conf < 0.85
    return {
        "A_uncertain_only": uncertain,
        "B_uncertain_or_high_risk_low_conf": uncertain or (status == "confirmed" and severity == "high" and low),
        "C_uncertain_or_conflict_or_boundary": uncertain or conflict or boundary,
        "D_uncertain_or_any_confirmed_low_conf": uncertain or (status == "confirmed" and low),
        "E_any_uncertain_conflict_boundary_low_conf": uncertain or conflict or boundary or low,
    }


def main():
    groups = {}
    overall = {"samples": 0, "findings": 0, "status": Counter(), "severity": Counter(), "confidence_bins": Counter(), "triggers": Counter(), "triggers_by_type": defaultdict(Counter), "calls_per_sample": Counter(), "calls_cap2": Counter()}
    all_samples = []
    for name, rel, expected in GROUPS:
        directory = ROOT / rel
        files = sorted(directory.glob("*_report.json"))
        g = {"expected": expected, "reports": len(files), "samples": 0, "findings": 0, "status": Counter(), "severity": Counter(), "confidence_bins": Counter(), "triggers": Counter(), "calls_per_sample": Counter(), "calls_cap2": Counter(), "triggers_by_type": defaultdict(Counter)}
        for path in files:
            data, findings = load_report(path)
            sid = data.get("sample_id") or path.stem
            g["samples"] += 1
            per_sample_counts = Counter()
            for row in findings:
                g["findings"] += 1
                g["status"][str(row.get("status") or "?")] += 1
                g["severity"][str(row.get("severity") or "?")] += 1
                try:
                    conf = float(row.get("confidence") or 0.0)
                except (TypeError, ValueError):
                    conf = 0.0
                if conf < 0.45:
                    g["confidence_bins"]["<0.45"] += 1
                elif conf < 0.85:
                    g["confidence_bins"]["0.45-<0.85"] += 1
                else:
                    g["confidence_bins"][">=0.85"] += 1
                tr = triggers(row)
                for key, hit in tr.items():
                    if hit:
                        g["triggers"][key] += 1
                        per_sample_counts[key] += 1
            for key, count in per_sample_counts.items():
                g["calls_per_sample"][key] += count
                g["calls_cap2"][key] += min(2, count)
            # by type summary for selected B/C triggers
            for row in findings:
                tr = triggers(row)
                rt = str(row.get("risk_type") or "?")
                for key in ("A_uncertain_only", "B_uncertain_or_high_risk_low_conf", "C_uncertain_or_conflict_or_boundary", "D_uncertain_or_any_confirmed_low_conf"):
                    if tr[key]:
                        g["triggers_by_type"][rt][key] += 1
            all_samples.append({
                "group": name, "sample_id": sid, "findings": len(findings),
                "status": dict(Counter(str(r.get("status") or "?") for r in findings)),
                "trigger_hits": {k: v for k, v in per_sample_counts.items()},
            })
        groups[name] = g
        for key, value in g.items():
            if isinstance(value, Counter):
                overall.setdefault(key, Counter()).update(value)
        overall["samples"] += g["samples"]
        overall["findings"] += g["findings"]
        for rt, counter in g["triggers_by_type"].items():
            overall["triggers_by_type"][rt].update(counter)

    def export_group(g):
        out = {}
        for k, v in g.items():
            if isinstance(v, Counter):
                out[k] = dict(v)
            elif k == "triggers_by_type":
                out[k] = {rt: dict(c) for rt, c in v.items()}
            else:
                out[k] = v
        # rates per 100 samples
        n = g["samples"]
        out["triggers_per_100_samples"] = {k: round(v / n * 100, 2) if n else 0 for k, v in g["triggers"].items()}
        out["calls_if_one_call_per_trigger_per_100_samples"] = {k: round(v / n * 100, 2) if n else 0 for k, v in g["calls_per_sample"].items()}
        return out

    export_overall = export_group(overall)
    results = {
        "schema_version": "second-opinion-trigger-shadow-v1",
        "generated_at": "2026-12-19",
        "scope": "read-only shadow over 189 existing dev reports; triggers only; no second-opinion answers or model calls; not accuracy, not blind test",
        "trigger_definitions": {
            "A_uncertain_only": "status == 'uncertain'",
            "B_uncertain_or_high_risk_low_conf": "A or (status=='confirmed' and severity=='high' and confidence<0.85)",
            "C_uncertain_or_conflict_or_boundary": "A or disagreement nonempty or analysis_severity != severity or evidence_caveat/uncertainty 含证据边界",
            "D_uncertain_or_any_confirmed_low_conf": "A or (status=='confirmed' and confidence<0.85)",
            "E_any_uncertain_conflict_boundary_low_conf": "A or conflict or boundary or confidence<0.85 (宽松上界)",
        },
        "groups": {name: export_group(g) for name, g in groups.items()},
        "overall": export_overall,
        "samples": all_samples,
        "boundaries": [
            "189 份均为开发/既有报告，不是 blind_v1/v2，也不是准确率评测。",
            "触发率仅代表‘如果只对某些 finding 调第二意见，需要调用多少次’，不表示这些调用会带来增量召回；没有自动标注答案、没有 ΔFPR 实测。",
            "触发口径 A–E 是按常见保守边界构造的候选集合，不是已验证策略；正式上线前需 dev A/B + 人工审核。",
            "blind_v1 已冻结 FAIL（42.11% 漏报），不可用于调参或重评；blind_v2 临时标签不是金标。",
            "既有 focused 实验（orchestration_model_design.md 记载：43图20TP/0FN/10FP，入链后7FP、正常误报30.4%）仅作历史参考，不是本 shadow 的对照实验，且属合成/benchmark 口径。",
        ],
    }
    OUT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# 第二意见触发率与 dev A/B 可行性影子（task-27）", "", "- 日期：2026-12-19", "- 分支：`1218noon`，基线 `0a92a32`", "- 范围：**只读**扫描 189 份既有 dev 报告（clean 140 / normal 30 / real EHS 19）；不调模型、不跑盲测、不修改报告。", "- **这不是准确率，也不是第二意见 A/B 结果**；只统计“如果触发，需多少调用”的上界/成本。", "", "## 触发口径", ""]
    for k, v in results["trigger_definitions"].items():
        md.append(f"- **{k}**：{v}")
    md += ["", "## 逐组 statistics", "", "| 组 | 报告 | finding | uncertain | confirmed | rejected | warning |", "|---|---:|---:|---:|---:|---:|---:|"]
    for name in ("clean", "normal", "real_ehs"):
        g = groups[name]
        st = g["status"]
        md.append(f"| {name} | {g['reports']} | {g['findings']} | {st.get('uncertain', 0)} | {st.get('confirmed', 0)} | {st.get('rejected', 0)} | {st.get('warning', 0)} |")
    st = overall["status"]
    md.append(f"| **合计** | **{overall['samples']}** | **{overall['findings']}** | **{st.get('uncertain', 0)}** | **{st.get('confirmed', 0)}** | **{st.get('rejected', 0)}** | **{st.get('warning', 0)}** |")
    md += ["", "## 触发结果（按 finding 计数 / 每100样本）", "", "| 口径 | 命中 finding | 命中率(占finding) | 每100样本触发数 | 189份调用量(1次/触发) | 189份调用量(每样本cap2) |", "|---|---:|---:|---:|---:|---:|"]
    for key in ("A_uncertain_only", "B_uncertain_or_high_risk_low_conf", "C_uncertain_or_conflict_or_boundary", "D_uncertain_or_any_confirmed_low_conf", "E_any_uncertain_conflict_boundary_low_conf"):
        hit = overall["triggers"].get(key, 0)
        n = overall["samples"]
        calls = overall["calls_per_sample"].get(key, 0)
        md.append(f"| {key} | {hit} | {hit / overall['findings'] * 100:.1f}% | {hit / n * 100:.1f} | {calls} | {overall['calls_cap2'].get(key, 0)} |")
    md += ["", "注：每100样本触发数 = 命中 finding 数 / 189 * 100；‘每样本最多2次调用’= 对每份样本取 min(2, 该样本触发 finding 数) 后求和（该列是 189 份样本上的绝对调用数，不是每100样本）。", "", "## 逐组（口径 B：uncertain 或高风险低置信 confirmed）", "", "| 组 | finding | B命中 | B每100样本 | A(uncertain)命中 |", "|---|---:|---:|---:|---:|"]
    for name in ("clean", "normal", "real_ehs"):
        g = groups[name]
        md.append(f"| {name} | {g['findings']} | {g['triggers'].get('B_uncertain_or_high_risk_low_conf', 0)} | {g['triggers'].get('B_uncertain_or_high_risk_low_conf', 0) / g['samples'] * 100:.1f} | {g['triggers'].get('A_uncertain_only', 0)} |")
    md += ["", "## 按风险类型（口径 B）", "", "| 风险类型 | clean | normal | real_ehs | 合计 |", "|---|---:|---:|---:|---:|"]
    for rt in sorted(overall["triggers_by_type"]):
        cols = [groups[n]["triggers_by_type"].get(rt, {}).get("B_uncertain_or_high_risk_low_conf", 0) for n in ("clean", "normal", "real_ehs")]
        md.append(f"| {rt} | {cols[0]} | {cols[1]} | {cols[2]} | {sum(cols)} |")
    md += ["", "## 结论与边界", "",
           "- **可计算的事实**：按 A（只不确定）与 B（不确定或高风险低置信）口径，可立即估算调用量；具体数字见上表（由脚本实算，不是估算）。",
           "- **不能据此宣称收益**：这些是待评估候选；现有报告没有第二意见答案，不能算增量召回/ΔFPR。",
           "- 历史参考：`orchestration_model_design.md` 记载 focused 实验 43 张 20TP/0FN/10FP、入链后 7FP/正常误报 30.4%；属合成/benchmark 口径，不足以证明当前第二意见会有净收益，且不能复活直出 confirmed。",
           "- 下一步（待批准）：选口径 B 做仅 dev 的 shadow A/B：每条触发找第二模型只产 facts/verdict，不升级；记录触发率、增量 TP/FP、ΔFPR、人审标记、调用量/时延、独立 provider 占比；停止条件由 lead 预注册（建议 dev 上若增量 TP<2 或 ΔFP>0 即停）。**不得对 blind_v1 调参**。",
           "", "## 输出", "", f"- JSON: `{OUT_JSON.relative_to(ROOT)}`（含逐样本触发明细，可复跑）", f"- 脚本: `scripts/second_opinion_trigger_shadow.py`"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT))
    print(json.dumps({"overall": {k: v for k, v in export_overall.items() if k in ("samples", "findings", "status", "severity", "triggers", "triggers_per_100_samples", "calls_if_one_call_per_trigger_per_100_samples", "calls_cap2")}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
