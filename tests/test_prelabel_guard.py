"""Regression tests for the leakage-guarded auto-prelabel entry (2026-12-18)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def test_prelabel_guard_self_test() -> None:
    """Covers path/SHA/dHash holdout rejection, grouping, split purity,
    manifest validation and refusal to overwrite non-empty output."""
    validator = importlib.import_module("validate_prelabel_manifest")
    assert validator.self_test() == []


def test_new_prelabel_never_targets_legacy_output() -> None:
    prelabel = importlib.import_module("prelabel_dataset")
    assert prelabel.DEFAULT_OUT != prelabel.LEGACY_OUT
    assert "prelabel_candidates" in prelabel.DEFAULT_OUT.parts
    assert prelabel.LEGACY_OUT not in prelabel.DEFAULT_OUT.parents
