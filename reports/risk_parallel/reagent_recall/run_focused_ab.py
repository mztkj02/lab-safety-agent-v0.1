from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from focused_review import _api_key  # noqa: E402
from llm import OpenAICompatibleVisionLLM  # noqa: E402


BASELINE_PROMPT = "只检查明确装有化学试剂的容器：1)标签是否缺失、脱落或无法辨认；2)是否明显未分类混放、易燃/腐蚀性试剂放入不兼容柜体、或试剂堆积溢出。不要检查空玻璃器皿、试管、烧杯、容量瓶、样本瓶、显微镜载玻片、食品/药品包装，也不要把只有品牌/容量标签的空瓶当试剂。只输出 JSON：{\"has_label_issue\":true/false,\"has_storage_issue\":true/false,\"containers\":[{\"is_chemical_reagent\":true/false,\"label_status\":\"missing|illegible|present|unknown\",\"storage_issue\":true/false,\"evidence\":\"\"}],\"evidence\":\"\"}。"


def baseline_hit(answer: dict) -> bool:
    return any(
        row.get("is_chemical_reagent") is True
        and (row.get("label_status") in {"missing", "illegible"} or row.get("storage_issue") is True)
        for row in (answer.get("containers") or []) if isinstance(row, dict)
    )


def candidate_review(row: dict) -> dict:
    from focused_review import REAGENT_LIQUID_PROMPT, REAGENT_PROMPT, _hit, _reagent_liquid_hit

    llm = OpenAICompatibleVisionLLM(
        api_key=_api_key(),
        base_url=os.getenv("SAFETY_FOCUSED_DS_BASE_URL") or "https://api.commandcode.ai/provider/v1",
        model=os.getenv("SAFETY_FOCUSED_DS_MODEL") or "deepseek/deepseek-v4.1-flash",
        timeout=180,
        max_retries=1,
        rate_limit_retries=2,
    )
    llm.image_format = "data_uri"
    llm.reasoning_effort = "off"
    raw, error = {}, ""
    try:
        raw = llm.analyze_images(REAGENT_PROMPT, [ROOT / row["file_path"]], task="focused_reagent_liquid_candidate_primary")
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
    if not (isinstance(raw, dict) and _hit("reagent_management", raw)):
        try:
            liquid = llm.analyze_images(REAGENT_LIQUID_PROMPT, [ROOT / row["file_path"]], task="focused_reagent_liquid_candidate_fallback")
            if isinstance(liquid, dict) and _reagent_liquid_hit(liquid):
                raw, error = liquid, ""
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"
    return {
        "sample_id": row["sample_id"],
        "target_label": row["target_label"],
        "source_risk_type": row["source_risk_type"],
        "hit": isinstance(raw, dict) and _hit("reagent_management", raw),
        "raw": raw,
        "error": error,
    }


def review(row: dict, variant: str) -> dict:
    if variant == "candidate":
        return candidate_review(row)
    prompt, hit = BASELINE_PROMPT, baseline_hit
    llm = OpenAICompatibleVisionLLM(
        api_key=_api_key(),
        base_url=os.getenv("SAFETY_FOCUSED_DS_BASE_URL") or "https://api.commandcode.ai/provider/v1",
        model=os.getenv("SAFETY_FOCUSED_DS_MODEL") or "deepseek/deepseek-v4.1-flash",
        timeout=180,
        max_retries=1,
        rate_limit_retries=2,
    )
    llm.image_format = "data_uri"
    llm.reasoning_effort = "off"
    try:
        raw = llm.analyze_images(prompt, [ROOT / row["file_path"]], task=f"focused_reagent_liquid_{variant}")
        error = ""
    except Exception as exc:  # noqa: BLE001
        raw, error = {}, f"{type(exc).__name__}: {exc}"
    return {
        "sample_id": row["sample_id"],
        "target_label": row["target_label"],
        "source_risk_type": row["source_risk_type"],
        "hit": isinstance(raw, dict) and hit(raw),
        "raw": raw,
        "error": error,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", choices=("baseline", "candidate"), required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    labels_path = Path(__file__).with_name("dev_eval_labels.csv")
    rows = list(csv.DictReader(labels_path.open(encoding="utf-8-sig")))
    missing = [row["file_path"] for row in rows if not (ROOT / row["file_path"]).is_file()]
    if missing:
        raise FileNotFoundError(missing)
    results = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [pool.submit(review, row, args.variant) for row in rows]
        for future in as_completed(futures):
            results.append(future.result())
            print(f"{len(results)}/{len(rows)}", flush=True)
    results.sort(key=lambda row: row["sample_id"])
    out = Path(__file__).with_name(f"results_{args.variant}.json")
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    tp = sum(row["hit"] and row["target_label"] == "positive" for row in results)
    fp = sum(row["hit"] and row["target_label"] == "negative" for row in results)
    fn = sum(not row["hit"] and row["target_label"] == "positive" for row in results)
    tn = sum(not row["hit"] and row["target_label"] == "negative" for row in results)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    metrics = {
        "variant": args.variant,
        "samples": len(results),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "negative_false_positive_rate": fp / (fp + tn) if fp + tn else 0.0,
        "errors": sum(bool(row["error"]) for row in results),
    }
    Path(__file__).with_name(f"metrics_{args.variant}.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    print(json.dumps(metrics, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
