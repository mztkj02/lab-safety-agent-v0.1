"""r804: ultrafast direct-API container bbox annotator.
用法: python scripts/ultrafast_bbox_r804.py --roster <json> --out <json> [--limit N] [--workers 4]
Roster items: {sample_id, image}; image path relative workspace root.
Calls CommandCode deepseek/deepseek-v4.1-flash-ultrafast (browser UA required) with image resized to <=1024, maps boxes back to original pixels.
Writes incrementally (atomic) to --out. diagnostic only.
"""
from __future__ import annotations
import argparse, base64, io, json, os, re, subprocess, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def get_key():
    k = os.environ.get("COMMANDCODE_API_KEY") or ""
    if not k:
        k = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetEnvironmentVariable('COMMANDCODE_API_KEY','User')"], capture_output=True, text=True).stdout.strip()
    return k


UA = lambda k: {"Authorization": "Bearer " + k, "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}

PROMPT = """You are a precise laboratory object detector. Image size: {w}x{h} (the attached image is {nw}x{nh}; coordinates must be in the ORIGINAL {w}x{h} pixel space, i.e. multiply by {sx:.4f} in x and {sy:.4f} in y).
Box ONLY standalone container vessels: reagent bottles, beakers, flasks, test tubes, graduated cylinders, volumetric flasks, vials, jars. Exclude instruments, condensers, separatory funnels, tubing, racks, hot plates, burners, heating mantles, balances, brushes, food/utensils.
TIGHT whole-vessel boxes (rim/neck to bottom, full width). Tiny test tubes: each individual visible tube gets its own tight narrow box, no merge/skew. Include partially visible vessels at image edges if clearly vessels. Object only if clearly a vessel; blurry/ambiguous -> uncertain only (not boxed).
Output ONLY valid JSON (no markdown):
{{"boxes":[{{"label":"container","xyxy":[x1,y1,x2,y2],"type":"short_type","confidence":0.0}}],"uncertain":[],"notes":""}}"""


def parse_json(txt):
    txt = txt.strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```[a-zA-Z]*\s*", "", txt); txt = re.sub(r"\s*```$", "", txt)
    a = txt.find("{"); b = txt.rfind("}")
    if a < 0 or b < 0:
        raise ValueError("no json braces")
    return json.loads(txt[a:b + 1])


def annotate_one(it, out, key, model="deepseek/deepseek-v4.1-flash-ultrafast"):
    sid = it["sample_id"]; imgp = ROOT / it["image"]
    orig = Image.open(imgp).convert("RGB"); w, h = orig.size
    im = orig.copy(); im.thumbnail((1024, 1024)); nw, nh = im.size
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=85); b64 = base64.b64encode(buf.getvalue()).decode()
    sx = w / nw; sy = h / nh
    prompt = PROMPT.format(w=w, h=h, nw=nw, nh=nh, sx=sx, sy=sy)
    body = {"model": model, "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}]}], "max_tokens": 4000, "temperature": 0.1}
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request("https://api.commandcode.ai/provider/v1/chat/completions", data=json.dumps(body).encode(), headers=UA(key))
            r = json.loads(urllib.request.urlopen(req, timeout=150).read())
            txt = r["choices"][0]["message"].get("content") or ""
            d = parse_json(txt)
            boxes = []
            for bi, b in enumerate(d.get("boxes", [])):
                xy = b.get("xyxy") or b.get("bbox") or []
                if len(xy) != 4: continue
                x1 = max(0, min(w, int(round(float(xy[0]) * sx)))); y1 = max(0, min(h, int(round(float(xy[1]) * sy))))
                x2 = max(0, min(w, int(round(float(xy[2]) * sx)))); y2 = max(0, min(h, int(round(float(xy[3]) * sy))))
                if x2 <= x1 or y2 <= y1: continue
                boxes.append({"box_id": f"{sid}_u{bi:02d}", "label": "container", "xyxy": [x1, y1, x2, y2], "type": str(b.get("type", ""))[:40], "confidence": float(b.get("confidence", 0.5))})
            return {"sample_id": sid, "width": w, "height": h, "boxes": boxes, "uncertain": d.get("uncertain", []), "notes": str(d.get("notes", ""))[:300], "model": r.get("model", model), "attempts": attempt + 1}
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:100]}"
            time.sleep(2 + attempt * 3)
    return {"sample_id": sid, "width": w, "height": h, "boxes": [], "uncertain": [], "notes": "FAILED: " + str(last), "error": str(last)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--roster", required=True); ap.add_argument("--out", required=True); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(); key = get_key(); assert key
    roster = json.loads(Path(a.roster).read_text(encoding="utf-8"))["items"]
    if a.limit: roster = roster[:a.limit]
    outp = Path(a.out); outp.parent.mkdir(parents=True, exist_ok=True)
    done = {}
    if outp.exists():
        try:
            for x in json.loads(outp.read_text(encoding="utf-8")).get("items", []): done[x["sample_id"]] = x
        except Exception: pass
    todo = [x for x in roster if x["sample_id"] not in done]
    print("todo", len(todo), "done_pre", len(done), flush=True); t0 = time.time()
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(annotate_one, it, outp, key): it for it in todo}
        for i, f in enumerate(as_completed(futs)):
            r = f.result(); done[r["sample_id"]] = r
            items = [done[x["sample_id"]] for x in roster if x["sample_id"] in done]
            tmp = outp.with_suffix(".tmp"); tmp.write_text(json.dumps({"schema": "vlm-bbox-ultrafast-r804", "model": "deepseek/deepseek-v4.1-flash-ultrafast (CommandCode direct API)", "not_gold": True, "purpose": "diagnostic_only_not_training", "n": len(items), "items": items}, ensure_ascii=False, indent=2), encoding="utf-8"); os.replace(tmp, outp)
            print(i + 1, r["sample_id"], "boxes", len(r["boxes"]), "ok" if "error" not in r else "FAIL", round(time.time() - t0, 1), flush=True)
    print("DONE", len(done), "sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
