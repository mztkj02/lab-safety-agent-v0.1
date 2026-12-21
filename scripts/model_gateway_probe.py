#!/usr/bin/env python3
"""模型能力网关探针（r816）。

真探测本机端点 + 逐条健康检查注册表。只做 ``GET /models`` / ``GET /v1/models``，
**不调用聊天/视觉生成 API**，不打印/不回显任何 key（只报环境变量是否已配置）。

用法（在仓库根目录）::

    .venv/Scripts/python.exe scripts/model_gateway_probe.py            # 表格 + 路由预览
    .venv/Scripts/python.exe scripts/model_gateway_probe.py --json     # 机器可读
    .venv/Scripts/python.exe scripts/model_gateway_probe.py --no-write # 不更新 last_health
    .venv/Scripts/python.exe scripts/model_gateway_probe.py --no-discover

默认会把健康检查结果写回 ``configs/model_registry.json`` 的 ``last_health``（可用
``--no-write`` 关闭）；探测本机 11434/1234/8000/8080 的 ``/v1/models``，超时 1 秒，
端口没开不报错。退出码 0（脚本自身异常才非 0）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import model_gateway as gw  # noqa: E402

_ROUTE_PREVIEWS = (
    ("bbox", "auto", False),
    ("bbox", "local_only", False),
    ("risk", "auto", False),
    ("risk", "auto", True),
    ("review_second_opinion", "auto", False),
    ("risk", "api_only", False),
)


def _fmt_ms(value) -> str:
    try:
        return f"{float(value):.1f}ms"
    except (TypeError, ValueError):
        return "-"


def _print_table(registry: dict, records: list[dict], wrote: bool, registry_path: Path) -> None:
    print("== 注册表健康（GET /models 或 weights 路径存在性；不调用聊天）==")
    print(f"registry: {registry_path.relative_to(ROOT) if registry_path.is_relative_to(ROOT) else registry_path}")
    print(f"{'id':<18} {'kind':<15} {'status':<16} {'latency':>9}  detail")
    print("-" * 100)
    for rec in records:
        print(
            f"{rec['id']:<18} {rec['kind']:<15} {rec['status']:<16} "
            f"{_fmt_ms(rec['latency_ms']):>9}  {rec['detail']}"
        )
    print(f"共 {len(records)} 条；last_health {'已写回 registry' if wrote else '未写回（--no-write）'}")


def _print_discovery(probes: list[dict]) -> None:
    print()
    print("== 本机端点探测（127.0.0.1:11434 Ollama / 1234 LM Studio / 8000 vLLM / 8080 llama.cpp）==")
    if not probes:
        print("跳过（--no-discover）")
        return
    for rec in probes:
        tail = f"{rec['model_count']} 个模型" if rec["status"] == "ok" else rec.get("detail", "unreachable")
        print(
            f"[{rec['status']:<11}] {rec['provider']:<10} 127.0.0.1:{rec['port']:<5} "
            f"{_fmt_ms(rec['latency_ms']):>9}  {tail}"
        )
    entries = [e for rec in probes for e in rec.get("entries", [])]
    print(f"发现模型：{len(entries)}")
    for entry in entries:
        print(
            f"  - {entry['name']}  @ {entry['provider']}:{entry['port']}  "
            f"caps={','.join(entry['capabilities'])}  id={entry['id']}"
        )


def _route_previews(registry: dict, verbose: bool = True) -> dict:
    if verbose:
        print()
        print("== 路由预览（只读注册表 last_health；不调用模型）==")
    routes: dict[str, dict] = {}
    for task, policy, require_vision in _ROUTE_PREVIEWS:
        result = gw.route(task, require_vision=require_vision, policy=policy, registry=registry)
        key = f"{task}/{'vision+' if require_vision else ''}{policy}"
        routes[key] = {
            "primary": result["primary"],
            "fallback_chain": result["fallback_chain"],
            "local_fusion_sources": [s["id"] for s in result["local_fusion_sources"]],
            "excluded": [item["id"] for item in result["excluded"]],
        }
        if verbose:
            excluded = ", ".join(item["id"] for item in result["excluded"]) or "-"
            print(f"{key:<36} primary={result['primary'] or '-'}")
            print(f"{'':<36} chain={' -> '.join(result['fallback_chain']) or '-'}")
            if result["local_fusion_sources"]:
                print(f"{'':<36} local_fusion={'+'.join(s['id'] for s in result['local_fusion_sources'])}")
            print(f"{'':<36} excluded={excluded}")
    return routes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="模型能力网关探针：真探测本机端点 + 注册表健康检查（不调用聊天 API）"
    )
    parser.add_argument("--json", action="store_true", help="输出 JSON（不打印表格）")
    parser.add_argument("--no-write", action="store_true", help="不回写 registry 的 last_health")
    parser.add_argument("--no-discover", action="store_true", help="跳过本机端点探测")
    parser.add_argument("--no-routes", action="store_true", help="跳过路由预览")
    parser.add_argument("--timeout", type=float, default=gw.DEFAULT_HEALTH_TIMEOUT, help="健康检查超时秒数（默认 3）")
    parser.add_argument(
        "--discover-timeout",
        type=float,
        default=gw.DEFAULT_DISCOVERY_TIMEOUT,
        help="本机端点探测超时秒数（默认 1，每个端点）",
    )
    parser.add_argument("--registry", default=None, help="注册表路径（默认 configs/model_registry.json）")
    args = parser.parse_args(argv)

    registry_path = Path(args.registry).resolve() if args.registry else gw.REGISTRY_PATH
    registry = gw.load_registry(registry_path)

    records: list[dict] = []
    for entry in registry["models"]:
        health = gw.check_health(entry, timeout=args.timeout)
        records.append(
            {
                "id": entry.get("id"),
                "kind": entry.get("kind"),
                "status": health["status"],
                "latency_ms": health.get("latency_ms"),
                "detail": health.get("detail", ""),
                "key_env": health.get("key_env"),
                "key_configured": health.get("key_configured"),
                "http_status": health.get("http_status"),
                "endpoint_models": health.get("endpoint_models"),
                "missing_paths": health.get("missing_paths"),
            }
        )

    wrote = False
    if not args.no_write:
        gw.save_registry(registry, registry_path)
        wrote = True

    probes = [] if args.no_discover else gw.probe_local_endpoints(timeout=args.discover_timeout)
    discovered = [entry for rec in probes for entry in rec.get("entries", [])]
    routes = {} if args.no_routes else _route_previews(registry, verbose=not args.json)

    if args.json:
        payload = {
            "registry": str(registry_path),
            "health": records,
            "wrote_last_health": wrote,
            "local_probes": probes,
            "discovered_models": discovered,
            "routes": routes,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        _print_table(registry, records, wrote, registry_path)
        _print_discovery(probes)
        print()
        print("提示：发现的本地模型可用 gw.add_user_model(...) 注册；未实测·仅供参考。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except Exception as exc:  # pragma: no cover - CLI 兜底
        print(f"[model_gateway_probe] failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
