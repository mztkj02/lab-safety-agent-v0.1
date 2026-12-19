"""Synthetic tests for record_bbox_confirmations.py (no real user data/CSV touched)."""
import json, subprocess, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "scripts"))
import record_bbox_confirmations as r  # noqa: E402


def by():
    return {
        "#14": {"image": "img14.jpg", "gtC": 4, "proposals": [{"box_id": i} for i in range(1, 5)]},
        "#19": {"image": "img19.jpg", "gtC": 2, "proposals": [{"box_id": i} for i in range(1, 3)]},
        "#28": {"image": "img28.jpg", "gtC": 3, "proposals": [{"box_id": i} for i in range(1, 3)]},
        "#42": {"image": "img42.jpg", "gtC": 5, "proposals": [{"box_id": i} for i in range(1, 5)]},
    }


def parse(line):
    return r.parse_reply_line(line, by())


def test_basic_list_yes():
    x = parse("#19：1、2是")
    assert x["confirmed_ids"] == [1, 2] and x["rejected_ids"] == []
    assert x["unspecified_ids"] == [] and x["missing_reported"] is None
    assert x["status"] == "partial"


def test_mixed_judgements_separated_by_enumeration_comma():
    x = parse("#14：1是、2是、3不是、4是")
    assert x["confirmed_ids"] == [1, 2, 4] and x["rejected_ids"] == [3]
    assert x["unspecified_ids"] == [] and x["invalid_refs"] == []


def test_missing_reported_consistent():
    x = parse("#28：1、2是，漏1个")
    assert x["confirmed_ids"] == [1, 2] and x["missing_reported"] == 1
    assert x["status"] == "complete" and x["unspecified_ids"] == []


def test_count_mismatch_flagged():
    x = parse("#42：1、2、3是，4不是，漏1个")
    assert x["confirmed_ids"] == [1, 2, 3] and x["rejected_ids"] == [4]
    assert x["missing_reported"] == 1 and x["status"] == "count_mismatch"


def test_range_shorthand():
    x = parse("#14 1-3是 4不是")
    assert x["confirmed_ids"] == [1, 2, 3] and x["rejected_ids"] == [4]


def test_all_yes_phrase():
    x = parse("#19 全部是")
    assert x["confirmed_ids"] == [1, 2] and x["unspecified_ids"] == [] and x["status"] == "partial"


def test_invalid_out_of_range_reference_is_not_guessed():
    x = parse("#19 3是")
    assert x["confirmed_ids"] == [] and x["invalid_refs"] == [3]
    assert x["status"] == "needs_review" and x["unparsed_segments"]


def test_conflict_is_flagged_not_overwritten():
    x = parse("#19 1是 1不是")
    assert x["conflicts"] and x["conflicts"][0]["box_id"] == 1
    assert x["status"] == "needs_review"


def test_unparsed_prose_is_not_guessed():
    x = parse("#19 看着像瓶子")
    assert x["confirmed_ids"] == [] and x["unparsed_segments"]
    assert x["status"] == "needs_review" and x["unspecified_ids"] == [1, 2]


def test_duplicate_and_rejected_repeat_is_idempotent():
    x = parse("#19 1、1是，2重复")
    assert x["confirmed_ids"] == [1] and x["rejected_ids"] == [2]


def _write_props(tmp_path):
    d = {"per_image": [{"contact_index": c, "image": v["image"], "gtC": v["gtC"], "proposals": v["proposals"]} for c, v in by().items()]}
    p = tmp_path / "props.json"; p.write_text(json.dumps(d), encoding="utf-8"); return p


def test_cli_dry_run_does_not_write(tmp_path):
    props = _write_props(tmp_path); out = tmp_path / "out.json"
    rc = r.main(["--text", "#19：1、2是\n#28：1、2是，漏1个", "--proposals", str(props), "--out", str(out)])
    assert rc == 0 and not out.exists()


def test_cli_apply_merges_and_overwrite_protection(tmp_path):
    props = _write_props(tmp_path); out = tmp_path / "out.json"
    rc = r.main(["--text", "#19：1、2是", "--proposals", str(props), "--out", str(out), "--apply", "--reviewer", "user-wechat"])
    assert rc == 0 and out.exists(); recs = json.loads(out.read_text(encoding="utf-8"))["records"]
    assert set(recs) == {"#19"} and recs["#19"]["reviewer"] == "user-wechat"
    # applying different index merges, preserves #19
    rc = r.main(["--text", "#28：1、2是，漏1个", "--proposals", str(props), "--out", str(out), "--apply"])
    assert rc == 0; recs = json.loads(out.read_text(encoding="utf-8"))["records"]
    assert set(recs) == {"#19", "#28"} and recs["#28"]["status"] == "complete"
    # existing index refusal without --overwrite
    before = out.read_text(encoding="utf-8")
    rc = r.main(["--text", "#28：全部是", "--proposals", str(props), "--out", str(out), "--apply"])
    assert rc == 1 and out.read_text(encoding="utf-8") == before
    # explicit overwrite replaces
    rc = r.main(["--text", "#28：全部是", "--proposals", str(props), "--out", str(out), "--apply", "--overwrite"])
    assert rc == 0; recs = json.loads(out.read_text(encoding="utf-8"))["records"]
    assert recs["#28"]["confirmed_ids"] == [1, 2] and recs["#28"]["reviewed_at"]


def test_non_reply_line_ignored_by_cli(tmp_path):
    props = _write_props(tmp_path); out = tmp_path / "out.json"
    rc = r.main(["--text", "好的我看一下\n#19：1、2是", "--proposals", str(props), "--out", str(out)])
    assert rc == 0 and not out.exists()
