"""r887 风险判读基准单测：打包校验 / 评分口径（miss、FP、per-type、gap）/ fake 运行器。

全部离线：llm_call 用 fake（或 deliberately 异常），不联网、不花钱。
评分口径用 r817 的真实 v3.1/v3.2/v3 预测 CSV 做 parity 对账。
"""
from __future__ import annotations

import copy
import csv
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from src import risk_benchmark_r887 as R  # noqa: E402

BENCH_DIR = ROOT / "data" / "benchmark_risk_r785"
RISK_RECALL = ROOT / "reports" / "fusion" / "resident_optimizer" / "risk_recall"
EXPECTED_STATUS = {"yes": 4, "partial": 27, "no": 40}
EXPECTED_TYPES = {"reagent_management": 18, "spill_or_obstruction": 6,
                  "packaging_damage": 5, "flammable_near_heat": 3}
PENDING_15 = {
    "extkimi_001", "extkimi_009", "extkimi_010", "epaextra_004", "epaextra_007",
    "epaextra_011", "epaextra_002", "epa_chemicals_above_utensils",
    "epa_mercury_jars_above_sink", "epa_big_piney_mercury_spill",
    "extkimi_003", "extkimi_004", "extkimi_005", "commons_099", "commons_100",
}


@pytest.fixture(scope="module")
def bench():
    return R.load_benchmark()


# ===========================================================================
# 1. 打包校验（data/benchmark_risk_r785）
# ===========================================================================
def test_pack_counts_and_structure(bench):
    assert bench["schema"] == "benchmark-risk-r785-v1"
    assert bench["n_images"] == 71
    items = bench["items"]
    assert len(items) == 71
    assert len({it["sample_id"] for it in items}) == 71

    got_status = {k: sum(1 for it in items if it["gold_status"] == k) for k in EXPECTED_STATUS}
    assert got_status == EXPECTED_STATUS
    assert bench["gold_status_counts"] == EXPECTED_STATUS
    assert bench["n_positives"] == 31 and bench["n_negatives"] == 40

    got_types = {}
    for it in items:
        for t in it["gold_types"]:
            got_types[t] = got_types.get(t, 0) + 1
    assert got_types == EXPECTED_TYPES
    assert bench["gold_type_counts"]["reagent_management"] == 18
    assert sum(got_types.values()) == 32  # 31 positive samples, one multi-label
    assert bench["multi_label_items"] == ["commons_317"]

    for it in items:
        for k in ("sample_id", "image", "gold_status", "gold_risk_types", "gold_types",
                  "gold_basis", "evidence", "license", "sha256", "width", "height", "group"):
            assert k in it, (it.get("sample_id"), k)
        assert it["image"].startswith("data/benchmark_risk_r785/images/")
        assert it["gold_types"] == it["gold_risk_types"] == R._norm_types(it["gold_risk_types_raw"])
        assert set(it["gold_types"]) <= set(R.CORE7)
        assert str(it["evidence"]).strip() and str(it["gold_basis"]).strip()
        if it["gold_status"] in ("yes", "partial"):
            assert it["gold_types"], it["sample_id"]
        else:
            assert it["gold_types"] == [], it["sample_id"]

    # gold 性质（必须随数字传播）
    assert bench["human_double_annotated"] is False
    assert bench["acceptance_ready"] is False
    comp = bench["gold_composition"]
    assert comp["ai_consensus"] == 42 and comp["user_adjudications_total"] == 29


def test_pack_sha256_byte_identical_and_dimensions(bench):
    from PIL import Image

    manifest = json.loads((ROOT / "data/real_ehs_independent_holdout_r785/manifest.json").read_text(encoding="utf-8"))
    src_map = {x["sample_id"]: x for x in manifest["items"]}
    src_dir = ROOT / "data/real_ehs_independent_holdout_r785/images"
    items = bench["items"]

    assert sorted(p.name for p in (BENCH_DIR / "images").iterdir()) == sorted(f"{sid}.jpg" for sid in src_map)

    total = 0
    for it in items:
        dst = ROOT / it["image"]
        src = src_dir / f"{it['sample_id']}.jpg"
        dst_bytes = dst.read_bytes()
        src_bytes = src.read_bytes()
        assert dst_bytes == src_bytes, it["sample_id"]  # 原字节复制，未重编码
        h = hashlib.sha256(dst_bytes).hexdigest()
        assert h == it["sha256"] == str(src_map[it["sample_id"]]["sha256"]).lower()
        assert len(dst_bytes) == it["bytes"] == src_map[it["sample_id"]]["bytes"]
        with Image.open(dst) as im:
            im.verify()
        with Image.open(dst) as im:
            assert im.size == (it["width"], it["height"])
        total += len(dst_bytes)
    assert total == 8601581  # 8,601,581 B = r785 源图总和


