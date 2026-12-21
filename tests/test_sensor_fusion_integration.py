"""传感器融合进入主流程的集成测试：不连接 MQTT，不调用真实模型。"""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import pipeline as pipeline_module
from evaluate import load_predictions
from pipeline import SafetyAnalysisPipeline
from sensor_fusion import SensorEvent


T0 = datetime(2026, 12, 11, 6, 0, tzinfo=timezone.utc)


def make_image(tmp_path: Path, name: str = "scene.jpg", seconds: float = 0.0) -> Path:
    path = tmp_path / name
    path.write_bytes(b"fake image")
    timestamp = (T0 + timedelta(seconds=seconds)).timestamp()
    os.utime(path, (timestamp, timestamp))
    return path


def gas_event(seconds: float = 0.0, zone: str = "fume_hood") -> SensorEvent:
    return SensorEvent(
        sensor_id="gas-1", type="gas_detector", value="alarm", unit="status",
        timestamp=T0 + timedelta(seconds=seconds), zone=zone,
        severity="high", source="fake_mqtt", quality=0.95,
    )


def make_pipeline(project_root: Path, tmp_path: Path, **kwargs) -> SafetyAnalysisPipeline:
    pipeline = SafetyAnalysisPipeline(
        project_root=project_root,
        strategy_path=project_root / "configs" / "strategy_current.json",
        force_mock=True,
        analysis_mode="baseline",
        **kwargs,
    )
    # 文件入口只在这个临时项目根目录下查找，避免开发者本机的事件文件影响测试。
    pipeline.project_root = tmp_path
    return pipeline


def only_fusion_finding(report):
    rows = [row for row in report.findings if row.fusion]
    assert len(rows) == 1, rows
    return rows[0]


def test_missing_sensor_file_skips_fusion_and_keeps_original_evaluation(
    tmp_path, project_root, monkeypatch,
):
    image = make_image(tmp_path, "ppe_demo.jpg")
    pipeline = make_pipeline(project_root, tmp_path)

    def unexpected_fusion(*_args, **_kwargs):
        raise AssertionError("无传感器文件时不应调用 fuse_events")

    monkeypatch.setattr(pipeline_module, "fuse_events", unexpected_fusion)
    out = tmp_path / "out"
    report = pipeline.analyze(image, "chemistry_lab", out)

    assert report.sensor_fusion == {}
    assert report.model_calls == 1
    assert [(row.risk_type, row.status) for row in report.findings] == [
        ("ppe_missing", "simulated")
    ]
    predictions = load_predictions(out)[image.stem]
    assert predictions["positive"] == {"ppe_missing"}
    assert predictions["invalid"] == set()


@pytest.mark.parametrize("via_constructor", [False, True])
def test_explicit_empty_sensor_events_skip_fusion(
    tmp_path, project_root, monkeypatch, via_constructor,
):
    image = make_image(tmp_path, "ppe_demo.jpg")
    pipeline = make_pipeline(
        project_root, tmp_path, sensor_events=[] if via_constructor else None,
    )

    def unexpected_fusion(*_args, **_kwargs):
        raise AssertionError("显式空传感器列表不应调用 fuse_events")

    monkeypatch.setattr(pipeline_module, "fuse_events", unexpected_fusion)
    report = pipeline.analyze(
        image, "chemistry_lab", tmp_path / "out",
        sensor_events=None if via_constructor else [],
    )

    assert report.sensor_fusion == {}
    assert [(row.risk_type, row.status) for row in report.findings] == [
        ("ppe_missing", "simulated")
    ]


