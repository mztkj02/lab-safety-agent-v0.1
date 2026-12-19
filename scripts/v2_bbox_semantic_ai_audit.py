#!/usr/bin/env python3
"""AI pre-audit of V2 container proposals: sample 24 boxes, crop+box, independent VLM semantic check.
NOT human validation / not gold / not acceptance. Command Code deepseek-v4.1-flash; post-hoc dev.
"""
from __future__ import annotations
import base64, json, os, random, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]; F = ROOT / "reports/fusion"; WORK = F / "v2_bbox_semantic_audit_work"
URL = "https://api.commandcode.ai/provider/v1/chat/completions"; MODEL = "deepseek/deepseek-v4.1-flash"
PROMPT = """图中黄色框标出一个候选物体（来自检测器，不告诉你类别）。只看图：黄框内主体是否属于**实验室容器**（试剂瓶/玻璃瓶/塑料瓶/烧杯/烧瓶/试管/量筒/洗瓶/称量瓶等）？若明显不是（例如包装袋、纸箱、风扇、电器、器材台、家具、勺子等）选false；若看不清、框偏、或框内主要不是单一物体难判断选unclear。不要凭周围常识补全。只输出紧凑JSON：{"is_lab_container": true|false|"unclear", "object_type": "简短名称", "evidence_visible": "≤30字，黄框内看到什么", "confidence": 0.0~1.0}"""
TZ = timezone.utc


def call(crop: Path, key: str):
    b64 = base64.b64encode(crop.read_bytes()).decode("ascii"); payload = {"model": MODEL, "temperature": 0, "response_format": {"type": "json_object"}, "messages": [{"role": "user", "content": [{"type": "text", "text": PROMPT}, {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]}]}
    req = urllib.request.Request(URL, data=json.dumps(payload).encode("utf-8"), method="POST", headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "python-requests/2.34.2"})
    op = urllib.request.build_opener(urllib.request.ProxyHandler({})); t0 = time.time(); err = None
    for _ in range(2):
        try:
            with op.open(req, timeout=180) as r: data = json.loads(r.read().decode("utf-8"))
            ch = (data.get("choices") or [{}])[0]; raw = ((ch.get("message") or {}).get("content") or "").strip()
            try: parsed = json.loads(raw)
            except Exception: parsed = None
            return {"ok": True, "raw": raw, "parsed": parsed, "finish_reason": ch.get("finish_reason"), "usage": data.get("usage") or {}, "elapsed_ms": int((time.time() - t0) * 1000), "error": None}
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:200]}"; break
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:160]}"; break
    return {"ok": False, "raw": "", "parsed": None, "elapsed_ms": int((time.time() - t0) * 1000), "error": err}


