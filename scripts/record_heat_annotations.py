#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parse/record human heat-source + active replies against the r743 heat review sheet.

What this tool does
-------------------
* Reads the read-only review sheet ``reports/fusion/heat_review_sheet_r743.json``
  (8 images: #06 #08 #10 #33 #34 #35 #39 #43; candidates are YW-l model candidates, NOT GT).
* Parses WeChat-style reply lines such as::

      #06：热源1=候选①/②或方位+物名；active=是/否；总数=N

  Candidate numbers (候选① / 候选1 / 1 / ① / 候选①② / 候选①/② ...) are mapped to the
  actual candidate boxes (xyxy + cls + conf + source) stored in that image's sheet snapshot.
  Free-text positions (方位+物名) are stored VERBATIM and never turned into a bbox.
  ``漏N个在…`` / ``不确定`` / explicit rejections (``候选①②不对``) are recorded without guessing.
* Default is a DRY RUN: prints one JSON summary on stdout, writes nothing.
  ``--apply`` writes ONLY ``--out`` (default reports/fusion/a3_heat_human_confirmations.json);
  an existing output file is refused unless ``--overwrite`` is passed (whole-file replace, no merge).
* Never modifies CSV / GT / blind / defaults / thresholds / proposals / review sheet.

Safety: candidate boxes are model proposals, NOT ground truth. Records are human-reply
transcriptions pending validation; nothing here is a training label or an automatic GT update.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
DEF_SHEET = FUSION / "heat_review_sheet_r743.json"
DEF_OUT = FUSION / "a3_heat_human_confirmations.json"
TZ = timezone(timedelta(hours=8))

SCHEMA = "a3-heat-human-annotations-v1"
POLICY_NOTE = (
    "Candidate numbers map only to the YW-l model candidates (NOT GT) snapshotted from "
    "heat_review_sheet_r743.json; free-text positions are stored verbatim with no invented bbox; "
    "these records are human-reply transcriptions pending validation, not GT/training labels; "
    "no CSV/default/threshold/blind file is modified."
)

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
CIRCLED_MAP = {ch: i + 1 for i, ch in enumerate(CIRCLED)}
TOKEN_RE = re.compile(r"[①-⑳]|\d+")
SEP_RE = re.compile(r"\s*(?:[/／、,，和及或]\s*)?")
FULLWIDTH_DIGITS = str.maketrans("０１２３４５６７８９", "0123456789")
CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}

LINE_RE = re.compile(r"^#\s*(\d+)\s*(?:[:：、,，.．\-—]\s*)?(.*)$")
KEY_RE = re.compile(r"^(active|热源\s*(\d+)|总数)\s*[=＝:：]\s*(.*)$", re.I)
LEAK_RE = re.compile(r"^漏\s*(?P<n>\d+|[零〇一二两三四五六七八九十]+)\s*个?\s*(?P<note>.*)$")
REJECTION_RE = re.compile(
    r"^(?:都|均|全|全部)?\s*(?:不对|不是热源|不是|错了?|无效|不要|不选|非热源|不算)(?:[（(].*[）)])?$"
)
PLACEHOLDER_RE = re.compile(r"候选[①-⑳0-9/／]+或")
UNCERTAIN_WORDS = ("不确定", "不清楚", "看不清", "无法判断", "unclear", "未知")
REJECTION_WORDS = ("不对", "不是热源", "不是", "错", "无效", "不要", "不选", "非热源", "不算")
SAMENESS_WORDS = ("同一", "同一物", "同一个", "重复", "相同", "同物", "同个", "一样")

ACTIVE_YES = {"是", "yes", "true", "y", "对"}
ACTIVE_NO = {"否", "no", "false", "n", "不", "没有"}
ACTIVE_UNC = {"不确定", "不清楚", "看不清", "无法判断", "unclear", "未知", "?", "？"}
HEAT_UNCERTAIN = {"不确定", "不清楚", "看不清", "无法判断", "unclear", "未知", "?", "？"}
STATUS_ORDER = ("complete", "partial", "count_mismatch", "needs_review", "pending")


# --------------------------------------------------------------------------- helpers
def _now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def _norm_cid(value) -> str:
    """Normalise '#06', '#6', '06' -> '#06'."""
    s = str(value).strip()
    if s.startswith("#"):
        s = s[1:].strip()
    try:
        return f"#{int(s):02d}"
    except (TypeError, ValueError):
        return "#" + s


def _clean_token(value: str) -> str:
    """Strip whitespace and sentence-final punctuation for token parsing only."""
    return str(value).strip().rstrip("。．.").strip()


