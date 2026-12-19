"""Structure KimiCode's 45-image 7-risk visual audit as AI risk labels v1.

AI REVIEW ONLY — not human gold, not risk_types_gt, never written to CSV/gold.
"""
from __future__ import annotations
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
TYPES = ["ppe_missing", "reagent_management", "flammable_near_heat", "food_or_drink",
         "spill_or_obstruction", "packaging_damage", "container_bulging"]
audit = json.loads((F / "kimi_risk_type_audit_r746.json").read_text(encoding="utf-8"))
a3rows = {r["contact_index"]: r for r in csv.DictReader((F / "a3_labeling_filled.csv").open(encoding="utf-8-sig"))}
heat_cmp = {x["contact_index"]: x for x in audit.get("a3_heat_comparison", [])}
out_rows = []
for img in audit["images"]:
    ci = img["contact_index"]
    per = img.get("per_type") or {}
    a3 = a3rows.get(ci, {})
    yes = [t for t in TYPES if (per.get(t) or {}).get("verdict") == "yes"]
    partial = [t for t in TYPES if (per.get(t) or {}).get("verdict") == "partial"]
    unable = [t for t in TYPES if (per.get(t) or {}).get("verdict") == "unable_to_check"]
    hc = heat_cmp.get(ci)
    out_rows.append({
        "contact_index": ci,
        "image": img.get("image"),
        "ai_risk_types_yes": yes,
        "ai_risk_types_partial": partial,
        "ai_risk_types_unable_to_check": unable,
        "ai_active_heat": img.get("active_heat"),
        "ai_overall_confidence": img.get("overall_confidence"),
        "ai_notes": img.get("notes"),
        "ai_evidence_by_type": {t: {
            "verdict": (per.get(t) or {}).get("verdict"),
            "confidence": (per.get(t) or {}).get("confidence"),
            "evidence": (per.get(t) or {}).get("evidence"),
        } for t in TYPES},
        "a3_container_count_gt": a3.get("container_count_gt", ""),
        "a3_heat_source_count_gt": a3.get("heat_source_count_gt", ""),
        "a3_active_heat_visible": a3.get("active_heat_visible", ""),
        "a3_heat_active_vs_ai": hc,
        "review_flags": [],
        "source": "kimi-k3.1-pro vision audit of 45 real_ehs_curated images (task-99/r746)",
    })

# Structured review-priority flags (advisory only; never auto-writes A3/AI gold).
for r in out_rows:
    ci = r["contact_index"]
    if r["ai_active_heat"].get("status") == "yes" and str(r["a3_active_heat_visible"]).lower() not in ("true", "1", "yes"):
        r["review_flags"].append("AI_active_yes_vs_A3_not_true")
    if r["ai_active_heat"].get("status") == "unclear" and str(r["a3_active_heat_visible"]).lower() in ("true", "1", "yes"):
        r["review_flags"].append("AI_active_unclear_vs_A3_true")
    if ci in ("#04", "#20") and r["ai_active_heat"].get("status") in ("yes", "unclear"):
        r["review_flags"].append("A3_heat_metadata_possible_omission")
    if ci in ("#21", "#44"):
        r["review_flags"].append("pure_obstruction_no_liquid_new_category_candidate")
    if ci in ("#27", "#29"):
        r["review_flags"].append("severe_deformation_under_7A_do_not_change_container_count")
    if r["ai_risk_types_yes"]:
        r["review_flags"].append("has_AI_yes_risk")

summary = {
    "schema": "a3-ai-risk-labels-v1",
    "reviewer": "kimi-k3.1-pro",
    "source_audit": "kimi_risk_type_audit_r746.json",
    "ai_review_not_human_gold": True,
    "not_risk_types_gt": True,
    "not_acceptance": True,
    "authorized_by_user": True,
    "coverage": audit.get("coverage"),
    "per_type_counts": audit.get("summary", {}).get("per_type_counts"),
    "active_heat_counts": audit.get("summary", {}).get("active_heat_counts"),
    "total_yes_findings": audit.get("summary", {}).get("total_yes_findings"),
    "images_with_yes": audit.get("summary", {}).get("images_with_yes"),
    "per_type_partial_counts": {t: sum(1 for r in out_rows if t in r["ai_risk_types_partial"]) for t in TYPES},
    "per_type_yes_counts": {t: sum(1 for r in out_rows if t in r["ai_risk_types_yes"]) for t in TYPES},
    "a3_heat_comparison": audit.get("a3_heat_comparison"),
    "a3_container_comparison": audit.get("a3_container_comparison"),
    "out_of_scope_safety_observations": audit.get("out_of_scope_safety_observations"),
    "recommended_review_rows": [{
        "contact_index": r["contact_index"],
        "review_flags": r["review_flags"],
        "ai_risk_types_yes": r["ai_risk_types_yes"],
        "ai_risk_types_partial": r["ai_risk_types_partial"],
        "ai_active_heat": r["ai_active_heat"].get("status"),
        "a3_heat": r["a3_heat_source_count_gt"],
        "a3_active": r["a3_active_heat_visible"],
    } for r in out_rows if r["review_flags"]],
    "per_image": out_rows,
    "limits": [
        "AI visual audit only; not human gold, not independent, not acceptance, not risk_types_gt/gold.",
        "A3 container counts/heat GT are NOT changed by this file; discrepancies are advisory.",
        "active_heat from a static image cannot measure the user's 15-second residual window; yes=visible power/indicator evidence, unclear=no visible state.",
        "Some images are dense/occluded/500px; partial/unable_to_check requires human review.",
        "Kimi's audit uses the user-confirmed r746 definitions; any future policy change requires re-audit.",
    ],
}

