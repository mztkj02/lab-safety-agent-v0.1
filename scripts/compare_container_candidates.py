from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from focused_review import PROMPTS  # noqa: E402
from llm import OpenAICompatibleVisionLLM  # noqa: E402

SUGGESTIONS = ROOT / "reports" / "safety_test" / "kimi_container26_suggestions.json"
OUT = ROOT / "reports" / "safety_test" / "container_risk_candidates_ds_review.json"
RISK_TYPES = tuple(PROMPTS)


def review(index: str, file: str, risk_type: str) -> dict:
    llm = OpenAICompatibleVisionLLM(api_key=os.environ["COMMANDCODE_API_KEY"], base_url="https://api.commandcode.ai/provider/v1", model="deepseek/deepseek-v4.1-flash", timeout=180, max_retries=1, rate_limit_retries=2)
    llm.image_format = "data_uri"
    llm.reasoning_effort = "off"
    try:
        answer = llm.analyze_images(PROMPTS[risk_type], [ROOT / file], task=f"focused_{risk_type}")
        error = ""
    except Exception as exc:
        answer = {}
        error = f"{type(exc).__name__}: {exc}"
    return {"index": index, "file": file, "risk_type": risk_type, "answer": answer, "error": error}


def main() -> int:
    rows = json.loads(SUGGESTIONS.read_text(encoding="utf-8"))["results"]
    selected = [r for r in rows if r["answer"].get("label") == "risk"]
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(review, r["index"], r["file"], risk_type) for r in selected for risk_type in RISK_TYPES]
        for idx, future in enumerate(as_completed(futures), 1):
            results.append(future.result())
            if idx % 20 == 0:
                print(idx, len(futures), flush=True)
    results.sort(key=lambda r: (r["index"], r["risk_type"]))
    OUT.write_text(json.dumps({"results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    raise SystemExit(main())
