import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(ROOT / "src"))
from focused_review import PROMPTS, _hit
from llm import OpenAICompatibleVisionLLM

NAMES = ["flammable_04", "flammable_05", "flammable_06", "flammable_neg_01", "flammable_neg_02", "flammable_neg_03"]

def review(name):
    llm = OpenAICompatibleVisionLLM(api_key=os.environ["COMMANDCODE_API_KEY"], base_url="https://api.commandcode.ai/provider/v1", model="deepseek/deepseek-v4.1-flash", timeout=180, max_retries=1, rate_limit_retries=2)
    llm.image_format = "data_uri"
    llm.reasoning_effort = "off"
    image = ROOT / f"data/synthetic_risk_round2/{name}.png"
    try:
        raw = llm.analyze_images(PROMPTS["flammable_near_heat"], [image], task="focused_flammable_near_heat")
        error = ""
    except Exception as exc:
        raw = {}
        error = f"{type(exc).__name__}: {exc}"
    relaxed = False
    for pair in (raw.get("pairs") or []):
        if not isinstance(pair, dict):
            continue
        base = (raw.get("has_heat_source") is True and raw.get("has_combustible_near_heat") is True and pair.get("heat_active") is True and pair.get("is_combustible") is True and pair.get("same_surface") is True and pair.get("protective_barrier") is False and isinstance(pair.get("distance_cm"), (int, float)) and 0 <= pair["distance_cm"] <= 50 and pair.get("confidence", 0) >= 0.7)
        if base and (pair.get("distance_verified") is True or pair.get("confidence", 0) >= 0.85):
            relaxed = True
    return {"sample_id": name, "raw": raw, "strict_hit": _hit("flammable_near_heat", raw), "relaxed_hit": relaxed, "error": error}

def main():
    results = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(review, name) for name in NAMES]
        for future in as_completed(futures):
            results.append(future.result())
            print(len(results), flush=True)
    results.sort(key=lambda r: r["sample_id"])
    out = ROOT / "reports/risk_parallel/focused_gate_probe/flammable_new6_results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for row in results:
        print(row["sample_id"], "strict", row["strict_hit"], "relaxed", row["relaxed_hit"], row["error"])

if __name__ == "__main__":
    main()
