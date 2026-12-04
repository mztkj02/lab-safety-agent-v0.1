"""漏报进入自进化闭环的回归测试。

对应三件事：
1. 开发集上的漏报要能变成纠错案例（早前被直接跳过，进化只会修误报）；
2. analyze_cases 要统计漏报，并用「漏报」的口径生成说明，而不是把它写成误报；
3. 闸门要拦「F1 涨了但漏报变差」的候选版本，并支持绝对目标。
"""

import json
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
for path in (SRC, SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from self_evolution import (  # noqa: E402
    EvolutionAgent,
    analyze_cases,
    promote_strategy,
    record_gate_decision,
)


# ---------------------------------------------------------------- 案例生成


def _write_report(reports_dir: Path, sample_id: str, risk_types: list[str]) -> None:
    reports_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "sample_id": sample_id,
        "input_path": f"data/web_raw/{sample_id}.jpg",
        "strategy_version": "v0.1",
        "findings": [
            {"risk_type": name, "status": "confirmed", "severity": "medium", "evidence": "示例"}
            for name in risk_types
        ],
    }
    (reports_dir / f"{sample_id}_report.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )


def test_miss_becomes_case_with_kind_miss(tmp_path):
    from run_experiment import _collect_cases_from_predictions

    reports = tmp_path / "reports"
    _write_report(reports, "s_miss", [])
    _write_report(reports, "s_fp", ["ppe_missing"])
    _write_report(reports, "s_wrong", ["food_or_drink"])

    samples = [
        {"sample_id": "s_miss", "risk_type": "spill_or_obstruction"},
        {"sample_id": "s_fp", "risk_type": "normal"},
        {"sample_id": "s_wrong", "risk_type": "reagent_management"},
    ]
    cases = _collect_cases_from_predictions(samples, reports)
    by_kind = {c["kind"]: c for c in cases}

    miss = by_kind["miss"]
    assert miss["original_risk_type"] == "normal"
    assert miss["correct_risk_type"] == "spill_or_obstruction"
    assert "漏报" in miss["note"]
    assert by_kind["false_positive"]["correct_risk_type"] == "normal"
    assert by_kind["misclass"]["correct_risk_type"] == "reagent_management"


def test_analyze_cases_counts_misses_and_words_them_right(tmp_path):
    root = tmp_path / "proj"
    (root / "memory").mkdir(parents=True)
    cases = [
        {"original_risk_type": "normal", "correct_risk_type": "spill_or_obstruction",
         "kind": "miss", "note": "开发集标注为 spill，系统没有报出任何风险"},
        {"original_risk_type": "ppe_missing", "correct_risk_type": "normal",
         "kind": "false_positive", "note": "实际有人戴了护目镜"},
    ]
    (root / "memory" / "cases.json").write_text(json.dumps(cases, ensure_ascii=False),
                                                encoding="utf-8")

    analysis = analyze_cases(root)
    assert analysis["miss_count"] == 1
    assert analysis["false_positive_count"] == 1
    kinds = {row["corrected"]: row["kind"] for row in analysis["confusion_pairs"]}
    assert kinds["spill_or_obstruction"] == "miss"

    proposal = EvolutionAgent({}, llm=None)._propose_rule_based(analysis)
    miss_note = next(v for k, v in proposal["risk_type_notes"].items() if "spill" in k)
    assert "漏报" in miss_note, "漏报案例要写成漏报，不能套用误报话术"
    assert "漏报 1 条" in proposal["diagnosis"]


# ---------------------------------------------------------------- 闸门


def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for name in ("configs", "versions", "rules"):
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / "rules" / "lab_safety_rules.json").write_text("[]", encoding="utf-8")
    current = {"version": "v0.1", "risk_types": ["ppe_missing"],
               "change_log": [{"from": "none", "to": "v0.1", "status": "active"}]}
    draft = {"version": "v0.2", "risk_types": ["ppe_missing"],
             "change_log": [{"from": "v0.1", "to": "v0.2",
                             "status": "pending_human_confirmation"}]}
    (root / "versions" / "strategy_v0.1.json").write_text(json.dumps(current), encoding="utf-8")
    (root / "versions" / "strategy_v0.2.json").write_text(json.dumps(draft), encoding="utf-8")
    (root / "configs" / "strategy_current.json").write_text(json.dumps(current), encoding="utf-8")
    return root


def _metrics(f1: float, fpr: float, miss: float) -> dict:
    return {"macro": {"f1": f1}, "false_positive_rate": fpr, "miss_rate": miss}


def test_gate_records_miss_rate_and_rejects_miss_regression(tmp_path):
    root = _make_project(tmp_path)
    draft = root / "versions" / "strategy_v0.2.json"
    before = _metrics(0.70, 0.08, 0.05)
    after = _metrics(0.78, 0.07, 0.20)  # F1 涨了，但漏报从 5% 掉到 20%

    decision = record_gate_decision(root, draft, before, after, accepted=False, reviewer="张三")
    assert decision["dev_miss_before"] == 0.05
    assert decision["dev_miss_after"] == 0.2
    assert "漏报" in decision["detail_note"]

    data = json.loads(draft.read_text(encoding="utf-8"))
    entry = data["change_log"][0]
    assert entry["status"] == "rejected_by_dev_gate"
    assert entry["dev_metrics"]["accepted"] is False


def test_gate_rejects_when_absolute_target_missed(tmp_path):
    root = _make_project(tmp_path)
    draft = root / "versions" / "strategy_v0.2.json"
    before = _metrics(0.70, 0.12, 0.12)
    after = _metrics(0.75, 0.11, 0.11)  # 都在变好，但都没进 10%

    decision = record_gate_decision(root, draft, before, after, accepted=False,
                                    reviewer="张三", abs_target=0.10)
    assert "绝对目标" in decision["detail_note"]
    assert decision["abs_target"] == 0.10


def test_promote_rejects_unspecified_approver(tmp_path):
    root = _make_project(tmp_path)
    with pytest.raises(ValueError, match="unspecified"):
        promote_strategy(root, "v0.2", approved_by="unspecified")
    promote_strategy(root, "v0.2", approved_by="unspecified", force=True)  # 豁免路径仍可用


def test_auto_evolve_accepts_cli_kwargs():
    """`--auto-evolve` 曾经整条链路跑不起来：main() 把 workers 一起塞进 **kw，
    而 auto_evolve 没有这个参数，直接 TypeError。这条测试守住调用签名。"""
    import inspect

    from run_experiment import auto_evolve

    params = inspect.signature(auto_evolve).parameters
    for name in ("workers", "sleep", "resume", "gate_miss_margin", "gate_abs_target"):
        assert name in params, f"auto_evolve 缺少参数 {name}"
