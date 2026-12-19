#!/usr/bin/env python3
"""Record future WeChat A3 human label lines into the filled CSV and reply log.

Zero-API, offline, conservative parser for messages such as::

    #16 12 0 否 部分可見
    #17 ≈10 0 否 some
    #04 僅僅只有一個器材，我不知道能不能算容器

Only top-level ``#NN`` lines (01..45) are considered.  A recognised structured
prefix fills only the fields the user actually supplied; free-text / uncertain
lines only append the raw words to ``notes`` and mark the row partial.  The
tool never guesses ``risk_types_gt`` or coordinates and never writes a single
byte unless ``--apply`` is given (dry-run is the default).

See ``reports/fusion/a3_label_ingest_tool.md`` for usage and boundaries.
"""
from __future__ import annotations

import argparse
import codecs
import csv
import io
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LABELS = ROOT / "reports" / "fusion" / "a3_labeling_filled.csv"
DEFAULT_LOG = ROOT / "reports" / "fusion" / "a3_labeling_user_replies.md"

TZ_SHANGHAI = timezone(timedelta(hours=8))
MIN_INDEX, MAX_INDEX = 1, 45
ANNOTATOR = "user_wechat"
BLANK_TEMPLATE_STATUS = "blank_template_not_labeled"

STRUCTURED_FIELDS: tuple[str, ...] = (
    "container_count_gt",
    "heat_source_count_gt",
    "active_heat_visible",
    "label_region_visible_for_containers",
)
HUMAN_FIELDS: tuple[str, ...] = (
    *STRUCTURED_FIELDS,
    "notes",
    "annotator",
    "annotated_at",
    "annotation_status",
)
# Columns this tool must never modify (contact_index is only the matching key).
PROTECTED_FIELDS: tuple[str, ...] = (
    "contact_index",
    "image_id",
    "image_path",
    "width",
    "height",
    "risk_types_gt",
)
REQUIRED_COLUMNS: tuple[str, ...] = (*PROTECTED_FIELDS, *HUMAN_FIELDS)

# A parsed line must start with #NN (any run of digits is matched so that
# #00/#46/#100 can be reported as out-of-range instead of silently ignored).
LINE_RE = re.compile(r"^\s*#(\d+)(?=$|[\s,，])(.*)$")
DIGITS_RE = re.compile(r"^[0-9]+$")
APPROX_RE = re.compile(r"^(?:≈|~|约)([0-9]+)$")
TOKEN_SPLIT_RE = re.compile(r"[\s,，]+")

CONTAINER_UNKNOWN_WORDS = {"非常多", "很多", "未知", "unknown", "?"}
ACTIVE_MAP = {
    "是": "true",
    "yes": "true",
    "true": "true",
    "否": "false",
    "false": "false",
    "unknown": "unknown",
    "?": "unknown",
}
VISIBILITY_MAP = {
    "all": "all",
    "some": "some",
    "none": "none",
    "unknown": "unknown",
    "?": "unknown",
    "全部可見": "all",
    "部分可見": "some",
    "全不可見": "none",
    "全部可见": "all",
    "部分可见": "some",
    "全不可见": "none",
}
APPROX_NOTE_SUFFIX = "；container_count_gt 按用户≈估计值录入（近似、非精确）"

NEW_LOG_HEADER_LINES = [
    "# A3 人工标注原始回复日志（用户微信）",
    "",
    "- 说明：本文件由 `record_a3_user_labels.py` 追加记录；每次 `--apply` 追加时间与原始输入块。",
    "- 性质：用户微信人工标注原话（user_wechat）；非盲dev人工标注，尚未双标/仲裁；不是独立盲测金标。",
]


class IngestError(ValueError):
    """Fatal, user-facing input problem (reported without a traceback)."""


@dataclass(frozen=True)
class ParsedLine:
    """Conservative interpretation of one ``#NN`` line."""

    contact_index: str
    raw: str
    free_text: bool
    values: dict[str, str]
    container_kind: str | None  # "exact" | "approx" | "nonnumeric" | None
    status: str
    complete: bool


# ---------------------------------------------------------------------------
# Parsing (pure functions, no I/O)
# ---------------------------------------------------------------------------