def test_pack_licenses(bench):
    lic = json.loads((BENCH_DIR / "licenses.json").read_text(encoding="utf-8"))
    assert lic["schema"] == "benchmark-risk-r785-licenses-v1"
    assert lic["n_samples"] == 71 and len(lic["by_sample"]) == 71
    assert lic["all_open"] is False
    assert lic["n_confirmed_open"] == 56 and lic["n_pending_verification"] == 15
    assert sum(lic["counts_by_license"].values()) == 71
    assert lic["counts_by_class"]["cc"] == 38
    assert lic["counts_by_class"]["public_domain"] == 12
    assert lic["counts_by_class"]["cc0"] == 3
    assert lic["counts_by_class"]["apache_dataset_metadata"] == 3

    pending_ids = {x["sample_id"] for x in lic["needs_verification"]}
    assert pending_ids == PENDING_15
    assert len(lic["needs_verification"]) == 15
    assert all("r831" in x["reason"] or "回源" in x["reason"] for x in lic["needs_verification"])
    for it in bench["items"]:
        row = lic["by_sample"][it["sample_id"]]
        assert row["license"] == it["license"]
        assert row["needs_verification"] == (it["sample_id"] in PENDING_15)
    assert bench["license_summary"]["n_pending_verification"] == 15
    assert bench["license_summary"]["all_open"] is False


def test_pack_verify_r887(bench):
    verify = json.loads((BENCH_DIR / "_verify_r887.json").read_text(encoding="utf-8"))
    assert verify["schema"] == "benchmark-risk-r785-verify-v1"
    assert verify["all_pass"] is True
    assert len(verify["checks"]) == 17
    assert all(c["pass"] is True for c in verify["checks"]), [c for c in verify["checks"] if not c["pass"]]
    names = {c["check"] for c in verify["checks"]}
    for need in ("sha256_copied_equals_source_71", "sha256_equals_manifest_71",
                 "gold_status_counts_yes4_partial27_no40", "gold_type_counts",
                 "images_dir_exactly_71_jpg", "licenses_cover_71_and_pending15_matches_r831"):
        assert need in names

    assert verify["n_images"] == 71 and verify["n_items"] == 71
    assert verify["stats"]["gold_status_counts"] == EXPECTED_STATUS
    assert verify["stats"]["gold_type_counts"] == EXPECTED_TYPES
    assert verify["stats"]["license_pending"] == 15
    assert verify["total_image_bytes"] == 8601581

    # files 清单与磁盘一致（不含 _verify 自身）
    on_disk = {str(p.relative_to(ROOT)).replace("\\", "/"): p.stat().st_size
               for p in BENCH_DIR.rglob("*") if p.is_file() and p.name != "_verify_r887.json"}
    listed = {f["path"]: f["bytes"] for f in verify["files"]}
    assert listed == on_disk
    assert verify["n_files_excluding_verify"] == len(on_disk)
    assert verify["total_bytes_excluding_verify"] == sum(on_disk.values())
    for need in ("data/benchmark_risk_r785/benchmark.json",
                 "data/benchmark_risk_r785/licenses.json",
                 "data/benchmark_risk_r785/README.md"):
        assert need in listed


# ===========================================================================
# 2. 评分口径（fake gold；手算期望）
# ===========================================================================
GOLD5 = [
    {"sample_id": "p_reagent", "gold_status": "yes",
     "gold_risk_types": ["reagent_management"]},
    {"sample_id": "p_spill_pack", "gold_status": "partial",
     "gold_risk_types": ["spill_or_obstruction", "packaging_damage"]},
    {"sample_id": "p_flammable", "gold_status": "partial",
     "gold_risk_types": ["flammable_near_heat"]},
    {"sample_id": "n_clean", "gold_status": "no", "gold_risk_types": []},
    {"sample_id": "n_clean2", "gold_status": "no", "gold_risk_types": []},
]


def _p(sid, types=None, auto=True, status=None, **extra):
    d = {"sample_id": sid, "predicted_risk_types": [] if types is None else types,
         "auto_decision_allowed": auto}
    if status is not None:
        d["prediction_status"] = status
    d.update(extra)
    return d


