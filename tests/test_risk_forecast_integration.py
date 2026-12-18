"""RISK_FORECAST_ENABLED 可选接线的集成测试。

只验证 src/pipeline.py 中 risk_forecast 后处理的开关行为：
- 默认不开启，不加载预测模型；
- 模拟 LLM 即使显式开启也不运行预测；
- 可选成功时同时写入顶层 risk_forecast 与 config.risk_forecast，且不动 findings；
- 可选失败时写入 config.risk_forecast_error，原报告仍然落盘。

不联网。基线路径使用 MockLLM 的确定性响应；需要“非模拟”分支时改用
OfflineApiLLM（只把 mode 声明为 api，响应仍来自 MockLLM）。
"""

import json
import os
from pathlib import Path

import pytest

import risk_forecast
from llm import MockLLM
from pipeline import SafetyAnalysisPipeline

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STRATEGY_PATH = PROJECT_ROOT / "configs" / "strategy_current.json"


class OfflineApiLLM(MockLLM):
    """MockLLM 的离线响应 + is_simulated=False，用来进入可选后处理分支。"""

    mode = "api"


@pytest.fixture(autouse=True)
def _clear_forecast_env(monkeypatch):
    """每个用例都从“没有开关”开始，避免外部环境或 .env 污染默认分支。"""
    monkeypatch.delenv("RISK_FORECAST_ENABLED", raising=False)


def _image(tmp_path: Path) -> Path:
    # 文件名命中 MockLLM 的 ppe 规则，保证报告里有可比较的 findings。
    path = tmp_path / "ppe_demo.jpg"
    path.write_bytes(b"fake image bytes")
    return path


def _pipeline(tmp_path: Path, *, simulated: bool) -> SafetyAnalysisPipeline:
    pipeline = SafetyAnalysisPipeline(
        project_root=PROJECT_ROOT,
        strategy_path=STRATEGY_PATH,
        force_mock=True,
        analysis_mode="baseline",
    )
    # 与 tests/test_sensor_fusion_integration.py 相同：不读取本机仓库里的传感器事件。
    pipeline.project_root = tmp_path
    if not simulated:
        pipeline.llm = OfflineApiLLM()
    return pipeline


def _run(tmp_path: Path, out_name: str, *, simulated: bool):
    image = _image(tmp_path)
    return _pipeline(tmp_path, simulated=simulated).analyze(
        image, "chemistry_lab", tmp_path / out_name,
    )


def _read_report_json(out_dir: Path, sample_id: str = "ppe_demo") -> dict:
    return json.loads(
        (out_dir / f"{sample_id}_report.json").read_text(encoding="utf-8")
    )


def _spy_forecast(monkeypatch) -> dict:
    """记录预测模型是否被加载/调用，并保留真实预测结果。"""
    calls = {"load": [], "forecast": [], "results": []}
    original_load = risk_forecast.RiskForecaster.load
    original_forecast = risk_forecast.RiskForecaster.forecast

    def tracked_load(path):
        calls["load"].append(Path(path))
        return original_load(path)

    def tracked_forecast(self, report_dict):
        calls["forecast"].append(report_dict)
        result = original_forecast(self, report_dict)
        calls["results"].append(result)
        return result

    # 注意：analyze() 里是 `from risk_forecast import RiskForecaster`，
    # 补丁必须打在类的方法上，而不是 pipeline 模块的全局名。
    monkeypatch.setattr(risk_forecast.RiskForecaster, "load", tracked_load)
    monkeypatch.setattr(risk_forecast.RiskForecaster, "forecast", tracked_forecast)
    return calls


def test_forecast_is_skipped_when_env_unset(tmp_path, monkeypatch):
    """无 env 时不运行预测，即使 LLM 不是模拟模式。"""
    assert os.environ.get("RISK_FORECAST_ENABLED") is None
    calls = _spy_forecast(monkeypatch)

    report = _run(tmp_path, "out", simulated=False)

    assert calls["load"] == [] and calls["forecast"] == []
    assert report.risk_forecast == {}
    assert "risk_forecast" not in report.config
    assert "risk_forecast_error" not in report.config

    # AnalysisReport.risk_forecast 默认就是 {}，models.to_dict() 始终序列化该键；
    # 这里的“不写”指接线没有填充它，且 config 里没有任何预测记录。
    saved = _read_report_json(tmp_path / "out")
    assert saved["risk_forecast"] == {}
    assert "risk_forecast" not in saved["config"]
    assert "risk_forecast_error" not in saved["config"]


