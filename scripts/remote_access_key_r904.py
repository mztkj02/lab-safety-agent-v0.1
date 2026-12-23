# -*- coding: utf-8 -*-
"""生成/轮换 r904 单专属密钥远程访问的本地配置。

用法（在仓库根目录）：
    .venv\\Scripts\\python.exe scripts\\remote_access_r904.py init
    .venv\\Scripts\\python.exe scripts\\remote_access_r904.py rotate
默认写 configs/remote_access_r904.json（已 gitignore），只存 PBKDF2 摘要；
明文密钥只打印一次，请立刻通过私聊发给使用者并妥善保管。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
import remote_access_r904 as ra  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="LabScope r904 remote-access key config")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "rotate"):
        p = sub.add_parser(name)
        p.add_argument("--file", default=str(ROOT / ra.CONFIG_REL))
        p.add_argument("--hours", type=int, default=None,
                       help="会话绝对有效小时数（1–168；rotate 默认沿用旧配置）")
        p.add_argument("--key-out", default="", help="可选：把明文密钥写到指定文件（仅本机临时用）")
        p.add_argument("--force", action="store_true")
    args = ap.parse_args()

    path = Path(args.file)
    exists = path.exists()
    if args.cmd == "init" and exists and not args.force:
        print("配置已存在：拒绝覆盖（保留当前密钥）。要轮换请用 rotate。")
        return 2
    old_hours = None
    if args.cmd == "rotate" and exists:
        try:
            old_hours = ra.load_remote_config(path).get("session_hours")
        except Exception:  # noqa: BLE001
            old_hours = None
    if args.hours is not None:
        hours = args.hours
    elif args.cmd == "rotate" and old_hours:
        hours = int(old_hours)
    else:
        hours = ra.DEFAULT_SESSION_HOURS
    if not 1 <= hours <= 168:
        print("--hours 必须在 1–168 之间。")
        return 2
    cfg, key = ra.new_remote_config(session_hours=hours)
    ra.write_remote_config(path, cfg)
    if args.key_out:
        kp = Path(args.key_out)
        kp.write_text(key, encoding="utf-8")
        try:
            os.chmod(kp, 0o600)
        except Exception:  # noqa: BLE001
            pass
    print("CONFIG_WRITTEN", path)
    if args.key_out:
        print("ACCESS_KEY written to:", args.key_out)
    else:
        print("ACCESS_KEY (shown once, send privately):", key)
    print("SESSION_HOURS", hours)
    if exists:
        print("注意：运行中的服务需要重启后才会读取新配置；重启后旧密钥/旧会话才失效。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