def test_score_risk_conservative_miss_fp_and_per_type():
    preds = [
        _p("p_reagent", ["reagent_management"], status="yes"),          # hit
        _p("p_spill_pack", [], auto=False, status="abstain"),           # abstain -> miss
        _p("p_flammable", ["reagent_management"], status="partial"),    # wrong type -> miss; reagent FP
        _p("n_clean", ["reagent_management"], status="partial"),        # negative auto FP
        _p("n_clean2", ["spill_or_obstruction"], auto=False, status="partial"),  # auto=false -> abstain
    ]
    rep = R.score_risk(GOLD5, preds)
    ov = rep["overall"]
    assert ov["positives_total"] == 3
    assert ov["positives_yes"] == 1 and ov["positives_partial"] == 2
    assert ov["hits_conservative"] == 1
    assert ov["misses_conservative"] == 2
    assert ov["abstain_positives"] == 1
    assert ov["auto_positives"] == 2
    assert ov["misses_auto_only"] == 1
    assert ov["negatives_total"] == 2
    assert ov["auto_false_positive_samples"] == 1
    assert ov["abstain_negatives"] == 1
    assert ov["miss_rate_conservative"] == 0.6667
    assert ov["miss_rate_auto_only"] == 0.5
    assert ov["hit_rate_conservative"] == 0.3333
    assert ov["fp_rate"] == 0.5
    # 扁平字段与 overall 一致
    assert rep["miss_rate"] == rep["miss_rate_conservative"] == 0.6667
    assert rep["fp_rate"] == 0.5
    assert rep["auto_false_positive_samples"] == 1 and rep["negatives_total"] == 2

    pt = rep["per_type"]
    # reagent: TP=1; FP=p_flammable 误报 + n_clean 阴性 FP = 2; TN=0
    assert (pt["reagent_management"]["support_total"], pt["reagent_management"]["tp"],
            pt["reagent_management"]["fn"], pt["reagent_management"]["fp"],
            pt["reagent_management"]["tn"]) == (1, 1, 0, 2, 0)
    assert pt["reagent_management"]["recall_broad"] == 1.0
    assert pt["reagent_management"]["precision_broad"] == 0.3333
    # spill: support=1 partial, abstain -> FN；p_reagent/p_flammable/n_clean 三张非abstain且无spill -> TN=3
    assert (pt["spill_or_obstruction"]["support_total"], pt["spill_or_obstruction"]["tp"],
            pt["spill_or_obstruction"]["fn"], pt["spill_or_obstruction"]["fp"],
            pt["spill_or_obstruction"]["tn"]) == (1, 0, 1, 0, 3)
    assert pt["spill_or_obstruction"]["abstain_on_positive"] == 1
    assert pt["spill_or_obstruction"]["recall_broad"] == 0.0
    assert pt["spill_or_obstruction"]["precision_broad"] is None
    # packaging 同 spill 结构
    assert (pt["packaging_damage"]["support_total"], pt["packaging_damage"]["tp"],
            pt["packaging_damage"]["fn"], pt["packaging_damage"]["tn"]) == (1, 0, 1, 3)
    # flammable: p_reagent + n_clean 非abstain且无 flammable -> TN=2
    assert (pt["flammable_near_heat"]["support_total"], pt["flammable_near_heat"]["tp"],
            pt["flammable_near_heat"]["fn"], pt["flammable_near_heat"]["tn"]) == (1, 0, 1, 2)
    assert pt["flammable_near_heat"]["insufficient_support"] is True
    # gap 类型不计支持、不参与验收；支持<5 的类进 warning
    assert pt["food_or_drink"]["support_total"] == 0 and pt["food_or_drink"]["evaluated"] is False
    # GOLD5 里 4 类支持都只有 1（<5），全部进 warning；gap 类 support=0 不算「支持不足」
    assert rep["support_warning"]["types_below_min_support"] == [
        "flammable_near_heat", "packaging_damage", "reagent_management", "spill_or_obstruction"]
    assert rep["gap_type_guard_ok"] is True and rep["gap_type_auto_violations"] == []


def test_score_risk_real_bench_support_warning(bench):
    rep = R.score_risk(bench["items"], [])
    # 空预测 = 全部 abstain：31 个阳性全漏，阴性全 abstain（不是 FP）
    assert rep["overall"]["misses_conservative"] == 31
    assert rep["overall"]["miss_rate_conservative"] == 1.0
    assert rep["overall"]["auto_false_positive_samples"] == 0
    assert rep["overall"]["abstain_negatives"] == 40
    assert rep["overall"]["abstain_positives"] == 31
    assert rep["missing_sample_ids"] == sorted(it["sample_id"] for it in bench["items"])
    assert rep["support_warning"]["types_below_min_support"] == ["flammable_near_heat"]
    assert rep["per_type"]["reagent_management"]["support_total"] == 18
    assert rep["per_type"]["spill_or_obstruction"]["support_total"] == 6
    assert rep["per_type"]["packaging_damage"]["support_total"] == 5
    assert rep["per_type"]["flammable_near_heat"]["support_total"] == 3
    assert rep["per_type"]["food_or_drink"]["support_total"] == 0
    assert rep["per_type"]["container_bulging"]["support_total"] == 0


