# -*- coding: utf-8 -*-
"""r896 P2 清零 · audit-pipeline 剩余项回归（PIPE-07/09/10/11/12 + PREFS-05）。

先红后绿：本文件写于修源码之前；修复前 PIPE-07/09/10/11/12 与 PREFS-05 的用例应失败。
A-09 需要改 src/agents.py、PIPE-08 需要改 src/human_review_loop.py，均不在本轮写范围，
状态见 reports/fusion/qa/p2_status_audit-pipeline.json（handoff）。
"""
from __future__ import annotations

import json
import shutil
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import mainpath_wiring_r884 as mw  # noqa: E402
import pipeline as pipeline_module  # noqa: E402
from lab_memory import LabInventory  # noqa: E402
from models import AnalysisReport, RiskFinding  # noqa: E402
from pipeline import SafetyAnalysisPipeline  # noqa: E402
from runtime import PipelinePool  # noqa: E402


def _frames(tmp_path: Path, names):
    frames = []
    for idx, name in enumerate(names):
        p = tmp_path / name
        p.write_bytes(name.encode("utf-8"))
        frames.append((p, float(idx)))
    return frames


def _finding(evidence: str, bbox=None, instance_id: str = "", confidence: float = 0.8) -> RiskFinding:
    return RiskFinding(
        risk_type="spill_or_obstruction", severity="high", confidence=confidence,
        status="confirmed", evidence=evidence, location="bench",
        rule_id="RR-SPILL-001", bbox=list(bbox or []), instance_id=instance_id,
    )


# ---------------------------------------------------------------------------
# PIPE-10：_temporal_fuse 不能把同帧的两个实例并成 1 条
# ---------------------------------------------------------------------------

def test_temporal_fuse_keeps_two_same_frame_instances_with_distinct_bbox(tmp_path):
    frames = _frames(tmp_path, ["one.jpg"])
    a = _finding("台面左侧液流", bbox=[0, 0, 10, 10])
    b = _finding("台面右侧液流", bbox=[20, 20, 30, 30])
    merged = SafetyAnalysisPipeline._temporal_fuse([(0, "one.jpg", [a, b])], frames)
    assert len(merged) == 2, "同帧同 type/location/rule 但不同 bbox/evidence 的两个实例不能合并"
    assert {m.evidence for m in merged} == {"台面左侧液流", "台面右侧液流"}


def test_temporal_fuse_merges_two_instances_across_frames(tmp_path):
    frames = _frames(tmp_path, ["a.jpg", "b.jpg"])
    a = _finding("台面左侧液流", bbox=[0, 0, 10, 10])
    b = _finding("台面右侧液流", bbox=[20, 20, 30, 30])
    merged = SafetyAnalysisPipeline._temporal_fuse(
        [(0, "a.jpg", [a, b]), (1, "b.jpg", [a, b])], frames,
    )
    assert len(merged) == 2
    assert sorted(m.frames_seen for m in merged) == [2, 2]
    assert {m.evidence for m in merged} == {"台面左侧液流", "台面右侧液流"}


def test_temporal_fuse_keeps_legacy_merge_when_one_per_frame(tmp_path):
    frames = _frames(tmp_path, ["a.jpg", "b.jpg"])
    merged = SafetyAnalysisPipeline._temporal_fuse(
        [(0, "a.jpg", [_finding("地面液流")]), (1, "b.jpg", [_finding("地面液流")])], frames,
    )
    assert len(merged) == 1 and merged[0].frames_seen == 2


# ---------------------------------------------------------------------------
# PIPE-09：_decision_counts 各 bucket 必须互斥
# ---------------------------------------------------------------------------

def test_decision_counts_analysis_failed_is_not_double_counted():
    counts = mw._decision_counts([mw.build_analysis_failed_finding(["boom"])])
    assert counts["analysis_failed"] == 1
    assert counts[mw.HUMAN] == 0, "analysis_failed 不能再计入 human_review_required"
    assert sum(counts.values()) == 1


# ---------------------------------------------------------------------------
# PIPE-07 / PIPE-11：analyze() 每次刷新 inventory 提示词、清空跨样本累计状态
# ---------------------------------------------------------------------------

def _run_without_model(p: SafetyAnalysisPipeline, sample: Path, out: Path):
    p._recognize_frame_items = lambda image_path: ([], "", [])
    p._analyze_frame = lambda *a, **k: ([], [])
    return p.analyze(sample, "chemistry_lab", out)


def _mock_pipeline(project_root: Path) -> SafetyAnalysisPipeline:
    return SafetyAnalysisPipeline(
        project_root, project_root / "configs" / "strategy_current.json", force_mock=True,
    )


