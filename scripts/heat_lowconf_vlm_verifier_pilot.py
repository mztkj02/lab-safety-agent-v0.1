#!/usr/bin/env python3
"""Low-confidence heat candidate -> independent VLM crop verification pilot (Command Code, non-blind dev).

Candidates: YOLO-World v2 large, heat prompts H4, conf>=0.05, cross-class NMS IoU0.5 on 43 A3 heat-numeric dev images.
Crops expanded 30% each side; VLM (deepseek/deepseek-v4.1-flash) sees crop only (no detector class hint).
Pilot ONLY; post-hoc dev; no default change; no blind; not acceptance.
"""
from __future__ import annotations
import base64, csv, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path
from datetime import datetime, timezone
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]; F = ROOT / "reports/fusion"; WORK = F / "heat_lowconf_vlm_verifier_work"
MODEL = "deepseek/deepseek-v4.1-flash"; URL = "https://api.commandcode.ai/provider/v1/chat/completions"
HEAT_PROMPTS = ["alcohol lamp", "alcohol burner", "spirit lamp", "burner", "hot plate", "heating mantle", "heating plate", "water bath", "bunsen burner", "flame"]
PROMPT = """你只看这一张裁切图，独立判断画面里是否**直接可见真实热源**（例如明火、点燃的酒精灯/本生灯、电热板、加热套/加热包、电炉、水浴锅等正在提供热量的装置）。只根据图中可见证据；设备外观/形状像不等于正在加热；不要凭常识补全。若画面里看不到、看不清、或只能猜测，就选 unclear；明确没有热源选 false。只输出紧凑JSON：{"heat_source_visible": true|false|"unclear", "heat_type": "简短中英文", "evidence_visible": "≤30字，看到什么/在哪", "confidence": 0.0~1.0}"""
TZ = timezone.utc


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3]); inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def call_vlm(crop: Path, key: str):
    mime = "image/jpeg" if crop.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    b64 = base64.b64encode(crop.read_bytes()).decode("ascii")
    payload = {"model": MODEL, "temperature": 0, "response_format": {"type": "json_object"}, "messages": [{"role": "user", "content": [{"type": "text", "text": PROMPT}, {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}]}
    req = urllib.request.Request(URL, data=json.dumps(payload).encode("utf-8"), method="POST", headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "python-requests/2.34.2"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    t0 = time.time(); err = None
    for attempt in range(2):
        try:
            with opener.open(req, timeout=180) as r:
                data = json.loads(r.read().decode("utf-8"))
            ch = (data.get("choices") or [{}])[0]; txt = ((ch.get("message") or {}).get("content") or "").strip()
            try: parsed = json.loads(txt)
            except Exception: parsed = None
            return {"ok": True, "status": 200, "raw": txt, "parsed": parsed, "finish_reason": ch.get("finish_reason"), "usage": data.get("usage") or {}, "elapsed_ms": int((time.time() - t0) * 1000), "error": None}
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:200]}"
            if e.code == 400 and "response_format" in payload: payload.pop("response_format", None); continue
            break
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:160]}"; break
    return {"ok": False, "raw": "", "parsed": None, "elapsed_ms": int((time.time() - t0) * 1000), "error": err}