def _truthy(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        s = value.strip().lower()
        if s in {"true", "1", "yes", "y", "是"}:
            return True
        if s in {"false", "0", "no", "n", "否"}:
            return False
    return None


def _parse_num_token(token: str) -> int:
    t = str(token).translate(FULLWIDTH_DIGITS)
    if t.isdigit():
        return int(t)
    if t in CN_DIGITS:
        return CN_DIGITS[t]
    if "十" in t:
        a, b = t.split("十", 1)
        if (a and a not in CN_DIGITS) or (b and b not in CN_DIGITS):
            raise ValueError(f"bad numeral: {token!r}")
        return (CN_DIGITS[a] if a else 1) * 10 + (CN_DIGITS[b] if b else 0)
    raise ValueError(f"bad numeral: {token!r}")


def _display_path(path):
    if path is None:
        return None
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except Exception:
        return str(p)


def _sha256_file(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def _has_any(text: str, words) -> bool:
    return any(w in text for w in words)


def _paren_inner(text: str):
    """Return inner text for a value that is entirely one parenthesised group, else None."""
    pairs = (("（", "）"), ("(", ")"))
    for op, cl in pairs:
        if text.startswith(op) and text.endswith(cl) and len(text) >= 2:
            return text[1:-1].strip()
    return None


# --------------------------------------------------------------------------- sheet loading
def load_sheet(path) -> dict:
    """Load the read-only heat review sheet JSON and validate its minimal shape."""
    p = Path(path)
    d = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or not isinstance(d.get("images"), list):
        raise ValueError("review sheet JSON must be an object with an 'images' list")
    for i, info in enumerate(d["images"]):
        if not isinstance(info, dict) or "contact_index" not in info or "image_id" not in info:
            raise ValueError(f"review sheet images[{i}] lacks contact_index/image_id")
    return d


def index_sheet(sheet: dict) -> dict:
    """Return {normalised '#NN': image_info} from a loaded sheet."""
    by = {}
    for info in sheet.get("images", []):
        cid = _norm_cid(info["contact_index"])
        if cid in by:
            raise ValueError(f"duplicate contact_index in review sheet: {cid}")
        by[cid] = info
    return by


def _candidate_snapshot(info: dict) -> list:
    out = []
    for idx, c in enumerate(info.get("candidates", []) or [], 1):
        no = int(c.get("no", idx))
        xyxy = c.get("xyxy")
        out.append({
            "no": no,
            "cls": c.get("cls"),
            "conf": c.get("conf"),
            "xyxy": list(xyxy) if isinstance(xyxy, (list, tuple)) else xyxy,
            "source": c.get("source"),
            "source_label": c.get("source_label"),
        })
    return out


def _candidates_by_no(info: dict) -> dict:
    by = {}
    for idx, c in enumerate(info.get("candidates", []) or [], 1):
        by[int(c.get("no", idx))] = c
    return by


# --------------------------------------------------------------------------- token parsing
def _parse_refs_prefix(text: str):
    """Parse a leading candidate-ref sequence ('①②', '1/2', '候选①/②', '①、②'...).

    Returns (tokens, remainder).  Circled numerals are single tokens; ASCII digits are
    grouped into one number unless separated (so '12' is candidate twelve, '1/2' is 1 and 2).
    """
    pos, tokens, n = 0, [], len(text)
    while pos < n:
        m = TOKEN_RE.match(text, pos)
        if not m:
            break
        tokens.append(m.group(0))
        pos = m.end()
        msep = SEP_RE.match(text, pos)
        if msep is not None:
            probe = msep.end()  # absolute end offset; msep.end() == pos when no separator matched
            if probe < n and TOKEN_RE.match(text, probe):
                pos = probe
                continue
        break
    return tokens, text[pos:].strip()


def _resolve_candidate_tokens(tokens, info):
    """Validate candidate refs against that image's candidate snapshot and map boxes.

    Returns (refs, invalid_refs, mapped_candidates).  Never invents a candidate.
    """
    cand_by_no = _candidates_by_no(info)
    valid_max = len(cand_by_no)
    refs, invalid = [], []
    for tok in tokens:
        try:
            no = CIRCLED_MAP[tok] if tok in CIRCLED_MAP else int(tok.translate(FULLWIDTH_DIGITS))
        except (TypeError, ValueError):
            invalid.append(tok)
            continue
        if no not in refs:
            refs.append(no)
        if not (1 <= no <= valid_max) and no not in invalid:
            invalid.append(no)
    mapped = []
    for no in refs:
        c = cand_by_no.get(no)
        if c is None:
            continue
        xyxy = c.get("xyxy")
        mapped.append({
            "no": no,
            "cls": c.get("cls"),
            "conf": c.get("conf"),
            "xyxy": list(xyxy) if isinstance(xyxy, (list, tuple)) else xyxy,
            "source": c.get("source"),
            "source_label": c.get("source_label"),
        })
    return refs, invalid, mapped


def _active_value(raw: str):
    """Return (answer, active_bool, note, ok). answer is 'yes'|'no'|'uncertain'."""
    s = _clean_token(raw)
    m = re.fullmatch(r"(是|否|yes|no|true|false|不确定|不清楚|看不清|无法判断|unclear|未知|y|n|对|没有|不|\?|？)\s*(?:[（(](.*)[）)])?", s, re.I)
    if not m:
        return None, None, None, False
    tok = m.group(1).lower()
    note = m.group(2)
    if tok in ACTIVE_YES:
        return "yes", True, note, True
    if tok in ACTIVE_NO:
        return "no", False, note, True
    if tok in ACTIVE_UNC:
        return "uncertain", None, note, True
    return None, None, None, False


def _total_value(raw: str):
    s = _clean_token(raw).translate(FULLWIDTH_DIGITS)
    m = re.fullmatch(r"(\d+)\s*个?", s)
    return int(m.group(1)) if m else None


def _leak_value(raw: str):
    """Return (count, note) if raw is a 漏N[个][在…] declaration, else None."""
    s = _clean_token(raw)
    m = LEAK_RE.match(s)
    if not m:
        return None
    try:
        count = _parse_num_token(m.group("n"))
    except ValueError:
        return None
    return count, (m.group("note") or "").strip()


def _looks_candidate_like(vn: str):
    """Decide whether a heat value is a candidate-ref expression.

    Returns (is_candidate_like, (tokens, rest)).  Prefixed '候选…' is ALWAYS candidate-like
    (malformed ones must surface as needs_review, never fall back to free text).  Leading
    circled numbers are candidate-like too.  Bare leading digits are candidate-like only
    when the whole value is refs + allowed candidate suffix; e.g. '1号酒精灯' stays free text.
    """
    if vn.startswith("候选"):
        return True, _parse_refs_prefix(vn[2:].lstrip())
    if vn and vn[0] in CIRCLED_MAP:
        return True, _parse_refs_prefix(vn)
    if vn and vn[0].isdigit():
        tokens, rest = _parse_refs_prefix(vn)
        rc = rest.rstrip("。．.").strip()
        if tokens and (not rc or _paren_inner(rc) is not None):
            return True, (tokens, rest)
    return False, (None, None)


# --------------------------------------------------------------------------- heat value parser
def _new_entry(slot: int, raw: str) -> dict:
    return {
        "slot": slot,
        "raw_value": raw,
        "kind": None,              # candidate | free_text | uncertain | invalid_candidate | placeholder
        "candidate_refs": [],      # explicitly named candidate numbers (validated or not)
        "invalid_refs": [],
        "candidates": [],          # mapped candidate boxes; empty for free text / uncertain
        "text": None,              # verbatim free-text position only
        "bbox": None,              # never invented; candidate boxes live in 'candidates'
        "uncertain": False,
        "duplicate_reported": False,
        "same_object_note": None,
        "annotation_note": None,
    }


def _parse_heat_value(slot: int, raw: str, info: dict, rec: dict):
    """Return (entry_or_None, missing_report_or_None) for one 热源N=value.

    Issues are appended to rec['errors'] / rec['unparsed_segments'] / rec['invalid_candidate_refs'].
    """
    entry = _new_entry(slot, raw)
    v = raw.strip()
    vn = v.rstrip("。．.").strip()

    if not vn:
        rec["errors"].append({"code": "empty_heat_value", "slot": slot})
        rec["unparsed_segments"].append(raw)
        entry["kind"] = "placeholder"
        return entry, None

    # Unfilled worksheet template placeholders -> needs_review, never treated as an answer.
    if "____" in vn or "方位+物名" in vn or PLACEHOLDER_RE.search(vn):
        rec["errors"].append({"code": "placeholder_unfilled", "slot": slot, "raw": raw})
        rec["unparsed_segments"].append(raw)
        entry["kind"] = "placeholder"
        return entry, None

    leak = _leak_value(vn)
    if leak is not None:
        count, note = leak
        return None, {"slot": slot, "count": count, "note": note,
                      "source": f"热源{slot}", "raw": raw}

    if vn in HEAT_UNCERTAIN or vn.rstrip("?？").lower() in ("不确定", "unclear", "未知"):
        entry["kind"] = "uncertain"
        entry["uncertain"] = True
        entry["text"] = v
        return entry, None

    is_cand, parsed = _looks_candidate_like(vn)
    if not is_cand:
        # Free-text position: keep the value exactly as written, invent no bbox.
        entry["kind"] = "free_text"
        entry["text"] = v
        return entry, None

    tokens, rest = parsed
    if not tokens:
        rec["errors"].append({"code": "malformed_candidate_ref", "slot": slot, "raw": raw,
                              "detail": "candidate marker without a number"})
        rec["unparsed_segments"].append(raw)
        entry["kind"] = "invalid_candidate"
        return entry, None

    refs, invalid, mapped = _resolve_candidate_tokens(tokens, info)
    entry["candidate_refs"] = refs
    entry["candidates"] = mapped
    if invalid:
        entry["invalid_refs"] = invalid
        for no in invalid:
            if no not in rec["invalid_candidate_refs"]:
                rec["invalid_candidate_refs"].append(no)
        rec["errors"].append({
            "code": "invalid_candidate_ref", "slot": slot, "invalid_refs": invalid,
            "raw": raw, "available_refs": sorted(_candidates_by_no(info).keys()),
        })

    rest_c = rest.rstrip("。．.").strip()
    rest_bad = False
    uncertain_suffix = False
    same_note = None
    ann_note = None
    if rest_c:
        inner = _paren_inner(rest_c)
        if inner is not None:
            if _has_any(inner, REJECTION_WORDS):
                rest_bad = True
                rec["errors"].append({"code": "candidate_with_rejection", "slot": slot,
                                      "raw": raw, "detail": rest_c})
            elif _has_any(inner, UNCERTAIN_WORDS) or inner.strip("?？") == "":
                uncertain_suffix = True
            elif _has_any(inner, SAMENESS_WORDS):
                same_note = rest_c
            else:
                ann_note = inner
        elif _has_any(rest_c, REJECTION_WORDS):
            rest_bad = True
            rec["errors"].append({"code": "candidate_with_rejection", "slot": slot,
                                  "raw": raw, "detail": rest_c})
        elif _has_any(rest_c, UNCERTAIN_WORDS):
            uncertain_suffix = True
        elif _has_any(rest_c, SAMENESS_WORDS):
            same_note = rest_c
        elif rest_c.startswith(("或", "or", "OR", "/", "／", "、", "，", ",")):
            rest_bad = True
            rec["errors"].append({"code": "malformed_candidate_ref", "slot": slot,
                                  "raw": raw, "detail": f"unparsed candidate suffix: {rest_c}"})
        else:
            ann_note = rest_c

    if rest_bad:
        rec["unparsed_segments"].append(raw)
        entry["kind"] = "invalid_candidate"
        return entry, None

    if invalid:
        entry["kind"] = "invalid_candidate"
        return entry, None

    if uncertain_suffix:
        entry["kind"] = "uncertain"
        entry["uncertain"] = True
        entry["text"] = v
        entry["candidates"] = []  # uncertain -> no confirmed box mapping
        return entry, None

    entry["kind"] = "candidate"
    if same_note:
        entry["duplicate_reported"] = True
        entry["same_object_note"] = same_note
    if ann_note:
        entry["annotation_note"] = ann_note
    return entry, None


def _try_parse_rejection(seg: str, info: dict, rec: dict) -> bool:
    """Parse a standalone rejection clause like '候选①②③都不对' -> rejected_candidate_refs."""
    s = _clean_token(seg)
    t = s
    if t.startswith("候选"):
        t = t[2:].lstrip()
    elif t.startswith("框"):
        t = t[1:].lstrip()
    tokens, rest = _parse_refs_prefix(t)
    if not tokens:
        return False
    rc = rest.strip().rstrip("。．.").strip()
    if not rc or not REJECTION_RE.fullmatch(rc):
        return False
    refs, invalid, _ = _resolve_candidate_tokens(tokens, info)
    valid_max = len(_candidates_by_no(info))
    if invalid:
        for no in invalid:
            if no not in rec["invalid_candidate_refs"]:
                rec["invalid_candidate_refs"].append(no)
        rec["errors"].append({
            "code": "invalid_candidate_ref", "context": "rejected_candidate",
            "invalid_refs": invalid, "raw": seg, "available_refs": list(range(1, valid_max + 1)),
        })
    for no in refs:
        if 1 <= no <= valid_max and no not in rec["rejected_candidate_refs"]:
            rec["rejected_candidate_refs"].append(no)
    return True


# --------------------------------------------------------------------------- records
def _base_record(info: dict) -> dict:
    return {
        "contact_index": _norm_cid(info["contact_index"]),
        "order": info.get("order"),
        "image_id": info.get("image_id"),
        "orig_size": info.get("orig_size"),
        "orig_gt_heat_count": info.get("orig_gt_heat_count"),
        "orig_active_heat_visible": _truthy(info.get("orig_active_heat_visible")),
        "candidates_snapshot": _candidate_snapshot(info),
        "candidate_policy": "sheet candidates are YW-l model candidates (NOT GT), mapped only when explicitly named by the human reply",
    }


def _blank_fields() -> dict:
    return {
        "mentioned": False,
        "status": "pending",
        "reviewer": None,
        "reviewed_at": None,
        "raw_line": None,
        "active": None,
        "active_answer": None,        # yes | no | uncertain | None
        "active_note": None,
        "active_raw_values": [],
        "total_reported": None,
        "total_raw_values": [],
        "heat_entries": [],
        "rejected_candidate_refs": [],
        "missing_reports": [],
        "missing_declared": False,
        "missing_reported": None,
        "invalid_candidate_refs": [],
        "conflicts": [],
        "unparsed_segments": [],
        "errors": [],
        "count_check": None,
        "total_differs_from_orig_gt": None,
        "active_differs_from_orig": None,
        "notes": "",
    }


def _pending_record(info: dict) -> dict:
    rec = {**_base_record(info), **_blank_fields()}
    rec["notes"] = "image not mentioned in reply; status pending; no values inferred"
    return rec


def _finalize(rec: dict) -> None:
    """Compute status/count notes deterministically from recorded facts (no guessing)."""
    rec["missing_reported"] = sum(int(m.get("count", 0)) for m in rec["missing_reports"])
    rec["missing_declared"] = bool(rec["missing_reports"])
    entry_count = len(rec["heat_entries"])
    total = rec["total_reported"]
    total_sum = entry_count + rec["missing_reported"]
    consistent = (total_sum == total) if total is not None else None
    rec["count_check"] = {
        "heat_entries": entry_count,
        "missing_reported": rec["missing_reported"],
        "sum": total_sum,
        "total_reported": total,
        "consistent": consistent,
    }

    has_issue = bool(rec["errors"] or rec["invalid_candidate_refs"] or rec["conflicts"]
                     or rec["unparsed_segments"])
    uncertain_entry = any(e.get("kind") == "uncertain" for e in rec["heat_entries"])
    if has_issue:
        rec["status"] = "needs_review"
    elif total is not None and consistent is False:
        rec["status"] = "count_mismatch"
    elif total is None or rec["active_answer"] is None or rec["active_answer"] == "uncertain" or uncertain_entry:
        rec["status"] = "partial"
    else:
        rec["status"] = "complete"

    orig_gt = rec.get("orig_gt_heat_count")
    rec["total_differs_from_orig_gt"] = (
        (total != orig_gt) if (total is not None and orig_gt is not None) else None
    )
    orig_active = rec.get("orig_active_heat_visible")
    rec["active_differs_from_orig"] = (
        (rec["active"] != orig_active) if (rec["active"] is not None and orig_active is not None) else None
    )

    notes = []
    st = rec["status"]
    if st == "complete":
        notes.append("ok")
    elif st == "partial":
        why = []
        if total is None:
            why.append("total_missing")
        if rec["active_answer"] is None:
            why.append("active_missing")
        if rec["active_answer"] == "uncertain":
            why.append("active_uncertain")
        if uncertain_entry:
            why.append("uncertain_heat_entry")
        notes.append("partial: " + ", ".join(why))
    elif st == "count_mismatch":
        notes.append(f"count mismatch: entries({entry_count})+missing({rec['missing_reported']}) != total({total})")
    elif st == "needs_review":
        why = []
        if rec["errors"]:
            why.append("errors=" + ",".join(sorted({str(e.get("code")) for e in rec["errors"]})))
        if rec["invalid_candidate_refs"]:
            why.append("invalid_candidate_refs=" + json.dumps(rec["invalid_candidate_refs"], ensure_ascii=False))
        if rec["conflicts"]:
            why.append("conflicts=" + ",".join(sorted({str(c.get("field")) for c in rec["conflicts"]})))
        if rec["unparsed_segments"]:
            why.append("unparsed=" + json.dumps(rec["unparsed_segments"], ensure_ascii=False))
        notes.append("needs_review: " + "; ".join(why))

    if total is not None:
        notes.append(f"count: entries({entry_count})+missing({rec['missing_reported']}) "
                     f"{'==' if consistent else '!='} total({total})")
    if rec["missing_declared"]:
        notes.append(f"missing_declared={rec['missing_reported']} (count only; no bbox invented)")
    if rec["rejected_candidate_refs"]:
        notes.append("rejected_candidate_refs=" + json.dumps(rec["rejected_candidate_refs"]))
    for e in rec["heat_entries"]:
        if e.get("duplicate_reported"):
            notes.append(f"热源{e['slot']}: candidate refs marked same/repeated by human: {e.get('same_object_note')}")
    if rec["total_differs_from_orig_gt"]:
        notes.append(f"human total({total}) != original sheet GT({orig_gt}); recorded as human report, original GT unchanged")
    if rec["active_differs_from_orig"]:
        notes.append(f"human active({rec['active']}) != original sheet active({orig_active}); recorded as human report, original GT unchanged")
    if rec["invalid_candidate_refs"]:
        notes.append("invalid_candidate_refs=" + json.dumps(rec["invalid_candidate_refs"], ensure_ascii=False))
    if rec["conflicts"]:
        notes.append("conflicts=" + json.dumps(rec["conflicts"], ensure_ascii=False))
    if rec["unparsed_segments"]:
        notes.append("unparsed_segments=" + json.dumps(rec["unparsed_segments"], ensure_ascii=False))
    rec["notes"] = "; ".join(notes) if notes else "ok"


def parse_reply_line(line: str, sheet_index: dict, reviewer: str = "user-wechat", now: str | None = None) -> dict:
    """Parse one '#NN ...' reply line against an indexed review sheet.

    Raises ValueError if the line is not a '#' reply line or its image is not in the sheet.
    """
    raw_line = line.strip()
    m = LINE_RE.match(raw_line)
    if not m:
        raise ValueError("not a #NN reply line")
    cid = f"#{int(m.group(1)):02d}"
    if cid not in sheet_index:
        raise ValueError(f"contact_index {cid} not in review sheet")
    info = sheet_index[cid]
    rec = {**_base_record(info), **_blank_fields()}
    rec["mentioned"] = True
    rec["reviewer"] = reviewer
    rec["reviewed_at"] = now or _now_iso()
    rec["raw_line"] = raw_line
    rec["duplicate_identical_lines"] = []
    # internal working state (not serialised in the end? kept harmlessly under private-ish key)
    _slot_seen = {}

    body = m.group(2).strip()
    if not body:
        rec["errors"].append({"code": "empty_reply_body"})
        rec["unparsed_segments"].append("")
        _finalize(rec)
        return rec

    for seg in re.split(r"[;；]+", body):
        s = seg.strip()
        if not s:
            continue

        # 1) standalone missing declaration: 漏N个[在…]
        leak = _leak_value(s)
        if leak is not None and not KEY_RE.match(s):
            count, note = leak
            rec["missing_reports"].append({"count": count, "note": note, "source": "line", "raw": s})
            continue

        # 2) keyed fields
        km = KEY_RE.match(s)
        if km:
            key_raw = km.group(1)
            key = key_raw.lower()
            val = km.group(3).strip()
            if key == "active":
                ans, act, note, ok = _active_value(val)
                rec["active_raw_values"].append(val)
                if not ok:
                    rec["errors"].append({"code": "invalid_active", "raw": val,
                                          "allowed": "是/否/不确定/yes/no/true/false"})
                    continue
                if rec["active_answer"] is not None and rec["active_answer"] != ans:
                    rec["conflicts"].append({"field": "active_conflict",
                                             "existing": rec["active_answer"], "new": ans,
                                             "existing_raw": rec["active_raw_values"][0], "new_raw": val})
                    continue
                if rec["active_answer"] is None:
                    rec["active_answer"] = ans
                    rec["active"] = act
                    rec["active_note"] = note
                continue
            if key == "总数":
                n = _total_value(val)
                rec["total_raw_values"].append(val)
                if n is None:
                    rec["errors"].append({"code": "invalid_total", "raw": val})
                    continue
                if rec["total_reported"] is not None and rec["total_reported"] != n:
                    rec["conflicts"].append({"field": "total_conflict",
                                             "existing": rec["total_reported"], "new": n,
                                             "existing_raw": rec["total_raw_values"][0], "new_raw": val})
                    continue
                rec["total_reported"] = n
                continue

            slot = int(km.group(2))
            if slot < 1:
                rec["errors"].append({"code": "invalid_heat_slot", "slot": slot, "raw": val})
                rec["unparsed_segments"].append(s)
                continue
            if slot in _slot_seen:
                prev_val = _slot_seen[slot]
                if _clean_token(prev_val) == _clean_token(val):
                    rec.setdefault("repeated_identical_slots", []).append(slot)
                else:
                    conflict = {"field": "heat_slot_conflict", "slot": slot,
                                "existing": prev_val, "new": val}
                    rec["conflicts"].append(conflict)
                    rec["errors"].append({"code": "heat_slot_conflict", **conflict})
                continue
            _slot_seen[slot] = val
            entry, missing = _parse_heat_value(slot, val, info, rec)
            if entry is not None:
                rec["heat_entries"].append(entry)
            if missing is not None:
                rec["missing_reports"].append(missing)
            continue

        # 3) standalone candidate rejection: 候选①②③都不对
        if _try_parse_rejection(s, info, rec):
            continue

        # 4) anything else is unparsed -> needs_review (never guessed)
        rec["unparsed_segments"].append(s)
        rec["errors"].append({"code": "unparsed_segment", "segment": s})

    # cross-field consistency: a candidate cannot be both rejected and used as a heat position
    used = set()
    for e in rec["heat_entries"]:
        used.update(e.get("candidate_refs", []))
    for no in sorted(used):
        if no in rec["rejected_candidate_refs"]:
            rec["conflicts"].append({"field": "candidate_rejected_and_used", "candidate_no": no})
            rec["errors"].append({"code": "candidate_rejected_and_used", "candidate_no": no})

    _finalize(rec)
    return rec


# --------------------------------------------------------------------------- payload assembly
def build_payload(raw_text: str, sheet: dict, reviewer: str = "user-wechat",
                  now: str | None = None, source_sheet_path=None) -> dict:
    """Parse all reply lines and build the complete payload (8 records in sheet order)."""
    at = now or _now_iso()
    by = index_sheet(sheet)
    records_by_cid = {}
    errors = []
    ignored_lines = []
    reply_lines_total = 0

    for lineno, raw in enumerate(str(raw_text).splitlines(), 1):
        s = raw.strip()
        if not s:
            continue
        m = LINE_RE.match(s)
        if not m:
            ignored_lines.append({"line_no": lineno, "text": raw})
            continue
        reply_lines_total += 1
        cid = f"#{int(m.group(1)):02d}"
        if cid not in by:
            errors.append({"line_no": lineno, "code": "unknown_contact_index",
                           "contact_index": cid, "line": s})
            continue
        try:
            rec = parse_reply_line(s, {cid: by[cid]}, reviewer=reviewer, now=at)
        except Exception as exc:  # defensive: keep the tool dry-run-able, never drop silently
            errors.append({"line_no": lineno, "code": "line_parse_error", "line": s, "error": str(exc)})
            continue
        if cid in records_by_cid:
            prev = records_by_cid[cid]
            if _clean_token(prev["raw_line"]) == _clean_token(s):
                prev.setdefault("duplicate_identical_lines", []).append(s)
                continue
            conflict = {"field": "conflicting_duplicate_line",
                        "existing": prev["raw_line"], "new": s}
            prev["conflicts"].append(conflict)
            prev["errors"].append({"code": "conflicting_duplicate_line",
                                   "existing": prev["raw_line"], "new": s})
            prev.setdefault("duplicate_conflicting_lines", []).append(s)
            _finalize(prev)
            continue
        records_by_cid[cid] = rec

    records = []
    for info in sheet["images"]:
        cid = _norm_cid(info["contact_index"])
        rec = records_by_cid.get(cid)
        if rec is None:
            rec = _pending_record(info)
        else:
            _finalize(rec)  # recompute notes if a duplicate-line conflict was appended later
        records.append(rec)

    by_status = {k: 0 for k in STATUS_ORDER}
    for r in records:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1

    mentioned = [r["contact_index"] for r in records if r["mentioned"]]
    pending_ids = [r["contact_index"] for r in records if r["status"] == "pending"]
    by_status_ids = {k: [r["contact_index"] for r in records if r["status"] == k] for k in STATUS_ORDER}
    entries = [e for r in records for e in r["heat_entries"]]
    summary = {
        "images_total": len(records),
        "images_mentioned": len(mentioned),
        "images_pending": len(pending_ids),
        "mentioned_images": mentioned,
        "pending_images": pending_ids,
        "by_status": by_status,
        "complete_images": by_status_ids["complete"],
        "partial_images": by_status_ids["partial"],
        "count_mismatch_images": by_status_ids["count_mismatch"],
        "needs_review_images": by_status_ids["needs_review"],
        "reply_lines_total": reply_lines_total,
        "top_level_errors": len(errors),
        "heat_entries_total": len(entries),
        "candidate_entries_total": sum(1 for e in entries if e["kind"] == "candidate"),
        "free_text_entries_total": sum(1 for e in entries if e["kind"] == "free_text"),
        "uncertain_entries_total": sum(1 for e in entries if e["kind"] == "uncertain"),
        "invalid_entries_total": sum(1 for e in entries if e["kind"] in ("invalid_candidate", "placeholder")),
        "candidates_mapped_total": sum(len(e.get("candidates", [])) for e in entries),
        "missing_reported_total": sum(r["missing_reported"] or 0 for r in records),
        "missing_declared_images": [r["contact_index"] for r in records if r.get("missing_declared")],
        "rejected_candidate_refs_total": sum(len(r["rejected_candidate_refs"]) for r in records),
    }

    return {
        "schema": SCHEMA,
        "generated_at": at,
        "reviewer_default": reviewer,
        "status": "human_reply_transcribed_pending_validation_not_gt",
        "source_sheet": _display_path(source_sheet_path),
        "source_sheet_schema": sheet.get("schema"),
        "source_sheet_status": sheet.get("status"),
        "source_sheet_sha256": _sha256_file(source_sheet_path) if source_sheet_path is not None else None,
        "candidate_policy_note": POLICY_NOTE,
        "summary": summary,
        "records": records,
        "errors": errors,
        "ignored_lines": ignored_lines,
    }


# --------------------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Parse human heat/active replies for 8 r743 images; default dry-run, --apply writes only --out."
    )
    grp = ap.add_mutually_exclusive_group()
    grp.add_argument("--text", default=None, help="reply text (WeChat-style lines beginning with #NN)")
    grp.add_argument("--text-file", default=None, help="UTF-8 file containing reply text")
    ap.add_argument("--sheet", default=str(DEF_SHEET), help="read-only heat review sheet JSON (default r743 sheet)")
    ap.add_argument("--out", default=str(DEF_OUT), help="output JSON path (written ONLY with --apply)")
    ap.add_argument("--reviewer", default="user-wechat")
    ap.add_argument("--now", default=None, help="explicit reviewed_at timestamp (ISO string); default current +08:00")
    ap.add_argument("--apply", action="store_true", help="actually write --out (default: dry-run, no write)")
    ap.add_argument("--overwrite", action="store_true", help="with --apply, allow replacing an existing --out file")
    a = ap.parse_args(argv)

    try:  # keep circled numerals/Chinese printable even on a cp936 console
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    def emit(obj, code=0):
        print(json.dumps(obj, ensure_ascii=False, indent=2))
        return code

    if a.text is None and a.text_file is None:
        ap.error("one of --text or --text-file is required")
    if a.text_file:
        try:
            raw = Path(a.text_file).read_text(encoding="utf-8")
        except OSError as exc:
            return emit({"mode": "error", "error": f"cannot read --text-file: {exc}"}, 2)
    else:
        raw = a.text or ""
    if not raw.strip():
        return emit({"mode": "error", "error": "no input text (empty --text/--text-file); no file written"}, 2)

    sheet_path = Path(a.sheet)
    try:
        sheet = load_sheet(sheet_path)
    except Exception as exc:
        return emit({"mode": "error", "error": f"cannot load review sheet: {exc}"}, 2)

    payload = build_payload(raw, sheet, reviewer=a.reviewer, now=(a.now or None), source_sheet_path=sheet_path)

    if payload["summary"]["reply_lines_total"] == 0:
        return emit({"mode": "error",
                     "error": "no #NN reply lines found; nothing parsed; no file written",
                     "summary": payload["summary"], "errors": payload["errors"],
                     "ignored_lines": payload["ignored_lines"]}, 2)

    outpath = Path(a.out)
    result = dict(payload)
    result["out"] = str(outpath)
    result["apply"] = bool(a.apply)
    result["written"] = False

    if not a.apply:
        result["mode"] = "dry_run"
        result["would_write"] = str(outpath)
        return emit(result, 1 if payload["errors"] else 0)

    existed = outpath.exists()
    if existed and not a.overwrite:
        result["mode"] = "refused"
        result["error"] = "output file exists; refusing to overwrite without --overwrite (no file written)"
        return emit(result, 2)

    tmp = None
    try:
        outpath.parent.mkdir(parents=True, exist_ok=True)
        tmp = outpath.with_name(outpath.name + f".tmp.{os.getpid()}")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, outpath)
        tmp = None
    except OSError as exc:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
        result["mode"] = "error"
        result["error"] = f"write failed: {exc}"
        return emit(result, 2)

    result["mode"] = "applied"
    result["written"] = True
    result["overwritten"] = bool(existed)
    return emit(result, 1 if payload["errors"] else 0)


if __name__ == "__main__":
    sys.exit(main())
