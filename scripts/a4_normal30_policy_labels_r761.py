#!/usr/bin/env python3
"""normal30 r761 policy labels + A4 metrics (task-137).

Zero API, read-only on all old artifacts. Writes only (with --apply):
  reports/fusion/a4_normal30_policy_labels_r761.json
  reports/fusion/a4_normal30_policy_labels_r761.md

What this does
--------------
Executes user decision r761 item 3 ("按新的算"): on the 30 user-confirmed-normal
commons frames, commons_006 / commons_035 / commons_044 / commons_046 are risk
under the r746 definitions; the remaining valid frames are normal; commons_054 /
commons_055 are invalid (HTTP400, no A4 raw) and are excluded from metrics.

Historical original_user_label=normal_confirmed is preserved verbatim on every
frame. The r761 labels are a new, separate layer (label_basis=
user_wechat_2026-12-20_r761). Evidence references point to Kimi structured
fields (r751) with r747 consistency; no old A4 raw/report/config/blind/gold file
is modified and nothing is committed/pushed.

Usage:
  python scripts/a4_normal30_policy_labels_r761.py            # dry-run, no writes
  python scripts/a4_normal30_policy_labels_r761.py --json     # dry-run + JSON summary
  python scripts/a4_normal30_policy_labels_r761.py --apply --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
LABEL_BASIS = "user_wechat_2026-12-20_r761"
SCHEMA = "a4-normal30-policy-labels-r761.v1"
TZ_CN = timezone(timedelta(hours=8))

OUT_JSON_REL = "reports/fusion/a4_normal30_policy_labels_r761.json"
OUT_MD_REL = "reports/fusion/a4_normal30_policy_labels_r761.md"
SCRIPT_REL = "scripts/a4_normal30_policy_labels_r761.py"
OUT_JSON = ROOT / OUT_JSON_REL
OUT_MD = ROOT / OUT_MD_REL

INPUTS = {
    "kimi_structured_fields_r751": "reports/fusion/kimi_normal30_structured_fields_r751.json",
    "kimi_policy_review_r747": "reports/fusion/kimi_normal30_policy_review_r747.json",
    "a4_normal30_independent_probe": "reports/fusion/a4_normal30_independent_probe.json",
    "a4_normal_candidate_policy_r743": "reports/fusion/a4_normal_candidate_policy_r743.json",
    "user_decisions_r761": "reports/fusion/user_decisions_r761.md",
}
INPUT_ROLES = {
    "kimi_structured_fields_r751": "Kimi 结构化视觉证据（28槽/22候选帧；risk/human_review/no_risk；r761 risk_types 与结构化字段证据来源）",
    "kimi_policy_review_r747": "Kimi 前序口径复核（30帧 original_user_label=normal_confirmed 历史来源；r751 28/28 一致对照）",
    "a4_normal30_independent_probe": "A4 normal30 独立探针（30 samples、HTTP400/有效28、原始候选帧22/槽28、原图sha256）",
    "a4_normal_candidate_policy_r743": "A4 normal30 候选策略回放（22候选帧/28槽对照；guard 原候选类型）",
    "user_decisions_r761": "用户2026-12-20微信决策（第3条：normal30四帧按新口径算risk）",
}

# Old artifacts that must stay untouched (hashed, never opened for writing).
PROTECTED_OLD = [
    ("reports/fusion/a4_normal30_independent_probe.json", "旧A4 normal30 probe报告（只读输入）"),
    ("reports/fusion/a4_normal30_independent_probe.md", "旧A4 normal30 probe报告（只读）"),
    ("reports/fusion/a4_normal30_independent_probe_work/raw_responses.json", "旧A4 normal30 raw响应（只读）"),
    ("reports/fusion/a4_normal_candidate_policy_r743.json", "旧A4正常帧候选策略回放（只读输入）"),
    ("reports/fusion/a4_normal_candidate_policy_r743.md", "旧A4正常帧候选策略回放（只读）"),
    ("reports/fusion/a4_normal30_gate_replay.json", "旧A4 normal30 gate回放（只读）"),
    ("reports/fusion/a4_normal30_gate_replay.md", "旧A4 normal30 gate回放（只读）"),
    ("reports/fusion/kimi_normal30_structured_fields_r751.json", "Kimi r751结构化字段（只读输入）"),
    ("reports/fusion/kimi_normal30_structured_fields_r751.md", "Kimi r751结构化字段（只读）"),
    ("reports/fusion/kimi_normal30_policy_review_r747.json", "Kimi r747口径复核（只读输入）"),
    ("reports/fusion/kimi_normal30_policy_review_r747.md", "Kimi r747口径复核（只读）"),
    ("config/risk_policy_r746.json", "旧默认风险策略配置（只读，不改默认）"),
    ("reports/fusion/risk_definition_user_confirmed_r746.md", "用户r746风险口径（只读）"),
]

# r761 user decision: exactly these four frames become risk.
EXPECTED_RISK_FRAMES = ["commons_006", "commons_035", "commons_044", "commons_046"]
EXPECTED_RISK_TYPES = {
    "commons_006": ["reagent_management"],
    "commons_035": ["ppe_missing"],
    "commons_044": ["reagent_management"],
    "commons_046": ["reagent_management"],
}
EXPECTED_RISK_SLOT_INDEX = {
    "commons_006": [2],
    "commons_035": [13],
    "commons_044": [16],
    "commons_046": [18],
}
EXPECTED_INVALID = ["commons_054", "commons_055"]
EXPECTED_TP = ["commons_006", "commons_035", "commons_044", "commons_046"]
EXPECTED_FP = [
    "commons_021", "commons_031", "commons_037", "commons_042", "commons_051",
    "commons_061", "commons_064", "commons_066", "commons_067", "commons_068",
    "commons_069", "commons_071",
]
EXPECTED_HUMAN = ["commons_005", "commons_011", "commons_016", "commons_045", "commons_047", "commons_049"]
EXPECTED_TN = ["commons_041", "commons_048", "commons_070", "commons_075", "commons_076", "commons_077"]

VERDICT_R747_TO_R751 = {"yes": "risk", "no": "no_risk", "unclear": "human_review"}
FRAME_R747_TO_R751 = {
    "any_true_risk": "risk",
    "normal_or_false_alarm": "no_risk",
    "human_review_unclear": "human_review",
}
REQUIRED_PPE = ("lab_coat", "goggles", "gloves")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(rel: str) -> dict[str, Any]:
    with (ROOT / rel).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def sample_num(sid: str) -> int:
    return int(str(sid).rsplit("_", 1)[-1])


def ordered(ids: list[str]) -> list[str]:
    return sorted(ids, key=sample_num)


def pct(num: int, den: int) -> float | None:
    return None if den == 0 else round(100.0 * num / den, 2)


def ratio_block(num: int, den: int) -> dict[str, Any]:
    return {
        "numerator": num,
        "denominator": den,
        "fraction": f"{num}/{den}",
        "value": None if den == 0 else round(num / den, 6),
        "percent": pct(num, den),
    }


def snapshot_protected() -> list[dict[str, Any]]:
    out = []
    for rel, role in PROTECTED_OLD:
        p = ROOT / rel
        out.append({
            "path": rel,
            "role": role,
            "exists": p.is_file(),
            "bytes": p.stat().st_size if p.is_file() else None,
            "sha256": sha256_file(p) if p.is_file() else None,
            "modified_by_this_script": False,
            "opened_for_write": False,
        })
    return out


def verify_protected_unchanged(before: list[dict[str, Any]]) -> bool:
    for rec in before:
        p = ROOT / rec["path"]
        now_exists = p.is_file()
        if now_exists != rec["exists"]:
            raise RuntimeError(f"protected artifact existence changed: {rec['path']}")
        if now_exists and sha256_file(p) != rec["sha256"]:
            raise RuntimeError(f"protected artifact changed: {rec['path']}")
    return True


def compact_fields(sf: dict[str, Any]) -> str:
    def fv(v: Any) -> str:
        if v is True:
            return "true"
        if v is False:
            return "false"
        if v is None:
            return "null"
        if isinstance(v, list):
            return "[" + ",".join(str(x) for x in v) + "]"
        return str(v)
    return ", ".join(f"{k}={fv(v)}" for k, v in sf.items())


def build_payload() -> dict[str, Any]:
    generated_at = datetime.now(TZ_CN).isoformat(timespec="seconds")
    protected_before = snapshot_protected()
    inputs_meta = []
    for key, rel in INPUTS.items():
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(f"missing input: {rel}")
        inputs_meta.append({
            "key": key,
            "path": rel,
            "role": INPUT_ROLES[key],
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
            "opened_for_write": False,
        })

    P = load_json(INPUTS["a4_normal30_independent_probe"])
    R = load_json(INPUTS["kimi_policy_review_r747"])
    S = load_json(INPUTS["kimi_structured_fields_r751"])
    C = load_json(INPUTS["a4_normal_candidate_policy_r743"])

    # ---- schema/source checks ------------------------------------------------
    if P.get("schema") != "a4-normal30-independent-probe-v1":
        raise ValueError(f"unexpected probe schema: {P.get('schema')}")
    if R.get("schema") != "kimi-normal30-policy-review-r747.v1":
        raise ValueError(f"unexpected r747 schema: {R.get('schema')}")
    if S.get("schema") != "kimi-normal30-structured-fields-r751.v1":
        raise ValueError(f"unexpected r751 schema: {S.get('schema')}")
    if C.get("schema") != "a4-normal-candidate-policy-r743.v1":
        raise ValueError(f"unexpected r743 schema: {C.get('schema')}")

    probe_samples = P["samples"]
    r747_frames = R["per_frame"]
    slots = S["slots"]

    order = [s["sample_id"] for s in probe_samples]
    if len(order) != 30 or len(set(order)) != 30:
        raise ValueError(f"expected 30 unique probe samples, got {len(order)}/{len(set(order))}")
    probe_by_id = {s["sample_id"]: s for s in probe_samples}
    r747_by_id = {f["sample_id"]: f for f in r747_frames}
    if len(r747_frames) != 30 or set(r747_by_id) != set(order):
        raise ValueError("r747 per_frame roster does not match probe 30 frames")

    # Historical user label: preserve on every frame.
    for sid in order:
        if r747_by_id[sid].get("original_user_label") != "normal_confirmed":
            raise ValueError(f"r747 original_user_label not normal_confirmed for {sid}")
        if not str(probe_by_id[sid].get("label_origin", "")).startswith("user_confirmed_normal"):
            raise ValueError(f"probe label_origin not user_confirmed_normal for {sid}")

    # ---- validity / candidate roster checks ---------------------------------
    invalid_ids = [
        sid for sid in order
        if not (probe_by_id[sid].get("http_ok") is True and probe_by_id[sid].get("frame_ok") is True)
    ]
    if ordered(invalid_ids) != EXPECTED_INVALID:
        raise ValueError(f"unexpected invalid frames: {invalid_ids}")
    for sid in invalid_ids:
        if probe_by_id[sid].get("http_status") != 400:
            raise ValueError(f"invalid frame {sid} is not HTTP400")
        if probe_by_id[sid].get("candidate_slot_count", 0) != 0 or probe_by_id[sid].get("risk_candidates"):
            raise ValueError(f"invalid frame {sid} unexpectedly has candidates")
    valid_ids = [sid for sid in order if sid not in invalid_ids]
    if len(valid_ids) != 28:
        raise ValueError(f"expected 28 valid frames, got {len(valid_ids)}")

    probe_cand = [sid for sid in order if probe_by_id[sid].get("risk_candidates")]
    summary_cand = list(P["summary"]["candidate_frame_ids"])
    if set(probe_cand) != set(summary_cand) or len(summary_cand) != 22:
        raise ValueError("probe candidate frames disagree with probe summary candidate_frame_ids")
    cand_ids = ordered(summary_cand)
    if set(cand_ids) - set(valid_ids):
        raise ValueError("candidate frames include invalid frames")
    if len(cand_ids) != 22:
        raise ValueError(f"expected 22 A4 candidate frames, got {len(cand_ids)}")

    r747_cand = [sid for sid in order if r747_by_id[sid].get("a4_risk_candidates")]
    if set(r747_cand) != set(cand_ids):
        raise ValueError("r747 candidate frames disagree with probe candidate frames")

    r743_frames = {x["sample_id"]: x for x in C["frame_roster"] if x.get("tag") == "normal30"}
    if set(r743_frames) != set(valid_ids):
        raise ValueError("r743 normal30 frame_roster does not equal probe valid28")
    r743_cand = [sid for sid in valid_ids if r743_frames[sid].get("before_candidate_count", 0) > 0]
    if set(r743_cand) != set(cand_ids):
        raise ValueError("r743 normal30 candidate frames disagree with probe candidate frames")

    if len(slots) != 28:
        raise ValueError(f"expected 28 Kimi slots, got {len(slots)}")
    slots_by_frame: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for sl in slots:
        slots_by_frame[sl["sample_id"]].append(sl)
    for sid in slots_by_frame:
        slots_by_frame[sid].sort(key=lambda x: x["slot_index"])
    if set(slots_by_frame) != set(cand_ids):
        raise ValueError("Kimi r751 slot frames do not equal 22 A4 candidate frames")
    if sum(len(v) for v in slots_by_frame.values()) != 28:
        raise ValueError("Kimi r751 slot total is not 28")

    # Per-frame candidate risk types must agree across all four sources.
    for sid in cand_ids:
        st_probe = set(probe_by_id[sid]["risk_candidates"])
        st_r747 = set(r747_by_id[sid]["a4_risk_candidates"])
        st_r743 = set(r743_frames[sid].get("guard_risk_candidates") or [])
        st_r743_before = set(r743_frames[sid].get("before_risk_types") or [])
        st_r751 = set(sl["risk_type"] for sl in slots_by_frame[sid])
        if not (st_probe == st_r747 == st_r743 == st_r743_before == st_r751):
            raise ValueError(f"candidate risk types disagree for {sid}: {st_probe} {st_r747} {st_r743} {st_r743_before} {st_r751}")

    # ---- Kimi r751 verdicts & r747 consistency ------------------------------
    allowed_verdicts = {"risk", "no_risk", "human_review"}
    for sl in slots:
        if sl.get("visual_verdict_under_user_policy") not in allowed_verdicts:
            raise ValueError(f"bad r751 verdict in slot {sl.get('slot_index')}")
        if sl.get("r747_consistency") != "consistent":
            raise ValueError(f"slot {sl['slot_index']} not r747-consistent")
        if VERDICT_R747_TO_R751.get(sl.get("r747_verdict")) != sl["visual_verdict_under_user_policy"]:
            raise ValueError(f"slot {sl['slot_index']} r747/r751 verdict mismatch")
        if sl["sample_id"] not in cand_ids:
            raise ValueError(f"slot {sl['slot_index']} sample not in candidate roster")
        if r747_by_id[sl["sample_id"]].get("image") != sl.get("source_image"):
            raise ValueError(f"slot {sl['slot_index']} source image mismatch with r747")

    slot_verdict_counts = Counter(sl["visual_verdict_under_user_policy"] for sl in slots)
    if slot_verdict_counts != Counter({"risk": 4, "no_risk": 17, "human_review": 7}):
        raise ValueError(f"unexpected r751 slot verdict counts: {dict(slot_verdict_counts)}")

    def frame_verdict_from_slots(sid: str) -> str:
        verdicts = [sl["visual_verdict_under_user_policy"] for sl in slots_by_frame.get(sid, [])]
        if "risk" in verdicts:
            return "risk"
        if "human_review" in verdicts:
            return "human_review"
        return "no_risk"

    frame_verdict_r751: dict[str, str | None] = {}
    for sid in order:
        if sid in cand_ids:
            frame_verdict_r751[sid] = frame_verdict_from_slots(sid)
        else:
            frame_verdict_r751[sid] = None
    frame_verdict_counts = Counter(v for v in frame_verdict_r751.values() if v is not None)
    if frame_verdict_counts != Counter({"risk": 4, "no_risk": 12, "human_review": 6}):
        raise ValueError(f"unexpected r751 frame verdict counts: {dict(frame_verdict_counts)}")

    for sid in cand_ids:
        r747_mapped = FRAME_R747_TO_R751.get(r747_by_id[sid].get("policy_frame_verdict"))
        if r747_mapped != frame_verdict_r751[sid]:
            raise ValueError(f"r747 frame verdict {r747_by_id[sid].get('policy_frame_verdict')} != r751 frame verdict for {sid}")

    # r747 slot-level verdicts (yes/unclear/no) must map to r751 slot verdicts.
    for sid in cand_ids:
        r747_truth = Counter(
            (c.get("risk_type"), VERDICT_R747_TO_R751.get(c.get("true_risk_under_policy")))
            for c in r747_by_id[sid].get("candidates", [])
        )
        r751_truth = Counter(
            (sl["risk_type"], sl["visual_verdict_under_user_policy"])
            for sl in slots_by_frame[sid]
        )
        if r747_truth != r751_truth:
            raise ValueError(f"r747/r751 slot-level verdict mismatch for {sid}: {r747_truth} vs {r751_truth}")

    # Image sha256: probe vs Kimi source image for all 22 candidate frames.
    for sid in cand_ids:
        if probe_by_id[sid].get("file_sha256") != slots_by_frame[sid][0].get("source_image_sha256"):
            raise ValueError(f"image sha256 mismatch probe vs Kimi for {sid}")
        if all(sl.get("source_image_sha256") != slots_by_frame[sid][0].get("source_image_sha256") for sl in slots_by_frame[sid]):
            raise ValueError(f"inconsistent Kimi source sha within frame {sid}")

    # ---- r761 overrides grounded in Kimi risk slots -------------------------
    kimi_risk_frames = [sid for sid in cand_ids if frame_verdict_r751[sid] == "risk"]
    if set(kimi_risk_frames) != set(EXPECTED_RISK_FRAMES):
        raise ValueError(f"Kimi risk frames {kimi_risk_frames} != expected {EXPECTED_RISK_FRAMES}")

    def get_slot(sid: str, slot_index: int) -> dict[str, Any]:
        found = [sl for sl in slots_by_frame.get(sid, []) if sl["slot_index"] == slot_index]
        if len(found) != 1:
            raise ValueError(f"slot {slot_index} not unique/found for {sid}")
        return found[0]

    derived_risk_types: dict[str, list[str]] = {}
    for sid in EXPECTED_RISK_FRAMES:
        risk_slots = [sl for sl in slots_by_frame[sid] if sl["visual_verdict_under_user_policy"] == "risk"]
        if len(risk_slots) != 1:
            raise ValueError(f"{sid}: expected exactly 1 Kimi risk slot, got {len(risk_slots)}")
        if [sl["slot_index"] for sl in risk_slots] != EXPECTED_RISK_SLOT_INDEX[sid]:
            raise ValueError(f"{sid}: unexpected risk slot index {[sl['slot_index'] for sl in risk_slots]}")
        if [sl["risk_type"] for sl in risk_slots] != EXPECTED_RISK_TYPES[sid]:
            raise ValueError(f"{sid}: unexpected risk type {[sl['risk_type'] for sl in risk_slots]}")
        derived_risk_types[sid] = [sl["risk_type"] for sl in risk_slots]

    # 006: reagent risk; PPE slot suppressed separately by case_006 exception.
    s006_ppe = get_slot("commons_006", 1)
    s006_reagent = get_slot("commons_006", 2)
    if s006_ppe["visual_verdict_under_user_policy"] != "no_risk" or s006_ppe["structured_fields"].get("case_006") is not True:
        raise ValueError("006 PPE slot must be no_risk with case_006=true")
    sf006 = s006_reagent["structured_fields"]
    if not (sf006.get("label_state") == "missing" and sf006.get("label_visibility") == "clearly_visible"
            and sf006.get("ordinary_glassware") is False and sf006.get("teaching_display") is False
            and sf006.get("in_cabinet") is True):
        raise ValueError(f"006 reagent structured fields unexpected: {sf006}")

    # 035: PPE risk is missing lab_coat + goggles, with gloves present.
    s035_ppe = get_slot("commons_035", 13)
    s035_reagent = get_slot("commons_035", 14)
    sf035 = s035_ppe["structured_fields"]
    if not (sf035.get("hands_on_at_bench") is True and sf035.get("present_ppe") == ["gloves"]
            and sf035.get("case_006") is False and sf035.get("scene_mode") == "bench"):
        raise ValueError(f"035 PPE structured fields unexpected: {sf035}")
    if s035_reagent["visual_verdict_under_user_policy"] != "human_review":
        raise ValueError("035 reagent slot must remain human_review")
    missing_035 = [item for item in REQUIRED_PPE if item not in sf035["present_ppe"]]
    if missing_035 != ["lab_coat", "goggles"]:
        raise ValueError(f"035 missing PPE unexpected: {missing_035}")

    # 044: close clearly visible unlabeled non-ordinary bottle.
    sf044 = get_slot("commons_044", 16)["structured_fields"]
    if not (sf044.get("label_state") == "missing" and sf044.get("label_visibility") == "clearly_visible"
            and sf044.get("ordinary_glassware") is False and sf044.get("teaching_display") is False
            and sf044.get("in_cabinet") is False):
        raise ValueError(f"044 structured fields unexpected: {sf044}")

    # 046: label_state=illegible, not missing/blank.
    s046 = get_slot("commons_046", 18)
    sf046 = s046["structured_fields"]
    if not (sf046.get("label_state") == "illegible" and sf046.get("label_visibility") == "clearly_visible"
            and sf046.get("ordinary_glassware") is False and sf046.get("teaching_display") is False
            and sf046.get("in_cabinet") is False):
        raise ValueError(f"046 structured fields unexpected: {sf046}")

    # Any candidate frame not in the four overrides must not contain a Kimi risk slot.
    for sid in cand_ids:
        if sid not in EXPECTED_RISK_FRAMES:
            if any(sl["visual_verdict_under_user_policy"] == "risk" for sl in slots_by_frame[sid]):
                raise ValueError(f"non-override candidate frame {sid} contains a Kimi risk slot")

    # ---- r761 label assignment & outcome classification ----------------------
    policy_label: dict[str, str] = {}
    for sid in order:
        if sid in invalid_ids:
            policy_label[sid] = "invalid"
        elif sid in EXPECTED_RISK_FRAMES:
            policy_label[sid] = "risk"
        else:
            policy_label[sid] = "normal"

    outcome: dict[str, str] = {}
    for sid in order:
        if sid in invalid_ids:
            outcome[sid] = "invalid_excluded"
        elif sid in cand_ids:
            if policy_label[sid] == "risk":
                outcome[sid] = "tp"
            elif frame_verdict_r751[sid] == "human_review":
                outcome[sid] = "human_review_pending"
            elif frame_verdict_r751[sid] == "no_risk":
                outcome[sid] = "fp"
            else:
                raise ValueError(f"unclassifiable candidate frame {sid}")
        else:
            outcome[sid] = "fn" if policy_label[sid] == "risk" else "tn"

    tp_ids = ordered([s for s in order if outcome[s] == "tp"])
    fp_ids = ordered([s for s in order if outcome[s] == "fp"])
    human_ids = ordered([s for s in order if outcome[s] == "human_review_pending"])
    tn_ids = ordered([s for s in order if outcome[s] == "tn"])
    fn_ids = ordered([s for s in order if outcome[s] == "fn"])
    invalid_excluded_ids = ordered([s for s in order if outcome[s] == "invalid_excluded"])

    if tp_ids != ordered(EXPECTED_TP):
        raise ValueError(f"TP list mismatch: {tp_ids}")
    if fp_ids != ordered(EXPECTED_FP):
        raise ValueError(f"FP list mismatch: {fp_ids}")
    if human_ids != ordered(EXPECTED_HUMAN):
        raise ValueError(f"human_review list mismatch: {human_ids}")
    if tn_ids != ordered(EXPECTED_TN):
        raise ValueError(f"TN list mismatch: {tn_ids}")
    if fn_ids:
        raise ValueError(f"unexpected FN frames: {fn_ids}")
    if invalid_excluded_ids != ordered(EXPECTED_INVALID):
        raise ValueError(f"invalid list mismatch: {invalid_excluded_ids}")
    if not (len(tp_ids) + len(fp_ids) + len(human_ids) + len(tn_ids) == 28):
        raise ValueError("TP+FP+human+TN does not equal 28")

    label_counts_all = Counter(policy_label.values())
    label_counts_valid = Counter(policy_label[sid] for sid in valid_ids)
    if label_counts_all != Counter({"risk": 4, "normal": 24, "invalid": 2}):
        raise ValueError(f"unexpected r761 label counts all30: {dict(label_counts_all)}")
    if label_counts_valid != Counter({"risk": 4, "normal": 24}):
        raise ValueError(f"unexpected r761 label counts valid28: {dict(label_counts_valid)}")
    outcome_counts = Counter(outcome.values())
    if outcome_counts != Counter({"tp": 4, "fp": 12, "human_review_pending": 6, "tn": 6, "invalid_excluded": 2}):
        raise ValueError(f"unexpected outcome counts: {dict(outcome_counts)}")

    # ---- per-frame records with Kimi structured-field references -------------
    frame_records: list[dict[str, Any]] = []
    for idx, sid in enumerate(order, start=1):
        ps = probe_by_id[sid]
        rf = r747_by_id[sid]
        is_invalid = sid in invalid_ids
        is_cand = sid in cand_ids
        frame_slots = slots_by_frame.get(sid, [])
        sid_outcome = outcome[sid]
        sid_label = policy_label[sid]
        risk_items: list[dict[str, Any]] = []
        evidence_refs: list[dict[str, Any]] = []

        for sl in frame_slots:
            verdict = sl["visual_verdict_under_user_policy"]
            if verdict == "risk":
                role = "risk_supporting_evidence_r761"
            elif verdict == "human_review":
                if sid_outcome == "human_review_pending":
                    role = "human_review_pending_slot"
                else:
                    role = "additional_human_review_slot_not_in_risk_types_r761"
            else:
                if sid_outcome == "fp":
                    role = "candidate_false_alarm_slot_no_risk"
                elif sid_outcome == "human_review_pending":
                    role = "no_risk_side_slot_same_frame"
                else:
                    role = "suppressed_slot_not_in_risk_types_r761"
            ref = {
                "ref": f"reports/fusion/kimi_normal30_structured_fields_r751.json#slots[slot_index={sl['slot_index']}]",
                "source": INPUTS["kimi_structured_fields_r751"],
                "source_schema": S["schema"],
                "slot_index": sl["slot_index"],
                "sample_id": sid,
                "risk_type": sl["risk_type"],
                "visual_verdict_under_user_policy": verdict,
                "kimi_reason": sl["reason"],
                "structured_fields": sl["structured_fields"],
                "field_evidence": sl["field_evidence"],
                "r747_verdict": sl["r747_verdict"],
                "r747_consistency": sl["r747_consistency"],
                "source_image": sl["source_image"],
                "source_image_sha256": sl["source_image_sha256"],
                "evidence_role_r761": role,
                "counts_toward_a4_candidate_r761": True,
                "counts_as_risk_support_r761": verdict == "risk",
            }
            evidence_refs.append(ref)

            if verdict == "risk":
                item: dict[str, Any] = {
                    "risk_type": sl["risk_type"],
                    "kimi_slot_index": sl["slot_index"],
                    "kimi_slot_ref": ref["ref"],
                    "structured_fields": sl["structured_fields"],
                    "kimi_reason": sl["reason"],
                    "kimi_field_evidence": sl["field_evidence"],
                }
                if sl["risk_type"] == "ppe_missing":
                    present = list(sl["structured_fields"].get("present_ppe") or [])
                    missing = [p for p in REQUIRED_PPE if p not in present]
                    item.update({
                        "present_ppe": present,
                        "missing_ppe_r761": missing,
                        "required_ppe_r761": list(REQUIRED_PPE),
                        "missing_ppe_basis": (
                            "r746 1A: hands-on bench work requires lab_coat + goggles + gloves. "
                            "Kimi r751 slot 13 records hands_on_at_bench=true, present_ppe=['gloves'], "
                            "case_006=false, scene_mode='bench'; blue scrubs are not a lab coat and goggles are absent. "
                            "Risk rests on missing lab_coat+goggles, NOT on missing gloves (gloves are present)."
                        ),
                        "note_r761": "A4 早期的‘未戴手套’对象描述不成立、不沿用；r761 仍按缺白大褂+护目镜判 ppe_missing，实际有手套。",
                    })
                else:
                    sf = sl["structured_fields"]
                    item.update({
                        "label_state": sf.get("label_state"),
                        "label_visibility": sf.get("label_visibility"),
                        "ordinary_glassware": sf.get("ordinary_glassware"),
                        "teaching_display": sf.get("teaching_display"),
                        "in_cabinet": sf.get("in_cabinet"),
                    })
                    if sid == "commons_046":
                        item["note_r761"] = (
                            "红框标签内有浅淡两行字迹但放大后仍不可辨；label_state=illegible（不是 missing/空白）；"
                            "按 r746 2A，近景清晰且非普通器皿的标签不可辨仍构成 reagent_management 风险。"
                        )
                    elif sid == "commons_006":
                        item["note_r761"] = (
                            "右侧开放柜架多个清晰可检查的无标签非普通储存瓶（in_cabinet=true 的开放柜架仍算）；"
                            "按 r746 2A 构成 reagent_management 风险。同帧 PPE 槽因 case_006 例外为 no_risk，不列入 risk_types_r761。"
                        )
                    elif sid == "commons_044":
                        item["note_r761"] = (
                            "近景清晰无标签的非普通试剂/储存瓶（label_state=missing, clearly_visible, ordinary_glassware=false, in_cabinet=false）；"
                            "按 r746 2A 构成 reagent_management 风险。"
                        )
                risk_items.append(item)

        risk_types = [it["risk_type"] for it in risk_items]
        if risk_types != derived_risk_types.get(sid, []):
            raise ValueError(f"risk_types build mismatch for {sid}: {risk_types}")

        # Frame-level evidence summary string (compact, every slot).
        if frame_slots:
            evidence_summary = "；".join(
                f"slot {sl['slot_index']} {sl['risk_type']}→{sl['visual_verdict_under_user_policy']} "
                f"[{compact_fields(sl['structured_fields'])}]"
                for sl in frame_slots
            )
        else:
            evidence_summary = ""

        # Role-specific frame note.
        if sid_label == "invalid":
            label_note = "HTTP400无A4 raw，无候选、无Kimi槽；r761标记invalid并排除出全部指标，不按normal/TN计。"
        elif sid_outcome == "tp":
            label_note = (
                "用户r761决策③：normal30四帧按新口径算risk；Kimi r751对应槽为risk，作为证据支持。"
                "原normal_confirmed标签保留在original_user_label，不覆盖历史。"
            )
        elif sid_outcome == "fp":
            label_note = "Kimi r751对该候选槽判no_risk（普通玻璃器皿/教学展示/产品展示等）；r761标签normal；A4候选计FP。"
        elif sid_outcome == "human_review_pending":
            label_note = (
                "用户r761口径‘其余normal’→policy_label_r761=normal；但Kimi r751判human_review，"
                "A4评估中保留为human_review_pending，不计FP也不计TN。"
            )
        elif sid_outcome == "tn":
            label_note = "A4无候选；Kimi r751只覆盖22个候选帧（无此帧槽）；r761标签normal；A4计TN。"
        else:
            label_note = ""

        key_notes = [n for n in S.get("key_evidence_notes", []) if sid in str(n)]

        rec: dict[str, Any] = {
            "frame_index": idx,
            "sample_id": sid,
            "image": rf.get("image") or ps.get("file_path"),
            "image_sha256": ps.get("file_sha256"),
            "original_user_label": "normal_confirmed",
            "original_user_label_history": {
                "value": "normal_confirmed",
                "preserved_from": "reports/fusion/kimi_normal30_policy_review_r747.json#per_frame.original_user_label",
                "also_in_probe": "reports/fusion/a4_normal30_independent_probe.json#samples.label_origin=user_confirmed_normal",
                "overwritten": False,
                "note": "历史标签原样保留；r761新标签另列于policy_label_r761。",
            },
            "label_basis": LABEL_BASIS,
            "policy_label_r761": sid_label,
            "valid_for_metrics_r761": not is_invalid,
            "validity_status_r761": "invalid_http400_no_a4_raw" if is_invalid else "valid",
            "risk_types_r761": risk_types,
            "risk_items_r761": risk_items,
            "a4_candidate": is_cand,
            "a4_candidate_status_r761": (
                "invalid_not_evaluated" if is_invalid else ("valid_candidate" if is_cand else "valid_no_candidate")
            ),
            "a4_output_status_r761": (
                "invalid_http400_no_a4_raw" if is_invalid else ("ok_candidate" if is_cand else "ok_no_candidate")
            ),
            "a4_risk_candidates_original": None if is_invalid else list(ps.get("risk_candidates") or []),
            "a4_candidate_slots_original": None if is_invalid else len(ps.get("risk_candidates") or []),
            "a4_outcome_r761": sid_outcome,
            "a4_outcome_note_r761": label_note,
            "kimi_structured_fields_frame_verdict_r751": frame_verdict_r751[sid],
            "prior_ai_policy_frame_verdict_r747": rf.get("policy_frame_verdict"),
            "prior_ai_policy_frame_verdict_r747_mapped": FRAME_R747_TO_R751.get(rf.get("policy_frame_verdict")),
            "kimi_evidence_summary_r761": evidence_summary,
            "evidence_refs_r761": evidence_refs,
            "kimi_key_evidence_notes_r751": key_notes,
            "metrics_bucket_r761": {
                "tp": sid_outcome == "tp",
                "fp": sid_outcome == "fp",
                "human_review_pending": sid_outcome == "human_review_pending",
                "tn": sid_outcome == "tn",
                "fn": sid_outcome == "fn",
                "invalid_excluded": sid_outcome == "invalid_excluded",
            },
        }
        frame_records.append(rec)

    # ---- summary / metrics ---------------------------------------------------
    summary_block: dict[str, Any] = {
        "frames_total": 30,
        "valid_frames": 28,
        "invalid_frames": 2,
        "invalid_frame_ids": ordered(invalid_ids),
        "policy_labels_all_30": {
            "risk": label_counts_all.get("risk", 0),
            "normal": label_counts_all.get("normal", 0),
            "invalid": label_counts_all.get("invalid", 0),
        },
        "policy_labels_valid28": {
            "risk": label_counts_valid.get("risk", 0),
            "normal": label_counts_valid.get("normal", 0),
        },
        "risk_frame_ids_r761": tp_ids,
        "normal_frame_ids_valid_r761": ordered([s for s in valid_ids if policy_label[s] == "normal"]),
        "a4_candidate_frames": len(cand_ids),
        "a4_candidate_frame_ids": cand_ids,
        "a4_candidate_slots": len(slots),
        "no_candidate_valid_frames": len(tn_ids),
        "no_candidate_valid_frame_ids": tn_ids,
        "kimi_slot_verdicts_r751": {
            "risk": slot_verdict_counts.get("risk", 0),
            "no_risk": slot_verdict_counts.get("no_risk", 0),
            "human_review": slot_verdict_counts.get("human_review", 0),
        },
        "kimi_frame_verdicts_r751": {
            "risk": frame_verdict_counts.get("risk", 0),
            "no_risk": frame_verdict_counts.get("no_risk", 0),
            "human_review": frame_verdict_counts.get("human_review", 0),
        },
        "outcome_counts_r761": {
            "tp": outcome_counts.get("tp", 0),
            "fp": outcome_counts.get("fp", 0),
            "human_review_pending": outcome_counts.get("human_review_pending", 0),
            "tn": outcome_counts.get("tn", 0),
            "fn": outcome_counts.get("fn", 0),
            "invalid_excluded": outcome_counts.get("invalid_excluded", 0),
        },
        "valid_frames_evaluated": 28,
        "identity": "valid28 = TP4 + FP12 + human_review_pending6 + TN6 (4+12+6+6=28); invalid2 excluded",
        "note_valid_normal_breakdown": (
            "policy_label_r761=normal on valid28 counts 24 = FP12 + human_review_pending6 + TN6. "
            "The six human-review frames are normal in the r761 label layer per user's 'else normal' rule, "
            "but are kept as human_review_pending in A4 metrics (not FP, not TN)."
        ),
    }

    slot_by_type: dict[str, dict[str, int]] = {}
    for rt in sorted(set(sl["risk_type"] for sl in slots)):
        c = Counter(sl["visual_verdict_under_user_policy"] for sl in slots if sl["risk_type"] == rt)
        slot_by_type[rt] = {
            "total": sum(c.values()),
            "risk": c.get("risk", 0),
            "no_risk": c.get("no_risk", 0),
            "human_review": c.get("human_review", 0),
        }

    metrics_block: dict[str, Any] = {
        "reference": "policy_label_r761 on valid28 (commons_054/055 invalid excluded)",
        "valid_frames": 28,
        "invalid_frames_excluded": 2,
        "invalid_frame_ids": ordered(invalid_ids),
        "reference_label_counts_valid28": {
            "risk": label_counts_valid.get("risk", 0),
            "normal": label_counts_valid.get("normal", 0),
        },
        "a4_candidate_frames": len(cand_ids),
        "a4_candidate_slots": len(slots),
        "tp": len(tp_ids),
        "fp": len(fp_ids),
        "human_review_pending": len(human_ids),
        "tn": len(tn_ids),
        "fn": len(fn_ids),
        "confusion_frame_level": {
            "tp": len(tp_ids),
            "fp": len(fp_ids),
            "human_review_pending": len(human_ids),
            "tn": len(tn_ids),
            "fn": len(fn_ids),
            "invalid_excluded": len(invalid_excluded_ids),
            "total": 30,
        },
        "candidate_precision_including_all_candidate_frames": {
            **ratio_block(len(tp_ids), len(cand_ids)),
            "label": "candidate_precision_all_22",
            "formula": "TP / all A4 candidate frames = 4/22; the 6 human_review_pending frames remain in the denominator and are not counted as TP",
        },
        "candidate_precision_excluding_human_review_pending": {
            **ratio_block(len(tp_ids), len(tp_ids) + len(fp_ids)),
            "label": "candidate_precision_TP_div_TP_plus_FP",
            "formula": "TP / (TP + FP) = 4 / (4 + 12); the 6 human_review_pending frames are excluded from the denominator",
            "tp": len(tp_ids),
            "fp": len(fp_ids),
            "human_review_pending_excluded": len(human_ids),
        },
        "recall": {
            **ratio_block(len(tp_ids), len(tp_ids) + len(fn_ids)),
            "formula": "TP / (TP + FN) = 4 / (4 + 0) on the valid28 r761 risk reference",
            "note": "Post-hoc same-dev only; all 4 r761 risk frames happened to have A4 candidates. Not an independent recall estimate or acceptance evidence.",
        },
        "human_review": {
            "frames": len(human_ids),
            "frame_ids": human_ids,
            "fraction_of_candidate_frames": f"{len(human_ids)}/{len(cand_ids)}",
            "percent_of_candidate_frames": pct(len(human_ids), len(cand_ids)),
            "fraction_of_valid_frames": f"{len(human_ids)}/28",
            "percent_of_valid_frames": pct(len(human_ids), 28),
            "note": "policy_label_r761=normal per user's 'else normal' rule, but A4 outcome stays human_review_pending; not counted as FP or TN.",
        },
        "auto_coverage": {
            **ratio_block(len(tp_ids), 28),
            "formula": "policy-confirmed risk frames (TP) / valid28 frames = 4/28",
            "note": "Fraction of valid frames receiving an A4-candidate-supported r761 risk label; not acceptance.",
        },
        "no_candidate_valid": {
            "tn": len(tn_ids),
            "fn": len(fn_ids),
            "tn_frame_ids": tn_ids,
            "fraction_tn_of_valid": f"{len(tn_ids)}/28",
            "percent_tn_of_valid": pct(len(tn_ids), 28),
        },
        "candidate_false_alarm_among_resolved_candidates": {
            **ratio_block(len(fp_ids), len(tp_ids) + len(fp_ids)),
            "formula": "FP / (TP + FP) = 12 / 16 = 75%",
            "note": "12 of 16 policy-resolved A4 candidate frames are false alarms under r761; 6 further candidate frames remain human_review_pending.",
        },
        "supporting_slot_level": {
            "slots_total": len(slots),
            "slot_verdicts": {
                "risk": slot_verdict_counts.get("risk", 0),
                "no_risk": slot_verdict_counts.get("no_risk", 0),
                "human_review": slot_verdict_counts.get("human_review", 0),
            },
            "by_risk_type": slot_by_type,
            "risk_slots": [
                {"slot_index": sl["slot_index"], "sample_id": sl["sample_id"], "risk_type": sl["risk_type"]}
                for sl in sorted(slots, key=lambda x: x["slot_index"])
                if sl["visual_verdict_under_user_policy"] == "risk"
            ],
            "note": "Frame-level metrics above; slot counts are supporting evidence only (A4 emitted 28 candidate slots on 22 frames).",
        },
    }

    # Historical all-normal view (old user labels) versus r761.
    old_auto_coverage = ratio_block(0, 28)
    historical_block: dict[str, Any] = {
        "status": "historical_only_not_overwritten",
        "old_original_user_label_all_frames": "normal_confirmed",
        "old_original_label_source": "reports/fusion/kimi_normal30_policy_review_r747.json#per_frame.original_user_label (preserved; also probe label_origin=user_confirmed_normal)",
        "old_reference_on_valid28": {"risk": 0, "normal": 28},
        "old_a4_candidate_frames": 22,
        "old_a4_candidate_frame_rate_valid28": {
            "fraction": "22/28",
            "percent": pct(22, 28),
            "note": "22 of 28 valid frames had A4 candidates under the old all-normal reference.",
        },
        "naive_old_all_normal_view_metrics": {
            "description": "Historical comparison recomputed in this report, NOT an official old-report metric and NOT current r761 view. Against all-normal labels (zero reference risk frames), every A4 candidate frame is a false alarm.",
            "tp": 0,
            "fp_if_all_candidates_treated_as_false_alarms": 22,
            "tn": 6,
            "fn": 0,
            "candidate_precision_all_candidate_frames": ratio_block(0, 22),
            "candidate_precision_excluding_human_pending": ratio_block(0, 16),
            "recall": {
                "numerator": 0,
                "denominator": 0,
                "fraction": "0/0",
                "value": None,
                "percent": None,
                "note": "undefined: zero reference-risk frames under the all-normal view",
            },
            "auto_coverage": old_auto_coverage,
        },
        "prior_ai_review_r747_background": {
            "note": "r747 was Kimi AI visual review under r746, not human gold and did not overwrite user labels. It reported 4 any_true_risk / 12 normal_or_false_alarm / 6 human_review_unclear and flagged conflict with normal_confirmed on 006/035/044/046; user r761 item 3 resolved that conflict by making those four risk.",
            "candidate_frame_verdicts": {
                "any_true_risk": 4,
                "normal_or_false_alarm": 12,
                "human_review_unclear": 6,
            },
            "conflict_frames_with_old_normal_labels": ["commons_006", "commons_035", "commons_044", "commons_046"],
        },
        "comparison_note": (
            "Under the historical all-normal view: 0 risk, A4 flagged 22/28 valid frames as candidates, candidate precision 0/22 or 0/16 = 0%, "
            "recall undefined (0/0), auto coverage 0/28 = 0%. Under r761: risk4/normal24 on valid28, TP4/FP12/human6/TN6, "
            "candidate precision 4/22 and 4/16, recall 4/4, auto coverage 4/28. The four frames 006/035/044/046 now count as risk, "
            "so the all-normal view is historical only and is no longer the current r761 view."
        ),
    }

    crosschecks_block: dict[str, Any] = {
        "candidate_frame_sets_agree_across_probe_r743_r747_r751": True,
        "candidate_frame_count": len(cand_ids),
        "candidate_slot_count": len(slots),
        "r747_vs_r751_slot_verdicts_consistent": "28/28",
        "r747_vs_r751_frame_verdicts_consistent": "22/22 candidate frames",
        "image_sha256_match_probe_vs_kimi_r751": "22/22 candidate frames",
        "invalid_frames_http400_no_a4_raw": ordered(invalid_ids),
        "invalid_excluded_from_all_metrics": True,
        "r761_override_frames_grounded_in_kimi_risk_slots": {
            sid: {"risk_types_r761": derived_risk_types[sid], "kimi_risk_slot_indexes": EXPECTED_RISK_SLOT_INDEX[sid]}
            for sid in EXPECTED_RISK_FRAMES
        },
        "counts_identity": "valid28 = TP4 + FP12 + human_review_pending6 + TN6; invalid2 excluded",
        "protected_old_artifacts_sha256_unchanged": verify_protected_unchanged(protected_before),
        "git_commit_or_push": False,
        "api_calls": 0,
    }

    evidence_index = [
        {
            "slot_index": sl["slot_index"],
            "sample_id": sl["sample_id"],
            "risk_type": sl["risk_type"],
            "visual_verdict_under_user_policy": sl["visual_verdict_under_user_policy"],
            "counts_as_risk_support_r761": sl["visual_verdict_under_user_policy"] == "risk",
            "evidence_ref": f"reports/fusion/kimi_normal30_structured_fields_r751.json#slots[slot_index={sl['slot_index']}]",
        }
        for sl in sorted(slots, key=lambda x: x["slot_index"])
    ]

    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "task": "task-137",
        "title": "normal30 r761 新标签与 A4 指标（用户决策③：006/035/044/046改risk；历史保留）",
        "generated_at": generated_at,
        "status": "complete",
        "language": "zh-CN",
        "label_basis": LABEL_BASIS,
        "user_decision_source": "reports/fusion/user_decisions_r761.md#3",
        "user_decision_item": "3. normal30四帧：commons_006/035/044/046 按新口径算risk（006 reagent；035 PPE缺lab_coat+goggles、实际有gloves；044 reagent；046 reagent-illegible）。保留原normal_confirmed历史，新建r761标签/统计；旧报告作历史。",
        "scope": "normal30 30帧全量（含无效2帧标记invalid）；有效A4 28帧指标；22个A4候选帧/28槽；旧全normal口径仅作历史对比。",
        "flags": {
            "post_hoc_same_dev": True,
            "ai_visual_evidence_only": True,
            "human_gold": False,
            "acceptance": False,
            "default_change": False,
            "old_a4_raw_or_reports_modified": False,
            "old_default_config_modified": False,
            "blind_or_gold_modified": False,
            "git_commit_or_push": False,
            "zero_api": True,
            "user_label_update_r761_not_acceptance": True,
        },
        "r761_decision_execution": {
            "label_basis": LABEL_BASIS,
            "override_to_risk": {
                sid: {
                    "risk_types_r761": derived_risk_types[sid],
                    "kimi_risk_slot_indexes": EXPECTED_RISK_SLOT_INDEX[sid],
                    "effect": "policy_label_r761=risk; original_user_label=normal_confirmed preserved",
                }
                for sid in EXPECTED_RISK_FRAMES
            },
            "else_on_valid_frames": "policy_label_r761=normal",
            "invalid_frames": "commons_054/commons_055 -> policy_label_r761=invalid; excluded from all metrics; not labeled normal or TN",
            "risk_type_note": "risk_types_r761 uses canonical r746/r751 names: reagent_management (=reagent) and ppe_missing (=PPE). 035 is ppe_missing only; its reagent slot 14 is human_review and is not listed as a risk type. 006 is reagent_management only; its PPE slot is no_risk by case_006 exception.",
        },
        "inputs": inputs_meta,
        "produced_files_expected": [SCRIPT_REL, OUT_JSON_REL, OUT_MD_REL],
        "output_files": [OUT_JSON_REL, OUT_MD_REL],
        "protected_old_artifacts": protected_before,
        "summary": summary_block,
        "roster_lists_r761": {
            "tp": tp_ids,
            "fp": fp_ids,
            "human_review_pending": human_ids,
            "tn": tn_ids,
            "fn": fn_ids,
            "invalid_excluded": invalid_excluded_ids,
        },
        "metrics_a4_r761": metrics_block,
        "historical_all_normal_view": historical_block,
        "crosschecks_r761": crosschecks_block,
        "kimi_evidence_index_r761": evidence_index,
        "frames": frame_records,
        "caveats": [
            "这是用户r761确认的标签更新与同dev事后统计，不是模型/系统验收，不改默认、阈值或生产配置。",
            "normal30是同一开发集post-hoc，存在过拟合风险；recall 4/4 只表示该dev集4个r761风险帧恰好都有A4候选，不是独立召回估计；不得外推FPR/召回/非劣性。",
            "Kimi r751/r747是AI视觉证据抽取/复核，不是人工金标；r761 risk_types与结构化字段引用以r751为准。",
            "006/035/044/046原normal_confirmed标签保留在original_user_label；r761标签另列，旧报告作历史、不修改。",
            "035的risk是缺白大褂+护目镜、实际有手套；不沿用旧A4‘未戴手套’描述；reagent槽仍human_review且不列入risk_types。",
            "046为label_state=illegible（浅淡不可辨字迹，不是空白/缺失）；按2A仍risk。",
            "commons_054/055因HTTP400无A4 raw，标记invalid并排除出22候选帧/28槽/28有效帧及全部指标；不得当normal或TN。",
            "6个human_review_pending帧在policy_label_r761层为normal（用户‘其余normal’），但在A4指标中保留待定，不计FP/TN；两个候选精确率口径已分别给出4/22与4/16。",
            "旧全normal口径下A4候选22/28均为候选（按旧参考均是假警报）；该对比只作历史，不覆盖旧报告/旧raw，也不代表当前r761口径。",
            "本次只写r761新脚本与JSON/MD新报告（--apply）；旧A4 raw/报告/默认配置/blind/gold未改，未commit/push，零API。",
        ],
        "limitations": [
            "Tiny n (30 executed; 28 valid; 22 A4 candidate frames; 4 r761 risk frames); post-hoc same normal30 dev set.",
            "The r761 risk labels rest on user decision plus Kimi AI structured visual evidence; they are not independent human gold.",
            "Candidate precision 4/22 includes 6 human_review_pending in the denominator; 4/16 excludes them. Neither is a deployment precision estimate.",
            "Recall 4/4 is same-dev only and cannot support generalization or recall claims on unseen data.",
            "Auto coverage 4/28 = 14.29% and 12/16 resolved candidates false alarms indicate limited utility on this dev set; fresh blind validation is required before any claim.",
            "Old all-normal view is retained only for historical contrast and is no longer the current r761 view.",
        ],
    }
    return payload


def render_md(payload: dict[str, Any]) -> str:
    s = payload["summary"]
    m = payload["metrics_a4_r761"]
    h = payload["historical_all_normal_view"]
    flags = payload["flags"]

    def pct_str(n: float | None) -> str:
        return "N/A" if n is None else f"{n:.2f}%"

    lines: list[str] = []
    lines.append("# normal30 r761 新标签与 A4 指标（task-137）")
    lines.append("")
    lines.append(f"- **schema**：`{payload['schema']}`｜**generated_at**：`{payload['generated_at']}`｜**status**：`{payload['status']}`（产物完成；非验收）")
    lines.append(f"- **label_basis**：`{payload['label_basis']}`｜**用户决策来源**：`reports/fusion/user_decisions_r761.md` 第3条（“3.按新的算”）")
    lines.append("- **范围**：normal30 30帧全量；有效A4 28帧（commons_054/055 HTTP400无raw，标记invalid并排除出22候选/28槽/全部指标）；历史 original_user_label=normal_confirmed 全量保留。")
    lines.append("- **边界**：用户r761标签更新 + Kimi AI结构化视觉证据（r751/r747）；同dev post-hoc；非人工金标、非验收、非FPR/召回/非劣性证据；不改默认/阈值、不改旧A4 raw/报告/blind/gold；零API、未commit/push。")
    lines.append("")
    lines.append("## 结论摘要（r761）")
    lines.append("")
    lines.append(f"- **30帧r761标签**：risk **{s['policy_labels_all_30']['risk']}** / normal **{s['policy_labels_all_30']['normal']}** / invalid **{s['policy_labels_all_30']['invalid']}**；其中有效28帧 = risk **{s['policy_labels_valid28']['risk']}** / normal **{s['policy_labels_valid28']['normal']}**。")
    lines.append(f"- **r761 risk 四帧**：`commons_006`（reagent_management）、`commons_035`（ppe_missing：缺lab_coat+goggles，实际有gloves）、`commons_044`（reagent_management）、`commons_046`（reagent_management；label_state=illegible）。")
    lines.append(f"- **A4候选帧22帧**：TP **{m['tp']}**（006/035/044/046）；FP **{m['fp']}**（021/031/037/042/051/061/064/066/067/068/069/071）；human_review_pending **{m['human_review_pending']}**（005/011/016/045/047/049）；无候选有效帧 TN **{m['tn']}**（041/048/070/075/076/077）；FN **{m['fn']}**；invalid excluded **{m['confusion_frame_level']['invalid_excluded']}**（054/055）。")
    lines.append(f"- **指标**：候选精确率（全部22候选帧含人审待定在分母，人审不计TP）= **{m['candidate_precision_including_all_candidate_frames']['fraction']} = {pct_str(m['candidate_precision_including_all_candidate_frames']['percent'])}**；候选精确率（TP/(TP+FP)，剔除6个人审待定）= **{m['candidate_precision_excluding_human_review_pending']['fraction']} = {pct_str(m['candidate_precision_excluding_human_review_pending']['percent'])}**；recall = **{m['recall']['fraction']} = {pct_str(m['recall']['percent'])}**（同dev）；人审待定 **6帧**；自动覆盖 = **{m['auto_coverage']['fraction']} = {pct_str(m['auto_coverage']['percent'])}**；无候选TN **6/6**。")
    lines.append(f"- **核验等式**：有效28 = TP4 + FP12 + human_review_pending6 + TN6（4+12+6+6=28）；invalid2不计。已裁决候选帧中12/16为误报（{pct_str(m['candidate_false_alarm_among_resolved_candidates']['percent'])}）。")
    lines.append("- **历史全normal口径**：旧标签30帧均normal_confirmed（保留）；旧视角有效28 risk0/normal28 → A4候选22帧全属假警报；候选精确率 0/22 或 0/16 = 0%；recall 0/0 未定义；自动覆盖 0/28 = 0%。**仅历史对比，旧报告/旧raw不改；四帧改risk后“全normal”不再是当前口径。**")
    lines.append("")

    lines.append("## A4 指标口径与数值（valid28，r761参考）")
    lines.append("")
    metrics_rows = [
        ["候选精确率（全部A4候选帧，含人审待定）", "TP / 全部候选帧 = 4/22；6个human_review_pending留在分母且不计TP", f"**{m['candidate_precision_including_all_candidate_frames']['fraction']} = {pct_str(m['candidate_precision_including_all_candidate_frames']['percent'])}**"],
        ["候选精确率（TP/(TP+FP)，不含人审待定）", "TP/(TP+FP) = 4/(4+12)；6个人审待定剔除出分母", f"**{m['candidate_precision_excluding_human_review_pending']['fraction']} = {pct_str(m['candidate_precision_excluding_human_review_pending']['percent'])}**"],
        ["召回（r761风险帧，同dev）", "TP/(TP+FN) = 4/(4+0)", f"**{m['recall']['fraction']} = {pct_str(m['recall']['percent'])}**（仅同dev；非独立召回估计）"],
        ["human_review_pending", "Kimi r751判human_review的A4候选帧；r761标签层为normal但不计FP/TN", f"**{m['human_review']['frames']}帧**（{m['human_review']['fraction_of_candidate_frames']}={pct_str(m['human_review']['percent_of_candidate_frames'])}候选；{m['human_review']['fraction_of_valid_frames']}={pct_str(m['human_review']['percent_of_valid_frames'])}有效）"],
        ["自动覆盖 auto coverage", "TP / valid28 = 4/28", f"**{m['auto_coverage']['fraction']} = {pct_str(m['auto_coverage']['percent'])}**"],
        ["无候选有效帧", "valid28中A4无候选的6帧；r761均normal", f"**TN {m['tn']} / FN {m['fn']}**（{m['no_candidate_valid']['fraction_tn_of_valid']}有效帧）"],
        ["invalid excluded", "HTTP400无A4 raw；不参与22候选/28槽/28有效帧", f"**{m['invalid_frames_excluded']}帧**：`commons_054`、`commons_055`"],
    ]
    lines += md_table(["指标", "定义/公式", "数值"], metrics_rows)
    lines.append("")
    lines.append(f"> 口径说明：`policy_label_r761=normal` 在有效28帧有24帧 = FP12 + human_review_pending6 + TN6。6个人审待定帧按用户“其余normal”在标签层记normal，但在A4评估中保持待定，不计入FP或TN；因此候选精确率同时报告4/22与4/16。A4候选=原始A4输出候选（22帧/28槽），≠自动确认。本次是用户确认的标签更新，不是系统验收。")
    lines.append("")

    lines.append("## 30帧r761新标签全量（历史 original_user_label 保留）")
    lines.append("")
    label_rows = []
    for fr in payload["frames"]:
        refs = fr["evidence_refs_r761"]
        if refs:
            ev = "；".join(
                f"slot {r['slot_index']} `{r['risk_type']}`→{r['visual_verdict_under_user_policy']} ({compact_fields(r['structured_fields'])})"
                for r in refs
            )
        elif fr["policy_label_r761"] == "invalid":
            ev = "HTTP400无A4 raw；无Kimi槽；不计指标"
        else:
            ev = "A4无候选；Kimi r751未覆盖（无槽）"
        rt = "、".join(fr["risk_types_r761"]) if fr["risk_types_r761"] else "—"
        label_rows.append([
            str(fr["frame_index"]),
            f"`{fr['sample_id']}`",
            "normal_confirmed",
            f"**{fr['policy_label_r761']}**",
            rt,
            "true" if fr["a4_candidate"] else "false",
            f"`{fr['a4_outcome_r761']}`",
            ev,
        ])
    lines += md_table(["#", "sample_id", "original_user_label（历史保留）", "policy_label_r761", "risk_types_r761", "a4_candidate", "A4 outcome", "Kimi r751结构化字段证据（slot→verdict；字段）"], label_rows)
    lines.append("")
    lines.append("> `a4_candidate=false` 有两种情况：6个有效无候选帧（041/048/070/075/076/077；Kimi r751未覆盖，无槽）；2个invalid帧（054/055；HTTP400无raw）。invalid帧的 `policy_label_r761=invalid`，不按normal或TN计。")
    lines.append("")

    lines.append("## 四帧改判依据（r761：原normal_confirmed保留，新标签risk）")
    lines.append("")
    risk_frames = {fr["sample_id"]: fr for fr in payload["frames"] if fr["policy_label_r761"] == "risk"}
    for sid in ["commons_006", "commons_035", "commons_044", "commons_046"]:
        fr = risk_frames[sid]
        lines.append(f"### `{sid}` → risk：`{'`、`'.join(fr['risk_types_r761'])}`")
        lines.append("")
        for item in fr["risk_items_r761"]:
            ref = next(r for r in fr["evidence_refs_r761"] if r["slot_index"] == item["kimi_slot_index"])
            lines.append(f"- **Kimi r751 slot {item['kimi_slot_index']}**（`{item['risk_type']}`，verdict=`risk`，r747=`{ref['r747_verdict']}` consistent）：`{json.dumps(item['structured_fields'], ensure_ascii=False)}`")
            lines.append(f"  - Kimi reason：{item['kimi_reason']}")
            if item["risk_type"] == "ppe_missing":
                lines.append(f"  - **present_ppe** = `{item['present_ppe']}`；**missing_ppe_r761** = `{item['missing_ppe_r761']}`；要求三件套 = `{item['required_ppe_r761']}`。")
                lines.append(f"  - 依据：{item['missing_ppe_basis']}")
                lines.append(f"  - 备注：{item['note_r761']}")
            else:
                lines.append(f"  - 备注：{item['note_r761']}")
        if sid == "commons_006":
            ppe_slot = next(r for r in fr["evidence_refs_r761"] if r["slot_index"] == 1)
            lines.append(f"- 同帧 slot 1 `ppe_missing` verdict=`no_risk`（`{json.dumps(ppe_slot['structured_fields'], ensure_ascii=False)}`；case_006例外，PPE候选抑制）→ 不列入 `risk_types_r761`。")
        if sid == "commons_035":
            re_slot = next(r for r in fr["evidence_refs_r761"] if r["slot_index"] == 14)
            lines.append(f"- 同帧 slot 14 `reagent_management` verdict=`human_review`（`{compact_fields(re_slot['structured_fields'])}`）→ 保留人审，不列入 `risk_types_r761`；035的frame risk来自slot 13 `ppe_missing`。")
        for note in fr["kimi_key_evidence_notes_r751"]:
            lines.append(f"- Kimi r751 关键证据备注：{note}")
        lines.append("")
    lines.append("> 以上四帧的 `original_user_label=normal_confirmed` 均在每帧记录中保留（`overwritten:false`）；`policy_label_r761=risk` 是用户r761新标签层。035按新口径的依据是缺白大褂+护目镜、实际有手套，旧A4“未戴手套”描述不沿用；046为 `label_state=illegible`（浅淡不可辨字迹，不是空白/缺失），按2A仍risk。")
    lines.append("")

    lines.append("## A4 分组明细（有效28帧；invalid2排除）")
    lines.append("")
    roster = payload["roster_lists_r761"]
    lines.append(f"- **TP（r761 risk 且 A4候选；{m['tp']}）**：`{'`、`'.join(roster['tp'])}`")
    lines.append(f"- **FP（r761 normal 且 A4候选；Kimi r751 no_risk；{m['fp']}）**：`{'`、`'.join(roster['fp'])}`")
    lines.append(f"- **human_review_pending（r761标签normal但Kimi human_review；不计FP/TN；{m['human_review_pending']}）**：`{'`、`'.join(roster['human_review_pending'])}`")
    lines.append(f"- **TN（A4无候选；r761 normal；{m['tn']}）**：`{'`、`'.join(roster['tn'])}`")
    lines.append(f"- **FN**：`{roster['fn'] or '无'}`（0）")
    lines.append(f"- **invalid_excluded（HTTP400，无raw；{len(roster['invalid_excluded'])}）**：`{'`、`'.join(roster['invalid_excluded'])}`")
    lines.append("")
    lines.append("### 槽级支持信息（28个A4候选槽；22候选帧）")
    lines.append("")
    slot = m["supporting_slot_level"]
    sv = slot["slot_verdicts"]
    lines.append(f"- 槽级汇总：共 **{slot['slots_total']}** 槽 = risk **{sv['risk']}** + no_risk **{sv['no_risk']}** + human_review **{sv['human_review']}**。")
    lines.append("- 风险槽（4个）：" + "；".join(f"slot {x['slot_index']} `{x['sample_id']}` `{x['risk_type']}`" for x in slot["risk_slots"]))
    lines.append("")
    type_rows = []
    for rt, c in slot["by_risk_type"].items():
        type_rows.append([f"`{rt}`", str(c["total"]), str(c["risk"]), str(c["no_risk"]), str(c["human_review"])])
    lines += md_table(["risk_type", "total slots", "risk", "no_risk", "human_review"], type_rows)
    lines.append("")
    lines.append(f"> 多槽帧：006（ppe no_risk + reagent risk）、035（ppe risk + reagent human_review）、011（ppe no_risk + reagent human_review + spill no_risk）、016（同011结构）；其余18个候选帧各1个reagent槽。槽级risk4与帧级TP4一致；7个human_review槽落在6个帧（035另有1槽但帧因PPE risk为TP）。")
    lines.append("")

    lines.append("## 历史“全normal”口径对比（仅历史；旧报告/旧raw未改）")
    lines.append("")
    old = h["naive_old_all_normal_view_metrics"]
    lines.append(f"- 历史标签：`original_user_label=normal_confirmed` 30帧全部保留；旧参考有效28帧 = risk **0** / normal **28**。")
    lines.append(f"- 旧视角下A4候选 **22/28 = {pct_str(h['old_a4_candidate_frame_rate_valid28']['percent'])}** 有效帧被列为候选；因旧参考无风险帧，这22帧均为假警报候选（TP0；6无候选有效帧TN；0参考风险故无FN）。")
    lines.append("")
    hist_rows = [
        ["旧视角候选精确率（全部22候选帧）", "0/22", f"{old['candidate_precision_all_candidate_frames']['fraction']} = {pct_str(old['candidate_precision_all_candidate_frames']['percent'])}"],
        ["旧视角候选精确率（不含人审待定，0/16）", "0/16", f"{old['candidate_precision_excluding_human_pending']['fraction']} = {pct_str(old['candidate_precision_excluding_human_pending']['percent'])}"],
        ["旧视角召回", "0/0", f"{old['recall']['fraction']} = **N/A（未定义；无参考风险帧）**"],
        ["旧视角自动覆盖", "0/28", f"{old['auto_coverage']['fraction']} = {pct_str(old['auto_coverage']['percent'])}"],
    ]
    lines += md_table(["旧全normal口径指标（仅历史对比）", "参考风险=0", "数值"], hist_rows)
    lines.append("")
    lines.append(f"- **r747前序AI复核背景**：候选帧 verdict = any_true_risk4 / normal_or_false_alarm12 / human_review_unclear6；其中与旧normal_confirmed冲突的4帧正是006/035/044/046，r747未覆盖用户标签、仅提示冲突。用户r761第3条确认这4帧按新口径算risk，并由本报告落为新标签层。")
    lines.append(f"- **对比**：历史全normal：TP0/候选22/有效28，precision 0/22或0/16=0%，recall N/A，coverage 0/28=0%。r761：risk4/normal24，TP4/FP12/human6/TN6，precision 4/22与4/16，recall 4/4，coverage 4/28=14.29%。`all-normal` 不再是当前口径；旧报告/raw只作历史，不修改。")
    lines.append("")

    lines.append("## 输入、校验与留痕")
    lines.append("")
    lines.append("### 输入文件（只读；sha256）")
    lines.append("")
    for rec in payload["inputs"]:
        lines.append(f"- `{rec['path']}`（{rec['bytes']} bytes）→ `{rec['sha256']}`")
    lines.append("")
    cc = payload["crosschecks_r761"]
    lines.append("### 交叉校验")
    lines.append("")
    lines.append(f"- 候选帧集合在 probe / r743 / r747 / r751 四源一致：**{cc['candidate_frame_count']}帧 / {cc['candidate_slot_count']}槽**；r747↔r751 槽级verdict一致 **{cc['r747_vs_r751_slot_verdicts_consistent']}**、帧级一致 **{cc['r747_vs_r751_frame_verdicts_consistent']}**；候选帧原图sha256 probe↔Kimi一致 **{cc['image_sha256_match_probe_vs_kimi_r751']}**。")
    lines.append(f"- 无效帧：`{'`、`'.join(cc['invalid_frames_http400_no_a4_raw'])}`（HTTP400，无A4 raw，无候选/无Kimi槽）；已排除出22候选/28槽/28有效帧及全部指标。")
    lines.append(f"- 计数等式：{cc['counts_identity']}。")
    lines.append(f"- 四帧改判均由Kimi r751 risk槽支撑：`commons_006`→slot2 reagent_management；`commons_035`→slot13 ppe_missing；`commons_044`→slot16 reagent_management；`commons_046`→slot18 reagent_management。")
    lines.append(f"- 旧A4 raw/报告/默认配置的只读保护清单sha256前后不变：**{cc['protected_old_artifacts_sha256_unchanged']}**；本次零API、未commit/push，未修改blind/gold。")
    lines.append("")
    lines.append("### 受保护旧产物（只读；未修改）")
    lines.append("")
    for rec in payload["protected_old_artifacts"]:
        lines.append(f"- `{rec['path']}`｜{rec['role']}｜exists={rec['exists']}｜sha256=`{rec['sha256']}`")
    lines.append("")

    lines.append("## 边界与禁止外推")
    lines.append("")
    for c in payload["caveats"]:
        lines.append(f"- {c}")
    lines.append("")
    lines.append("**结论边界**：本报告是用户r761确认的标签更新（006/035/044/046改risk，其余有效帧normal，054/055 invalid排除）及同dev事后A4指标重算；不是验收、不是默认/阈值变更、不是独立盲测或人工金标。recall 4/4与coverage 4/28均只在当前normal30 dev有效，需新盲测后才能谈泛化；候选精确率4/22与4/16、12/16已裁决候选为误报均应如实呈现，不得包装为系统验收或生产效果。")
    lines.append("")
    lines.append(f"**产物**：`{SCRIPT_REL}`、`{OUT_JSON_REL}`、`{OUT_MD_REL}`（均为r761新文件；旧文件不改）。")
    lines.append("")
    return "\n".join(lines)


def md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    def esc(c: Any) -> str:
        return str(c).replace("|", "\\|").replace("\n", " ")
    out = ["| " + " | ".join(esc(h) for h in headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        out.append("| " + " | ".join(esc(c) for c in row) + " |")
    return out


def summary_for_stdout(payload: dict[str, Any], dry_run: bool) -> dict[str, Any]:
    m = payload["metrics_a4_r761"]
    s = payload["summary"]
    out = {
        "schema": payload["schema"],
        "task": payload["task"],
        "generated_at": payload["generated_at"],
        "dry_run": dry_run,
        "label_basis": payload["label_basis"],
        "status": payload["status"],
        "labels": {
            "all_30": s["policy_labels_all_30"],
            "valid28": s["policy_labels_valid28"],
            "risk_frames": s["risk_frame_ids_r761"],
            "risk_types_r761": {fr["sample_id"]: fr["risk_types_r761"] for fr in payload["frames"] if fr["policy_label_r761"] == "risk"},
            "invalid_frames": s["invalid_frame_ids"],
        },
        "a4": {
            "candidate_frames": m["a4_candidate_frames"],
            "candidate_slots": m["a4_candidate_slots"],
            "tp": m["tp"],
            "fp": m["fp"],
            "human_review_pending": m["human_review_pending"],
            "tn": m["tn"],
            "fn": m["fn"],
            "invalid_excluded": m["invalid_frames_excluded"],
            "precision_all_candidate_frames": m["candidate_precision_including_all_candidate_frames"]["fraction"],
            "precision_all_candidate_frames_percent": m["candidate_precision_including_all_candidate_frames"]["percent"],
            "precision_excluding_human_review": m["candidate_precision_excluding_human_review_pending"]["fraction"],
            "precision_excluding_human_review_percent": m["candidate_precision_excluding_human_review_pending"]["percent"],
            "recall": m["recall"]["fraction"],
            "recall_percent": m["recall"]["percent"],
            "human_review_frames": m["human_review"]["frames"],
            "auto_coverage": m["auto_coverage"]["fraction"],
            "auto_coverage_percent": m["auto_coverage"]["percent"],
            "lists": payload["roster_lists_r761"],
        },
        "historical_all_normal_view": {
            "old_reference_valid28": payload["historical_all_normal_view"]["old_reference_on_valid28"],
            "old_a4_candidate_frames": payload["historical_all_normal_view"]["old_a4_candidate_frames"],
            "precision_all_22": "0/22 (0%)",
            "precision_excluding_human": "0/16 (0%)",
            "recall": "0/0 undefined (N/A)",
            "auto_coverage": "0/28 (0%)",
            "status": payload["historical_all_normal_view"]["status"],
        },
        "flags": payload["flags"],
    }
    if not dry_run:
        out["output_files"] = payload["output_files"]
        out["artifacts_written"] = True
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="normal30 r761 policy labels + A4 metrics (task-137; zero API; new files only)")
    ap.add_argument("--apply", action="store_true", help="write the r761 JSON and MD reports (default: dry-run, no writes)")
    ap.add_argument("--json", action="store_true", help="print machine-readable JSON summary to stdout")
    args = ap.parse_args(argv)

    try:
        payload = build_payload()
        if args.apply:
            # Enforce write allowlist: only these two report outputs may be written.
            for target in (OUT_JSON, OUT_MD):
                if target.resolve().parent != FUSION.resolve():
                    raise RuntimeError(f"unsafe output path: {target}")
            if OUT_JSON.resolve() == OUT_MD.resolve():
                raise RuntimeError("JSON and MD outputs collide")
            before = snapshot_protected()
            created_existed = {str(p): p.exists() for p in (OUT_JSON, OUT_MD)}
            payload["artifacts_written"] = True
            md_text = render_md(payload) + "\n"
            md_sha = hashlib.sha256(md_text.encode("utf-8")).hexdigest()
            payload["write_check"] = {
                "md_bytes": len(md_text.encode("utf-8")),
                "md_sha256": md_sha,
                "protected_old_artifacts_unchanged_after_write": True,
                "previously_existed": created_existed,
                "write_allowlist": [OUT_JSON_REL, OUT_MD_REL],
                "json_self_hash_embedded": False,
                "note": "JSON cannot embed its own final sha256; compute sha256 of the written JSON file separately if needed.",
            }
            OUT_MD.write_bytes(md_text.encode("utf-8"))
            json_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
            OUT_JSON.write_bytes(json_text.encode("utf-8"))
            verify_protected_unchanged(before)
            if sha256_file(OUT_MD) != md_sha:
                raise RuntimeError("MD hash mismatch after write")
            if args.json:
                print(json.dumps(summary_for_stdout(payload, dry_run=False), ensure_ascii=False, indent=2))
            else:
                print(f"[applied] wrote {OUT_JSON_REL} ({OUT_JSON.stat().st_size} bytes) and {OUT_MD_REL} ({OUT_MD.stat().st_size} bytes)")
                print(f"labels all30={payload['summary']['policy_labels_all_30']} valid28={payload['summary']['policy_labels_valid28']}")
                print(f"A4: TP4/FP12/human_review_pending6/TN6; precision 4/22=18.18% (all candidates) and 4/16=25.00% (resolved); recall 4/4; auto coverage 4/28=14.29%; invalid2 excluded")
        else:
            if args.json:
                print(json.dumps(summary_for_stdout(payload, dry_run=True), ensure_ascii=False, indent=2))
            else:
                print("[dry-run] no files written; pass --apply to write r761 reports")
                print(f"labels all30={payload['summary']['policy_labels_all_30']} valid28={payload['summary']['policy_labels_valid28']}")
                print("r761 risk:", payload["summary"]["risk_frame_ids_r761"])
                print("A4: TP4/FP12/human_review_pending6/TN6; precision 4/22=18.18% (all candidates) and 4/16=25.00% (resolved); recall 4/4; auto coverage 4/28=14.29%; invalid2 excluded")
        return 0
    except Exception as exc:  # make failures explicit and non-zero
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