def test_score_risk_missing_and_unknown():
    preds = [
        _p("p_reagent", ["reagent_management"], status="yes"),   # hit
        _p("p_flammable", ["reagent_management"], status="partial"),  # miss (wrong type)
        _p("n_clean", [], status="no"),                          # true negative
        _p("ghost", ["reagent_management"], status="partial"),   # unknown -> reported, not scored
    ]
    rep = R.score_risk(GOLD5, preds)
    assert rep["unknown_sample_ids"] == ["ghost"]
    assert rep["missing_sample_ids"] == ["n_clean2", "p_spill_pack"]
    assert rep["n_gold"] == 5 and rep["n_predictions"] == 4
    ov = rep["overall"]
    # 缺预测 p_spill_pack -> abstain + miss；缺预测 n_clean2 -> abstain negative（非 FP）
    assert ov["hits_conservative"] == 1
    assert ov["misses_conservative"] == 2
    assert ov["abstain_positives"] == 1
    assert ov["misses_auto_only"] == 1
    assert ov["auto_false_positive_samples"] == 0
    assert ov["abstain_negatives"] == 1


def test_score_risk_gap_type_auto_violations():
    gold = [
        {"sample_id": "p", "gold_status": "partial", "gold_risk_types": ["reagent_management"]},
        {"sample_id": "n", "gold_status": "no", "gold_risk_types": []},
    ]
    preds = [
        _p("p", ["reagent_management", "food_or_drink"], status="partial"),  # auto gap -> violation
        _p("n", ["container_bulging"], status="partial"),                    # auto gap -> violation
    ]
    rep = R.score_risk(gold, preds)
    assert rep["gap_type_guard_ok"] is False
    got = {(v["sample_id"], v["risk_type"], v["gold_status"]) for v in rep["gap_type_auto_violations"]}
    assert got == {("p", "food_or_drink", "partial"), ("n", "container_bulging", "no")}
    assert rep["per_type"]["food_or_drink"]["evaluated"] is False
    assert rep["per_type"]["container_bulging"]["evaluated"] is False
    # gap 是 CORE7 之一，per-type 也照常计 TP/FP/TN（但 evaluated=False 不用于验收）
    assert rep["per_type"]["food_or_drink"]["fp"] == 1
    assert rep["per_type"]["container_bulging"]["fp"] == 1
    # 阳性 p 已含正确 reagent -> 仍算 hit；gap 只算违规
    assert rep["overall"]["hits_conservative"] == 1
    assert rep["overall"]["auto_false_positive_samples"] == 1


def test_score_risk_input_forms_and_errors():
    preds_list = [
        _p("p_reagent", "reagent_management;", status="yes"),  # 分号串单类型
        _p("p_spill_pack", "spill_or_obstruction;packaging_damage", status="partial"),
        _p("p_flammable", "flammable_near_heat", status="partial"),
        _p("n_clean", "ABSTAIN"),
        _p("n_clean2", [], status="no"),
    ]
    rep_list = R.score_risk(GOLD5, preds_list)
    assert rep_list["overall"]["misses_conservative"] == 0
    assert rep_list["overall"]["auto_false_positive_samples"] == 0
    assert rep_list["overall"]["abstain_negatives"] == 1

    # gold 用 {sid: item} 形式；pred 用 {sid: pred} 形式；结果一致
    gold_map = {x["sample_id"]: {k: v for k, v in x.items() if k != "sample_id"} for x in GOLD5}
    pred_map = {p["sample_id"]: {k: v for k, v in p.items() if k != "sample_id"} for p in preds_list}
    rep_map = R.score_risk(gold_map, pred_map)
    assert rep_map["overall"] == rep_list["overall"]
    assert rep_map["per_type"] == rep_list["per_type"]

    # gold 用 gold_types 别名 + benchmark 文档形式也可
    alias = [{"sample_id": x["sample_id"], "gold_status": x["gold_status"],
              "gold_types": x["gold_risk_types"]} for x in GOLD5]
    rep_alias = R.score_risk({"items": alias}, preds_list)
    assert rep_alias["overall"] == rep_list["overall"]

    # 重复 pred / 重复 gold / 非法 gold_status 都显式报错（不静默吞）
    with pytest.raises(ValueError, match="duplicate sample_id in predictions"):
        R.score_risk(GOLD5, preds_list + [_p("p_reagent", [], status="no")])
    with pytest.raises(ValueError, match="duplicate sample_id in gold"):
        R.score_risk(GOLD5 + [GOLD5[0]], preds_list)
    with pytest.raises(ValueError, match="unknown gold_status"):
        R.score_risk([{"sample_id": "x", "gold_status": "maybe", "gold_risk_types": []}], [])


