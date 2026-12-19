#!/usr/bin/env python3
"""Tests for scripts/record_a3_user_labels.py (tmp CSV/log copies only).

Run:  pytest tests/test_a3_record_user_labels.py -q
The real reports/fusion/a3_labeling_filled.csv and its reply log are never
written by these tests; every test uses tmp_path.
"""
from __future__ import annotations

import codecs
import csv
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import record_a3_user_labels as cli  # noqa: E402

BOM = codecs.BOM_UTF8
NOW = "2026-12-19T13:30:00+08:00"
APPROX_SUFFIX = "；container_count_gt 按用户≈估计值录入（近似、非精确）"
COLUMNS = [
    "contact_index",
    "image_id",
    "image_path",
    "width",
    "height",
    "container_count_gt",
    "heat_source_count_gt",
    "active_heat_visible",
    "label_region_visible_for_containers",
    "risk_types_gt",
    "notes",
    "annotator",
    "annotated_at",
    "annotation_status",
]

PREFILLED_OVERRIDE = {
    "container_count_gt": "7",
    "heat_source_count_gt": "1",
    "active_heat_visible": "true",
    "label_region_visible_for_containers": "some",
    "risk_types_gt": "flammable_near_heat",
    "notes": "旧备注",
    "annotator": "user_wechat",
    "annotated_at": "2026-12-18T09:00:00+08:00",
    "annotation_status": "single_user_wechat",
}
IDENTITY_FIELDS = ("contact_index", "image_id", "image_path", "width", "height")
PROTECTED_FIELDS = (*IDENTITY_FIELDS, "risk_types_gt")


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


def base_row(number: int) -> dict[str, str]:
    row = {col: "" for col in COLUMNS}
    row.update(
        {
            "contact_index": f"#{number:02d}",
            "image_id": f"img_{number:02d}",
            "image_path": f"data/real_ehs_curated/img_{number:02d}.jpeg",
            "width": str(260 + number),
            "height": "347",
            "annotation_status": "blank_template_not_labeled",
        }
    )
    return row


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\r\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in COLUMNS})


def write_labels(path: Path, overrides: dict[int, dict[str, str]] | None = None) -> list[dict[str, str]]:
    """Write a synthetic 45-row filled CSV (UTF-8 BOM + CRLF) and return rows."""
    rows: list[dict[str, str]] = []
    for number in range(1, 46):
        row = base_row(number)
        if overrides and number in overrides:
            row.update(overrides[number])
        rows.append(row)
    write_rows(path, rows)
    return rows


def read_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        rows = [dict(row) for row in reader]
    return fieldnames, rows


