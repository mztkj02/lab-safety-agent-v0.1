"""风险推演沙盘的命令行入口：报告 JSON → 俯视动画 + 对照表 + twin.json。

用法：
    # 用仓库里的真实报告跑（缺字段/无 findings 会自动回退内置示意场景）
    .venv/Scripts/python.exe scripts/run_twin_demo.py \
        --report reports/ppe_example_report.json \
        --out reports/twin/ppe_example

    # 直接用内置示意场景（不读报告）
    .venv/Scripts/python.exe scripts/run_twin_demo.py --demo --out reports/twin/demo

    # 改时长/帧率/输出格式
    .venv/Scripts/python.exe scripts/run_twin_demo.py --demo --duration 6 --fps 12 --format mp4

输出（默认目录 reports/twin/<sample_id>/）：
    twin.gif              俯视推演动画（或 twin.mp4）
    contact_sheet.png     4 宫格：不干预 + 三种干预的结局帧
    twin.json             机器可读结果（schematic / physics / disclaimer / mapping ...）

诚实性约定（写进 twin.json，也印在动画横幅上）：
    这是 2D 俯视运动学沙盘，不是 Blender/Seedance 渲染，不是物理仿真，
    没有使用任何真实拍摄素材；坐标是人工格位示意值，不是像素坐标。
"""

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import twin  # noqa: E402


def _print_scene(scene, source_note: str) -> None:
    meta = scene.meta
    print("场景：%s（来源：%s）" % (scene.sample_id, source_note))
    if scene.input_path:
        print("源素材：%s（仅作记录，动画不使用该文件）" % scene.input_path)
    print("危险源 %d 个 / 人员 %d 个 / 场地 %.0f×%.0f m（俯视示意）"
          % (len(scene.hazards), len(scene.persons),
             scene.field_width, scene.field_height))
    for hz in scene.hazards:
        print("  - %s %s @ %s（危险半径 %.2f m，阈值 %.2f m）"
              % (hz.hazard_id, hz.kind, hz.slot_label, hz.danger_radius, hz.threshold))
    for p in scene.persons:
        print("  - %s 从 (%.2f, %.2f) 走向 %s，步速 %.2f m/s，朝向 %.0f°"
              % (p.person_id, p.x, p.y, p.slot_label, p.speed, p.heading_deg))
    if meta.get("location_fallbacks"):
        print("  位置文本回退：")
        for item in meta["location_fallbacks"]:
            print("    · %r → %s（%s）" % (item["raw"], item["slot_label"], item["reason"]))
    if meta.get("risk_type_fallbacks"):
        for item in meta["risk_type_fallbacks"]:
            print("    · 未识别的 risk_type %r → 按「%s」画（%s）"
                  % (item["raw"], item["kind"], item["reason"]))
    if meta.get("report_fields_missing"):
        print("  报告缺失字段：%s（已按默认值补齐）" % "、".join(meta["report_fields_missing"]))
    print()


