#!/usr/bin/env python3
"""Clean prompt v2 FP-only pilot on 4 user-confirmed normal dev images (independent cheap relay).

Builds clean v2 from B1F + sanitized B1h candidate-basis constraint block (leaked comment removed),
with a self-consistent example. Pre-registered:
- input: ONLY the 4 user-confirmed normal30 frames (commons006/016/021/042); no positive labels needed.
- model: Command Code deepseek/deepseek-v4.1-flash (same independent model as A4 B1f baseline 4/4 candidates).
- primary metric: normal frames with any risk_candidates (should drop from 4/4 baseline).
- continue rule: if normal candidate frames <=1/4 and parse_ok=4/4 -> ask user to confirm positive labels
  before positive test; if >1/4 -> stop, no expansion. No max_tokens sent; 4 logical calls.
Not accuracy/FPR acceptance; no blind_v1; no default/pipeline.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"; SCRIPTS = ROOT / "scripts"
for p in (SRC, SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from prompt_ab_compact_bb_evidence_f_pilot import PROMPT_B1F, RISK_TYPES  # noqa: E402
from facts_v2_guard import guard_facts_response  # noqa: E402
from fact_candidate_gateway import gate_fact_candidates  # noqa: E402

FUS = ROOT / "reports/fusion"
GLM = FUS / "dev_prompt_guard_shadow.json"
B1H_SCRIPT = SCRIPTS / "dev_b1h_candidate_basis_pilot.py"
WORK = FUS / "prompt_clean_v2_normal_fp_pilot_work"
OUT_JSON = FUS / "prompt_clean_v2_normal_fp_pilot.json"
OUT_MD = FUS / "prompt_clean_v2_normal_fp_pilot.md"
BASE_URL = "https://api.commandcode.ai/provider/v1"
MODEL = "deepseek/deepseek-v4.1-flash"
TIMEOUT_S = 180
HTTP_BUDGET = 8
LOGICAL_BUDGET = 4
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
EXAMPLE = ('示例(仅示格式勿照抄):{"inv":['
           '{"id":"o1","region":"bottom_left","category":"container","bb":[0.05,0.55,0.18,0.85],"flags":"liq","label":"illegible","ev":"白色标签字迹模糊,瓶内有液体","conf":0.7},'
           '{"id":"o2","region":"center","category":"heat_source","bb":[0.45,0.5,0.55,0.8],"flags":"heat","ev":"酒精灯明火燃着","conf":0.9},'
           '{"id":"o3","region":"middle_right","category":"paper_textile","bb":[0.65,0.5,0.85,0.8],"flags":"comb","ev":"旁堆纸箱纸板易燃","conf":0.8}],'
           '"cls":{"ppe_missing":"unable_to_check","reagent_management":"candidate_objects:o1","flammable_near_heat":"candidate_objects:o2,o3",'
           '"food_or_drink":"checked_not_found","spill_or_obstruction":"unable_to_check","packaging_damage":"checked_not_found","container_bulging":"checked_not_found"}}')


def build_clean_v2():
    import re
    b1h_text = B1H_SCRIPT.read_text(encoding="utf-8")
    m = re.search(r'_BLOCK = """(.*?)"""', b1h_text, re.S)
    if not m:
        raise SystemExit("B1H _BLOCK anchor missing")
    block_lines = [ln for ln in m.group(1).splitlines() if not ln.lstrip().startswith("# 构造说明")]
    block = "\n".join(block_lines)
    lines = PROMPT_B1F.splitlines()
    hold_idx = [i for i, ln in enumerate(lines) if ln.strip() == "【硬约束】"]
    if len(hold_idx) != 1:
        raise SystemExit("B1F 【硬约束】 anchor not unique")
    i = hold_idx[0]
    lines = lines[:i] + block_lines + lines[i:]
    ex_idx = [j for j, ln in enumerate(lines) if ln.startswith("示例(仅示格式勿照抄):")]
    if len(ex_idx) != 1:
        raise SystemExit("example anchor not unique")
    lines[ex_idx[0]] = EXAMPLE
    prompt = "\n".join(lines) + "\n"
    assert "# 构造说明" not in prompt, "leaked comment still present"
    assert prompt.count("【候选语义依据硬约束") == 1 and prompt.count("示例(仅示格式勿照抄):") == 1
    return prompt, block


def http_call(sid, image_path, prompt, http_log):
    if len(http_log) >= HTTP_BUDGET:
        return {"ok": False, "error": "skipped_http_budget"}
    mime = "image/jpeg" if image_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    payload = {"model": MODEL, "temperature": 0, "response_format": {"type": "json_object"},
               "messages": [{"role": "user", "content": [
                   {"type": "text", "text": prompt},
                   {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}]}
    req = urllib.request.Request(BASE_URL.rstrip("/") + "/chat/completions", data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"Authorization": f"Bearer {os.environ['COMMANDCODE_API_KEY']}", "Content-Type": "application/json",
                                          "User-Agent": "python-requests/2.34.2"})
    t0 = time.time(); rec = {"tag": sid, "attempts": 0, "ok": False, "status": None, "error": None, "sent_max_tokens": False}
    for drop_fmt in (True, False):
        if len(http_log) >= HTTP_BUDGET:
            break
        if not drop_fmt:
            payload.pop("response_format", None); rec["downgraded_response_format"] = True
        rec["attempts"] += 1
        attempt = {"tag": sid, "http_no": rec["attempts"], "status": None, "ok": False}
        try:
            with OPENER.open(req, timeout=TIMEOUT_S) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            ch = (data.get("choices") or [{}])[0]; msg = ch.get("message") or {}
            rec.update({"ok": True, "status": 200, "content": msg.get("content") or "", "finish_reason": ch.get("finish_reason"), "usage": data.get("usage") or {}})
            attempt.update({"status": 200, "ok": True}); http_log.append(attempt)
            rec["elapsed_ms"] = int((time.time() - t0) * 1000); return rec
        except urllib.error.HTTPError as err:
            rec["status"] = err.code; rec["error"] = f"HTTP {err.code}: {err.read().decode('utf-8','ignore')[:240]}"
            attempt.update({"status": err.code, "error": rec["error"]}); http_log.append(attempt)
            if err.code == 400 and drop_fmt:
                continue
            break
        except Exception as exc:  # noqa: BLE001
            rec["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"; attempt["error"] = rec["error"]; http_log.append(attempt); break
    rec["elapsed_ms"] = int((time.time() - t0) * 1000); return rec


def parse_content(raw):
    try:
        return json.loads(raw)
    except Exception:
        return None


def main():
    if not os.environ.get("COMMANDCODE_API_KEY"):
        raise SystemExit("COMMANDCODE_API_KEY missing")
    prompt, block = build_clean_v2()
    glm = json.loads(GLM.read_text(encoding="utf-8"))
    normals = [s for s in glm["samples"] if s.get("group") == "normal"][:4]
    assert len(normals) == 4 and all(s["sample_id"] in {"commons_006", "commons_016", "commons_021", "commons_042"} for s in normals)
    out = {"schema": "prompt-clean-v2-normal-fp-pilot-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "scope": "4 user-confirmed normal30 dev frames only (commons006/016/021/042); clean v2 prompt; Command Code deepseek-v4.1-flash; FP-only preregistered pilot; NOT accuracy/FPR acceptance; no blind; no positive test yet.",
           "prompt_chars": len(prompt), "prompt_sha256_16": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16],
           "prompt_construction": {"base": "PROMPT_B1F + B1H candidate-basis block minus leaked comment + self-consistent 3-object example", "block_chars": len(block), "leaked_comment_present": "# 构造说明" in prompt},
           "backend_masked": {"provider": "commandcode", "base_url": BASE_URL, "model": MODEL, "image_format": "data_uri", "api_key_env": "COMMANDCODE_API_KEY", "key_present": bool(os.environ.get("COMMANDCODE_API_KEY"))},
           "preregistration": {"normal_frames": 4, "baseline_b1f_independent_normal_candidates": "4/4", "continue_if": "normal candidate frames <=1/4 and parse_ok 4/4 -> ask user to confirm positive source labels before positive test", "stop_if": "normal candidates >1/4 -> stop, no expansion", "logical_calls": 4, "http_budget": 8, "sent_max_tokens": False},
           "samples": [], "http_log": [], "dumps": {}, "summary": {}}
    WORK.mkdir(parents=True, exist_ok=True)
    for s in normals:
        sid = s["sample_id"]; img = Path(((s.get("image") or {}).get("path")) or "")
        if not img.exists():
            out["samples"].append({"sample_id": sid, "error": "missing_image"}); continue
        rec = http_call(sid, img, prompt, out["http_log"])
        raw = rec.get("content") or ""; parsed = parse_content(raw) if raw else None
        g = guard_facts_response(raw, finish_reason=(rec.get("finish_reason") or "stop"), risk_types=RISK_TYPES) if raw else {"status": "empty_response", "reason": rec.get("error") or "empty", "risk_candidates": [], "needs_human_review": True}
        gw = gate_fact_candidates(g, cfg={"enabled": True, "sample_id": sid})
        cls = (parsed or {}).get("cls") if isinstance((parsed or {}).get("cls"), dict) else {}
        row = {"sample_id": sid, "group": "normal_user_confirmed", "reference": s.get("reference") or ["normal"],
               "http_status": rec.get("status"), "attempts": rec.get("attempts"), "http_ok": rec.get("ok"), "error": rec.get("error"), "elapsed_ms": rec.get("elapsed_ms"),
               "finish_reason": rec.get("finish_reason"), "usage": rec.get("usage") or {}, "raw_chars": len(raw), "parse_ok": isinstance(parsed, dict), "strict_json": _strict(raw),
               "risk_candidates": list(g.get("risk_candidates") or []), "has_any_candidate": bool(g.get("risk_candidates")),
               "guard_status": g.get("status"), "guard_needs_human": bool(g.get("needs_human_review")), "guard_violations": dict(g.get("violations") or {}),
               "cls_states": {k: str(v).split(":")[0].strip() for k, v in cls.items()},
               "gateway_summary": (gw.get("summary") or {}), "gateway_confirmed_zero": (gw.get("summary") or {}).get("confirmed_findings") == 0 and (gw.get("invariants") or {}).get("confirmed_emitted") is False}
        out["samples"].append(row); out["dumps"][sid] = {"raw": raw, "parsed": parsed, "guard": g}
        print(sid, "http", rec.get("status"), "parse", row["parse_ok"], "fin", rec.get("finish_reason"), "cands", row["risk_candidates"], "guard", g.get("status"), "human", row["guard_needs_human"], flush=True)
    ok = [r for r in out["samples"] if r.get("http_ok")]
    cand_frames = sum(1 for r in out["samples"] if r.get("has_any_candidate"))
    parse_ok = sum(1 for r in out["samples"] if r.get("parse_ok"))
    out["summary"] = {"logical_calls": len(out["samples"]), "http_attempts": len(out["http_log"]), "http_ok": len(ok), "parse_ok": parse_ok, "strict_json": sum(1 for r in out["samples"] if r.get("strict_json")),
                      "truncated": sum(1 for r in out["samples"] if r.get("finish_reason") == "length" or r.get("guard_status") == "truncated"),
                      "completion_max": max([int((r.get("usage") or {}).get("completion_tokens") or 0) for r in out["samples"]], default=None),
                      "tokens": {k: sum(int((r.get("usage") or {}).get(k) or 0) for r in out["samples"]) for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
                      "elapsed_ms_median": sorted(r.get("elapsed_ms") or 0 for r in out["samples"])[len(out["samples"]) // 2] if out["samples"] else None,
                      "normal_frames": len(out["samples"]), "candidate_frames": cand_frames, "candidate_rate": round(cand_frames / max(1, len(out["samples"])), 4),
                      "guard_status_counts": _counts(r.get("guard_status") for r in out["samples"]), "guard_needs_human": sum(1 for r in out["samples"] if r.get("guard_needs_human")),
                      "go_no_go": "continue_to_positive_pending_user_confirmation" if (cand_frames <= 1 and parse_ok == len(out["samples"])) else "stop_no_expansion"}
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "raw_responses.json").write_text(json.dumps(out["dumps"], ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "http_log.json").write_text(json.dumps(out["http_log"], ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# Clean prompt v2 · 4张用户确认正常图 FP-only pilot（独立视觉模型）", "",
          f"- 日期：{out['generated_at']}；**仅4张用户确认正常dev**（commons006/016/021/042）；模型 Command Code `deepseek/deepseek-v4.1-flash`；prompt clean v2 {out['prompt_chars']}字/sha {out['prompt_sha256_16']}（B1f+B1h约束去泄漏注释+自洽示例；leaked_comment_present={out['prompt_construction']['leaked_comment_present']}）；**FP-only预注册pilot，非准确率/FPR验收，未测正例**。",
          f"- 预注册：B1f独立模型基线正常候选4/4；若clean v2正常候选≤1/4且parse 4/4 → 才请你确认正例标签后做正例测试；否则停止不扩。", "",
          "| sample | HTTP | parse | finish | compl | ms | 候选 | cls(候选/checked/unable?) | guard | human |", "|---|---|---|---|---:|---:|---|---|---|---|"]
    for r in out["samples"]:
        states = {k: r["cls_states"].get(k, "") for k in RISK_TYPES}
        st = "/".join(f"{k.split('_')[0]}:{v}" for k, v in states.items() if v)
        md.append(f"| {r['sample_id']} | {r.get('http_status')} | {'Y' if r.get('parse_ok') else 'N'} | {r.get('finish_reason')} | {(r.get('usage') or {}).get('completion_tokens')} | {r.get('elapsed_ms')} | {','.join(r.get('risk_candidates') or []) or '—'} | {st} | {r.get('guard_status')}/{r.get('guard_needs_human')} | {r.get('guard_needs_human')} |")
    md += ["", "## 汇总", "", "```json", json.dumps(out["summary"], ensure_ascii=False, indent=2), "```", "",
           "## 判断/边界", f"- **{out['summary']['go_no_go']}**；本次只有用户确认正常图，没有正例/真阳性测试；即使正常候选降了也不能排除“全都 checked_not_found 的静默漏报”，所以必须先由用户确认4张正例来源标签再做正例验证；若正常候选仍4/4则停止不扩。",
           "- 不碰blind_v1；不接默认/规则/权重；不宣称整体FPR/召回；raw responses在work目录，Key未写入。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT), "summary", json.dumps(out["summary"], ensure_ascii=False))


def _counts(values):
    d = {}
    for v in values:
        k = str(v); d[k] = d.get(k, 0) + 1
    return d


def _strict(raw):
    try:
        json.loads(raw); return True
    except Exception:
        return False


if __name__ == "__main__":
    main()
