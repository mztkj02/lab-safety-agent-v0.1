# -*- coding: utf-8 -*-
"""W3-EV-11..28 P2 的回归测试（先红后绿）。"""
from __future__ import annotations

import csv
import json
import sys
import types
from pathlib import Path

import pytest
from PIL import Image

import abstention_confidence_gate as gate
import calibration
import evaluate
import external_agreement as ea
import lab_yolo
import model_zoo as mz
import toolkit
from tools import CaseMemory, SafetyRuleRetriever, ToolLogger


# --------------------------------------------------------------------------- helpers


def _write_report(directory: Path, sample_id: str, findings=None, **extra) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    payload = {"sample_id": sample_id, "findings": findings or []}
    payload.update(extra)
    path = directory / f"{sample_id}_report.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _write_labels(path: Path, rows) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["sample_id", "risk_type"])
        writer.writerows(rows)


def _registry(project_root: Path, tmp_path: Path, **kwargs) -> toolkit.ToolRegistry:
    return toolkit.ToolRegistry(
        project_root,
        ToolLogger(tmp_path / "tool_calls.jsonl"),
        SafetyRuleRetriever(project_root / "rules" / "lab_safety_rules.json"),
        CaseMemory(tmp_path / "cases.json"),
        tmp_path / "tools",
        **kwargs,
    )


def _guard(**overrides):
    data = {
        "status": "ok",
        "needs_human_review": False,
        "violations": {},
        "inventory": [],
        "class_checks": {
            "ppe_missing": {"state": "checked_not_found", "valid_object_ids": []},
            "food_or_drink": {"state": "checked_not_found", "valid_object_ids": []},
        },
        "risk_candidates": [],
    }
    data.update(overrides)
    return data


class _FakeTensor(list):
    def tolist(self):
        return list(self)


class _FakeBox:
    def __init__(self, class_id: int, confidence: float, bbox):
        self.cls = [class_id]
        self.conf = [confidence]
        self.xyxy = [_FakeTensor(bbox)]


class _FakeResult:
    def __init__(self, names, rows):
        self.names = names
        self.boxes = [_FakeBox(idx, conf, bbox) for idx, conf, bbox in rows]


class _FakeModel:
    def __init__(self, result):
        self.result = result
        self.calls = 0

    def predict(self, *_args, **_kwargs):
        self.calls += 1
        return [self.result]


def _thresholds(path: Path) -> Path:
    path.write_text(json.dumps({"default": 0.25, "classes": {}}), encoding="utf-8")
    return path


# --------------------------------------------------------------------------- W3-EV-11


def test_w3_ev_11_distributions_use_only_complete_case_ids(tmp_path, monkeypatch):
    """分布表只统计四条件齐全的 ids，分母才等于 n_images。"""
    records = [{"id": x} for x in ("r1", "r2", "r3")]

    def fake_run(model, recs, mode, experience, **_kwargs):
        ids = [r["id"] for r in recs]
        if model == "m2" and mode == "with_exp":
            ids = ids[:-1]  # r3 缺一票
            return {"preds": {i: "normal" for i in ids}, "errors": {"r3": "failed"}}
        return {"preds": {i: "normal" for i in ids}, "errors": {}}

    monkeypatch.setattr(ea, "load_external_records", lambda limit=0: records)
    monkeypatch.setattr(ea, "run_mode", fake_run)
    monkeypatch.setattr(ea.ev, "load_experience", lambda: {})
    monkeypatch.setattr(ea, "REPORT_DIR", tmp_path / "external")

    rc = ea.main(["--models", "m1,m2"])
    assert rc == 0
    payload = json.loads(next((tmp_path / "external").glob("external_*.json")).read_text(encoding="utf-8"))
    assert payload["meta"]["n_images"] == 2
    for model in ("m1", "m2"):
        for mode in ea.MODES:
            assert sum(payload["distributions"][model][mode].values()) == 2


# --------------------------------------------------------------------------- W3-EV-12


@pytest.mark.parametrize("names", ["same,same", "only-one"])
def test_w3_ev_12_evaluate_rejects_duplicate_or_count_mismatched_names(tmp_path, monkeypatch, names):
    labels = tmp_path / "labels.csv"
    _write_labels(labels, [("a", "normal")])
    dirs = [tmp_path / "x" / "reports", tmp_path / "y" / "reports"]
    for d in dirs:
        d.mkdir(parents=True)
    monkeypatch.setattr(sys, "argv", [
        "evaluate.py", "--labels", str(labels), "--reports", *map(str, dirs),
        "--names", names, "--out-json", str(tmp_path / "out.json"),
    ])
    with pytest.raises(SystemExit):
        evaluate.main()


