"""Apply the r746 shadow policy gate to A4 candidate_roster (post-hoc dev adapter).

Zero API. Reads archived A4 normal30 + dev candidate features/evidence and maps
text cues to the structured fields expected by src/risk_policy_gate.py. This is
a heuristic shadow adapter, NOT a validated image classifier or acceptance test.
Missing/unclear cues are left absent so the gate routes them to human_review.
"""
from __future__ import annotations
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from risk_policy_profile import load_policy, effective_policy_hash  # noqa: E402
from risk_policy_gate import evaluate_candidate  # noqa: E402

F = ROOT / "reports" / "fusion"
POLICY = load_policy()
PH = effective_policy_hash(POLICY)

# ---- cue helpers ----------------------------------------------------------
def joined(x):
    return " | ".join(str(s) for s in (x.get("bound_evidence") or []))


def has(ev, pat):
    return re.search(pat, ev) is not None


def map_reagent(x):
    ev = joined(x)
    labels = [str(v) for v in (x.get("bound_labels") or []) if v is not None]
    cats = set(x.get("bound_categories") or [])
    lbl = None
    for defect in ("absent", "missing", "damaged", "illegible"):
        if defect in labels:
            lbl = {"absent": "missing", "missing": "missing", "damaged": "damaged", "illegible": "illegible"}[defect]
            break
    # ordinary/teaching/specimen exclusions (word cues)
    ordinary = False
    teaching = False
    if cats and cats <= {"glassware"}:
        ordinary = True
    if has(ev, r"手写记号|塑料管开盖|采血|标本管|彩色液体|教学展示|产品展示|容量刻度|量筒|烧杯|锥形瓶|试管架"):
        ordinary = True
    if has(ev, r"教学|展示"):
        teaching = True
    # visibility cues: explicit distant/occluded/cabinet-unclear => distant; close-ish holds => close
    distant = has(ev, r"玻璃门|柜内|层架|多排|远距|远处|背景|反光|遮挡|后方|暗处|被裁|裁切|边缘")
    hold = has(ev, r"手持|近景|近看|手中|拿在|握在")
    if distant and not hold:
        vis = "cabinet_unclear" if has(ev, r"柜内|玻璃门|柜") else "distant"
    elif hold or has(ev, r"未见.*标签|无标签|空白|未见标签字迹|标签缺失|没有标签"):
        vis = "close"
    elif has(ev, r"模糊|不可读|不可辨|不清"):
        vis = "unclear"
    else:
        vis = "close" if lbl in ("missing", "damaged", "illegible") else None
    c = {"risk_type": "reagent_management", "ordinary_glassware": ordinary, "teaching_display": teaching}
    if lbl:
        c["label_state"] = lbl
    if vis:
        c["label_visibility"] = vis
    if has(ev, r"柜内|玻璃门|层架"):
        c["in_cabinet"] = True
    return c, {"label_state": "bound_labels", "label_visibility": "bound_evidence/visibility_cues", "ordinary_glassware": "bound_categories/evidence_cues"}


def map_ppe(x):
    ev = joined(x)
    case_006 = x.get("sample_id") == "commons_006"
    # hands-on cues
    if has(ev, r"坐于|背对|边缘可见|躯干与裙装|后方桌前|参观"):
        hands = False
    elif has(ev, r"持|操作|实验|拿|戴|穿|台前|未戴|未穿"):
        hands = True
    else:
        hands = None
    # present PPE extraction with simple negation awareness
    labcoat_present = False
    if has(ev, r"白大褂|实验服|防护服"):
        if has(ev, r"未穿|没穿|未着|无白大褂|便服|蓝衣"):
            labcoat_present = False
        else:
            labcoat_present = True
    gloves_present = False
    if has(ev, r"未戴手套|没戴手套|无手套|未见手套|未佩戴手套|未戴手套护目镜"):
        gloves_present = False
    elif has(ev, r"戴.{0,6}手套|手套.{0,4}(可见|已戴|戴着)"):
        gloves_present = True
    goggles_present = False
    if has(ev, r"未戴.{0,4}护目镜|没戴护目镜|无护目镜|未见护目镜|未戴手套护目镜"):
        goggles_present = False
    elif has(ev, r"(戴|佩戴|着).{0,4}护目镜|护目镜.{0,4}(可见|已戴|戴着)"):
        goggles_present = True
    # only claim a present set when the evidence actually says something about PPE.
    ev_mentions_ppe = has(ev, r"白大褂|实验服|防护服|手套|护目镜|蓝衣|未戴|未穿")
    present = None
    if ev_mentions_ppe:
        present = []
        if labcoat_present: present.append("lab_coat")
        if goggles_present: present.append("goggles")
        if gloves_present: present.append("gloves")
    c = {"risk_type": "ppe_missing", "case_006": case_006, "hands_on_at_bench": hands}
    if present is not None:
        c["present_ppe"] = present
    return c, {"hands_on_at_bench": "bound_evidence/cues", "present_ppe": "bound_evidence/negation-aware", "case_006": "sample_id==commons_006 (user exception)"}


