"""风险推演沙盘（``src/twin.py``）的单元测试与 CLI 端到端测试。

覆盖点：
1. 危险距离内必触发，触发时刻落在 0~duration；
2. 减速干预让最小距离变大（并推迟触发）；
3. 隔离栏干预能避免触发；
4. CLI 端到端在 tmp_path 生成 gif/png/json，且 twin.json 的 schematic 为 true；
5. 位置文本认不出来时回退默认格位并记录下来。

所有输出都写在 ``tmp_path``，不会污染仓库里的 reports/。
运行：.venv/Scripts/python.exe -m pytest tests -q
"""

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import pytest

import twin

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLI = PROJECT_ROOT / "scripts" / "run_twin_demo.py"


# ------------------------------------------------------------------ 测试夹具


def make_scene(person_xy=(5.0, 0.6), hazard_xy=(5.0, 3.6), danger=0.8,
               speed=1.25, kind="敞口试剂") -> twin.Scene:
    """手搓一个最小场景：一个人沿直线走向一个危险源。"""
    hazard = twin.Hazard(
        hazard_id="H1", kind=kind, x=hazard_xy[0], y=hazard_xy[1],
        danger_radius=danger, slot="bench_center", slot_label="中央实验台",
        source_risk_type="test", severity="high", confidence=0.5,
    )
    dx, dy = hazard_xy[0] - person_xy[0], hazard_xy[1] - person_xy[1]
    person = twin.Person(
        person_id="P1", x=person_xy[0], y=person_xy[1],
        dest_x=hazard_xy[0], dest_y=hazard_xy[1], speed=speed,
        heading_deg=math.degrees(math.atan2(dy, dx)) % 360.0,
        slot="bench_center", slot_label="中央实验台", source_risk_type="test",
    )
    boundary = twin.SafetyBoundary(points=[(0.35, 0.35), (9.65, 0.35),
                                          (9.65, 5.65), (0.35, 5.65)])
    return twin.Scene(
        sample_id="unit_test", hazards=[hazard], persons=[person],
        safety_boundary=boundary, input_path="", source_report="<unit test>",
        meta={"note": "单元测试用手搓场景"},
    )


def write_report(path: Path, findings, sample_id="unit_report", **extra) -> Path:
    """写一份最小报告 JSON（UTF-8），供 load_scene_from_report / CLI 使用。"""
    data = {"sample_id": sample_id, "input_path": "data/dev/unit.jpg",
            "findings": findings}
    data.update(extra)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


# ------------------------------------------------------------------ ① 必触发


def test_trigger_when_starting_inside_danger_radius():
    """人一开始就站在危险距离内且不移动 → 必须在 t=0 触发，且 0 <= 时刻 <= duration。"""
    scene = make_scene(person_xy=(5.0, 3.2), hazard_xy=(5.0, 3.6), danger=0.8)
    scene.persons[0].dest_x, scene.persons[0].dest_y = 5.0, 3.2  # 站着不动
    res = twin.simulate(scene, duration_s=4.0, dt=0.1)
    assert res.triggered is True
    assert res.triggered_at_s == pytest.approx(0.0, abs=1e-9)
    assert 0.0 <= res.triggered_at_s <= 4.0
    assert res.min_distance == pytest.approx(0.4, abs=1e-9)


def test_trigger_when_walking_towards_hazard():
    """正常人走过来：8 秒内必然进入危险距离，触发时刻在 0~duration 之间。"""
    scene = make_scene()
    res = twin.simulate(scene, duration_s=8.0, dt=0.1)
    assert res.triggered is True
    assert 0.0 < res.triggered_at_s <= 8.0
    # 每步位置齐全、且始终在场地内
    assert len(res.steps) == int(round(8.0 / 0.1)) + 1
    for step in res.steps:
        assert set(step.positions) == {"P1"}
        x, y = step.positions["P1"]
        assert 0.0 <= x <= twin.FIELD_WIDTH
        assert 0.0 <= y <= twin.FIELD_HEIGHT
    # 触发后确实一直处在危险距离内（制动停住，不会又走出去）
    first = next(s for s in res.steps if s.in_danger)
    assert all(s.in_danger for s in res.steps[res.steps.index(first):])


def test_no_trigger_when_both_far_apart():
    """反向对照：人走的方向背离危险源时不该误报。"""
    scene = make_scene(person_xy=(5.0, 0.6), hazard_xy=(5.0, 5.0), danger=0.8)
    scene.persons[0].dest_x, scene.persons[0].dest_y = 5.0, 0.6
    res = twin.simulate(scene, duration_s=8.0, dt=0.1)
    assert res.triggered is False
    assert res.triggered_at_s is None
    assert res.min_distance >= 0.8