def parse_structured_tokens(
    tokens: list[str],
) -> tuple[dict[str, str], str, bool] | None:
    """Parse an optional structured prefix.

    Positional order: container, heat, active, visibility.  Trailing fields may
    be absent and are then left blank.  Any token that is out of position, not
    in the documented vocabulary, or left over after the four fields makes the
    whole line *free text* (``None``): we never salvage half of an ambiguous
    line.  A comma/space separated list such as ``4（？） 1 否 some`` is therefore
    free text, not ``container=unknown, heat=1, ...``.
    """
    if not tokens:
        return None
    values: dict[str, str] = {}
    i = 0

    token = tokens[0]
    if DIGITS_RE.fullmatch(token):
        container_kind = "exact"
        values["container_count_gt"] = str(int(token))
    else:
        approx = APPROX_RE.fullmatch(token)
        if approx:
            container_kind = "approx"
            values["container_count_gt"] = str(int(approx.group(1)))
        elif token.casefold() in CONTAINER_UNKNOWN_WORDS:
            container_kind = "nonnumeric"
            values["container_count_gt"] = "unknown"
        else:
            return None
    i = 1

    if i < len(tokens) and DIGITS_RE.fullmatch(tokens[i]):
        values["heat_source_count_gt"] = str(int(tokens[i]))
        i += 1
    if i < len(tokens):
        mapped = ACTIVE_MAP.get(tokens[i].casefold())
        if mapped is not None:
            values["active_heat_visible"] = mapped
            i += 1
    if i < len(tokens):
        mapped = VISIBILITY_MAP.get(tokens[i].casefold())
        if mapped is not None:
            values["label_region_visible_for_containers"] = mapped
            i += 1
    if i != len(tokens):
        return None
    complete = all(field in values for field in STRUCTURED_FIELDS)
    return values, container_kind, complete


def parse_label_line(stripped_line: str) -> ParsedLine | None:
    """Parse one stripped line; return ``None`` when it is not a ``#NN`` line."""
    match = LINE_RE.match(stripped_line)
    if not match:
        return None
    raw = stripped_line.strip()
    number = int(match.group(1))
    contact_index = f"#{number:02d}"
    tokens = [tok for tok in TOKEN_SPLIT_RE.split(match.group(2)) if tok]
    parsed = parse_structured_tokens(tokens)
    if parsed is None:
        return ParsedLine(
            contact_index=contact_index,
            raw=raw,
            free_text=True,
            values={},
            container_kind=None,
            status="partial_user_wechat",
            complete=False,
        )
    values, container_kind, complete = parsed
    if not complete:
        # Missing fields stay blank; an incomplete record is partial even when
        # the container value itself is exact/approximate.
        status = "partial_user_wechat"
    elif container_kind == "approx":
        status = "approx_user_wechat"
    elif container_kind == "exact":
        status = "single_user_wechat"
    else:
        # 非常多/很多/未知/unknown/? -> container_count_gt=unknown, partial.
        status = "partial_user_wechat"
    return ParsedLine(
        contact_index=contact_index,
        raw=raw,
        free_text=False,
        values=values,
        container_kind=container_kind,
        status=status,
        complete=complete,
    )


def append_user_note(old_notes: str, raw_line: str, *, approx: bool) -> str:
    """Append ``用户原话：<line>`` (and the fixed approx suffix) to notes."""
    addition = f"用户原话：{raw_line}"
    if approx:
        addition += APPROX_NOTE_SUFFIX
    old = (old_notes or "").strip()
    return f"{old}；{addition}" if old else addition


def row_has_human_data(row: dict[str, str]) -> bool:
    """Conservative "already labelled" check; any non-blank value counts."""
    status = (row.get("annotation_status") or "").strip()
    if status and status != BLANK_TEMPLATE_STATUS:
        return True
    for field in (*STRUCTURED_FIELDS, "notes", "annotator", "annotated_at", "risk_types_gt"):
        if (row.get(field) or "").strip():
            return True
    return False


def resolve_timestamp(now_arg: str | None) -> str:
    """Return ``--now`` (validated) or current time with an explicit +08:00."""
    if now_arg is None:
        return datetime.now(TZ_SHANGHAI).isoformat(timespec="seconds")
    value = now_arg.strip()
    if not value:
        raise IngestError("--now 不能为空；请传 ISO-8601 时间，如 2026-12-19T13:20:00+08:00")
    normalized = value[:-1] + "+00:00" if value.endswith(("Z", "z")) else value
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise IngestError(
            "--now 不是合法的 ISO-8601 时间（示例：2026-12-19T13:20:00+08:00）："
            f"{value!r}"
        ) from exc
    if parsed.tzinfo is None:
        # A naive timestamp is interpreted as China Standard Time.
        return value + "+08:00"
    return value