def map_spill(x):
    ev = joined(x)
    liquid = None
    block = None
    old = None
    if has(ev, r"液体滩|水渍|泄漏|洒|液体残留|新鲜残留|积水"):
        liquid = True
    elif has(ev, r"污渍|干渍|陈旧|棕色残留|残留"):
        liquid = False
        old = True
    elif has(ev, r"纸质|织物|文件|塑料箱|插线板|电线|仪器|设备"):
        liquid = False
    if has(ev, r"阻挡|堵塞|出口|通道|挡路"):
        block = True
    elif has(ev, r"纸质|织物|文件|塑料箱|插线板|电线|仪器|设备|灰色塑料箱"):
        block = False
    c = {"risk_type": "spill_or_obstruction"}
    if liquid is not None: c["visible_liquid_or_leak"] = liquid
    if block is not None: c["blocks_aisle_or_exit"] = block
    if old is True: c["old_stain"] = True
    return c, {"visible_liquid_or_leak": "bound_evidence/cues", "blocks_aisle_or_exit": "bound_evidence/cues"}


def map_food(x):
    ev = joined(x)
    c = {"risk_type": "food_or_drink"}
    if has(ev, r"未开封|密封|未打开"):
        c["state"] = "sealed"
    elif has(ev, r"已开封|开封|食用|暴露|已开"):
        c["state"] = "opened"
    if has(ev, r"试剂柜|柜内"):
        c["in_reagent_cabinet"] = True
    return c, {"state": "bound_evidence/cues", "in_reagent_cabinet": "bound_evidence/cues"}


MAP = {"reagent_management": map_reagent, "ppe_missing": map_ppe, "spill_or_obstruction": map_spill, "food_or_drink": map_food}


def map_candidate(x):
    fn = MAP.get(x.get("risk_type"))
    if not fn:
        return {"risk_type": x.get("risk_type")}, {}
    c, prov = fn(x)
    for k in ("pending", "category", "bound_evidence", "bound_categories", "bound_labels"):
        pass
    return c, prov