def by_index(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    return {row["contact_index"]: row for row in rows}


def read_log(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def run(argv: list[str], capsys) -> tuple[int, str, str]:
    code = cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def args_for(
    env: SimpleNamespace,
    text: str | Path,
    *,
    apply: bool = False,
    overwrite: bool = False,
    now: str | None = NOW,
) -> list[str]:
    argv: list[str] = []
    if isinstance(text, Path):
        argv += ["--text-file", str(text)]
    else:
        argv += ["--text", text]
    argv += ["--labels", str(env.labels), "--log", str(env.log)]
    if now is not None:
        argv += ["--now", now]
    if apply:
        argv.append("--apply")
    if overwrite:
        argv.append("--overwrite")
    return argv


@pytest.fixture
def env(tmp_path: Path) -> SimpleNamespace:
    labels = tmp_path / "a3_labeling_filled.csv"
    log = tmp_path / "a3_labeling_user_replies.md"
    write_labels(labels)
    return SimpleNamespace(labels=labels, log=log, tmp=tmp_path)


# ---------------------------------------------------------------------------
# 1. Dry-run is the default and touches nothing
# ---------------------------------------------------------------------------


def test_default_dry_run_previews_without_writing_any_file(env, capsys):
    before = env.labels.read_bytes()
    listing = sorted(p.name for p in env.tmp.iterdir())
    raw = "#16 12 0 否 部分可見\n"

    code, out, err = run(args_for(env, raw), capsys)
    assert code == 0 and err == ""
    assert "dry-run" in out and "未写入任何文件" in out
    assert "更新 #16" in out and "single_user_wechat" in out
    assert env.labels.read_bytes() == before
    assert not env.log.exists()
    assert sorted(p.name for p in env.tmp.iterdir()) == listing

    # Explicit --dry-run is accepted and equally side-effect free.
    code, out, err = run(args_for(env, raw) + ["--dry-run"], capsys)
    assert code == 0 and "dry-run" in out and "更新 #16" in out
    assert env.labels.read_bytes() == before
    assert not env.log.exists()


# ---------------------------------------------------------------------------
# 2. Apply: full structured format, other lines ignored, log appended
# ---------------------------------------------------------------------------


def test_apply_full_format_updates_only_rows_and_appends_raw_log(env, capsys):
    raw = (
        "以下是我对 #16-#19 的标注\n"
        "\n"
        "#16 12 0 否 部分可見\n"
        "#18 3 0 是 all\n"
        "#19 2 0 否 none\n"
        "备注：这是最后一行，没有编号\n"
    )
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""

    fieldnames, rows = read_rows(env.labels)
    assert fieldnames == COLUMNS
    assert len(rows) == 45
    got = by_index(rows)

    row16 = got["#16"]
    assert row16["container_count_gt"] == "12"
    assert row16["heat_source_count_gt"] == "0"
    assert row16["active_heat_visible"] == "false"
    assert row16["label_region_visible_for_containers"] == "some"
    assert row16["notes"] == "用户原话：#16 12 0 否 部分可見"
    assert row16["annotator"] == "user_wechat"
    assert row16["annotated_at"] == NOW
    assert row16["annotation_status"] == "single_user_wechat"
    assert row16["risk_types_gt"] == ""

    assert got["#18"]["active_heat_visible"] == "true"
    assert got["#18"]["label_region_visible_for_containers"] == "all"
    assert got["#18"]["annotation_status"] == "single_user_wechat"
    assert got["#19"]["active_heat_visible"] == "false"
    assert got["#19"]["label_region_visible_for_containers"] == "none"
    assert got["#19"]["annotation_status"] == "single_user_wechat"
    assert got["#18"]["notes"] == "用户原话：#18 3 0 是 all"
    assert got["#19"]["notes"] == "用户原话：#19 2 0 否 none"

    for number in range(1, 46):
        ci = f"#{number:02d}"
        if ci in {"#16", "#18", "#19"}:
            continue
        assert got[ci] == base_row(number), ci

    # BOM + CRLF style of the existing filled CSV is preserved.
    label_bytes = env.labels.read_bytes()
    assert label_bytes.startswith(BOM)
    assert label_bytes.count(b"\r\n") == 46
    assert label_bytes.count(b"\n") == 46

    log_bytes = env.log.read_bytes()
    assert log_bytes.startswith(BOM)
    log_text = read_log(env.log)
    assert log_text.count("## ") == 1
    assert NOW in log_text and raw in log_text
    assert "更新 3 行" in log_text
    assert "输入来源：--text" in log_text
    assert "越过" not in log_text and "越界 0 行" in log_text

    assert out.count("更新 #") == 3
    assert "[apply] CSV 已写入" in out and "日志已追加原始输入块" in out


# ---------------------------------------------------------------------------
# 3. Approximate containers: integer string, suffix, approx status
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("idx", "token", "expected"),
    [(17, "≈10", "10"), (23, "~37", "37"), (24, "约12", "12"), (25, "≈5", "5"), (26, "≈05", "5")],
)
def test_approx_container_forms(env, capsys, idx, token, expected):
    raw = f"#{idx:02d} {token} 0 否 部分可見\n"
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    _, rows = read_rows(env.labels)
    row = by_index(rows)[f"#{idx:02d}"]
    assert row["container_count_gt"] == expected
    assert row["heat_source_count_gt"] == "0"
    assert row["active_heat_visible"] == "false"
    assert row["label_region_visible_for_containers"] == "some"
    assert row["notes"] == f"用户原话：{raw.strip()}{APPROX_SUFFIX}"
    assert row["annotation_status"] == "approx_user_wechat"
    assert row["annotator"] == "user_wechat" and row["annotated_at"] == NOW
    assert row["risk_types_gt"] == ""
    assert "approx_user_wechat" in out


# ---------------------------------------------------------------------------
# 4. Comma separators (ASCII + full-width) and mixed whitespace
# ---------------------------------------------------------------------------


def test_comma_and_mixed_separators_accepted(env, capsys):
    lines = [
        "#20,0,0,否,全不可見",
        "#21，0，0，否，none",
        "#22, 9, 0, 否, some",
        "#23\t2\t0\t否\tall",
        "#24,≈15,1,是,部分可见",
    ]
    raw = "\n".join(lines) + "\n"
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    _, rows = read_rows(env.labels)
    got = by_index(rows)

    expected = {
        "#20": ("0", "0", "false", "none", "single_user_wechat"),
        "#21": ("0", "0", "false", "none", "single_user_wechat"),
        "#22": ("9", "0", "false", "some", "single_user_wechat"),
        "#23": ("2", "0", "false", "all", "single_user_wechat"),
        "#24": ("15", "1", "true", "some", "approx_user_wechat"),
    }
    for line, (ci) in zip(lines, expected):
        row = got[ci]
        container, heat, active, visibility, status = expected[ci]
        assert row["container_count_gt"] == container, ci
        assert row["heat_source_count_gt"] == heat, ci
        assert row["active_heat_visible"] == active, ci
        assert row["label_region_visible_for_containers"] == visibility, ci
        assert row["annotation_status"] == status, ci
        if status == "approx_user_wechat":
            assert row["notes"] == f"用户原话：{line}{APPROX_SUFFIX}"
        else:
            assert row["notes"] == f"用户原话：{line}"
            assert row["annotated_at"] == NOW and row["annotator"] == "user_wechat"
    # Unmentioned rows unchanged.
    for number in range(1, 46):
        ci = f"#{number:02d}"
        if ci not in expected:
            assert got[ci] == base_row(number)


def test_single_digit_index_is_zero_padded_to_contact_index(env, capsys):
    raw = "#1 2 0 否 some\n#2 ≈3 0 是 all\n"
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    got = by_index(read_rows(env.labels)[1])
    assert got["#01"]["container_count_gt"] == "2"
    assert got["#01"]["notes"] == "用户原话：#1 2 0 否 some"
    assert got["#01"]["annotation_status"] == "single_user_wechat"
    assert got["#02"]["container_count_gt"] == "3"
    assert got["#02"]["active_heat_visible"] == "true"
    assert got["#02"]["label_region_visible_for_containers"] == "all"
    assert got["#02"]["notes"] == "用户原话：#2 ≈3 0 是 all" + APPROX_SUFFIX
    assert got["#02"]["annotation_status"] == "approx_user_wechat"
    assert got["#10"] == base_row(10)


# ---------------------------------------------------------------------------
# 5. Chinese visibility and active mappings (plus English / unknown / ?)
# ---------------------------------------------------------------------------


def test_chinese_visibility_active_and_unknown_mappings(env, capsys):
    cases = [
        ("#19", "2 0 是 全部可見", ("2", "0", "true", "all")),
        ("#20", "0 0 否 全不可見", ("0", "0", "false", "none")),
        ("#22", "9 0 否 部分可見", ("9", "0", "false", "some")),
        ("#24", "12 0 否 全部可见", ("12", "0", "false", "all")),
        ("#25", "2 0 否 全不可见", ("2", "0", "false", "none")),
        ("#26", "5 0 否 部分可见", ("5", "0", "false", "some")),
        ("#27", "3 0 true all", ("3", "0", "true", "all")),
        ("#28", "4 0 yes some", ("4", "0", "true", "some")),
        ("#29", "5 0 unknown unknown", ("5", "0", "unknown", "unknown")),
        ("#30", "6 0 ? ?", ("6", "0", "unknown", "unknown")),
        ("#31", "7 0 TRUE ALL", ("7", "0", "true", "all")),
        ("#32", "8 0 false none", ("8", "0", "false", "none")),
    ]
    lines = [f"{ci} {fields}" for ci, fields, _ in cases]
    raw = "\n".join(lines) + "\n"
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    _, rows = read_rows(env.labels)
    got = by_index(rows)
    for (ci, fields, expected), line in zip(cases, lines):
        row = got[ci]
        assert row["container_count_gt"] == expected[0], ci
        assert row["heat_source_count_gt"] == expected[1], ci
        assert row["active_heat_visible"] == expected[2], ci
        assert row["label_region_visible_for_containers"] == expected[3], ci
        assert row["annotation_status"] == "single_user_wechat", ci
        assert row["notes"] == f"用户原话：{line}", ci
        assert row["annotator"] == "user_wechat" and row["annotated_at"] == NOW
        assert row["risk_types_gt"] == ""
    assert out.count("更新 #") == len(cases)


# ---------------------------------------------------------------------------
# 6. Non-numeric container words: unknown + raw notes + partial
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("idx", "token"),
    [(2, "非常多"), (5, "很多"), (7, "未知"), (8, "unknown"), (9, "?"), (10, "UNKNOWN")],
)
def test_nonnumeric_container_maps_to_unknown_and_partial(env, capsys, idx, token):
    raw = f"#{idx:02d} {token} 0 否 some\n"
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    _, rows = read_rows(env.labels)
    row = by_index(rows)[f"#{idx:02d}"]
    assert row["container_count_gt"] == "unknown"
    assert row["heat_source_count_gt"] == "0"
    assert row["active_heat_visible"] == "false"
    assert row["label_region_visible_for_containers"] == "some"
    assert row["notes"] == f"用户原话：{raw.strip()}"
    assert "近似" not in row["notes"] and "按用户≈估计值录入" not in row["notes"]
    assert row["annotator"] == "user_wechat" and row["annotated_at"] == NOW
    assert row["annotation_status"] == "partial_user_wechat"
    assert row["risk_types_gt"] == ""


