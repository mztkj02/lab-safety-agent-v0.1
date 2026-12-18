from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agents import PerceptionAgent  # noqa: E402
from llm import OpenAICompatibleVisionLLM  # noqa: E402
from risk_rules import evaluate_risk  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", type=Path, default=ROOT / "data" / "web_labels_test_v2.csv")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    llm = OpenAICompatibleVisionLLM()
    agent = PerceptionAgent(llm, {}, registry=None, lab_items=[])
    rows = list(csv.DictReader(args.labels.open(encoding="utf-8-sig")))
    if args.limit:
        rows = rows[: args.limit]
    results = []
    for idx, row in enumerate(rows, 1):
        image = ROOT / row["file_path"]
        scenario = "chemistry_lab"
        started = time.perf_counter()
        error = ""
        result = {}
        facts = {}
        findings = []
        try:
            result = llm.analyze_images(agent._combined_prompt(scenario), [image], task="perception_combined")
            facts = agent._facts_from_result(result, image, scenario)
            findings = evaluate_risk(facts)
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"
        confirmed = sorted({f["risk_type"] for f in findings if f.get("status") == "confirmed"})
        record = {
            "sample_id": row["sample_id"],
            "expected": row["risk_type"],
            "confirmed": confirmed,
            "error": error,
            "duration_s": round(time.perf_counter() - started, 2),
            "result": result,
            "facts": facts,
            "findings": findings,
        }
        (args.out / f"{row['sample_id']}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        results.append(record)
        print(f"[{idx}/{len(rows)}] {row['sample_id']} expected={row['risk_type']} confirmed={confirmed} error={bool(error)} {record['duration_s']}s", flush=True)
    tp = sum(1 for r in results if r["expected"] != "normal" and r["expected"] in r["confirmed"])
    fn = sum(1 for r in results if r["expected"] != "normal" and r["expected"] not in r["confirmed"])
    fp = sum(1 for r in results if r["expected"] == "normal" and r["confirmed"])
    summary = {"samples": len(results), "tp": tp, "fn": fn, "fp": fp, "failed": sum(bool(r["error"]) for r in results)}
    (args.out / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