def main():
    key = os.environ.get("COMMANDCODE_API_KEY", ""); assert key, "KEY missing"
    from ultralytics import YOLOWorld
    rows = [r for r in csv.DictReader((F / "a3_labeling_filled.csv").open(encoding="utf-8-sig")) if (r.get("heat_source_count_gt") or "").isdigit()]; assert len(rows) == 43
    m = YOLOWorld(r"D:\XHHinfo\tmp\yolov8l-worldv2.pt"); m.set_classes(HEAT_PROMPTS); names = {int(k): v for k, v in m.names.items()}
    WORK.mkdir(parents=True, exist_ok=True); crops_dir = WORK / "crops"; crops_dir.mkdir(exist_ok=True)
    cands = []
    for r in rows:
        p = ROOT / r["image_path"]; im = Image.open(p).convert("RGB"); W, H = im.size
        res = m.predict(str(p), conf=0.01, imgsz=640, device="cpu", verbose=False)[0]; dets = []
        if res.boxes is not None:
            for c, cf, xy in zip(res.boxes.cls.tolist(), res.boxes.conf.tolist(), res.boxes.xyxy.tolist()):
                dets.append({"cls": names[int(c)], "conf": round(float(cf), 4), "xyxy": [round(float(x), 1) for x in xy]})
        dets.sort(key=lambda z: -z["conf"]); keep = []
        for d in dets:
            if all(iou(d["xyxy"], k["xyxy"]) < 0.5 for k in keep): keep.append(d)
        for d in keep:
            if d["conf"] < 0.05: continue
            x1, y1, x2, y2 = d["xyxy"]; w = x2 - x1; h = y2 - y1; mx = max(4, int(0.30 * w)); my = max(4, int(0.30 * h))
            bx = [max(0, int(x1 - mx)), max(0, int(y1 - my)), min(W, int(x2 + mx)), min(H, int(y2 + my))]
            cid = f"{r['contact_index'].replace('#', 'c')}_b{len([c for c in cands if c['contact_index'] == r['contact_index']]) + 1}"
            cp = crops_dir / f"{cid}.jpg"; im.crop(tuple(bx)).save(cp, quality=92)
            cands.append({"candidate_id": cid, "contact_index": r["contact_index"], "image": p.name, "candidate_cls": d["cls"], "candidate_conf": d["conf"], "det_xyxy": d["xyxy"], "crop_box_xyxy": bx, "crop_size": [bx[2] - bx[0], bx[3] - bx[1]], "crop_path": str(cp.relative_to(ROOT)), "gt_heat_count": int(r["heat_source_count_gt"]), "is_zero_heat_image": int(r["heat_source_count_gt"]) == 0, "active_heat_visible": r.get("active_heat_visible", "")})
    assert len(cands) == 11, len(cands)
    out = {"schema": "heat-lowconf-vlm-verifier-pilot-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "task": "round719 low-conf heat candidate -> independent VLM crop verification pilot",
           "scope": "43 A3 heat-numeric realEHS dev images; YW l H4 conf>=0.05 NMS0.5 -> candidates; VLM DeepSeek V4.1 Flash crop-only; post-hoc dev; no default/acceptance/blind.",
           "model": MODEL, "candidate_generation": {"weight": "D:/XHHinfo/tmp/yolov8l-worldv2.pt sha256 276b618c...", "prompts": HEAT_PROMPTS, "conf": 0.05, "nms_iou": 0.5, "candidate_count": len(cands)}, "candidates": [], "summary": {}}
    for c in cands:
        r = call_vlm(ROOT / c["crop_path"], key)
        parsed = r.get("parsed") if isinstance(r.get("parsed"), dict) else {}
        v = parsed.get("heat_source_visible"); vis = "true" if v is True else ("false" if v is False else ("unclear" if isinstance(v, str) and "unclear" in v.lower() else "parse_fail"))
        c.update({"vlm_ok": r["ok"], "vlm_status": r.get("status"), "vlm_finish_reason": r.get("finish_reason"), "vlm_usage": r.get("usage"), "vlm_elapsed_ms": r.get("elapsed_ms"), "vlm_error": r.get("error"), "vlm_raw": r["raw"], "vlm_parsed": r["parsed"], "verdict": vis})
        out["candidates"].append(c); print(c["candidate_id"], c["contact_index"], "gt", c["gt_heat_count"], "cls", c["candidate_cls"], c["candidate_conf"], "vlm", vis, "conf", parsed.get("confidence"), "|", parsed.get("evidence_visible"), "| err", c["vlm_error"], flush=True)
    # evaluate: candidate-level (raw any-hit) per-image
    byimg = {}
    for c in cands: byimg.setdefault(c["contact_index"], []).append(c)
    def eval_keep(pred):
        img_hit = {i: any(pred(c) for c in cs) for i, cs in byimg.items()}
        pos_imgs = {r["contact_index"] for r in rows if int(r["heat_source_count_gt"]) > 0}
        pos_hit = sum(1 for i in pos_imgs if img_hit.get(i, False))
        zero_hit = sum(1 for i, v in img_hit.items() if v and next(x for x in rows if x["contact_index"] == i)["heat_source_count_gt"] == "0")
        return {"pos_images_hit": pos_hit, "pos_images_total": len(pos_imgs), "zero_heat_fp_images": zero_hit}
    out["summary"] = {"candidates": len(cands), "vlm_ok": sum(1 for c in cands if c["vlm_ok"]), "parse_ok": sum(1 for c in cands if isinstance(c.get("vlm_parsed"), dict)), "verdict_counts": {k: sum(1 for c in cands if c["verdict"] == k) for k in ("true", "false", "unclear", "parse_fail")}, "raw_candidate": eval_keep(lambda c: True), "auto_true_only": eval_keep(lambda c: c["verdict"] == "true"), "auto_true_or_unclear_human": eval_keep(lambda c: c["verdict"] in ("true", "unclear")), "tokens": {"prompt": sum(int((c.get("vlm_usage") or {}).get("prompt_tokens") or 0) for c in cands), "completion": sum(int((c.get("vlm_usage") or {}).get("completion_tokens") or 0) for c in cands), "total": sum(int((c.get("vlm_usage") or {}).get("total_tokens") or 0) for c in cands)}, "latency_ms_median": sorted(c["vlm_elapsed_ms"] or 0 for c in cands)[len(cands) // 2]}
    (F / "heat_lowconf_vlm_verifier_pilot.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SUMMARY", json.dumps(out["summary"], ensure_ascii=False), flush=True)
    md = ["# 热源低置信候选 → 独立VLM裁切复核 pilot（Command Code；非盲dev）", "", "- 候选：YW l H4热源prompt conf0.05/跨类NMS0.5 on 43 A3热源数值图 → 11候选框（5正例图覆盖/4零热源图5框误报）。", f"- VLM：`{MODEL}`，只看扩边30%裁切图，不告诉它检测器类别；输出heat_source_visible true/false/unclear+evidence/conf。", "- 仅post-hoc dev pilot，非默认/非验收/无blind；使用dev GT仅用于评价。", "", "## 结果", "```json", json.dumps(out["summary"], ensure_ascii=False, indent=2), "```", "", "## 候选逐条", "| id | # | GT热源 | 零热源图 | 候选类 | 候选conf | VLM verdict | VLM conf | 可见证据 |", "|---|---:|---:|---|---|---:|---|---:|---|"]
    for c in cands:
        pa = c["vlm_parsed"] if isinstance(c["vlm_parsed"], dict) else {}
        md.append(f"| {c['candidate_id']} | {c['contact_index']} | {c['gt_heat_count']} | {'Y' if c['is_zero_heat_image'] else ''} | {c['candidate_cls']} | {c['candidate_conf']} | {c['verdict']} | {pa.get('confidence')} | {str(pa.get('evidence_visible',''))[:60]} |")
    md += ["", "- 边界：VLM可能被框/裁切/清晰度影响；候选生成阈值来自同一dev扫描→post-hoc、不保证独立；候选级/帧级粗评非风险验收；即便有效也仅可作shadow/人审候选，不直接改默认。"]
    (F / "heat_lowconf_vlm_verifier_pilot.md").write_text("\n".join(md) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
