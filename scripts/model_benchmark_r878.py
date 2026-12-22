#!/usr/bin/env python3
"""r878 CLI：用用户自己选的模型跑 56 张基准 → 准确率 + 反应时间 + 1FPS 并发建议。

默认（不加 --yes）只做「测前告知」：打印张数、workers、预计耗时、预计 token/费用、
最坏情况下限，然后退出，不花一分钱。用户确认后加 --yes 才真跑。

示例
  # 只看会花多少（默认 16 张 / 推荐并发）
  python scripts/model_benchmark_r878.py --model glm-4v-flash --n 16

  # 真跑 16 张
  python scripts/model_benchmark_r878.py --model glm-4v-flash --n 16 --yes

  # 全量 56 张、并发 4、结果写 json
  python scripts/model_benchmark_r878.py --model glm-4v-flash --all --workers 4 --yes --json out.json

  # 先用 1 张 pilot 校准耗时，再跑 n 张
  python scripts/model_benchmark_r878.py --model glm-4v-flash --n 32 --pilot --yes
  # --pilot 跑完 pilot 后会在 stdin 再问一次：y 才跑全量，n/回车/EOF 只停在 pilot。

  # 换别的 OpenAI 兼容端点（ollama / CommandCode / 自建）
  python scripts/model_benchmark_r878.py --base-url http://127.0.0.1:11434/v1 \
      --model qwen2.5vl:3b --api-key-env OLLAMA_API_KEY --n 8 --yes
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))  # R16-01：库内 `import cost_tracker_r885` 在 CLI 入口也要能解析

from src.model_benchmark_r878 import (  # noqa: E402
    DEFAULT_N, MAX_WORKERS_UI, N_TOTAL,
    _apply_total_only_cost_range, _total_only_price_bounds,
    build_llm_call, estimate_cost, load_bench,
    recommend_concurrency, run_model_benchmark, run_with_pilot,
)


def _print_cost_block(n: int, workers: int, model: str, est: dict,
                      rec_workers: int | None) -> None:
    tk = est["tokens"]
    co = est["cost"]
    tm = est["time"]
    print("=" * 72)
    print(f"⚠  测前告知：这一步会消耗 token / 可能花钱（模型 {model}）")
    print("=" * 72)
    print(f"  题目张数    : {n} 张"
          + ("（56 张全量）" if n >= N_TOTAL else f"（56 张里的前 {n} 张；k 越大越准）"))
    print(f"  并发 workers: {workers}"
          + (f"（建议值 {rec_workers}，可自行改 1–{MAX_WORKERS_UI}）" if rec_workers else ""))
    _totonly = int(tk.get("total_only_tokens") or 0)
    if _totonly:
        # R14-EVAL-04 残余：total-only 拆分未知 → 不打「输入 0 / 输出 0–0」的自相矛盾数字
        print(f"  token 合计  : ≈{tk['total_range'][0]:,} – {tk['total_range'][1]:,}"
              f"（其中 total-only {_totonly:,}；prompt/completion 拆分未知）")
    else:
        print(f"  输入 token  : ≈{tk['in_total']:,}（{tk['in_per_image']} / 张）")
        print(f"  输出 token  : ≈{tk['out_total_range'][0]:,} – {tk['out_total_range'][1]:,}")
    if co.get("usd_low") is not None:
        print(f"  预计费用    : ${co['usd_low']} – ${co['usd_high']}（约 ${co['usd_mid']}）"
              f"  [{co['basis']}]")
    else:
        print(f"  预计费用    : 未知单价 → 只报 token；{co.get('note', '')}")
    print(f"  预计耗时    : {tm['wall_human_range'][0]} – {tm['wall_human_range'][1]}"
          f"（{tm['latency_basis']}）")
    print(f"  最坏情况    : 不超过 {tm['worst_case_human']}（{tm['worst_case_note']}）")
    print(f"  计费口径    : {co['disclaimer']}")
    print("-" * 72)


def _f(v, unit: str = "") -> str:
    """None → '-'；其余带上单位。"""
    return "-" if v is None else f"{v}{unit}"


def _print_result(res: dict) -> None:
    acc = res["accuracy"]
    lat = res["latency"]
    tk = res["tokens"]
    conc = res["concurrency"]
    lag = res["alert_lag_seconds"]
    print("\n" + "=" * 72)
    print(f"结果：{res['model']}  |  {res['n_images']} 张  |  workers={res['workers_used']}"
          f"  |  墙钟 {res['wall_human']}")
    print("=" * 72)
    print(f"  准确率 AP50 : {acc['ap50']}  (TP {acc['tp']}/{acc['gt']}, preds {acc['preds']}, "
          f"recall {acc['recall']}, precision {acc['precision']})")
    print(f"  解析成功率  : {acc['parse_rate']} ({acc['parse_ok']}/{res['n_images']})"
          f"  失败请求 {acc['failed_requests']}")
    print(f"  坐标尺度    : {acc['detected_scales']}")
    print(f"  反应时间    : mean {_f(lat['mean_s'], 's')} | p50 {_f(lat['p50_s'], 's')} | "
          f"p95 {_f(lat['p95_s'], 's')} | max {_f(lat['max_s'], 's')}")
    print(f"  token       : in {tk['prompt_tokens']:,} / out {tk['completion_tokens']:,}"
          f"（{tk['n_with_usage']} 张有 usage）")
    print(f"  建议并发    : {conc['recommended_workers']} 个（需求 {conc['required_workers']}，"
          f"p95 {_f(conc['p95_latency_s'], 's')}；只是建议，可自行改）")
    print(f"  1FPS 最低   : {conc['min_workers_for_1fps']} 个"
          f" | 该并发下吞吐 {_f(res['processing_fps_at_workers'], ' FPS')}")
    if lag.get("p50_s") is None:
        lag_line = "扛不住（中位延迟都超了），会持续排队"
    elif lag.get("p95_s") is None:
        lag_line = f"中位约 {lag['p50_s']} 秒前；最差（p95）当前并发扛不住，会排队"
    else:
        lag_line = f"中位约 {lag['p50_s']} 秒前，最差约 {lag['p95_s']} 秒前"
    print(f"  预警滞后    : {lag_line}")
    print(f"\n  👉 {res['human_summary']}")
    print("=" * 72)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="r878 模型评测：56 张图 → AP50 + 反应时间 + 1FPS 并发建议（默认只预估，--yes 才真跑）")
    ap.add_argument("--model", default=None, help="模型名，如 glm-4v-flash / qwen2.5vl:3b")
    ap.add_argument("--base-url", default=None, help="OpenAI 兼容端点（默认读 .env）")
    ap.add_argument("--api-key-env", default="SAFETY_LLM_API_KEY", help="API Key 的环境变量名")
    ap.add_argument("--image-format", default=None, choices=[None, "base64", "data_uri"],
                    help="base64=不带前缀（智谱），data_uri=带 data: 前缀（多数端点）")
    ap.add_argument("--n", "--limit", dest="n", type=int, default=DEFAULT_N,
                    help=f"测前 n 张（1..56，默认 {DEFAULT_N}）")
    ap.add_argument("--all", action="store_true", help="等价 --n 56（全量）")
    ap.add_argument("--workers", type=int, default=None,
                    help=f"并发 1..{MAX_WORKERS_UI}（默认=推荐值；用户可随意改小/改大）")
    ap.add_argument("--target-fps", type=float, default=1.0, help="目标帧率（默认 1 FPS）")
    ap.add_argument("--safety", type=float, default=1.5, help="并发安全系数（默认 1.5）")
    ap.add_argument("--pilot", action="store_true",
                    help="先跑 1 张 pilot 校准；跑全量前在 stdin 再确认一次（y 才继续）")
    ap.add_argument("--yes", action="store_true", help="确认花钱，真跑")
    ap.add_argument("--max-cost-usd", type=float, default=None,
                    help="费用上限（估算超过就拒跑，需要显式确认）")
    ap.add_argument("--price-in", type=float, default=None, help="输入单价 USD/百万 token")
    ap.add_argument("--price-out", type=float, default=None, help="输出单价 USD/百万 token")
    ap.add_argument("--json", default=None, help="结果写到这个 json 文件")
    ap.add_argument("--keep-items", action="store_true", help="json 里保留每张明细（默认保留）")
    ap.add_argument("--no-items", action="store_true", help="json 里不要每张明细")
    ap.add_argument("--dry-run", action="store_true", help="只打印预估（同不加 --yes）")
    a = ap.parse_args(argv)

    n = N_TOTAL if a.all else max(1, min(int(a.n), N_TOTAL))
    # 无实测延迟时用经验值先给一个建议并发（仅用于展示）
    est_guess = estimate_cost(n_images=n, model=a.model, workers=a.workers or 1,
                              target_fps=a.target_fps, safety=a.safety,
                              usd_per_mtok_in=a.price_in, usd_per_mtok_out=a.price_out)
    guess_avg = sum(est_guess["time"]["avg_latency_s_range"]) / 2.0
    rec = recommend_concurrency([guess_avg], target_fps=a.target_fps,
                                safety=a.safety)["recommended_workers"]
    workers = a.workers if a.workers else rec
    if workers < 1 or workers > MAX_WORKERS_UI:
        print(f"workers 必须在 1..{MAX_WORKERS_UI} 之间（收到 {workers}）", file=sys.stderr)
        return 2
    est = estimate_cost(n_images=n, model=a.model, workers=workers,
                        target_fps=a.target_fps, safety=a.safety,
                        usd_per_mtok_in=a.price_in, usd_per_mtok_out=a.price_out)
    _print_cost_block(n, workers, a.model or "（.env 默认）", est, rec)

    if est["cost"].get("usd_mid") is not None and a.max_cost_usd is not None:
        if est["cost"]["usd_mid"] > a.max_cost_usd:
            print(f"✗ 预估 ${est['cost']['usd_mid']} 超过 --max-cost-usd ${a.max_cost_usd}，拒跑。"
                  f"\n  要真跑请提高上限或减小 --n / 改便宜模型。", file=sys.stderr)
            return 3
    if not a.yes or a.dry_run:
        print(f"（未真跑。确认无误后加 --yes；预估最坏耗时 {est['time']['worst_case_human']}）")
        return 0

    def _pilot_full_estimate(pre_est: dict) -> dict:
        """把库返回的 pilot 预估值换成 CLI 同口径（含 --price-in/out）的全量预估。"""
        if not isinstance(pre_est, dict):
            return {}
        tm = pre_est.get("time") if isinstance(pre_est.get("time"), dict) else {}
        rng = tm.get("avg_latency_s_range")
        if isinstance(rng, (list, tuple)) and len(rng) == 2 and rng[0] is not None:
            try:
                extra = {}
                tk = pre_est.get("tokens") if isinstance(pre_est.get("tokens"), dict) else {}
                if int(tk.get("total_only_tokens") or 0) > 0:
                    # R14-EVAL-03：total-only 库已按 in/out 区间算好 → 原样保留，别用 tokens_measured 重建
                    if a.price_in is None and a.price_out is None:
                        return pre_est
                    # R15-04 / R16-04：手填单价时用 CLI 价格重建 total-only 区间（单边也给，缺的边取台账价）
                    _b = _total_only_price_bounds(int(tk.get("total_only_tokens") or 0), model_name)
                    _pin = a.price_in if a.price_in is not None else (_b[0] if _b else None)
                    _pout = a.price_out if a.price_out is not None else (_b[1] if _b else None)
                    # R17-02：无台账价模型只给一边价时不能静默丢掉——缺的一边按同价估算并明确警告
                    if _pin is not None and _pout is None:
                        _pout = _pin
                        print("⚠ 只给了 --price-in（--price-out 未知）→ 另一边暂按同价估算，可能不准。", file=sys.stderr)
                    elif _pout is not None and _pin is None:
                        _pin = _pout
                        print("⚠ 只给了 --price-out（--price-in 未知）→ 另一边暂按同价估算，可能不准。", file=sys.stderr)
                    if _pin is not None and _pout is not None:
                        _reb = estimate_cost(
                            n_images=n, model=model_name, workers=workers,
                            target_fps=a.target_fps, safety=a.safety,
                            avg_latency_s=float(rng[0]),
                            in_tokens_per_image=0, out_tokens_range=(0, 0),
                            usd_per_mtok_in=_pin, usd_per_mtok_out=_pout,
                            tokens_measured=False)
                        _apply_total_only_cost_range(
                            _reb, int(tk.get("total_only_tokens") or 0), model_name, n,
                            price_bounds=(float(_pin), float(_pout)))
                        return _reb
                    return pre_est
                _rng_tok = tk.get("out_per_image_range")
                _measured = bool(tk.get("tokens_measured")) or "按实测 token" in str(
                    (pre_est.get("cost") or {}).get("basis") or "")
                if (_measured and isinstance(tk.get("in_per_image"), int)
                        and isinstance(_rng_tok, (list, tuple)) and len(_rng_tok) == 2):
                    # R4-EL-02：CLI 确认门的全量预估也要用 pilot 实测 token（与库返回同口径）。
                    extra = dict(
                        in_tokens_per_image=int(tk["in_per_image"]),
                        out_tokens_range=(int(_rng_tok[0]), int(_rng_tok[1])),
                        tokens_measured=True,
                    )
                return estimate_cost(
                    n_images=n, model=model_name, workers=workers,
                    target_fps=a.target_fps, safety=a.safety,
                    avg_latency_s=float(rng[0]),
                    usd_per_mtok_in=a.price_in, usd_per_mtok_out=a.price_out,
                    **extra,
                )
            except (TypeError, ValueError):
                pass
        return pre_est

    def _confirm_pilot_full(pre_est: dict) -> bool:
        """MB-09：pilot 跑完、全量任何请求之前，用 stdin 做第二次确认。"""
        calibrated = _pilot_full_estimate(pre_est) or est
        print("\n" + "=" * 72)
        print("pilot 已跑完；全量还一次都没开始。以下是校准后的全量预估：")
        _print_cost_block(n, workers, model_name or a.model or "（.env 默认）", calibrated, rec)
        mid = (calibrated.get("cost") or {}).get("usd_mid")
        if (a.max_cost_usd is not None and isinstance(mid, (int, float))
                and float(mid) > float(a.max_cost_usd)):
            print(f"✗ pilot 校准后的预估 ${mid} 超过 --max-cost-usd ${a.max_cost_usd}，不跑全量。",
                  file=sys.stderr)
            return False
        print("继续跑全量？输入 y 继续；其它 / 直接回车 / EOF 都停在 pilot：", end="", flush=True)
        try:
            answer = sys.stdin.readline()
        except (EOFError, KeyboardInterrupt):
            return False
        return answer.strip().lower() in ("y", "yes")

    t0 = time.time()
    try:
        llm_call = build_llm_call(model=a.model, base_url=a.base_url,
                                  api_key_env=a.api_key_env,
                                  image_format=a.image_format)
    except Exception as err:  # noqa: BLE001
        print(f"✗ 构造模型客户端失败：{err}", file=sys.stderr)
        return 4
    model_name = getattr(llm_call, "model", a.model) or (a.model or "unknown")
    bench = load_bench(n_images=n)
    print(f"题目来源: {bench['source']}  |  {bench['subset_note']}")

    def _progress(done: int, total: int, info: dict) -> None:
        if done == total or done % max(1, total // 10) == 0:
            lat = info.get("latency_s")
            print(f"  [{done}/{total}] {info.get('sample_id')} "
                  f"{lat}s preds={info.get('n_pred')} scale={info.get('scale')}"
                  f"{' ERROR=' + str(info.get('error'))[:80] if info.get('error') else ''}",
                  flush=True)

    try:
        if a.pilot:
            res = run_with_pilot(llm_call, n_images=n, pilot_images=1, workers=workers,
                                 target_fps=a.target_fps, safety=a.safety,
                                 model_name=model_name, on_progress=_progress,
                                 before_full=_confirm_pilot_full)
        else:
            res = run_model_benchmark(llm_call, n_images=n, workers=workers,
                                      model_name=model_name, target_fps=a.target_fps,
                                      safety=a.safety, on_progress=_progress,
                                      keep_items=not a.no_items)
    except KeyboardInterrupt:
        print("\n已中断（已完成的部分没保存）", file=sys.stderr)
        return 130

    if res.get("stopped_before_full"):
        print("\n已停在 pilot：未继续跑全量，未再调用模型。", flush=True)
    res["cli"] = {"args": {k: v for k, v in vars(a).items()},
                  "elapsed_s": round(time.time() - t0, 1)}
    _print_result(res)
    if a.json:
        out = Path(a.json)
        if not out.is_absolute():
            out = ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n结果已写: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