# ------------------------------------------------------------------ ② 减速


def test_slow_down_increases_min_distance():
    """减速（×0.5）应该让人停在更远的地方：最小距离严格变大。"""
    scene = make_scene()
    base = twin.simulate(scene, duration_s=8.0, dt=0.1)
    slow = twin.simulate(scene, duration_s=8.0, dt=0.1,
                         intervention={"type": "slow_down", "factor": 0.5})
    assert slow.min_distance > base.min_distance
    assert slow.triggered_at_s is None or slow.triggered_at_s > base.triggered_at_s
    # 步速确实被改慢，且每一步走得比原来短
    assert slow.params["speeds_used_mps"][0] == pytest.approx(1.25 * 0.5, abs=1e-6)
    assert slow.params["speeds_used_mps"][0] < base.params["speeds_used_mps"][0]


def test_slow_down_delays_trigger():
    """轻微减速（×0.9）不足以避免触发，但必须把触发时刻往后推、最小距离变大。"""
    scene = make_scene()
    base = twin.simulate(scene, duration_s=8.0, dt=0.1)
    mild = twin.simulate(scene, duration_s=8.0, dt=0.1,
                        intervention={"type": "slow_down", "factor": 0.9})
    assert base.triggered and mild.triggered
    assert mild.triggered_at_s > base.triggered_at_s
    assert mild.min_distance > base.min_distance


# ------------------------------------------------------------------ ③ 隔离栏


def test_barrier_prevents_trigger():
    """在人与危险源之间放隔离栏 → 人被挡住，不触发。"""
    scene = make_scene()
    barrier = {"type": "barrier", "x": 5.0, "y": 2.1}
    base = twin.simulate(scene, duration_s=8.0, dt=0.1)
    blocked = twin.simulate(scene, duration_s=8.0, dt=0.1, intervention=barrier)
    assert base.triggered is True
    assert blocked.triggered is False
    assert blocked.triggered_at_s is None
    assert blocked.min_distance > scene.hazards[0].threshold
    # 被挡住后人停在栏杆前面，不会继续往前走
    end = blocked.steps[-1].positions["P1"]
    assert end[1] < 2.1
    assert end == pytest.approx(blocked.steps[-2].positions["P1"], abs=1e-9)


def test_barrier_offset_does_not_block():
    """隔离栏放偏了（离路径很远）时不该有作用 —— 避免「随便放哪都算有效」。"""
    scene = make_scene()
    far = twin.simulate(scene, duration_s=8.0, dt=0.1,
                       intervention={"type": "barrier", "x": 8.5, "y": 2.1})
    base = twin.simulate(scene, duration_s=8.0, dt=0.1)
    assert far.triggered == base.triggered
    assert far.triggered_at_s == pytest.approx(base.triggered_at_s, abs=1e-9)


def test_detour_avoids_trigger():
    """绕行 1.5 m 把路径整体移开 → 不触发，且最小距离变大。"""
    scene = make_scene()
    base = twin.simulate(scene, duration_s=8.0, dt=0.1)
    detour = twin.simulate(scene, duration_s=8.0, dt=0.1,
                          intervention={"type": "detour", "offset": 1.5})
    assert base.triggered is True
    assert detour.triggered is False
    assert detour.min_distance > base.min_distance


# ------------------------------------------------------------------ 映射与回退


def test_known_locations_map_to_slots(tmp_path):
    """认识的位置文本要落到对应格位，并记录命中关键字。"""
    report = write_report(tmp_path / "ok_report.json", [
        {"risk_type": "chemical_spill", "severity": "high", "location": "地面/通道",
         "confidence": 0.6, "time_range": "第 1~2 秒", "status": "confirmed"},
        {"risk_type": "heat_source", "severity": "medium", "location": "实验台边缘",
         "confidence": 0.5, "time_range": "unknown", "status": "analyzed"},
    ])
    scene = twin.load_scene_from_report(report)
    slots = [h.slot for h in scene.hazards]
    assert slots == ["aisle", "bench_edge"]
    assert scene.meta["location_fallbacks"] == []
    assert all(item["via"] == "keyword" for item in scene.meta["location_resolution"])


