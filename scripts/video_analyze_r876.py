#!/usr/bin/env python
"""r876 CLI：把一段视频按「≥1 帧/秒」抽帧并真跑视觉模型风险判定。

用法示例：
    # 用 .env / configs/llm_config.json 里配的模型（没 Key 自动 mock 并标 simulated）
    python scripts/video_analyze_r876.py --video ui/examples/demo.mp4 --fps 1 --workers 8 \
        --out reports/fusion/qa/video_analysis_r876_demo.json

    # 临时换成别的 OpenAI 兼容端点（Key 从环境变量名读，不进命令行）
    python scripts/video_analyze_r876.py --video demo.mp4 \
        --base-url https://api.commandcode.ai/provider/v1 \
        --model deepseek/deepseek-v4.1-flash --api-key-env COMMANDCODE_API_KEY \
        --image-format data_uri --reasoning-effort off --workers 8

    # 不联网自检（mock）
    python scripts/video_analyze_r876.py --video demo.mp4 --mock --max-frames 4

退出码：0 正常；1 运行异常；2 全部帧失败；3 加了 --require-1fps 但吞吐 < 1.0 FPS。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from llm import MockLLM, build_vision_llm, load_env_file, load_llm_settings  # noqa: E402
from video_analyzer_r876 import (  # noqa: E402
    DEFAULT_MAX_FRAMES,
    DEFAULT_MAX_SIDE,
    DEFAULT_SAMPLE_FPS,
    DEFAULT_WORKERS,
    analyze_video,
    write_result,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="视频 ≥1 帧/秒 真分析（r876）：抽帧 → 并发 VLM 风险判定 → 帧级结论 + 时间线",
    )
    parser.add_argument("--video", required=True, help="视频文件路径（.mp4/.mov/.avi/.mkv/.webm）")
    parser.add_argument("--fps", type=float, default=DEFAULT_SAMPLE_FPS, help="采样帧率，默认 1.0（每秒 1 帧）")
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS, help="并发线程数，默认 8")
    parser.add_argument("--max-frames", type=int, default=DEFAULT_MAX_FRAMES, help="帧数上限，默认 120；超出会截断并注明")
    parser.add_argument("--out", default="", help="结果 JSON 路径；默认 runs/video_r876/<视频名>_analysis.json")
    parser.add_argument("--frames-dir", default="", help="帧图片目录；默认 runs/video_r876/<视频名>/")
    parser.add_argument("--prompt", default="", help="风险判定 prompt 路径；默认 r816 的 prompt v3.1 全文")
    parser.add_argument("--max-side", type=int, default=DEFAULT_MAX_SIDE, help="帧长边像素，默认 896")
    parser.add_argument("--start-t", type=float, default=0.0, help="从第几秒开始采样，默认 0")
    parser.add_argument("--mock", action="store_true", help="不联网，用 MockLLM（结果标 simulated）")
    parser.add_argument("--provider", default="", help="覆盖 provider（默认沿用 .env/配置）")
    parser.add_argument("--base-url", default="", help="覆盖 OpenAI 兼容 base_url")
    parser.add_argument("--model", default="", help="覆盖模型名")
    parser.add_argument("--api-key-env", default="", help="从这个环境变量读 Key（不把 Key 写进命令行）")
    parser.add_argument("--image-format", default="", choices=["", "data_uri", "base64"], help="图片传参格式")
    parser.add_argument("--reasoning-effort", default="", help="覆盖 reasoning_effort（如 off，视端点支持）")
    parser.add_argument("--timeout", type=int, default=0, help="单次模型调用超时秒数，默认沿用配置（90）")
    parser.add_argument("--quiet", action="store_true", help="不打进度")
    parser.add_argument("--require-1fps", action="store_true", help="吞吐低于 1.0 FPS 时以退出码 3 结束")
    return parser.parse_args(argv)


def apply_overrides(args: argparse.Namespace) -> None:
    """把命令行覆盖项写进环境变量；llm.py 的客户端在构造时读它们。"""
    mapping = {
        "SAFETY_LLM_PROVIDER": args.provider,
        "SAFETY_LLM_BASE_URL": args.base_url,
        "SAFETY_LLM_MODEL": args.model,
        "SAFETY_LLM_IMAGE_FORMAT": args.image_format,
        "SAFETY_LLM_REASONING_EFFORT": args.reasoning_effort,
        "SAFETY_LLM_TIMEOUT": str(args.timeout) if args.timeout else "",
    }
    for env_name, value in mapping.items():
        if value:
            os.environ[env_name] = value


def build_llm(args: argparse.Namespace):
    """构造客户端；失败返回 None，让 analyze_video 自己退 mock 并标 simulated。"""
    if args.mock:
        return MockLLM(), {"mode": "mock", "reason": "--mock"}
    settings = load_llm_settings()
    api_key = ""
    if args.api_key_env:
        api_key = (os.getenv(args.api_key_env) or "").strip()
        if not api_key:
            print(f"[warn] 环境变量 {args.api_key_env} 为空，将退回配置里的 Key / mock", file=sys.stderr)
    kwargs: dict = {}
    if api_key:
        kwargs["api_key"] = api_key
    for field in ("base_url", "model", "provider"):
        value = getattr(args, field)
        if value:
            kwargs[field] = value
    if args.timeout:
        kwargs["timeout"] = args.timeout
    try:
        client = build_vision_llm(settings, **kwargs)
    except Exception as err:  # noqa: BLE001 - 无 Key 就退 mock，由 analyze_video 标 simulated
        print(f"[warn] 视觉客户端构建失败，将使用 mock：{type(err).__name__}: {err}", file=sys.stderr)
        return None, {"mode": "fallback-mock", "reason": str(err)[:200]}
    # image_format 只能从 settings 读，构造后按命令行覆盖一次（不改 llm.py）
    if args.image_format and hasattr(client, "image_format"):
        client.image_format = args.image_format
    return client, {"mode": "api"}


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    load_env_file()
    apply_overrides(args)

    video = Path(args.video)
    if not video.exists():
        print(f"[error] 视频不存在：{video}", file=sys.stderr)
        return 1
    out_path = Path(args.out) if args.out else PROJECT_ROOT / "runs" / "video_r876" / f"{video.stem}_analysis.json"
    frames_dir = Path(args.frames_dir) if args.frames_dir else None

    llm, llm_note = build_llm(args)
    prompt_path = Path(args.prompt) if args.prompt else None

    if not args.quiet:
        print(f"[r876] 视频={video.name} fps={args.fps} workers={args.workers} max_frames={args.max_frames} "
              f"llm={llm_note['mode']}")

    def on_progress(done: int, total: int) -> None:
        if args.quiet:
            return
        if done == total or done % max(1, total // 10) == 0:
            print(f"[r876] 已分析 {done}/{total} 帧", flush=True)

    started = time.perf_counter()
    try:
        result = analyze_video(
            video,
            fps=args.fps,
            workers=args.workers,
            max_frames=args.max_frames,
            llm=llm,
            prompt_path=prompt_path,
            out_dir=frames_dir,
            max_side=args.max_side,
            start_t=args.start_t,
            progress=on_progress,
        )
    except Exception as err:  # noqa: BLE001 - CLI 要把原因说清楚而不是抛栈
        print(f"[error] 分析失败：{type(err).__name__}: {err}", file=sys.stderr)
        return 1

    write_result(result, out_path)
    meta = result["meta"]
    summary = result["summary"]
    if not args.quiet:
        print("[r876] 完成")
        print(f"  时长={meta['duration_s']}s 采样={meta['sampled_frames']}帧 成功={meta['frames_ok']} "
              f"失败={meta['frames_failed']} 截断={meta['truncated']}")
        print(f"  墙钟={meta['wall_s']}s(抽帧{meta['sampling_wall_s']}s+分析{meta['analyze_wall_s']}s) "
              f"measured_fps={meta['measured_fps']} 达到1FPS={meta['meets_1fps']}")
        print(f"  模型={result['llm'].get('mode')}/{result['llm'].get('model')} 调用={result['llm'].get('calls')} "
              f"prompt={result['prompt']['path']}({result['prompt']['sha256_16']})")
        if meta.get("simulated"):
            print("  [simulated] 没有真实 Key 或指定了 --mock：结论是模拟的，不能当真实识别结果")
        if summary["risk_type_frame_counts"]:
            print(f"  风险帧={summary['frames_with_risk']} 类型={json.dumps(summary['risk_type_frame_counts'], ensure_ascii=False)}")
        else:
            print("  风险帧=0（本次采样没有报出 core 风险）")
        if result["timeline"]:
            print(f"  时间线事件={len(result['timeline'])}：")
            for event in result["timeline"][:10]:
                print(f"    {event['type']} {event['start_t']}s→{event['end_t']}s "
                      f"({event['count']}帧, max_conf={event['max_conf']})")
        print(f"  结果={out_path}")
        print(f"  帧目录={meta['frames_dir']}")

    if meta["frames_analyzed"] and summary["frames_failed"] >= summary["frames_total"]:
        print("[error] 所有帧都失败了，检查模型 Key/端点/超时", file=sys.stderr)
        return 2
    if args.require_1fps and not meta["meets_1fps"]:
        print(f"[error] measured_fps={meta['measured_fps']} < 1.0，不满足 ≥1 帧/秒", file=sys.stderr)
        return 3
    elapsed = time.perf_counter() - started
    if not args.quiet:
        print(f"  （CLI 总耗时 {elapsed:.2f}s）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