def test_w3_ev_12_evaluate_rejects_duplicate_default_basenames(tmp_path, monkeypatch):
    labels = tmp_path / "labels.csv"
    _write_labels(labels, [("a", "normal")])
    dirs = [tmp_path / "x" / "reports", tmp_path / "y" / "reports"]
    for d in dirs:
        d.mkdir(parents=True)
    monkeypatch.setattr(sys, "argv", [
        "evaluate.py", "--labels", str(labels), "--reports", *map(str, dirs),
    ])
    with pytest.raises(SystemExit):
        evaluate.main()


# --------------------------------------------------------------------------- W3-EV-13


def test_w3_ev_13_missing_reason_is_invalid_and_not_executed(tmp_path, project_root):
    seen = []

    def fake_execute(req, _image):
        seen.append(req)
        return toolkit.ToolResult(tool=req["tool"], args=req.get("args") or {}, ok=True,
                                  observation="executed", summary="executed")

    registry = _registry(project_root, tmp_path)
    registry.execute = fake_execute  # type: ignore[method-assign]
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"x")
    obs, _images, calls = registry.execute_all(
        [{"tool": "search_rules", "args": {"query": "ppe"}}], image,
    )
    assert seen == []
    assert calls[0]["ok"] is False
    assert calls[0]["reason_missing"] is True
    assert "reason" in calls[0]["summary"].lower() or "reason" in obs.lower()
    assert "缺少" in obs


# --------------------------------------------------------------------------- W3-EV-14


def test_w3_ev_14_read_text_passes_min_score_on_every_call(tmp_path, project_root, monkeypatch):
    registry = _registry(project_root, tmp_path)
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"x")
    seen = []

    class FakeOcr:
        available = True
        min_score = 0.5

        def read(self, _rgb, min_score=None):
            seen.append(min_score)
            return [{"text": "label", "score": 0.8, "box": [0, 0, 1, 1]}]

    engine = FakeOcr()
    registry._ocr_engine = engine
    monkeypatch.setitem(sys.modules, "ocr_cn", types.SimpleNamespace(CnOcr=FakeOcr))
    monkeypatch.setattr(registry, "_vision_ready", lambda: True)
    monkeypatch.setattr(registry, "_load_rgb", lambda _path: None)
    registry._read_text({"min_score": 0.5}, image)
    registry._read_text({"min_score": 0.9}, image)
    assert seen == [0.5, 0.9]
    # 旧实现挂名为 min_score 的引擎参数，第二次请求不会传 0.9。


# --------------------------------------------------------------------------- W3-EV-15


def test_w3_ev_15_crop_rgba_png_end_to_end(tmp_path, project_root):
    registry = _registry(project_root, tmp_path)
    image = tmp_path / "shot.png"
    Image.new("RGBA", (80, 60), (255, 0, 0, 128)).save(image)
    result = registry.execute({
        "tool": "crop_region",
        "args": {"left": 0.1, "top": 0.1, "right": 0.9, "bottom": 0.9, "tag": "rgba"},
    }, image)
    assert result.ok is True, result.observation
    assert result.new_images and Path(result.new_images[0]).exists()


# --------------------------------------------------------------------------- W3-EV-16


def test_w3_ev_16_default_yolo_weights_are_project_relative(tmp_path):
    path = toolkit._default_yolo_weights(tmp_path)
    assert Path(path).is_relative_to(tmp_path) or str(path).startswith(str(tmp_path))


# --------------------------------------------------------------------------- W3-EV-17


def test_w3_ev_17_execute_all_fifth_request_is_rejected_with_feedback(tmp_path, project_root):
    executed = []

    def fake_execute(req, _image):
        executed.append(req)
        return toolkit.ToolResult(tool=req["tool"], args=req.get("args") or {}, ok=True,
                                  observation="ok", summary="ok")

    registry = _registry(project_root, tmp_path)
    registry.execute = fake_execute  # type: ignore[method-assign]
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"x")
    reqs = [{"tool": "search_rules", "args": {"query": f"q{i}"}, "reason": "check"} for i in range(5)]
    obs, _images, calls = registry.execute_all(reqs, image)
    assert len(executed) == 4
    assert len(calls) == 5
    assert calls[-1]["ok"] is False
    assert "4" in calls[-1]["summary"] + obs
    assert obs.count("[search_rules]") == 5


# --------------------------------------------------------------------------- W3-EV-18


def test_w3_ev_18_expert_route_applies_hard_overrides(tmp_path, project_root):
    weights = tmp_path / "base.pt"
    weights.write_bytes(b"x")
    detector = lab_yolo.LabYoloDetector(weights, thresholds_path=_thresholds(tmp_path / "th.json"),
                                        review_queue=False)
    result = _FakeResult({0: "vessel"}, [(0, 0.9, [0, 0, 10, 10])])
    model = _FakeModel(result)
    detector._expert_models = {"yolo": ("yolo", model, {"vessel"}, False, 640)}  # type: ignore[assignment]
    detector._load = lambda: types.SimpleNamespace(names={0: "vessel"})  # type: ignore[method-assign]
    detector._load_overrides = lambda: {"vessel": "beaker"}  # type: ignore[method-assign]
    detector._postprocess = lambda dets, _image: dets  # type: ignore[method-assign]

    detections = detector._detect_expert(tmp_path / "frame.jpg")
    assert [d["label"] for d in detections] == ["beaker"]