# ---------------------------------------------------------------------------
# 7. Free-text #04 / #06 / #15 (and ambiguous numeric free text)
# ---------------------------------------------------------------------------


def test_free_text_rows_only_notes_and_partial_no_structured_fields(env, capsys):
    lines = {
        "#04": "#04 僅僅只有一個器材，我不知道能不能算容器",
        "#06": "#06 4（？） 1 否 some",
        "#15": "#15 人無遮擋",
        "#07": "#07 4 個器材 1 否 some",
    }
    raw = "\n".join(lines.values()) + "\n"
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    _, rows = read_rows(env.labels)
    got = by_index(rows)
    for ci, line in lines.items():
        row = got[ci]
        assert row["notes"] == f"用户原话：{line}", ci
        # #06 has valid-looking trailing tokens but an invalid container token;
        # #07 starts with a valid number but has a non-numeric leftover token.
        # Both are ambiguous -> free text, so NO structured field is touched.
        for field in (
            "container_count_gt",
            "heat_source_count_gt",
            "active_heat_visible",
            "label_region_visible_for_containers",
        ):
            assert row[field] == "", f"{ci} {field}"
        assert row["annotator"] == "user_wechat", ci
        assert row["annotated_at"] == NOW, ci
        assert row["annotation_status"] == "partial_user_wechat", ci
        assert row["risk_types_gt"] == "", ci
    assert out.count("自由文本") == len(lines)
    assert out.count("更新 #") == len(lines)
    # Unmentioned rows remain blank templates.
    for number in range(1, 46):
        ci = f"#{number:02d}"
        if ci not in lines:
            assert got[ci] == base_row(number), ci


