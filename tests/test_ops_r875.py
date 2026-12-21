"""r875 运维/启动体验回归测试。

覆盖四件事：
1. scripts/doctor.py —— --json 结构稳定、退出码语义、绝不打印 Key 值；
2. scripts/cleanup_reports.py —— 默认 dry-run 不删东西、--apply 只删白名单、代码/配置/权重/数据不动；
3. start_gui.ps1 —— 关键契约（自动挑端口 / 就绪轮询 / -CheckOnly / -Open / -NoBrowser / BOM）；
4. start_gui.bat —— 委派给 ps1，且保留最小兜底实现。
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
DOCTOR = SCRIPTS / "doctor.py"
CLEANUP = SCRIPTS / "cleanup_reports.py"
START_PS1 = ROOT / "start_gui.ps1"
START_BAT = ROOT / "start_gui.bat"
DOCS = ROOT / "docs" / "OPS_r875.md"

IS_WINDOWS = os.name == "nt"
STATUSES = {"ok", "warn", "fail", "skip"}
DAY = 86400.0


# --------------------------------------------------------------------------- 小工具
def _child_env(**extra: str) -> dict:
    env = {key: value for key, value in os.environ.items() if key not in ("SAFETY_GUI_PORT", "SAFETY_GUI_HOST")}
    env["PYTHONIOENCODING"] = "utf-8"
    env.update(extra)
    return env


def _run_python(script: Path, args: list[str], timeout: int = 180, cwd: Path | None = None,
                env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd or ROOT), env=env or _child_env(),
        stdin=subprocess.DEVNULL, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
    )


def _powershell(script: Path, args: list[str], cwd: Path, timeout: int = 240,
                env: dict | None = None) -> subprocess.CompletedProcess:
    # 用 -Command 而不是 -File，只为了顺手把控制台输出编码设成 UTF-8，
    # 这样断言中文时可以按 utf-8 解码；脚本行为与 -File 完全一致。
    command = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
        f"& '{script}' {' '.join(args)}; exit $LASTEXITCODE"
    )
    return subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
        cwd=str(cwd), env=env or _child_env(),
        stdin=subprocess.DEVNULL, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
    )


def _free_port() -> int:
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])
    finally:
        sock.close()


def _port_open(port: int, timeout: float = 0.3) -> bool:
    sock = socket.socket()
    sock.settimeout(timeout)
    try:
        return sock.connect_ex(("127.0.0.1", port)) == 0
    finally:
        sock.close()


def _wait_port_closed(port: int, seconds: float = 20.0) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if not _port_open(port):
            return True
        time.sleep(0.25)
    return False


def _age(path: Path, days: float) -> None:
    stamp = time.time() - days * DAY
    os.utime(path, (stamp, stamp))


def _items(report: dict) -> dict:
    return {item["key"]: item for item in report["items"]}


# --------------------------------------------------------------------------- doctor.py
def test_doctor_json_is_structured_and_exit_code_matches_failures():
    proc = _run_python(DOCTOR, ["--json", "--no-network"])
    assert proc.returncode in (0, 1), proc.stderr
    report = json.loads(proc.stdout)

    assert report["schema_version"] == 1
    assert Path(report["root"]) == ROOT.resolve()
    items = report["items"]
    assert len(items) >= 12
    assert all(item["status"] in STATUSES for item in items)
    assert all(item["label"] and isinstance(item["hint"], str) for item in items)

    counts = report["counts"]
    assert sum(counts.values()) == len(items)
    assert counts["fail"] == sum(1 for item in items if item["status"] == "fail")
    assert report["ok"] is (counts["fail"] == 0)
    assert proc.returncode == (1 if counts["fail"] else 0)

    expected = {"python", "venv", "deps", "configs", "dotenv", "key_env", "key_config",
                "port", "gpu", "weights", "reports", "tests", "launcher"}
    assert expected <= set(_items(report))


def test_doctor_never_prints_api_key_value():
    proc = _run_python(DOCTOR, ["--json", "--no-network"])
    env_file = ROOT / ".env"
    if not env_file.is_file():
        pytest.skip("没有 .env，跳过 Key 泄漏检查")
    key_value = ""
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line.startswith("SAFETY_LLM_API_KEY="):
            key_value = line.split("=", 1)[1].strip().strip('"').strip("'")
    if len(key_value) < 8:
        pytest.skip(".env 里没有像样的 Key 值，跳过泄漏检查")
    # 只验证 stdout（人类可见的部分）；JSON 里同样不许出现
    assert key_value not in proc.stdout
    assert "api_key" not in proc.stdout or key_value not in proc.stdout


def test_doctor_text_output_uses_readable_marks():
    proc = _run_python(DOCTOR, ["--no-network"])
    assert proc.returncode in (0, 1), proc.stderr
    out = proc.stdout
    assert "环境体检" in out
    assert ("✔" in out) or ("[OK]" in out)  # 编码吃不下 Unicode 时退回 ASCII 是设计行为
    assert "合计" in out


def test_doctor_flags_missing_pieces_in_a_fake_project(tmp_path):
    fake = tmp_path / "proj"
    (fake / "tests").mkdir(parents=True)
    (fake / "tests" / "test_dummy.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    # 故意什么都不提供：没有 configs/、.env、models/、启动脚本

    proc = _run_python(DOCTOR, ["--json", "--no-network", "--root", str(fake)])
    assert proc.returncode == 1, proc.stdout
    report = json.loads(proc.stdout)
    items = _items(report)
    assert items["configs"]["status"] == "fail"
    assert items["dotenv"]["status"] == "warn"
    assert items["launcher"]["status"] == "fail"
    assert items["weights"]["status"] == "warn"
    assert items["venv"]["status"] in {"ok", "warn"}  # 取决于当前解释器，不强行断言


def test_doctor_strict_mode_fails_on_warnings(tmp_path):
    fake = tmp_path / "proj"
    fake.mkdir()
    loose = _run_python(DOCTOR, ["--json", "--no-network", "--root", str(fake)])
    strict = _run_python(DOCTOR, ["--json", "--no-network", "--strict", "--root", str(fake)])
    loose_report = json.loads(loose.stdout)
    assert loose_report["counts"]["fail"] > 0  # 空目录必然有硬失败
    assert loose.returncode == 1 and strict.returncode == 1


# --------------------------------------------------------------------------- cleanup_reports.py
def _build_cleanup_tree(tmp_path: Path) -> tuple[Path, dict[str, Path]]:
    root = tmp_path / "proj"
    paths: dict[str, Path] = {}

    def touch(rel: str, text: str = "x") -> Path:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    # 必须保留的：代码 / 配置 / 权重 / 数据 / 配置备份
    paths["code"] = touch("src/main.py", "print('hi')\n")
    paths["config"] = touch("configs/policy.json", "{}")
    paths["config_bak"] = touch("configs/policy.json.bak", "{}")
    paths["weights"] = touch("models/lab_items_yolo.pt", "weights")
    paths["data"] = touch("data/photo.jpg", "img")
    paths["dataset"] = touch("dataset/manifest.json", "{}")
    paths["tests"] = touch("tests/test_x.py", "def test_x():\n    pass\n")

    # 可以删的
    paths["pycache"] = touch("app/__pycache__/mod.cpython-312.pyc", "bytecode")
    paths["pytest_cache"] = touch(".pytest_cache/v/cache/lastfailed", "{}")
    paths["tmp_old"] = touch("tmp_old_work/blob.bin", "garbage")
    paths["report_old"] = touch("reports/old_run/report.json", "{}")
    paths["bak_old"] = touch("reports/old_run/notes.json.bak", "{}")

    # 必须保留的：最近的报告、reports/logs、顶层 tmp 里的新东西
    paths["report_fresh"] = touch("reports/fresh_run/report.json", "{}")
    paths["report_logs"] = touch("reports/logs/gui_20260101.log", "log line")
    paths["tmp_fresh"] = touch("tmp_recent_work/blob.bin", "garbage")

    for key in ("tmp_old", "report_old", "report_logs", "pytest_cache", "bak_old"):
        _age(paths[key], 40)
    # 目录的 mtime 决定它整体是否超期，所以目录本身也要"变旧"
    _age(root / "tmp_old_work", 40)
    _age(root / "reports" / "old_run", 40)
    _age(root / "reports" / "logs", 40)
    return root, paths


def test_cleanup_dry_run_deletes_nothing(tmp_path):
    root, paths = _build_cleanup_tree(tmp_path)
    proc = _run_python(CLEANUP, ["--json", "--root", str(root)])
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)

    assert report["apply"] is False
    assert report["total_items"] > 0
    assert report["freed_bytes"] == 0
    assert report["deleted_items"] == 0
    assert report["kinds"]["cache"]["items"] >= 2
    assert report["kinds"]["tmp"]["items"] >= 1
    assert report["kinds"]["report"]["items"] >= 1

    for path in paths.values():
        assert path.exists(), f"dry-run 不该删东西：{path}"


def test_cleanup_apply_only_touches_whitelist(tmp_path):
    root, paths = _build_cleanup_tree(tmp_path)
    proc = _run_python(CLEANUP, ["--json", "--root", str(root), "--apply"])
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)

    assert report["apply"] is True
    assert report["total_items"] == report["deleted_items"]
    assert report["freed_bytes"] > 0
    assert report["failures"] == []

    # 白名单内：删掉
    for key in ("pycache", "pytest_cache", "tmp_old", "report_old", "bak_old"):
        assert not paths[key].exists(), f"应该被清理：{key}"

    # 白名单外 + 保留规则：必须还在
    for key in ("code", "config", "config_bak", "weights", "data", "dataset", "tests",
                "report_fresh", "report_logs", "tmp_fresh"):
        assert paths[key].exists(), f"不该被删：{key}"


def test_cleanup_keeps_everything_when_nothing_is_old(tmp_path):
    root, paths = _build_cleanup_tree(tmp_path)
    proc = _run_python(CLEANUP, ["--json", "--root", str(root), "--days", "365", "--apply"])
    report = json.loads(proc.stdout)
    # 缓存类不受天数限制（删了会自动重建），其余超期项应该被 365 天挡住
    assert report["kinds"].get("tmp", {}).get("items", 0) == 0
    assert report["kinds"].get("report", {}).get("items", 0) == 0
    assert paths["report_old"].exists() and paths["tmp_old"].exists()


def test_cleanup_rejects_zero_days(tmp_path):
    root, _paths = _build_cleanup_tree(tmp_path)
    proc = _run_python(CLEANUP, ["--json", "--root", str(root), "--days", "0", "--apply"])
    assert proc.returncode == 2
    assert (root / "reports" / "old_run" / "report.json").exists()


def test_cleanup_text_output_explains_dry_run(tmp_path):
    root, _paths = _build_cleanup_tree(tmp_path)
    proc = _run_python(CLEANUP, ["--root", str(root)])
    assert proc.returncode == 0
    out = proc.stdout
    assert "dry-run" in out
    assert "--apply" in out
    assert "白名单" in out


# --------------------------------------------------------------------------- start_gui.ps1
def test_start_gui_ps1_has_required_contract():
    script = START_PS1.read_text(encoding="utf-8-sig")
    # 自动挑端口 + 就绪轮询
    assert "/api/status" in script
    assert "Test-HttpReady" in script
    assert "Test-PortFree" in script
    assert "Start-Process" in script
    # 用户可见的契约
    assert "服务已就绪" in script
    assert "Ctrl+C" in script
    assert "-Open" in script and "-NoBrowser" in script and "-CheckOnly" in script
    assert "-NoLog" in script and "$useLog = -not $NoLog" in script  # 日志默认开，-NoLog 关
    assert "SAFETY_GUI_PORT" in script  # 兼容 r864 的行为
    assert "reports\\logs" in script or "reports/logs" in script  # -Log 默认位置
    assert "python scripts\\doctor.py" in script or "doctor.py" in script  # 失败时给可读建议


def test_start_gui_ps1_is_utf8_bom_lf():
    raw = START_PS1.read_bytes()
    # PowerShell 5.1 没有 BOM 会把中文当 ANSI 读，必须留 BOM
    assert raw.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" not in raw


def test_start_gui_bat_delegates_and_keeps_legacy_fallback():
    bat = START_BAT.read_bytes().decode("utf-8", "replace")
    assert "start_gui.ps1" in bat              # 委派
    assert "-ExecutionPolicy Bypass" in bat    # 绕过执行策略
    assert "legacy" in bat                     # 兜底实现仍在
    # r864 契约：不能因为改 r875 就丢掉端口/环境变量逻辑
    assert "SAFETY_GUI_PORT" in bat and "%~1" in bat and "8000" in bat and "~dp0" in bat
    assert b"\r\n" in START_BAT.read_bytes()


@pytest.mark.skipif(not IS_WINDOWS, reason="PowerShell 启动器只在 Windows 上跑")
def test_start_gui_ps1_check_only_reports_port_without_serving():
    port = _free_port()
    proc = _powershell(START_PS1, ["-CheckOnly", "-Port", str(port), "-NoBrowser"], cwd=ROOT)
    out = proc.stdout + proc.stderr
    assert proc.returncode == 0, out
    assert "/api/status" in out
    assert str(port) in out
    assert "环境自检" in out
    assert not _port_open(port), " -CheckOnly 不许真的起服务"


@pytest.mark.skipif(not IS_WINDOWS, reason="start_gui.bat 只在 Windows 上跑")
def test_start_gui_bat_check_only_end_to_end():
    proc = subprocess.run(
        ["cmd", "/c", "start_gui.bat", "-CheckOnly"],
        cwd=str(ROOT), env=_child_env(), stdin=subprocess.DEVNULL,
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    assert proc.returncode == 0, out
    assert "/api/status" in out


FAKE_SERVER = '''\
"""测试用假服务：只实现 /api/status，用来验证启动脚本的就绪轮询。"""
import argparse
import json
import http.server

parser = argparse.ArgumentParser()
parser.add_argument("command", nargs="?")
parser.add_argument("--host", default="127.0.0.1")
parser.add_argument("--port", type=int, required=True)
parser.add_argument("--debug", action="store_true")
args, _unknown = parser.parse_known_args()


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"ok": True, "path": self.path}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


server = http.server.ThreadingHTTPServer((args.host, args.port), Handler)
print("fake server on %s:%d" % (args.host, args.port), flush=True)
server.serve_forever()
'''


@pytest.mark.skipif(not IS_WINDOWS, reason="PowerShell 启动器只在 Windows 上跑")
def test_start_gui_ps1_waits_for_ready_and_prints_banner(tmp_path):
    """用假服务实跑一次：应该能等到 /api/status 返回 200 并打出就绪横幅。"""
    fake = tmp_path / "proj"
    (fake / "src").mkdir(parents=True)
    (fake / "scripts").mkdir()
    (fake / "scripts" / "check_env.py").write_text('print("[OK] fake check_env")\n', encoding="utf-8")
    (fake / "src" / "main.py").write_text(FAKE_SERVER, encoding="utf-8")
    shutil.copyfile(START_PS1, fake / "start_gui.ps1")

    port = _free_port()
    env = _child_env(SAFETY_GUI_PYTHON=sys.executable)
    command = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
        f"& '{fake / 'start_gui.ps1'}' -Port {port} -NoBrowser -WaitSeconds 30"
    )
    proc = subprocess.Popen(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
        cwd=str(fake), env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    lines: list[str] = []

    def _pump() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            lines.append(line)

    reader = threading.Thread(target=_pump, daemon=True)
    reader.start()

    found = False
    deadline = time.time() + 120
    try:
        while time.time() < deadline:
            if any("已就绪" in line or f"127.0.0.1:{port}/api/status" in line for line in lines):
                found = True
                break
            if proc.poll() is not None:
                break
            time.sleep(0.2)
    finally:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       capture_output=True, timeout=60)
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()

    output = "".join(lines)
    assert found, "没有打出就绪横幅，输出：\n" + output[-3000:]
    assert "api/status" in output
    assert _wait_port_closed(port), f"测试结束后端口 {port} 还被占着"


# --------------------------------------------------------------------------- 文档
def test_ops_doc_exists_and_covers_the_basics():
    assert DOCS.is_file(), "缺少 docs/OPS_r875.md"
    text = DOCS.read_text(encoding="utf-8")
    for keyword in ("start_gui", "doctor.py", "cleanup_reports.py", "端口",
                    "就绪", "日志", "常见故障"):
        assert keyword in text, f"OPS 文档缺少「{keyword}」"