def test_score_risk_abstain_signals():
    gold = [{"sample_id": "p", "gold_status": "yes", "gold_risk_types": ["reagent_management"]},
            {"sample_id": "n", "gold_status": "no", "gold_risk_types": []}]
    # status=abstain 即使给了类型也算 abstain；abstain=true 同理
    for pred_p, pred_n in [
        (_p("p", ["reagent_management"], status="abstain"), _p("n", ["reagent_management"], status="abstain")),
        (_p("p", ["reagent_management"], abstain=True), _p("n", ["reagent_management"], abstain=True)),
        (_p("p", "ABSTAIN", status="yes"), _p("n", "ABSTAIN", status="partial")),
    ]:
        rep = R.score_risk(gold, [pred_p, pred_n])
        assert rep["overall"]["hits_conservative"] == 0
        assert rep["overall"]["misses_conservative"] == 1
        assert rep["overall"]["abstain_positives"] == 1
        assert rep["overall"]["auto_false_positive_samples"] == 0
        assert rep["overall"]["abstain_negatives"] == 1
        assert rep["gap_type_guard_ok"] is True


# ===========================================================================
# 3. 与 r817 真实预测的 parity（口径等价）
# ===========================================================================
@pytest.mark.parametrize("csv_name,exp_miss,exp_miss_rate,exp_fp,exp_fp_rate,exp_gap", [
    ("v31_predictions_r785.csv", 4, 0.129, 9, 0.225, True),
    ("v32_predictions_r785.csv", 4, 0.129, 12, 0.3, True),
    ("v3_predictions_r785.csv", 5, 0.1613, 18, 0.45, False),
])
def test_score_risk_parity_with_r817(bench, csv_name, exp_miss, exp_miss_rate, exp_fp, exp_fp_rate, exp_gap):
    import evaluate_holdout_r777 as H

    csv_path = RISK_RECALL / csv_name
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8-sig")))
    ref = H.score(H.load_gold(ROOT / "data/real_ehs_independent_holdout_r785/manifest.json"),
                  H.load_predictions(csv_path))
    ours = R.score_risk(bench["items"], rows)

    # 与 evaluate_holdout_r777.score 逐项一致（overall 的既有键 / per_type / gap / support）
    for k, v in ref["overall"].items():
        assert ours["overall"][k] == v, (csv_name, k)
    assert ours["per_type"] == ref["per_type"]
    assert ours["gap_type_auto_violations"] == ref["gap_type_auto_violations"]
    assert ours["gap_type_guard_ok"] == ref["gap_type_guard_ok"]
    assert ours["support_warning"] == ref["support_warning"]
    assert ours["unknown_sample_ids"] == ref["unknown_sample_ids"]
    assert ours["missing_sample_ids"] == ref["missing_sample_ids"]
    assert ours["n_gold"] == ref["n_gold"] and ours["n_predictions"] == ref["n_predictions"]

    # 基准回归数字（r817 报告口径）
    assert ours["misses_conservative"] == exp_miss
    assert ours["miss_rate_conservative"] == exp_miss_rate
    assert ours["auto_false_positive_samples"] == exp_fp
    assert ours["negatives_total"] == 40
    assert ours["fp_rate"] == exp_fp_rate
    assert ours["gap_type_guard_ok"] is exp_gap


def test_score_risk_v31_per_type_numbers(bench):
    rows = list(csv.DictReader((RISK_RECALL / "v31_predictions_r785.csv").open(encoding="utf-8-sig")))
    rep = R.score_risk(bench["items"], rows)
    pt = rep["per_type"]
    assert {t: (pt[t]["support_total"], pt[t]["tp"], pt[t]["fn"], pt[t]["fp"])
            for t in R.SCORED4} == {
        "reagent_management": (18, 17, 1, 8),
        "flammable_near_heat": (3, 2, 1, 0),
        "spill_or_obstruction": (6, 5, 1, 5),
        "packaging_damage": (5, 3, 2, 2),
    }


# ===========================================================================
# 4. run_risk_benchmark（fake llm_call）
# ===========================================================================
def _sid(img_path: str) -> str:
    return Path(img_path).stem


def _perfect_fake(calls=None, latency_s=0.25, usage=None):
    """按 gold 原样返回预测（正例给 gold 类型，阴性给空）。"""
    calls = calls if calls is not None else []

    def call(image_path, prompt):
        calls.append((image_path, prompt))
        sid = _sid(image_path)
        # 读真实 benchmark 得到 gold（避免闭包依赖 fixtures）
        doc = R.load_benchmark()
        it = next(x for x in doc["items"] if x["sample_id"] == sid)
        gt = it["gold_risk_types"]
        payload = {
            "sample_id": sid,
            "predicted_risk_types": gt,
            "auto_decision_allowed": True,
            "prediction_status": "yes" if gt else "no",
            "confidence": 0.9 if gt else 0.8,
            "evidence": "fake evidence",
        }
        return {"text": json.dumps(payload, ensure_ascii=False),
                "usage": usage if usage is not None else {"prompt_tokens": 100, "completion_tokens": 50},
                "latency_s": latency_s, "error": None}

    call.model = "fake-perfect"
    return call


