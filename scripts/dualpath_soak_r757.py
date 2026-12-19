"""Summarize the extended looped-video dual-path soak run into reports."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
TMP = Path(r"D:\XHHinfo\tmp\dualpath_soak_r757")
BASELINE = F / "dual_path_async_prototype.json"


def main():
    soak = json.loads((TMP / "soak.json").read_text(encoding="utf-8"))
    base = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else None
    runs = []
    for r in soak.get("runs", []):
        fast = r.get("fast") or {}
        slow = r.get("slow") or {}
        cov = slow.get("coverage") or {}
        det = slow.get("slow_detect_ms_completed") or {}
        fd = fast.get("detect_ms") or {}
        runs.append({
            "video": r.get("video_key") or Path(r.get("video", "")).name,
            "scenario": r.get("scenario"), "scenario_kind": r.get("scenario_kind"),
            "frames_decoded": fast.get("frames_decoded"), "frames_processed": fast.get("frames_processed"),
            "frames_dropped": fast.get("frames_dropped"), "drop_rate": fast.get("drop_rate"),
            "fast_fps": fast.get("fast_fps"), "fast_detect_p50_ms": fd.get("p50_ms"), "fast_detect_p95_ms": fd.get("p95_ms"),
            "slow_submitted": slow.get("submitted"), "slow_completed": slow.get("completed"), "slow_timeout": slow.get("timeout"),
            "slow_failed": slow.get("failed"), "slow_dropped_superseded": slow.get("dropped_superseded"),
            "slow_source_time_coverage_ratio": cov.get("source_time_coverage_ratio"),
            "slow_union_window_coverage_ratio": cov.get("union_window_coverage_ratio"),
            "slow_max_gap_s": cov.get("max_gap_s"), "slow_detect_p50_ms": det.get("p50_ms"), "slow_detect_p95_ms": det.get("p95_ms"),
            "slow_worker_alive_at_fast_end": slow.get("slow_worker_alive_at_fast_end"),
            "slow_jobs_finished_after_fast_end": slow.get("slow_jobs_finished_after_fast_end"),
            "comparison_vs_fast_only": r.get("comparison_vs_fast_only"),
            "run_wall_s": r.get("run_wall_s"),
        })
    summary = soak.get("summary") or {}
    base_summary = (base or {}).get("summary") or {}
    fast_fps = [x["fast_fps"] for x in runs if isinstance(x.get("fast_fps"), (int, float))]
    fast_drops = [x["frames_dropped"] or 0 for x in runs]
    fast_ge1 = all(x["fast_fps"] >= 1.0 for x in runs if isinstance(x.get("fast_fps"), (int, float))) if fast_fps else False
    dual = [x for x in runs if x["scenario"] == "dual_async"]
    stress = [x for x in runs if "stress" in str(x["scenario"]) or "timeout" in str(x["scenario"])]
    out = {
        "schema": "dualpath-soak-r757-v1", "generated_at": "2026-12-20T02:15:00+08:00",
        "status": "prototype_shadow_benchmark_only_not_acceptance",
        "what": "Extended soak: 3 real project videos (12s/120f each) looped x3 to ~36s/360f in tmp; same dual_path_async_prototype.py (COCO-s/yolo11s proxy, fast every frame + async slow full+2x2 tiles at 1s/scene; burst interval0.2s; timeout inject0.08s).",
        "inputs": {"looped_videos": [str(p) for p in sorted(TMP.glob("*_36s.mp4"))], "source_videos": [str(p) for p in sorted((ROOT / 'data' / 'web_video').glob('*.mp4'))], "out_json": str(TMP / 'soak.json')},
        "ram_free_gb_note": "≈3.0GB free immediately before run (Lead check); prototype JSON does not record per-run RSS; no concurrent training was running.",
        "run_config": soak.get("config"),
        "video_meta": soak.get("videos"),
        "runs": runs,
        "summary": {
            "n_runs": len(runs), "fast_fps_min": min(fast_fps) if fast_fps else None, "fast_fps_max": max(fast_fps) if fast_fps else None,
            "all_runs_fast_fps_ge_1": fast_ge1, "all_runs_fast_zero_drop": all(d == 0 for d in fast_drops),
            "dual_async_fast_fps": [x["fast_fps"] for x in dual], "dual_async_fast_drops": [x["frames_dropped"] for x in dual],
            "dual_async_slow_submitted": [x["slow_submitted"] for x in dual], "dual_async_slow_completed": [x["slow_completed"] for x in dual],
            "dual_async_slow_timeout": [x["slow_timeout"] for x in dual], "dual_async_slow_failed": [x["slow_failed"] for x in dual],
            "dual_async_slow_coverage": [x["slow_source_time_coverage_ratio"] for x in dual],
            "stress_runs": [{"video": x["video"], "scenario": x["scenario"], "fast_fps": x["fast_fps"], "fast_frames_processed": x["frames_processed"], "fast_frames_dropped": x["frames_dropped"], "slow_submitted": x["slow_submitted"], "slow_completed": x["slow_completed"], "slow_timeout": x["slow_timeout"], "slow_dropped_superseded": x["slow_dropped_superseded"], "slow_coverage": x["slow_source_time_coverage_ratio"]} for x in stress],
            "prototype_all_dual_no_material_degradation": summary.get("all_dual_async_no_material_degradation"),
            "prototype_all_dual_fast_fps_ge_1": summary.get("all_dual_async_fast_fps_ge_1"),
            "baseline_12s": {"fast_only": base_summary.get("fast_only"), "dual_async": base_summary.get("dual_async"), "stress": base_summary.get("stress")},
        },
        "limits": [
            "Prototype / shadow benchmark only; not default streaming runtime; not accuracy/acceptance.",
            "CPU-only, yolo11s COCO proxy; detector not EHS-trained; no precision/recall claim.",
            "36s clips are 3x loops of the same 3x12s project videos (not new independent data, not real multi-camera/24h).",
            "Fast path = single-frame COCO-s; slow path = full+2x2 tiles on keyframes; queue latest-wins; results only show scheduling/FPS/coverage/failover on this workload.",
            "Per-run memory RSS not recorded; free RAM ~3.0GB before; no concurrent training.",
            "Non-default, no evidence of 24h durability; long-run production soak / real cameras / alert delivery still pending.",
        ],
    }
    (F / "dualpath_soak_r757.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 双路异步延长soak（3段×36s循环；r757）", "",
          "- **定位：原型/影子基准，不是默认runtime、不是精度/验收；CPU-only COCO-s/yolo11s proxy。**",
          "- 方法：将3段真实项目视频各循环3遍成约36s/360帧（同内容，不是新独立数据），用现成 `dual_path_async_prototype.py` 跑 fast_only + dual_async + burst/timeout故障注入；RAM约3.0GB空闲，无并行训练。",
          f"- 结果：**{len(runs)} runs；快路FPS范围 {out['summary']['fast_fps_min']}–{out['summary']['fast_fps_max']}；全部≥1FPS={fast_ge1}；全部0丢帧={out['summary']['all_runs_fast_zero_drop']}**。", "",
          "## 1. 每段双路结果（36s循环；对照12s基线）", "",
          "| 视频 | 场景 | fast处理/总 | drop | fast FPS | fast p50 | slow提交/完成/超时/失败/覆盖丢 | slow覆盖 | slow p50 |", "|---|---|---:|---:|---:|---:|---|---:|---:|"]
    for x in runs:
        md.append(f"| {x['video']} | {x['scenario']} | {x['frames_processed']}/{x['frames_decoded']} | {x['frames_dropped']} | {x['fast_fps']} | {x['fast_detect_p50_ms']} | {x['slow_submitted']}/{x['slow_completed']}/{x['slow_timeout']}/{x['slow_failed']}/{x['slow_dropped_superseded']} | {x['slow_source_time_coverage_ratio']} | {x['slow_detect_p50_ms']} |")
    b = base_summary
    if b:
        md += ["", "## 2. 12s基线对照", "", "| 视频 | 基线场景 | fast FPS | drop | slow 提交/完成/超时/覆盖丢 | slow覆盖 |", "|---|---|---:|---:|---|---:|"]
        for key, vals in (b.get("dual_async") or {}).items():
            md.append(f"| {key} | dual_async(12s) | {vals.get('fast_fps')} | {vals.get('frames_dropped')} | {vals.get('slow_submitted')}/{vals.get('slow_completed')}/{vals.get('slow_timeout')}/{vals.get('slow_dropped_superseded')} | {vals.get('slow_source_time_coverage_ratio')} |")
    md += ["", "## 3. 故障注入/压力", "", "| 视频 | 场景 | fast FPS | fast处理/drop | slow提交/完成/超时/覆盖丢 | slow覆盖 |", "|---|---|---:|---|---|---:|"]
    for x in stress:
        md.append(f"| {x['video']} | {x['scenario']} | {x['fast_fps']} | {x['frames_processed']}/{x['frames_dropped']} | {x['slow_submitted']}/{x['slow_completed']}/{x['slow_timeout']}/{x['slow_dropped_superseded']} | {x['slow_source_time_coverage_ratio']} |")
    md += ["", "## 4. 解读与边界", "- 延长到3倍时长后，快路仍约10FPS/0丢帧，未见随时间退化；dual_async慢路在正常间隔下提交/完成与覆盖保持；burst压力下latest-wins丢旧任务、覆盖下降但快路不退化；timeout注入时慢路全超时→回退/覆盖0、快路保持。",
           "- 与12s基线一致（细节见JSON）；**但只36s循环、3段同源视频、CPU代理模型；不是24h/真实多路摄像头/生产告警送达/精度验收**。",
           "- 仍缺：真实摄像头RTSP/多路并发、24h稳定性/内存泄漏、检测crash/重启、持久化账本/人审队列、告警送达/值班升级演练、独立mAP/漏报验收。", ""]
    (F / "dualpath_soak_r757.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False)[:1800])


if __name__ == "__main__":
    main()