def test_free_text_with_overwrite_keeps_existing_structured_values(env, capsys):
    write_labels(env.labels, {1: dict(PREFILLED_OVERRIDE)})
    baseline = by_index(read_rows(env.labels)[1])
    raw = "#01 人無遮擋\n"

    code, out, err = run(args_for(env, raw, apply=True, overwrite=True), capsys)
    assert code == 0 and err == ""
    row = by_index(read_rows(env.labels)[1])["#01"]
    # Free text must not clear or alter the four structured fields, even with
    # --overwrite; only notes/status/annotator/time change.
    for field in (
        "container_count_gt",
        "heat_source_count_gt",
        "active_heat_visible",
        "label_region_visible_for_containers",
    ):
        assert row[field] == baseline["#01"][field], field
    assert row["notes"] == "旧备注；用户原话：#01 人無遮擋"
    assert row["annotation_status"] == "partial_user_wechat"
    assert row["annotator"] == "user_wechat" and row["annotated_at"] == NOW
    assert row["risk_types_gt"] == "flammable_near_heat"
    for field in IDENTITY_FIELDS:
        assert row[field] == baseline["#01"][field]
    assert "自由文本" in out


# ---------------------------------------------------------------------------
# 8. Existing human values are never overwritten without --overwrite
# ---------------------------------------------------------------------------


def test_already_filled_row_is_skipped_without_overwrite(env, capsys):
    write_labels(env.labels, {1: dict(PREFILLED_OVERRIDE)})
    before = env.labels.read_bytes()
    baseline = by_index(read_rows(env.labels)[1])["#01"]
    raw = "#01 99 9 是 all\n"

    # Dry-run previews the skip and writes nothing.
    code, out, err = run(args_for(env, raw), capsys)
    assert code == 0 and err == ""
    assert "跳过 #01" in out and "--overwrite" in out
    assert env.labels.read_bytes() == before
    assert not env.log.exists()

    # Apply without --overwrite still leaves the CSV byte-identical, but does
    # append the raw input block to the log (whole raw block audit rule).
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    assert "跳过 #01" in out
    assert "[apply] CSV 未改动（更新 0 行）" in out
    assert env.labels.read_bytes() == before
    row = by_index(read_rows(env.labels)[1])["#01"]
    assert row == baseline
    assert row["notes"] == "旧备注"
    log_text = read_log(env.log)
    assert raw in log_text and NOW in log_text
    assert "跳过 1 行" in log_text


@pytest.mark.parametrize(
    "existing",
    [
        {"container_count_gt": "7"},
        {"notes": "旧备注"},
        {"annotator": "someone_else"},
        {"annotated_at": "2026-12-18T09:00:00+08:00"},
        {"annotation_status": "partial_user_wechat"},
        {"risk_types_gt": "flammable_near_heat"},
    ],
)
def test_any_existing_nonblank_human_field_blocks_default_overwrite(env, capsys, existing):
    write_labels(env.labels, {1: existing})
    before = env.labels.read_bytes()
    raw = "#01 99 9 是 all\n"
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    assert "跳过 #01" in out
    assert env.labels.read_bytes() == before


# ---------------------------------------------------------------------------
# 9. --overwrite replaces structured fields; notes keep history
# ---------------------------------------------------------------------------


def test_overwrite_replaces_structured_fields_and_appends_notes(env, capsys):
    write_labels(env.labels, {1: dict(PREFILLED_OVERRIDE)})
    baseline_rows = read_rows(env.labels)[1]
    baseline = by_index(baseline_rows)["#01"]
    raw = "#01 99 9 是 all\n"

    code, out, err = run(args_for(env, raw, apply=True, overwrite=True), capsys)
    assert code == 0 and err == ""
    _, rows = read_rows(env.labels)
    got = by_index(rows)
    row = got["#01"]
    assert row["container_count_gt"] == "99"
    assert row["heat_source_count_gt"] == "9"
    assert row["active_heat_visible"] == "true"
    assert row["label_region_visible_for_containers"] == "all"
    # Old notes are history and are kept; the raw new line is appended.
    assert row["notes"] == "旧备注；用户原话：#01 99 9 是 all"
    assert row["annotator"] == "user_wechat"
    assert row["annotated_at"] == NOW
    assert row["annotation_status"] == "single_user_wechat"
    # risk_types_gt and identity/template columns are never modified.
    assert row["risk_types_gt"] == "flammable_near_heat"
    for field in IDENTITY_FIELDS:
        assert row[field] == baseline[field], field
    for number in range(2, 46):
        assert got[f"#{number:02d}"] == base_row(number)
    assert out.count("更新 #") == 1
    assert "CSV 已写入" in out


