#!/usr/bin/env python3
"""LabScope.exe launcher source (r885).

A tiny, stdlib-only bootstrap that we freeze with PyInstaller --onefile into a
single `LabScope.exe` (NOT the app itself; the app, its dependencies and models
all stay in the project checkout).

What it does (same contract as LabScope.bat):
  1) preferred:  powershell -File start_gui.ps1 -Open
                 (auto port, /api/status readiness poll, log file, browser)
  2) fallback:   <project>\\.venv\\Scripts\\python.exe src\\main.py serve ...
                 used only when start_gui.ps1 is missing or exits non-zero;
                 opens the browser (via webbrowser) once the service is up.

The exe must live in the project root (or one of its sub-folders, e.g. dist\\);
the project root is located by walking up from the exe for src\\main.py.  It
can also be forced with the environment variable LABSCOPE_ROOT or --root DIR.

Usage:
  LabScope.exe                  auto port, open browser
  LabScope.exe 8001             fixed port, open browser
  LabScope.exe 8001 -NoBrowser  fixed port, do not open browser
  LabScope.exe -CheckOnly       environment check only
  LabScope.exe --help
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

USAGE = """LabScope.exe - double-click launcher for the LabScope local GUI (r885)

  LabScope.exe                    auto port (8000-8049), open browser
  LabScope.exe 8001               fixed port, open browser
  LabScope.exe 8001 -NoBrowser    fixed port, do not open browser
  LabScope.exe -NoBrowser         auto port, do not open browser
  LabScope.exe -CheckOnly         environment check only, no service
  LabScope.exe -Port 8001 -WaitSeconds 180
  LabScope.exe --root DIR ...     use DIR as the project root
  LabScope.exe --help