# ---------------------------------------------------------------------------
# CSV / log I/O
# ---------------------------------------------------------------------------


def _decode_utf8(data: bytes, *, what: str, path: Path) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise IngestError(f"{what} 不是合法 UTF-8（含 BOM 的 UTF-8 可接受）：{path}") from exc


def load_labels(path: Path) -> tuple[list[str], list[dict[str, str]], bool, str]:
    """Read the filled CSV, preserving column order, BOM and newline style."""
    try:
        raw_bytes = path.read_bytes()
    except OSError as exc:
        raise IngestError(f"无法读取 labels CSV：{path}（{exc}）") from exc
    text = _decode_utf8(raw_bytes, what="labels CSV", path=path)
    if not text.strip():
        raise IngestError(f"labels CSV 为空或没有表头：{path}")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    fieldnames = list(reader.fieldnames or [])
    if not fieldnames:
        raise IngestError(f"labels CSV 没有表头：{path}")
    if len(set(fieldnames)) != len(fieldnames):
        raise IngestError(f"labels CSV 表头有重复列名，拒绝写入：{path}")
    missing = [col for col in REQUIRED_COLUMNS if col not in fieldnames]
    if missing:
        raise IngestError(
            f"labels CSV 缺少必需列（{', '.join(missing)}），拒绝写入：{path}"
        )
    rows: list[dict[str, str]] = []
    for raw_row in reader:
        if None in raw_row:
            raise IngestError(
                f"labels CSV 有记录的列数多于表头（无法安全保留多出的列），拒绝写入：{path}"
            )
        rows.append(
            {col: ("" if raw_row.get(col) is None else raw_row.get(col, "")) for col in fieldnames}
        )
    newline = "\r\n" if "\r\n" in text else "\n"
    has_bom = raw_bytes.startswith(codecs.BOM_UTF8)
    return fieldnames, rows, has_bom, newline


def _index_rows(rows: list[dict[str, str]]) -> dict[str, int]:
    index: dict[str, int] = {}
    for pos, row in enumerate(rows):
        contact_index = (row.get("contact_index") or "").strip()
        if not contact_index:
            continue
        if contact_index in index:
            raise IngestError(
                f"labels CSV 中 contact_index 重复：{contact_index}；拒绝写入以免改错行"
            )
        index[contact_index] = pos
    return index


def write_labels_atomic(
    path: Path,
    fieldnames: list[str],
    rows: list[dict[str, str]],
    *,
    has_bom: bool,
    newline: str,
) -> None:
    """Atomically replace the CSV, keeping BOM, column order and line endings."""
    encoding = "utf-8-sig" if has_bom else "utf-8"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    os.close(fd)
    try:
        with open(tmp_name, "w", encoding=encoding, newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=fieldnames,
                lineterminator=newline,
                extrasaction="raise",
            )
            writer.writeheader()
            for row in rows:
                writer.writerow({col: row.get(col, "") for col in fieldnames})
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _read_log_state(path: Path) -> dict[str, Any] | None:
    """Inspect an existing log before any write; ``None`` means new/empty."""
    if not path.exists():
        return None
    if not path.is_file():
        raise IngestError(f"--log 不是普通文件：{path}")
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise IngestError(f"无法读取日志：{path}（{exc}）") from exc
    if not data:
        return None
    text = _decode_utf8(data, what="日志", path=path)
    return {
        "text": text,
        "newline": "\r\n" if "\r\n" in text else "\n",
        "has_bom": data.startswith(codecs.BOM_UTF8),
    }


def _fenced_block(raw_text: str, newline: str) -> str:
    runs = [len(m.group(0)) for m in re.finditer(r"`+", raw_text)]
    fence = "`" * max(3, (max(runs) if runs else 0) + 1)
    ends_with_newline = raw_text.endswith(("\n", "\r"))
    body = raw_text if ends_with_newline else raw_text + newline
    return f"{fence}text{newline}{body}{fence}"


