"""Build the targeted v2 evaluation subset without changing source labels."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "web_labels_test_v2.csv"
OUT = Path(__file__).resolve().parent / "targeted_labels_v2.csv"
SELECTED = [
    "synth_flammable_near_heat_02", "synth_flammable_near_heat_03", "synth_flammable_near_heat_04",
    "14829613", "4031319", "7230876", "8531365",
    "synth_ppe_missing_02", "synth_ppe_missing_03", "synth_ppe_missing_05", "synth_ppe_missing_06", "8851786",
    "synth_spill_or_obstruction_01", "synth_spill_or_obstruction_02", "synth_spill_or_obstruction_04", "synth_spill_or_obstruction_05",
    "synth_food_or_drink_03", "synth_food_or_drink_04", "synth_food_or_drink_05",
    "synth_reagent_management_02", "synth_reagent_management_04", "synth_reagent_management_05",
    "synth_confuse_07", "synth_confuse_09", "synth_confuse_14", "7518749", "4031524", "9243751", "18471527", "12703057",
]
rows = list(csv.DictReader(SOURCE.open(encoding="utf-8-sig", newline="")))
by_id = {row["sample_id"].removeprefix("web_"): row for row in rows}
with OUT.open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader()
    for sample_id in SELECTED:
        writer.writerow(by_id[sample_id])

v1_rows = list(csv.DictReader((ROOT / "data" / "web_labels_test.csv").open(encoding="utf-8-sig", newline="")))
v1_by_id = {row["sample_id"].removeprefix("web_"): row for row in v1_rows}
v1_out = Path(__file__).resolve().parent / "targeted_labels_v1.csv"
with v1_out.open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(v1_rows[0]))
    writer.writeheader()
    for sample_id in SELECTED:
        writer.writerow(v1_by_id[sample_id])
print(f"wrote {len(SELECTED)} samples to {OUT} and {v1_out}")
