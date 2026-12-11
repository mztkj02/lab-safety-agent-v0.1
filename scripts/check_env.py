#!/usr/bin/env python3
"""启动前环境自检：依赖、模型权重、Git LFS、模型配置。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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

    cfg = ROOT / "configs" / "llm_config.json"
    if cfg.exists():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            print(f"[OK] 模型配置：{data.get('base_url', '')} / {data.get('model', '')}")
            print("[OK] API Key 已配置" if data.get("api_key") else "[WARN] API Key 为空，将使用模拟模式")
        except Exception as exc:
            print(f"[WARN] 模型配置无法读取：{exc}")
            warnings += 1
    else:
        print("[WARN] 未找到 configs/llm_config.json，请从 example 复制并填写")

    print(f"完成：{warnings} 个警告")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