def test_overwrite_with_missing_trailing_fields_blanks_them(env, capsys):
    write_labels(env.labels, {5: dict(PREFILLED_OVERRIDE)})
    baseline = by_index(read_rows(env.labels)[1])["#05"]
    raw = "#05 4\n"

    code, out, err = run(args_for(env, raw, apply=True, overwrite=True), capsys)
    assert code == 0 and err == ""
    row = by_index(read_rows(env.labels)[1])["#05"]
    assert row["container_count_gt"] == "4"
    assert row["heat_source_count_gt"] == ""
    assert row["active_heat_visible"] == ""
    assert row["label_region_visible_for_containers"] == ""
    assert row["notes"] == "旧备注；用户原话：#05 4"
    assert row["annotation_status"] == "partial_user_wechat"
    assert row["annotator"] == "user_wechat" and row["annotated_at"] == NOW
    assert row["risk_types_gt"] == "flammable_near_heat"
    for field in IDENTITY_FIELDS:
        assert row[field] == baseline[field]


# ---------------------------------------------------------------------------
# 10. Missing fields stay blank; ambiguous tails are free text
# ---------------------------------------------------------------------------


def test_missing_fields_left_blank_and_status_partial(env, capsys):
    raw = "#10 5 0 否\n#11 3\n#12 7 1 是\n#13 8 0 否 some 多余尾巴\n"
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    got = by_index(read_rows(env.labels)[1])

    row10 = got["#10"]
    assert (
        row10["container_count_gt"],
        row10["heat_source_count_gt"],
        row10["active_heat_visible"],
        row10["label_region_visible_for_containers"],
    ) == ("5", "0", "false", "")
    assert row10["annotation_status"] == "partial_user_wechat"
    assert row10["notes"] == "用户原话：#10 5 0 否"

    row11 = got["#11"]
    assert (
        row11["container_count_gt"],
        row11["heat_source_count_gt"],
        row11["active_heat_visible"],
        row11["label_region_visible_for_containers"],
    ) == ("3", "", "", "")
    assert row11["annotation_status"] == "partial_user_wechat"
    assert row11["notes"] == "用户原话：#11 3"

    row12 = got["#12"]
    assert (
        row12["container_count_gt"],
        row12["heat_source_count_gt"],
        row12["active_heat_visible"],
        row12["label_region_visible_for_containers"],
    ) == ("7", "1", "true", "")
    assert row12["annotation_status"] == "partial_user_wechat"
    assert row12["notes"] == "用户原话：#12 7 1 是"

    # Strict positional parse: a valid prefix followed by an unrecognised tail
    # is ambiguous -> free text, not a partial structured record.
    row13 = got["#13"]
    assert (
        row13["container_count_gt"],
        row13["heat_source_count_gt"],
        row13["active_heat_visible"],
        row13["label_region_visible_for_containers"],
    ) == ("", "", "", "")
    assert row13["annotation_status"] == "partial_user_wechat"
    assert row13["notes"] == "用户原话：#13 8 0 否 some 多余尾巴"
    assert out.count("更新 #") == 4
    assert out.count("自由文本") == 1
    assert "partial_user_wechat" in out


# ---------------------------------------------------------------------------
# 11. Unmentioned rows, raw lines and protected columns untouched
# ---------------------------------------------------------------------------


def test_unmentioned_rows_protected_columns_and_raw_lines_untouched(env, capsys):
    overrides = {
        2: dict(PREFILLED_OVERRIDE),
        10: {"notes": "人工备注", "annotation_status": "partial_user_wechat"},
    }
    baseline_rows = write_labels(env.labels, overrides)
    baseline_lines = env.labels.read_text(encoding="utf-8-sig").splitlines()
    baseline_raw_lines = env.labels.read_bytes().split(b"\r\n")
    baseline_by = by_index(baseline_rows)
    raw = "#16 12 0 否 some\n#17 ≈10 0 否 some\n"

    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    fieldnames, rows = read_rows(env.labels)
    assert fieldnames == COLUMNS
    after_lines = env.labels.read_text(encoding="utf-8-sig").splitlines()
    after_raw_lines = env.labels.read_bytes().split(b"\r\n")
    assert len(after_lines) == 46
    assert len(after_raw_lines) == 47  # 46 CRLF + trailing empty piece

    got = by_index(rows)
    for number in range(1, 46):
        ci = f"#{number:02d}"
        if ci in {"#16", "#17"}:
            continue
        assert got[ci] == baseline_by[ci], ci
        # csv rewrite reproduces untouched rows byte-for-byte (BOM/CRLF kept).
        assert after_lines[number] == baseline_lines[number], ci
        assert after_raw_lines[number] == baseline_raw_lines[number], ci

    for ci in ("#16", "#17"):
        assert got[ci]["risk_types_gt"] == baseline_by[ci]["risk_types_gt"]
        for field in IDENTITY_FIELDS:
            assert got[ci][field] == baseline_by[ci][field], f"{ci} {field}"

    # risk_types_gt is never inferred anywhere (blank stays blank, sentinel kept).
    assert [r["risk_types_gt"] for r in rows] == [r["risk_types_gt"] for r in baseline_rows]
    assert got["#16"]["risk_types_gt"] == ""
    assert got["#02"]["risk_types_gt"] == "flammable_near_heat"
    assert got["#17"]["container_count_gt"] == "10"


