#!/usr/bin/env python3
"""一键环境体检：把「装和跑」相关的状态压成十几行，每行一个 ✔/⚠/✘。

用法：
    .venv/Scripts/python.exe scripts/doctor.py              # 中文可读
    .venv/Scripts/python.exe scripts/doctor.py --json       # 机器可读（CI/测试）
    .venv/Scripts/python.exe scripts/doctor.py --no-network # 跳过 Ollama 探测
    .venv/Scripts/python.exe scripts/doctor.py --strict     # 把 ⚠ 也当失败
    .venv/Scripts/python.exe scripts/doctor.py --root D:\\somewhere  # 体检另一个目录

退出码：0 = 没有 ✘ 项；1 = 至少一个 ✘ 项（--strict 时 ⚠ 也算）。

隐私约定：只报「有 / 无 / 从哪来」，**绝不打印任何 Key 值**。
说明文档：docs/OPS_r875.md
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

try:  # 复用 check_env 的 .env / Key 优先级逻辑，保证与启动脚本、GUI 同源
    import check_env  # type: ignore[import-not-found]
except Exception:  # pragma: no cover - 仅在文件被拿走时发生
    check_env = None  # type: ignore[assignment]

OK, WARN, FAIL, SKIP = "ok", "warn", "fail", "skip"
UNICODE_MARKS = {OK: "✔", WARN: "⚠", FAIL: "✘", SKIP: "·"}
ASCII_MARKS = {OK: "[OK]", WARN: "[WARN]", FAIL: "[FAIL]", SKIP: "[SKIP]"}

CORE_DEPS = ("flask", "PIL", "requests", "numpy")
OPTIONAL_DEPS = ("ultralytics", "rapidocr_onnxruntime", "pytest", "cv2")
REQUIRED_CONFIGS = ("policy.json", "prompt_templates.json", "fusion_sources.json",
                    "zones.json", "strategy_current.json")
WEIGHT_FILES = ("lab_items_yolo.pt", "heinsight_chemical.pt")
LFS_POINTER = b"version https://git-lfs.github.com/spec/v1"
DEFAULT_PORT = 8000
PORT_SCAN = 10


# --------------------------------------------------------------------------- 小工具
def _item(key: str, label: str, status: str, detail: str, hint: str = "") -> Dict[str, str]:
    return {"key": key, "label": label, "status": status, "detail": detail, "hint": hint}


def _marks() -> Dict[str, str]:
    """逐个字符判断控制台编码吃不吃得下，吃不下就退回 ASCII 标记。

    GBK 控制台能显示 ✔ 但显示不了 ⚠，所以必须逐字符判定，不能整体判定。
    """
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    marks: Dict[str, str] = {}
    for status, unicode_mark in UNICODE_MARKS.items():
        try:
            unicode_mark.encode(encoding)
            marks[status] = unicode_mark
        except (UnicodeEncodeError, LookupError):
            marks[status] = ASCII_MARKS[status]
    return marks


def _human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} TB"


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError, ModuleNotFoundError):
        return False


def _port_in_use(port: int, host: str = "127.0.0.1", timeout: float = 0.25) -> bool:
    """连得上就算占用；连接被拒 = 空闲（与 start_gui.ps1 的判定一致）。"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        return sock.connect_ex((host, port)) == 0
    except OSError:
        return False
    finally:
        sock.close()


def _dir_usage(path: Path, budget_seconds: float = 3.0) -> tuple[int, int, bool]:
    """返回 (总字节, 文件数, 是否因超时提前结束)。大目录不许把体检拖死。"""
    total = 0
    files = 0
    deadline = time.monotonic() + budget_seconds
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [d for d in dirnames if d not in (".git", ".venv", "node_modules")]
        for name in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, name))
            except OSError:
                continue
            files += 1
        if time.monotonic() > deadline:
            return total, files, True
    return total, files, False


# --------------------------------------------------------------------------- 各项检查
def check_python() -> Dict[str, str]:
    version = sys.version_info
    text = f"{version.major}.{version.minor}.{version.micro}"
    if (version.major, version.minor) < (3, 9):
        return _item("python", "Python 版本", FAIL, f"{text}（需要 ≥ 3.9）",
                     "装 Python 3.9+ 后跑 python scripts/bootstrap.py")
    return _item("python", "Python 版本", OK, f"{text}（{sys.executable}）")


