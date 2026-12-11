"""自进化第二轮（failed_samples 透传 + gate_margin 收紧）的回归测试。

对应两处并行改动：
1. record_gate_decision 新增 failed_samples 参数，写进返回的 decision 和
   versions/ 里草案的 change_log.dev_metrics，让闸门记录「哪些样本错了」；
2. run_experiment.auto_evolve 的 gate_margin 默认值从 0.0 收紧到 0.02，
   避免「F1 几乎没动也自动晋升」。
"""

import inspect
import json
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
for path in (SRC, SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from self_evolution import record_gate_decision  # noqa: E402


_FAILED = [{"sample_id": "s1", "truth": "normal", "predicted": "ppe_missing"}]


def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    (root / "configs").mkdir(parents=True)
    (root / "versions").mkdir()
    v1 = {
        "version": "v0.1",
        "risk_types": ["ppe_missing"],
        "change_log": [{"from": "none", "to": "v0.1", "status": "active"}],
    }
    v2 = {
        "version": "v0.2",
        "risk_types": ["ppe_missing"],
        "change_log": [{"from": "v0.1", "to": "v0.2", "status": "pending_human_confirmation"}],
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


def test_gate_decision_records_failed_samples(tmp_path):
    """传入 failed_samples 时，decision 与版本文件里的 dev_metrics 都要带上。"""
    root = _make_project(tmp_path)
    draft = root / "versions" / "strategy_v0.2.json"
    before = {"macro": {"f1": 0.50}}
    after = {"macro": {"f1": 0.55}}

    decision = record_gate_decision(
        root, draft, before, after, accepted=True, reviewer="王五",
        failed_samples=_FAILED,
    )

    assert decision["failed_samples"] == _FAILED, "返回的 decision 要包含 failed_samples"

    data = json.loads(draft.read_text(encoding="utf-8"))
    entry = data["change_log"][0]
    assert entry["dev_metrics"]["failed_samples"] == _FAILED, (
        "versions/ 里草案的 change_log.dev_metrics 也要写入 failed_samples"
    )


def test_gate_decision_defaults_to_empty_failed_samples(tmp_path):
    """不传 failed_samples（走默认值）不能报错，且应为空列表。"""
    root = _make_project(tmp_path)
    draft = root / "versions" / "strategy_v0.2.json"
    before = {"macro": {"f1": 0.50}}
    after = {"macro": {"f1": 0.55}}

    decision = record_gate_decision(root, draft, before, after, accepted=True, reviewer="王五")

    assert decision["failed_samples"] == []


def test_auto_evolve_default_gate_margin_is_002():
    """gate_margin 默认值收紧到 0.02：F1 几乎没动不许自动晋升。"""
    from run_experiment import auto_evolve

    params = inspect.signature(auto_evolve).parameters
    assert "gate_margin" in params, "auto_evolve 缺少 gate_margin 参数"
    assert params["gate_margin"].default == 0.02


def _write_report(reports_dir: Path, sample_id: str, risk_types: list[str]) -> None:
    """造一个最小报告文件（findings 全部 confirmed），供失败样本收集测试用。"""
    reports_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "sample_id": sample_id,
        "findings": [
            {"risk_type": rt, "status": "confirmed", "severity": "medium", "evidence": "示例"}
            for rt in risk_types
        ],
    }
    (reports_dir / f"{sample_id}_report.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )


def test_collect_failed_samples_judgement(tmp_path):
    """覆盖 _collect_failed_samples 的判定本体：判对不记、误报/漏报/误判/缺报告都记。"""
    from run_experiment import _collect_failed_samples

    reports = tmp_path / "reports"
    _write_report(reports, "s_ok_normal", [])
    _write_report(reports, "s_fp", ["ppe_missing"])
    _write_report(reports, "s_hit", ["spill_or_obstruction"])
    _write_report(reports, "s_miss", [])
    _write_report(reports, "s_wrong", ["food_or_drink"])
    # s_missing_report 不写报告，模拟 run_group 中断/resume 边界下缺报告的样本

    samples = [
        {"sample_id": "s_ok_normal", "risk_type": "normal"},
        {"sample_id": "s_fp", "risk_type": "normal"},
        {"sample_id": "s_hit", "risk_type": "spill_or_obstruction"},
        {"sample_id": "s_miss", "risk_type": "spill_or_obstruction"},
        {"sample_id": "s_wrong", "risk_type": "spill_or_obstruction"},
        {"sample_id": "s_missing_report", "risk_type": "spill_or_obstruction"},
    ]

    failed = _collect_failed_samples(samples, reports)
    got = {f["sample_id"]: f["predicted"] for f in failed}

    assert "s_ok_normal" not in got, "normal + 无 findings = 判对，不能记失败"
    assert got["s_fp"] == "ppe_missing", "normal + 报风险 = 误报"
    assert "s_hit" not in got, "truth=A 且 predicted={A} = 判对"
    assert got["s_miss"] == "", "truth=A 且空预测 = 漏报，predicted 记空串"
    assert got["s_wrong"] == "food_or_drink", "truth=A 且报 B = 误判"
    assert got["s_missing_report"] == "<missing_report>", "缺报告的风险样本要进清单"