# ---------------------------------------------------------------------------
# 12. Empty / whitespace-only input is a true no-op even with --apply
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["text-empty", "text-whitespace", "file-empty", "file-whitespace"])
def test_empty_input_is_noop_even_with_apply(env, capsys, kind):
    before = env.labels.read_bytes()
    listing = sorted(p.name for p in env.tmp.iterdir())
    if kind == "text-empty":
        argv = args_for(env, "", apply=True)
    elif kind == "text-whitespace":
        argv = args_for(env, "   \n\n\t  \n", apply=True)
    else:
        text_file = env.tmp / f"{kind}.txt"
        payload = "" if kind == "file-empty" else "  \n\n\t \n"
        text_file.write_bytes(BOM + payload.encode("utf-8"))
        argv = args_for(env, text_file, apply=True)

    code, out, err = run(argv, capsys)
    assert code == 0 and err == ""
    assert "输入为空" in out and "未写 CSV/日志" in out
    assert "更新 #" not in out and "CSV 已写入" not in out
    assert env.labels.read_bytes() == before
    assert not env.log.exists()
    assert env.labels.name in listing and env.log.name not in sorted(p.name for p in env.tmp.iterdir())


# ---------------------------------------------------------------------------
# 13. Out-of-range #NN, other lines, missing CSV target
# ---------------------------------------------------------------------------


def test_out_of_range_and_other_lines_ignored_with_warnings(env, capsys):
    baseline_rows = read_rows(env.labels)[1]
    baseline_by = by_index(baseline_rows)
    raw = (
        "说明文字\n"
        "\n"
        "#46 1 0 否 some\n"
        "#00 1 0 否 some\n"
        "#99 2 0 否 all\n"
        "#16 8 0 否 some\n"
        "#abc 1 0 否 some\n"
        "#100 3 0 否 some\n"
        "## 标题\n"
    )
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    got = by_index(read_rows(env.labels)[1])
    # Only the valid in-range line is applied.
    assert got["#16"]["container_count_gt"] == "8"
    assert got["#16"]["active_heat_visible"] == "false"
    assert got["#16"]["label_region_visible_for_containers"] == "some"
    assert got["#16"]["notes"] == "用户原话：#16 8 0 否 some"
    for number in range(1, 46):
        ci = f"#{number:02d}"
        if ci != "#16":
            assert got[ci] == baseline_by[ci], ci
    # Warnings are printed on stdout so they are visible alongside the summary.
    for tag in ("#46", "#00", "#99", "#100"):
        assert tag in out and f"{tag} 超出 #01–#45 范围" in out, tag
    assert "警告（4 条）" in out
    assert "忽略非 #NN 行：3 行" in out
    assert "越界 #NN：4 行" in out
    assert "更新 #" in out and "更新 #16" in out
    # #100 must not be mistaken for #10; #46/#00/#99/#100 do not exist as rows.
    assert got["#10"] == base_row(10)
    log_text = read_log(env.log)
    assert raw in log_text and "越界 4 行" in log_text
    assert "警告" in log_text


def test_target_missing_from_csv_warns_and_other_rows_still_apply(env, capsys):
    rows = read_rows(env.labels)[1]
    kept = [row for row in rows if row["contact_index"] != "#45"]
    missing_csv = env.tmp / "missing45.csv"
    write_rows(missing_csv, kept)
    raw = "#45 2 0 否 some\n#44 3 0 否 some\n"
    argv = [
        "--text", raw,
        "--labels", str(missing_csv),
        "--log", str(env.log),
        "--now", NOW,
        "--apply",
    ]
    code, out, err = run(argv, capsys)
    assert code == 0 and err == ""
    _, after = read_rows(missing_csv)
    got = by_index(after)
    assert len(after) == 44
    assert "#45" not in got
    assert got["#44"]["container_count_gt"] == "3"
    assert got["#44"]["label_region_visible_for_containers"] == "some"
    assert "#45 在 labels CSV 中不存在" in out
    assert "跳过" not in out
    log_text = read_log(env.log)
    assert raw in log_text and "更新 1 行" in log_text
    assert "不存在" in log_text


def test_apply_with_no_applicable_row_still_logs_whole_raw_block(env, capsys):
    before = env.labels.read_bytes()
    raw = "这是一条没有编号的口头说明\n也没有可应用的 #NN 行\n"
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    assert env.labels.read_bytes() == before
    assert "[apply] CSV 未改动（更新 0 行）" in out
    log_text = read_log(env.log)
    assert raw in log_text and NOW in log_text
    assert "更新 0 行" in log_text
    assert "忽略非 #NN 行 2 行" in log_text


