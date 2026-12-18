import base64
import csv
import json
import os
import re
from pathlib import Path

import requests

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
manifest = json.loads((ROOT / "reports/fusion/failure_manifest.json").read_text(encoding="utf-8"))
targets = []
for row in manifest["failures"]:
    if row.get("failure_bucket") == "无输入":
        targets.append(row)
assert len(targets) == 3
out = ROOT / "reports/fusion/kimi_no_input_probe.jsonl"
key = os.environ.get("KIMI_CODE_API_KEY")
assert key
prompt = ("你是复核员。只根据这张实验室照片图内可见证据，检查五类风险："
          "flammable_near_heat（热源附近可燃物）、reagent_management（试剂标签/存放）、"
          "spill_or_obstruction（通道障碍/地面洒漏）、ppe_missing、food_or_drink。"
          "每个风险给 status=confirmed（图内明确可见）、uncertain（只有部分线索）或 no。"
          "只输出 JSON：{\"risks\":[{\"risk_type\":\"...\",\"status\":\"confirmed|uncertain|no\",\"evidence\":\"图内证据\",\"confidence\":0.0}]}。没有可见风险就给空数组。")
with out.open("w", encoding="utf-8") as f:
    labels = {r["sample_id"]: r for r in csv.DictReader(
        (ROOT / "reports/risk_parallel/real_ehs_blind_v1_labels.csv").open(encoding="utf-8-sig"))}
    for row in targets:
        # row structure path fields vary; use saved report to locate image by sample_id from blind labels? fallback to manifest fields
        sid = row.get("sample_id")
        img = (ROOT / labels[sid]["file_path"]) if sid in labels else None
        if img is not None and not img.is_file():
            img = None
        for k in ("image_path", "input_path", "input_image", "file_path", "source_image_path"):
            if row.get(k):
                p = ROOT / str(row[k]); img = p if p.exists() else None
                if img: break
        if img is None:
            # saved report path likely contains image path; search manifest raw text
            pass
        raw = json.dumps(row, ensure_ascii=False)
        # find any existing image path in row fields not known
        for m in re.findall(r'[A-Za-z]:[^"\s]+\.(?:jpe?g|png|webp)', raw):
            p = Path(m)
            if p.exists(): img = p; break
        if img is None:
            print("no image for", sid, list(row)[:20]); continue
        b64 = base64.b64encode(img.read_bytes()).decode("ascii")
        r = requests.post("https://api.kimi.com/coding/v1/chat/completions",
                          headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
                          json={"model": "kimi-for-coding", "messages": [{"role": "user", "content": [
                              {"type": "text", "text": prompt},
                              {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}]}],
                                "max_tokens": 700, "temperature": 0.6, "reasoning_effort": "none", "stream": False}, timeout=240)
        text = r.json().get("choices", [{}])[0].get("message", {}).get("content", "")
        f.write(json.dumps({"sample_id": sid, "gt": row.get("ground_truth"),
                            "image": str(img), "status_code": r.status_code, "content": text}, ensure_ascii=False) + "\n")
        print(sid, r.status_code, text[:300])
