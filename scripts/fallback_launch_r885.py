#!/usr/bin/env python3
"""Direct-Python fallback for LabScope.bat (r885).

Used only when start_gui.ps1 is missing or exits non-zero.  It picks a free
port, optionally opens the default browser, and runs `src/main.py serve` in
the foreground with the same Python interpreter (the project's .venv).

Why a helper file: a `python -c "...(...)..."` one-liner inside a batch FOR /F
loop is fragile (brackets close the loop clause), and doing the port/browser
logic here keeps LabScope.bat simple and safe with spaces in paths.

Usage (normally called by LabScope.bat):
    python scripts/fallback_launch_r885.py [8001] [-Port 8001] [-NoBrowser] [-CheckOnly]
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def pick_free_port() -> int:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", 0))
            return int(sock.getsockname()[1])
        finally:
            sock.close()
    except OSError:
        return 8000


def _open_browser_later(url: str, delay: float = 4.0) -> None:
    def run() -> None:
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:  # best-effort only
            pass
    threading.Thread(target=run, name="labscope-open-browser", daemon=True).start()


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    lowered = [a.lower() for a in argv]
    check_only = "-checkonly" in lowered
    want_open = not any(a in ("-nobrowser", "-checkonly") for a in lowered)

    port = None
    if argv and argv[0].isdigit():
        port = int(argv[0])
    if port is None:
        for i, a in enumerate(lowered):
            if a == "-port" and i + 1 < len(argv) and argv[i + 1].isdigit():
                port = int(argv[i + 1])
                break
    if port is None:
        env_port = os.environ.get("SAFETY_GUI_PORT", "").strip()
        if env_port.isdigit():
            port = int(env_port)

    if check_only:
        print("[LabScope] Fallback: running scripts\\check_env.py ...", flush=True)
        try:
            return int(subprocess.call([sys.executable, str(ROOT / "scripts" / "check_env.py")], cwd=str(ROOT)))
        except OSError as exc:
            print("[LabScope] ERROR: %s" % exc)
            return 1

    if port is None or not (1 <= port <= 65535):
        port = pick_free_port()
    url = "http://127.0.0.1:%d" % port

    print("[LabScope] Fallback: %s src\\main.py serve --host 127.0.0.1 --port %d" % (sys.executable, port), flush=True)
    print("[LabScope] Address: %s   (Ctrl+C stops the service)" % url, flush=True)
    print("[LabScope] Fallback does not write reports\\logs; errors show in this window.", flush=True)
    if want_open:
        _open_browser_later(url + "/")
    try:
        return int(subprocess.call([sys.executable, str(ROOT / "src" / "main.py"), "serve",
                                    "--host", "127.0.0.1", "--port", str(port)], cwd=str(ROOT)))
    except KeyboardInterrupt:
        return 0
    except OSError as exc:
        print("[LabScope] ERROR: %s" % exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
