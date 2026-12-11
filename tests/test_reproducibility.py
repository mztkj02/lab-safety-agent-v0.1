"""可复现性测试：同一输入跑两次，结论必须一致（模拟模式，无需 API Key）。

为什么单独一个文件：报告里所有数字都建立在"同样的输入得到同样的结论"上，
如果跑两次结果不一样，任何对比实验都不成立。这里锁住两件事：
1. 识别流程在模拟模式下是确定性的（去掉耗时、时间戳这些天然会变的字段）；
2. 评测函数对同一批预测给出同样的指标。
"""

import hashlib
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for path in (SRC, SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import run_experiment  # noqa: E402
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


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _make_manifest_project(root: Path) -> dict:
    for directory in ("configs", "data", "models"):
        (root / directory).mkdir(parents=True, exist_ok=True)
    strategy = root / "configs" / "strategy_current.json"
    strategy.write_text('{"version": "test-v1"}', encoding="utf-8")
    (root / "configs" / "policy_final.json").write_text('{"k": 1}', encoding="utf-8")
    labels = root / "data" / "labels.csv"
    labels.write_text("sample_id,file_path,risk_type\ns1,data/s1.jpg,normal\n", encoding="utf-8")
    sample = root / "data" / "s1.jpg"
    sample.write_bytes(b"fake-image")
    weight = root / "models" / "lab_items_yolo.pt"
    weight.write_bytes(b"fake-weight")
    return {
        "strategy": strategy,
        "labels": labels,
        "sample": sample,
        "weight": weight,
        "samples": [{"sample_id": "s1", "file_path": "data/s1.jpg", "risk_type": "normal"}],
    }


def test_manifest_records_provenance(tmp_path, monkeypatch):
    root = tmp_path / "project"
    files = _make_manifest_project(root)
    monkeypatch.setattr(run_experiment, "PROJECT_ROOT", root)
    monkeypatch.setattr(run_experiment, "_weight_paths", lambda: [files["weight"]])
    out = root / "reports" / "run"
    started = "2026-01-01T00:00:00+00:00"

    manifest_path = run_experiment.write_run_manifest(
        out, "test", files["samples"], True, files["strategy"],
        started_at=started, labels_path=files["labels"], no_git=True,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest["started_at"] == started
    assert datetime.fromisoformat(manifest["ended_at"]) >= datetime.fromisoformat(started)
    assert manifest["git_commit"] == ""
    assert manifest["git_diff_sha256"] is None
    assert manifest["git"]["status"] == "disabled"
    assert manifest["python_version"] == platform.python_version()
    assert manifest["package_versions"]["pytest"]

    strategy_key = run_experiment._rel_to_project(files["strategy"])
    labels_key = run_experiment._rel_to_project(files["labels"])
    sample_key = run_experiment._rel_to_project(files["sample"])
    weight_key = run_experiment._rel_to_project(files["weight"])
    policy_key = run_experiment._rel_to_project(root / "configs" / "policy_final.json")
    assert manifest["strategy_sha256"] == _sha256(b'{"version": "test-v1"}')
    assert manifest["config_files"][strategy_key]["sha256"] == _sha256(b'{"version": "test-v1"}')
    assert manifest["config_files"][policy_key]["sha256"] == _sha256(b'{"k": 1}')
    assert manifest["data_files"][labels_key]["sha256"] == _sha256(files["labels"].read_bytes())
    assert manifest["data_files"][sample_key]["sha256"] == _sha256(b"fake-image")
    assert manifest["weights"][weight_key]["sha256"] == _sha256(b"fake-weight")


def test_manifest_degrades_for_missing_files_and_non_git(tmp_path, monkeypatch):
    root = tmp_path / "not-a-repo"
    root.mkdir()
    monkeypatch.setattr(run_experiment, "PROJECT_ROOT", root)
    monkeypatch.setattr(run_experiment, "_weight_paths", lambda: [root / "missing.pt"])

    def not_git(args, timeout=3):
        return subprocess.CompletedProcess(args, 128, b"", b"not a git repository")

    monkeypatch.setattr(run_experiment, "_run_git", not_git)
    out = root / "reports" / "run"
    manifest_path = run_experiment.write_run_manifest(
        out, "test", [{"sample_id": "s1", "file_path": "data/missing.jpg"}], True,
        root / "missing-strategy.json", labels_path=root / "missing-labels.csv",
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest["git"]["status"] == "unavailable"
    assert manifest["git"]["reason"] == "not a git working tree"
    assert manifest["strategy_sha256"] is None
    strategy_key = run_experiment._rel_to_project(root / "missing-strategy.json")
    labels_key = run_experiment._rel_to_project(root / "missing-labels.csv")
    sample_key = run_experiment._rel_to_project(root / "data" / "missing.jpg")
    weight_key = run_experiment._rel_to_project(root / "missing.pt")
    assert manifest["config_files"][strategy_key]["status"] == "missing"
    assert manifest["data_files"][labels_key]["status"] == "missing"
    assert manifest["data_files"][sample_key]["status"] == "missing"
    assert manifest["weights"][weight_key]["status"] == "missing"


def test_no_git_skips_git_commands(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("--no-git must not invoke git")

    monkeypatch.setattr(run_experiment, "_run_git", fail_if_called)
    result = run_experiment._git_provenance(no_git=True)
    assert result["status"] == "disabled"
    assert result["commit"] == ""
    assert result["diff_sha256"] is None


def test_git_diff_hash_is_stable_and_tracks_dirty_changes(tmp_path, monkeypatch):
    git = shutil.which("git")
    if not git:
        pytest.skip("git is not installed")
    repo = tmp_path / "repo"
    repo.mkdir()

    def run_git(*args):
        return subprocess.run(
            [git, *args], cwd=repo, check=True, capture_output=True, text=True,
        )

    run_git("init")
    run_git("config", "user.email", "repro@example.invalid")
    run_git("config", "user.name", "Repro Test")
    tracked = repo / "tracked.txt"
    binary = repo / "binary.bin"
    tracked.write_text("before\n", encoding="utf-8")
    binary.write_bytes(b"\x00before")
    run_git("add", "tracked.txt", "binary.bin")
    run_git("commit", "-m", "initial")
    monkeypatch.setattr(run_experiment, "PROJECT_ROOT", repo)

    clean_first = run_experiment._git_provenance()
    clean_second = run_experiment._git_provenance()
    assert clean_first["status"] == "ok"
    assert len(clean_first["commit"]) == 40
    assert clean_first["dirty"] is False
    assert clean_first["diff_sha256"] == _sha256(b"")
    assert clean_first["diff_sha256"] == clean_second["diff_sha256"]

    tracked.write_text("after\n", encoding="utf-8")
    binary.write_bytes(b"\x00after")
    dirty_first = run_experiment._git_provenance()
    dirty_second = run_experiment._git_provenance()
    assert dirty_first["dirty"] is True
    assert dirty_first["diff_sha256"] != clean_first["diff_sha256"]
    assert dirty_first["diff_sha256"] == dirty_second["diff_sha256"]


def test_run_group_manifest_has_start_and_end(tmp_path, monkeypatch):
    root = tmp_path / "project"
    files = _make_manifest_project(root)
    monkeypatch.setattr(run_experiment, "PROJECT_ROOT", root)
    monkeypatch.setattr(run_experiment, "_weight_paths", lambda: [files["weight"]])
    monkeypatch.setattr(
        run_experiment, "SafetyAnalysisPipeline", lambda *args, **kwargs: object(),
    )
    out = root / "reports" / "empty"

    run_experiment.run_group(
        "empty", [], out, True, "baseline", strategy_path=files["strategy"],
        labels_path=files["labels"], no_git=True,
    )
    manifest = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))
    assert datetime.fromisoformat(manifest["ended_at"]) >= datetime.fromisoformat(manifest["started_at"])
    assert manifest["sample_count"] == 0
    assert manifest["git"]["status"] == "disabled"
