"""Build the final key regression subset for the latest rule changes."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent
SELECTED = [
    "synth_flammable_near_heat_02", "synth_flammable_near_heat_03", "synth_flammable_near_heat_04",
    "synth_ppe_missing_03",
]
for version in ("v1", "v2"):
    source = ROOT / "data" / f"web_labels_test{'_v2' if version == 'v2' else ''}.csv"
    rows = list(csv.DictReader(source.open(encoding="utf-8-sig", newline="")))
    by_id = {row["sample_id"].removeprefix("web_"): row for row in rows}
    out = BASE / f"key_labels_{version}.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        for sample_id in SELECTED:
            writer.writerow(by_id[sample_id])
    print(version, out)