def render_log_block(
    result: dict[str, Any],
    raw_text: str,
    timestamp: str,
    source_desc: str,
    newline: str,
) -> str:
    """Render one append-only markdown block containing the whole raw input."""
    lines = [
        f"## {timestamp} · A3 用户人工标注入录（record_a3_user_labels.py）",
        "",
        f"- 时间：{timestamp}",
        f"- 输入来源：{source_desc}",
        f"- 模式：--apply；overwrite={'yes' if result['overwrite'] else 'no'}",
        "- 性质：用户微信人工标注原话；不是自动推断、不是独立盲测金标。",
        "- 用户原文：",
        "",
        _fenced_block(raw_text, newline),
        "",
        (
            f"- 录入结果：更新 {len(result['updated'])} 行；"
            f"跳过 {len(result['skipped'])} 行；"
            f"忽略非 #NN 行 {len(result['ignored_other'])} 行；"
            f"越界 {len(result['out_of_range'])} 行；"
            f"警告 {len(result['warnings'])} 条；"
        ),
    ]
    if result["updated"]:
        lines.append(
            "- 更新："
            + "、".join(
                f"`{item['contact_index']}`（{item['status']}）" for item in result["updated"]
            )
        )
    if result["skipped"]:
        lines.append(
            "- 跳过（已有人工填写，需 `--overwrite`）："
            + "、".join(f"`{item['contact_index']}`" for item in result["skipped"])
        )
    if result["warnings"]:
        lines.append("- 警告：")
        for warning in result["warnings"]:
            lines.append(f"  - {warning}")
    return newline.join(lines) + newline


def append_log(
    path: Path,
    state: dict[str, Any] | None,
    raw_text: str,
    timestamp: str,
    source_desc: str,
    result: dict[str, Any],
) -> None:
    """Append the raw input block; never rewrite existing log content."""
    if state and state.get("text"):
        newline = state["newline"]
        old_text = state["text"]
        trailing_match = re.search(r"(?:\r\n|\r|\n)+$", old_text)
        if trailing_match is None:
            prefix = newline * 2
        else:
            # One trailing line break -> add one blank line; two or more
            # trailing line breaks already provide the blank separator.
            breaks = len(trailing_match.group(0).splitlines())
            prefix = "" if breaks >= 2 else newline * (2 - breaks)
        block = render_log_block(result, raw_text, timestamp, source_desc, newline)
        with open(path, "ab") as handle:
            handle.write((prefix + block).encode("utf-8"))
        return
    newline = "\r\n"
    header = newline.join(NEW_LOG_HEADER_LINES)
    block = render_log_block(result, raw_text, timestamp, source_desc, newline)
    content = header + newline + newline + block
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(codecs.BOM_UTF8 + content.encode("utf-8"))


# ---------------------------------------------------------------------------
# Core ingest
# ---------------------------------------------------------------------------


