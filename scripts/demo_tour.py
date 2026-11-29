"""一分钟离线演示：不需要 API Key、不需要摄像头，把答辩要展示的链路全跑一遍。

为什么单写一个脚本：答辩现场最怕"逐条命令敲，敲到第三条报错"。这里把顺序固定下来，
每步打印一句"这一步在证明什么"，出错就停下并告诉你缺什么。默认模拟模式，
**所有输出都带 mock 标记**，不会被误当成真实识别结论。

用法：
    python scripts/demo_tour.py            # 全流程（约 20~40 秒）
    python scripts/demo_tour.py --keep     # 保留中间产物目录
    python scripts/demo_tour.py --no-stream  # 跳过准实时监控那一步
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def run(title: str, why: str, args, cwd: Path = PROJECT_ROOT, timeout: int = 180):
    print(f"\n=== {title} ===")
    print(f"（这一步证明：{why}）")
    cmd = [PY, *args]
    started = time.time()
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, env=env)
    took = time.time() - started
    tail = [line for line in (proc.stdout or "").strip().splitlines() if line.strip()][-6:]
    for line in tail:
        print("  " + line)
    if proc.returncode != 0:
        err = (proc.stderr or "").strip().splitlines()[-5:]
        print(f"  [失败] 退出码 {proc.returncode}")
        for line in err:
            print("  " + line)
        raise SystemExit(1)
    print(f"  （{took:.1f}s）")
    return proc.stdout or ""


def main() -> None:
    parser = argparse.ArgumentParser(description="一分钟离线演示（模拟模式）")
    parser.add_argument("--keep", action="store_true", help="保留中间产物")
    parser.add_argument("--no-stream", action="store_true", help="跳过准实时监控")
    args = parser.parse_args()

    work = Path(tempfile.mkdtemp(prefix="demo_tour_"))
    log = work / "tool_calls.jsonl"
    os.environ["SAFETY_TOOL_LOG"] = str(log)  # 不污染仓库日志

    print("离线演示开始：全部为模拟模式，结果只用于展示流程，不能作为识别结论。")
    print(f"产物目录：{work}")

    # 1) 环境自检
    run("1. 环境与数据自检", "别人 clone 下来能跑，标注与数据对得上",
        ["scripts/preflight_check.py", "--fast"])

    # 2) 单图 + 三 Agent
    run("2. 单图分析（多 Agent + 工具调用）", "感知→定级→复核 的闭环与工具调用留痕",
        ["src/main.py", "analyze", "--input", "data/synth/synth_ppe_missing_02.jpg",
         "--mock", "--out", str(work / "single")])

    # 3) 视频 + 时间维度
    run("3. 视频分析（跨帧融合）", "时间段、去重后的不同画面数，而不是只报第几帧",
        ["src/main.py", "analyze", "--input", "data/web_video/video_ppe_persist.mp4",
         "--mock", "--out", str(work / "video")])

    # 4) 试剂登记 + 相容性
    run("4. 试剂相容性（规则推理，与识别无关）", "登记的试剂两两比对，给后果与处置",
        ["src/main.py", "compat", "--out-md", str(work / "compat.md")])

    # 5) 准实时监控
    if not args.no_stream:
        run("5. 准实时监控（采样式）", "取帧→去重→≥2 个不同画面才升级为事件",
            ["scripts/stream_monitor.py", "--source", "data/web_video/video_spill_persist.mp4",
             "--mock", "--interval", "1.0", "--duration", "6",
             "--out", str(work / "stream")])

    # 6) 三组对比（只跑 4 个样本，验证对比链路能跑通）
    run("6. 对比实验链路（4 个样本）", "base / multi 两组能跑、能出指标表",
        ["scripts/run_experiment.py", "--mock", "--limit", "4",
         "--groups", "base,multi", "--out", str(work / "exp"), "--sleep", "0"])

    # 汇总
    summary = {
        "mode": "mock（模拟模式，结果不可作为识别结论）",
        "work_dir": str(work),
        "single_report": str(work / "single" / "synth_ppe_missing_02_report.md"),
        "video_report": str(work / "video" / "video_ppe_persist_report.md"),
        "compat_md": str(work / "compat.md"),
        "stream_events": str(work / "stream" / "events.jsonl"),
        "experiment": str(work / "exp" / "comparison.md"),
    }
    print("\n=== 演示汇总 ===")
    for key, value in summary.items():
        exists = Path(value).exists() if key != "mode" else True
        mark = "" if exists else "（未生成）"
        print(f"  {key}: {value}{mark}")
    counts = {}
    compat = work / "compat.md"
    if compat.exists():
        counts["compat_lines"] = len(compat.read_text(encoding="utf-8").splitlines())
    events = work / "stream" / "events.jsonl"
    if events.exists():
        counts["stream_events"] = sum(1 for line in events.read_text(encoding="utf-8").splitlines() if line.strip())
    experiment = work / "exp" / "comparison.json"
    if experiment.exists():
        data = json.loads(experiment.read_text(encoding="utf-8"))
        counts["experiment_groups"] = len(data)
    if counts:
        print("  计数：" + "，".join(f"{k}={v}" for k, v in counts.items()))
    print("\n注意：以上全部为模拟模式。真实识别需要 SAFETY_LLM_API_KEY，"
          "且模型版本变化会让指标漂移。")
    if not args.keep:
        print(f"（产物保留在 {work}，可手动删除）")


if __name__ == "__main__":
    main()
