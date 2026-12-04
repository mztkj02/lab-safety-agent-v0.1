"""可复现性测试：同一输入跑两次，结论必须一致（模拟模式，无需 API Key）。

为什么单独一个文件：报告里所有数字都建立在"同样的输入得到同样的结论"上，
如果跑两次结果不一样，任何对比实验都不成立。这里锁住两件事：
1. 识别流程在模拟模式下是确定性的（去掉耗时、时间戳这些天然会变的字段）；
2. 评测函数对同一批预测给出同样的指标。
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from evaluate import evaluate_run, load_costs, load_predictions  # noqa: E402
from pipeline import SafetyAnalysisPipeline  # noqa: E402

SAMPLES = [
    "data/synth/synth_flammable_near_heat_01.jpg",
    "data/synth/synth_confuse_01.jpg",
    "data/synth/synth_ppe_missing_01.jpg",
]


def _stable(report: dict) -> dict:
    """去掉天然会变的字段（耗时、生成时间、会话 id），只留结论。"""
    keep = {
        "sample_id", "scenario", "mode", "analysis_mode", "strategy_version",
        "frame_count", "model_calls", "tool_calls", "findings", "conflicts", "analysis_errors",
    }
    return {k: report.get(k) for k in keep}


@pytest.mark.parametrize("relative", SAMPLES)
def test_pipeline_is_deterministic(tmp_path, relative, monkeypatch):
    # 别把测试的工具调用写进仓库的 reports/tool_calls.jsonl
    monkeypatch.setenv("SAFETY_TOOL_LOG", str(tmp_path / "tool_calls.jsonl"))
    path = ROOT / relative
    if not path.exists():
        pytest.skip(f"缺少样本 {relative}")

    runs = []
    for round_idx in range(2):
        out = tmp_path / f"r{round_idx}"
        pipeline = SafetyAnalysisPipeline(
            project_root=ROOT,
            strategy_path=ROOT / "configs" / "strategy_current.json",
            force_mock=True,
            max_video_frames=2,
        )
        report = pipeline.analyze(path, scenario="chemistry_lab", output_dir=out)
        runs.append(_stable(report.to_dict() if hasattr(report, "to_dict") else report))

    assert runs[0] == runs[1], "同一输入两次分析的结论不一致"


def test_evaluate_is_deterministic(tmp_path):
    for idx in range(3):
        (tmp_path / f"s{idx}_report.json").write_text(json.dumps({
            "sample_id": f"s{idx}",
            "findings": [{"risk_type": "ppe_missing", "status": "confirmed"}],
            "model_calls": 2,
            "tool_calls": 1,
        }, ensure_ascii=False), encoding="utf-8")

    labels = {"s0": {"ppe_missing"}, "s1": {"normal"}, "s2": {"ppe_missing"}}
    preds = load_predictions(tmp_path)
    costs = load_costs(tmp_path)
    first = evaluate_run(labels, preds, costs)
    second = evaluate_run(labels, preds, costs)
    assert first == second
    # bootstrap 用固定种子，两次必须一样
    assert first["bootstrap"] == second["bootstrap"]