def check_venv(root: Path) -> Dict[str, str]:
    if os.name == "nt":
        vpy = root / ".venv" / "Scripts" / "python.exe"
    else:
        vpy = root / ".venv" / "bin" / "python"
    inside_venv = sys.prefix != sys.base_prefix
    if vpy.is_file() and inside_venv:
        return _item("venv", "虚拟环境 .venv", OK, f"可用（当前解释器就在其中：{vpy}）")
    if vpy.is_file():
        return _item("venv", "虚拟环境 .venv", WARN, "目录存在，但当前解释器不是它",
                     "改用 .venv\\Scripts\\python.exe 运行本脚本")
    if inside_venv:
        return _item("venv", "虚拟环境 .venv", WARN, "当前在别的虚拟环境里，仓库没有 .venv",
                     "python scripts/bootstrap.py 建仓库自己的 .venv")
    return _item("venv", "虚拟环境 .venv", WARN, "未找到 .venv（用的是系统 Python）",
                 "python scripts/bootstrap.py")


def check_deps() -> Dict[str, str]:
    missing_core = [name for name in CORE_DEPS if not _has_module(name)]
    missing_optional = [name for name in OPTIONAL_DEPS if not _has_module(name)]
    if missing_core:
        return _item("deps", "关键依赖", FAIL,
                     f"缺 {', '.join(missing_core)}",
                     "pip install -r requirements.txt（或 python scripts/bootstrap.py）")
    detail = f"{len(CORE_DEPS)}/{len(CORE_DEPS)} 核心依赖就位"
    if missing_optional:
        detail += f"；可选缺 {', '.join(missing_optional)}"
    return _item("deps", "关键依赖", OK, detail)


def check_configs(root: Path) -> Dict[str, str]:
    configs = root / "configs"
    if not configs.is_dir():
        return _item("configs", "配置目录", FAIL, "缺少 configs/ 目录",
                     "git status 看看是不是没拉全")
    missing = [name for name in REQUIRED_CONFIGS if not (configs / name).is_file()]
    if missing:
        return _item("configs", "配置目录", FAIL, f"缺 {', '.join(missing)}",
                     "从版本库恢复 configs/（这些是入库文件，不要手改）")
    return _item("configs", "配置目录", OK, f"{len(REQUIRED_CONFIGS)} 个关键配置齐全")


def check_dotenv(root: Path) -> Dict[str, str]:
    env_file = root / ".env"
    if not env_file.is_file():
        return _item("dotenv", "配置文件 .env", WARN, "不存在（将使用模拟模式）",
                     "cp .env.example .env 后填 SAFETY_LLM_API_KEY")
    if check_env is None:
        return _item("dotenv", "配置文件 .env", OK, "存在（未解析）")
    loaded = check_env.load_env_file(env_file)
    return _item("dotenv", "配置文件 .env", OK, f"存在（本次读入 {loaded} 项；不显示值）")


def _saved_llm_config(root: Path) -> Dict[str, Any]:
    path = root / "configs" / "llm_config.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def check_keys(root: Path) -> List[Dict[str, str]]:
    """两条：.env / 环境变量里的 Key、configs/llm_config.json 里的 Key。"""
    saved = _saved_llm_config(root)
    if check_env is None:
        return [_item("key_env", "API Key（.env）", SKIP, "无法解析（check_env 不可用）"),
                _item("key_config", "API Key（llm_config.json）", SKIP, "无法解析")]

    settings = check_env.resolve_settings(saved)
    source = check_env.key_source(settings, saved)
    env_key = bool(os.getenv("SAFETY_LLM_API_KEY"))
    cfg_key = bool(str(saved.get("api_key") or "").strip())

    if settings["api_key"]:
        env_item = _item(
            "key_env", "API Key（.env / 环境变量）", OK,
            "已配置" if env_key else "未配置",
            "" if env_key else f"当前生效 Key 来源：{source}",
        )
        cfg_item = _item(
            "key_config", "API Key（configs/llm_config.json）", OK,
            "已配置" if cfg_key else "未配置（当前生效的 Key 来自 .env）",
        )
        return [env_item, cfg_item]

    return [
        _item("key_env", "API Key（.env / 环境变量）", WARN, "未配置",
              ".env 里填 SAFETY_LLM_API_KEY=...（不填就是模拟模式，界面能跑但不出真实结论）"),
        _item("key_config", "API Key（configs/llm_config.json）", WARN, "未配置",
              "也可以在 GUI「设置」里填一次，会写进 configs/llm_config.json"),
    ]


