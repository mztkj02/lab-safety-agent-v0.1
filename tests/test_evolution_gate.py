"""自进化闸门与回退的回归测试。

这批测试对应三件此前「文档说有、代码没做到」的事：
1. 候选策略必须先过开发集闸门才允许晋升；
2. 晋升要留确认人（课程要求「经组员确认」）；
3. 回退要连带把规则库还原（早前只回退配置，规则永久留在库里）。
"""

import json
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from self_evolution import (  # noqa: E402
    _note_conflicts_with_ontology,
    promote_strategy,
    record_gate_decision,
    rollback_strategy,
)


def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    (root / "configs").mkdir(parents=True)
    (root / "versions").mkdir()
    (root / "rules").mkdir()
    (root / "rules" / "lab_safety_rules.json").write_text(
        json.dumps([{"rule_id": "R-000-01"}], ensure_ascii=False), encoding="utf-8"
    )
    v1 = {
        "version": "v0.1",
        "risk_types": ["food_or_drink"],
        "change_log": [{
            "from": "none", "to": "v0.1", "status": "active",
            "dev_metrics": {"accepted": True},
        }],
    }
    v2 = {
        "version": "v0.2",
        "risk_types": ["food_or_drink"],
        "proposed_rules": [{
            "rule_id": "R-NEW-01",
            "risk_type": "food_or_drink",
            "title": "示例规则",
            "description": "示例描述",
            "keywords": ["杯"],
        }],
        "change_log": [{
            "from": "v0.1", "to": "v0.2", "status": "pending_human_confirmation",
            "dev_metrics": {"accepted": True},
        }],
    }
    (root / "versions" / "strategy_v0.1.json").write_text(
        json.dumps(v1, ensure_ascii=False), encoding="utf-8"
    )
    (root / "versions" / "strategy_v0.2.json").write_text(
        json.dumps(v2, ensure_ascii=False), encoding="utf-8"
    )
    (root / "configs" / "strategy_current.json").write_text(
        json.dumps(v1, ensure_ascii=False), encoding="utf-8"
    )
    return root


def test_promote_records_approver_and_supersedes_old(tmp_path):
    root = _make_project(tmp_path)
    promote_strategy(root, "v0.2", approved_by="张三")

    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.2"
    entry = [e for e in current["change_log"] if e["to"] == "v0.2"][0]
    assert entry["status"] == "active"
    assert entry["approved_by"] == "张三"
    assert entry["approved_at"]

    versions = json.loads((root / "versions" / "strategy_v0.2.json").read_text(encoding="utf-8"))
    assert versions["change_log"][0]["approved_by"] == "张三", "versions/ 里的草案也要同步"