def test_simulated_llm_skips_forecast_even_when_env_enabled(tmp_path, monkeypatch):
    """mock/simulated 即使 env=1 也不加载预测模型、不写预测结果。"""
    monkeypatch.setenv("RISK_FORECAST_ENABLED", "1")
    calls = _spy_forecast(monkeypatch)
    image = _image(tmp_path)
    pipeline = _pipeline(tmp_path, simulated=True)
    assert pipeline.llm.is_simulated is True

    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out")

    assert calls["load"] == [] and calls["forecast"] == []
    assert report.risk_forecast == {}
    assert "risk_forecast" not in report.config
    assert "risk_forecast_error" not in report.config
    saved = _read_report_json(tmp_path / "out")
    assert saved["risk_forecast"] == {}
    assert "risk_forecast" not in saved["config"]


def test_enabled_forecast_populates_report_and_config_without_changing_findings(
    tmp_path, monkeypatch,
):
    """可选成功：顶层与 config 都写入预测，findings 与无开关对照完全一致。"""
    control = _run(tmp_path, "control", simulated=False)
    assert control.findings, "对照报告应有 findings 才能验证“不改 findings”"
    assert control.risk_forecast == {}

    monkeypatch.setenv("RISK_FORECAST_ENABLED", "1")
    calls = _spy_forecast(monkeypatch)
    report = _run(tmp_path, "enabled", simulated=False)

    assert len(calls["load"]) == 1
    assert calls["load"][0].name == "risk_forecast.json"
    assert len(calls["forecast"]) == 1
    assert len(calls["results"]) == 1
    forecast = report.risk_forecast
    assert forecast, "开启后顶层 risk_forecast 不应为空"
    assert report.config["risk_forecast"] == forecast
    assert calls["results"][0] == forecast
    assert "risk_forecast_error" not in report.config

    # 传给预测器的 findings 与最终 report / 对照报告三方一致。
    assert calls["forecast"][0]["findings"] == [f.to_dict() for f in control.findings]
    assert report.findings == control.findings
    assert [f.to_dict() for f in report.findings] == [f.to_dict() for f in control.findings]

    saved = _read_report_json(tmp_path / "enabled")
    assert saved["risk_forecast"] == forecast
    assert saved["config"]["risk_forecast"] == forecast
    assert saved["findings"] == [f.to_dict() for f in control.findings]


@pytest.mark.parametrize(
    ("failure_stage", "message"),
    [("load", "load exploded"), ("forecast", "forecast exploded")],
)
def test_forecast_failure_records_error_and_still_saves_report(
    tmp_path, monkeypatch, failure_stage, message,
):
    """加载或预测抛错都只记 config.risk_forecast_error，原报告照样落盘。"""
    control = _run(tmp_path, "control", simulated=False)
    assert control.findings

    monkeypatch.setenv("RISK_FORECAST_ENABLED", "1")
    if failure_stage == "load":
        def explode(path):
            raise RuntimeError(message)
        monkeypatch.setattr(risk_forecast.RiskForecaster, "load", explode)
    else:
        def explode(self, report_dict):
            raise RuntimeError(message)
        monkeypatch.setattr(risk_forecast.RiskForecaster, "forecast", explode)

    report = _run(tmp_path, "failed", simulated=False)

    expected = f"RuntimeError: {message}"
    assert report.risk_forecast == {}
    assert "risk_forecast" not in report.config
    assert report.config["risk_forecast_error"] == expected
    assert report.findings == control.findings

    out = tmp_path / "failed"
    saved = _read_report_json(out)
    assert saved["sample_id"] == "ppe_demo"
    assert saved["config"]["risk_forecast_error"] == expected
    assert "risk_forecast" not in saved["config"]
    assert saved["risk_forecast"] == {}
    assert saved["findings"] == [f.to_dict() for f in control.findings]
    assert (out / "ppe_demo_report.md").exists()


def test_unserializable_forecast_falls_back_without_breaking_report(tmp_path, monkeypatch):
    """预测返回不可 JSON 序列化值时不污染主报告，原报告仍正常落盘。"""
    control = _run(tmp_path, "control", simulated=False)
    monkeypatch.setenv("RISK_FORECAST_ENABLED", "1")

    def bad_forecast(self, report_dict):
        return {"bad": object()}

    monkeypatch.setattr(risk_forecast.RiskForecaster, "forecast", bad_forecast)
    report = _run(tmp_path, "bad_json", simulated=False)

    assert report.risk_forecast == {}
    assert "risk_forecast" not in report.config
    assert report.config["risk_forecast_error"].startswith("TypeError:")
    assert report.findings == control.findings
    saved = _read_report_json(tmp_path / "bad_json")
    assert saved["risk_forecast"] == {}
    assert "risk_forecast" not in saved["config"]
    assert saved["config"]["risk_forecast_error"].startswith("TypeError:")
    assert (tmp_path / "bad_json" / "ppe_demo_report.md").exists()
