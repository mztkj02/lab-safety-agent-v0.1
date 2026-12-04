"""评测口径的回归测试：报告目录递归、id 归一、成本分母。"""

import json
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from evaluate import (  # noqa: E402
    evaluate_run,
    load_costs,
    normalize_sample_id,
    load_predictions,
)


def _write_report(path: Path, sample_id: str, findings, *, model_calls=2, tool_calls=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "sample_id": sample_id,
        "findings": findings,
        "analysis_errors": [],
        "duration_ms": 100,
        "model_calls": model_calls,
        "tool_calls": tool_calls,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_normalize_sample_id_strips_web_prefix():
    assert normalize_sample_id("web_8851786") == "8851786"
    assert normalize_sample_id(" synth_01 ") == "synth_01", "同时会去掉首尾空白"
    assert normalize_sample_id("") == ""


def test_load_predictions_reads_nested_session_dirs(tmp_path):
    """Web 端报告在 reports/sessions/<id>/ 下，评测必须能读到。"""
    _write_report(
        tmp_path / "sessions" / "20261129_101010_demo" / "20261129_101010_demo_report.json",
        "20261129_101010_demo",
        [{"risk_type": "ppe_missing", "status": "confirmed"}],
    )
    _write_report(
        tmp_path / "sessions" / "sub" / "web_123_report.json",
        "web_123",
        [{"risk_type": "food_or_drink", "status": "rejected"},
         {"risk_type": "spill_or_obstruction", "status": "uncertain"}],
    )

    preds = load_predictions(tmp_path)
    # 历史 Web 报告名带 YYYYMMDD_HHMMSS_ 前缀，必须剥掉才能和标注 CSV 对上；
    # 否则界面上点"评测"会得到 100% 漏报（这是审计里最严重的一条）。
    assert "demo" in preds
    assert preds["demo"]["positive"] == {"ppe_missing"}
    # 前缀在读取时就归一，避免评测与成本两套 id
    assert "123" in preds
    assert preds["123"]["rejected"] == {"food_or_drink"}
    assert preds["123"]["abstain"] == {"spill_or_obstruction"}

    costs = load_costs(tmp_path)
    assert set(costs) == {"demo", "123"}


def test_cost_average_uses_the_same_samples_as_pr(tmp_path):
    """成本分母必须与参与 P/R 的样本一致：不在标注里的报告不该拉低平均值。"""
    _write_report(tmp_path / "a_report.json", "a", [], model_calls=2, tool_calls=1)
    _write_report(tmp_path / "b_report.json", "b", [], model_calls=4, tool_calls=3)
    _write_report(tmp_path / "c_report.json", "c", [], model_calls=40, tool_calls=30)

    labels = {"a": {"normal"}, "b": {"ppe_missing"}}
    metrics = evaluate_run(labels, load_predictions(tmp_path), load_costs(tmp_path))

    assert metrics["cost"]["cost_sample_count"] == 2
    assert metrics["cost"]["avg_model_calls"] == 3.0
    assert metrics["cost"]["avg_tool_calls"] == 2.0


def test_false_positive_rate_on_normal_uses_normal_denominator(tmp_path):
    _write_report(tmp_path / "n1_report.json", "n1",
                  [{"risk_type": "food_or_drink", "status": "confirmed"}])
    _write_report(tmp_path / "n2_report.json", "n2", [])
    _write_report(tmp_path / "r1_report.json", "r1", [])

    labels = {"n1": {"normal"}, "n2": {"normal"}, "r1": {"ppe_missing"}}
    metrics = evaluate_run(labels, load_predictions(tmp_path), None)

    assert metrics["normal_samples"] == 2
    assert metrics["false_positive_rate_on_normal"] == 0.5
    # 旧口径的分母是全部 3 个样本
    assert metrics["false_positive_rate"] == round(1 / 3, 4)

def test_failed_samples_are_excluded_from_metrics(tmp_path):
    """分析失败的样本不能算成「没发现风险」，否则漏报率被系统性低估。"""
    import json

    def write(name, findings, errors):
        (tmp_path / f"{name}_report.json").write_text(json.dumps({
            "sample_id": name, "findings": findings,
            "analysis_errors": errors, "model_calls": 1, "tool_calls": 0,
        }, ensure_ascii=False), encoding="utf-8")

    write("ok1", [{"risk_type": "ppe_missing", "status": "confirmed"}], [])
    write("bad1", [], ["感知调用失败：timeout"])
    labels = {"ok1": {"ppe_missing"}, "bad1": {"ppe_missing"}}
    metrics = evaluate_run(labels, load_predictions(tmp_path), load_costs(tmp_path))

    assert metrics["failed_samples"] == 1
    assert metrics["sample_count"] == 1, "失败样本不参与 P/R 分母"
    assert metrics["totals"]["tp"] == 1
    assert metrics["totals"]["fn"] == 0
