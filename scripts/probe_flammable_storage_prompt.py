import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(ROOT / "src"))
from llm import OpenAICompatibleVisionLLM

PROMPT = "只检查图中加热设备（加热板、烘箱、干燥箱、加热套等）的表面或紧贴位置是否放有纸张、滤纸、纸巾、纸盒、泡沫等可燃物。只看是否放置，不管设备是否点亮，也不判断距离。只输出 JSON：{\"heating_equipment\":true/false,\"combustible_on_equipment\":true/false,\"items\":[{\"item\":\"滤纸\",\"is_combustible\":true/false,\"on_or_touching_equipment\":true/false,\"evidence\":\"\"}]}。"
NAMES = ["ehs_004_nefu_20240914_p03_006", "ehs_008_nefu_20240914_p04_012", "ehs_020_nefu_20250708_p04_011", "ehs_028_nefu_20250929_p03_003"]

def review(name):
    llm = OpenAICompatibleVisionLLM(api_key=os.environ["COMMANDCODE_API_KEY"], base_url="https://api.commandcode.ai/provider/v1", model="deepseek/deepseek-v4.1-flash", timeout=180, max_retries=1, rate_limit_retries=2)
    llm.image_format = "data_uri"
    llm.reasoning_effort = "off"
    image = ROOT / f"data/real_ehs_curated/{name}.jpeg"
    try:
        raw = llm.analyze_images(PROMPT, [image], task="focused_flammable_storage")
        error = ""
    except Exception as exc:
        raw = {}
        error = f"{type(exc).__name__}: {exc}"
    return {"sample_id": name, "raw": raw, "error": error}

def main():
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(review, name) for name in NAMES]
        for future in as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda r: r["sample_id"])
    out = ROOT / "reports/risk_parallel/focused_gate_probe/real_ehs_flammable_storage_results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for row in results:
        print("\n", row["sample_id"], row["error"])
        print(json.dumps(row["raw"], ensure_ascii=False))

if __name__ == "__main__":
    main()