def main():
    data = json.loads((F / "a4_normal_candidate_policy_r743.json").read_text(encoding="utf-8"))
    roster = data["candidate_roster"]
    out_rows = []
    for x in roster:
        cand, prov = map_candidate(x)
        res = evaluate_candidate(POLICY, cand)
        out_rows.append({
            "tag": x.get("tag"), "dataset": x.get("dataset"), "sample_id": x.get("sample_id"),
            "risk_type": x.get("risk_type"), "reference_risk_types": x.get("reference_risk_types"),
            "bound_categories": x.get("bound_categories"), "bound_labels": x.get("bound_labels"),
            "bound_evidence": x.get("bound_evidence"),
            "mapped_candidate": cand, "mapping_provenance": prov,
            "gate_decision": res["decision"], "gate_reasons": res["reasons"],
            "gate_routed_risk_type": res.get("routed_risk_type"), "policy_hash": res.get("policy_hash"),
            "confirmed_findings": res.get("confirmed_findings", 0),
        })

    def agg(tag, rows):
        return {
            "slots": len(rows),
            "slots_by_decision": dict(Counter(r["gate_decision"] for r in rows)),
            "slots_by_risk_type": {rt: dict(Counter(r["gate_decision"] for r in rows if r["risk_type"] == rt)) for rt in sorted(set(r["risk_type"] for r in rows))},
            "candidate_frames": len(set(r["sample_id"] for r in rows)),
            "frames_by_decision": dict(Counter(fr["gate_frame_decision"] for fr in frames.values() if fr["tag"] == tag)),
            "frames_by_risk_type": {rt: dict(Counter(r["gate_decision"] for r in rows if r["risk_type"] == rt)) for rt in sorted(set(r["risk_type"] for r in rows))},
        }

    by_tag = defaultdict(list)
    for r in out_rows: by_tag[r["tag"]].append(r)

    # frame-level rollup: risk if any slot risk_candidate; else human if any human; else suppressed
    frames = {}
    for tag, rows in by_tag.items():
        for sid in sorted(set(r["sample_id"] for r in rows)):
            rs = [r for r in rows if r["sample_id"] == sid]
            if any(r["gate_decision"] == "risk_candidate" for r in rs):
                fd = "risk_candidate"
            elif any(r["gate_decision"] == "human_review" for r in rs):
                fd = "human_review"
            else:
                fd = "suppressed"
            frames[(tag, sid)] = {"tag": tag, "sample_id": sid, "gate_frame_decision": fd, "slots": [r["risk_type"] for r in rs], "decisions": [r["gate_decision"] for r in rs]}

    # Kimi normal30 reference comparison
    kimi = json.loads((F / "kimi_normal30_policy_review_r747.json").read_text(encoding="utf-8"))
    kper = {r["sample_id"]: r for r in kimi.get("per_frame", [])}
    normal_frames = {}
    for (tag, sid), fr in frames.items():
        if tag == "normal30": normal_frames[sid] = fr
    confusion = Counter()
    mismatches = []
    for sid, kf in kper.items():
        kv = kf.get("policy_frame_verdict")
        # only compare the 22 frames where A4 had candidates; others have no gate candidate to score
        if sid not in normal_frames: continue
        gv = normal_frames[sid]["gate_frame_decision"]
        # binary-ish map: any_true_risk -> risk_candidate; normal_or_false_alarm -> suppressed; human_review_unclear -> human_review
        kbin = {"any_true_risk": "risk_candidate", "normal_or_false_alarm": "suppressed", "human_review_unclear": "human_review"}.get(kv, kv)
        confusion[(kbin, gv)] += 1
        if kbin != gv:
            mismatches.append({"sample_id": sid, "kimi": kv, "gate": gv, "slots": normal_frames[sid]["slots"], "decisions": normal_frames[sid]["decisions"], "kimi_candidates": kf.get("candidates", [])})
    # also frame verdicts for all 28 valid (Kimi human_review includes 054/055 invalid; skip invalid)
    compare_ids = sorted(set(normal_frames) & set(kper))
    exact = sum(v for (k, g), v in confusion.items() if k == g)
    summary = {
        "baseline_all_A4_candidates_tags": dict(Counter(r["tag"] for r in out_rows)),
        "gate_by_tag": {tag: agg(tag, rows) for tag, rows in by_tag.items()},
        "normal30_kimi_reference": {
            "kimi_summary": kimi.get("summary", {}).get("candidate_frame_policy_verdicts"),
            "compared_frames": len(compare_ids),
            "confusion_matrix_rows_kimi_cols_gate": {f"{k}->{g}": v for (k, g), v in sorted(confusion.items())},
            "exact_agreement": exact,
            "agreement_rate": round(exact / len(compare_ids), 4) if compare_ids else None,
            "mismatches": mismatches,
            "note": "binary mapping: Kimi any_true_risk~risk_candidate; normal_or_false_alarm~suppressed; human_review_unclear~human_review; only paired frames where gate had >=1 mapped candidate slot.",
        },
        "not_compared": "pos_a4/norm_a4/pos_sh/norm_sh have no per-frame Kimi r747 reference; only gate counts reported (source refs are dev references not gold).",
    }
    payload = {
        "schema": "policy-gate-on-a4-r748-v1",
        "generated_at": "2026-12-19T21:45:00+08:00",
        "scope": "post-hoc dev shadow adapter: archived A4 candidate_roster -> heuristic text evidence mapping -> risk_policy_gate; zero API; not real-image validated; not default; not FPR/recall acceptance",
        "policy_hash": PH,
        "shadow_only": True,
        "confirmed_findings": 0,
        "summary": summary,
        "per_candidate": out_rows,
        "limitations": [
            "Text-cue heuristic mapping is not a validated evidence extractor; label visibility/ordinary glassware/PPE hands-on are inferred from archived bound_evidence.",
            "Fields absent or ambiguous are left unset so the gate can only return human_review; this deliberately biases toward human review rather than risk_candidate.",
            "Kimi normal30 reference is an AI visual review (not human gold) over the same normal30 dev set; agreement is diagnostic only.",
            "Only normal30 has a Kimi reference comparison; pos_a4/pos_sh/norm_a4/norm_sh counts are unlabelled-for-comparison dev probes.",
            "No default pipeline change; no independent test/FPR/recall claim; policy 5A ambiguity remains (single liquid-only/obstruction-only -> human_review).",
        ],
    }
    (F / "policy_gate_on_a4_r748.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# Policy gate × A4 real candidates (normal30 28 slots + dev tag counts) — shadow only", "",
          "- **Status**: post-hoc dev shadow adapter; zero API; not real-image validated; not default; not acceptance/FPR/recall evidence.",
          f"- Policy: `config/risk_policy_r746.json` hash `{PH}`; gate: `src/risk_policy_gate.py`; input: `a4_normal_candidate_policy_r743.json` candidate_roster (48 slots across tags).",
          "- Mapping is **heuristic text-cue mapping** from archived bound_evidence/labels/categories; missing/ambiguous fields left unset → gate human_review. Not a trained classifier.", "",
          "## 1. Gate results by tag (slots)", "", "| tag | baseline slots | risk_candidate | human_review | suppressed | frames |", "|---|---:|---:|---:|---:|---:|"]
    for tag in ("normal30", "pos_a4", "norm_a4", "pos_sh", "norm_sh"):
        if tag not in summary["gate_by_tag"]: continue
        a = summary["gate_by_tag"][tag]; d = a["slots_by_decision"]
        md.append(f"| {tag} | {a['slots']} | {d.get('risk_candidate',0)} | {d.get('human_review',0)} | {d.get('suppressed',0)} | {a['candidate_frames']} |")
    md += ["", "### normal30 by risk type", "", "| risk_type | slots | risk_candidate | human_review | suppressed |", "|---|---:|---:|---:|---:|"]
    for rt, d in summary["gate_by_tag"].get("normal30", {}).get("slots_by_risk_type", {}).items():
        md.append(f"| {rt} | {sum(d.values())} | {d.get('risk_candidate',0)} | {d.get('human_review',0)} | {d.get('suppressed',0)} |")
    md += ["", "## 2. normal30 vs Kimi AI visual review (r747; 22 candidate frames)", "",
           f"- Compared frames: **{len(compare_ids)}**; exact agreement **{exact}/{len(compare_ids)} = {summary['normal30_kimi_reference']['agreement_rate']}** (binary mapping Kimi any_true_risk→risk_candidate, normal_or_false_alarm→suppressed, human_review_unclear→human_review).",
           "- Confusion:", "", "| Kimi reference | Gate | frames |", "|---|---|---:|"]
    for k, v in sorted(confusion.items()): md.append(f"| {k[0]} | {k[1]} | {v} |")
    md += ["", "### Mismatch frames", "", "| sample | Kimi verdict | Gate verdict | Gate slot decisions |", "|---|---|---|---|"]
    for m in mismatches:
        md.append(f"| {m['sample_id']} | {m['kimi']} | {m['gate']} | {', '.join(f'{a}:{b}' for a,b in zip(m['slots'],m['decisions']))} |")
    md += ["", "## 3. Interpretation / next preregistered test", "",
           "- Gate suppresses/marks human_review where archived evidence supports ordinary glassware/teaching display, sealed/false cues, or where PPE hands-on is absent; it keeps genuinely close-label defects as risk_candidate and roots distant/unclear labels to human_review.",
           "- **Notable limitation**: text-cue mapping cannot recover fields the A4 raw output never recorded; mismatches compared to Kimi visual review mark the value of richer object-level evidence (label legibility/visibility, hands-on context, liquid+exit blocking) rather than a confidence threshold.",
           "- Next: (1) use a structured evidence extractor (or Kimi/visual reviewer) to populate gate fields; (2) preregister a fresh independent normal≥60–100 + positive≥20–30 test; (3) never deploy this heuristic adapter as-is; it is a shadow diagnostic only.", "",
           "## 4. Boundaries", ""]
    for lim in payload["limitations"]: md.append(f"- {lim}")
    (F / "policy_gate_on_a4_r748.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("WROTE policy_gate_on_a4_r748; normal30 slots", summary["gate_by_tag"]["normal30"]["slots"], "agreement", exact, "/", len(compare_ids))
    print(json.dumps(summary["gate_by_tag"].get("normal30", {}).get("slots_by_decision"), ensure_ascii=False))


if __name__ == "__main__":
    main()
