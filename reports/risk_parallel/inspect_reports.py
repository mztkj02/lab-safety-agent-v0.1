"""Print compact evidence from saved API reports; never calls a model."""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("reports")
parser.add_argument("samples", nargs="+")
args = parser.parse_args()
root = Path(args.reports)
for sample_id in args.samples:
    path = root / f"{sample_id}_report.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    facts = (data.get("config", {}).get("risk_facts") or [{}])[0].get("facts", {})
    print(f"\n=== {sample_id} ===")
    print("findings:", [(x.get("risk_type"), x.get("status"), x.get("evidence")) for x in data.get("findings", [])])
    print("scene:", facts.get("scene_description"))
    print("items:", [{k: row.get(k) for k in ("id", "name", "kind", "category", "confidence", "hazard_class", "identity_source", "active", "evidence", "location", "validation_error") if row.get(k) not in (None, "")} for row in facts.get("items", [])])
    print("relations:", facts.get("relations"))
    print("ppe:", facts.get("ppe_checks"))
    print("obstructions:", facts.get("obstructions"))
    print("spills:", facts.get("spills"))
    print("traces:", [(x.get("agent"), x.get("output_summary"), x.get("conflicts")) for x in data.get("traces", [])])