The exe only bootstraps the checkout; keep LabScope.exe in the project root.
Stop: Ctrl+C in this window, or close the window.  Logs: reports\\logs\\gui_<date>.log
"""


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _app_dir() -> Path:
    if _is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def find_root() -> "Path | None":
    """Locate the project root (the folder holding src/main.py)."""
    candidates = []
    env = os.environ.get("LABSCOPE_ROOT")
    if env:
        candidates.append(Path(env))
    base = _app_dir()
    candidates.append(base)
    candidates.extend(list(base.parents)[:10])
    for cand in candidates:
        try:
            if (cand / "src" / "main.py").is_file() and (cand / "start_gui.ps1").is_file():
                return cand.resolve()
        except OSError:
            pass
    for cand in candidates:
        try:
            if (cand / "src" / "main.py").is_file():
                return cand.resolve()
        except OSError:
            pass
    return None


def _norm(argv):
    """Split our own flags, keep the rest for start_gui.ps1.

    Returns (root_override, ps_args, want_open, check_only, port_hint).
    A numeric first argument ("8001") is normalised to "-Port 8001".
    """
    args = list(argv)
    root_override = None
    if "--root" in args:
        i = args.index("--root")
        if i + 1 < len(args):
            root_override = args[i + 1]
            del args[i:i + 2]
        else:
            del args[i]

    port_hint = None
    if args and args[0].isdigit():
        port_hint = int(args[0])
        args = ["-Port", args[0]] + args[1:]

    lowered = [a.lower() for a in args]
    want_open = not any(a in ("-nobrowser", "-checkonly") for a in lowered)
    check_only = "-checkonly" in lowered

    if port_hint is None:
        for i, a in enumerate(lowered):
            if a == "-port" and i + 1 < len(args) and args[i + 1].isdigit():
                port_hint = int(args[i + 1])
                break
    if port_hint is None:
        env_port = os.environ.get("SAFETY_GUI_PORT", "").strip()
        if env_port.isdigit():
            port_hint = int(env_port)

    return root_override, args, want_open, check_only, port_hint


def _find_python(root: Path) -> "str | None":
    venv = root / ".venv" / "Scripts" / "python.exe"
    if venv.is_file():
        return str(venv)
    return "python"


def _python_works(py: str) -> bool:
    try:
        res = subprocess.run([py, "--version"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, check=False, timeout=20)
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _pick_free_port() -> int:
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
        except Exception:  # browser launch is best-effort only
            pass
    threading.Thread(target=run, name="labscope-open-browser", daemon=True).start()


def _pause() -> None:
    """Keep the window open on failure when attached to a real console."""
    try:
        if sys.stdin and sys.stdin.isatty():
            input("Press Enter to close this window...")
    except (EOFError, OSError, KeyboardInterrupt):
        pass


def _run_ps1(root: Path, args, want_open: bool) -> int:
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    ps = os.path.join(system_root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    if not os.path.isfile(ps):
        ps = "powershell.exe"
    cmd = [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
           str(root / "start_gui.ps1")] + list(args)
    if want_open:
        cmd.append("-Open")
    try:
        return int(subprocess.call(cmd, cwd=str(root)))
    except OSError as exc:
        print("[LabScope] could not start powershell: %s" % exc)
        return 1


def _fallback(root: Path, args, want_open: bool, check_only: bool, port_hint) -> int:
    py = _find_python(root)
    if py is None or not _python_works(py):
        print("")
        print("[LabScope] ERROR: Python not found (no .venv\\Scripts\\python.exe and no 'python' on PATH).")
        print("            Install Python 3.9+ then run:  python scripts\\bootstrap.py")
        return 1
    if not (root / "src" / "main.py").is_file():
        print("")
        print("[LabScope] ERROR: %s not found - is the project folder complete?" % (root / "src" / "main.py"))
        return 1

    if check_only:
        print("[LabScope] Fallback: running scripts\\check_env.py ...")
        try:
            return int(subprocess.call([py, str(root / "scripts" / "check_env.py")], cwd=str(root)))
        except OSError as exc:
            print("[LabScope] ERROR: %s" % exc)
            return 1

    port = port_hint if (port_hint and 1 <= port_hint <= 65535) else _pick_free_port()
    url = "http://127.0.0.1:%d" % port
    print("[LabScope] Fallback: %s src\\main.py serve --host 127.0.0.1 --port %d" % (py, port))
    print("[LabScope] Address: %s   (Ctrl+C stops the service)" % url)
    print("[LabScope] Fallback does not write reports\\logs; errors show in this window.")
    if want_open:
        _open_browser_later(url + "/")
    try:
        return int(subprocess.call([py, str(root / "src" / "main.py"), "serve",
                                    "--host", "127.0.0.1", "--port", str(port)], cwd=str(root)))
    except OSError as exc:
        print("[LabScope] ERROR: %s" % exc)
        return 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if any(a in ("-h", "--help", "-?", "/?") for a in argv):
        print(USAGE)
        return 0

    root_override, args, want_open, check_only, port_hint = _norm(argv)

    if root_override:
        root = Path(root_override).expanduser().resolve()
    else:
        root = find_root()
    if root is None or not (root / "src" / "main.py").is_file():
        print("[LabScope] ERROR: project root not found (looked for src\\main.py next to / above this exe).")
        print("            Keep LabScope.exe in the LabScope project folder, or set LABSCOPE_ROOT=<project>.")
        _pause()
        return 1

    print("[LabScope] Project: %s" % root)
    ps1 = root / "start_gui.ps1"
    if ps1.is_file():
        print("[LabScope] start_gui.ps1 %s%s" % (" ".join(args), " -Open" if want_open else ""))
        rc = _run_ps1(root, args, want_open)
        if rc == 0:
            return 0
        # Ctrl+C / CTRL_CLOSE while the service was running is a normal stop.
        if rc in (-1073741510, 3221225786, 0xC000013A, 0xC000013A - (1 << 32)):
            return 0
        print("")
        print("[LabScope] start_gui.ps1 exited with code %d. Trying the direct Python fallback..." % rc)
        print("")
    else:
        print("[LabScope] start_gui.ps1 not found - using the direct Python fallback.")

    rc = _fallback(root, args, want_open, check_only, port_hint)
    if rc == 0:
        return 0
    print("")
    print("[LabScope] Startup failed (exit code %d)." % rc)
    print("            Logs       : reports\\logs\\gui_<yyyyMMdd>.log  (+ .err)")
    print("            Diagnostics: python scripts\\doctor.py")
    print("            Port busy  : run LabScope.exe with no port to auto-pick, or \"LabScope.exe 8100\".")
    _pause()
    return rc


if __name__ == "__main__":
    sys.exit(main())