def main():
    key = os.environ.get("COMMANDCODE_API_KEY", ""); assert key
    d = json.loads((F / "a3_bbox_proposals_v2.json").read_text(encoding="utf-8"))
    all_boxes = []
    for x in d["per_image"]:
        if x["gtC"] is None: continue
        for p in x["proposals"]:
            all_boxes.append({"contact_index": x["contact_index"], "image": x["image"], "gtC": x["gtC"], "box_id": p["box_id"], "xyxy": p["xyxy"], "cls": p["cls"], "conf": p["conf"], "sources": p["sources"]})
    rng = random.Random(20261219); sample = rng.sample(all_boxes, 24); WORK.mkdir(parents=True, exist_ok=True); (WORK / "crops").mkdir(exist_ok=True)
    out = {"schema": "v2-bbox-semantic-ai-preaAudit-v1", "generated_at": datetime.now(TZ).isoformat(timespec="seconds"), "scope": "AI pre-audit only, NOT human validation/gold/acceptance; 24 random V2 proposals from 37 GT images (cond. on predicted boxes); CommandCode deepseek-v4.1-flash crop-only with yellow box, no detector class hint; post-hoc dev.", "model": MODEL, "sample_seed": 20261219, "n_sample": 24, "rows": [], "summary": {}}
    for i, b in enumerate(sample):
        im = Image.open(ROOT / "data/real_ehs_curated" / b["image"]).convert("RGB"); W, H = im.size; x1, y1, x2, y2 = b["xyxy"]; w = x2 - x1; h = y2 - y1; mx = max(3, int(.18 * w)); my = max(3, int(.18 * h)); bx = [max(0, int(x1 - mx)), max(0, int(y1 - my)), min(W, int(x2 + mx)), min(H, int(y2 + my))]
        crop = im.crop(tuple(bx)); dr = ImageDraw.Draw(crop); dr.rectangle([x1 - bx[0], y1 - bx[1], x2 - bx[0], y2 - bx[1]], outline="#ffe100", width=max(3, int(min(crop.size) * .03))); cp = WORK / "crops" / f"s{i+1:02d}_{b['contact_index'].replace('#','c')}_b{b['box_id']}.jpg"; crop.save(cp, quality=92)
        r = call(cp, key); parsed = r.get("parsed") if isinstance(r.get("parsed"), dict) else {}; v = parsed.get("is_lab_container"); verdict = "true" if v is True else ("false" if v is False else ("unclear" if isinstance(v, str) and "unclear" in v.lower() else "parse_fail"))
        row = {**b, "sample_no": i + 1, "crop_path": str(cp.relative_to(ROOT)), "crop_box": bx, "vlm_ok": r["ok"], "vlm_raw": r["raw"], "vlm_parsed": r["parsed"], "vlm_error": r["error"], "verdict": verdict, "vlm_usage": r.get("usage"), "elapsed_ms": r.get("elapsed_ms")}; out["rows"].append(row); print(i + 1, b["contact_index"], "b" + str(b["box_id"]), b["cls"], b["conf"], "gt", b["gtC"], "->", verdict, parsed.get("object_type"), parsed.get("evidence_visible"), "| err", r["error"], flush=True)
    vs = [r["verdict"] for r in out["rows"]]; counts = {k: vs.count(k) for k in ("true", "false", "unclear", "parse_fail")}; t = counts["true"]; f_ = counts["false"]; u = counts["unclear"]
    out["summary"] = {"vlm_ok": sum(1 for r in out["rows"] if r["vlm_ok"]), "parse_ok": sum(1 for r in out["rows"] if isinstance(r.get("vlm_parsed"), dict)), "verdict_counts": counts, "valid_rate_excl_unclear": round(t / (t + f_), 4) if (t + f_) else None, "valid_rate_all": round(t / len(vs), 4), "invalid_rate_excl_unclear": round(f_ / (t + f_), 4) if (t + f_) else None, "tokens": {"prompt": sum(int((r.get("vlm_usage") or {}).get("prompt_tokens") or 0) for r in out["rows"]), "completion": sum(int((r.get("vlm_usage") or {}).get("completion_tokens") or 0) for r in out["rows"]), "total": sum(int((r.get("vlm_usage") or {}).get("total_tokens") or 0) for r in out["rows"])}, "latency_ms_median": sorted(r["elapsed_ms"] or 0 for r in out["rows"])[len(out["rows"]) // 2], "ai_valid>=80%_excl_unclear": (t / (t + f_) >= .8) if (t + f_) else None}
    (F / "v2_bbox_semantic_ai_audit.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SUMMARY", json.dumps(out["summary"], ensure_ascii=False), flush=True)
    md = ["# V2 proposal 框语义 AI 预审（非人工金标；24框抽检）", "", "- 从 V2容器proposal池（37GT图170框）固定seed 20261219抽取24框；裁切并画黄框；VLM `deepseek/deepseek-v4.1-flash`只读图判is_lab_container(true/false/unclear)，不告诉检测类别；**AI预审≠人工validity/非验收**；post-hoc dev。", "", "```json", json.dumps(out["summary"], ensure_ascii=False, indent=2), "```", "", "| sample | # | box | V2类/conf | 你标GT | AI verdict | 类型 | 黄框内可见 |", "|---:|---|---|---|---:|---|---|---|"]
    for r in out["rows"]:
        p = r["vlm_parsed"] if isinstance(r["vlm_parsed"], dict) else {}
        md.append(f"| {r['sample_no']} | {r['contact_index']} | {r['box_id']} | {r['cls']}/{r['conf']} | {r['gtC']} | {r['verdict']} | {p.get('object_type','')} | {str(p.get('evidence_visible',''))[:50]} |")
    md += ["", "- 结论：若AI validity≥80% → 只是值得继续做人工确认；仍必须用户确认框才是真对象GT；若不达80%→暂停；AI预审可能被裁切/框偏差影响，非终判。"]
    (F / "v2_bbox_semantic_ai_audit.md").write_text("\n".join(md) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
