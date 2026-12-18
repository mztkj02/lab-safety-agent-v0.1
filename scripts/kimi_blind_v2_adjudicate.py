#!/usr/bin/env python3
"""Kimi Code third-pass adjudication for blind_v2 disputed images (read-only on source)."""
from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import re
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/real_ehs_blind_v2_adjudication"
QUEUE = OUT / "adjudication_queue.csv"
FIRST = ROOT / "reports/real_ehs_blind_v2_candidates/first_pass_labels.csv"
KB = OUT / "kimi_third_pass.jsonl"
RAW = OUT / "kimi_third_pass_raw.jsonl"


def as_dict(p):
    return {r["sample_id"]: r for r in csv.DictReader(p.open(encoding="utf-8-sig"))}


def parse_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except Exception:
            return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--ids", default="")
    args = ap.parse_args()
    key = os.environ.get("KIMI_CODE_API_KEY")
    if not key:
        raise SystemExit("KIMI_CODE_API_KEY missing")
    first = as_dict(FIRST)
    done = set()
    if KB.exists():
        for line in KB.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["sample_id"])
            except Exception:
                pass
    q = list(csv.DictReader(QUEUE.open(encoding="utf-8-sig")))
    if args.ids:
        wanted = set(args.ids.split(","))
        q = [r for r in q if r["sample_id"] in wanted]
    else:
        q = [r for r in q if r["sample_id"] not in done][: args.limit]
    prompt = (
        "你是第三方盲标仲裁，只能根据图片内可见证据判断，不读取任何模型或首标/二标结论。"
        "先判 visual_status：yes=图内直接可见、证据明确的风险；partial=只有部分线索或需来源背景才能定性；"
        "no=图内看不到可成立的风险，或只能靠猜测。"
        "risk_type 只能是 flammable_near_heat/food_or_drink/ppe_missing/reagent_management/spill_or_obstruction/other（no 时留空）。"
        "evidence_visual 只写图内看到的证据；location 写大致位置；confidence 为 high/medium/low。"
        "只输出一个 JSON：{\"visual_status\":\"yes|partial|no\",\"risk_type\":\"...\",\"evidence_visual\":\"...\",\"location\":\"...\",\"confidence\":\"high|medium|low\"}"
    )
    with KB.open("a", encoding="utf-8") as f, RAW.open("a", encoding="utf-8") as rawf:
        for row in q:
            sid = row["sample_id"]
            source = first[sid]
            rel = source["file_path"]
            p = ROOT / rel
            if not p.is_file():
                print("missing", sid, rel)
                continue
            mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
            b64 = base64.b64encode(p.read_bytes()).decode("ascii")
            body = {
                "model": "kimi-for-coding",
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ],
                }],
                "max_tokens": 700,
                "reasoning_effort": "none",
                "temperature": 0.6,
                "stream": False,
            }
            for attempt in range(2):
                try:
                    r = requests.post("https://api.kimi.com/coding/v1/chat/completions",
                                      headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
                                      json=body, timeout=240)
                    raw = r.text
                    if r.status_code == 200:
                        d = r.json()
                        msg = d.get("choices", [{}])[0].get("message", {})
                        text = msg.get("content", "")
                        parsed = parse_json(text)
                        if parsed:
                            fs, _, ss = row["pair"].partition("→")
                            rec = {"sample_id": sid, "first": fs, "second": ss,
                                   "pair": row["pair"], "third": parsed, "usage": d.get("usage", {}),
                                   "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
                            f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
                            rawf.write(json.dumps({"sample_id": sid, "content": text}, ensure_ascii=False) + "\n"); rawf.flush()
                            print("OK", sid, parsed.get("visual_status"), parsed.get("risk_type"), parsed.get("confidence"))
                            break
                        print("unparsed", sid, text[:200])
                    else:
                        print("HTTP", r.status_code, sid, raw[:200])
                except Exception as e:
                    print("ERR", sid, type(e).__name__, str(e)[:200])
                time.sleep(2)
            else:
                rawf.write(json.dumps({"sample_id": sid, "error": "no_parse_or_http"}, ensure_ascii=False) + "\n"); rawf.flush()


if __name__ == "__main__":
    main()
