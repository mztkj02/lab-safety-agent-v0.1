"""Synthetic tests for scripts/record_heat_annotations.py.

Everything here is synthetic: no real user reply exists yet, no real confirmation JSON is
written, and candidates are only model proposals (NOT GT). All CLI outputs go under tmp_path;
the real ``reports/fusion/a3_heat_human_confirmations.json`` and the r743 review sheet are
only ever read/hashed, never written by this test module.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import record_heat_annotations as r  # noqa: E402

SHEET_PATH = ROOT / "reports" / "fusion" / "heat_review_sheet_r743.json"
REAL_OUT = ROOT / "reports" / "fusion" / "a3_heat_human_confirmations.json"
NOW = "2026-12-19T20:00:00+08:00"
IDS = ["#06", "#08", "#10", "#33", "#34", "#35", "#39", "#43"]
CAND_COUNTS = {"#06": 2, "#08": 0, "#10": 1, "#33": 1, "#34": 0, "#35": 3, "#39": 2, "#43": 2}

SHEET = r.load_sheet(SHEET_PATH)
IDX = r.index_sheet(SHEET)

# Synthetic reply following the user-facing template. It is NOT a real reply.
# #43's third heat position is a free-text description (only 2 candidates exist on #43).
TEMPLATE = "\n".join([
    "#06：热源1=候选①；active=否；总数=1",
    "#08：热源1=左侧台面上的酒精灯；active=是；总数=1",
    "#10：热源1=候选①；active=否；总数=1",
    "#33：热源1=候选①；active=否；总数=1",
    "#34：热源1=右下角水浴锅；active=否；总数=1",
    "#35：热源1=候选①；热源2=候选②；热源3=候选③；active=否；总数=3",
    "#39：热源1=候选①；漏1个在右侧；active=否；总数=2",
    "#43：热源1=候选①；热源2=候选②；热源3=右侧加热板；active=是；总数=3",
])


def parse(line: str) -> dict:
    return r.parse_reply_line(line, IDX, reviewer="synthetic-test", now=NOW)


def payload(text: str) -> dict:
    return r.build_payload(text, SHEET, reviewer="synthetic-test", now=NOW)


def by_id(p: dict) -> dict:
    return {rec["contact_index"]: rec for rec in p["records"]}


def _real_output_snapshot():
    return REAL_OUT.read_bytes() if REAL_OUT.exists() else None


# --------------------------------------------------------------------------- sheet/snapshot
def test_sheet_snapshot_has_eight_images_and_expected_candidates():
    images = SHEET["images"]
    assert [im["contact_index"] for im in images] == IDS
    assert {im["contact_index"]: len(im.get("candidates", [])) for im in images} == CAND_COUNTS
    assert {im["contact_index"]: im["orig_gt_heat_count"] for im in images} == {
        "#06": 1, "#08": 1, "#10": 1, "#33": 1, "#34": 1, "#35": 1, "#39": 1, "#43": 3,
    }
    assert [im["contact_index"] for im in images if im["orig_active_heat_visible"]] == ["#06", "#08", "#10", "#33", "#34", "#35", "#39", "#43"]
    # the sheet stores orig_active as the strings "true"/"false"; records normalise via _truthy()
    assert {im["contact_index"]: im["orig_active_heat_visible"] for im in images} == {
        "#06": "false", "#08": "true", "#10": "false", "#33": "false",
        "#34": "false", "#35": "false", "#39": "false", "#43": "true",
    }
    assert [im["contact_index"] for im in images if r._truthy(im["orig_active_heat_visible"])] == ["#08", "#43"]


# --------------------------------------------------------------------------- full template
def test_synthetic_template_all_eight_lines_parse_to_complete_records():
    p = payload(TEMPLATE)
    assert p["schema"] == r.SCHEMA
    assert p["generated_at"] == NOW
    assert p["status"] == "human_reply_transcribed_pending_validation_not_gt"
    assert "NOT GT" in p["candidate_policy_note"] and "no invented bbox" in p["candidate_policy_note"]
    assert p["reviewer_default"] == "synthetic-test"
    assert p["records"][0]["reviewer"] == "synthetic-test" and p["records"][0]["reviewed_at"] == NOW

    s = p["summary"]
    assert s["images_total"] == 8 and s["images_mentioned"] == 8 and s["images_pending"] == 0
    assert s["mentioned_images"] == IDS and s["pending_images"] == []
    assert s["by_status"] == {
        "complete": 8, "partial": 0, "count_mismatch": 0, "needs_review": 0, "pending": 0,
    }
    assert s["complete_images"] == IDS
    assert s["reply_lines_total"] == 8 and s["top_level_errors"] == 0
    assert s["heat_entries_total"] == 12
    assert s["candidate_entries_total"] == 9
    assert s["free_text_entries_total"] == 3
    assert s["uncertain_entries_total"] == 0
    assert s["invalid_entries_total"] == 0
    assert s["candidates_mapped_total"] == 9
    assert s["missing_reported_total"] == 1
    assert s["missing_declared_images"] == ["#39"]
    assert s["rejected_candidate_refs_total"] == 0
    assert p["errors"] == [] and p["ignored_lines"] == []

    recs = by_id(p)
    assert [rec["status"] for rec in p["records"]] == ["complete"] * 8
    for cid in IDS:
        rec = recs[cid]
        assert rec["mentioned"] is True
        assert rec["errors"] == [] and rec["conflicts"] == [] and rec["unparsed_segments"] == []
        assert rec["count_check"]["consistent"] is True
    # #06 is candidate-only: 候选① -> 2-candidate sheet's first box
    e06 = recs["#06"]["heat_entries"]
    assert len(e06) == 1 and e06[0]["kind"] == "candidate"
    assert e06[0]["candidate_refs"] == [1] and e06[0]["bbox"] is None
    assert e06[0]["candidates"][0]["xyxy"] == [93.2, 24.5, 196.1, 75.6]
    assert recs["#06"]["active_answer"] == "no" and recs["#06"]["active"] is False
    # #08 and #34 are text-only: free-text kind, no candidates mapped
    for cid in ("#08", "#34"):
        rec = recs[cid]
        assert rec["candidates_snapshot"] == []
        e = rec["heat_entries"][0]
        assert e["kind"] == "free_text" and e["candidates"] == [] and e["bbox"] is None
    assert recs["#08"]["heat_entries"][0]["text"] == "左侧台面上的酒精灯"
    assert recs["#34"]["heat_entries"][0]["text"] == "右下角水浴锅"
    # #43: three heat entries, active=yes, total=3 -> complete
    rec43 = recs["#43"]
    assert rec43["active_answer"] == "yes" and rec43["active"] is True
    assert rec43["active_note"] is None and rec43["total_reported"] == 3
    assert rec43["count_check"] == {
        "heat_entries": 3, "missing_reported": 0, "sum": 3, "total_reported": 3, "consistent": True,
    }
    e43 = rec43["heat_entries"]
    assert [e["slot"] for e in e43] == [1, 2, 3]
    assert [e["kind"] for e in e43] == ["candidate", "candidate", "free_text"]
    assert [c["xyxy"] for c in e43[0]["candidates"]] == [[366.7, 257.7, 415.0, 291.4]]
    assert [c["xyxy"] for c in e43[1]["candidates"]] == [[248.3, 64.4, 299.4, 192.2]]
    assert e43[2]["text"] == "右侧加热板" and e43[2]["candidates"] == [] and e43[2]["bbox"] is None
    # #39: one candidate + explicitly missing 1 at the right == total 2
    rec39 = recs["#39"]
    assert rec39["missing_declared"] is True and rec39["missing_reported"] == 1
    assert rec39["missing_reports"] == [{"count": 1, "note": "在右侧", "source": "line", "raw": "漏1个在右侧"}]
    assert rec39["count_check"]["sum"] == 2 and rec39["count_check"]["consistent"] is True
    assert len(rec39["heat_entries"]) == 1


# --------------------------------------------------------------------------- candidate mapping
@pytest.mark.parametrize("cid,raw,no,xyxy", [
    ("#06", "候选①", 1, [93.2, 24.5, 196.1, 75.6]),
    ("#06", "候选②", 2, [91.0, 64.4, 189.2, 93.1]),
    ("#10", "候选①", 1, [23.1, 135.4, 221.5, 321.9]),
    ("#33", "候选①", 1, [41.1, 35.3, 112.6, 115.0]),
    ("#35", "候选②", 2, [680.6, 281.5, 703.6, 316.9]),
    ("#35", "候选③", 3, [132.7, 372.6, 163.8, 383.1]),
    ("#39", "候选②", 2, [34.7, 0.1, 89.0, 44.4]),
    ("#43", "候选①", 1, [366.7, 257.7, 415.0, 291.4]),
    ("#43", "候选②", 2, [248.3, 64.4, 299.4, 192.2]),
])
def test_candidate_number_maps_to_the_real_sheet_candidate_xyxy(cid, raw, no, xyxy):
    rec = parse(f"{cid}：热源1={raw}；active=否；总数=1")
    assert rec["status"] == "complete"
    e = rec["heat_entries"][0]
    assert e["kind"] == "candidate" and e["candidate_refs"] == [no]
    assert e["bbox"] is None  # never copied into a fabricated top-level bbox
    assert len(e["candidates"]) == 1
    mapped = e["candidates"][0]
    assert mapped["no"] == no and mapped["xyxy"] == xyxy
    sheet_c = r._candidates_by_no(IDX[cid])[no]
    assert mapped["xyxy"] == sheet_c["xyxy"]
    assert mapped["cls"] == sheet_c["cls"] and mapped["conf"] == sheet_c["conf"]
    assert mapped["source"] == sheet_c["source"] and mapped["source_label"] == sheet_c["source_label"]


@pytest.mark.parametrize("raw,refs", [
    ("候选①", [1]),
    ("①", [1]),
    ("候选1", [1]),
    ("1", [1]),
    ("候选①/②", [1, 2]),
    ("候选①、②", [1, 2]),
    ("候选1/2", [1, 2]),
    ("①②", [1, 2]),
    ("1、2", [1, 2]),
])
def test_candidate_reference_syntax_variants(raw, refs):
    rec = parse(f"#06：热源1={raw}；active=否；总数=1")
    assert rec["status"] == "complete" and rec["errors"] == []
    e = rec["heat_entries"][0]
    assert e["kind"] == "candidate" and e["candidate_refs"] == refs
    assert len(e["candidates"]) == len(refs)
    assert [c["no"] for c in e["candidates"]] == refs
    assert [c["xyxy"] for c in e["candidates"]] == [
        [93.2, 24.5, 196.1, 75.6], [91.0, 64.4, 189.2, 93.1],
    ][:len(refs)]


def test_same_object_candidate_refs_are_noted_as_duplicate_and_kept():
    rec = parse("#35：热源1=候选①②是同一个；热源2=候选③；active=否；总数=2")
    assert rec["status"] == "complete" and rec["errors"] == [] and rec["conflicts"] == []
    e1, e2 = rec["heat_entries"]
    assert e1["candidate_refs"] == [1, 2] and e1["duplicate_reported"] is True
    assert e1["same_object_note"] == "是同一个"
    assert len(e1["candidates"]) == 2
    assert [c["xyxy"] for c in e1["candidates"]] == [
        [708.9, 277.4, 779.9, 442.5], [680.6, 281.5, 703.6, 316.9],
    ]
    assert e2["candidate_refs"] == [3] and e2["duplicate_reported"] is False
    assert "candidate refs marked same/repeated by human" in rec["notes"]
    assert rec["count_check"]["consistent"] is True


# --------------------------------------------------------------------------- text-only / free text
@pytest.mark.parametrize("cid,text,active", [
    ("#08", "左上角、靠墙台面上的酒精灯（玻璃）", "是"),
    ("#34", "右下方台面边缘的水浴锅", "否"),
])
def test_text_only_08_and_34_preserve_free_text_and_have_no_candidates(cid, text, active):
    assert IDX[cid].get("candidates", []) == []
    rec = parse(f"{cid}：热源1={text}；active={active}；总数=1")
    assert rec["status"] == "complete"
    assert rec["candidates_snapshot"] == []
    assert rec["invalid_candidate_refs"] == [] and rec["errors"] == []
    e = rec["heat_entries"][0]
    assert e["kind"] == "free_text"
    assert e["text"] == text  # verbatim, including punctuation
    assert e["candidate_refs"] == [] and e["candidates"] == [] and e["bbox"] is None
    assert rec["active_answer"] == ("yes" if active == "是" else "no")
    assert rec["total_reported"] == 1 and rec["count_check"]["consistent"] is True


def test_free_text_position_on_candidate_image_is_preserved_without_fabricated_bbox():
    rec = parse("#06：热源1=左前方台面上的酒精灯；热源2=1号加热板；active=否；总数=2")
    assert rec["status"] == "complete" and rec["errors"] == []
    assert rec["invalid_candidate_refs"] == []
    e1, e2 = rec["heat_entries"]
    assert e1["kind"] == "free_text" and e1["text"] == "左前方台面上的酒精灯"
    # "1号加热板" begins with a digit but is a position/object phrase, not candidate ref 1
    assert e2["kind"] == "free_text" and e2["text"] == "1号加热板"
    for e in (e1, e2):
        assert e["candidate_refs"] == [] and e["candidates"] == [] and e["bbox"] is None
    assert rec["total_reported"] == 2 and rec["count_check"]["consistent"] is True


# --------------------------------------------------------------------------- active
@pytest.mark.parametrize("raw,answer,active_bool,status", [
    ("是", "yes", True, "complete"),
    ("否", "no", False, "complete"),
    ("不确定", "uncertain", None, "partial"),
    ("yes", "yes", True, "complete"),
    ("no", "no", False, "complete"),
])
def test_active_yes_no_uncertain(raw, answer, active_bool, status):
    rec = parse(f"#06：热源1=候选①；active={raw}；总数=1")
    assert rec["active_answer"] == answer
    assert rec["active"] == active_bool
    assert rec["active_raw_values"] == [raw]
    assert rec["status"] == status
    assert rec["count_check"]["consistent"] is True
    assert rec["heat_entries"][0]["bbox"] is None


def test_active_parenthetical_note_is_preserved_and_does_not_change_heat_text():
    rec = parse("#08：热源1=左上角酒精灯；active=是（正在加热）；总数=1")
    assert rec["active_answer"] == "yes" and rec["active"] is True
    assert rec["active_note"] == "正在加热"
    assert rec["active_raw_values"] == ["是（正在加热）"]
    assert rec["heat_entries"][0]["text"] == "左上角酒精灯"
    assert rec["status"] == "complete"


def test_invalid_or_conflicting_active_and_total_are_needs_review():
    # invalid active value -> not guessed; heat entry still recorded
    rec = parse("#06：热源1=候选①；active=maybe；总数=1")
    assert rec["status"] == "needs_review"
    assert rec["active_answer"] is None and rec["active"] is None
    assert any(e["code"] == "invalid_active" for e in rec["errors"])
    assert rec["heat_entries"][0]["candidate_refs"] == [1]

    # two different active answers -> conflict, first kept, needs_review
    rec2 = parse("#06：热源1=候选①；active=否；active=是；总数=1")
    assert rec2["status"] == "needs_review"
    assert rec2["active_answer"] == "no" and rec2["active"] is False
    assert rec2["conflicts"] == [{
        "field": "active_conflict", "existing": "no", "new": "yes",
        "existing_raw": "否", "new_raw": "是",
    }]

    # two different totals -> conflict, first kept, needs_review
    rec3 = parse("#06：热源1=候选①；active=否；总数=1；总数=2")
    assert rec3["status"] == "needs_review" and rec3["total_reported"] == 1
    assert rec3["conflicts"] == [{
        "field": "total_conflict", "existing": 1, "new": 2,
        "existing_raw": "1", "new_raw": "2",
    }]

    # non-numeric total -> invalid_total, not guessed
    rec4 = parse("#06：热源1=候选①；active=否；总数=很多")
    assert rec4["status"] == "needs_review" and rec4["total_reported"] is None
    assert any(e["code"] == "invalid_total" for e in rec4["errors"])


# --------------------------------------------------------------------------- invalid / conflicts
@pytest.mark.parametrize("cid,raw,invalid", [
    ("#06", "候选③", [3]),
    ("#06", "候选0", [0]),
    ("#06", "候选99", [99]),
    ("#39", "候选③", [3]),
    ("#35", "候选④", [4]),
    ("#08", "候选①", [1]),  # #08 has no candidates at all: every ref is invalid
])
def test_invalid_candidate_id_is_flagged_not_guessed(cid, raw, invalid):
    rec = parse(f"{cid}：热源1={raw}；active=否；总数=1")
    assert rec["status"] == "needs_review"
    assert rec["invalid_candidate_refs"] == invalid
    e = rec["heat_entries"][0]
    assert e["kind"] == "invalid_candidate"
    assert e["invalid_refs"] == invalid and e["candidates"] == [] and e["bbox"] is None
    err = [x for x in rec["errors"] if x["code"] == "invalid_candidate_ref"]
    assert err and err[0]["invalid_refs"] == invalid
    assert err[0]["available_refs"] == sorted(r._candidates_by_no(IDX[cid]).keys())


def test_conflicting_duplicate_heat1_slot_is_needs_review_and_first_value_kept():
    rec = parse("#06：热源1=候选①；热源1=候选②；active=否；总数=1")
    assert rec["status"] == "needs_review"
    assert len(rec["heat_entries"]) == 1
    e = rec["heat_entries"][0]
    assert e["candidate_refs"] == [1] and e["candidates"][0]["xyxy"] == [93.2, 24.5, 196.1, 75.6]
    assert rec["conflicts"] == [{"field": "heat_slot_conflict", "slot": 1, "existing": "候选①", "new": "候选②"}]
    assert any(x["code"] == "heat_slot_conflict" for x in rec["errors"])
    assert rec["active_answer"] == "no" and rec["total_reported"] == 1
    assert rec["rejected_candidate_refs"] == []


def test_repeated_identical_heat_slot_is_idempotent_not_a_conflict():
    rec = parse("#06：热源1=候选①；热源1=候选①；active=否；总数=1")
    assert rec["status"] == "complete"
    assert rec["errors"] == [] and rec["conflicts"] == []
    assert rec.get("repeated_identical_slots") == [1]
    assert len(rec["heat_entries"]) == 1
    assert rec["heat_entries"][0]["candidate_refs"] == [1]


def test_conflicting_duplicate_reply_lines_for_same_image_are_needs_review():
    line1 = "#06：热源1=候选①；active=否；总数=1"
    line2 = "#06：热源1=候选②；active=否；总数=1"
    p = payload(line1 + "\n" + line2)
    assert p["summary"]["reply_lines_total"] == 2
    assert p["summary"]["images_mentioned"] == 1 and p["summary"]["images_pending"] == 7
    rec = by_id(p)["#06"]
    assert rec["status"] == "needs_review"
    assert rec["raw_line"] == line1  # first line's values are kept, not merged/overwritten
    assert rec["heat_entries"][0]["candidate_refs"] == [1]
    assert rec["duplicate_conflicting_lines"] == [line2]
    assert rec["conflicts"][0]["field"] == "conflicting_duplicate_line"
    assert any(e["code"] == "conflicting_duplicate_line" for e in rec["errors"])


def test_identical_duplicate_reply_lines_are_idempotent_not_conflict():
    line = "#06：热源1=候选①；active=否；总数=1"
    p = payload(line + "\n" + line)
    rec = by_id(p)["#06"]
    assert rec["status"] == "complete"
    assert rec["errors"] == [] and rec["conflicts"] == []
    assert rec["duplicate_identical_lines"] == [line]
    assert p["summary"]["reply_lines_total"] == 2 and p["summary"]["images_mentioned"] == 1


# --------------------------------------------------------------------------- count reconciliation
def test_count_check_entries_plus_missing_vs_total():
    # entries only: 2 != 3 -> count_mismatch
    rec = parse("#43：热源1=候选①；热源2=候选②；active=是；总数=3")
    assert rec["status"] == "count_mismatch"
    assert rec["count_check"] == {
        "heat_entries": 2, "missing_reported": 0, "sum": 2, "total_reported": 3, "consistent": False,
    }
    # #43's original sheet GT is 3, so the human total matches orig GT; only the entry sum differs.
    assert rec["total_differs_from_orig_gt"] is False

    # declared missing closes the gap: entries 1 + missing 1 == total 2
    rec2 = parse("#06：热源1=候选①；漏1个在右侧；active=否；总数=2")
    assert rec2["status"] == "complete"
    assert rec2["count_check"] == {
        "heat_entries": 1, "missing_reported": 1, "sum": 2, "total_reported": 2, "consistent": True,
    }
    assert rec2["missing_reported"] == 1 and rec2["missing_declared"] is True
    assert rec2["missing_reports"] == [{"count": 1, "note": "在右侧", "source": "line", "raw": "漏1个在右侧"}]
    assert rec2["heat_entries"][0]["candidates"][0]["xyxy"] == [93.2, 24.5, 196.1, 75.6]

    # missing declared inline as a heat slot: entries 1 + missing 1 != total 3 -> count_mismatch
    rec3 = parse("#06：热源1=候选①；热源2=漏1个在左边；active=否；总数=3")
    assert rec3["status"] == "count_mismatch"
    assert [e["slot"] for e in rec3["heat_entries"]] == [1]
    assert rec3["missing_reports"] == [{"slot": 2, "count": 1, "note": "在左边", "source": "热源2", "raw": "漏1个在左边"}]
    assert rec3["count_check"] == {
        "heat_entries": 1, "missing_reported": 1, "sum": 2, "total_reported": 3, "consistent": False,
    }
    assert rec3["heat_entries"][0]["bbox"] is None and rec3["missing_reported"] == 1

    # missing count beats entry count when total is not given -> partial (not complete)
    rec4 = parse("#06：热源1=候选①；漏1个在右侧；active=否")
    assert rec4["status"] == "partial" and rec4["total_reported"] is None
    assert rec4["count_check"]["consistent"] is None and rec4["count_check"]["missing_reported"] == 1


def test_missing_total_or_active_records_are_partial_not_complete():
    rec = parse("#06：热源1=候选①；active=否")
    assert rec["status"] == "partial" and rec["total_reported"] is None
    assert rec["count_check"]["consistent"] is None and rec["heat_entries"][0]["candidate_refs"] == [1]
    assert "total_missing" in rec["notes"]

    rec2 = parse("#06：热源1=候选①；总数=1")
    assert rec2["status"] == "partial" and rec2["active_answer"] is None
    assert rec2["count_check"]["consistent"] is True
    assert "active_missing" in rec2["notes"]


# --------------------------------------------------------------------------- uncertain / unparsed
def test_uncertain_heat_entries_are_partial_and_never_mapped_to_a_box():
    rec = parse("#10：热源1=候选①（不确定）；active=否；总数=1")
    assert rec["status"] == "partial"
    assert rec["errors"] == [] and rec["conflicts"] == []
    e = rec["heat_entries"][0]
    assert e["kind"] == "uncertain" and e["uncertain"] is True
    assert e["candidate_refs"] == [1] and e["candidates"] == [] and e["bbox"] is None
    assert e["text"] == "候选①（不确定）"
    assert rec["count_check"]["consistent"] is True and "uncertain_heat_entry" in rec["notes"]

    rec2 = parse("#43：热源1=候选①；热源2=候选②；热源3=不确定；active=是；总数=3")
    assert rec2["status"] == "partial" and rec2["count_check"]["consistent"] is True
    e3 = rec2["heat_entries"][2]
    assert e3["slot"] == 3 and e3["kind"] == "uncertain" and e3["uncertain"] is True
    assert e3["candidates"] == [] and e3["bbox"] is None and e3["text"] == "不确定"
    assert len(rec2["heat_entries"]) == 3


def test_unparsed_prose_is_needs_review_and_valid_parts_still_recorded():
    rec = parse("#06：热源1=候选①；随便看看；active=否；总数=1")
    assert rec["status"] == "needs_review"
    assert rec["unparsed_segments"] == ["随便看看"]
    assert any(e["code"] == "unparsed_segment" and e["segment"] == "随便看看" for e in rec["errors"])
    e = rec["heat_entries"][0]
    assert e["candidates"][0]["xyxy"] == [93.2, 24.5, 196.1, 75.6]
    assert rec["active_answer"] == "no" and rec["total_reported"] == 1
    assert rec["count_check"]["consistent"] is True

    rec2 = parse("#08：我看着像酒精灯")
    assert rec2["status"] == "needs_review"
    assert rec2["heat_entries"] == [] and rec2["active_answer"] is None and rec2["total_reported"] is None
    assert rec2["unparsed_segments"] == ["我看着像酒精灯"]


def test_unfilled_template_placeholders_are_needs_review_not_answers():
    for line in [
        "#06：热源1=候选①/②或方位+物名；active=否；总数=1",
        "#06：热源1=____；active=否；总数=1",
        "#06：热源1=方位+物名；active=否；总数=1",
    ]:
        rec = parse(line)
        assert rec["status"] == "needs_review", line
        e = rec["heat_entries"][0]
        assert e["kind"] == "placeholder" and e["candidates"] == [] and e["bbox"] is None
        assert any(x["code"] == "placeholder_unfilled" for x in rec["errors"])


def test_rejected_candidate_refs_are_recorded_and_use_plus_reject_conflicts():
    rec = parse("#06：热源1=候选①；候选②不对；active=否；总数=1")
    assert rec["status"] == "complete" and rec["errors"] == []
    assert rec["rejected_candidate_refs"] == [2]
    assert rec["heat_entries"][0]["candidate_refs"] == [1]

    rec2 = parse("#06：热源1=候选①；候选①不对；active=否；总数=1")
    assert rec2["status"] == "needs_review"
    assert rec2["rejected_candidate_refs"] == [1]
    assert rec2["conflicts"] == [{"field": "candidate_rejected_and_used", "candidate_no": 1}]
    assert any(e["code"] == "candidate_rejected_and_used" for e in rec2["errors"])


def test_group_candidate_rejection_and_ambiguous_or_phrase_are_not_guessed():
    # multi-ref rejection group: candidates ①② are rejected, candidate ③ is the heat source
    rec = parse("#35：热源1=候选③；候选①②不对；active=否；总数=1")
    assert rec["status"] == "complete" and rec["errors"] == [] and rec["conflicts"] == []
    assert rec["rejected_candidate_refs"] == [1, 2]
    e = rec["heat_entries"][0]
    assert e["candidate_refs"] == [3] and [c["xyxy"] for c in e["candidates"]] == [[132.7, 372.6, 163.8, 383.1]]

    # "候选①或②" is the unfilled template's either/or wording -> needs_review, never both/one guessed
    rec2 = parse("#06：热源1=候选①或②；active=否；总数=1")
    assert rec2["status"] == "needs_review"
    assert any(e["code"] == "placeholder_unfilled" for e in rec2["errors"])
    e2 = rec2["heat_entries"][0]
    assert e2["kind"] == "placeholder" and e2["candidates"] == [] and e2["bbox"] is None


# --------------------------------------------------------------------------- pending / ignored
def test_unmentioned_images_are_pending_and_nothing_is_inferred():
    p = payload(
        "#06：热源1=候选①；active=否；总数=1\n"
        "#43：热源1=候选①；热源2=候选②；热源3=右侧加热板；active=是；总数=3"
    )
    s = p["summary"]
    assert s["images_total"] == 8 and s["images_mentioned"] == 2 and s["images_pending"] == 6
    assert s["mentioned_images"] == ["#06", "#43"]
    assert s["pending_images"] == ["#08", "#10", "#33", "#34", "#35", "#39"]
    assert s["by_status"]["pending"] == 6 and s["by_status"]["complete"] == 2
    recs = by_id(p)
    for cid in ["#08", "#10", "#33", "#34", "#35", "#39"]:
        rec = recs[cid]
        assert rec["status"] == "pending"
        assert rec["mentioned"] is False and rec["reviewer"] is None and rec["reviewed_at"] is None
        assert rec["raw_line"] is None
        assert rec["active"] is None and rec["active_answer"] is None and rec["total_reported"] is None
        assert rec["heat_entries"] == [] and rec["missing_reports"] == []
        assert rec["errors"] == [] and rec["conflicts"] == [] and rec["unparsed_segments"] == []
        assert rec["count_check"] is None
        assert rec["candidates_snapshot"] == r._candidate_snapshot(IDX[cid])
        assert len(rec["candidates_snapshot"]) == CAND_COUNTS[cid]
        assert "not mentioned in reply" in rec["notes"]
    assert recs["#06"]["status"] == "complete" and recs["#43"]["status"] == "complete"
    assert len(recs["#43"]["heat_entries"]) == 3


def test_non_reply_lines_are_ignored_not_treated_as_answers():
    text = (
        "好的，我看了：\n\n"
        "#06：热源1=候选①；active=否；总数=1\n"
        "以上是我看到的\n"
        "06：热源1=候选①；active=否；总数=1\n"
        "#43：热源1=候选①；热源2=候选②；热源3=右侧加热板；active=是；总数=3\n"
    )
    p = payload(text)
    s = p["summary"]
    assert s["reply_lines_total"] == 2 and s["images_mentioned"] == 2 and s["images_pending"] == 6
    assert s["top_level_errors"] == 0 and p["errors"] == []
    assert [x["line_no"] for x in p["ignored_lines"]] == [1, 4, 5]
    assert [x["text"] for x in p["ignored_lines"]] == [
        "好的，我看了：", "以上是我看到的", "06：热源1=候选①；active=否；总数=1",
    ]
    rec06 = p["records"][0]
    assert rec06["contact_index"] == "#06" and rec06["status"] == "complete" and rec06["errors"] == []


def test_unknown_contact_index_is_top_level_error_not_an_extra_record():
    p = payload("#99：热源1=候选①；active=否；总数=1\n#06：热源1=候选①；active=否；总数=1")
    assert [e["code"] for e in p["errors"]] == ["unknown_contact_index"]
    assert p["errors"][0]["contact_index"] == "#99" and p["errors"][0]["line_no"] == 1
    assert p["summary"]["top_level_errors"] == 1
    assert p["summary"]["reply_lines_total"] == 2 and p["summary"]["images_mentioned"] == 1
    assert len(p["records"]) == 8 and all(rec["contact_index"] != "#99" for rec in p["records"])
    recs = by_id(p)
    assert recs["#06"]["status"] == "complete" and recs["#08"]["status"] == "pending"


# --------------------------------------------------------------------------- original untouched
def test_human_answers_never_rewrite_original_gt_and_sheet_is_not_mutated():
    sheet_before = json.dumps(SHEET, sort_keys=True, ensure_ascii=False)
    sheet_sha_before = hashlib.sha256(SHEET_PATH.read_bytes()).hexdigest()

    rec39 = parse("#39：热源1=候选①；漏1个在右边；active=是；总数=2")
    assert rec39["orig_gt_heat_count"] == 1 and rec39["orig_active_heat_visible"] is False
    assert rec39["total_reported"] == 2 and rec39["active"] is True
    assert rec39["total_differs_from_orig_gt"] is True and rec39["active_differs_from_orig"] is True
    assert "original GT unchanged" in rec39["notes"]
    assert rec39["status"] == "complete"

    rec35 = parse("#35：热源1=候选①；热源2=候选②；热源3=候选③；active=否；总数=3")
    assert rec35["orig_gt_heat_count"] == 1 and rec35["total_reported"] == 3
    assert rec35["total_differs_from_orig_gt"] is True
    assert rec35["active_differs_from_orig"] is False and rec35["orig_active_heat_visible"] is False
    assert len(rec35["heat_entries"]) == 3
    assert [c["xyxy"] for c in rec35["heat_entries"][0]["candidates"]] == [[708.9, 277.4, 779.9, 442.5]]
    assert "human total(3) != original sheet GT(1)" in rec35["notes"]

    rec43 = parse("#43：热源1=候选①；热源2=候选②；热源3=右侧加热板；active=是；总数=3")
    assert rec43["orig_gt_heat_count"] == 3 and rec43["total_differs_from_orig_gt"] is False
    assert rec43["orig_active_heat_visible"] is True and rec43["active_differs_from_orig"] is False

    payload(TEMPLATE)  # parsing must not mutate the loaded sheet either
    assert json.dumps(SHEET, sort_keys=True, ensure_ascii=False) == sheet_before
    assert hashlib.sha256(SHEET_PATH.read_bytes()).hexdigest() == sheet_sha_before


# --------------------------------------------------------------------------- CLI
def test_cli_dry_run_prints_summary_and_writes_nothing(tmp_path, capsys):
    out = tmp_path / "confirmations.json"
    rc = r.main([
        "--text", TEMPLATE, "--sheet", str(SHEET_PATH), "--out", str(out),
        "--reviewer", "synthetic-test", "--now", NOW,
    ])
    assert rc == 0
    assert not out.exists()
    assert list(tmp_path.iterdir()) == []  # no output, no temp file
    cap = json.loads(capsys.readouterr().out)
    assert cap["mode"] == "dry_run" and cap["apply"] is False and cap["written"] is False
    assert cap["out"] == str(out) and cap["would_write"] == str(out)
    assert cap["schema"] == r.SCHEMA and cap["generated_at"] == NOW
    assert cap["reviewer_default"] == "synthetic-test"
    assert cap["summary"]["by_status"]["complete"] == 8
    assert len(cap["records"]) == 8 and cap["records"][0]["contact_index"] == "#06"
    assert cap["records"][0]["heat_entries"][0]["candidates"][0]["xyxy"] == [93.2, 24.5, 196.1, 75.6]


def test_cli_apply_from_text_file_writes_only_out_and_leaves_real_files_untouched(tmp_path, capsys):
    real_before = _real_output_snapshot()
    sheet_sha = hashlib.sha256(SHEET_PATH.read_bytes()).hexdigest()
    reply = tmp_path / "reply.txt"
    reply.write_text(TEMPLATE + "\n", encoding="utf-8")
    out = tmp_path / "out" / "a3_heat_human_confirmations.json"

    rc = r.main([
        "--text-file", str(reply), "--sheet", str(SHEET_PATH), "--out", str(out),
        "--apply", "--reviewer", "synthetic-test", "--now", NOW,
    ])
    assert rc == 0 and out.exists()
    written = json.loads(out.read_text(encoding="utf-8"))
    assert written["schema"] == r.SCHEMA and written["generated_at"] == NOW
    assert written["status"] == "human_reply_transcribed_pending_validation_not_gt"
    assert written["reviewer_default"] == "synthetic-test"
    assert written["source_sheet"] == "reports/fusion/heat_review_sheet_r743.json"
    assert written["source_sheet_sha256"] == sheet_sha
    assert written["summary"]["by_status"]["complete"] == 8 and len(written["records"]) == 8
    assert written["records"][7]["contact_index"] == "#43"
    # the written confirmation payload itself carries no mode/apply keys (they are stdout-only)
    assert "mode" not in written and "apply" not in written and "written" not in written

    files = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file())
    assert files == ["out/a3_heat_human_confirmations.json", "reply.txt"]  # no .tmp.<pid> leftover
    cap = json.loads(capsys.readouterr().out)
    assert cap["mode"] == "applied" and cap["apply"] is True and cap["written"] is True
    assert cap["overwritten"] is False and cap["out"] == str(out)
    assert cap["summary"]["by_status"]["complete"] == 8

    # real default output and source sheet untouched by this test / CLI run
    assert _real_output_snapshot() == real_before
    assert hashlib.sha256(SHEET_PATH.read_bytes()).hexdigest() == sheet_sha


def test_cli_refuses_existing_out_without_overwrite_then_overwrite_replaces_whole_file(tmp_path, capsys):
    out = tmp_path / "out.json"
    base_args = ["--sheet", str(SHEET_PATH), "--out", str(out), "--now", NOW, "--reviewer", "synthetic-test"]
    rc = r.main(["--text", TEMPLATE, "--apply"] + base_args)
    assert rc == 0 and out.exists()
    capsys.readouterr()
    before_bytes = out.read_bytes()
    before_payload = json.loads(before_bytes)
    assert before_payload["summary"]["images_mentioned"] == 8
    assert before_payload["records"][0]["active"] is False
    assert before_payload["records"][0]["heat_entries"][0]["candidate_refs"] == [1]

    # existing output refused without --overwrite; bytes unchanged and no temp file left
    rc = r.main(["--text", "#06：热源1=候选②；active=是；总数=1", "--apply"] + base_args)
    assert rc == 2
    assert out.read_bytes() == before_bytes
    assert sorted(p.name for p in tmp_path.iterdir()) == ["out.json"]
    cap = json.loads(capsys.readouterr().out)
    assert cap["mode"] == "refused" and cap["written"] is False
    assert "--overwrite" in cap["error"]

    # explicit --overwrite replaces the whole payload (no merge with previous run)
    rc = r.main(["--text", "#06：热源1=候选②；active=是；总数=1", "--apply", "--overwrite"] + base_args)
    assert rc == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["out.json"]  # no .tmp leftover
    cap = json.loads(capsys.readouterr().out)
    assert cap["mode"] == "applied" and cap["written"] is True and cap["overwritten"] is True
    payload2 = json.loads(out.read_text(encoding="utf-8"))
    assert payload2["summary"]["images_mentioned"] == 1
    assert payload2["summary"]["pending_images"] == ["#08", "#10", "#33", "#34", "#35", "#39", "#43"]
    assert all(rec["status"] == "pending" for rec in payload2["records"][1:])
    rec = payload2["records"][0]
    assert rec["contact_index"] == "#06" and rec["status"] == "complete"
    assert rec["active"] is True and rec["active_answer"] == "yes"
    assert rec["orig_active_heat_visible"] is False and rec["active_differs_from_orig"] is True
    assert rec["total_reported"] == 1 and rec["count_check"]["consistent"] is True
    e = rec["heat_entries"][0]
    assert e["candidate_refs"] == [2] and e["candidates"][0]["xyxy"] == [91.0, 64.4, 189.2, 93.1]
    assert len(payload2["records"]) == 8


def test_cli_with_no_reply_lines_errors_and_writes_nothing(tmp_path, capsys):
    out = tmp_path / "nope.json"
    rc = r.main([
        "--text", "好的我看一下\n没有 # 号的行", "--sheet", str(SHEET_PATH),
        "--out", str(out), "--apply",
    ])
    assert rc == 2 and not out.exists()
    assert list(tmp_path.iterdir()) == []
    cap = json.loads(capsys.readouterr().out)
    assert cap["mode"] == "error" and "no #NN reply lines" in cap["error"]
    assert cap["summary"]["reply_lines_total"] == 0 and cap["summary"]["images_pending"] == 8
    assert len(cap["ignored_lines"]) == 2


def test_cli_unknown_contact_index_in_dry_run_returns_nonzero_and_reports_error(tmp_path, capsys):
    out = tmp_path / "never.json"
    rc = r.main([
        "--text", "#99：热源1=候选①；active=否；总数=1\n#06：热源1=候选①；active=否；总数=1",
        "--sheet", str(SHEET_PATH), "--out", str(out), "--now", NOW,
    ])
    assert rc == 1 and not out.exists()
    cap = json.loads(capsys.readouterr().out)
    assert cap["mode"] == "dry_run" and cap["summary"]["top_level_errors"] == 1
    assert [e["code"] for e in cap["errors"]] == ["unknown_contact_index"]
    assert not out.exists() and list(tmp_path.iterdir()) == []