# ---------------------------------------------------------------------------
# 14. Duplicate #NN lines in one input
# ---------------------------------------------------------------------------


def test_duplicate_lines_without_overwrite_first_wins_second_skipped(env, capsys):
    raw = "#16 4 0 否 some\n#16 9 1 是 all\n"
    code, out, err = run(args_for(env, raw, apply=True), capsys)
    assert code == 0 and err == ""
    row = by_index(read_rows(env.labels)[1])["#16"]
    assert (
        row["container_count_gt"],
        row["heat_source_count_gt"],
        row["active_heat_visible"],
        row["label_region_visible_for_containers"],
    ) == ("4", "0", "false", "some")
    assert row["annotation_status"] == "single_user_wechat"
    assert row["notes"] == "用户原话：#16 4 0 否 some"
    assert "重复出现" in out and "#16 在本次输入中重复出现" in out
    assert "跳过 #16" in out
    assert out.count("更新 #") == 1
    log_text = read_log(env.log)
    assert raw in log_text
    assert "跳过 1 行" in log_text


def test_duplicate_lines_with_overwrite_last_wins_and_notes_keep_history(env, capsys):
    raw = "#16 4 0 否 some\n#16 9 1 是 all\n"
    code, out, err = run(args_for(env, raw, apply=True, overwrite=True), capsys)
    assert code == 0 and err == ""
    row = by_index(read_rows(env.labels)[1])["#16"]
    assert (
        row["container_count_gt"],
        row["heat_source_count_gt"],
        row["active_heat_visible"],
        row["label_region_visible_for_containers"],
    ) == ("9", "1", "true", "all")
    assert row["annotation_status"] == "single_user_wechat"
    assert (
        row["notes"]
        == "用户原话：#16 4 0 否 some；用户原话：#16 9 1 是 all"
    )
    assert "重复出现" in out
    assert out.count("更新 #16") == 2
    log_text = read_log(env.log)
    assert raw in log_text and "更新 2 行" in log_text


# ---------------------------------------------------------------------------
# 15. Log append-only, BOM, timestamps
# ---------------------------------------------------------------------------


def test_log_appends_and_preserves_existing_content(env, capsys):
    old_text = "# 旧日志\r\n\r\n- 旧内容，不可改\r\n"
    env.log.write_bytes(BOM + old_text.encode("utf-8"))

    raw1 = "#16 12 0 否 some\n"
    code, out, err = run(args_for(env, raw1, apply=True), capsys)
    assert code == 0 and err == ""
    first_bytes = env.log.read_bytes()
    assert first_bytes.startswith(BOM + old_text.encode("utf-8"))
    first_raw = first_bytes.decode("utf-8-sig")
    # A blank line separates the preserved history from the new section.
    assert first_raw.startswith(old_text + "\r\n## " + NOW)
    first_text = read_log(env.log)
    assert raw1 in first_text and NOW in first_text
    assert first_text.count("## ") == 1

    second_now = "2026-12-19T14:00:00+08:00"
    raw2 = "#18 3 0 否 none\n"
    code, out, err = run(args_for(env, raw2, apply=True, now=second_now), capsys)
    assert code == 0 and err == ""
    second_bytes = env.log.read_bytes()
    assert second_bytes.startswith(first_bytes)
    second_raw = second_bytes.decode("utf-8-sig")
    assert "\r\n\r\n## " + second_now in second_raw
    second_text = read_log(env.log)
    assert second_text.count("## ") == 2
    assert second_now in second_text and raw2 in second_text
    assert second_text.index(raw1) < second_text.index(raw2)
    assert "旧内容，不可改" in second_text
    # CSV has both updates and untouched rows remain blank.
    got = by_index(read_rows(env.labels)[1])
    assert got["#16"]["container_count_gt"] == "12"
    assert got["#18"]["label_region_visible_for_containers"] == "none"
    assert got["#18"]["annotated_at"] == second_now


