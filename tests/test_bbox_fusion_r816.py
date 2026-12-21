# -*- coding: utf-8 -*-
"""Tests for the local multi-source bbox fusion runtime (r816).

Coverage:
  * WBF: weighted box merge, conf_type max/avg/mean, count_norm, per-source
    weight / iou_thr / conf_thr, source attribution;
  * union-NMS: weighted score, dedupe, per-source iou/conf/weight, max_det;
  * AP50 metric on hand-computable cases;
  * config reading / availability / user model auto-discovery (config
    user_models + configs/model_registry.json);
  * add_user_model defaults (weight .3, enabled true, tested false) and
    automatic inclusion in fuse_sources;
  * real pilot15 anchors (.7229/.7246/.7411) and the r836 config default
    (.8451, TP 63/71, 252 boxes; vlm_v3 + kimi_vlm loaded dynamically from
    configs/fusion_sources.json) reproduced through the runtime;
  * r840 user-model fixes: registry entries with ``vision`` (not just
    ``bbox``) are accepted, and disabled registry entries stay known to
    ``load_sources`` so ``fuse_sources`` skips their predictions.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import bbox_fusion as bf


ROOT = Path(__file__).resolve().parents[1]


def _box(x1, y1, x2, y2, conf, label="container"):
    return {"xyxy": [x1, y1, x2, y2], "conf": conf, "label": label}


def _write_json(path: Path, data) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _cfg(tmp_path: Path, *, sources=None, user_models=None, defaults=None) -> Path:
    data = {
        "schema_version": 1,
        "defaults": {
            "method": "wbf",
            "iou_thr": 0.55,
            "conf_thr": 0.0,
            "conf_type": "avg",
            "count_norm": True,
            "max_det": 300,
            "user_model_weight": 0.3,
            **(defaults or {}),
        },
        "sources": sources if sources is not None else [],
        "user_models": user_models if user_models is not None else [],
    }
    return _write_json(tmp_path / "fusion_sources.json", data)


# --------------------------------------------------------------------------- IoU
def test_iou_basic():
    assert bf.iou([0, 0, 10, 10], [0, 0, 10, 10]) == pytest.approx(1.0)
    assert bf.iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0
    assert bf.iou([0, 0, 10, 10], [5, 0, 15, 10]) == pytest.approx(1 / 3)
    # touching edges -> zero overlap, never negative
    assert bf.iou([0, 0, 10, 10], [10, 0, 20, 10]) == 0.0


# ------------------------------------------------------------------------- WBF
def test_wbf_merges_weighted_boxes_and_conf_types():
    a = {"s1": [_box(0, 0, 10, 10, 0.8), _box(100, 100, 110, 110, 0.6)]}
    b = {"s1": [_box(0, 0, 10, 11, 0.6), _box(200, 200, 210, 210, 0.9)]}
    sources = {"a": a, "b": b}
    weights = {"a": 1.0, "b": 0.5}

    out = bf.fuse_wbf(sources, weights=weights, iou_thr=0.5, conf_type="avg", count_norm=True, max_det=10)
    boxes = out["s1"]
    assert len(boxes) == 3

    merged = boxes[0]
    # sorted last (a .6) but merges into a .8 cluster; weighted average (w 1:0.5)
    assert merged["xyxy"][:3] == pytest.approx([0.0, 0.0, 10.0])
    assert merged["xyxy"][3] == pytest.approx((10 * 1.0 + 11 * 0.5) / 1.5)
    assert merged["conf"] == pytest.approx((0.8 * 1.0 + 0.6 * 0.5) / 1.5)
    assert merged["conf_before_count_norm"] == pytest.approx((0.8 + 0.3) / 1.5)
    assert merged["count_norm_factor"] == pytest.approx(1.0)
    assert merged["source"] == "a+b"
    assert merged["sources"] == ["a", "b"]
    assert merged["n_sources"] == 2
    assert merged["source_counts"] == {"a": 1, "b": 1}
    assert merged["raw_conf_max"] == pytest.approx(0.8)
    assert merged["raw_conf_mean"] == pytest.approx(0.7)
    by_src = {x["source"]: x for x in merged["attribution"]}
    assert by_src["a"]["count"] == 1
    assert by_src["a"]["raw_conf_max"] == pytest.approx(0.8)
    assert by_src["a"]["weight"] == pytest.approx(1.0)
    assert by_src["b"]["raw_conf_max"] == pytest.approx(0.6)
    assert by_src["b"]["weight"] == pytest.approx(0.5)

    # single-source clusters get min(n_boxes=1, K=2)/2 = 0.5
    single_b = boxes[1]
    assert single_b["source"] == "b"
    assert single_b["conf"] == pytest.approx(0.9 * 0.5)
    assert single_b["count_norm_factor"] == pytest.approx(0.5)
    single_a = boxes[2]
    assert single_a["source"] == "a"
    assert single_a["conf"] == pytest.approx(0.6 * 0.5)

    # max: cluster confidence = max raw confidence, still count-normalised
    out_max = bf.fuse_wbf(sources, weights=weights, iou_thr=0.5, conf_type="max", count_norm=True)
    assert out_max["s1"][0]["conf"] == pytest.approx(0.8)
    assert out_max["s1"][0]["conf_before_count_norm"] == pytest.approx(0.8)
    assert out_max["s1"][1]["conf"] == pytest.approx(0.45)

    # unweighted mean variant
    out_mean = bf.fuse_wbf(sources, weights=weights, iou_thr=0.5, conf_type="mean", count_norm=True)
    assert out_mean["s1"][0]["conf"] == pytest.approx((0.8 + 0.6) / 2)

    # count_norm=False: single-source high-confidence boxes outrank the merged one
    out_nocn = bf.fuse_wbf(sources, weights=weights, iou_thr=0.5, conf_type="avg", count_norm=False)
    assert [b["source"] for b in out_nocn["s1"]] == ["b", "a+b", "a"]
    assert out_nocn["s1"][0]["conf"] == pytest.approx(0.9)
    assert out_nocn["s1"][1]["conf"] == pytest.approx((0.8 + 0.3) / 1.5)
    assert out_nocn["s1"][2]["conf"] == pytest.approx(0.6)


def test_wbf_three_sources_count_norm_and_attribution():
    sources = {
        "a": {"s": [_box(0, 0, 10, 10, 0.8)]},
        "b": {"s": [_box(0, 0, 10, 10, 0.6)]},
        "c": {"s": [_box(0, 0, 10, 10, 0.4)]},
        "d": {"s": [_box(50, 50, 60, 60, 0.9)]},
    }
    out = bf.fuse_wbf(sources, iou_thr=0.5, conf_type="avg", count_norm=True)
    boxes = out["s"]
    assert len(boxes) == 2
    agree = boxes[0]
    # mean(.8,.6,.4)=.6, 3 of K=4 sources -> * 0.75
    assert agree["conf"] == pytest.approx(0.45)
    assert agree["conf_before_count_norm"] == pytest.approx(0.6)
    assert agree["count_norm_factor"] == pytest.approx(0.75)
    assert agree["source"] == "a+b+c"
    assert agree["sources"] == ["a", "b", "c"]
    assert agree["n_sources"] == 3
    assert agree["source_counts"] == {"a": 1, "b": 1, "c": 1}
    att = {x["source"]: x for x in agree["attribution"]}
    assert set(att) == {"a", "b", "c"}
    assert att["a"]["raw_conf_max"] == pytest.approx(0.8)
    assert att["c"]["raw_conf_mean"] == pytest.approx(0.4)
    lone = boxes[1]
    assert lone["source"] == "d"
    assert lone["conf"] == pytest.approx(0.9 * 0.25)
    assert [x["source"] for x in lone["attribution"]] == ["d"]


def test_wbf_per_source_conf_thr_and_iou_thr():
    # conf_thr: a's 0.2 box is dropped only for a
    sources = {
        "a": {"s": [_box(0, 0, 10, 10, 0.9), _box(50, 50, 60, 60, 0.2)]},
        "b": {"s": [_box(100, 100, 110, 110, 0.8)]},
    }
    all_out = bf.fuse_wbf(sources, iou_thr=0.5, conf_type="avg", count_norm=True)
    assert len(all_out["s"]) == 3
    cut = bf.fuse_wbf(
        sources, iou_thr=0.5, conf_type="avg", count_norm=True,
        source_params={"a": {"conf_thr": 0.5}},
    )
    assert len(cut["s"]) == 2
    assert {b["source"] for b in cut["s"]} == {"a", "b"}
    assert all(b["raw_conf_max"] >= 0.5 for b in cut["s"])

    # iou_thr: identical-ish boxes (IoU .909) merge with default .5 but not
    # when the incoming source requires .95.
    near = {
        "a": {"s": [_box(0, 0, 10, 10, 0.9)]},
        "b": {"s": [_box(0, 0, 10, 11, 0.8)]},
    }
    merged = bf.fuse_wbf(near, iou_thr=0.5, conf_type="avg", count_norm=True)
    assert len(merged["s"]) == 1
    assert merged["s"][0]["source"] == "a+b"
    assert merged["s"][0]["conf"] == pytest.approx(0.85)

    split = bf.fuse_wbf(
        near, iou_thr=0.5, conf_type="avg", count_norm=True,
        source_params={"b": {"iou_thr": 0.95}},
    )
    assert len(split["s"]) == 2
    assert {b["source"] for b in split["s"]} == {"a", "b"}
    assert [b["conf"] for b in split["s"]] == pytest.approx([0.45, 0.4])


def test_wbf_weight_affects_fused_box_and_conf():
    sources = {
        "a": {"s": [_box(0, 0, 10, 10, 0.9)]},
        "b": {"s": [_box(0, 0, 10, 20, 0.5)]},
    }
    out = bf.fuse_wbf(sources, weights={"a": 1.0, "b": 3.0}, iou_thr=0.5, conf_type="avg")
    box = out["s"][0]
    assert box["sources"] == ["a", "b"]
    # merged box is the source-weight weighted mean (w 1:3)
    assert box["xyxy"] == pytest.approx([0, 0, 10, (10 * 1 + 20 * 3) / 4])
    assert box["conf"] == pytest.approx((0.9 * 1 + 0.5 * 3) / 4)
    att = {x["source"]: x for x in box["attribution"]}
    assert att["b"]["weight"] == pytest.approx(3.0)
    assert att["b"]["count"] == 1

    # weight 0 removes the source entirely (and from count normalisation K)
    zero = bf.fuse_wbf(sources, weights={"a": 1.0, "b": 0.0}, iou_thr=0.5, conf_type="avg")
    assert len(zero["s"]) == 1
    only = zero["s"][0]
    assert only["sources"] == ["a"]
    assert only["conf"] == pytest.approx(0.9)
    assert only["count_norm_factor"] == pytest.approx(1.0)
    assert [x["source"] for x in only["attribution"]] == ["a"]


def test_wbf_label_filter_empty_and_malformed():
    sources = {
        "a": {
            "s": [
                _box(0, 0, 10, 10, 0.9),
                _box(20, 20, 30, 30, 0.99, label="heat_source"),
                {"xyxy": [0, 0, 0, 10], "conf": 0.9},  # zero area
                {"xyxy": [1, 2, 3], "conf": 0.5},  # too short
                {"xyxy": [0, 0, 10, 10], "conf": float("nan")},  # non-finite conf
            ],
            "empty": [],
        }
    }
    out = bf.fuse_wbf(sources, iou_thr=0.5, conf_type="avg", count_norm=True)
    assert out["s"] == out["s"]
    assert set(out) == {"s", "empty"}
    assert out["empty"] == []
    assert len(out["s"]) == 1
    assert out["s"][0]["source"] == "a"
    assert out["s"][0]["conf"] == pytest.approx(0.9)

    all_labels = bf.fuse_wbf(sources, iou_thr=0.5, conf_type="avg", label=None)
    assert len(all_labels["s"]) == 2
    assert {b["label"] for b in all_labels["s"]} == {"container", "heat_source"}
    assert bf.fuse_wbf({}) == {}
    assert bf.fuse_union_nms({}) == {}


def test_per_source_label_override_and_accept_any_label(tmp_path):
    """Open-vocabulary sources (yolo_world) emit native labels like 'cup'."""
    sources = {
        "v": {"s": [_box(0, 0, 10, 10, 0.8)]},
        "w": {"s": [{"xyxy": [0, 0, 10, 10], "conf": 0.9, "label": "cup"}]},
    }
    # default: label='container' filters the whole 'cup' source -> only v
    default = bf.fuse_wbf(sources, iou_thr=0.5, conf_type="avg", count_norm=True)
    assert len(default["s"]) == 1
    assert default["s"][0]["sources"] == ["v"]
    assert default["s"][0]["conf"] == pytest.approx(0.8 * 0.5)  # K=2

    # core API: per-source label=None accepts any label, output stays container
    merged = bf.fuse_wbf(
        sources, weights={"v": 1.0, "w": 1.0}, iou_thr=0.5, conf_type="avg", count_norm=True,
        source_params={"w": {"label": None}},
    )
    assert len(merged["s"]) == 1
    box = merged["s"][0]
    assert box["sources"] == ["v", "w"]
    assert box["label"] == "container"
    assert box["conf"] == pytest.approx(0.85)
    assert box["count_norm_factor"] == pytest.approx(1.0)
    att = {x["source"]: x for x in box["attribution"]}
    assert att["w"]["raw_conf_max"] == pytest.approx(0.9)

    # union-NMS: same per-source label override
    union = bf.fuse_union_nms(
        sources, weights={"v": 1.0, "w": 1.0}, iou_thr=0.5,
        source_params={"w": {"label": None}},
    )
    assert len(union["s"]) == 1
    assert union["s"][0]["sources"] == ["w"]
    assert union["s"][0]["conf"] == pytest.approx(0.9)
    assert union["s"][0]["label"] == "container"

    # fuse_sources: a spec with accept_any_label=True handles raw labels
    cfg = _cfg(tmp_path, defaults={"iou_thr": 0.5, "conf_type": "avg", "count_norm": True})
    specs = [
        {"name": "v", "kind": "api", "weight": 1.0, "enabled": True, "weights_paths": []},
        {"name": "w", "kind": "local_weights", "weight": 0.5, "enabled": True,
         "accept_any_label": True, "weights_paths": []},
    ]
    out = bf.fuse_sources(
        sources, specs=specs, config_path=cfg, registry_path=tmp_path / "none.json",
        sample_order=["s"],
    )
    assert len(out["s"]) == 1
    box2 = out["s"][0]
    assert box2["sources"] == ["v", "w"]
    assert box2["label"] == "container"
    assert box2["conf"] == pytest.approx((0.9 * 0.5 + 0.8 * 1.0) / 1.5)
    att2 = {x["source"]: x for x in box2["attribution"]}
    assert att2["w"]["weight"] == pytest.approx(0.5)
    assert att2["w"]["count"] == 1
    # without accept_any_label the same 'cup' source is filtered out
    specs_no = [dict(specs[0]), dict(specs[1], accept_any_label=False)]
    out_no = bf.fuse_sources(
        sources, specs=specs_no, config_path=cfg, registry_path=tmp_path / "none.json",
        sample_order=["s"],
    )
    assert out_no["s"][0]["sources"] == ["v"]


# ------------------------------------------------------------------- union-NMS
def test_union_nms_scores_dedupe_and_weights():
    sources = {
        "a": {"s": [_box(0, 0, 10, 10, 0.9)]},
        "b": {"s": [_box(0, 0, 10, 11, 0.5)]},
        "c": {"s": [_box(50, 50, 60, 60, 0.4)]},
    }
    # weights make b score 1.0 > a 0.9: b wins the duplicate, a is suppressed
    out = bf.fuse_union_nms(sources, weights={"a": 1.0, "b": 2.0, "c": 1.0}, iou_thr=0.5)
    boxes = out["s"]
    assert len(boxes) == 2
    assert boxes[0]["source"] == "b"
    assert boxes[0]["conf"] == pytest.approx(0.5 * 2.0)
    assert boxes[0]["raw_conf_max"] == pytest.approx(0.5)
    assert boxes[0]["sources"] == ["b"]
    assert boxes[0]["attribution"][0]["weight"] == pytest.approx(2.0)
    assert boxes[1]["source"] == "c"
    assert boxes[1]["conf"] == pytest.approx(0.4)

    # equal weights -> a's higher raw confidence survives, b is suppressed
    out2 = bf.fuse_union_nms(sources, iou_thr=0.5)
    assert [b["source"] for b in out2["s"]] == ["a", "c"]
    assert out2["s"][0]["conf"] == pytest.approx(0.9)
    assert out2["s"][0]["raw_conf_max"] == pytest.approx(0.9)

    # max_det keeps only the top-scored boxes
    out3 = bf.fuse_union_nms(sources, weights={"a": 1.0, "b": 2.0, "c": 1.0}, iou_thr=0.5, max_det=1)
    assert len(out3["s"]) == 1
    assert out3["s"][0]["source"] == "b"


def test_union_nms_per_source_iou_and_conf_thr():
    sources = {
        "a": {"s": [_box(0, 0, 10, 10, 0.9), _box(100, 100, 110, 110, 0.2)]},
        "b": {"s": [_box(0, 0, 10, 11, 0.8), _box(200, 200, 210, 210, 0.6)]},
    }
    # b's IoU .909 vs a: at threshold .95 b is NOT suppressed -> all four kept
    out = bf.fuse_union_nms(
        sources, iou_thr=0.5,
        source_params={"b": {"iou_thr": 0.95}},
    )
    assert len(out["s"]) == 4
    # default threshold .5 suppresses b's duplicate
    out2 = bf.fuse_union_nms(sources, iou_thr=0.5)
    assert len(out2["s"]) == 3
    assert out2["s"][0]["source"] == "a"
    # per-source conf_thr drops a's 0.2 box but keeps b's 0.6 box
    out3 = bf.fuse_union_nms(
        sources, iou_thr=0.5,
        source_params={"a": {"conf_thr": 0.5}},
    )
    assert {b["source"] for b in out3["s"]} == {"a", "b"}
    assert len(out3["s"]) == 2
    assert all(b["raw_conf_max"] >= 0.5 for b in out3["s"])

    # label filter + malformed boxes
    mixed = {"a": {"s": [_box(0, 0, 10, 10, 0.9, label="heat_source"), {"xyxy": [1, 2, 3], "conf": 1}]}}
    assert bf.fuse_union_nms(mixed)["s"] == []
    assert len(bf.fuse_union_nms(mixed, label=None)["s"]) == 1


# ----------------------------------------------------------------------- metric
def test_compute_ap50_known_values():
    gt = {"s": [[0, 0, 10, 10]]}
    perfect = {"s": [_box(0, 0, 10, 10, 0.9)]}
    m = bf.compute_ap50(perfect, gt, sample_order=["s"])
    assert m["ap50"] == pytest.approx(1.0)
    assert m["tp"] == 1 and m["fp"] == 0

    # TP then FP -> precision stays 1 -> AP 1.0
    tp_then_fp = {"s": [_box(0, 0, 10, 10, 0.9), _box(50, 50, 60, 60, 0.8)]}
    assert bf.compute_ap50(tp_then_fp, gt, ["s"])["ap50"] == pytest.approx(1.0)
    # FP then TP -> precision .5 at recall 1 -> AP .5
    fp_then_tp = {"s": [_box(50, 50, 60, 60, 0.9), _box(0, 0, 10, 10, 0.8)]}
    m2 = bf.compute_ap50(fp_then_tp, gt, ["s"])
    assert m2["ap50"] == pytest.approx(0.5)
    assert m2["tp"] == 1 and m2["fp"] == 1 and m2["preds"] == 2
    # miss -> AP 0
    miss = {"s": [_box(50, 50, 60, 60, 0.9)]}
    assert bf.compute_ap50(miss, gt, ["s"])["ap50"] == pytest.approx(0.0)
    # IoU exactly .5 counts as a match (>= match_iou); IoU .49 does not
    half = {"s": [_box(0, 0, 10, 5, 0.9)]}
    assert bf.compute_ap50(half, gt, ["s"])["tp"] == 1
    less = {"s": [_box(0, 0, 10, 4.9, 0.9)]}
    assert bf.compute_ap50(less, gt, ["s"])["tp"] == 0


# --------------------------------------------------------------- source registry
def test_load_config_sources_available_and_user_models(tmp_path):
    w = tmp_path / "my.pt"
    w.write_bytes(b"fake-weights")
    cfg = _cfg(
        tmp_path,
        sources=[
            {"name": "api_src", "family": "vlm", "kind": "api", "weight": 1.0, "weights_paths": []},
            {"name": "local_ok", "family": "yolo", "kind": "local_weights", "weight": 0.4, "weights_paths": [str(w)]},
            {"name": "local_missing", "family": "yolo", "kind": "local_weights", "weight": 0.4, "weights_paths": ["does/not/exist.pt"]},
            {"name": "off", "family": "yolo", "kind": "local_weights", "weight": 0.4, "enabled": False, "weights_paths": [str(w)]},
            {"name": "old_self", "family": "yolo", "kind": "local_weights", "weight": 0.3, "enabled": False, "excluded": True, "weights_paths": [str(w)]},
        ],
        user_models=[
            {"name": "user_cfg", "weights_paths": [str(w)], "notes": "auto join"},
            {"name": "user_missing", "weights_paths": ["nope.pt"], "enabled": False},
        ],
    )
    loaded = bf.load_config(cfg)
    assert loaded["defaults"]["user_model_weight"] == 0.3
    assert loaded["defaults"]["method"] == "wbf"

    sources = bf.load_sources(cfg, registry_path=tmp_path / "no_registry.json")
    names = [s["name"] for s in sources]
    assert names == ["api_src", "local_ok", "local_missing", "off", "old_self", "user_cfg", "user_missing"]
    by = {s["name"]: s for s in sources}
    # user_models default weight .3, enabled true, tested false
    assert by["user_cfg"]["weight"] == pytest.approx(0.3)
    assert by["user_cfg"]["enabled"] is True
    assert by["user_cfg"]["tested"] is False
    assert by["user_cfg"]["user_added"] is True
    assert by["user_cfg"]["origin"] == "config_user_models"
    assert by["api_src"]["user_added"] is False

    av = bf.available_sources(cfg, registry_path=tmp_path / "no_registry.json")
    assert av == {
        "api_src": True,
        "local_ok": True,
        "local_missing": False,
        "off": True,
        "old_self": True,
        "user_cfg": True,
        "user_missing": False,
    }

    active = [s["name"] for s in bf.active_sources(cfg, registry_path=tmp_path / "no_registry.json")]
    assert active == ["api_src", "local_ok", "local_missing", "user_cfg"]
    active_avail = [
        s["name"]
        for s in bf.active_sources(cfg, registry_path=tmp_path / "no_registry.json", require_available=True)
    ]
    assert active_avail == ["api_src", "local_ok", "user_cfg"]

    user = bf.user_added_sources(cfg, registry_path=tmp_path / "no_registry.json")
    assert [s["name"] for s in user] == ["user_cfg", "user_missing"]


def test_api_source_env_availability(tmp_path, monkeypatch):
    cfg = _cfg(
        tmp_path,
        sources=[{"name": "keyed_api", "kind": "api", "api_key_env": "BBOX_FUSION_TEST_KEY", "weights_paths": []}],
    )
    monkeypatch.delenv("BBOX_FUSION_TEST_KEY", raising=False)
    assert bf.available_sources(cfg, registry_path=tmp_path / "none.json")["keyed_api"] is False
    monkeypatch.setenv("BBOX_FUSION_TEST_KEY", "x")
    assert bf.available_sources(cfg, registry_path=tmp_path / "none.json")["keyed_api"] is True


def test_registry_auto_discovers_user_bbox_models(tmp_path):
    w = tmp_path / "user_reg.pt"
    w.write_bytes(b"weights")
    cfg = _cfg(
        tmp_path,
        sources=[
            {"name": "builtin_a", "family": "vlm", "kind": "api", "weight": 1.0, "weights_paths": []},
        ],
    )
    registry = _write_json(
        tmp_path / "model_registry.json",
        {
            "schema_version": 1,
            "models": [
                # built-in registry copy must NOT override the config weight (1.0), not user-added
                {
                    "id": "builtin_a", "display_name": "Builtin A", "kind": "api",
                    "capabilities": ["vision", "bbox"], "enabled": True, "fusion_source": True,
                    "weight_for_fusion": 9.9, "source": "builtin", "user_added": False,
                },
                # qualifies: enabled + fusion_source + bbox capability -> auto joins
                {
                    "id": "user_reg", "display_name": "User Reg Model", "family": "user",
                    "kind": "local_weights", "capabilities": ["vision", "bbox"], "enabled": True,
                    "fusion_source": True, "weight_for_fusion": 0.3, "weights_paths": [str(w)],
                    "source": "user", "user_added": True,
                },
                # missing bbox capability
                {"id": "vision_only", "kind": "local_weights", "capabilities": ["vision"], "enabled": True,
                 "fusion_source": True, "weight_for_fusion": 0.3, "weights_paths": [str(w)]},
                # fusion_source false
                {"id": "not_for_fusion", "kind": "local_weights", "capabilities": ["bbox"], "enabled": True,
                 "fusion_source": False, "weight_for_fusion": 0.3, "weights_paths": [str(w)]},
                # disabled
                {"id": "disabled_bbox", "kind": "local_weights", "capabilities": ["bbox"], "enabled": False,
                 "fusion_source": True, "weight_for_fusion": 0.3, "weights_paths": [str(w)]},
            ],
        },
    )
    reg = str(registry)
    sources = bf.load_sources(cfg, registry_path=reg)
    names = [s["name"] for s in sources]
    # r840: vision-only entries are accepted (G1); disabled registry entries
    # stay in load_sources so fuse_sources can see enabled=false (G2).
    assert names == ["builtin_a", "user_reg", "vision_only", "disabled_bbox"]
    by = {s["name"]: s for s in sources}
    assert by["builtin_a"]["weight"] == pytest.approx(1.0)  # config wins over registry
    assert by["builtin_a"]["user_added"] is False
    assert by["user_reg"]["weight"] == pytest.approx(0.3)
    assert by["user_reg"]["enabled"] is True
    assert by["user_reg"]["tested"] is False
    assert by["user_reg"]["user_added"] is True
    assert by["user_reg"]["origin"] == "registry"
    assert by["vision_only"]["enabled"] is True
    assert by["vision_only"]["weight"] == pytest.approx(0.3)
    assert by["disabled_bbox"]["enabled"] is False

    user = bf.user_added_sources(cfg, registry_path=reg)
    assert [s["name"] for s in user] == ["user_reg", "vision_only", "disabled_bbox"]
    assert bf.available_sources(cfg, registry_path=reg)["user_reg"] is True
    # active_sources still drops disabled_bbox; vision_only is an active source.
    assert [s["name"] for s in bf.active_sources(cfg, registry_path=reg)] == [
        "builtin_a", "user_reg", "vision_only",
    ]

    # auto-join: predictions for registry-discovered user model are fused without
    # touching the config; plus a completely unregistered key joins at weight .3.
    preds = {
        "builtin_a": {"s": [_box(0, 0, 10, 10, 0.9)]},
        "user_reg": {"s": [_box(0, 0, 10, 10, 0.7)]},
        "mystery_new_model": {"s": [_box(0, 0, 10, 10, 0.5)]},
    }
    out = bf.fuse_sources(
        preds, config_path=cfg, registry_path=reg, sample_order=["s"],
        method="wbf", iou_thr=0.5, conf_type="avg", count_norm=True,
    )
    assert len(out["s"]) == 1
    box = out["s"][0]
    # K=3 (builtin + user_reg + mystery), all agree -> count_norm factor 1
    assert box["sources"] == ["builtin_a", "mystery_new_model", "user_reg"]
    assert box["conf"] == pytest.approx((0.9 * 1.0 + 0.7 * 0.3 + 0.5 * 0.3) / 1.6)
    att = {x["source"]: x for x in box["attribution"]}
    assert att["user_reg"]["weight"] == pytest.approx(0.3)
    assert att["mystery_new_model"]["weight"] == pytest.approx(0.3)
    assert att["builtin_a"]["weight"] == pytest.approx(1.0)
    assert box["count_norm_factor"] == pytest.approx(1.0)

    # G1 (r840): a vision-only registry model really joins WBF.
    # G2 (r840): a disabled registry model is skipped even though its
    # prediction key is present (it is no longer an "unknown" source).
    preds2 = {
        "builtin_a": {"s": [_box(0, 0, 10, 10, 0.9)]},
        "vision_only": {"s": [_box(0, 0, 10, 10, 0.6)]},
        "disabled_bbox": {"s": [_box(0, 0, 10, 10, 0.8)]},
    }
    out2 = bf.fuse_sources(
        preds2, config_path=cfg, registry_path=reg, sample_order=["s"],
        method="wbf", iou_thr=0.5, conf_type="avg", count_norm=True,
    )
    assert len(out2["s"]) == 1
    box2 = out2["s"][0]
    assert box2["sources"] == ["builtin_a", "vision_only"]
    assert box2["conf"] == pytest.approx((0.9 * 1.0 + 0.6 * 0.3) / 1.3)


def test_registry_dict_and_list_shapes(tmp_path):
    w = tmp_path / "m.pt"
    w.write_bytes(b"w")
    cfg = _cfg(tmp_path)
    entry = {
        "id": "u1", "kind": "local_weights", "capabilities": ["bbox"], "enabled": True,
        "fusion_source": True, "weight_for_fusion": 0.3, "weights_paths": [str(w)], "user_added": True,
    }
    # plain list
    reg_list = _write_json(tmp_path / "reg_list.json", [entry])
    assert [s["name"] for s in bf.load_sources(cfg, registry_path=reg_list)] == ["u1"]
    # dict keyed by id
    reg_map = _write_json(tmp_path / "reg_map.json", {"u1": {k: v for k, v in entry.items() if k != "id"}})
    assert [s["name"] for s in bf.load_sources(cfg, registry_path=reg_map)] == ["u1"]
    # broken registry is ignored (config still works)
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert bf.load_sources(cfg, registry_path=broken) == []


# ------------------------------------------------------------- add_user_model
def test_add_user_model_defaults_writes_and_auto_joins(tmp_path):
    w = tmp_path / "new_model.pt"
    w.write_bytes(b"weights")
    cfg = _cfg(
        tmp_path,
        sources=[{"name": "builtin_a", "family": "vlm", "kind": "api", "weight": 1.0, "weights_paths": []}],
    )
    entry = bf.add_user_model(
        "my_new_visual",
        [str(w)],
        config_path=cfg,
        notes="user added via GUI",
    )
    assert entry["name"] == "my_new_visual"
    assert entry["weight"] == pytest.approx(0.3)
    assert entry["enabled"] is True
    assert entry["tested"] is False
    assert entry["tested_on_pilot15_ap50"] is None
    assert entry["excluded"] is False
    assert entry["user_added"] is True
    assert entry["weights_paths"] == [str(w)]
    assert entry["label"] == "my_new_visual"

    raw = json.loads(cfg.read_text(encoding="utf-8"))
    assert [s["name"] for s in raw["sources"]] == ["builtin_a"]  # builtin untouched
    assert len(raw["user_models"]) == 1
    assert raw["user_models"][0]["name"] == "my_new_visual"
    assert raw["updated_at"]

    sources = bf.load_sources(cfg, registry_path=tmp_path / "no_registry.json")
    assert [s["name"] for s in sources] == ["builtin_a", "my_new_visual"]
    mine = [s for s in sources if s["name"] == "my_new_visual"][0]
    assert mine["weight"] == pytest.approx(0.3)
    assert mine["enabled"] is True
    assert mine["tested"] is False
    assert bf.available_sources(cfg, registry_path=tmp_path / "none.json")["my_new_visual"] is True
    assert [s["name"] for s in bf.user_added_sources(cfg, registry_path=tmp_path / "none.json")] == ["my_new_visual"]
    assert [s["name"] for s in bf.active_sources(cfg, registry_path=tmp_path / "none.json")] == [
        "builtin_a", "my_new_visual",
    ]

    # once added, fuse_sources includes the user model automatically
    preds = {
        "builtin_a": {"s": [_box(0, 0, 10, 10, 0.9)]},
        "my_new_visual": {"s": [_box(0, 0, 10, 10, 0.5)]},
    }
    fused = bf.fuse_sources(preds, config_path=cfg, registry_path=tmp_path / "none.json", sample_order=["s"])
    assert len(fused["s"]) == 1
    box = fused["s"][0]
    assert box["sources"] == ["builtin_a", "my_new_visual"]
    assert box["conf"] == pytest.approx((0.9 * 1.0 + 0.5 * 0.3) / 1.3)

    # update in place (no duplicate), preserve created_at, apply new weight
    first_created = raw["user_models"][0]["created_at"]
    w2 = tmp_path / "new_model_v2.pt"
    w2.write_bytes(b"weights2")
    updated = bf.add_user_model("my_new_visual", str(w2), weight=0.5, config_path=cfg, tested=True)
    raw2 = json.loads(cfg.read_text(encoding="utf-8"))
    assert len(raw2["user_models"]) == 1
    assert updated["weight"] == pytest.approx(0.5)
    assert updated["tested"] is True
    assert updated["weights_paths"] == [str(w2)]
    assert raw2["user_models"][0]["created_at"] == first_created

    # a built-in name cannot be shadowed by a user model
    with pytest.raises(ValueError):
        bf.add_user_model("builtin_a", str(w), config_path=cfg)
    assert len(json.loads(cfg.read_text(encoding="utf-8"))["user_models"]) == 1

    # empty name is rejected
    with pytest.raises(ValueError):
        bf.add_user_model("  ", str(w), config_path=cfg)


def test_add_user_model_missing_weights_stays_unavailable(tmp_path):
    cfg = _cfg(tmp_path)
    entry = bf.add_user_model("no_weights_yet", config_path=cfg)
    assert entry["weight"] == pytest.approx(0.3)
    assert entry["weights_paths"] == []
    assert bf.available_sources(cfg, registry_path=tmp_path / "none.json")["no_weights_yet"] is False
    # it is still registered and enabled: predictions would join at weight .3
    sources = bf.load_sources(cfg, registry_path=tmp_path / "none.json")
    assert sources[0]["name"] == "no_weights_yet"
    assert sources[0]["enabled"] is True


def test_fuse_sources_respects_disabled_excluded_and_overrides(tmp_path):
    cfg = _cfg(
        tmp_path,
        sources=[
            {"name": "base", "kind": "api", "weight": 1.0, "weights_paths": []},
            {"name": "aux", "kind": "local_weights", "weight": 0.5, "conf_thr": 0.4, "weights_paths": []},
            {"name": "off", "kind": "local_weights", "weight": 0.9, "enabled": False, "weights_paths": []},
            {"name": "bad_self", "kind": "local_weights", "weight": 0.3, "enabled": False, "excluded": True, "weights_paths": []},
        ],
    )
    preds = {
        "base": {"s": [_box(0, 0, 10, 10, 0.9)]},
        "aux": {"s": [_box(0, 0, 10, 10, 0.8), _box(0, 0, 10, 10, 0.2)]},
        "off": {"s": [_box(0, 0, 10, 10, 0.7)]},
        "bad_self": {"s": [_box(0, 0, 10, 10, 0.6)]},
    }
    out = bf.fuse_sources(preds, config_path=cfg, registry_path=tmp_path / "none.json", sample_order=["s"])
    box = out["s"][0]
    assert box["sources"] == ["aux", "base"]  # off + bad_self skipped
    # aux conf_thr .4 drops its 0.2 box; base 0.9*1.0, aux 0.8*0.5
    assert box["conf"] == pytest.approx((0.9 * 1.0 + 0.8 * 0.5) / 1.5)
    att = {x["source"]: x for x in box["attribution"]}
    assert att["aux"]["count"] == 1
    assert att["base"]["weight"] == pytest.approx(1.0)

    # explicit weights override config; explicit conf_thr overrides per-source
    out2 = bf.fuse_sources(
        preds, config_path=cfg, registry_path=tmp_path / "none.json", sample_order=["s"],
        weights={"base": 1.0, "aux": 1.0}, conf_thr=0.0,
    )
    att2 = {x["source"]: x for x in out2["s"][0]["attribution"]}
    assert att2["aux"]["count"] == 2
    assert att2["aux"]["weight"] == pytest.approx(1.0)


# ------------------------------------------------------------- real pilot15 data
def test_real_config_weights_and_availability():
    cfg = bf.load_config()
    sources = {s["name"]: s for s in bf.load_sources()}
    for name in (
        "deepseek_vlm", "coco_yolo_ens", "grounding_dino", "owlv2", "yolo_world",
        "ctg2_yolo11s", "vlm_v3", "kimi_vlm",
    ):
        assert name in sources
    # r836 config: deepseek_vlm 1.5 + owlv2 1.0 + vlm_v3 0.6 + kimi_vlm 1.0
    assert sources["deepseek_vlm"]["weight"] == pytest.approx(1.5)
    assert sources["owlv2"]["weight"] == pytest.approx(1.0)
    assert sources["vlm_v3"]["weight"] == pytest.approx(0.6)
    assert sources["kimi_vlm"]["weight"] == pytest.approx(1.0)
    assert sources["coco_yolo_ens"]["weight"] == pytest.approx(0.4)
    assert sources["grounding_dino"]["weight"] == pytest.approx(0.5)
    assert sources["yolo_world"]["weight"] == pytest.approx(0.15)
    assert sources["coco_yolo_ens"]["tested_on_pilot15_ap50"] == pytest.approx(0.5665)
    assert sources["grounding_dino"]["tested_on_pilot15_ap50"] == pytest.approx(0.5334)
    assert sources["owlv2"]["tested_on_pilot15_ap50"] == pytest.approx(0.4761)
    assert sources["yolo_world"]["tested_on_pilot15_ap50"] == pytest.approx(0.534)
    assert sources["ctg2_yolo11s"]["tested_on_pilot15_ap50"] == pytest.approx(0.1531)
    assert sources["vlm_v3"]["tested_on_pilot15_ap50"] == pytest.approx(0.648)
    assert sources["kimi_vlm"]["tested_on_pilot15_ap50"] == pytest.approx(0.6497)

    # r836 default: the four-source Kimi recipe is enabled; the old r816
    # exploration sources (YOLO ensemble, GDINO, YOLO-World) are disabled;
    # the self-trained model is recorded but excluded.
    assert sources["ctg2_yolo11s"]["enabled"] is False
    assert sources["ctg2_yolo11s"]["excluded"] is True
    assert sources["yolo_world"]["enabled"] is False
    assert sources["coco_yolo_ens"]["enabled"] is False
    assert sources["grounding_dino"]["enabled"] is False
    assert sources["deepseek_vlm"]["enabled"] is True
    assert sources["owlv2"]["enabled"] is True
    assert sources["vlm_v3"]["enabled"] is True
    assert sources["kimi_vlm"]["enabled"] is True
    # raw yolo_world predictions use COCO class names -> runtime must accept them
    assert sources["yolo_world"]["accept_any_label"] is True
    active = [s["name"] for s in bf.active_sources()]
    assert active == ["deepseek_vlm", "owlv2", "vlm_v3", "kimi_vlm"]
    for name in ("coco_yolo_ens", "grounding_dino", "ctg2_yolo11s", "yolo_world"):
        assert name not in active

    avail = bf.available_sources()
    for name in (
        "deepseek_vlm", "coco_yolo_ens", "grounding_dino", "owlv2", "yolo_world",
        "ctg2_yolo11s", "vlm_v3", "kimi_vlm",
    ):
        assert avail[name] is True, name

    # config default recipe (self-consistent with exploratory_pilot15 block)
    d = cfg["defaults"]
    assert d["method"] == "wbf"
    assert d["conf_type"] == "max"
    assert d["count_norm"] is True
    assert d["iou_thr"] == pytest.approx(0.46)
    exp = cfg["exploratory_pilot15"]
    assert exp["config_default_ap50"] == pytest.approx(0.8451)
    assert exp["search_best_ap50"] == pytest.approx(0.8451)
    assert exp["config_default"]["tp"] == 63
    assert exp["config_default"]["preds"] == 252
    assert exp["config_default"]["gt"] == 71


def test_runtime_reproduces_r813_anchors_and_config_default():
    import fusion_eval_r816 as ev

    gt, order = ev.load_gt()
    preds = ev.load_predictions()
    assert len(order) == 15
    assert sum(len(v) for v in gt.values()) == 71
    # r840: load_predictions is driven by the enabled sources in the live
    # config, so the r836 sources vlm_v3 + kimi_vlm are present.
    assert {"vlm_v3", "kimi_vlm"} <= set(preds)
    assert sum(len(v) for v in preds["vlm_v3"].values()) == 69
    assert sum(len(v) for v in preds["kimi_vlm"].values()) == 164

    # WBF avg / count_norm / iou .55 -> r813 .7411
    wbf_row = ev.eval_recipe(
        preds, gt, order,
        {"names": [ev.V, ev.Y], "weights": {ev.V: 1.0, ev.Y: 0.5}, "method": "wbf",
         "iou_thr": 0.55, "conf_type": "avg", "count_norm": True},
        stage="test",
    )
    assert wbf_row["ap50"] == pytest.approx(0.7411, abs=1e-4)
    assert wbf_row["tp"] == 61 and wbf_row["preds"] == 980

    # union-NMS VLM 1.0 + YOLO 0.3 iou .50 -> r813 .7229
    union_row = ev.eval_recipe(
        preds, gt, order,
        {"names": [ev.V, ev.Y], "weights": {ev.V: 1.0, ev.Y: 0.3}, "method": "union_nms", "iou_thr": 0.5},
        stage="test",
    )
    assert union_row["ap50"] == pytest.approx(0.7229, abs=1e-4)
    assert union_row["tp"] == 61 and union_row["preds"] == 942

    # the r836 config default (enabled sources only) via fuse_sources -> .8451
    cfg = bf.load_config()
    fused = bf.fuse_sources(preds, config_path=bf.DEFAULT_CONFIG_PATH, sample_order=order)
    metrics = bf.compute_ap50(fused, gt, order)
    exp = cfg["exploratory_pilot15"]["config_default_ap50"]
    assert metrics["ap50"] == pytest.approx(exp, abs=1e-4)
    assert metrics["ap50"] == pytest.approx(0.8451, abs=1e-4)
    assert metrics["tp"] == 63
    assert metrics["preds"] == 252
    # the disabled / excluded legacy sources never contributed; only the four
    # enabled r836 sources appear in any attribution.
    enabled_names = {"deepseek_vlm", "owlv2", "vlm_v3", "kimi_vlm"}
    for boxes in fused.values():
        for b in boxes:
            assert set(b["sources"]) <= enabled_names
            assert "coco_yolo_ens" not in b["sources"]
            assert "grounding_dino" not in b["sources"]
            assert "ctg2_yolo11s" not in b["sources"]
            assert "yolo_world" not in b["sources"]

    # the r836 search-best recipe (same 4 sources) from the config's
    # exploratory block -> .8451, TP 63, 252 boxes.
    best = cfg["exploratory_pilot15"]["search_best_recipe"]
    best_row = ev.eval_recipe(
        preds, gt, order,
        {
            "names": best["sources"], "weights": best["weights"], "conf_thrs": best["conf_thrs"],
            "method": best["method"], "iou_thr": best["iou_thr"],
            "conf_type": best["conf_type"], "count_norm": best["count_norm"],
        },
        stage="test",
    )
    assert best_row["ap50"] == pytest.approx(0.8451, abs=1e-4)
    assert best_row["tp"] == 63 and best_row["preds"] == 252
    assert set(best["sources"]) == enabled_names
    assert [str(n) for n in best["sources"]] == ["deepseek_vlm", "owlv2", "vlm_v3", "kimi_vlm"]

    # Regression guard for the yolo_world raw-label trap: the cached world_l
    # predictions use cup/bottle/bowl/... labels.  With yolo_world enabled and
    # accept_any_label=true they must NOT be dropped wholesale by fuse_sources.
    import fusion_eval_r816 as ev

    world_json = json.loads(Path(ev.SOURCE_FILES[ev.W]["path"]).read_text(encoding="utf-8-sig"))
    raw_world = {}
    for it in world_json["items"]:
        raw_world[str(it["sample_id"])] = [
            {"xyxy": [float(v) for v in b[:4]], "conf": float(b[4]), "label": str(b[5])}
            for b in it["boxes"]
        ]
    assert any(
        b["label"] != "container" for bs in raw_world.values() for b in bs
    ), "fixture should contain raw non-container labels"
    specs_on = [dict(s) for s in bf.load_sources()]
    for s in specs_on:
        if s["name"] == "yolo_world":
            s["enabled"] = True
    out_world = bf.fuse_sources(
        {"yolo_world": raw_world}, specs=specs_on, sample_order=order,
        config_path=bf.DEFAULT_CONFIG_PATH,
    )
    n_world = sum(len(v) for v in out_world.values())
    # 30 boxes at the config's conf_thr=.4 (all would be 0 without the label fix)
    assert n_world > 20, "raw yolo_world boxes should survive when enabled"
    assert all(b["label"] == "container" for bs in out_world.values() for b in bs)
    assert all("yolo_world" in b["sources"] for bs in out_world.values() for b in bs)
    # default config has yolo_world disabled -> nothing from it is fused
    assert bf.fuse_sources({"yolo_world": raw_world}, sample_order=order) == {}