def test_unknown_location_falls_back_and_is_recorded(tmp_path):
    """认不出来的位置文本必须回退到默认格位，并留下可追溯的记录。"""
    weird = "量子纠缠实验区（C 区地下三层）"
    report = write_report(tmp_path / "weird_report.json", [
        {"risk_type": "chemical_spill", "severity": "high", "location": weird,
         "confidence": 0.6, "time_range": "unknown", "status": "confirmed"},
    ])
    scene = twin.load_scene_from_report(report)
    assert scene.hazards[0].slot == twin.DEFAULT_SLOT
    assert scene.hazards[0].x == pytest.approx(twin.SLOTS[twin.DEFAULT_SLOT]["xy"][0])
    fallbacks = scene.meta["location_fallbacks"]
    assert len(fallbacks) == 1
    assert fallbacks[0]["raw"] == weird
    assert fallbacks[0]["slot"] == twin.DEFAULT_SLOT
    assert "关键字未命中" in fallbacks[0]["reason"]
    # 回退信息也要进得了 JSON（twin.json 里会原样写出）
    json.dumps(scene.meta, ensure_ascii=False)


def test_unknown_risk_type_falls_back(tmp_path):
    """没见过的 risk_type 用默认示意参数，并在 meta 里标注，而不是崩掉。"""
    report = write_report(tmp_path / "unknown_risk_report.json", [
        {"risk_type": "non_existent_type", "severity": "low", "location": "左侧",
         "confidence": 0.1, "time_range": "unknown", "status": "uncertain"},
    ])
    scene = twin.load_scene_from_report(report)
    assert scene.hazards[0].kind == twin.DEFAULT_RISK_RULE["kind"]
    assert scene.meta["risk_type_fallbacks"][0]["raw"] == "non_existent_type"


def test_empty_findings_raises_twin_report_error(tmp_path):
    """没有 findings 的报告要明确报错（CLI 靠它回退内置场景）。"""
    report = write_report(tmp_path / "empty_report.json", [])
    with pytest.raises(twin.TwinReportError):
        twin.load_scene_from_report(report)


def test_missing_fields_are_filled_and_noted(tmp_path):
    """只有 findings 的报告也能跑：缺的 sample_id / input_path 记进 meta。"""
    path = tmp_path / "bare_report.json"
    path.write_text(json.dumps({"findings": [
        {"risk_type": "chemical_spill", "location": "通道"}
    ]}, ensure_ascii=False), encoding="utf-8")
    scene = twin.load_scene_from_report(path)
    assert scene.sample_id == "bare_report"
    assert set(scene.meta["report_fields_missing"]) >= {"sample_id", "input_path"}
    assert len(scene.persons) == 1


def test_real_repo_report_loads():
    """仓库里的真实报告（含中文位置文本）必须能直接读，不能崩。"""
    path = PROJECT_ROOT / "reports" / "ppe_example_report.json"
    if not path.is_file():
        pytest.skip("仓库里没有 ppe_example_report.json")
    scene = twin.load_scene_from_report(path)
    assert scene.sample_id == "ppe_example"
    assert len(scene.hazards) == 1
    assert scene.hazards[0].source_risk_type == "ppe_missing"


# ------------------------------------------------------------------ 对照表


def test_counterfactual_has_four_rows():
    """对照表固定四行：不干预 + 三种干预，且结论自圆其说。"""
    cf = twin.counterfactual(make_scene(), duration_s=8.0, dt=0.1)
    rows = cf["rows"]
    assert len(rows) == 4
    assert rows[0]["name"] == "不干预"
    assert rows[0]["delay_s"] is None
    assert {r["name"] for r in rows[1:]} == {"减速（×0.5）", "绕行（偏移 1.3 m）",
                                             "隔离栏（阻挡路径）"}
    for row in rows[1:]:
        assert row["triggered"] in (True, False)
        # 要么避免了触发，要么给出推迟秒数
        assert row["avoided"] or row["delay_s"] is not None
    assert cf["schematic"] is True
    assert cf["physics"] == "kinematic_2d"
    assert "不干预" in cf["summary"]


def test_counterfactual_is_json_serializable():
    """twin.json 要能直接写：对照表不能混进 SimResult 之类的对象。"""
    cf = twin.counterfactual(make_scene(), duration_s=4.0, dt=0.1)
    text = json.dumps(cf, ensure_ascii=False)
    assert "不干预" in text


def test_invalid_intervention_raises():
    """未知干预类型必须报错，不能静默忽略。"""
    scene = make_scene()
    with pytest.raises(ValueError):
        twin.simulate(scene, intervention={"type": "teleport"})
    with pytest.raises(ValueError):
        twin.simulate(scene, intervention={"type": "barrier"})


def test_format_table_is_ascii_table():
    """ASCII 对照表包含表头与四行数据。"""
    cf = twin.counterfactual(make_scene(), duration_s=6.0, dt=0.1)
    table = twin.format_table(cf["rows"])
    lines = table.splitlines()
    assert len(lines) == 1 + 1 + 4
    assert "情景" in lines[0] and "最小距离" in lines[0]