def test_run_risk_benchmark_perfect_fake(bench):
    calls = []
    fake = _perfect_fake(calls=calls, latency_s=0.25)
    out = R.run_risk_benchmark(fake, None, workers=1)

    assert out["schema"] == "risk-benchmark-r887-run-v1"
    assert out["dataset"]["id"] == "risk71" and out["dataset"]["task"] == "risk"
    assert out["dataset"]["name"] == "风险判读基准 · 71张"
    assert out["model"] == "fake-perfect"
    assert out["n"] == out["n_images"] == 71
    assert out["miss_rate_conservative"] == 0.0 and out["miss_rate"] == 0.0
    assert out["auto_false_positive_samples"] == 0 and out["fp_rate"] == 0.0
    assert out["negatives_total"] == 40 and out["positives_total"] == 31
    assert out["hits_conservative"] == 31 and out["misses_conservative"] == 0
    assert out["gap_type_guard_ok"] is True and out["gap_type_auto_violations"] == []
    assert out["accuracy"]["miss_rate_conservative"] == 0.0
    assert out["accuracy"]["auto_false_positive_samples"] == 0
    assert {t: out["per_type"][t]["tp"] for t in R.SCORED4} == {
        "reagent_management": 18, "flammable_near_heat": 3,
        "spill_or_obstruction": 6, "packaging_damage": 5}

    # 延迟 / token（71 × 0.25s；71 × (100,50) token）
    assert out["latency"]["n"] == 71
    assert out["latency"]["mean_s"] == 0.25
    assert out["latency"]["total_s"] == 17.75
    assert out["latency"]["all_requests"]["n"] == 71
    assert out["tokens"]["prompt_tokens"] == 7100
    assert out["tokens"]["completion_tokens"] == 3550
    assert out["tokens"]["total_tokens"] == 10650
    assert out["tokens"]["n_with_usage"] == 71
    assert out["tokens"]["per_image_tokens"] == 150.0
    assert out["parse"]["parse_ok"] == 71 and out["parse"]["parse_rate"] == 1.0
    assert out["parse"]["failed_requests"] == 0

    # 每张调用收到绝对路径 + 默认 prompt；顺序与 benchmark 一致
    assert len(calls) == 71
    assert all(Path(p).is_absolute() and Path(p).exists() for p, _ in calls)
    assert all(pr == R.RISK_PROMPT for _, pr in calls)
    assert [_sid(p) for p, _ in calls] == [it["sample_id"] for it in bench["items"]]
    assert out["items"][0]["sample_id"] == bench["items"][0]["sample_id"]
    assert out["items"][0]["gold_risk_types"] == bench["items"][0]["gold_risk_types"]
    assert out["prompt"]["chars"] == len(R.RISK_PROMPT)
    assert out["prompt"]["sha256"] == hashlib.sha256(R.RISK_PROMPT.encode("utf-8")).hexdigest()