def test_promote_snapshots_rules_and_rollback_restores(tmp_path):
    root = _make_project(tmp_path)
    promote_strategy(root, "v0.2", approved_by="张三")
    assert (root / "versions" / "rules_v0.2.json").exists(), "晋升前要留规则库快照"

    rules_after_promote = json.loads((root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8"))
    assert any(r["rule_id"] == "R-NEW-01" for r in rules_after_promote)

    rollback_strategy(root, "v0.1", approved_by="李四")
    rules_after_rollback = json.loads((root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8"))
    assert [r["rule_id"] for r in rules_after_rollback] == ["R-000-01"], "回退必须把规则库一起还原"
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.1"


def test_gate_decision_is_written_into_version(tmp_path):
    root = _make_project(tmp_path)
    draft = root / "versions" / "strategy_v0.2.json"
    before = {"macro": {"f1": 0.5}}
    after = {"macro": {"f1": 0.4}}
    decision = record_gate_decision(root, draft, before, after, accepted=False, reviewer="王五", margin=0.0)

    assert decision["accepted"] is False
    assert decision["delta"] == pytest.approx(-0.1)
    data = json.loads(draft.read_text(encoding="utf-8"))
    assert data["change_log"][0]["status"] == "rejected_by_dev_gate"
    assert data["change_log"][0]["dev_metrics"]["dev_macro_f1_before"] == 0.5


def test_gate_rejects_when_fpr_rises_even_if_f1_improves(tmp_path):
    """误报优先：F1 涨了但误报率明显上升，闸门也必须拒绝。

    用户要求「把误报率降到特别低」；只看 F1 的话，进化完全可能用误报换召回
    （v0.4 当年就是这么把 F1 从 0.500 拉到 0.397 的）。
    """
    root = _make_project(tmp_path)
    draft = root / "versions" / "strategy_v0.2.json"
    before = {"macro": {"f1": 0.50}, "false_positive_rate": 0.10}
    after = {"macro": {"f1": 0.60}, "false_positive_rate": 0.35}
    decision = record_gate_decision(root, draft, before, after, accepted=False,
                                    reviewer="王五", margin=0.0, fpr_margin=0.02)

    assert decision["accepted"] is False
    assert decision["dev_fpr_before"] == 0.1
    assert decision["dev_fpr_after"] == 0.35
    note = decision["detail_note"]
    assert "误报率上升" in note and "F1" in note
    data = json.loads(draft.read_text(encoding="utf-8"))
    assert data["change_log"][0]["status"] == "rejected_by_dev_gate"


def test_gate_records_fpr_for_accepted_version(tmp_path):
    root = _make_project(tmp_path)
    draft = root / "versions" / "strategy_v0.2.json"
    before = {"macro": {"f1": 0.50}, "false_positive_rate": 0.20}
    after = {"macro": {"f1": 0.55}, "false_positive_rate": 0.15}
    decision = record_gate_decision(root, draft, before, after, accepted=True, reviewer="王五")
    assert decision["accepted"] is True
    assert decision["dev_fpr_after"] == 0.15
    assert decision["fpr_margin"] == 0.02


def test_note_that_weakens_a_real_risk_type_is_rejected():
    assert _note_conflicts_with_ontology(
        "food_or_drink", "检测到食物饮料时，应考虑是否为正常操作", ["food_or_drink"]
    )
    assert not _note_conflicts_with_ontology(
        "food_or_drink↔normal", "已有 2 次把饮食误报为风险", ["food_or_drink"]
    )
    assert not _note_conflicts_with_ontology(
        "ppe_missing", "证据不足时必须输出 uncertain", ["ppe_missing"]
    )

def test_promote_requires_approved_by(tmp_path):
    """没人名就等于没确认，必须直接拒绝（CLI 与 Web 都不能绕过）。"""
    root = _make_project(tmp_path)
    with pytest.raises(ValueError):
        promote_strategy(root, "v0.2")
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.1", "拒绝时不能悄悄改当前策略"


def test_promote_refuses_gate_rejected_version(tmp_path):
    """闸门拒掉的草案不许晋升；显式 force 才允许，并留下豁免记录。"""
    root = _make_project(tmp_path)
    path = root / "versions" / "strategy_v0.2.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["change_log"][0]["dev_metrics"] = {
        "dev_macro_f1_before": 0.6, "dev_macro_f1_after": 0.5,
        "delta": -0.1, "margin": 0.0, "accepted": False,
    }
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ValueError):
        promote_strategy(root, "v0.2", approved_by="张三")

    promote_strategy(root, "v0.2", approved_by="张三", force=True)
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    entry = [e for e in current["change_log"] if e["to"] == "v0.2"][0]
    assert entry["status"] == "active"
    assert entry.get("gate_override"), "人工豁免必须留痕"


def test_rollback_without_snapshot_keeps_rules(tmp_path):
    """没有 rules_<ver>.json 时，回退只回配置，规则库保持原样并在 note 里说明。"""
    root = _make_project(tmp_path)
    promote_strategy(root, "v0.2", approved_by="张三")
    (root / "versions" / "rules_v0.1.json").unlink(missing_ok=True)
    before = json.loads((root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8"))

    rollback_strategy(root, "v0.1", approved_by="李四")
    after = json.loads((root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8"))
    assert before == after, "没有快照就不能乱改规则库"
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.1"


# ---------------------------------------------------------------- r889 P1-2 闸门收口


def _rewrite_gate(root: Path, metrics) -> None:
    path = root / "versions" / "strategy_v0.2.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if metrics is None:
        data["change_log"][0].pop("dev_metrics", None)
    else:
        data["change_log"][0]["dev_metrics"] = metrics
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_promote_refuses_missing_dev_metrics(tmp_path):
    """缺 dev_metrics 不能再当「没拒绝 = 通过」；核心 promote 必须 accepted is True。"""
    root = _make_project(tmp_path)
    _rewrite_gate(root, None)
    rules_before = (root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="开发集闸门"):
        promote_strategy(root, "v0.2", approved_by="张三")

    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.1", "拒绝时不能改当前策略"
    assert (root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8") == rules_before, \
        "拒绝时不能先把新规则写进规则库"


@pytest.mark.parametrize("metrics", [
    {"accepted": None},
    {"accepted": "true"},
    {"accepted": 1},
    {},
])
def test_promote_refuses_non_true_accepted(tmp_path, metrics):
    root = _make_project(tmp_path)
    _rewrite_gate(root, metrics)
    with pytest.raises(ValueError, match="开发集闸门"):
        promote_strategy(root, "v0.2", approved_by="张三")
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.1"


def test_promote_allows_accepted_true(tmp_path):
    root = _make_project(tmp_path)
    _rewrite_gate(root, {"accepted": True})
    promote_strategy(root, "v0.2", approved_by="张三")
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.2"
    entry = [e for e in current["change_log"] if e["to"] == "v0.2"][0]
    assert entry["status"] == "active"
    assert not entry.get("gate_override")


def test_force_exempts_missing_metrics_and_leaves_override(tmp_path):
    root = _make_project(tmp_path)
    _rewrite_gate(root, None)
    promote_strategy(root, "v0.2", approved_by="张三", force=True)
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.2"
    entry = [e for e in current["change_log"] if e["to"] == "v0.2"][0]
    assert entry.get("gate_override"), "缺闸门结论的 force 豁免也要留痕"
    assert "无开发集闸门结论" in entry["gate_override"][-1]


def test_baseline_rollback_whitelist_is_rollback_only(tmp_path):
    """v0.9-rules-fast 无 dev_metrics：只能作回滚目标，直接 promote 仍拒绝。"""
    root = _make_project(tmp_path)
    base = {
        "version": "v0.9-rules-fast",
        "risk_types": ["food_or_drink"],
        "change_log": [{"from": "v0.1", "to": "v0.9-rules-fast", "status": "active"}],
    }
    (root / "versions" / "strategy_v0.9-rules-fast.json").write_text(
        json.dumps(base, ensure_ascii=False), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="开发集闸门"):
        promote_strategy(root, "v0.9-rules-fast", approved_by="张三")

    rollback_strategy(root, "v0.9-rules-fast", approved_by="李四")
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.9-rules-fast"
    entry = [e for e in current["change_log"] if e["to"] == "v0.9-rules-fast"][0]
    assert entry.get("gate_override"), "白名单回滚也要留痕"
    assert "历史基线回滚白名单" in entry["gate_override"][-1]


def test_cli_promote_path_refuses_ungated_draft(tmp_path, monkeypatch):
    """CLI `main.py promote` 走的是同一个 promote_strategy，闸门同样生效。"""
    from types import SimpleNamespace
    import main as cli_main

    root = _make_project(tmp_path)
    _rewrite_gate(root, None)
    monkeypatch.setattr(cli_main, "PROJECT_ROOT", root)
    with pytest.raises(ValueError, match="开发集闸门"):
        cli_main.cmd_promote(SimpleNamespace(version="v0.2", approved_by="张三", force=False))
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.1"

    cli_main.cmd_promote(SimpleNamespace(version="v0.2", approved_by="张三", force=True))
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.2"
