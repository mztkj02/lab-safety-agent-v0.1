"""Regression tests for the leakage-guarded auto-prelabel entry (2026-12-18)."""

from __future__ import annotations

import builtins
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


def test_train_gate_refuses_legacy_before_importing_ultralytics(monkeypatch, capsys) -> None:
    """The CLI must exit 1 before any model import/training when handed the old path."""
    train_detector = importlib.import_module("train_detector")
    assert not hasattr(train_detector, "DATA"), "legacy DATA constant must be gone"

    imported = {"ultralytics": False}
    real_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == "ultralytics" or name.startswith("ultralytics."):
            imported["ultralytics"] = True
            raise AssertionError("ultralytics was imported before the training gate passed")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    monkeypatch.setattr(sys, "argv", [
        "train_detector.py", "--data-dir", str(ROOT / "data" / "detect"), "--epochs", "1",
    ])
    rc = train_detector.main()
    captured = capsys.readouterr()
    assert rc == 1
    assert imported["ultralytics"] is False
    assert "[training-gate] REFUSED" in captured.err
    assert "legacy/candidate-only" in captured.err


def test_train_gate_refuses_candidate_pool_path() -> None:
    train_detector = importlib.import_module("train_detector")
    candidate_dir = ROOT / "data" / "prelabel_candidates" / "v1"
    try:
        train_detector.gate_training_data(candidate_dir)
    except train_detector.GateError as exc:
        assert "candidate-only" in str(exc)
    else:
        raise AssertionError("candidate pool path was not refused")


def test_train_detector_requires_data_dir_argument(monkeypatch) -> None:
    train_detector = importlib.import_module("train_detector")
    monkeypatch.setattr(sys, "argv", ["train_detector.py", "--epochs", "1"])
    try:
        train_detector.main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("missing --data-dir should fail argparse")