def test_run_risk_benchmark_miss_fp_and_gap(bench):
    pos = [it for it in bench["items"] if it["gold_status"] in ("yes", "partial")]
    neg = [it for it in bench["items"] if it["gold_status"] == "no"]
    assert len(pos) == 31 and len(neg) == 40
    p_abstain, p_gap, p_wrong = pos[0]["sample_id"], pos[1]["sample_id"], pos[2]["sample_id"]
    wrong_core = next(t for t in R.SCORED4 if t not in pos[2]["gold_risk_types"])
    n_fp1, n_fp2, n_abstain = neg[0]["sample_id"], neg[1]["sample_id"], neg[2]["sample_id"]
    overrides = {
        p_abstain: {"predicted_risk_types": [], "auto_decision_allowed": False, "prediction_status": "abstain"},
        p_gap: {"predicted_risk_types": ["food_or_drink"], "auto_decision_allowed": True, "prediction_status": "partial"},
        p_wrong: {"predicted_risk_types": [wrong_core], "auto_decision_allowed": True, "prediction_status": "partial"},
        n_fp1: {"predicted_risk_types": ["reagent_management"], "auto_decision_allowed": True, "prediction_status": "partial"},
        n_fp2: {"predicted_risk_types": ["spill_or_obstruction"], "auto_decision_allowed": True, "prediction_status": "partial"},
        n_abstain: {"predicted_risk_types": ["reagent_management"], "auto_decision_allowed": False, "prediction_status": "partial"},
    }
    gold_by_sid = {it["sample_id"]: it for it in bench["items"]}
    calls = []

    def fake(image_path, prompt):
        calls.append(image_path)
        sid = _sid(image_path)
        if sid in overrides:
            payload = dict(overrides[sid])
        else:
            gt = gold_by_sid[sid]["gold_risk_types"]
            payload = {"predicted_risk_types": gt, "auto_decision_allowed": True,
                       "prediction_status": "yes" if gt else "no"}
        return {"text": json.dumps(payload, ensure_ascii=False), "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                "latency_s": 0.5, "error": None}

    out = R.run_risk_benchmark(fake, bench["items"], workers=1)
    # p_abstain: abstain + miss；p_gap: food_or_drink 自动预测 -> miss + gap violation；p_wrong: 错类型 -> miss
    assert out["positives_total"] == 31
    assert out["hits_conservative"] == 28
    assert out["misses_conservative"] == 3
    assert out["abstain_positives"] == 1
    assert out["miss_rate_conservative"] == round(3 / 31, 4)
    # 阴性：2 个自动 FP；1 个 auto=false（即使给类型）-> abstain negative，不算 FP；其余干净
    assert out["negatives_total"] == 40
    assert out["auto_false_positive_samples"] == 2
    assert out["abstain_negatives"] == 1
    assert out["fp_rate"] == 0.05
    assert out["gap_type_guard_ok"] is False
    assert [(v["sample_id"], v["risk_type"]) for v in out["gap_type_auto_violations"]] == [(p_gap, "food_or_drink")]
    # 阴性自动 FP 的 per-type：reagent +1, spill +1（分别来自 n_fp1/n_fp2）
    assert out["per_type"]["reagent_management"]["fp"] >= 1
    assert out["per_type"]["spill_or_obstruction"]["fp"] >= 1

    rec = {r["sample_id"]: r for r in out["items"]}
    assert rec[p_abstain]["abstain"] is True and rec[p_abstain]["prediction_status"] == "abstain"
    assert rec[n_abstain]["abstain"] is True  # auto=False -> abstain
    assert rec[p_gap]["parse_ok"] is True
    assert rec[p_gap]["predicted_risk_types"] == ["food_or_drink"]


def test_run_risk_benchmark_parse_failure_and_exception(bench):
    pos = [it for it in bench["items"] if it["gold_status"] in ("yes", "partial")]
    neg = [it for it in bench["items"] if it["gold_status"] == "no"]
    p_raise, p_garbage = pos[0]["sample_id"], pos[1]["sample_id"]
    n_gap = neg[0]["sample_id"]
    gold_by_sid = {it["sample_id"]: it for it in bench["items"]}
    usage_n = 0

    def fake(image_path, prompt):
        nonlocal usage_n
        sid = _sid(image_path)
        if sid == p_raise:
            raise RuntimeError("boom")
        if sid == p_garbage:
            return {"text": "not json at all", "usage": {"prompt_tokens": 7, "completion_tokens": 3},
                    "latency_s": 0.2, "error": None}
        if sid == n_gap:
            payload = {"predicted_risk_types": ["container_bulging"], "auto_decision_allowed": True,
                       "prediction_status": "partial"}
        else:
            gt = gold_by_sid[sid]["gold_risk_types"]
            payload = {"predicted_risk_types": gt, "auto_decision_allowed": True,
                       "prediction_status": "yes" if gt else "no"}
        usage_n += 1
        return {"text": "```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```",
                "usage": {"prompt_tokens": 10, "completion_tokens": 5}, "latency_s": 0.3, "error": None}

    out = R.run_risk_benchmark(fake, bench["items"], workers=1)
    # 异常 + 非 JSON 的两个阳性 -> 都按 abstain（漏报）；其余正例命中
    assert out["hits_conservative"] == 29
    assert out["misses_conservative"] == 2
    assert out["abstain_positives"] == 2
    # 阴性 n_gap: 自动预测 container_bulging -> FP + gap 违规
    assert out["auto_false_positive_samples"] == 1 and out["negatives_total"] == 40
    assert out["gap_type_guard_ok"] is False
    assert out["gap_type_auto_violations"][0]["sample_id"] == n_gap
    # 解析统计 / 失败请求
    assert out["parse"]["parse_ok"] == 69
    assert out["parse"]["failed_requests"] == 1
    assert out["parse"]["parse_rate"] == round(69 / 71, 4)
    rec = {r["sample_id"]: r for r in out["items"]}
    assert "RuntimeError: boom" in rec[p_raise]["error"]
    assert rec[p_raise]["parse_error"] == "no_json" and rec[p_raise]["abstain"] is True
    assert rec[p_garbage]["parse_error"] == "no_json" and rec[p_garbage]["raw_text"] == "not json at all"
    assert rec[p_garbage]["abstain"] is True
    assert rec[n_gap]["parse_ok"] is True and rec[n_gap]["predicted_risk_types"] == ["container_bulging"]
    # 延迟：主统计排除抛异常的请求（70 条），all_requests 记全量（71 条）
    assert out["latency"]["n"] == 70
    assert out["latency"]["all_requests"]["n"] == 71
    assert out["tokens"]["n_with_usage"] == 70
    # 缺的这条 usage 不影响其他统计
    assert out["tokens"]["prompt_tokens"] == 7 + 69 * 10


def test_run_risk_benchmark_abstain_variants(bench):
    """status=abstain 即使带类型、auto=true 也算 abstain；gap-only auto=false 不算 gap 违规。"""
    pos = [it for it in bench["items"] if it["gold_status"] in ("yes", "partial")]
    neg = [it for it in bench["items"] if it["gold_status"] == "no"]
    p_status, p_gap_only = pos[0]["sample_id"], pos[1]["sample_id"]
    n_status, n_gap_only = neg[0]["sample_id"], neg[1]["sample_id"]
    gold_by_sid = {it["sample_id"]: it for it in bench["items"]}
    overrides = {
        p_status: {"predicted_risk_types": ["reagent_management"], "auto_decision_allowed": True,
                   "prediction_status": "abstain"},
        p_gap_only: {"predicted_risk_types": ["food_or_drink"], "auto_decision_allowed": False,
                     "prediction_status": "partial"},
        n_status: {"predicted_risk_types": ["reagent_management"], "auto_decision_allowed": True,
                   "prediction_status": "abstain"},
        n_gap_only: {"predicted_risk_types": ["container_bulging"], "auto_decision_allowed": False,
                     "prediction_status": "partial"},
    }

    def fake(image_path, prompt):
        sid = _sid(image_path)
        payload = overrides.get(sid)
        if payload is None:
            gt = gold_by_sid[sid]["gold_risk_types"]
            payload = {"predicted_risk_types": gt, "auto_decision_allowed": True,
                       "prediction_status": "yes" if gt else "no"}
        return {"text": json.dumps(payload), "usage": {}, "latency_s": 0.1, "error": None}

    out = R.run_risk_benchmark(fake, bench["items"], workers=1)
    # 两个阳性都算 abstain -> miss；其余 29 命中
    assert out["misses_conservative"] == 2 and out["abstain_positives"] == 2
    # 两个阴性都算 abstain -> 不算 FP；gap 违规 = 0（auto=false）
    assert out["auto_false_positive_samples"] == 0 and out["abstain_negatives"] == 2
    assert out["gap_type_guard_ok"] is True and out["gap_type_auto_violations"] == []
    rec = {r["sample_id"]: r for r in out["items"]}
    for sid in (p_status, p_gap_only, n_status, n_gap_only):
        assert rec[sid]["abstain"] is True, sid
    assert rec[n_gap_only]["predicted_risk_types"] == ["container_bulging"]  # 保留原始预测类型，但 abstain
    assert out["tokens"]["n_with_usage"] == 0  # usage={} 不计


def test_run_risk_benchmark_workers_progress_custom_prompt(bench):
    calls = []
    progress = []
    fake = _perfect_fake(calls=calls, latency_s=0.0)
    out = R.run_risk_benchmark(fake, bench["items"], prompt="CUSTOM PROMPT", workers=4,
                               on_progress=lambda done, total, rec: progress.append((done, total)))
    assert out["workers_used"] == 4 and out["n"] == 71
    assert out["miss_rate_conservative"] == 0.0 and out["fp_rate"] == 0.0
    assert len(calls) == 71 and all(pr == "CUSTOM PROMPT" for _, pr in calls)
    assert out["prompt"]["sha256"] == hashlib.sha256(b"CUSTOM PROMPT").hexdigest()
    assert out["prompt"]["chars"] == len("CUSTOM PROMPT")
    assert len(progress) == 71
    assert {d for d, t in progress} == set(range(1, 72)) and all(t == 71 for _, t in progress)
    # 并发下 items 仍按输入顺序
    assert [r["sample_id"] for r in out["items"]] == [it["sample_id"] for it in bench["items"]]
    for r in out["items"]:
        assert r["latency_s"] == 0.0 and r["parse_ok"] is True


def test_run_risk_benchmark_no_mutation_keep_items_false(bench):
    items = copy.deepcopy(bench["items"])
    before = copy.deepcopy(items)
    fake = _perfect_fake()
    out1 = R.run_risk_benchmark(fake, items, workers=1)
    assert items == before  # 不修改调用方入参
    assert "items" in out1 and len(out1["items"]) == 71

    # 传整个 benchmark 文档也可；keep_items=False 不返回逐图明细
    out2 = R.run_risk_benchmark(fake, bench, workers=1, keep_items=False)
    assert "items" not in out2
    assert out2["miss_rate_conservative"] == out1["miss_rate_conservative"] == 0.0
    assert out2["n"] == 71

    # 空 items 显式报错
    with pytest.raises(ValueError):
        R.run_risk_benchmark(fake, [])


def test_dataset_description_contract():
    d = R.describe_dataset()
    assert d["id"] == "risk71"
    assert d["name"] == "风险判读基准 · 71张"
    assert d["task"] == "risk"
    assert d["n"] == 71
    assert "非验收" in d["caveat"] and "非 gold" in d["caveat"]
    assert R.N_TOTAL == 71 and R.DATASET_ID == "risk71"