def test_inventory_prompt_block_refreshes_each_analyze(project_root, tmp_path):
    sample = tmp_path / "sample.png"
    shutil.copyfile(project_root / "data" / "dev" / "ppe_example.jpg", sample)
    p = _mock_pipeline(project_root)
    inv_path = tmp_path / "inventory.json"
    inv_path.write_text(json.dumps({
        "items": [{"name": "r896新登记试剂XYZ", "hazard_class": "flammable", "state": "liquid", "storage": "A柜"}],
    }, ensure_ascii=False), encoding="utf-8")
    p.inventory = LabInventory(inv_path)
    assert "r896新登记试剂XYZ" not in p.inventory_block, "构造时的 block 是旧的"

    seen = {}

    def capture(*a, **k):
        seen["block"] = p.inventory_block
        return [], []

    p._recognize_frame_items = lambda image_path: ([], "", [])
    p._analyze_frame = capture
    p.analyze(sample, "chemistry_lab", tmp_path / "out")
    assert "r896新登记试剂XYZ" in seen.get("block", ""), "analyze() 应重新生成 inventory_block 提示词"


def test_analyze_resets_cross_sample_counters(project_root, tmp_path):
    sample = tmp_path / "sample.png"
    shutil.copyfile(project_root / "data" / "dev" / "ppe_example.jpg", sample)
    p = _mock_pipeline(project_root)
    p.rule_counts = {"RR-OLD": 99}
    p.ppe_zoom_hits = 7
    p.goggles_veto = 3
    _run_without_model(p, sample, tmp_path / "out")
    assert getattr(p, "rule_counts", {}) == {}
    assert getattr(p, "ppe_zoom_hits", 0) == 0
    assert getattr(p, "goggles_veto", 0) == 0


# ---------------------------------------------------------------------------
# PIPE-12：报告落盘原子替换；失败时旧文件不能被写坏
# ---------------------------------------------------------------------------

def test_save_report_is_atomic_and_keeps_old_files_on_replace_error(tmp_path, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()
    jp = out / "atomic_report.json"
    mp = out / "atomic_report.md"
    jp.write_text('{"old": true}', encoding="utf-8")
    mp.write_text("OLD MARKDOWN", encoding="utf-8")
    report = AnalysisReport(
        sample_id="atomic", input_path="x.png", scenario="chemistry_lab",
        mode="api", strategy_version="v", findings=[], traces=[],
    )

    def boom(*a, **k):
        raise OSError("disk full (simulated)")

    monkeypatch.setattr(pipeline_module.os, "replace", boom)
    with pytest.raises(OSError):
        pipeline_module.SafetyAnalysisPipeline.__new__(pipeline_module.SafetyAnalysisPipeline)._save_report(report, out)
    assert jp.read_text(encoding="utf-8") == '{"old": true}', "replace 失败时旧 JSON 必须保留（不能 write_text 覆盖）"
    assert mp.read_text(encoding="utf-8") == "OLD MARKDOWN"
    assert list(out.glob("*.tmp")) == [], "失败的原子写不能留下临时文件（或应清理）"


# ---------------------------------------------------------------------------
# PREFS-05：排队等同项目名额的线程不能占着全局许可
# ---------------------------------------------------------------------------

def test_pool_project_waiter_does_not_block_other_project(tmp_path):
    strategy = tmp_path / "strategy.json"
    strategy.write_text('{"version": "v1"}', encoding="utf-8")
    started = threading.Event()

    class SlowPipe:
        def __init__(self, *a, **k):
            pass

        def analyze(self, *a, **k):
            started.set()
            time.sleep(1.2)
            return "ok"

        def close(self):
            pass

    pool = PipelinePool(
        max_size=8, idle_ttl=60, global_limit=2, project_limit=1,
        acquire_timeout=0.7, factory=SlowPipe,
    )
    pa, pb = tmp_path / "a", tmp_path / "b"
    pa.mkdir()
    pb.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    res = {}

    def run(tag, root, acquire_timeout=None):
        t0 = time.monotonic()
        try:
            pool.analyze(
                pa / "x.jpg", project_root=root, strategy_path=strategy,
                scenario="s", output_dir=out, acquire_timeout=acquire_timeout,
            )
            res[tag] = ("ok", round(time.monotonic() - t0, 2))
        except Exception as exc:  # noqa: BLE001
            res[tag] = (type(exc).__name__, round(time.monotonic() - t0, 2))

    ta = threading.Thread(target=run, args=("A_run", pa))
    ta.start()
    assert started.wait(2.0)
    tb = threading.Thread(target=run, args=("B_wait_same_project", pa))
    tb.start()
    time.sleep(0.12)  # 让 B 进入等同一项目名额的状态
    # D 的等待上限 0.2s < B 的项目等待 0.7s：旧代码下 B 正占着第 2 个全局许可，
    # D 会在 B 超时释放前就失败，确定性复现「全局并发上限」假超时。
    td = threading.Thread(target=run, args=("D_other_project", pb, 0.2))
    td.start()
    td.join(2.5)
    tb.join(2.5)
    ta.join(2.5)
    assert res.get("D_other_project", ("",))[0] == "ok", (
        "同一项目的排队者占住了第 2 个全局许可，别的项目被假全局超时卡住: %r" % (res,)
    )
    assert res.get("B_wait_same_project", ("",))[0] == "PoolTimeoutError"
    assert res.get("A_run", ("",))[0] == "ok"
    pool.close()
