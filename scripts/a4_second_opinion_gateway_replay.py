#!/usr/bin/env python3
"""A4 second-opinion gateway replay (zero API) on same 8 non-blind dev frames.

Compares single GLM B1f guard, single independent A4 guard, and both second-guard directions
through fact_candidate_gateway.gate_fact_candidates(second_guard_result=...).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for p in (SRC, SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from facts_v2_guard import guard_facts_response  # noqa: E402
from fact_candidate_gateway import gate_fact_candidates  # noqa: E402
from prompt_ab_compact_bb_evidence_f_pilot import RISK_TYPES  # noqa: E402

FUS = ROOT / "reports/fusion"
A4 = FUS / "a4_independent_vision_dev_probe.json"
GLM_RAW = FUS / "dev_prompt_guard_shadow_work/raw_responses.json"
OUT_JSON = FUS / "a4_second_opinion_gateway_replay.json"
OUT_MD = FUS / "a4_second_opinion_gateway_replay.md"
CFG = {"enabled": True, "a4_enabled": True}
CFG_UNION = {"enabled": True, "a4_enabled": True, "a4_candidate_union": True}


def _summ(out):
    s = out.get("summary") or {}; inv = out.get("invariants") or {}
    cands = []
    for c in out.get("candidates") or []:
        cands.append({"risk_type": c.get("risk_type"), "decision": c.get("decision"), "a4_status": c.get("a4_status"),
                      "reasons": list(c.get("reasons") or []), "confirmed": c.get("confirmed")})
    return {"decision": out.get("decision"), "candidates": cands, "candidates_total": s.get("candidates_total", len(cands)),
            "by_decision": s.get("by_decision") or {}, "by_reason": s.get("by_reason") or {},
            "second_model_used": bool(s.get("second_model_used")), "confirmed_findings": int(s.get("confirmed_findings") or 0),
            "confirmed_emitted": bool(inv.get("confirmed_emitted"))}


def main():
    a4 = json.loads(A4.read_text(encoding="utf-8"))
    glm_raw = json.loads(GLM_RAW.read_text(encoding="utf-8"))
    rows = []
    totals = {k: {"frames": 0, "candidates": 0, "by_decision": {}, "confirmed": 0, "second_used": 0, "frames_candidates_processed": 0} for k in ("single_glm", "single_ind", "glm_plus_ind", "union_glm_plus_ind", "ind_plus_glm")}
    for s in a4.get("samples") or []:
        sid = s["sample_id"]; ind = s.get("guard") or {}
        g_glm = guard_facts_response(str((glm_raw.get(sid) or {}).get("raw") or ""), finish_reason="stop", risk_types=RISK_TYPES)
        res = {"sample_id": sid, "group": s.get("group"), "reference": s.get("reference"),
               "single_glm": _summ(gate_fact_candidates(g_glm, cfg=CFG)),
               "single_ind": _summ(gate_fact_candidates(ind, cfg=CFG)),
               "glm_plus_ind": _summ(gate_fact_candidates(g_glm, second_guard_result=ind, cfg=CFG)),
               "union_glm_plus_ind": _summ(gate_fact_candidates(g_glm, second_guard_result=ind, cfg=CFG_UNION)),
               "ind_plus_glm": _summ(gate_fact_candidates(ind, second_guard_result=g_glm, cfg=CFG))}
        # independent-only candidates not surfaced when GLM is primary
        only_ind = sorted({c["risk_type"] for c in res["single_ind"]["candidates"]} - {c["risk_type"] for c in res["single_glm"]["candidates"]})
        only_glm = sorted({c["risk_type"] for c in res["single_glm"]["candidates"]} - {c["risk_type"] for c in res["single_ind"]["candidates"]})
        res["candidate_types_only_independent"] = only_ind; res["candidate_types_only_glm"] = only_glm
        res["glm_primary_surfaces_independent_only_types"] = sorted({c["risk_type"] for c in res["glm_plus_ind"]["candidates"]} & set(only_ind))
        res["union_surfaces_independent_only_types"] = sorted({c["risk_type"] for c in res["union_glm_plus_ind"]["candidates"]} & set(only_ind))
        res["a4_divergence_in_glm_primary"] = sorted({c["risk_type"] for c in res["glm_plus_ind"]["candidates"] if c.get("a4_status") in ("differ", "only_a", "only_b")})
        res["a4_divergence_in_union"] = sorted({c["risk_type"] for c in res["union_glm_plus_ind"]["candidates"] if c.get("a4_status") in ("differ", "only_a", "only_b")})
        res["a4_divergence_in_ind_primary"] = sorted({c["risk_type"] for c in res["ind_plus_glm"]["candidates"] if c.get("a4_status") in ("differ", "only_a", "only_b")})
        rows.append(res)
        for key in totals:
            sm = res[key]; t = totals[key]; t["frames"] += 1; t["candidates"] += sm["candidates_total"]; t["confirmed"] += sm["confirmed_findings"]; t["second_used"] += int(sm["second_model_used"]); t["frames_candidates_processed"] += int(sm["decision"] == "candidates_processed")
            for d, n in (sm["by_decision"] or {}).items(): t["by_decision"][d] = t["by_decision"].get(d, 0) + int(n)
        print(sid, s.get("group"), 'glm', [(c["risk_type"], c["decision"]) for c in res["single_glm"]["candidates"]], 'ind', [(c["risk_type"], c["decision"]) for c in res["single_ind"]["candidates"]], '| glm+ind', [(c["risk_type"], c["decision"], c["a4_status"]) for c in res["glm_plus_ind"]["candidates"]], '| ind+glm', [(c["risk_type"], c["decision"], c["a4_status"]) for c in res["ind_plus_glm"]["candidates"]], flush=True)
    out = {"schema": "a4-second-opinion-gateway-replay-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "scope": "Same 8 non-blind dev frames; zero API; guard results from GLM B1f raw + independent Command Code A4 run; gateway cfg enabled/a4_enabled; shadow_only; NOT accuracy/acceptance.",
           "gateway_cfg": CFG, "gateway_cfg_union": CFG_UNION, "totals": totals, "samples": rows,
           "invariant_confirmed_zero": all(r[k]["confirmed_findings"] == 0 and not r[k]["confirmed_emitted"] for r in rows for k in totals),
           "only_independent_candidate_types_total": sum(len(r["candidate_types_only_independent"]) for r in rows),
           "glm_primary_surfaced_independent_only_total": sum(len(r["glm_primary_surfaces_independent_only_types"]) for r in rows),
           "union_surfaced_independent_only_total": sum(len(r["union_surfaces_independent_only_types"]) for r in rows)}
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# A4 第二意见 × 候选网关回放（零 API，非盲 dev 8 图）", "",
          f"- 日期：{out['generated_at']}；GLM B1f guard（同提示词）与独立 Command Code DeepSeek V4.1 Flash A4 guard；gateway `enabled+a4_enabled`；**shadow_only 非验收/非准确率**。",
          f"- **confirmed_findings/confirmed_emitted 全0/false = {out['invariant_confirmed_zero']}**", "",
          "## 总览（帧级/候选级）", "", "| 方向 | frames | candidates | by_decision | confirmed | second_model_used帧 |", "|---|---:|---:|---|---:|---:|"]
    for k in ("single_glm", "single_ind", "glm_plus_ind", "union_glm_plus_ind", "ind_plus_glm"):
        t = totals[k]; md.append(f"| {k} | {t['frames']} | {t['candidates']} | {json.dumps(t['by_decision'], ensure_ascii=False)} | {t['confirmed']} | {t['second_used']} |")
    md += ["", "## 逐帧", "", "| sample | 组 | single GLM | single IND | GLM主+IND(second) | GLM主+IND(union) | IND主+GLM(second) | 仅独立有/仅GLM有 | GLM主是否surface仅独立候选(union) |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        fmt = lambda sm: "; ".join(f"{c['risk_type']}:{c['decision']}" + (f"[{c['a4_status']}]" if c.get('a4_status') else "") for c in sm["candidates"]) or "—"
        md.append(f"| {r['sample_id']} | {r['group']} | {fmt(r['single_glm'])} | {fmt(r['single_ind'])} | {fmt(r['glm_plus_ind'])} | {fmt(r['union_glm_plus_ind'])} | {fmt(r['ind_plus_glm'])} | {','.join(r['candidate_types_only_independent']) or '—'}/{','.join(r['candidate_types_only_glm']) or '—'} | {','.join(r['union_surfaces_independent_only_types']) or '—'} |")
    md += ["", "## 结论/发现", "",
           "- 第二意见只在**主(primary)候选**上标 `a4_status`/加 `a4_divergence`；**主为GLM时，独立模型独有的候选（如 ehs003 spill）不会进入输出**（本批只独立有的候选类型累计见 JSON `only_independent_candidate_types_total`；GLM主surface到的仅独立候选合计见 `glm_primary_surfaced_independent_only_total`）→ A4网关当前**不做候选并集**；若要用独立模型提高候选发现，需把独立guard作primary或显式union（设计缺口，先记录不改）。",
           "- 方向 `IND主+GLM(second)` 会因分歧把独立独有候选标 `a4_divergence` → `human_review`，同时其他候选可 `rule_reentry_required`；**永不confirmed**。",
           "- 8帧样本太小/非盲；A4分歧不等同准确率；不改变默认/不接主线/不碰blind_v1。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT), "totals", json.dumps(totals, ensure_ascii=False), "only_ind_total", out["only_independent_candidate_types_total"], "glm_surfaced", out["glm_primary_surfaced_independent_only_total"], "union_surfaced", out["union_surfaced_independent_only_total"])


if __name__ == "__main__":
    main()
