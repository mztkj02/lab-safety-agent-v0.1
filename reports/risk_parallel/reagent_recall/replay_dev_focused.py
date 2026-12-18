from __future__ import annotations

import csv
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from evaluate import POSITIVE_STATUSES, normalize_sample_id  # noqa: E402
from focused_review import REAGENT_LIQUID_PROMPT, REAGENT_PROMPT, _api_key, _hit, _reagent_liquid_hit, _trigger_types  # noqa: E402
from llm import OpenAICompatibleVisionLLM  # noqa: E402
from models import RiskFinding  # noqa: E402


DATASETS = (
    ("real_ehs_dev", ROOT / "reports/risk_parallel/real_ehs_probe_labels.csv", ROOT / "reports/risk_parallel/real_ehs_probe_reagent/multi"),
    ("normal30_dev", ROOT / "reports/risk_parallel/normal30_secondopinion_labels.csv", ROOT / "reports/risk_parallel/normal30_final2/multi"),
)


def load_rows():
    rows = []
    for dataset, labels_path, reports_dir in DATASETS:
        with labels_path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                row = dict(row)
                row["dataset"] = dataset
                row["reports_dir"] = reports_dir
                rows.append(row)
    return rows


def focused_review(row: dict) -> dict:
    report_path = row["reports_dir"] / f"{normalize_sample_id(row['sample_id'])}_report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    findings = report.get("findings") or []
    baseline = {f.get("risk_type") for f in findings if f.get("status") in POSITIVE_STATUSES}
    already = {f.get("risk_type") for f in findings if f.get("status") in {"confirmed", "warning", "simulated", "analyzed"}}
    risk_findings = [RiskFinding(risk_type=str(f.get("risk_type") or ""), status=str(f.get("status") or "")) for f in findings]
    triggered = "reagent_management" in _trigger_types(risk_findings, report.get("lab_items") or [])
    triggered = triggered and "reagent_management" not in already
    result = {
        "dataset": row["dataset"],
        "sample_id": row["sample_id"],
        "truth": row["risk_type"],
        "baseline_reagent": "reagent_management" in baseline,
        "triggered": triggered,
        "focused_hit": False,
        "candidate_reagent": "reagent_management" in baseline,
        "raw": {},
        "error": "",
    }
    if not triggered:
        return result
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
        raw = llm.analyze_images(REAGENT_PROMPT, [ROOT / row["file_path"]], task="focused_reagent_replay_primary")
    except Exception as exc:  # noqa: BLE001
        raw = {}
        result["error"] = f"{type(exc).__name__}: {exc}"
    if not (isinstance(raw, dict) and _hit("reagent_management", raw)):
        try:
            liquid = llm.analyze_images(REAGENT_LIQUID_PROMPT, [ROOT / row["file_path"]], task="focused_reagent_liquid_replay_fallback")
            if isinstance(liquid, dict) and _reagent_liquid_hit(liquid):
                raw, result["error"] = liquid, ""
        except Exception as exc:  # noqa: BLE001
            result["error"] = f"{type(exc).__name__}: {exc}"
    if isinstance(raw, dict):
        result["raw"] = raw
        result["focused_hit"] = _hit("reagent_management", raw)
        result["candidate_reagent"] = result["baseline_reagent"] or result["focused_hit"]
    return result


def metrics(rows: list[dict], key: str) -> dict:
    tp = sum(row[key] and row["truth"] == "reagent_management" for row in rows)
    fp = sum(row[key] and row["truth"] != "reagent_management" for row in rows)
    fn = sum(not row[key] and row["truth"] == "reagent_management" for row in rows)
    tn = sum(not row[key] and row["truth"] != "reagent_management" for row in rows)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "samples": len(rows),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "negative_false_positive_rate": fp / (fp + tn) if fp + tn else 0.0,
    }


def main() -> int:
    rows = load_rows()
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(focused_review, row) for row in rows]
        for future in as_completed(futures):
            results.append(future.result())
            print(f"{len(results)}/{len(rows)}", flush=True)
    results.sort(key=lambda row: (row["dataset"], row["sample_id"]))
    out = Path(__file__).with_name("replay_results.json")
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {
        "focused_calls": sum(row["triggered"] for row in results),
        "errors": sum(bool(row["error"]) for row in results),
        "datasets": {
            dataset: {
                "baseline": metrics([row for row in results if row["dataset"] == dataset], "baseline_reagent"),
                "candidate": metrics([row for row in results if row["dataset"] == dataset], "candidate_reagent"),
            }
            for dataset, _, _ in DATASETS
        },
        "combined": {
            "baseline": metrics(results, "baseline_reagent"),
            "candidate": metrics(results, "candidate_reagent"),
        },
    }
    Path(__file__).with_name("replay_metrics.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