# ------------------------------------------------------------------ 渲染


def test_render_animation_writes_gif_and_contact_sheet(tmp_path):
    """不经过 CLI，直接渲染：GIF 与 4 宫格都要落盘。"""
    scene = make_scene()
    results = twin.simulate_all(scene, duration_s=2.0, dt=0.1)
    frames = twin.build_frames(scene, results["不干预"])
    outcome = [twin.build_frames(scene, r)[-1] for r in results.values()]
    out = twin.render_animation(frames, tmp_path / "twin.gif", fps=10, outcome_frames=outcome)
    assert Path(out["animation"]).is_file()
    assert Path(out["contact_sheet"]).is_file()
    assert out["format"] == "gif"
    assert out["frames"] == len(frames)


def test_render_animation_without_outcome_frames(tmp_path):
    """不给结局帧时，从单条序列里抽 4 帧，也不能崩。"""
    scene = make_scene()
    frames = twin.build_frames(scene, twin.simulate(scene, duration_s=1.0, dt=0.1))
    out = twin.render_animation(frames, tmp_path / "single.gif", fps=5)
    assert Path(out["animation"]).is_file()
    assert Path(out["contact_sheet"]).is_file()


# ------------------------------------------------------------------ ④ CLI 端到端


def _run_cli(args, **kwargs):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(CLI)] + args,
        cwd=str(PROJECT_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", env=env, timeout=180, **kwargs,
    )


def test_cli_end_to_end(tmp_path):
    """CLI 在 tmp_path 里生成 gif/png/json，且 json 写明 schematic=true。"""
    report = write_report(tmp_path / "cli_report.json", [
        {"risk_type": "chemical_spill", "severity": "high", "location": "地面/通道",
         "confidence": 0.7, "time_range": "第 1~3 秒", "status": "confirmed"},
    ], sample_id="cli_demo")
    out_dir = tmp_path / "out"
    proc = _run_cli(["--report", str(report), "--out", str(out_dir),
                     "--duration", "2", "--fps", "5"])
    assert proc.returncode == 0, proc.stderr
    gif = out_dir / "twin.gif"
    sheet = out_dir / "contact_sheet.png"
    js = out_dir / "twin.json"
    assert gif.is_file() and gif.stat().st_size > 0
    assert sheet.is_file() and sheet.stat().st_size > 0
    assert js.is_file()

    data = json.loads(js.read_text(encoding="utf-8"))
    assert data["schematic"] is True
    assert data["physics"] == "kinematic_2d"
    assert data["not_blender"] is True
    assert data["disclaimer"] and "示意" in data["disclaimer"]
    assert data["sample_id"] == "cli_demo"
    assert data["triggered"] in (True, False)
    if data["triggered"]:
        assert 0.0 <= data["triggered_at_s"] <= 2.0
    # 映射关系与对照表都要进 JSON
    assert data["mapping"]["risk_type_applied"][0]["risk_type"] == "chemical_spill"
    assert len(data["counterfactual"]) == 4
    assert data["scene"]["hazards"][0]["slot"] == "aisle"
    # 打印里要有 ASCII 对照表
    assert "情景" in proc.stdout and "不干预" in proc.stdout


def test_cli_demo_fallback_when_report_has_no_findings(tmp_path):
    """报告缺 findings 时自动回退内置场景，并且如实标注 scene_source=demo。"""
    report = write_report(tmp_path / "no_findings_report.json", [],
                          sample_id="broken_case")
    out_dir = tmp_path / "out_demo"
    proc = _run_cli(["--report", str(report), "--out", str(out_dir), "--no-render"])
    assert proc.returncode == 0, proc.stderr
    assert "回退" in proc.stdout
    data = json.loads((out_dir / "twin.json").read_text(encoding="utf-8"))
    assert data["scene_source"] == "demo"
    assert data["sample_id"] == "demo_lab"
    assert data["schematic"] is True


def test_cli_demo_flag_without_report(tmp_path):
    """不给 --report 时也能跑（默认内置场景）。"""
    out_dir = tmp_path / "out_builtin"
    proc = _run_cli(["--demo", "--out", str(out_dir), "--duration", "1",
                     "--fps", "4", "--no-render"])
    assert proc.returncode == 0, proc.stderr
    data = json.loads((out_dir / "twin.json").read_text(encoding="utf-8"))
    assert data["scene_source"] == "demo"
    assert data["counterfactual"][0]["name"] == "不干预"
