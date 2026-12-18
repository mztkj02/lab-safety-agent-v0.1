from __future__ import annotations

import csv
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from llm import OpenAICompatibleVisionLLM  # noqa: E402

OUT = ROOT / "reports" / "risk_parallel" / "focused_ds_full_v4"
PROMPTS = {
    "ppe_missing": "检查图中做实验的人是否戴手套、护目镜、实验服。护目镜必须覆盖眼睛；推到额头、挂在脖子上、拿在手里都不算。只输出 JSON：{\"people\":[{\"gloves\":true/false/null,\"goggles\":true/false/null,\"coat\":true/false/null,\"evidence\":\"\"}]}。",
    "flammable_near_heat": "检查图中热源（加热板、加热套、本生灯、酒精灯等）周围是否有纸巾、纸盒、纸张、塑料瓶、塑料量筒、洗瓶等可燃物。只输出 JSON：{\"has_heat_source\":true/false,\"has_combustible_near_heat\":true/false,\"items\":[],\"evidence\":\"\"}。",
    "food_or_drink": "检查实验台或实验区内是否有食物、饮料、水杯、餐盒等。只输出 JSON：{\"has_food_or_drink\":true/false,\"items\":[],\"evidence\":\"\"}。",
    "reagent_management": "检查图中试剂容器的标签是否缺失、脱落或无法辨认。只输出 JSON：{\"has_label_issue\":true/false,\"containers\":[{\"label_status\":\"missing|illegible|present|unknown\",\"evidence\":\"\"}],\"evidence\":\"\"}。",
    "spill_or_obstruction": "检查图中通道、过道、门口是否有纸箱、塑料筐、推车等障碍物阻塞，或地面是否有明显液体洒漏。只输出 JSON：{\"has_spill_or_obstruction\":true/false,\"kind\":\"spill|obstruction|none\",\"evidence\":\"\"}。",
}


def review(sample_id: str, rel: str, risk_type: str, prompt: str) -> dict:
    llm = OpenAICompatibleVisionLLM(
        api_key=os.environ["COMMANDCODE_API_KEY"],
        base_url="https://api.commandcode.ai/provider/v1",
        model="deepseek/deepseek-v4.1-flash",
        timeout=180,
    )
    llm.image_format = "data_uri"
    os.environ["SAFETY_LLM_REASONING_EFFORT"] = "off"
    try:
        answer = llm.analyze_images(prompt, [ROOT / rel], task=f"focused_{risk_type}")
        error = ""
    except Exception as exc:
        answer = {}
        error = f"{type(exc).__name__}: {exc}"
    return {"sample_id": sample_id, "risk_type": risk_type, "answer": answer, "error": error}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader((ROOT / "data" / "web_labels_test_v4_candidate.csv").open(encoding="utf-8-sig")))
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(review, row["sample_id"], row["file_path"], risk_type, prompt) for row in rows for risk_type, prompt in PROMPTS.items()]
        for idx, future in enumerate(as_completed(futures), 1):
            result = future.result()
            results.append(result)
            (OUT / f"{result['sample_id']}_{result['risk_type']}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            if idx % 20 == 0:
                print(idx, len(futures), flush=True)
    by_sample = {}
    for result in results:
        by_sample.setdefault(result["sample_id"], {})[result["risk_type"]] = result
    summary = []
    for row in rows:
        answers = by_sample.get(row["sample_id"], {})
        confirmed = []
        for risk_type, result in answers.items():
            answer = result.get("answer") or {}
            if risk_type == "ppe_missing":
                hit = any(p.get("gloves") is False or p.get("goggles") is False or p.get("coat") is False for p in answer.get("people", []))
            elif risk_type == "flammable_near_heat":
                hit = answer.get("has_heat_source") is True and answer.get("has_combustible_near_heat") is True
            elif risk_type == "food_or_drink":
                hit = answer.get("has_food_or_drink") is True
            elif risk_type == "reagent_management":
                hit = answer.get("has_label_issue") is True
            else:
                hit = answer.get("has_spill_or_obstruction") is True
            if hit:
                confirmed.append(risk_type)
        summary.append({"sample_id": row["sample_id"], "expected": row["risk_type"], "confirmed": confirmed})
    tp = sum(1 for r in summary if r["expected"] != "normal" and r["expected"] in r["confirmed"])
    fn = sum(1 for r in summary if r["expected"] != "normal" and r["expected"] not in r["confirmed"])
    fp = sum(1 for r in summary if r["expected"] == "normal" and r["confirmed"])
    report = {"samples": len(summary), "tp": tp, "fn": fn, "fp": fp, "conditional_miss_rate": fn / (tp + fn), "normal_false_positive_rate": fp / (len(summary) - tp - fn), "summary": summary}
    (OUT / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "summary"}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
