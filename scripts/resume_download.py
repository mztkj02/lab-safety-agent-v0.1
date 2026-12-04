"""带断点续传的下载器（GitHub release 大文件经常半途超时）。

用法：python scripts/resume_download.py <url> <输出路径>
"""

from __future__ import annotations

import os
import sys
import time
import urllib.request
from pathlib import Path

UA = "lab-safety-agent-sync/1.0"
CHUNK = 1 << 20
MAX_TRIES = 40


def download(url: str, out: Path) -> int:
    out.parent.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    have = out.stat().st_size if out.exists() else 0
    total = 0
    started = time.time()
    tries = 0

    while tries < MAX_TRIES:
        tries += 1
        headers = {"User-Agent": UA}
        if have:
            headers["Range"] = f"bytes={have}-"
        req = urllib.request.Request(url, headers=headers)
        try:
            with opener.open(req, timeout=60) as resp:
                if resp.status == 200:
                    # 服务器忽略了 Range，从头来
                    have = 0
                    out.write_bytes(b"")
                length = resp.headers.get("Content-Length")
                if length:
                    total = int(length) + have
                mode = "ab"
                with open(out, mode) as f:
                    while True:
                        chunk = resp.read(CHUNK)
                        if not chunk:
                            break
                        f.write(chunk)
                        have += len(chunk)
                        if total and have % (8 * CHUNK) < CHUNK:
                            pct = have * 100.0 / total
                            print(f"  {have/1024/1024:.1f}/{total/1024/1024:.1f} MB ({pct:.0f}%)",
                                  flush=True)
            # 完整收尾
            if total and have >= total:
                break
            if not total:
                break
        except Exception as exc:  # noqa: BLE001
            print(f"  第 {tries} 次中断（已有 {have/1024/1024:.1f} MB）：{type(exc).__name__}",
                  flush=True)
            time.sleep(1.5)

    elapsed = time.time() - started
    print(f"完成：{have:,} 字节（{have/1024/1024:.1f} MB），用时 {elapsed:.0f}s，重试 {tries} 次")
    return have


def main() -> int:
    if len(sys.argv) < 3:
        print("用法：python scripts/resume_download.py <url> <输出路径>", file=sys.stderr)
        return 2
    url = sys.argv[1]
    out = Path(sys.argv[2])
    size = download(url, out)
    return 0 if size > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
