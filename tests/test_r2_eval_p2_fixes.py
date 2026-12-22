"""R2 src-eval P2 回归：空报告校准语义、RISK_TYPES 补类、load_bench list、pilot token 预估。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import calibration  # noqa: E402
import model_benchmark_r878 as mb  # noqa: E402


def test_r2_seval_01_empty_clean_report_is_zero_probability():
    assert calibration._sample_confidence({"findings": []}) == 0.0
    assert calibration._sample_confidence({"findings": [{"status": "rejected", "confidence": 0.9}]}) == 0.0


def test_r2_seval_02_risk_types_include_two_new_visual_classes():
    assert "packaging_damage" in calibration.RISK_TYPES
    assert "container_bulging" in calibration.RISK_TYPES


def test_r2_seval_03_load_bench_accepts_top_level_list(tmp_path):
    d = tmp_path / "data" / "benchmark56"
    d.mkdir(parents=True)
    (d / "benchmark.json").write_text(json.dumps([
        {"sample_id": "s1", "image": "a.jpg", "width": 10, "height": 10, "boxes": []}
    ]), encoding="utf-8")
    out = mb.load_bench(1, root=tmp_path)
    assert len(out["items"]) == 1
    assert out["items"][0]["sample_id"] == "s1"


def test_r2_seval_04_pilot_tokens_flow_into_pre_run_estimate():
    src = (ROOT / "src" / "model_benchmark_r878.py").read_text(encoding="utf-8")
    i = src.find("pre_est = None")
    assert i > 0
    snippet = src[i:i + 1500]
    assert "tokens_measured" in snippet
    assert "in_tokens_per_image" in snippet