# --------------------------------------------------------------------------- W3-EV-19


def test_w3_ev_19_review_queue_rotates_and_clears_error(tmp_path):
    detector = lab_yolo.LabYoloDetector(
        tmp_path / "base.pt", thresholds_path=_thresholds(tmp_path / "th.json"),
        review_queue_path=tmp_path / "review.jsonl", review_queue_max_bytes=900,
    )
    detection = {"label": "beaker", "confidence": 0.1, "bbox_xyxy": [0, 0, 10, 10]}
    for idx in range(20):
        detector._queue_review(tmp_path / f"image{idx}.jpg", detection, "below_threshold")
    assert (tmp_path / "review.jsonl").exists()
    assert (tmp_path / "review.jsonl.1").exists(), "写满后应轮转到 .1，而不是永久停写"
    assert detector.review_queue_error == ""


def test_w3_ev_19_review_queue_deduplicates_same_detection(tmp_path):
    detector = lab_yolo.LabYoloDetector(
        tmp_path / "base.pt", thresholds_path=_thresholds(tmp_path / "th.json"),
        review_queue_path=tmp_path / "review.jsonl", review_queue_max_bytes=100000,
    )
    detection = {"label": "beaker", "confidence": 0.1, "bbox_xyxy": [0, 0, 10, 10]}
    image = tmp_path / "same.jpg"
    detector._queue_review(image, detection, "below_threshold")
    detector._queue_review(image, detection, "below_threshold")
    lines = [l for l in (tmp_path / "review.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1


# --------------------------------------------------------------------------- W3-EV-20


def test_w3_ev_20_expert_router_skips_missing_branch(tmp_path, monkeypatch):
    present = tmp_path / "present.pt"
    present.write_bytes(b"x")
    config = {
        "branches": {
            "missing": {"kind": "yolo", "weights": str(tmp_path / "missing.pt"), "classes": ["ppe_missing"]},
            "present": {"kind": "yolo", "weights": str(present), "classes": ["ppe_missing"]},
        }
    }
    cfg = tmp_path / "expert.json"
    cfg.write_text(json.dumps(config), encoding="utf-8")
    monkeypatch.setenv("SAFETY_LAB_YOLO_EXPERT_CONFIG", str(cfg))

    class FakeYOLO:
        def __init__(self, path):
            if not Path(path).exists():
                raise FileNotFoundError(path)
            self.path = path

    fake_ultralytics = types.ModuleType("ultralytics")
    fake_ultralytics.YOLO = FakeYOLO
    monkeypatch.setitem(sys.modules, "ultralytics", fake_ultralytics)
    fake_torch = types.ModuleType("torch")
    fake_torch.cuda = types.SimpleNamespace(is_available=lambda: False)
    monkeypatch.setitem(sys.modules, "torch", fake_torch)

    detector = lab_yolo.LabYoloDetector(tmp_path / "base.pt", thresholds_path=_thresholds(tmp_path / "th.json"),
                                        review_queue=False)
    models = detector._load_expert()
    assert set(models) == {"present"}, "一个分支缺权重不应拖垮其它可用分支"


def test_w3_ev_20_fallback_success_clears_stale_error(tmp_path, monkeypatch):
    weights = tmp_path / "base.pt"
    weights.write_bytes(b"x")
    detector = lab_yolo.LabYoloDetector(weights, thresholds_path=_thresholds(tmp_path / "th.json"),
                                        review_queue=False)
    monkeypatch.setattr(detector, "_expert_enabled", lambda: True)

    def broken_expert(_image):
        raise RuntimeError("expert unavailable")

    monkeypatch.setattr(detector, "_detect_expert", broken_expert)
    detector._load = lambda: types.SimpleNamespace(predict=lambda *_a, **_k: [])  # type: ignore[method-assign]
    assert detector.detect(tmp_path / "frame.jpg") == []
    assert detector.error == ""
    assert "专家" in detector.fallback_reason


# --------------------------------------------------------------------------- W3-EV-21


def test_w3_ev_21_nms_false_still_suppresses_generic_vessel(tmp_path):
    weights = tmp_path / "base.pt"
    weights.write_bytes(b"x")
    detector = lab_yolo.LabYoloDetector(
        weights, thresholds_path=_thresholds(tmp_path / "th.json"),
        review_queue_path=tmp_path / "review.jsonl", nms=False,
    )
    result = _FakeResult({0: "vessel", 1: "beaker"}, [
        (0, 0.70, [0, 0, 100, 100]), (1, 0.80, [0, 0, 100, 100]),
    ])
    detector._model = _FakeModel(result)  # type: ignore[assignment]
    detections = detector.detect(tmp_path / "frame.jpg")
    assert [d["label"] for d in detections] == ["beaker"]
    queue_rows = [json.loads(l) for l in (tmp_path / "review.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert queue_rows and queue_rows[0]["reason"] == "generic_vessel_suppressed"


# --------------------------------------------------------------------------- W3-EV-22


def test_w3_ev_22_qwen_adapter_passes_provider(tmp_path, monkeypatch):
    settings = {
        "provider": "anthropic", "base_url": "https://proxy.example/anthropic/v1",
        "model": "user-model", "api_key": "x", "image_format": "data_uri",
    }
    captured = {}

    class FakeLLM:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def predict(self, image_path=None, **kwargs):
            return []

    fake_llm = types.SimpleNamespace(load_llm_settings=lambda _root: dict(settings),
                                     OpenAICompatibleVisionLLM=FakeLLM)
    monkeypatch.setitem(sys.modules, "llm", fake_llm)
    adapter = mz.Qwen3VLAdapter({"enabled": True}, project_root=tmp_path)
    result = adapter.predict(tmp_path / "frame.jpg")
    assert result.status == "ok"
    assert captured.get("provider") == "anthropic"


# --------------------------------------------------------------------------- W3-EV-24


def test_w3_ev_24_calibration_excludes_abstain_labels(tmp_path):
    reports = tmp_path / "reports"
    _write_report(reports, "n1", [])
    _write_report(reports, "u1", [{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.2}])
    labels = tmp_path / "labels.csv"
    _write_labels(labels, [("n1", "normal"), ("u1", "abstain")])
    metrics = calibration.evaluate_calibration(reports, labels)
    assert metrics["sample_count"] == 1
    assert metrics["abstain_label_samples"] == 1
    assert [row["sample_id"] for row in metrics["per_sample"]] == ["n1"]


# --------------------------------------------------------------------------- W3-EV-25


@pytest.mark.parametrize("fn", ["mcnemar", "bootstrap"])
def test_w3_ev_25_paired_stats_reject_length_mismatch(fn):
    with pytest.raises(ValueError):
        if fn == "mcnemar":
            calibration.mcnemar_test([True, False], [True])
        else:
            calibration.paired_bootstrap([1.0, 0.0], [1.0])


# --------------------------------------------------------------------------- W3-EV-26


def test_w3_ev_26_calibration_load_run_fails_loud_on_bad_json_and_duplicate_id(tmp_path):
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "x_report.json").write_text("{broken", encoding="utf-8")
    with pytest.raises((json.JSONDecodeError, ValueError)):
        calibration._load_run(bad)

    dup = tmp_path / "dup"
    _write_report(dup, "web_x", [])
    _write_report(dup, "x", [])
    with pytest.raises(ValueError):
        calibration._load_run(dup)


# --------------------------------------------------------------------------- W3-EV-27


def test_w3_ev_27_external_cli_rejects_empty_models(tmp_path, monkeypatch):
    monkeypatch.setattr(ea, "REPORT_DIR", tmp_path / "external")
    monkeypatch.setattr(ea, "load_external_records", lambda limit=0: [{"id": "r1"}])
    monkeypatch.setattr(ea.ev, "load_experience", lambda: {})
    with pytest.raises(SystemExit):
        ea.main(["--models", ""])


def test_w3_ev_27_external_cli_rejects_negative_limit(tmp_path, monkeypatch):
    def fake_load(limit=0):
        if limit < 0:
            raise ValueError("negative limit should not reach loader")
        return [{"id": "r1"}]

    monkeypatch.setattr(ea, "REPORT_DIR", tmp_path / "external")
    monkeypatch.setattr(ea, "load_external_records", fake_load)
    with pytest.raises(SystemExit):
        ea.main(["--limit", "-1"])


# --------------------------------------------------------------------------- W3-EV-28


def test_w3_ev_28_gate_treats_malformed_violations_and_class_cell_as_flagged():
    out = gate.apply_confidence_and_abstention(
        _guard(violations=["evidence_missing"]), None,
    )
    assert out["human_review_required"] is True
    assert out["frame_decision"] != gate.F_NO_CANDIDATE

    out2 = gate.apply_confidence_and_abstention(
        _guard(class_checks={
            "ppe_missing": "unable_to_check",
            "food_or_drink": {"state": "checked_not_found", "valid_object_ids": []},
        }), None,
    )
    assert out2["human_review_required"] is True
    assert out2["frame_decision"] != gate.F_NO_CANDIDATE