@pytest.mark.parametrize("via_constructor", [False, True])
def test_explicit_high_gas_alarm_is_merged_and_serialized(
    tmp_path, project_root, via_constructor,
):
    image = make_image(tmp_path)
    events = [gas_event()]
    pipeline = make_pipeline(
        project_root, tmp_path, sensor_events=events if via_constructor else None,
    )
    out = tmp_path / "out"
    report = pipeline.analyze(
        image, "chemistry_lab", out,
        sensor_events=None if via_constructor else events,
    )

    finding = only_fusion_finding(report)
    assert (finding.risk_type, finding.severity, finding.status) == (
        "gas_exposure", "high", "uncertain"
    )
    assert finding.needs_human_review is True
    assert finding.rule_ids == ["HF-GAS-001"]
    assert finding.fusion["evidence_ids"] == ["sensor_1:gas-1"]
    assert report.config["sensor_events_source"] == "explicit"
    assert report.summary()["sensor_risk_count"] == 1
    assert report.sensor_fusion["observed_facts"][0]["sensor_id"] == "gas-1"
    assert report.sensor_fusion["missing_evidence"]
    assert report.sensor_fusion["recommended_check"]

    saved = json.loads((out / "scene_report.json").read_text(encoding="utf-8"))
    assert saved["sensor_fusion"]["inferred_risks"][0]["severity"] == "high"
    assert saved["findings"][0]["fusion"]["rule_id"] == "HF-GAS-001"
    markdown = (out / "scene_report.md").read_text(encoding="utf-8")
    assert "## 传感器融合" in markdown
    assert "### 缺失证据" in markdown
    assert "### 建议现场检查 / 处置" in markdown


class CapturingBaselineLLM:
    mode = "mock"
    model = "capture"
    is_simulated = True

    def __init__(self):
        self.calls = 0
        self.prompts = []

    def analyze_images(self, prompt, image_paths, task="perception"):
        self.calls += 1
        self.prompts.append(prompt)
        return {"scene_description": "空台面", "findings": [], "tool_requests": []}


def test_baseline_prompt_also_receives_sensor_alarm_context(tmp_path, project_root):
    image = make_image(tmp_path)
    pipeline = make_pipeline(project_root, tmp_path)
    pipeline.llm = CapturingBaselineLLM()

    pipeline.analyze(
        image, "chemistry_lab", tmp_path / "out", sensor_events=[gas_event()],
    )

    assert "传感器融合预警" in pipeline.llm.prompts[0]
    assert "HF-GAS-001" in pipeline.llm.prompts[0]


def test_sensor_events_file_is_loaded_when_not_explicit(tmp_path, project_root):
    image = make_image(tmp_path)
    event_path = tmp_path / "reports" / "sensor_events.json"
    event_path.parent.mkdir(parents=True)
    event_path.write_text(json.dumps({
        "sensor_events": [gas_event().to_dict()],
    }, ensure_ascii=False), encoding="utf-8")
    pipeline = make_pipeline(project_root, tmp_path)

    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out")

    finding = only_fusion_finding(report)
    assert (finding.risk_type, finding.severity, finding.status) == (
        "gas_exposure", "high", "uncertain"
    )
    assert report.config["sensor_events_source"] == str(event_path)


def test_invalid_sensor_file_is_not_silently_ignored(tmp_path, project_root):
    image = make_image(tmp_path)
    event_path = tmp_path / "reports" / "sensor_events.json"
    event_path.parent.mkdir(parents=True)
    event_path.write_text("{}", encoding="utf-8")
    pipeline = make_pipeline(project_root, tmp_path)

    with pytest.raises(ValueError, match="sensor_events"):
        pipeline.analyze(image, "chemistry_lab", tmp_path / "out")


def test_metadata_timestamp_is_preferred_over_mtime(tmp_path, project_root):
    image = make_image(tmp_path)
    captured_at = T0 + timedelta(hours=1)
    (tmp_path / "scene.metadata.json").write_text(json.dumps({
        "timestamp": captured_at.isoformat(),
    }), encoding="utf-8")
    pipeline = make_fusion_pipeline(tmp_path, project_root, visual_finding())

    report = pipeline.analyze(
        image, "chemistry_lab", tmp_path / "out",
        sensor_events=[gas_event(seconds=3600)],
    )

    finding = only_fusion_finding(report)
    assert (finding.severity, finding.status) == ("high", "confirmed")
    assert report.config["sensor_timestamp_quality"] == "metadata"
    assert report.config["sensor_observed_at"] == captured_at.isoformat()