def _build_outputs(scene, args, out_dir: Path, duration: float, dt: float, fps: float,
                   render: bool = True):
    """跑四组推演、渲染动画与 4 宫格、写 twin.json。返回 (结果字典, 输出文件字典)。"""
    cf = twin.counterfactual(scene, duration_s=duration, dt=dt)
    results = twin.simulate_all(scene, duration_s=duration, dt=dt)
    rendered = {"animation": None, "contact_sheet": None, "format": None, "frames": 0}
    if render:
        frames = twin.build_frames(scene, results["不干预"])
        outcome = [twin.build_frames(scene, res)[-1] for res in results.values()]
        suffix = ".mp4" if args.format == "mp4" else ".gif"
        rendered = twin.render_animation(frames, out_dir / ("twin" + suffix), fps=fps,
                                        outcome_frames=outcome)

    base = results["不干预"]
    twin_json = {
        "sample_id": scene.sample_id,
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "scene_source": args.scene_source,
        "source_report": scene.source_report,
        "source_note": args.source_note,
        # ---- 诚实性字段：给评委一眼看到这不是 3D 渲染、不是物理仿真
        "schematic": twin.SCHEMATIC,
        "physics": twin.PHYSICS_MODEL,
        "not_blender": twin.NOT_BLENDER,
        "not_seedance": True,
        "physics_engine": "none（自写欧拉积分；无碰撞/流体/化学求解器）",
        "real_footage": False,
        "disclaimer": twin.DISCLAIMER,
        # ---- 推演参数与结果
        "duration_s": duration,
        "dt": dt,
        "fps": fps,
        "params": base.params,
        "triggered": base.triggered,
        "triggered_at_s": base.triggered_at_s,
        "min_distance_m": round(base.min_distance, 3),
        "min_distance_at_s": round(base.min_distance_at_s, 3),
        "interventions": cf["interventions"],
        "counterfactual": cf["rows"],
        "summary": cf["summary"],
        # ---- 映射关系（谁被画成了什么，以及为什么）
        "mapping": scene.meta,
        "scene": scene.to_dict(),
        "outputs": {
            "animation": rendered["animation"],
            "format": rendered["format"],
            "contact_sheet": rendered["contact_sheet"],
            "frame_count": rendered["frames"],
        },
        "notes": [
            "所有位置坐标为人工格位示意值（单位米），不是从图像反解出的像素坐标。",
            "危险半径、步速、视距、反应时间、减速度均为人工设定的示意参数，无实验测量依据。",
            "对照表是情景对比（不干预 vs 三种干预），不是单变量消融实验。",
            "离散积分（dt=%s s）会让触发时刻与最小距离有约一个步长的数值误差。" % dt,
        ],
    }
    json_path = out_dir / "twin.json"
    json_path.write_text(json.dumps(twin_json, ensure_ascii=False, indent=2), encoding="utf-8")

    outputs = {
        "animation": rendered["animation"],
        "contact_sheet": rendered["contact_sheet"],
        "json": str(json_path),
        "format": rendered["format"],
    }
    return twin_json, outputs


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:  # Windows 控制台默认 cp936，中文表头会炸；这里强制 UTF-8
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass

    parser = argparse.ArgumentParser(
        description="风险推演（示意性数字沙盘）：报告 JSON → 2D 俯视运动学动画 + 对照表")
    parser.add_argument("--report", default="", help="reports/**/*_report.json 路径")
    parser.add_argument("--out", default="", help="输出目录，默认 reports/twin/<sample_id>/")
    parser.add_argument("--duration", type=float, default=8.0, help="推演时长（秒），默认 8")
    parser.add_argument("--fps", type=float, default=10.0, help="动画帧率，默认 10")
    parser.add_argument("--dt", type=float, default=0.1, help="仿真步长（秒），默认 0.1")
    parser.add_argument("--format", choices=("gif", "mp4"), default="gif",
                        help="动画格式，默认 gif（mp4 不可用时自动回退 gif）")
    parser.add_argument("--demo", action="store_true",
                        help="不读报告，直接用内置示意场景")
    parser.add_argument("--no-render", action="store_true", help="只算不画（快速试参）")
    args = parser.parse_args(argv)

    # 参数自检：这些值不对时早点说清楚，别在渲染到一半时抛栈
    if args.duration <= 0:
        parser.error("--duration 必须为正数（秒）")
    if args.dt <= 0:
        parser.error("--dt 必须为正数（秒）")
    if args.dt > args.duration:
        parser.error("--dt 不能大于 --duration")
    if args.fps <= 0:
        parser.error("--fps 必须为正数")

    args.scene_source = "report"
    args.source_note = ""
    if args.demo:
        scene = twin.demo_scene()
        args.scene_source = "demo"
        args.source_note = "--demo 指定的内置示意场景"
    elif args.report:
        try:
            scene = twin.load_scene_from_report(args.report)
        except twin.TwinReportError as exc:
            print("! 报告无法用于推演：%s" % exc)
            print("→ 回退到内置示意场景（--demo 的默认内容）")
            scene = twin.demo_scene()
            args.scene_source = "demo"
            args.source_note = "报告回退：%s" % exc
    else:
        scene = twin.demo_scene()
        args.scene_source = "demo"
        args.source_note = "未给 --report，使用内置示意场景"

    out_dir = Path(args.out) if args.out else PROJECT_ROOT / "reports" / "twin" / scene.sample_id
    out_dir.mkdir(parents=True, exist_ok=True)

    _print_scene(scene, args.source_note or "报告")

    duration, dt, fps = args.duration, args.dt, args.fps
    cf = twin.counterfactual(scene, duration_s=duration, dt=dt)
    print("四情景对照（不干预 vs 三种干预）：")
    print(twin.format_table(cf["rows"]))
    print()
    print("结论：%s" % cf["summary"])
    print()

    if args.no_render:
        print("（--no-render：只算不画）")

    twin_json, outputs = _build_outputs(scene, args, out_dir, duration, dt, fps,
                                       render=not args.no_render)
    base = cf["rows"][0]
    print("触发时刻：%s" % ("%.1f s" % base["triggered_at_s"] if base["triggered"] else "未触发"))
    print("最小距离：%.2f m（t = %.1f s）" % (base["min_distance_m"], base["min_distance_at_s"]))
    print()
    print("输出目录：%s" % out_dir)
    for key in ("animation", "contact_sheet", "json"):
        if outputs[key]:
            print("  · %-14s %s" % (key, outputs[key]))
    print()
    print("提示：动画横幅与 twin.json 都写明「示意性推演 · 非真实拍摄 · 非物理仿真」。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