def check_port(start: int = DEFAULT_PORT) -> Dict[str, str]:
    if not _port_in_use(start):
        return _item("port", "端口", OK,
                     f"{start} 空闲（start_gui 默认从这里自动挑）")
    free = next((port for port in range(start + 1, start + PORT_SCAN) if not _port_in_use(port)), None)
    if free:
        return _item("port", "端口", WARN, f"{start} 被占用；自动挑端口会选 {free}",
                     "直接跑 start_gui.bat 就会自动换端口；想固定用 -Port <端口>")
    return _item("port", "端口", WARN,
                 f"{start}-{start + PORT_SCAN - 1} 都被占用",
                 ".\\start_gui.ps1 -Port <其它端口>，或先找出占用进程（Get-Process / netstat -ano）")


def check_ollama(host: str = "127.0.0.1", port: int = 11434, timeout: float = 1.5) -> Dict[str, str]:
    url = f"http://{host}:{port}/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310 - 固定本机地址
            payload = json.loads(response.read().decode("utf-8", "replace") or "{}")
    except Exception:
        return _item("ollama", "Ollama（可选）", SKIP, "未运行",
                     "可选组件：需要本地大模型加速时再 ollama serve；不影响规则/模拟模式")
    models = payload.get("models") if isinstance(payload, dict) else None
    count = len(models) if isinstance(models, list) else 0
    return _item("ollama", "Ollama（可选）", OK, f"在线，本机 {count} 个模型")


def check_gpu() -> Dict[str, str]:
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.free",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=8,
        )
    except (OSError, subprocess.SubprocessError):
        return _item("gpu", "GPU / 显存（可选）", SKIP, "没检测到 NVIDIA GPU（可跳过）")
    if proc.returncode != 0 or not (proc.stdout or "").strip():
        return _item("gpu", "GPU / 显存（可选）", SKIP, "没检测到 NVIDIA GPU（可跳过）")
    first = (proc.stdout or "").strip().splitlines()[0]
    parts = [chunk.strip() for chunk in first.split(",")]
    name = parts[0] if parts else "NVIDIA GPU"
    detail = name
    if len(parts) >= 3:
        try:
            total = float(parts[1]) / 1024
            free = float(parts[2]) / 1024
            detail = f"{name}；显存 {free:.1f}/{total:.1f} GB 可用"
        except ValueError:
            pass
    return _item("gpu", "GPU / 显存（可选）", OK, detail)


def check_weights(root: Path) -> Dict[str, str]:
    models_dir = root / "models"
    if not models_dir.is_dir():
        return _item("weights", "模型权重", WARN, "没有 models/ 目录（本地 YOLO 会跳过）",
                     "git lfs pull 拉权重，或不管它——缺权重会回退/跳过本地检测")
    present: List[str] = []
    pointers: List[str] = []
    missing: List[str] = []
    for name in WEIGHT_FILES:
        path = models_dir / name
        if not path.is_file():
            missing.append(name)
            continue
        try:
            with path.open("rb") as handle:
                head = handle.read(128)
        except OSError:
            missing.append(name)
            continue
        if head.startswith(LFS_POINTER):
            pointers.append(name)
        else:
            present.append(f"{name}（{path.stat().st_size / 1024 / 1024:.0f} MB）")
    if pointers:
        return _item("weights", "模型权重", WARN, f"Git LFS 指针未展开：{', '.join(pointers)}",
                     "git lfs install && git lfs pull")
    if missing:
        return _item("weights", "模型权重", WARN,
                     f"缺 {', '.join(missing)}（本地检测会跳过/回退）",
                     "git lfs pull；只想跑界面可以先不管")
    return _item("weights", "模型权重", OK, "；".join(present))