def ingest_text(
    raw_text: str,
    labels_path: Path | str,
    log_path: Path | str,
    *,
    apply: bool = False,
    overwrite: bool = False,
    timestamp: str | None = None,
    source_desc: str = "--text",
) -> dict[str, Any]:
    """Plan (and with ``apply=True`` perform) one raw WeChat input block.

    Returns a result dictionary; with ``apply=False`` nothing is written.
    """
    labels_path = Path(labels_path)
    log_path = Path(log_path)
    timestamp = timestamp or resolve_timestamp(None)

    result: dict[str, Any] = {
        "empty": False,
        "apply": bool(apply),
        "overwrite": bool(overwrite),
        "timestamp": timestamp,
        "labels_path": str(labels_path),
        "log_path": str(log_path),
        "updated": [],
        "skipped": [],
        "ignored_other": [],
        "out_of_range": [],
        "warnings": [],
        "csv_written": False,
        "csv_would_change": False,
        "log_written": False,
    }

    if labels_path.resolve() == log_path.resolve():
        raise IngestError("--labels 与 --log 不能指向同一个文件")

    raw_text = raw_text or ""
    if not raw_text.strip():
        # Empty / whitespace-only input is a true no-op, even with --apply.
        result["empty"] = True
        return result

    fieldnames, rows, has_bom, newline = load_labels(labels_path)
    index_to_pos = _index_rows(rows)
    # Validate an existing log *before* touching the CSV so decoding errors do
    # not leave a half-applied input behind.
    log_state = _read_log_state(log_path) if apply else None

    seen_count: dict[str, int] = {}
    seen_first_line: dict[str, int] = {}

    for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        match = LINE_RE.match(stripped)
        if not match:
            result["ignored_other"].append({"line_no": line_no, "text": stripped[:160]})
            continue
        number = int(match.group(1))
        raw_tag = f"#{match.group(1)}"
        if not (MIN_INDEX <= number <= MAX_INDEX):
            result["out_of_range"].append({"line_no": line_no, "tag": raw_tag})
            result["warnings"].append(
                f"第 {line_no} 行：{raw_tag} 超出 #01–#45 范围，已忽略（不写入、不猜测）"
            )
            continue
        target = f"#{number:02d}"
        parsed = parse_label_line(stripped)
        assert parsed is not None  # LINE_RE just matched

        occurrence = seen_count.get(target, 0) + 1
        seen_count[target] = occurrence
        if occurrence > 1:
            advice = (
                "--overwrite 下后者覆盖前者的结构化字段，notes 持续追加"
                if overwrite
                else "未加 --overwrite，后出现者不会覆盖已填行"
            )
            result["warnings"].append(
                f"第 {line_no} 行：{target} 在本次输入中重复出现"
                f"（首次在第 {seen_first_line[target]} 行）；{advice}"
            )
        else:
            seen_first_line[target] = line_no

        pos = index_to_pos.get(target)
        if pos is None:
            result["warnings"].append(
                f"第 {line_no} 行：{target} 在 labels CSV 中不存在，已忽略（未写入）"
            )
            continue

        row = rows[pos]
        if not overwrite and row_has_human_data(row):
            result["skipped"].append(
                {"contact_index": target, "line_no": line_no, "reason": "already_filled"}
            )
            continue

        new_row = dict(row)
        new_row["notes"] = append_user_note(
            row.get("notes", ""), parsed.raw, approx=(parsed.container_kind == "approx")
        )
        new_row["annotator"] = ANNOTATOR
        new_row["annotated_at"] = timestamp
        new_row["annotation_status"] = parsed.status
        if not parsed.free_text:
            # Missing parsed fields are blank.  This only rewrites the four
            # human label fields; everything else is copied verbatim.
            for field in STRUCTURED_FIELDS:
                new_row[field] = parsed.values.get(field, "")
        # Free text: the four structured fields keep their existing values.

        changes: dict[str, dict[str, str]] = {}
        for field in HUMAN_FIELDS:
            before = row.get(field, "")
            after = new_row.get(field, "")
            if before != after:
                changes[field] = {"before": before, "after": after}
        rows[pos] = new_row
        result["updated"].append(
            {
                "contact_index": target,
                "line_no": line_no,
                "status": parsed.status,
                "free_text": parsed.free_text,
                "changes": changes,
            }
        )

    result["csv_would_change"] = bool(result["updated"])
    if apply and result["updated"]:
        write_labels_atomic(
            labels_path, fieldnames, rows, has_bom=has_bom, newline=newline
        )
        result["csv_written"] = True
    if apply:
        # The whole raw block is logged on every non-empty --apply, even when
        # every row was skipped/out-of-range/other, so the raw reply is auditable.
        append_log(log_path, log_state, raw_text, timestamp, source_desc, result)
        result["log_written"] = True
    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _read_text_file(path_str: str) -> str:
    path = Path(path_str)
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise IngestError(f"无法读取 --text-file：{path}（{exc}）") from exc
    return _decode_utf8(data, what="--text-file", path=path)


def print_summary(result: dict[str, Any]) -> None:
    """Print a human-readable plan/result (dry-run previews every change)."""
    apply = result["apply"]
    lines: list[str] = []
    lines.append("模式：" + ("--apply（写入）" if apply else "dry-run（默认，不写任何文件）"))
    lines.append(
        f"时间：{result['timestamp']}；overwrite={'yes' if result['overwrite'] else 'no'}"
    )
    lines.append(f"labels：{result['labels_path']}")
    lines.append(f"log：{result['log_path']}")

    if result["empty"]:
        lines.append("输入为空（或仅空白）：未做任何改动，未写 CSV/日志。")
        print("\n".join(lines))
        return

    for item in result["updated"]:
        details = "；".join(
            f"{field}: {change['before']!r} -> {change['after']!r}"
            for field, change in item["changes"].items()
        )
        kind = "（自由文本：仅 notes/状态，不动四字段）" if item["free_text"] else ""
        lines.append(
            f"更新 {item['contact_index']}（{item['status']}，第 {item['line_no']} 行）{kind}：{details}"
        )
    for item in result["skipped"]:
        lines.append(
            f"跳过 {item['contact_index']}（第 {item['line_no']} 行）：已有人工填写；需 --overwrite 才替换"
        )
    if result["ignored_other"]:
        lines.append(f"忽略非 #NN 行：{len(result['ignored_other'])} 行")
    if result["out_of_range"]:
        lines.append(f"越界 #NN：{len(result['out_of_range'])} 行（已忽略，见警告）")
    if not result["updated"] and not result["skipped"] and not result["out_of_range"]:
        lines.append("没有可应用的 #NN 行。")
    if result["warnings"]:
        lines.append(f"警告（{len(result['warnings'])} 条）：")
        for warning in result["warnings"]:
            lines.append(f"  - {warning}")

    if apply:
        if result["csv_written"]:
            lines.append(
                f"[apply] CSV 已写入：{result['labels_path']}"
                f"（更新 {len(result['updated'])} 行；未提及行保持原样）"
            )
        else:
            lines.append(f"[apply] CSV 未改动（更新 0 行）：{result['labels_path']}")
        lines.append(
            f"[apply] 日志已追加原始输入块：{result['log_path']}（时间 {result['timestamp']}）"
        )
    else:
        lines.append(
            f"[dry-run] 未写入任何文件；确认无误后加 --apply 写入"
            f"（CSV 将更新 {len(result['updated'])} 行，日志将追加原始输入块）"
        )
    print("\n".join(lines))


