#!/usr/bin/env python3
"""A4 independent vision provider dev probe (non-blind only).

Same 8 non-blind dev frames and SAME B1f prompt as task-52 GLM shadow, but an independent
provider/model family: Command Code relay `deepseek/deepseek-v4.1-flash` (vision-capable).
Reproduces raw responses, guard replay, candidate/ref directional metrics and GLM-vs-independent
disagreement. Budget: 8 logical calls; no max_tokens sent; only optional response_format downgrade
retry on HTTP400. Shadow/directional only, NOT acceptance/accuracy; blind_v1 untouched.
"""
from __future__ import annotations

import base64
import hashlib
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SRC = ROOT / "src"
for p in (SCRIPTS, SRC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from prompt_ab_compact_bb_evidence_f_pilot import PROMPT_B1F, RISK_TYPES  # noqa: E402
from facts_v2_guard import guard_facts_response  # noqa: E402
from claim_disagreement import from_facts_v2  # noqa: E402

FUS = ROOT / "reports/fusion"
WORK = FUS / "a4_independent_vision_dev_probe_work"
OUT_JSON = FUS / "a4_independent_vision_dev_probe.json"
OUT_MD = FUS / "a4_independent_vision_dev_probe.md"
GLM_JSON = FUS / "dev_prompt_guard_shadow.json"
GLM_RAW = FUS / "dev_prompt_guard_shadow_work/raw_responses.json"
BASE_URL = "https://api.commandcode.ai/provider/v1"
MODEL = "deepseek/deepseek-v4.1-flash"
PROVIDER = "commandcode"
TIMEOUT_S = 120
HTTP_BUDGET = 12
LOGICAL_BUDGET = 8
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def redact_settings():
    return {"provider": PROVIDER, "base_url": BASE_URL, "model": MODEL, "image_format": "data_uri",
            "api_key_env": "COMMANDCODE_API_KEY", "key_present": bool(os.environ.get("COMMANDCODE_API_KEY"))}


def http_call(sample_id, image_path: Path, http_log):
    if len(http_log) >= HTTP_BUDGET:
        return {"attempts": 0, "ok": False, "status": None, "error": "skipped_http_budget"}
    mime = mimetypes.guess_type(image_path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    payload = {"model": MODEL, "temperature": 0, "response_format": {"type": "json_object"},
               "messages": [{"role": "user", "content": [
                   {"type": "text", "text": PROMPT_B1F},
                   {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}]}
    endpoint = BASE_URL.rstrip("/") + "/chat/completions"
    rec = {"tag": sample_id, "attempts": 0, "status": None, "error": None, "ok": False, "sent_max_tokens": False}
    t0 = time.time()
    for drop_fmt in (True, False):
        if not drop_fmt:
            payload.pop("response_format", None)
            rec["downgraded_response_format"] = True
        if len(http_log) >= HTTP_BUDGET:
            break
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(endpoint, data=body, method="POST", headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {os.environ['COMMANDCODE_API_KEY']}",
            "User-Agent": "python-requests/2.34.2"})
        rec["attempts"] += 1
        attempt = {"tag": sample_id, "http_no": rec["attempts"], "status": None, "error": None, "ok": False}
        try:
            with OPENER.open(req, timeout=TIMEOUT_S) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            ch = (data.get("choices") or [{}])[0]
            msg = ch.get("message") or {}
            rec.update({"ok": True, "status": 200, "content": msg.get("content") or "",
                        "finish_reason": ch.get("finish_reason"), "usage": data.get("usage") or {}})
            attempt.update({"status": 200, "ok": True}); http_log.append(attempt)
            rec["elapsed_ms"] = int((time.time() - t0) * 1000)
            return rec
        except urllib.error.HTTPError as err:
            detail = err.read().decode("utf-8", "ignore")[:300]
            rec["status"] = err.code
            rec["error"] = f"HTTP {err.code}: {detail}"
            attempt.update({"status": err.code, "error": rec["error"]}); http_log.append(attempt)
            if err.code == 400 and drop_fmt:
                continue
            break
        except Exception as err:  # noqa: BLE001
            rec["error"] = f"{type(err).__name__}: {str(err)[:240]}"
            attempt["error"] = rec["error"]; http_log.append(attempt)
            break
    rec["elapsed_ms"] = int((time.time() - t0) * 1000)
    return rec


def extract_parse(raw: str):
    try:
        return json.loads(raw)
    except Exception:
        # best-effort fenced JSON only for reporting parse_ok; guard handles its own strict parsing
        t = raw.strip()
        if t.startswith("```"):
            t = t.split("\n", 1)[1].rsplit("```", 1)[0] if "\n" in t else t
        try:
            return json.loads(t)
        except Exception:
            return None


def summarize(guard, ref, group):
    cands = list(guard.get("risk_candidates") or [])
    refs = list(ref or [])
    if group == "normal":
        hit = len(cands) == 0
        false_positive_candidate = bool(cands)
    else:
        hit = bool(set(cands) & set(refs))
        false_positive_candidate = bool(cands) and not hit
    return {"risk_candidates": cands, "reference": refs, "candidate_hit_reference": hit,
            "candidate_false_positive_directional": false_positive_candidate,
            "needs_human_review": bool(guard.get("needs_human_review")),
            "guard_status": guard.get("status"), "guard_reason": guard.get("reason")}


def main():
    if not os.environ.get("COMMANDCODE_API_KEY"):
        raise SystemExit("COMMANDCODE_API_KEY missing in environment (do not print it)")
    glm = json.loads(GLM_JSON.read_text(encoding="utf-8"))
    glm_raw = json.loads(GLM_RAW.read_text(encoding="utf-8"))
    samples = glm["samples"]  # same 8 non-blind dev frames & groups
    assert len(samples) == 8
    # verify prompt identity with stored B1f prompt (from b1h/dev json if present)
    stored_prompt = glm.get("prompt") or ""
    out = {"schema": "a4-independent-vision-dev-probe-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "backend_masked": redact_settings(), "scope": "Same 8 non-blind dev frames + same B1f prompt; independent provider/model family (Command Code DeepSeek V4.1 Flash) vs zhipu GLM-4V-Flash; shadow/directional only; NOT blind, NOT accuracy/acceptance.",
           "prompt_chars": len(PROMPT_B1F), "prompt_sha256_16": hashlib.sha256(PROMPT_B1F.encode()).hexdigest()[:16],
           "prompt_matches_glm_shadow": stored_prompt == PROMPT_B1F if stored_prompt else None,
           "logical_budget": LOGICAL_BUDGET, "http_budget": HTTP_BUDGET, "sent_max_tokens": False, "temperature": 0, "timeout_s": TIMEOUT_S,
           "http_log": [], "samples": [], "dumps": {}, "summary": {}, "vs_glm_b1f": {}}
    WORK.mkdir(parents=True, exist_ok=True)
    for sm in samples:
        image_obj = sm.get("image") if isinstance(sm.get("image"), dict) else {}
        sid, group, ref, img = sm["sample_id"], sm["group"], sm.get("reference") or [], Path(image_obj.get("path") or "")
        if not img.exists():
            out["samples"].append({"sample_id": sid, "group": group, "error": "missing_image"}); continue
        if len(out["samples"]) >= LOGICAL_BUDGET:
            break
        rec = http_call(sid, img, out["http_log"])
        raw = rec.get("content") or ""
        parsed = extract_parse(raw) if raw else None
        g = guard_facts_response(raw, finish_reason=(rec.get("finish_reason") or "stop"), risk_types=RISK_TYPES) if raw else {
            "status": "parse_failed", "reason": rec.get("error") or "empty_content", "risk_candidates": [], "needs_human_review": True}
        s = {"sample_id": sid, "group": group, "reference": ref, "http_status": rec.get("status"), "attempts": rec.get("attempts"),
             "http_ok": rec.get("ok"), "error": rec.get("error"), "elapsed_ms": rec.get("elapsed_ms"),
             "finish_reason": rec.get("finish_reason"), "raw_chars": len(raw), "usage": rec.get("usage") or {},
             "parse_ok": isinstance(parsed, dict) and bool(parsed), "strict_json": _strict(raw),
             "downgraded_response_format": rec.get("downgraded_response_format", False), "guard": g}
        s.update(summarize(g, ref, group))
        out["samples"].append(s)
        out["dumps"][sid] = {"raw": raw, "parsed": parsed, "guard": g}
        print(f"[{len(out['samples'])}/{len(samples)}] {sid} group={group} http={rec.get('status')} parse={s['parse_ok']} fin={rec.get('finish_reason')} compl={(rec.get('usage') or {}).get('completion_tokens')} ms={rec.get('elapsed_ms')} cands={s['risk_candidates']} human={s['needs_human_review']}", flush=True)
    ok = [s for s in out["samples"] if s.get("http_ok")]
    out["summary"] = {"logical_calls": len(out["samples"]), "http_attempts": len(out["http_log"]), "http_by_status": _count(x.get("status") for x in out["http_log"]),
                      "http_ok": len(ok), "parse_ok": sum(1 for s in out["samples"] if s.get("parse_ok")), "strict_json": sum(1 for s in out["samples"] if s.get("strict_json")),
                      "truncated": sum(1 for s in out["samples"] if s.get("finish_reason") == "length" or (s.get("guard") or {}).get("status") == "truncated"),
                      "completion_max": max([int((s.get("usage") or {}).get("completion_tokens") or 0) for s in ok], default=None),
                      "tokens": {k: sum(int((s.get("usage") or {}).get(k) or 0) for s in ok) for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
                      "elapsed_ms_median": sorted(s.get("elapsed_ms") or 0 for s in out["samples"])[len(out["samples"]) // 2] if out["samples"] else None,
                      "candidates_frames": sum(1 for s in out["samples"] if s.get("risk_candidates")),
                      "normal_frames": sum(1 for s in out["samples"] if s.get("group") == "normal"),
                      "normal_candidate_frames": sum(1 for s in out["samples"] if s.get("group") == "normal" and s.get("risk_candidates")),
                      "positive_frames": sum(1 for s in out["samples"] if s.get("group") == "positive"),
                      "positive_hit_reference": sum(1 for s in out["samples"] if s.get("group") == "positive" and s.get("candidate_hit_reference")),
                      "guard_status_counts": _count((s.get("guard") or {}).get("status") for s in out["samples"]),
                      "needs_human": sum(1 for s in out["samples"] if s.get("needs_human_review"))}
    # GLM B1f guard replay for disagreement (same prompt/frames)
    vs_rows = []
    for s in out["samples"]:
        sid = s["sample_id"]
        g_glm_raw = ((glm_raw.get(sid) or {}).get("raw")) or ""
        g_glm = guard_facts_response(g_glm_raw, finish_reason="stop", risk_types=RISK_TYPES)
        g_ind = s.get("guard") or {}
        try:
            cmp = from_facts_v2(g_glm, g_ind)
            smry = cmp.get("summary") or {}
            slots = [k for k, v in (cmp.get("slots") or {}).items() if isinstance(v, dict) and v.get("status") not in ("agree", "missing")]
        except Exception as exc:  # noqa: BLE001
            smry, slots = {"error": f"{type(exc).__name__}:{exc}"}, []
        vs_rows.append({"sample_id": sid, "group": s["group"], "reference": s["reference"],
                        "glm_candidates": list(g_glm.get("risk_candidates") or []), "independent_candidates": s.get("risk_candidates") or [],
                        "candidate_sets_equal": sorted(g_glm.get("risk_candidates") or []) == sorted(s.get("risk_candidates") or []),
                        "disagreement_summary": smry, "differ_slots_first": slots[:12]})
    out["vs_glm_b1f"] = {"frames": len(vs_rows), "candidate_sets_equal": sum(1 for r in vs_rows if r["candidate_sets_equal"]),
                         "candidate_sets_changed": sum(1 for r in vs_rows if not r["candidate_sets_equal"]),
                         "rows": vs_rows}
    if vs_rows:
        tot = {k: sum(int((r.get("disagreement_summary") or {}).get(k) or 0) for r in vs_rows) for k in ("total_slots", "agree", "differ", "only_a", "only_b", "missing", "unmatched_count")}
        out["vs_glm_b1f"]["totals"] = tot
        out["vs_glm_b1f"]["slot_disagreement_rate"] = round(tot["differ"] / max(1, tot["total_slots"]), 4)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "raw_responses.json").write_text(json.dumps(out["dumps"], ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "http_log.json").write_text(json.dumps(out["http_log"], ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# A4 独立视觉模型 dev probe（Command Code DeepSeek V4.1 Flash）", "",
          f"- 日期：{out['generated_at']}；**严格非盲**：同一组8张dev（4来源标签正例+4用户确认正常）；同 B1f 提示词（{out['prompt_chars']}字/sha {out['prompt_sha256_16']}，与GLM shadow一致={out['prompt_matches_glm_shadow']}）；独立provider/model族（commandcode vs zhipu）。",
          f"- 预算：{out['summary']['logical_calls']}逻辑/{out['summary']['http_attempts']} HTTP；parse {out['summary']['parse_ok']}/{len(out['samples'])}，strict_json {out['summary']['strict_json']}，截断 {out['summary']['truncated']}，completion_max {out['summary']['completion_max']}，tokens {out['summary']['tokens']}，中位 {out['summary']['elapsed_ms_median']}ms。", "",
          "| sample | 组 | 参考 | HTTP | parse | finish | compl | ms | 独立候选 | 命中参考 | guard | human |", "|---|---|---|---|---|---|---:|---:|---|---|---|---|"]
    for s in out["samples"]:
        md.append(f"| {s['sample_id']} | {s['group']} | {','.join(s['reference'])} | {s.get('http_status')} | {'Y' if s.get('parse_ok') else 'N'} | {s.get('finish_reason')} | {(s.get('usage') or {}).get('completion_tokens')} | {s.get('elapsed_ms')} | {','.join(s.get('risk_candidates') or []) or '—'} | {'Y' if s.get('candidate_hit_reference') else 'N'} | {(s.get('guard') or {}).get('status')}/{(s.get('guard') or {}).get('reason')} | {s.get('needs_human_review')} |")
    md += ["", "## 汇总", "", "```json", json.dumps(out["summary"], ensure_ascii=False, indent=2), "```", "",
           "## vs GLM B1f 独立分歧（同提示词/同帧；A4）", "", f"- 候选集合相同帧 {out['vs_glm_b1f']['candidate_sets_equal']}/8，变化帧 {out['vs_glm_b1f']['candidate_sets_changed']}/8；slot 分歧率 {out['vs_glm_b1f'].get('slot_disagreement_rate')}；totals {out['vs_glm_b1f'].get('totals')}", "",
           "| sample | 组 | GLM B1f 候选 | 独立模型候选 | 集合相等 | differ/only_a/only_b/unmatched |", "|---|---|---|---|---|---|"]
    for r in out["vs_glm_b1f"]["rows"]:
        d = r.get("disagreement_summary") or {}
        md.append(f"| {r['sample_id']} | {r['group']} | {','.join(r['glm_candidates']) or '—'} | {','.join(r['independent_candidates']) or '—'} | {'是' if r['candidate_sets_equal'] else '否'} | {d.get('differ')}/{d.get('only_a')}/{d.get('only_b')}/{d.get('unmatched_count')} |")
    md += ["", "## 边界", "- 方向性shadow：仅8张非盲dev；非验收/非准确率；正例参考是来源标签待用户确认（非金标），normal是用户确认正常；不改变默认配置/不碰blind_v1；独立模型只产生候选，经guard/gateway仍human/reentry、永不直接confirmed。",
           "- 独立provider/model族满足A4的异源条件（provider=commandcode vs zhipu，模型DeepSeek vs GLM，独立凭据）；但不是生产信任声明；需更大dev/最终blind独立评估。", "- 原始响应/HTTP日志在 work 目录，Key未写入。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT), "summary", json.dumps(out["summary"], ensure_ascii=False)[:800])


def _count(values):
    d = {}
    for v in values:
        k = str(v)
        d[k] = d.get(k, 0) + 1
    return d


def _strict(raw):
    try:
        json.loads(raw)
        return True
    except Exception:
        return False


if __name__ == "__main__":
    main()
