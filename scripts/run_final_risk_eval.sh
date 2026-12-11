#!/usr/bin/env bash
set -u
cd /d/XHHinfo/projects/lab-safety-agent-v0.1
PY=/d/XHHinfo/projects/lab-safety-agent-v0.1/.venv/Scripts/python.exe
OUT=reports/final_risk_eval

"$PY" scripts/run_experiment.py \
  --labels data/web_labels_test.csv \
  --groups multi \
  --out "$OUT" \
  --workers 3 --sleep 1 --resume

"$PY" src/main.py evaluate \
  --labels data/web_labels_test.csv \
  --reports "$OUT/multi" \
  --names final_multi \
  --out-json "$OUT/metrics.json" \
  --out-md "$OUT/metrics.md"

tail -30 "$OUT/metrics.md"