def test_default_timestamp_is_shanghai_offset_used_in_csv_and_log(env, capsys):
    before = datetime.now(timezone(timedelta(hours=8)))
    code, out, err = run(args_for(env, "#16 12 0 否 some\n", apply=True, now=None), capsys)
    after = datetime.now(timezone(timedelta(hours=8)))
    assert code == 0 and err == ""
    row = by_index(read_rows(env.labels)[1])["#16"]
    stamp = row["annotated_at"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00", stamp), stamp
    parsed = datetime.fromisoformat(stamp)
    assert parsed.utcoffset() == timedelta(hours=8)
    assert before - timedelta(seconds=5) <= parsed <= after + timedelta(seconds=5)
    log_text = read_log(env.log)
    assert stamp in log_text
    assert f"## {stamp} " in log_text


def test_explicit_now_is_used_verbatim_and_naive_now_gets_shanghai_offset(env, capsys):
    code, out, err = run(args_for(env, "#16 12 0 否 some\n", apply=True), capsys)
    assert code == 0
    assert by_index(read_rows(env.labels)[1])["#16"]["annotated_at"] == NOW

    naive = "2026-12-19T13:30:00"
    code, out, err = run(args_for(env, "#18 3 0 否 some\n", apply=True, now=naive), capsys)
    assert code == 0 and err == ""
    assert by_index(read_rows(env.labels)[1])["#18"]["annotated_at"] == naive + "+08:00"
    assert naive + "+08:00" in read_log(env.log)


def test_invalid_now_returns_2_and_writes_nothing(env, capsys):
    before = env.labels.read_bytes()
    code, out, err = run(args_for(env, "#16 12 0 否 some\n", apply=True, now="not-a-timestamp"), capsys)
    assert code == 2
    assert out == ""
    assert "错误：" in err and "--now" in err
    assert env.labels.read_bytes() == before
    assert not env.log.exists()


# ---------------------------------------------------------------------------
# 16. --text-file input (UTF-8 BOM) and CLI argument validation
# ---------------------------------------------------------------------------


def test_text_file_utf8_bom_input_updates_and_logs_raw_block(env, capsys):
    raw = "#16 12 0 否 some\n#04 僅僅只有一個器材\n"
    reply = env.tmp / "wechat_reply.txt"
    reply.write_bytes(BOM + raw.encode("utf-8"))
    code, out, err = run(args_for(env, reply, apply=True), capsys)
    assert code == 0 and err == ""
    got = by_index(read_rows(env.labels)[1])
    assert got["#16"]["container_count_gt"] == "12"
    assert got["#16"]["annotation_status"] == "single_user_wechat"
    assert got["#04"]["notes"] == "用户原话：#04 僅僅只有一個器材"
    assert got["#04"]["annotation_status"] == "partial_user_wechat"
    assert got["#04"]["container_count_gt"] == ""
    log_text = read_log(env.log)
    assert raw in log_text  # BOM stripped, raw block intact
    assert f"输入来源：--text-file {reply}" in log_text
    assert "annotated_at" not in log_text  # log holds raw text + metadata, not generated CSV rows


def test_cli_requires_exactly_one_source_and_rejects_apply_with_dry_run(env, capsys):
    before = env.labels.read_bytes()
    base = ["--labels", str(env.labels), "--log", str(env.log)]
    reply = env.tmp / "r.txt"
    reply.write_text("#16 12 0 否 some\n", encoding="utf-8")

    with pytest.raises(SystemExit) as excinfo:
        cli.main(base)
    assert excinfo.value.code == 2
    capsys.readouterr()

    with pytest.raises(SystemExit) as excinfo:
        cli.main(base + ["--text", "#16 12 0 否 some", "--text-file", str(reply)])
    assert excinfo.value.code == 2
    capsys.readouterr()

    with pytest.raises(SystemExit) as excinfo:
        cli.main(base + ["--text", "#16 12 0 否 some", "--apply", "--dry-run"])
    assert excinfo.value.code == 2
    capsys.readouterr()

    assert env.labels.read_bytes() == before
    assert not env.log.exists()


def test_missing_required_columns_rejected_without_writing(env, capsys):
    bad = env.tmp / "bad_schema.csv"
    bad.write_bytes(BOM + b"contact_index,notes\r\n#16,\r\n")
    before = bad.read_bytes()
    argv = ["--text", "#16 12 0 否 some", "--labels", str(bad), "--log", str(env.log), "--apply"]
    code, out, err = run(argv, capsys)
    assert code == 2
    assert out == ""
    assert "错误：" in err and "缺少必需列" in err
    assert bad.read_bytes() == before
    assert not env.log.exists()


def test_labels_and_log_must_not_be_the_same_file(env, capsys):
    before = env.labels.read_bytes()
    argv = ["--text", "#16 12 0 否 some", "--labels", str(env.labels), "--log", str(env.labels), "--apply"]
    code, out, err = run(argv, capsys)
    assert code == 2 and out == ""
    assert "不能指向同一个文件" in err
    assert env.labels.read_bytes() == before


def test_nonexistent_text_file_or_labels_reports_error_without_writing(env, capsys):
    before = env.labels.read_bytes()
    missing_text = env.tmp / "does_not_exist.txt"
    code, out, err = run(args_for(env, missing_text, apply=True), capsys)
    assert code == 2 and "无法读取 --text-file" in err
    assert env.labels.read_bytes() == before and not env.log.exists()

    missing_labels = env.tmp / "no_such_labels.csv"
    argv = [
        "--text", "#16 12 0 否 some",
        "--labels", str(missing_labels),
        "--log", str(env.log),
        "--apply",
    ]
    code, out, err = run(argv, capsys)
    assert code == 2 and "无法读取 labels CSV" in err
    assert not missing_labels.exists() and not env.log.exists()


def test_schema_constant_matches_real_filled_csv_header():
    real = ROOT / "reports" / "fusion" / "a3_labeling_filled.csv"
    if not real.exists():
        pytest.skip("real filled CSV not available in this checkout")
    fieldnames, _rows = read_rows(real)
    assert fieldnames == COLUMNS
