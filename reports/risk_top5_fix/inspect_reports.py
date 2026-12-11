"""打印定向 API 报告的关键事实，便于定位规则/感知缺口。"""
import argparse
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--run", default="api_run")
parser.add_argument("samples", nargs="+")
args = parser.parse_args()
REPORTS = BASE / args.run / "multi"
for sample_id in args.samples:
    path = REPORTS / f"{sample_id}_report.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    facts = (data.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
    print("\n===", sample_id, "===")
    print("findings:", [(x.get("risk_type"), x.get("status"), x.get("evidence")) for x in data.get("findings", [])])
    print("scene:", facts.get("scene_description"))
    print("items:", [{k: row.get(k) for k in ("id", "name", "kind", "category", "confidence", "hazard_class", "identity_source", "active", "evidence", "location", "validation_error") if row.get(k) not in (None, "")} for row in facts.get("items", [])])
    print("relations:", facts.get("relations"))
    print("obstructions:", facts.get("obstructions"))
    print("ppe:", facts.get("ppe_checks"))
    print("reagent:", facts.get("reagent_checks"))
    print("traces:", [(x.get("agent"), x.get("output_summary"), x.get("conflicts")) for x in data.get("traces", [])])
