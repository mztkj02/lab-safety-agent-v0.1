"""R4 eval/lab P2 回归：no/without 否定不误杀、zone 子别名、external_agreement 非有限守卫。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from zone_registry import ZoneRegistry  # noqa: E402


def test_r4_el_01_no_negation_does_not_kill_normal_description():
    zr = ZoneRegistry.load()
    assert zr.normalize_location("no issue on bench 1") == ("bench_1", 0.85)
    assert zr.normalize_location("no abnormal in storage") == ("storage", 0.85)
    assert zr.normalize_location("no abnormal in fume hood 1") == ("fume_hood_1", 0.85)
    assert zr.normalize_location("no fume hood 1")[0] == "unknown"
    assert zr.normalize_location("without fume hood 1")[0] == "unknown"