(F / "a3_ai_risk_labels_v1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

# Markdown report
lines = [
    "# Kimi 45图7类风险审计 → 结构化 AI 风险标签 v1（r748）",
    "",
    "- **AI视觉复核，非人工金标、非risk_types_gt、非gold、非验收；不修改A3容器/热源GT或CSV。**",
    "- 来源：`kimi_risk_type_audit_r746.json`（reviewer `kimi-k3.1-pro`，用户授权；45/45图×7类；真读5 contact sheets+39原图）。",
    f"- 覆盖：{audit.get('coverage')}；yes合计 {summary['total_yes_findings']} 项，涉及 {len(summary['images_with_yes'])} 图。",
    "",
    "## 1. 类型汇总",
    "| 风险类型 | yes | partial | unable_to_check | no |",
    "|---|---:|---:|---:|---:|",
]
for t in TYPES:
    c = (summary["per_type_counts"] or {}).get(t, {})
    lines.append(f"| {t} | {c.get('yes',0)} | {c.get('partial',0)} | {c.get('unable_to_check',0)} | {c.get('no',0)} |")
ach = summary["active_heat_counts"] or {}
lines += ["", f"`active_heat`: yes {ach.get('yes',0)} / unclear {ach.get('unclear',0)} / no {ach.get('no',0)}", "",
          "## 2. 建议复核/新增标注清单（仅建议，不改A3/AI gold）", "",
          "| 图 | AI yes | partial | active(AI) | A3 heat/active | flags |", "|---|---|---|---|---|---|"]
for r in summary["recommended_review_rows"]:
    lines.append(f"| {r['contact_index']} | {', '.join(r['ai_risk_types_yes']) or '—'} | {', '.join(r['ai_risk_types_partial']) or '—'} | {r['ai_active_heat']} | {r['a3_heat']}/{r['a3_active']} | {', '.join(r['review_flags'])} |")
lines += ["", "## 3. A3 热源对照（Kimi审计原文）", "", "| 图 | A3 | AI | 评估 |", "|---|---|---|---|"]
for x in audit.get("a3_heat_comparison", []):
    lines.append(f"| {x.get('contact_index')} | {x.get('a3')} | {x.get('ai')} | {x.get('assessment')} |")
lines += ["", "## 4. 超出当前5A的观察", ""]
for x in audit.get("out_of_scope_safety_observations", []):
    lines.append(f"- {x.get('contact_index')}: {x.get('observation')}")
lines += ["", "## 5. 下一步优先级（4天）", "",
          "- **P0 复核**：AI active=yes 而 A3 false 的 #10/#33/#34；A3 active=true 但AI unclear的 #08；A3热源元数据空白/0但见高温设备的 #04/#20。",
          "- **P0 新增/复核**：#21/#44 纯通道/出口阻挡（建议新增 pure obstruction 类别或明确5A是否覆盖）；#27/#29 严重变形按7A列AI yes，但不据此改容器计数。",
          "- **P1 规则校准**：AI yes reagent 8图（#03,#06,#13,#33,#35,#36,#39,#45）与 food 3图（#18,#41,#42）；配合 r746 policy gate 与人审/独立测试。",
          "- **不得**：把本AI标签当人工金标、写risk_types_gt/gold或用于独立验收；不得据AI标签自动确认finding。",
          "- 所有阈值/豁免/灰区可调；`partial`/`unable_to_check` 需人工或新增近景/多角度证据。"]

(F / "a3_ai_risk_labels_v1.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("wrote a3_ai_risk_labels_v1.json/md rows", len(out_rows), "yes", summary["total_yes_findings"], "review_rows", len(summary["recommended_review_rows"]))
