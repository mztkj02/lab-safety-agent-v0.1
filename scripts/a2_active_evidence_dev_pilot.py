#!/usr/bin/env python3
"""A2 real active-evidence mini pilot (non-blind dev, cheap relay vision, zero default changes).

For 2 bound candidate objects from the A4 independent guard, runs active_evidence.run_active_evidence
with a real LLM callback that crops the requested pixel bbox from the original non-blind dev image
and asks Command Code `deepseek/deepseek-v4.1-flash` for structured visible facts (JSON).
No evaluator/rule writeback yet (facts-only observation); budget 1 request/1 call per case.
"""
from __future__ import annotations

import base64
import copy
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for p in (SRC, SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from active_evidence import run_active_evidence, QUESTIONS  # noqa: E402

FUS = ROOT / "reports/fusion"
A4 = FUS / "a4_independent_vision_dev_probe.json"
GLM = FUS / "dev_prompt_guard_shadow.json"
OUT_JSON = FUS / "a2_active_evidence_dev_pilot.json"
OUT_MD = FUS / "a2_active_evidence_dev_pilot.md"
BASE_URL = "https://api.commandcode.ai/provider/v1"
MODEL = "deepseek/deepseek-v4.1-flash"
TIMEOUT_S = 120
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

CASES = [
    {"sample_id": "commons_016", "risk_type": "reagent_management", "object_id": "o2"},
    {"sample_id": "ehs_044_bucea_2025_p06_022", "risk_type": "spill_or_obstruction", "object_id": "o1"},
]
DEFAULT_FACT_SCHEMA = (
    '{"facts": {"visible_evidence": "裁剪图里实际看到的", "confidence": 0.0到1.0}, "observed": true|false|"unknown"}'
)
FACT_SCHEMAS = {
    "reagent_management": (
        '{"facts": {"label_status": "present|missing|illegible|back_or_occluded|unknown", '
        '"label_text": "可读标签文字或空", "visible_evidence": "裁剪图里实际看到的", "confidence": 0.0到1.0}, '
        '"observed": true|false|"unknown"}'
    ),
    "spill_or_obstruction": (
        '{"facts": {"liquid_or_spill_visible": true|false|"unknown", "obstruction_visible": true|false|"unknown", '
        '"blocks_path": true|false|"unknown", "visible_evidence": "裁剪图里实际看到的", "confidence": 0.0到1.0}, '
        '"observed": true|false|"unknown"}'
    ),
}


def parse_relay_content(raw: str):
    """Parse a fenced/raw JSON object from relay content; return mapping only if facts/observed exists."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if text.startswith("```"):
        text = (text.split("\n", 1)[1] if "\n" in text else text).rsplit("```", 1)[0].strip()
    try:
        parsed = json.loads(text)
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) and ("facts" in parsed or "observed" in parsed) else None


def relay_json(prompt: str, crop: Image.Image):
    """Send one crop image + prompt to relay; return (raw_content, finish_reason, usage, elapsed_ms, error)."""
    if not os.environ.get("COMMANDCODE_API_KEY"):
        return "", None, {}, 0, "missing_COMMANDCODE_API_KEY"
    # encode crop as PNG data URI
    import io
    buf = io.BytesIO(); crop.convert("RGB").save(buf, format="PNG")
    import base64 as _b64
    b64 = _b64.b64encode(buf.getvalue()).decode("ascii")
    payload = {"model": MODEL, "temperature": 0,
               "messages": [{"role": "user", "content": [
                   {"type": "text", "text": prompt},
                   {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]}]}
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE_URL.rstrip("/") + "/chat/completions", data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {os.environ['COMMANDCODE_API_KEY']}",
                                          "User-Agent": "python-requests/2.34.2"})
    t0 = time.time()
    try:
        with OPENER.open(req, timeout=TIMEOUT_S) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        ch = (data.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        return msg.get("content") or "", ch.get("finish_reason"), data.get("usage") or {}, int((time.time() - t0) * 1000), None
    except urllib.error.HTTPError as err:
        return "", None, {}, int((time.time() - t0) * 1000), f"HTTP {err.code}: {err.read().decode('utf-8','ignore')[:200]}"
    except Exception as exc:  # noqa: BLE001
        return "", None, {}, int((time.time() - t0) * 1000), f"{type(exc).__name__}: {str(exc)[:200]}"


def main():
    a4 = json.loads(A4.read_text(encoding="utf-8"))
    glm = json.loads(GLM.read_text(encoding="utf-8"))
    glmmap = {s["sample_id"]: s for s in glm["samples"]}
    a4map = {s["sample_id"]: s for s in a4["samples"]}
    out = {"schema": "a2-real-active-evidence-dev-pilot-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "scope": "2 non-blind dev bound candidate objects; real relay vision (Command Code deepseek-v4.1-flash) on crop; facts-only observation, evaluator=None => findings unchanged; NOT accuracy/acceptance; budget 1 req/1 call per case.",
           "backend_masked": {"provider": "commandcode", "base_url": BASE_URL, "model": MODEL, "api_key_env": "COMMANDCODE_API_KEY", "key_present": bool(os.environ.get("COMMANDCODE_API_KEY"))},
           "cases": [], "blocks": []}
    for case in CASES:
        sid, rt, oid = case["sample_id"], case["risk_type"], case["object_id"]
        a4s = a4map.get(sid) or {}; g = a4s.get("guard") or {}
        inv = {str(o.get("id")): o for o in g.get("inventory") or [] if isinstance(o, dict)}
        o = inv.get(oid)
        gs = glmmap.get(sid) or {}; image_path = Path(((gs.get("image") or {}).get("path")) or "")
        if o is None or not image_path.exists():
            out["blocks"].append({"case": case, "reason": "missing_object_or_image"}); continue
        with Image.open(image_path) as im0:
            im = im0.convert("RGB"); w, h = im.size
        bb = o.get("bb")
        if not (isinstance(bb, list) and len(bb) == 4 and all(isinstance(v, (int, float)) for v in bb)):
            out["blocks"].append({"case": case, "reason": "invalid_object_bb"}); continue
        x1, y1, x2, y2 = [float(v) for v in bb]
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            out["blocks"].append({"case": case, "reason": "object_bb_out_of_bounds"}); continue
        box = [int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h)]
        if box[2] - box[0] < 2 or box[3] - box[1] < 2:
            out["blocks"].append({"case": case, "reason": "crop_too_small"}); continue
        # Build an uncertain finding carrying the candidate bbox so A2 triggers (status=uncertain + evidence boundary).
        finding = {"risk_type": rt, "rule_id": "RR-REAGENT-LABEL-001" if rt == "reagent_management" else "RR-SPILL-OBSTRUCT-001",
                   "status": "uncertain", "severity": "uncertain", "confidence": 0.4,
                   "evidence": str(o.get("evidence") or ""), "uncertainty": "独立视觉仅给出候选/线索，需裁剪复核后确认可见事实",
                   "bbox": box, "instance_id": oid, "location": "unknown", "source_image": sid,
                   "needs_human_review": True, "evidence_caveat": "uncertain_visual_candidate"}
        question = str(QUESTIONS.get(rt) or "只看裁剪图：框内目标是否清晰可见？看不清答 unknown。")
        fact_schema = FACT_SCHEMAS.get(rt, DEFAULT_FACT_SCHEMA)
        prompt = (question + "\n只返回严格 JSON（无 markdown），必须含对应 risk_type 的 facts 字段，不要套用其它风险类型字段：\n" + fact_schema + "\n"
                  "规则：看不清/不在裁剪图内必须答 unknown；不要猜图外；不要输出风险结论/Rule/confirmed；"
                  "spill_or_obstruction 只描述裁剪图里看到液体/洒漏或障碍物、是否挡住通道（看不清答 unknown），不输出 label_status。")
        crop_holder = {"crop": im.crop(tuple(box))}
        state = {"raw": "", "finish": None, "usage": {}, "ms": 0, "error": None}
        def llm(req):
            raw, finish, usage, ms, error = relay_json(prompt, crop_holder["crop"])
            state.update({"raw": raw, "finish": finish, "usage": usage, "ms": ms, "error": error})
            if error:
                raise RuntimeError(error)
            # Return parsed mapping WITH usage so active_evidence budget accounts real API tokens.
            parsed = parse_relay_content(raw)
            if isinstance(parsed, dict):
                parsed["usage"] = usage if isinstance(usage, dict) else {}
                return parsed
            return raw
        cfg = {"enabled": True, "max_requests": 1, "max_calls": 1, "max_tokens": 5000, "timeout_s": TIMEOUT_S + 5,
               "max_retries_per_request": 0, "sample_id": sid, "image_size": [w, h], "risk_types": [rt]}
        t0 = time.time()
        res = run_active_evidence([finding], image={"width": w, "height": h}, llm=llm, cfg=cfg)
        c = {"case": case, "image_path": str(image_path), "image_size": [w, h], "bbox_pixel": box,
             "crop_size": [box[2] - box[0], box[3] - box[1]], "a4_claimed_label": o.get("label"), "a4_claimed_evidence": o.get("evidence"),
             "question": prompt, "elapsed_total_ms": int((time.time() - t0) * 1000),
             "llm_raw_chars": len(state["raw"]), "llm_finish_reason": state["finish"], "llm_usage": state["usage"], "llm_elapsed_ms": state["ms"], "llm_error": state["error"],
             "run": {"mode": res.get("mode"), "changed": res.get("changed"), "budget": res.get("budget"),
                     "patches": res.get("patches"), "facts_patch": res.get("facts_patch"), "results": res.get("results"),
                     "plan_requests": len(res.get("requests") or []), "plan_skipped": len((res.get("plan") or {}).get("skipped") or []),
                     "audit_events": [a.get("event") for a in res.get("audit") or []]}}
        out["cases"].append(c)
        _write(out, a4map, glmmap)  # incremental writes after each case
        print(sid, rt, oid, 'bbox', box, 'result', [(r.get("status"), r.get("reason_code"), r.get("reentry")) for r in (res.get("results") or [])], 'patches', json.dumps(res.get("patches"), ensure_ascii=False)[:500], flush=True)
    out["summary"] = {"cases": len(out["cases"]), "executed_cases": sum(1 for c in out["cases"] if c["run"]["mode"] == "executed"),
                      "with_facts_patch": sum(1 for c in out["cases"] if c["run"]["facts_patch"]),
                      "errors": [c["llm_error"] for c in out["cases"] if c.get("llm_error")],
                      "total_tokens": sum(int((c.get("llm_usage") or {}).get("total_tokens") or 0) for c in out["cases"]),
                      "elapsed_ms": [c.get("elapsed_total_ms") for c in out["cases"]]}
    _write(out, a4map, glmmap)


def _write(out, a4map, glmmap):
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# A2 主动取证真实小试验（2个非盲dev crop，Command Code DeepSeek V4.1 Flash）", "",
          f"- 日期：{out['generated_at']}；**非盲dev**，2个A4独立guard的候选对象裁图；真实relay模型只看裁图→约定JSON；A2硬预算1请求/1调用每case；`evaluator=None`（只观察facts，不改finding）；**不是准确率/验收、不碰blind_v1**。", ""]
    for c in out["cases"]:
        md += [f"## {c['case']['sample_id']} / {c['case']['risk_type']} / {c['case']['object_id']}", "",
               f"- bbox_px={c['bbox_pixel']} crop={c['crop_size'][0]}x{c['crop_size'][1]}；A4原claim label={c.get('a4_claimed_label')} evidence={c.get('a4_claimed_evidence')}；HTTP/llm_error={c.get('llm_error')} finish={c.get('llm_finish_reason')} usage={c.get('llm_usage')} llm_ms={c.get('llm_elapsed_ms')}", "",
               f"- run.mode={c['run']['mode']} changed={c['run']['changed']} plan_requests={c['run']['plan_requests']} plan_skipped={c['run']['plan_skipped']} results={json.dumps(c['run']['results'], ensure_ascii=False)[:1000]}", "",
               f"- facts_patch={json.dumps(c['run']['facts_patch'], ensure_ascii=False)[:1600]}", ""]
    md += ["## 汇总", "", "```json", json.dumps(out.get("summary") or {}, ensure_ascii=False, indent=2), "```", "",
           "## 边界/未做", "- 只验A2真实crop→relay→facts链路与预算；未接 evaluator/规则回灌（不宣称finding改变/收益）；无GT；样本2个；不改默认/权重/规则；不碰blind。",
           "- LLM prompt要求只输出可读可见事实，不允许直接结论/confirmed；返回的facts由active_evidence解析器校验，非字符串/非法→failure。"]
    if out.get("blocks"):
        md += ["", "## 阻塞"] + [f"- {b}" for b in out["blocks"]]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