def test_mtime_fallback_is_marked_and_cannot_confirm(tmp_path, project_root):
    image = make_image(tmp_path)
    pipeline = make_fusion_pipeline(tmp_path, project_root, visual_finding())

    report = pipeline.analyze(
        image, "chemistry_lab", tmp_path / "out", sensor_events=[gas_event()],
    )

    finding = only_fusion_finding(report)
    assert (finding.severity, finding.status) == ("high", "uncertain")
    visual_fact = next(row for row in report.sensor_fusion["observed_facts"] if row["kind"] == "visual")
    assert visual_fact["timestamp_quality"] == "fallback_mtime"
    assert visual_fact["timestamp_quality_score"] == 0.2
    assert any("mtime" in item for item in report.sensor_fusion["missing_evidence"])


def test_global_sensor_file_filters_sample_time_and_deduplicates_alarms(
    tmp_path, project_root,
):
    image = make_image(tmp_path)
    current = gas_event().to_dict()
    current["sample_id"] = "scene"
    duplicate = gas_event(seconds=5).to_dict()
    duplicate.update({"sample_id": "scene", "alarm_id": "alarm-1"})
    current["alarm_id"] = "alarm-1"
    other = gas_event().to_dict()
    other["sample_id"] = "other_sample"
    old = gas_event(seconds=-3600).to_dict()
    old["sample_id"] = "scene"
    event_path = tmp_path / "reports" / "sensor_events.json"
    event_path.parent.mkdir(parents=True)
    event_path.write_text(json.dumps({
        "sensor_events": [current, duplicate, other, old],
    }, ensure_ascii=False), encoding="utf-8")
    pipeline = make_pipeline(project_root, tmp_path)

    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out", timestamp=T0)

    finding = only_fusion_finding(report)
    assert (finding.severity, finding.status) == ("high", "uncertain")
    assert report.config["sensor_events_file_total"] == 4
    assert report.config["sensor_events_used"] == 2
    assert len(report.sensor_fusion["observed_facts"]) == 2


def test_global_sensor_file_without_current_sample_events_skips_fusion(
    tmp_path, project_root,
):
    image = make_image(tmp_path, "ppe_demo.jpg")
    other = gas_event().to_dict()
    other["sample_id"] = "other_sample"
    event_path = tmp_path / "reports" / "sensor_events.json"
    event_path.parent.mkdir(parents=True)
    event_path.write_text(json.dumps([other]), encoding="utf-8")
    pipeline = make_pipeline(project_root, tmp_path)

    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out", timestamp=T0)

    assert report.sensor_fusion == {}
    assert [(row.risk_type, row.status) for row in report.findings] == [
        ("ppe_missing", "simulated")
    ]
    assert report.config["sensor_events_used"] == 0


class FakeVisionLLM:
    mode = "api"
    model = "fake-vision"
    is_simulated = False

    def __init__(self, finding):
        self.finding = finding
        self.calls = 0
        self.prompts = []
        self.text_prompts = []

    def analyze_images(self, prompt, image_paths, task="perception"):
        self.calls += 1
        self.prompts.append(prompt)
        return {
            "scene_description": "现场有白色雾气",
            "findings": [dict(self.finding)],
            "tool_requests": [],
        }

    def complete_json(self, system, user):
        self.calls += 1
        self.text_prompts.append(user)
        return {"results": [{
            "index": 0, "severity": "high", "recommendation": "按现场程序复核",
            "confidence": 0.9, "uncertainty": "",
        }]}


def make_fusion_pipeline(tmp_path, project_root, finding):
    strategy_path = tmp_path / "strategy.json"
    strategy_path.write_text(json.dumps({
        "version": "sensor-integration-test",
        "risk_types": ["spill_or_obstruction", "normal"],
        "prompts": {},
        "agents": {
            "perception": {"combined_precheck": False},
            "analysis": {"use_llm": True},
            "review": {"use_llm": False, "evidence_rules": []},
        },
        "ablation": {
            "use_rules": False,
            "use_memory": False,
            "use_review_agent": False,
            "use_agent_tools": False,
            "use_risk_rules": False,
        },
    }, ensure_ascii=False), encoding="utf-8")
    pipeline = SafetyAnalysisPipeline(
        project_root=project_root, strategy_path=strategy_path,
        force_mock=True, analysis_mode="multi_agent",
    )
    pipeline.project_root = tmp_path
    pipeline.lab_item_recognizer = None
    pipeline.llm = FakeVisionLLM(finding)
    return pipeline


