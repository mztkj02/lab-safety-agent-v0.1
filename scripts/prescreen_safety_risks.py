from __future__ import annotations

import json
import os
import sys
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from focused_review import PROMPTS  # noqa: E402
from llm import OpenAICompatibleVisionLLM  # noqa: E402

RISK_TYPES = ("packaging_damage", "container_bulging")


def review(index: int, row: dict, risk_type: str) -> dict:
    llm = OpenAICompatibleVisionLLM(
        api_key=os.environ["COMMANDCODE_API_KEY"],
        base_url="https://api.commandcode.ai/provider/v1",
        model="deepseek/deepseek-v4.1-flash",
        timeout=180,
        max_retries=1,
        rate_limit_retries=2,
    )
    llm.image_format = "data_uri"
    llm.reasoning_effort = "off"
    try:
        answer = llm.analyze_images(PROMPTS[risk_type], [ROOT / row["file"]], task=f"focused_{risk_type}")
        error = ""
    except Exception as exc:
        answer = {}
        error = f"{type(exc).__name__}: {exc}"
    return {"index": index, "file": row["file"], "risk_type": risk_type, "answer": answer, "error": error}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", type=Path, default=ROOT / "reports" / "safety_test" / "review_queue_source60.json")
    parser.add_argument("--out", type=Path, default=ROOT / "reports" / "safety_test" / "prescreen_results.json")
    args = parser.parse_args()
    rows = json.loads(args.queue.read_text(encoding="utf-8"))["candidates"]
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(review, i, row, risk_type) for i, row in enumerate(rows, 1) for risk_type in RISK_TYPES]
        for idx, future in enumerate(as_completed(futures), 1):
            results.append(future.result())
            if idx % 20 == 0:
                print(idx, len(futures), flush=True)
    results.sort(key=lambda row: (row["index"], row["risk_type"]))
    args.out.write_text(json.dumps({"results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    hits = []
    for row in results:
        answer = row.get("answer") or {}
        key = "has_packaging_damage" if row["risk_type"] == "packaging_damage" else "has_container_bulging"
        if answer.get(key) is True:
            hits.append(row)
    print(json.dumps({"calls": len(results), "hits": len(hits), "out": str(args.out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
