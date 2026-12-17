import csv
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(ROOT / "src"))
from focused_review import PROMPTS, _hit
from llm import OpenAICompatibleVisionLLM

labels = list(csv.DictReader((ROOT / "reports/risk_parallel/real_ehs_probe_labels.csv").open(encoding="utf-8-sig")))
rows = [r for r in labels if r["risk_type"] == "flammable_near_heat"]

def review(row):
    llm = OpenAICompatibleVisionLLM(api_key=os.environ["COMMANDCODE_API_KEY"], base_url="https://api.commandcode.ai/provider/v1", model="deepseek/deepseek-v4.1-flash", timeout=180, max_retries=1, rate_limit_retries=2)
    llm.image_format = "data_uri"
    llm.reasoning_effort = "off"
    try:
        raw = llm.analyze_images(PROMPTS["flammable_near_heat"], [ROOT / row["file_path"]], task="focused_flammable_near_heat")
        error = ""
    except Exception as exc:
        raw = {}
        error = f"{type(exc).__name__}: {exc}"
    return {"sample_id": row["sample_id"], "raw": raw, "hit": _hit("flammable_near_heat", raw), "error": error}

def main():
    results = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(review, row) for row in rows]
        for future in as_completed(futures):
            results.append(future.result())
            print(len(results), flush=True)
    results.sort(key=lambda r: r["sample_id"])
    out = ROOT / "reports/risk_parallel/focused_gate_probe/real_ehs_flammable_results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for row in results:
        print("\n", row["sample_id"], row["hit"], row["error"])
        print(json.dumps(row["raw"], ensure_ascii=False)[:1200])

if __name__ == "__main__":
    main()