def visual_finding(**overrides):
    row = {
        "risk_type": "spill_or_obstruction",
        "severity": "high",
        "evidence": "可见白色雾气，怀疑气体泄漏",
        "location": "fume_hood",
        "confidence": 0.9,
        "uncertainty": "",
    }
    row.update(overrides)
    return row


def test_same_zone_and_time_fuses_and_prompt_receives_alarm_context(
    tmp_path, project_root,
):
    image = make_image(tmp_path)
    pipeline = make_fusion_pipeline(tmp_path, project_root, visual_finding())

    report = pipeline.analyze(
        image, "chemistry_lab", tmp_path / "out",
        sensor_events=[gas_event()], timestamp=T0,
    )

    finding = only_fusion_finding(report)
    assert (finding.severity, finding.status) == ("high", "confirmed")
    assert finding.fusion["time_delta_seconds"] == 0.0
    assert len(finding.fusion["evidence_ids"]) == 2
    visual_fact = next(row for row in report.sensor_fusion["observed_facts"] if row["kind"] == "visual")
    assert visual_fact["timestamp_quality"] == "explicit"
    assert visual_fact["timestamp_quality_score"] == 1.0
    assert report.config["sensor_timestamp_quality"] == "explicit"
    assert "传感器融合预警" in pipeline.llm.prompts[0]
    assert "HF-GAS-001" in pipeline.llm.prompts[0]
    assert "传感器融合预警" in pipeline.llm.text_prompts[0]


@pytest.mark.parametrize("seconds,zone", [(31.0, "fume_hood"), (0.0, "other_bench")])
def test_time_or_zone_mismatch_never_uses_visual_evidence(
    tmp_path, project_root, seconds, zone,
):
    image = make_image(tmp_path)
    pipeline = make_fusion_pipeline(tmp_path, project_root, visual_finding())

    report = pipeline.analyze(
        image, "chemistry_lab", tmp_path / "out",
        sensor_events=[gas_event(seconds=seconds, zone=zone)],
    )

    rows = [row for row in report.findings if row.fusion]
    gas_rows = [row for row in rows if row.risk_type == "gas_exposure"]
    assert len(gas_rows) == 1, rows
    finding = gas_rows[0]
    assert (finding.severity, finding.status) == ("high", "uncertain")
    assert finding.fusion["evidence_ids"] == ["sensor_1:gas-1"]
    assert any("未关联到同区同时窗传感器" in item for item in report.sensor_fusion["missing_evidence"])
    # 时间/区域不匹配的视觉异常不再因「有传感器」而被静默丢弃：作为独立的
    # uncertain 视觉风险保留，但绝不能并入 gas 证据。
    visual_rows = [row for row in rows if row.risk_type == "visual_inferred_risk"]
    assert len(visual_rows) == 1, rows
    assert visual_rows[0].status == "uncertain"
    assert "sensor_1:gas-1" not in visual_rows[0].fusion["evidence_ids"]


def test_normal_vlm_result_does_not_downgrade_high_sensor_alarm(
    tmp_path, project_root,
):
    image = make_image(tmp_path)
    pipeline = make_fusion_pipeline(
        tmp_path, project_root,
        visual_finding(risk_type="normal", evidence="现场无异常"),
    )

    report = pipeline.analyze(
        image, "chemistry_lab", tmp_path / "out", sensor_events=[gas_event()],
    )

    finding = only_fusion_finding(report)
    assert (finding.severity, finding.status) == ("high", "uncertain")
    assert finding.fusion["evidence_ids"] == ["sensor_1:gas-1"]
