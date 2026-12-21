#!/usr/bin/env python3
"""启动前环境自检：依赖、模型权重、Git LFS、模型配置。

模型配置与 `src/main.py status` 同源：先读 `.env` / 环境变量（`SAFETY_LLM_*`），
再读 `configs/llm_config.json`（仅当保存的配置显式 `override_env` 时覆盖环境变量）。
本脚本只打印“是否配置/来源”，**不打印任何 Key 值**。
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
DEFAULTS = {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"}


def load_env_file(path: Path = ENV_FILE) -> int:
    """最小 `.env` 解析（与 src/llm.py::load_env_file 同语义），返回载入条数。

    只写 os.environ（已存在的环境变量优先），不打印/不返回任何值。
    """
    if not path.is_file():
        return 0
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return 0

    loaded = 0
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.lower().startswith("export "):
            line = line[7:].strip()
        key, _, value = line.partition("=")
        key = key.strip()
        if not key or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key not in os.environ:
            os.environ[key] = value
            loaded += 1
    return loaded


def resolve_settings(saved: dict | None = None) -> dict:
    """按 src/llm.py::load_llm_settings 的优先级解析生效配置。

    `override_env=False`（默认）时环境变量（含刚读入的 .env）优先；
    `override_env=True` 时 configs/llm_config.json 优先。
    返回的 ``api_key`` 仅用于判断是否为空，绝不打印。
    """
    saved = saved if isinstance(saved, dict) else {}
    settings = {
        "base_url": str(saved.get("base_url") or DEFAULTS["base_url"]).strip(),
        "model": str(saved.get("model") or DEFAULTS["model"]).strip(),
        "api_key": str(saved.get("api_key") or ""),
        "override_env": bool(saved.get("override_env", False)),
    }
    if not settings["override_env"]:
        for field, env in (("base_url", "SAFETY_LLM_BASE_URL"), ("model", "SAFETY_LLM_MODEL"),
                           ("api_key", "SAFETY_LLM_API_KEY")):
            value = os.getenv(env)
            if value:
                settings[field] = value.strip()
    return settings


def key_source(settings: dict, saved: dict | None = None) -> str:
    """返回生效 API Key 的来源描述（不含值）；空 Key 返回空串。"""
    saved = saved if isinstance(saved, dict) else {}
    if not settings.get("api_key"):
        return ""
    if settings.get("override_env") and saved.get("api_key"):
        return "configs/llm_config.json"
    if os.getenv("SAFETY_LLM_API_KEY"):
        return ".env / 环境变量"
    return "configs/llm_config.json"


def main() -> int:
    warnings = 0
    print("== lab-safety-agent 环境自检 ==")

    for module in ("flask", "PIL", "ultralytics", "rapidocr_onnxruntime"):
        ok = importlib.util.find_spec(module) is not None
        print(f"[{'OK' if ok else 'WARN'}] {module}")
        warnings += 0 if ok else 1

    for name in ("lab_items_yolo.pt", "heinsight_chemical.pt"):
        path = ROOT / "models" / name
        if not path.exists():
            print(f"[WARN] 缺少模型：{path}")
            warnings += 1
            continue
        with path.open("rb") as handle:
            head = handle.read(128)
        if head.startswith(b"version https://git-lfs.github.com/spec/v1"):
            print(f"[WARN] {name} 仍是 Git LFS 指针，请执行 git lfs pull")
            warnings += 1
        else:
            print(f"[OK] {name} ({path.stat().st_size / 1024 / 1024:.1f} MB)")

    # 模型配置：先读 .env（环境变量优先），再按 src.llm 的优先级合并 llm_config.json。
    env_loaded = load_env_file(ENV_FILE)
    if ENV_FILE.is_file():
        print(f"[OK] 已读取 .env（{env_loaded} 项；不显示值；已有环境变量优先）")

    cfg = ROOT / "configs" / "llm_config.json"
    saved: dict = {}
    cfg_ok = False
    if cfg.exists():
        try:
            loaded = json.loads(cfg.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("顶层必须是 JSON 对象")
            saved = loaded
            cfg_ok = True
        except Exception as exc:
            print(f"[WARN] 模型配置无法读取：{exc}")
            warnings += 1
    settings = resolve_settings(saved)

    if cfg_ok:
        print(f"[OK] 模型配置：{settings['base_url']} / {settings['model']}")
    elif not cfg.exists():
        if settings["api_key"]:
            print(f"[OK] 模型配置（来自 .env / 环境变量）：{settings['base_url']} / {settings['model']}")
        else:
            print("[WARN] 未找到 configs/llm_config.json，请从 example 复制并填写（或改用 .env 的 SAFETY_LLM_* 配置）")
            warnings += 1

    source = key_source(settings, saved)
    if settings["api_key"]:
        print("[OK] API Key 已配置")
        print(f"[OK] API Key 来源：{source}（不显示值；与 src/main.py status 使用同一优先级）")
    else:
        print("[WARN] API Key 为空，将使用模拟模式")
        warnings += 1

    print(f"完成：{warnings} 个警告")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