def build_parser() -> argparse.ArgumentParser:
    epilog = """格式（只认行首 #NN，NN=01..45；字段分隔符为空白或逗号）：
  #NN <container> <heat> <active> <visibility>
  container: 数字 | ≈N | ~N | 约N | 非常多 | 很多 | 未知 | unknown | ?
  heat:      数字
  active:    yes | 是 | true | 否 | false | unknown | ?
  visibility: all | some | none | 全部可見/部分可見/全不可見
              | 全部可见/部分可见/全不可见 | unknown | ?
  例：
    #16 12 0 否 部分可見
    #17 ≈10 0 否 部分可見
    #02 非常多 0 否 some
    #04 僅僅只有一個器材，我不知道能不能算容器   （自由文本：只记 notes + partial）
缺少的尾部字段留空；无法严格解析的 #NN 行按自由文本/待人工确认处理，不猜。

示例（默认 dry-run，不写任何文件）：
  python scripts/record_a3_user_labels.py --text "#16 12 0 否 部分可見"
  python scripts/record_a3_user_labels.py --text-file tmp/reply.txt --apply --now 2026-12-19T13:20:00+08:00
  python scripts/record_a3_user_labels.py --text "#16 13 0 否 some" --apply --overwrite
  python scripts/record_a3_user_labels.py --text "#01 8 0 否 some" --labels tmp/copy.csv --log tmp/log.md --dry-run
边界：只写 CSV 的 8 个人工字段 + 追加日志；不改 image_id/path/width/height/risk_types_gt；
      不推断风险类型/坐标；不调模型/网络。详见 reports/fusion/a3_label_ingest_tool.md。
"""
    parser = argparse.ArgumentParser(
        prog="record_a3_user_labels.py",
        description=(
            "录入未来微信 A3 人工标注行（零API）。默认 dry-run；只有 --apply 才写 CSV/日志；"
            "已填人工行默认跳过，需 --overwrite 才替换（notes 始终追加）。"
        ),
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--text", help="原始微信文本（可含多行；只有 #NN 行会被解析）")
    source.add_argument("--text-file", help="UTF-8/UTF-8-BOM 文本文件路径（原始内容整块记入日志）")
    parser.add_argument(
        "--labels",
        default=str(DEFAULT_LABELS),
        help=f"filled CSV 路径（默认：{DEFAULT_LABELS.relative_to(ROOT).as_posix()}）",
    )
    parser.add_argument(
        "--log",
        default=str(DEFAULT_LOG),
        help=f"原始回复日志路径（默认：{DEFAULT_LOG.relative_to(ROOT).as_posix()}）",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="真正写入 CSV 并追加日志（默认不写）")
    mode.add_argument("--dry-run", action="store_true", help="显式 dry-run（默认行为；不写任何文件）")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="允许替换已有人工填写行（仅 --apply 时生效）；notes 仍然追加，不覆盖历史原话",
    )
    parser.add_argument(
        "--now",
        default=None,
        help="可选 ISO-8601 时间戳，写入 annotated_at 与日志（默认当前时间 +08:00）",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.text_file is not None:
            raw_text = _read_text_file(args.text_file)
            source_desc = f"--text-file {args.text_file}"
        else:
            raw_text = args.text if args.text is not None else ""
            source_desc = "--text"
        timestamp = resolve_timestamp(args.now)
        result = ingest_text(
            raw_text,
            Path(args.labels),
            Path(args.log),
            apply=bool(args.apply),
            overwrite=bool(args.overwrite),
            timestamp=timestamp,
            source_desc=source_desc,
        )
        print_summary(result)
        return 0
    except (IngestError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8")
            except (AttributeError, ValueError, OSError):
                pass
    raise SystemExit(main())
