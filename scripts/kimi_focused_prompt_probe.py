import base64, csv, json, os, sys
from pathlib import Path
import requests

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(ROOT / "src"))
from focused_review import PROMPTS  # noqa: E402

labels = {r["sample_id"]: r for r in csv.DictReader((ROOT / "reports/risk_parallel/real_ehs_blind_v1_labels.csv").open(encoding="utf-8-sig"))}
out = ROOT / "reports/fusion/kimi_focused_prompt_probe.jsonl"
key = os.environ["KIMI_CODE_API_KEY"]
cases = [
    ("blind_004_nefu_sm_20240914_p03_007", "flammable_near_heat"),
    ("blind_005_nefu_sm_20240914_p03_008", "reagent_management"),
    ("blind_015_nefu_sm_20250929_p06_023", "reagent_management"),
]
with out.open("w", encoding="utf-8") as f:
    for sid, risk in cases:
        path = ROOT / labels[sid]["file_path"]
        b64 = base64.b64encode(path.read_bytes()).decode()
        r = requests.post("https://api.kimi.com/coding/v1/chat/completions", headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
            json={"model": "kimi-for-coding", "messages": [{"role": "user", "content": [
                {"type": "text", "text": PROMPTS[risk]},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}]}],
                "max_tokens": 900, "temperature": 0.6, "reasoning_effort": "none", "stream": False}, timeout=240)
        text = r.json().get("choices", [{}])[0].get("message", {}).get("content", "")
        f.write(json.dumps({"sample_id": sid, "prompt_type": risk, "status_code": r.status_code, "content": text}, ensure_ascii=False) + "\n")
        print(sid, risk, r.status_code, text[:350])
