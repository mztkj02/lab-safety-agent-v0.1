#!/usr/bin/env python3
"""Record human bbox confirmations from WeChat-style replies against V2 proposals.

Never guesses: only explicit ids/judgements are recorded; unspecified ids/conflicts/unparsed stay flagged.
Default dry-run; --apply writes reports/fusion/a3_bbox_human_confirmations.json; --overwrite for existing contact index.
Does NOT alter proposals/GT/labels or train anything. Not gold until human confirms.
"""
from __future__ import annotations
import argparse, csv, json, re, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; F = ROOT / "reports/fusion"
DEF_PROP = F / "a3_bbox_proposals_v2.json"
DEF_OUT = F / "a3_bbox_human_confirmations.json"
TZ = timezone(timedelta(hours=8))
YES = {"是", "对", "容器", "正确", "有效", "true", "yes", "y", "√", "✓"}
NO = {"不是", "否", "错", "重复", "非容器", "无效", "false", "no", "n", "×", "✗"}
UNC = {"不确定", "unclear", "?", "？", "看不清", "无法判断"}


def _ids_from(token: str, n: int):
    """Return (ids, invalid) for lists like '1、2', '1-3', '1~3'."""
    ids, invalid = [], []
    token = token.strip().strip("框号 ")
    for part in re.split(r"[、,，/／和及]", token):
        part = part.strip().strip("框号 ")
        if not part:
            continue
        m = re.fullmatch(r"(\d+)\s*[-–—~～至到]\s*(\d+)", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            cand = list(range(min(a, b), max(a, b) + 1))
        elif re.fullmatch(r"\d+", part):
            cand = [int(part)]
        else:
            invalid.append(part); continue
        for c in cand:
            if 1 <= c <= n:
                ids.append(c)
            else:
                invalid.append(c)
    return list(dict.fromkeys(ids)), invalid


def parse_reply_line(line: str, proposals_by_index: dict, reviewer: str = "user-wechat", now: str | None = None):
    """Parse one '#NN ...' reply line. Returns a record or raises ValueError if not a bbox reply line."""
    line = line.strip().replace("\u3000", " ")
    if not line.startswith("#"):
        raise ValueError("not a #NN line")
    m = re.match(r"^#(\d{1,2})\b[\s:：、,，-]*", line)
    if not m:
        raise ValueError("bad #NN prefix")
    cid = f"#{int(m.group(1)):02d}"
    if cid not in proposals_by_index:
        raise ValueError(f"contact_index {cid} not in proposals")
    info = proposals_by_index[cid]; n = len(info["proposals"]); gt = info["gtC"]
    body = line[m.end():].strip()
    raw_line = line
    if not body:
        return {"contact_index": cid, "image": info["image"], "gt_container": gt, "proposal_ids": list(range(1, n + 1)), "confirmed_ids": [], "rejected_ids": [], "unclear_ids": [], "unspecified_ids": list(range(1, n + 1)), "missing_reported": None, "invalid_refs": [], "conflicts": [], "unparsed_segments": [], "raw_line": raw_line, "reviewer": reviewer, "reviewed_at": now or datetime.now(TZ).strftime("%Y-%m-%d %H:%M +08:00"), "status": "needs_review", "notes": "empty body; no judgement"}
    verdict = {}; conflicts = []; invalid = []; unparsed = []; missing = None
    def mark(ids, v):
        for i in ids:
            if i in verdict and verdict[i] != v:
                conflicts.append({"box_id": i, "existing": verdict[i], "new": v})
            else:
                verdict[i] = v
    def judge(tok):
        tl = tok.strip().lower()
        if tl in {"不是", "否", "错", "重复", "非容器", "不是容器", "不是实验容器", "不是耗材", "不是重复", "无效", "false", "no", "n", "×", "✗"} or "重复" in tl or tl.startswith("不是"):
            return "no"
        if tl in {"不确定", "unclear", "?", "？", "看不清", "无法判断"} or "unclear" in tl or "不确定" in tl:
            return "unclear"
        if tl in YES or tl in {"容器", "有效", "正确", "对", "是", "√", "✓"}:
            return "yes"
        return None
    NUM = r"\d+(?:\s*(?:[-–—~～至到]|[、,，/／和及])\s*\d+)*"
    JUDGE = r"(不是容器|不是实验容器|不是耗材|不是重复|不是|非容器|不确定|unclear|看不清|无法判断|无效|有效|正确|错误|重复|容器|对|错|否|是|true|false|yes|no|y|n|√|✓|×|✗|\?|？)"
    i = 0; L = len(body)
    while i < L:
        while i < L and body[i] in " \t、,，;；。/／|｜":
            i += 1
        if i >= L: break
        tail = body[i:]
        mm = re.match(r"(?:漏|少|缺)(?:了)?\s*(\d+)\s*(?:个|框)?", tail)
        if mm:
            missing = int(mm.group(1)); i += mm.end(); continue
        allm = re.match(r"(?:全部|全都|所有框?|全)(?:都)?是(?:容器)?|全对", tail)
        if allm and n:
            mark(list(range(1, n + 1)), "yes"); i += allm.end(); continue
        alln = re.match(r"(?:全部|全都|所有框?|全)(?:都)?不是|全错", tail)
        if alln and n:
            mark(list(range(1, n + 1)), "no"); i += alln.end(); continue
        allu = re.match(r"(?:全部|全都|所有|全)(?:都)?(?:不确定|unclear|\?)", tail, re.I)
        if allu and n:
            mark(list(range(1, n + 1)), "unclear"); i += allu.end(); continue
        m2 = re.match(rf"({NUM})\s*(?:号|框)?\s*{JUDGE}", tail, re.I)
        if m2:
            ids, inv = _ids_from(m2.group(1), n); invalid += inv
            v = judge(m2.group(2)); consumed = m2.end()
            if v and ids:
                mark(ids, v)
            elif inv:
                unparsed.append(m2.group(0))
            else:
                unparsed.append(m2.group(0))
            i += consumed; continue
        j = i
        while j < L and body[j] not in ",，;；。\n|｜/／":
            j += 1
        if j == i: j = i + 1
        unparsed.append(body[i:j].strip()); i = j
    runtim = now or datetime.now(TZ).strftime("%Y-%m-%d %H:%M +08:00")
    confirmed = sorted(i for i, v in verdict.items() if v == "yes"); rejected = sorted(i for i, v in verdict.items() if v == "no"); unclear = sorted(i for i, v in verdict.items() if v == "unclear")
    specified = set(confirmed) | set(rejected) | set(unclear)
    unspecified = [i for i in range(1, n + 1) if i not in specified]
    if conflicts: missing = missing
    if missing is not None and not conflicts and not invalid and not unparsed:
        consistent = (len(confirmed) + missing == gt)
        count_note = f"confirmed({len(confirmed)})+missing({missing}) {'==' if consistent else '!='} gt({gt})"
    else:
        consistent = None if missing is None else False
        count_note = None if missing is None else f"confirmed({len(confirmed)})+missing({missing}) vs gt({gt}) needs review"
    if conflicts or invalid or unparsed:
        status = "needs_review"
    elif missing is None or unspecified:
        status = "partial"
    elif consistent is False:
        status = "count_mismatch"
    else:
        status = "complete"
    notes = []
    if missing is not None: notes.append("missing_reported=%d" % missing)
    if count_note: notes.append(count_note)
    if invalid: notes.append("invalid_refs=" + json.dumps(invalid, ensure_ascii=False))
    if conflicts: notes.append("conflicts=" + json.dumps(conflicts, ensure_ascii=False))
    if unparsed: notes.append("unparsed=" + json.dumps(unparsed, ensure_ascii=False))
    if unspecified: notes.append("unspecified_ids=" + json.dumps(unspecified))
    return {"contact_index": cid, "image": info["image"], "gt_container": gt, "proposal_ids": list(range(1, n + 1)), "confirmed_ids": confirmed, "rejected_ids": rejected, "unclear_ids": unclear, "unspecified_ids": unspecified, "missing_reported": missing, "invalid_refs": invalid, "conflicts": conflicts, "unparsed_segments": unparsed, "raw_line": raw_line, "reviewer": reviewer, "reviewed_at": runtim, "status": status, "notes": "; ".join(notes) if notes else "ok"}


def load_proposals(path: Path):
    d = json.loads(path.read_text(encoding="utf-8")); by = {}
    for x in d.get("per_image", []):
        if x.get("gtC") is None: continue
        by[x["contact_index"]] = {"image": x["image"], "gtC": x["gtC"], "proposals": x.get("proposals", [])}
    return by


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default=""); ap.add_argument("--text-file", default="")
    ap.add_argument("--proposals", default=str(DEF_PROP)); ap.add_argument("--out", default=str(DEF_OUT)); ap.add_argument("--apply", action="store_true"); ap.add_argument("--overwrite", action="store_true"); ap.add_argument("--reviewer", default="user-wechat"); ap.add_argument("--now", default="")
    a = ap.parse_args(argv)
    raw = a.text
    if a.text_file: raw = Path(a.text_file).read_text(encoding="utf-8")
    if not raw.strip(): raise SystemExit("no input text (--text or --text-file)")
    by = load_proposals(Path(a.proposals)); records = {}; errors = []
    for line in raw.splitlines():
        s = line.strip()
        if not s: continue
        m = re.search(r"#\d{1,2}", s)
        if not m: continue  # ignore prose lines; never guess
        cand = s[m.start():]
        try:
            rec = parse_reply_line(cand, by, reviewer=a.reviewer, now=(a.now or None))
            if rec["contact_index"] in records:
                errors.append({"line": cand, "error": "duplicate contact_index in same input; keep first only"}); continue
            records[rec["contact_index"]] = rec
        except Exception as e:
            errors.append({"line": cand, "error": str(e)})
    print(json.dumps({"parsed_records": list(records.values()), "errors": errors, "apply": a.apply}, ensure_ascii=False, indent=2))
    if not a.apply: return 0 if not errors else 1
    outpath = Path(a.out); existing = {}
    if outpath.exists():
        try: existing = json.loads(outpath.read_text(encoding="utf-8")); existing = existing.get("records", existing) if isinstance(existing, dict) else {}
        except Exception: existing = {}
    overwritten = []
    for cid, rec in records.items():
        if cid in existing and not a.overwrite:
            errors.append({"contact_index": cid, "error": "existing record; use --overwrite to replace"}); continue
        if cid in existing and a.overwrite: overwritten.append(cid)
        existing[cid] = rec
    payload = {"schema": "a3-bbox-human-confirmations-v1", "updated_at": datetime.now(TZ).isoformat(timespec="seconds"), "reviewer_default": a.reviewer, "note": "Human WeChat bbox confirmations parsed from exact replies; unspecified/unparsed/conflicts are never guessed; NOT training/GT until reviewed; proposals V2 referenced.", "records": existing}
    outpath.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"wrote": str(outpath), "records_total": len(existing), "overwritten": overwritten, "errors": errors}, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
