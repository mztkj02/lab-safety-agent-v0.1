"""R2 复审 P1 回归：cases.json 损坏保护 / promote 事务性 / paired_gate 配对 / lab_memory 部分更新。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import evolution_v2  # noqa: E402
import self_evolution  # noqa: E402
from lab_memory import LabInventory  # noqa: E402
from test_evolution_gate import _make_project  # noqa: E402


# ---------------------------------------------------------------------------
# R2F-01：损坏的 memory/cases.json 不得被当 [] 再覆盖写回
# ---------------------------------------------------------------------------
def test_r2f_01_corrupt_cases_json_is_not_overwritten(tmp_path):
    root = tmp_path / "proj"
    (root / "memory").mkdir(parents=True)
    cases_path = root / "memory" / "cases.json"
    broken = '{"cases":[BROKEN'
    cases_path.write_text(broken, encoding="utf-8")
    report = tmp_path / "r.json"
    report.write_text(json.dumps({
        "sample_id": "s1", "findings": [{"risk_type": "ppe_missing", "status": "uncertain"}],
    }), encoding="utf-8")
    with pytest.raises(ValueError):
        self_evolution.record_feedback(
            root, report, "ppe_missing", "ppe_missing", "high", "note", reviewer="u",
            feedback_id="fb1",
        )
    assert cases_path.read_text(encoding="utf-8") == broken


# ---------------------------------------------------------------------------
# R2F-02：promote 中途失败必须回滚已写的规则库/快照/current/草案
# ---------------------------------------------------------------------------
def test_r2f_02_promote_rolls_back_rules_on_later_failure(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    rules_path = root / "rules" / "lab_safety_rules.json"
    before_rules = rules_path.read_text(encoding="utf-8")
    before_current = (root / "configs" / "strategy_current.json").read_text(encoding="utf-8")
    before_source = (root / "versions" / "strategy_v0.2.json").read_text(encoding="utf-8")

    def boom(*_a, **_k):
        raise RuntimeError("simulated snapshot failure")

    monkeypatch.setattr(self_evolution, "_write_rules_snapshot", boom)
    with pytest.raises(RuntimeError):
        self_evolution.promote_strategy(root, "v0.2", approved_by="张三")
    assert rules_path.read_text(encoding="utf-8") == before_rules
    assert (root / "configs" / "strategy_current.json").read_text(encoding="utf-8") == before_current
    assert (root / "versions" / "strategy_v0.2.json").read_text(encoding="utf-8") == before_source
    assert not (root / "versions" / "rules_v0.2.json").exists()


# ---------------------------------------------------------------------------
# R2F-03：paired_gate 要求 A/B 同一 cohort 且都有金标
# ---------------------------------------------------------------------------
def _labels(path, pairs):
    path.write_text("sample_id,risk_type\n" + "\n".join(f"{s},{r}" for s, r in pairs) + "\n",
                    encoding="utf-8")


def _reports(dirp, sids, risks):
    dirp.mkdir(parents=True, exist_ok=True)
    for sid in sids:
        (dirp / f"{sid}_report.json").write_text(json.dumps({
            "sample_id": sid, "mode": "api",
            "findings": [{"risk_type": rt, "status": "confirmed"} for rt in risks.get(sid, [])],
        }), encoding="utf-8")


def test_r2f_03_paired_gate_rejects_unpaired_cohort(tmp_path):
    labels = tmp_path / "labels.csv"
    _labels(labels, [("s1", "ppe_missing"), ("s2", "ppe_missing"), ("n1", "normal")])
    a, b = tmp_path / "a", tmp_path / "b"
    _reports(a, [], {})
    _reports(b, ["s1", "s2", "n1"], {"s1": ["ppe_missing"], "s2": ["ppe_missing"]})
    with pytest.raises(ValueError):
        evolution_v2.paired_gate(a, b, labels, n_boot=10, seed=1)


def test_r2f_03_paired_gate_rejects_missing_labels(tmp_path):
    labels = tmp_path / "labels.csv"
    _labels(labels, [("s1", "ppe_missing")])
    a, b = tmp_path / "a2", tmp_path / "b2"
    _reports(a, ["s1", "s2"], {"s1": ["ppe_missing"]})
    _reports(b, ["s1", "s2"], {"s1": ["ppe_missing"], "s2": ["ppe_missing"]})
    with pytest.raises(ValueError):
        evolution_v2.paired_gate(a, b, labels, n_boot=10, seed=1)


# ---------------------------------------------------------------------------
# R2F-04：lab_memory 部分更新不得把 flammable 重置成 inert/清空 risk_types
# ---------------------------------------------------------------------------
def test_r2f_04_lab_memory_partial_update_preserves_hazard(tmp_path):
    mem = LabInventory(tmp_path / "lab_inventory.json")
    mem.upsert("乙醇", hazard_class="flammable", state="liquid", notes="易燃品")
    out = mem.upsert("乙醇", notes="只补备注")
    assert out["hazard_class"] == "flammable"
    assert out["state"] == "liquid"
    assert out["risk_types"] == ["flammable_near_heat"]
    assert out["notes"] == "只补备注"
    # 显式改危害类别仍可生效，并随类别重新映射风险
    changed = mem.upsert("乙醇", hazard_class="inert")
    assert changed["hazard_class"] == "inert"