def check_reports(root: Path) -> Dict[str, str]:
    reports = root / "reports"
    if not reports.is_dir():
        return _item("reports", "reports/ 占用", SKIP, "目录不存在")
    total, files, hit_budget = _dir_usage(reports)
    prefix = "≥ " if hit_budget else ""
    detail = f"{prefix}{_human(total)}，{files} 个文件"
    if total >= 1024 * 1024 * 1024 or hit_budget:
        return _item("reports", "reports/ 占用", WARN, detail,
                     "python scripts/cleanup_reports.py 先看预览，确认后加 --apply")
    return _item("reports", "reports/ 占用", OK, detail)


def check_tests(root: Path) -> Dict[str, str]:
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return _item("tests", "测试目录", WARN, "没有 tests/ 目录",
                     "确认仓库拉全（tests/ 是入库目录）")
    count = len(list(tests_dir.glob("test_*.py")))
    if not _has_module("pytest"):
        return _item("tests", "测试目录", WARN, f"{count} 个测试文件，但没装 pytest",
                     "pip install pytest")
    return _item("tests", "测试目录", OK, f"{count} 个测试文件，pytest 可用")


def check_launchers(root: Path) -> Dict[str, str]:
    present = [name for name in ("start_gui.bat", "start_gui.ps1", "start_gui.sh")
               if (root / name).is_file()]
    if "start_gui.ps1" not in present and "start_gui.bat" not in present:
        return _item("launcher", "启动脚本", FAIL, "没找到 start_gui.bat / start_gui.ps1",
                     "仓库根目录应自带这两个文件")
    return _item("launcher", "启动脚本", OK, "、".join(present))


# --------------------------------------------------------------------------- 汇总与输出
def collect(root: Path, no_network: bool = False) -> Dict[str, Any]:
    root = Path(root).resolve()
    items: List[Dict[str, str]] = [
        check_python(),
        check_venv(root),
        check_deps(),
        check_configs(root),
        check_dotenv(root),
    ]
    items.extend(check_keys(root))
    items.extend([
        check_port(),
        check_gpu(),
        check_weights(root),
        check_reports(root),
        check_tests(root),
        check_launchers(root),
    ])
    if no_network:
        items.insert(7, _item("ollama", "Ollama（可选）", SKIP, "已跳过网络探测（--no-network）"))
    else:
        items.insert(7, check_ollama())

    counts = {OK: 0, WARN: 0, FAIL: 0, SKIP: 0}
    for item in items:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {
        "schema_version": 1,
        "root": str(root),
        "python": sys.executable,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "counts": counts,
        "ok": counts[FAIL] == 0,
        "items": items,
    }


def render_text(report: Dict[str, Any]) -> None:
    marks = _marks()
    print("== LabScope 环境体检 ==")
    print(f"   项目根目录：{report['root']}")
    print("")
    for item in report["items"]:
        mark = marks.get(item["status"], "?")
        print(f" {mark} {item['label']}：{item['detail']}")
        if item.get("hint"):
            print(f"     → {item['hint']}")
    counts = report["counts"]
    print("")
    print(f"合计 {len(report['items'])} 项："
          f"{marks[OK]} {counts[OK]}　{marks[WARN]} {counts[WARN]}　"
          f"{marks[FAIL]} {counts[FAIL]}　{marks[SKIP]} {counts[SKIP]}")
    if counts[FAIL]:
        print(f"退出码 1：有 {counts[FAIL]} 项 {marks[FAIL]} 需要先处理。")
    elif counts[WARN]:
        print(f"退出码 0：没有硬失败，{marks[WARN]} 项按需处理（大多是可选项）。")
    else:
        print("退出码 0：全绿，直接 start_gui.bat 就能跑。")
    print("说明：docs/OPS_r875.md")


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="doctor",
        description="一键体检：Python/依赖/配置/Key/端口/Ollama/GPU/权重/报告/测试",
    )
    parser.add_argument("--root", default=str(PROJECT_ROOT), help="要体检的项目根目录（默认本仓库）")
    parser.add_argument("--json", action="store_true", help="输出 JSON（CI / 测试用）")
    parser.add_argument("--no-network", action="store_true", help="跳过 Ollama 探测")
    parser.add_argument("--strict", action="store_true", help="⚠ 也按失败处理")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"[ERROR] 目录不存在：{root}", file=sys.stderr)
        return 2

    report = collect(root, no_network=args.no_network)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        render_text(report)

    if report["counts"][FAIL]:
        return 1
    if args.strict and report["counts"][WARN]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
