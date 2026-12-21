#!/usr/bin/env python
"""监控流接入命令行（r876）：模板 / 识别 / 探测 / 抽帧 / 单帧验证。

示例
----
    # 1) 看某个品牌该用哪个 RTSP 地址（密码会打码）
    python scripts/stream_probe_r876.py build -v hikvision -H 192.168.1.64 -u admin \
        --password-env CAM_PASS --channel 1 --stream main

    # 2) 识别一条用户直接贴进来的地址
    python scripts/stream_probe_r876.py describe "rtsp://admin:pw@192.168.1.64:554/Streaming/Channels/101"

    # 3) 测连接（能不能打开 + 读一帧）
    python scripts/stream_probe_r876.py probe "rtsp://..." --timeout 5

    # 4) 按 1 FPS 抓 3 帧存图
    python scripts/stream_probe_r876.py grab "http://127.0.0.1:9000/x.m3u8" --n 3 --fps 1

    # 5) 只验证一条流现在能不能用（不落盘）
    python scripts/stream_probe_r876.py pull "rtsp://..." --no-save

退出码：0 成功；2 参数/地址错误；3 流不可达；4 抽帧失败；5 缺少 opencv。

安全：所有输出（含 --json 与日志）里的密码都是 ``***``。`build` 默认只打印打码地址，
要拿可直接使用的地址请加 ``--out-url 文件路径``（写入文件，不回显到终端）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import stream_ingest_r876 as si  # noqa: E402

EXIT_OK = 0
EXIT_BAD_ARGS = 2
EXIT_UNREACHABLE = 3
EXIT_GRAB_FAILED = 4
EXIT_NO_OPENCV = 5


def _print_json(payload: object) -> None:
    # 最后一道出口：即使上游漏了，JSON 输出前仍统一打码。
    print(json.dumps(_redact_output(payload), ensure_ascii=False, indent=2))


def _redact_output(value: object) -> object:
    """递归清洗将要打印的字符串（错误/notes/URL 等）；非字符串原样返回。"""
    if isinstance(value, str):
        return si._sanitize_error(value)
    if isinstance(value, dict):
        return {key: _redact_output(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_output(item) for item in value]
    return value


def _password(args: argparse.Namespace) -> str:
    """密码只从参数或环境变量取；不打印、不回显。"""
    if args.password_env:
        value = os.environ.get(args.password_env)
        if value is None:
            raise SystemExit(f"环境变量 {args.password_env} 不存在，无法取得密码")
        return value
    return args.password or ""


def _fail(message: str, code: int) -> int:
    # 畸形 URL 的 ValueError 可能带明文，所有错误出口先统一打码。
    print(f"[错误] {si._sanitize_error(str(message))}")
    return code


def command_list(args: argparse.Namespace) -> int:
    payload = {"protocols": si.supported_protocols(), "vendors": si.supported_vendors()}
    if args.json:
        _print_json(payload)
        return EXIT_OK
    print("支持的协议：")
    for row in payload["protocols"]:
        print(f"  - {row['protocol']:<10} {row['label']}")
    print("\n支持的品牌模板：")
    for row in payload["vendors"]:
        print(f"  - {row['vendor']:<10} {row['label']}  main={row['main'] or '(自填 path)'}  sub={row['sub'] or '(需 path=)'}")
        print(f"    {row['note']}")
    return EXIT_OK


def command_describe(args: argparse.Namespace) -> int:
    try:
        # 本机 CLI 是可信入口：显式允许本地视频文件（HTTP 路由永远走默认 False）。
        source = si.describe_stream(args.url, allow_local=True)
    except (TypeError, ValueError) as exc:
        return _fail(str(exc), EXIT_BAD_ARGS)
    info = _redact_output(source.to_dict())
    if args.json:
        _print_json(info)
        return EXIT_OK
    print(f"地址      : {info['url']}")
    print(f"协议      : {info['protocol']} — {info['protocol_label']}")
    print(f"主机/端口 : {info['host']}:{info['port'] or '(默认)'}")
    print(f"路径      : {info['path'] or '/'}")
    print(f"品牌推测  : {info['vendor'] or '未识别'}")
    print(f"用户名    : {info['username'] or '(无)'}    有密码: {'是' if info['has_password'] else '否'}")
    print(f"实时流    : {'是' if info['is_live'] else '否'}")
    for note in info["notes"]:
        print(f"注意      : {note}")
    return EXIT_OK


def command_build(args: argparse.Namespace) -> int:
    try:
        password = _password(args)
        url = si.build_url(
            args.vendor, args.host, args.user, password,
            channel=args.channel, stream=args.stream, port=args.port, path=args.path,
        )
    except (TypeError, ValueError) as exc:
        return _fail(str(exc), EXIT_BAD_ARGS)
    masked = si.redact_url(url)
    if args.out_url:
        target = Path(args.out_url)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(url + "\n", encoding="utf-8")
        try:
            target.chmod(0o600)
        except OSError:
            pass
    if args.json:
        payload = {
            "url": masked,
            "protocol": "rtsp",
            "vendor": si.normalize_vendor(args.vendor),
            "stream": args.stream,
            "channel": args.channel,
            "url_file": str(Path(args.out_url)) if args.out_url else None,
        }
        _print_json(payload)
        return EXIT_OK
    print(f"生成地址（密码已打码）：{masked}")
    if args.out_url:
        print(f"可直接使用的明文地址已写入：{Path(args.out_url)}（终端不回显密码）")
    else:
        print("提示：本命令不会把明文密码打到终端；需要可直接连接的地址请加 --out-url <文件>。")
    return EXIT_OK


def command_probe(args: argparse.Namespace) -> int:
    try:
        result = si.probe(args.url, timeout=args.timeout, allow_local=True)
    except (TypeError, ValueError) as exc:
        return _fail(str(exc), EXIT_BAD_ARGS)
    result = _redact_output(result)
    invalid_arg = result.get("error_code") == "invalid_argument"
    if args.json:
        _print_json(result)
        return EXIT_BAD_ARGS if invalid_arg else (EXIT_OK if result["reachable"] else EXIT_UNREACHABLE)
    print(f"地址    : {result['url']}")
    print(f"协议    : {result['protocol']} — {result['protocol_label']}")
    if result["reachable"]:
        print(
            f"结果    : 可用（backend={result['backend']}，cv2 取帧="
            f"{'是' if result['frame_read'] else '否'}，耗时 {result['elapsed_ms']:.0f} ms）"
        )
        print(f"分辨率  : {result['width']}x{result['height']}    帧率: {result['fps']}    编码: {result['codec'] or '未知'}")
    else:
        print(f"结果    : 不可用（耗时 {result['elapsed_ms']:.0f} ms）")
        print(f"原因    : {result['error']}")
    for note in result["notes"]:
        print(f"注意    : {note}")
    return EXIT_BAD_ARGS if invalid_arg else (EXIT_OK if result["reachable"] else EXIT_UNREACHABLE)


def command_grab(args: argparse.Namespace) -> int:
    try:
        frames = si.grab_frames(
            args.url, n=args.n, fps=args.fps, max_seconds=args.max_seconds,
            out_dir=args.out_dir, prefix=args.prefix, timeout=args.timeout,
            allow_local=True,
        )
    except ValueError as exc:
        return _fail(str(exc), EXIT_BAD_ARGS)
    except si.StreamNotReachableError as exc:
        return _fail(str(exc), EXIT_UNREACHABLE)
    except si.StreamIngestError as exc:
        return _fail(str(exc), EXIT_GRAB_FAILED)
    payload = _redact_output({
        "url": si.redact_url(args.url),
        "requested": args.n,
        "count": len(frames),
        "fps": args.fps,
        "out_dir": str(Path(frames[0]["path"]).parent),
        "frames": frames,
    })
    if args.json:
        _print_json(payload)
        return EXIT_OK
    print(f"抓帧完成：{len(frames)}/{args.n} 帧，目录 {payload['out_dir']}")
    for frame in frames:
        print(f"  - {Path(frame['path']).name}  t={frame['timestamp']:.2f}s  {frame['width']}x{frame['height']}")
    if len(frames) < args.n:
        print(f"[提示] 只取到 {len(frames)}/{args.n} 帧：流可能提前结束或断流，已抓到的帧保留。")
    return EXIT_OK


def command_pull(args: argparse.Namespace) -> int:
    try:
        result = si.pull_once(
            args.url, timeout=args.timeout, out_dir=args.out_dir,
            save=not args.no_save, allow_local=True,
        )
    except (TypeError, ValueError) as exc:
        return _fail(str(exc), EXIT_BAD_ARGS)
    result = _redact_output(result)
    invalid_arg = result.get("error_code") == "invalid_argument"
    if args.json:
        _print_json(result)
        return EXIT_BAD_ARGS if invalid_arg else (EXIT_OK if result["ok"] else EXIT_UNREACHABLE)
    if result["ok"]:
        print(
            f"单帧验证：可用（{result['width']}x{result['height']}，t={result['timestamp']}s，"
            f"{result['size_bytes']} 字节，耗时 {result['elapsed_ms']:.0f} ms）"
        )
        if result["saved"]:
            print(f"帧文件  : {result['path']}")
    else:
        print(f"单帧验证：不可用（耗时 {result['elapsed_ms']:.0f} ms）")
        print(f"原因    : {result['error']}")
    return EXIT_BAD_ARGS if invalid_arg else (EXIT_OK if result["ok"] else EXIT_UNREACHABLE)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stream_probe_r876",
        description="常见监控流接入：URL 模板 / 协议识别 / 连通性探测 / 1 FPS 抽帧",
        epilog="输出里的密码一律打码；不要用 --password 传密码（进程参数可见），优先 --password-env。",
    )
    parser.add_argument("--json", action="store_true", help="以 JSON 输出（同样打码）")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_list = subparsers.add_parser("list", help="列出支持的协议与品牌模板")
    p_list.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    p_list.set_defaults(func=command_list)

    p_describe = subparsers.add_parser("describe", help="识别一条流地址（协议/主机/品牌）")
    p_describe.add_argument("url", help="rtsp:// / rtmp:// / http(s):// 流地址")
    p_describe.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    p_describe.set_defaults(func=command_describe)

    p_build = subparsers.add_parser("build", help="按品牌生成 RTSP 地址（输出已打码）")
    p_build.add_argument("-v", "--vendor", required=True, help="hikvision/dahua/uniview/tiandy/tplink/generic 或中文名")
    p_build.add_argument("-H", "--host", required=True, help="摄像头 IP 或域名，可带端口")
    p_build.add_argument("-u", "--user", default="", help="用户名")
    p_build.add_argument("--password", default="", help="密码（不推荐：进程参数可见）")
    p_build.add_argument("--password-env", default="", help="从该环境变量读取密码（推荐）")
    p_build.add_argument("--channel", type=int, default=1, help="通道号，从 1 开始")
    p_build.add_argument("--stream", default="main", choices=("main", "sub"), help="主码流/子码流")
    p_build.add_argument("--port", type=int, default=None, help="RTSP 端口，默认 554")
    p_build.add_argument("--path", default=None, help="显式 RTSP 路径（覆盖品牌模板）")
    p_build.add_argument("--out-url", default="", help="把明文地址写入该文件（不回显）")
    p_build.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    p_build.set_defaults(func=command_build)

    p_probe = subparsers.add_parser("probe", help="探测流是否可读（打开 + 读一帧）")
    p_probe.add_argument("url")
    p_probe.add_argument("--timeout", type=float, default=5.0, help="超时秒数，默认 5")
    p_probe.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    p_probe.set_defaults(func=command_probe)

    p_grab = subparsers.add_parser("grab", help="按 ≥1 FPS 采样抓帧存 jpg")
    p_grab.add_argument("url")
    p_grab.add_argument("--n", type=int, default=3, help="抓几帧，默认 3")
    p_grab.add_argument("--fps", type=float, default=1.0, help="采样帧率（>=1），默认 1")
    p_grab.add_argument("--max-seconds", type=float, default=None, help="整个抓取过程的墙钟上限")
    p_grab.add_argument("--out-dir", default=None, help="输出目录，默认 tmp/stream_r876/<时间戳>")
    p_grab.add_argument("--prefix", default="frame", help="文件名前缀")
    p_grab.add_argument("--timeout", type=float, default=10.0, help="打开流的超时秒数")
    p_grab.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    p_grab.set_defaults(func=command_grab)

    p_pull = subparsers.add_parser("pull", help="抓一帧验证连通性（测试连接）")
    p_pull.add_argument("url")
    p_pull.add_argument("--timeout", type=float, default=10.0, help="超时秒数，默认 10")
    p_pull.add_argument("--out-dir", default=None, help="输出目录")
    p_pull.add_argument("--no-save", action="store_true", help="不落盘，只验证")
    p_pull.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    p_pull.set_defaults(func=command_pull)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except si.StreamIngestError as exc:
        return _fail(str(exc), EXIT_GRAB_FAILED)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
