"""r878 模型评测引擎单测：AP50 / 延迟统计 / 并发建议 / 费用估算 / pilot→全量。

全部用 fake llm，不联网、不花钱、不需要 GPU。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.model_benchmark_r878 import (  # noqa: E402
    MAX_WORKERS_UI, N_TOTAL,
    alert_lag, ap50, detect_coordinate_scale, estimate_cost, extract_json, iou,
    latency_stats, load_bench, parse_boxes, per_frame_seconds, processing_fps,
    recommend_concurrency, run_model_benchmark, run_with_pilot, to_pixel_box,
)


# ---------------------------------------------------------------- AP50
def _rec(gt, preds):
    return {"gt": gt, "preds": [{"xyxy": p[0], "conf": p[1], "cls": 0} for p in preds]}


def test_ap50_perfect_predictions():
    recs = [
        _rec([[10, 10, 110, 110]], [([10, 10, 110, 110], 0.9)]),
        _rec([[0, 0, 50, 50]], [([1, 1, 50, 50], 0.8)]),
    ]
    out = ap50(recs)
    assert out["ap50"] == 1.0
    assert out["tp"] == 2 and out["gt"] == 2 and out["preds"] == 2
    assert out["recall"] == 1.0 and out["precision"] == 1.0


def test_ap50_half_known_example():
    """1 TP(conf .9) + 1 FP(conf .5)，gt=2 → all-point 插值 AP=0.5。"""
    recs = [
        _rec([[10, 10, 110, 110]], [([10, 10, 110, 110], 0.9)]),
        _rec([[0, 0, 50, 50]], [([500, 500, 600, 600], 0.5)]),
    ]
    out = ap50(recs)
    assert out["ap50"] == pytest.approx(0.5, abs=1e-6)
    assert out["tp"] == 1 and out["gt"] == 2
    assert out["recall"] == 0.5 and out["precision"] == 0.5


def test_ap50_low_iou_is_fp():
    recs = [_rec([[0, 0, 100, 100]], [([0, 0, 100, 40], 0.99)])]  # IoU 0.4 < .5
    out = ap50(recs)
    assert out["ap50"] == 0.0 and out["tp"] == 0 and out["preds"] == 1


def test_ap50_duplicate_pred_only_one_tp():
    gt = [[0, 0, 100, 100]]
    recs = [_rec(gt, [([0, 0, 100, 100], 0.9), ([0, 0, 100, 100], 0.8)])]
    out = ap50(recs)
    assert out["tp"] == 1 and out["preds"] == 2
    assert out["ap50"] == pytest.approx(1.0)  # 召回在第一个 pred 就到顶


def test_ap50_empty_gt_is_zero_not_crash():
    out = ap50([_rec([], [([0, 0, 10, 10], 0.5)])])
    assert out["ap50"] == 0.0 and out["gt"] == 0 and out["recall"] is None


def test_iou_basics():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0
    assert iou([0, 0, 10, 10], [5, 5, 15, 15]) == pytest.approx(25 / 175, abs=1e-6)


# ---------------------------------------------------------------- 坐标尺度
def test_detect_scale_pixel():
    assert detect_coordinate_scale([10, 20, 400, 660], 500, 667) == "pixel"


def test_detect_scale_norm_1000_when_exceeds_image():
    # 500x667 的图里出现 y=1000 → 只能是 0–1000 归一化
    assert detect_coordinate_scale([0, 0, 500, 1000], 500, 667) == "norm_0_1000"
    # 小图 300x255 里出现 700 → 明显超边，仍判归一化
    assert detect_coordinate_scale([100, 100, 700, 500], 300, 255) == "norm_0_1000"


def test_detect_scale_norm_0_1_and_empty():
    assert detect_coordinate_scale([0.1, 0.2, 0.9, 0.95], 500, 667) == "norm_0_1"
    assert detect_coordinate_scale([], 500, 667) == "empty"


def test_to_pixel_box_maps_norm():
    assert to_pixel_box([0, 0, 1000, 1000], 500, 400, "norm_0_1000") == [0, 0, 500, 400]
    assert to_pixel_box([0.5, 0.5, 1.0, 1.0], 200, 100, "norm_0_1") == [100, 50, 200, 100]
    # 超出画布要夹住
    assert to_pixel_box([-10, -10, 999, 999], 100, 100, "pixel") == [0, 0, 100, 100]


def test_parse_boxes_pixel_and_fence():
    text = '```json\n{"boxes":[{"xyxy":[10,20,110,220],"type":"bottle","confidence":0.93}]}\n```'
    out = parse_boxes(text, 500, 667)
    assert out["ok"] and out["scale"] == "pixel"
    assert out["boxes"][0]["xyxy"] == [10, 20, 110, 220]
    assert out["boxes"][0]["confidence"] == 0.93


def test_parse_boxes_normalized_scaled_to_pixels():
    text = json.dumps({"boxes": [{"xyxy": [100, 200, 900, 1000], "confidence": 0.8}]})
    out = parse_boxes(text, 1000, 500)   # 最长边 1000 → 坐标不超边，但 900..1000
    assert out["scale"] == "pixel"       # 1000x500 图：900/1000 更像像素，保持像素
    out2 = parse_boxes(text, 500, 400)   # 500x400 图里出现 1000 → 归一化
    assert out2["scale"] == "norm_0_1000"
    assert out2["boxes"][0]["xyxy"] == [50.0, 80.0, 450.0, 400.0]


def test_parse_boxes_garbage_and_empty():
    assert parse_boxes("我不知道", 100, 100)["ok"] is False
    assert parse_boxes("", 100, 100)["raw_error"] == "json_parse_failed"
    assert parse_boxes('{"foo": 1}', 100, 100)["raw_error"] == "no_boxes_field"
    assert parse_boxes('{"boxes": []}', 100, 100)["ok"] is True


def test_extract_json_from_surrounding_text():
    obj = extract_json('模型说：{"boxes":[]} 以上。')
    assert obj == {"boxes": []}
    assert extract_json("no json here") is None


# ---------------------------------------------------------------- 延迟统计
def test_latency_stats_known_values():
    st = latency_stats([1.0, 2.0, 3.0, 4.0])
    assert st["n"] == 4
    assert st["mean_s"] == pytest.approx(2.5)
    assert st["p50_s"] == pytest.approx(2.5)
    assert st["p95_s"] == pytest.approx(3.85)
    assert st["max_s"] == 4.0 and st["min_s"] == 1.0


def test_latency_stats_empty_and_negative_filtered():
    assert latency_stats([])["n"] == 0
    assert latency_stats([])["mean_s"] is None
    assert latency_stats([-5, 2.0])["n"] == 1


# ---------------------------------------------------------------- 并发建议
def test_recommend_concurrency_typical_6s():
    out = recommend_concurrency([6.0])
    assert out["required_workers"] == 9        # 6 * 1.0 * 1.5
    assert out["min_workers_for_1fps"] == 6
    assert out["recommended_workers"] == 12    # 向上取整到常用档位
    assert out["expected_fps_at_workers"] == pytest.approx(2.0)


def test_recommend_concurrency_zero_latency():
    out = recommend_concurrency([0.0, 0.0])
    assert out["recommended_workers"] == 1
    assert out["expected_fps_at_workers"] is None
    assert "没有可用延迟样本" in out["note"]


def test_recommend_concurrency_no_samples():
    out = recommend_concurrency([])
    assert out["recommended_workers"] == 1 and out["avg_latency_s"] == 0.0


def test_recommend_concurrency_huge_latency_caps():
    out = recommend_concurrency([1e6])
    assert out["recommended_workers"] == MAX_WORKERS_UI
    assert out["capped_by_max_workers"] is True
    assert out["expected_fps_at_workers"] == pytest.approx(MAX_WORKERS_UI / 1e6)


def test_recommend_concurrency_target_fps_2():
    out = recommend_concurrency([1.0], target_fps=2.0)
    assert out["required_workers"] == 3        # 1 * 2 * 1.5
    assert out["recommended_workers"] == 4
    assert out["expected_fps_at_workers"] == pytest.approx(4.0)


def test_recommend_concurrency_no_safety():
    out = recommend_concurrency([3.0], safety=1.0)
    assert out["required_workers"] == 3 and out["min_workers_for_1fps"] == 3


# ---------------------------------------------------------------- 预警滞后 / 每帧
def test_per_frame_and_fps():
    assert per_frame_seconds([6.0], workers=3)["mean"] == pytest.approx(2.0)
    assert processing_fps([6.0], workers=3) == pytest.approx(0.5)
    assert per_frame_seconds([], workers=2)["mean"] is None


def test_alert_lag_enough_workers():
    lag = alert_lag([2.0] * 5, workers=8)
    assert lag["saturated"] is False
    assert lag["p50_s"] >= 2.0 and lag["p95_s"] >= 2.0
    assert lag["p50_s"] < 4.0   # 有富余时不至于太离谱


def test_alert_lag_saturated_when_too_few_workers():
    lag = alert_lag([5.0] * 3, workers=2)
    assert lag["saturated"] is True
    assert lag["p50_s"] is None and lag["p95_s"] is None


def test_alert_lag_no_samples():
    lag = alert_lag([], workers=4)
    assert lag["p50_s"] is None and lag["saturated"] is True


# ---------------------------------------------------------------- 费用估算
def test_estimate_cost_free_model():
    est = estimate_cost(n_images=16, model="glm-4v-flash")
    assert est["cost"]["usd_low"] == 0.0 and est["cost"]["usd_high"] == 0.0
    assert est["tokens"]["in_total"] == 16 * 1000
    assert est["tokens"]["out_total_range"] == [16 * 500, 16 * 1000]


def test_estimate_cost_scales_with_n():
    a = estimate_cost(n_images=8, model="deepseek/deepseek-v4.1-flash")
    b = estimate_cost(n_images=56, model="deepseek/deepseek-v4.1-flash")
    assert b["tokens"]["in_total"] == 7 * a["tokens"]["in_total"]
    assert b["cost"]["usd_mid"] > a["cost"]["usd_mid"]
    assert b["time"]["worst_case_seconds"] >= b["time"]["wall_seconds_range"][1]


def test_estimate_cost_unknown_model_reports_no_money():
    est = estimate_cost(n_images=8, model="totally-unknown-model")
    assert est["cost"]["usd_mid"] is None
    assert "价格未知" in est["cost"]["basis"]


def test_estimate_cost_explicit_price_and_workers():
    est = estimate_cost(n_images=10, model="whatever", workers=4,
                        usd_per_mtok_in=1.0, usd_per_mtok_out=2.0,
                        in_tokens_per_image=1000, out_tokens_range=(500, 500))
    exp = 10000 / 1e6 * 1.0 + 10 * 500 / 1e6 * 2.0
    assert est["cost"]["usd_low"] == pytest.approx(exp, abs=1e-6)
    assert est["time"]["workers"] == 4
    assert est["time"]["wall_seconds_range"][0] == 10  # 10 张 * 4s / 4


# ---------------------------------------------------------------- 题目加载
def test_load_bench_subset_and_full():
    b8 = load_bench(n_images=8)
    assert b8["n_loaded"] == 8 and b8["is_subset"] is True
    assert b8["n_total_available"] == N_TOTAL
    assert "子集" in b8["subset_note"]
    b56 = load_bench(n_images=56)
    assert b56["n_loaded"] == 56 and b56["is_subset"] is False
    assert sum(len(i["gt_container"]) for i in b56["items"]) == 439
    for it in b56["items"]:
        assert it["width"] > 0 and it["height"] > 0


def test_bench_first_k_is_prefix_of_full():
    full = load_bench(n_images=56)["items"]
    k = load_bench(n_images=12)["items"]
    assert [x["sample_id"] for x in k] == [x["sample_id"] for x in full[:12]]


# ---------------------------------------------------------------- 端到端（fake llm）
def _fake_llm(latency=0.01, fail_ids=(), bad_json_ids=(), calls=None,
              norm=True, usage=(1000, 600)):
    bench = {it["image"]: it for it in load_bench(n_images=56)["items"]}

    def _call(image_path, prompt):
        if calls is not None:
            calls.append(image_path)
        it = bench[Path(image_path).as_posix()] if Path(image_path).as_posix() in bench else None
        if it is None:  # 路径分隔符差异兜底
            it = next(v for k, v in bench.items() if Path(k).name == Path(image_path).name)
        sid = it["sample_id"]
        if sid in fail_ids:
            return {"text": "", "usage": None, "latency_s": latency,
                    "error": "HTTP 500: boom"}
        if sid in bad_json_ids:
            return {"text": "这里是框：我觉得有 3 个瓶子", "usage": None,
                    "latency_s": latency, "error": None}
        boxes = []
        for xy in it["gt_container"]:
            if norm:
                boxes.append({"xyxy": [xy[0] / it["width"] * 1000, xy[1] / it["height"] * 1000,
                                       xy[2] / it["width"] * 1000, xy[3] / it["height"] * 1000],
                              "type": "bottle", "confidence": 0.9})
            else:
                boxes.append({"xyxy": xy, "type": "bottle", "confidence": 0.9})
        u = {"prompt_tokens": usage[0], "completion_tokens": usage[1]} if usage else None
        return {"text": json.dumps({"boxes": boxes}), "usage": u,
                "latency_s": latency, "error": None}
    return _call


def test_run_model_benchmark_end_to_end_perfect():
    res = run_model_benchmark(_fake_llm(latency=0.02), n_images=6, workers=2,
                              model_name="fake-model")
    assert res["schema"] == "model-benchmark-r878-v1"
    assert res["n_images"] == 6 and res["bench"]["is_subset"] is True
    assert res["accuracy"]["ap50"] == pytest.approx(1.0)
    assert res["accuracy"]["parse_rate"] == 1.0
    assert res["accuracy"]["failed_requests"] == 0
    assert res["accuracy"]["detected_scales"] == {"norm_0_1000": 6}
    assert res["latency"]["mean_s"] == pytest.approx(0.02)
    assert res["tokens"]["prompt_tokens"] == 6000
    assert res["tokens"]["completion_tokens"] == 3600
    assert res["tokens"]["n_with_usage"] == 6
    # 结果里必须有用户要的四个字段
    assert "recommended_workers" in res and "min_workers_for_1fps" in res
    assert set(res["per_frame_seconds"]) == {"mean", "p50", "p95"}
    assert "p50_s" in res["alert_lag_seconds"] and "p95_s" in res["alert_lag_seconds"]
    assert res["processing_fps_at_workers"] is not None
    assert "当前 workers=" in res["human_summary"]
    assert res["cost_estimate"]["tokens"]["n_images"] == 6


def test_run_model_benchmark_counts_failures_and_parse_errors():
    bench = load_bench(n_images=4)
    ids = [it["sample_id"] for it in bench["items"]]
    res = run_model_benchmark(_fake_llm(fail_ids={ids[0]}, bad_json_ids={ids[1]}),
                              images=bench["items"], n_images=4, workers=2)
    acc = res["accuracy"]
    assert acc["failed_requests"] == 1
    assert acc["parse_ok"] == 2           # 1 个失败 + 1 个解析不出
    assert acc["parse_rate"] == 0.5
    assert res["accuracy"]["preds"] >= 0


def test_run_model_benchmark_progress_callback_and_workers_cap():
    seen = []
    res = run_model_benchmark(_fake_llm(), n_images=4, workers=99,
                              on_progress=lambda d, t, i: seen.append((d, t)))
    assert res["workers_used"] == 64          # 内部上限
    assert len(seen) == 4 and seen[-1] == (4, 4)


def test_run_model_benchmark_zero_latency_does_not_crash():
    res = run_model_benchmark(_fake_llm(latency=0.0), n_images=3, workers=1)
    assert res["latency"]["mean_s"] == 0.0
    assert res["recommended_workers"] == 1
    # 0 延迟 = 立即出结果 → 不排队、滞后 0
    assert res["alert_lag_seconds"]["saturated"] is False
    assert res["alert_lag_seconds"]["p50_s"] == 0.0


def test_run_model_benchmark_all_fail():
    bench = load_bench(n_images=3)
    ids = {it["sample_id"] for it in bench["items"]}
    res = run_model_benchmark(_fake_llm(fail_ids=ids), images=bench["items"],
                              n_images=3, workers=1)
    assert res["accuracy"]["failed_requests"] == 3
    assert res["accuracy"]["ap50"] == 0.0
    # 全失败 → 成功样本的延迟统计为空，但失败请求的耗时仍记在 all_requests
    assert res["latency"]["mean_s"] is None
    assert res["latency"]["all_requests"]["mean_s"] == 0.01
    assert res["recommended_workers"] == 1


# ---------------------------------------------------------------- pilot → 全量
def test_run_with_pilot_then_full():
    calls = []
    res = run_with_pilot(_fake_llm(calls=calls), n_images=5, pilot_images=1, workers=2)
    assert len(calls) == 5                      # r896 MB-05：pilot 的 1 张在全量里复用，不再重复调
    assert res["n_images"] == 5
    assert res["pilot"]["n"] == 1
    assert res["pilot"]["avg_latency_s"] == pytest.approx(0.01)
    assert res["pre_run_estimate"]["time"]["latency_basis"] == "实测单次延迟"
    assert res["accuracy"]["ap50"] == pytest.approx(1.0)


def test_run_with_pilot_only_pilot():
    calls = []
    res = run_with_pilot(_fake_llm(calls=calls), n_images=1, pilot_images=1, workers=1)
    assert len(calls) == 1
    assert res["n_images"] == 1
