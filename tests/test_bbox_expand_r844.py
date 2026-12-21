# -*- coding: utf-8 -*-
"""Tests for the optional r844 bbox post-expansion (``expand_px``).

r844 finding: per-side expansion is NOT consistently beneficial across
protocols, so it is opt-in only.  These tests pin down:

  * ``expand_boxes`` grows every side by ``expand_px`` and clips to the image
    boundary when image sizes are given; inputs are not mutated; metadata and
    sample order are preserved;
  * zero / omitted ``expand_px`` is a true no-op for fusion output;
  * ``fuse_wbf`` / ``fuse_union_nms`` / ``fuse`` accept ``expand_px`` +
    ``image_sizes`` as optional keyword arguments;
  * ``fuse_sources`` resolves ``expand_px`` from config
    ``defaults.post_expand_px`` (default 0), and an explicit argument overrides
    the config value;
  * the checked-in config leaves the knob at 0 (existing default behaviour
    unchanged).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import bbox_fusion as bf


ROOT = Path(__file__).resolve().parents[1]


def _box(x1, y1, x2, y2, conf=0.9, label="container", **extra):
    d = {"xyxy": [x1, y1, x2, y2], "conf": conf, "label": label}
    d.update(extra)
    return d


def _cfg(tmp_path: Path, *, defaults=None, sources=None) -> Path:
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
        "user_models": [],
    }
    p = tmp_path / "fusion_sources.json"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


# --------------------------------------------------------------- expand_boxes
def test_expand_boxes_grows_every_side_and_clips_to_image():
    preds = {"a": [_box(10, 20, 30, 40, sources=["x"], n_sources=1)]}
    out = bf.expand_boxes(preds, 3, {"a": (100, 80)})
    assert out["a"][0]["xyxy"] == pytest.approx([7, 17, 33, 43])
    # metadata survives
    assert out["a"][0]["conf"] == pytest.approx(0.9)
    assert out["a"][0]["label"] == "container"
    assert out["a"][0]["sources"] == ["x"]
    assert out["a"][0]["n_sources"] == 1

    # touching every border -> clipped to [0, W] x [0, H]
    near = {"b": [_box(1, 2, 99, 78)]}
    clipped = bf.expand_boxes(near, 5, {"b": (100, 80)})
    assert clipped["b"][0]["xyxy"] == pytest.approx([0, 0, 100, 80])

    # mapping-style sizes work too
    clipped2 = bf.expand_boxes(near, 5, {"b": {"width": 100, "height": 80}})
    assert clipped2["b"][0]["xyxy"] == pytest.approx([0, 0, 100, 80])


def test_expand_boxes_without_size_is_unclipped():
    out = bf.expand_boxes({"a": [_box(1, 2, 10, 12)]}, 4)
    assert out["a"][0]["xyxy"] == pytest.approx([-3, -2, 14, 16])
    out2 = bf.expand_boxes({"a": [_box(1, 2, 10, 12)]}, 4, {})
    assert out2["a"][0]["xyxy"] == pytest.approx([-3, -2, 14, 16])


def test_expand_boxes_zero_is_copy_and_does_not_mutate_inputs():
    src = {"a": [_box(10, 20, 30, 40)]}
    out = bf.expand_boxes(src, 0)
    assert out["a"][0]["xyxy"] == pytest.approx([10, 20, 30, 40])
    out["a"][0]["xyxy"][0] = -999
    assert src["a"][0]["xyxy"] == [10, 20, 30, 40]

    out3 = bf.expand_boxes(src, 3)
    assert out3["a"][0]["xyxy"] == pytest.approx([7, 17, 33, 43])
    assert src["a"][0]["xyxy"] == [10, 20, 30, 40]  # untouched


def test_expand_boxes_validates_expand_px():
    for bad in (-0.1, -3, float("nan"), float("inf"), "abc", None):
        with pytest.raises(ValueError):
            bf.expand_boxes({"a": [_box(1, 1, 2, 2)]}, bad)


def test_expand_boxes_preserves_order_and_skips_malformed():
    preds = {
        "a": [_box(0, 0, 10, 10, 0.9), {"xyxy": [1, 1]}, _box(2, 2, 12, 12, 0.5)],
        "b": [],
    }
    out = bf.expand_boxes(preds, 2)
    assert list(out) == ["a", "b"]
    assert len(out["a"]) == 2
    assert [b["conf"] for b in out["a"]] == [0.9, 0.5]
    assert out["b"] == []


# -------------------------------------------------------- fuse_* pass-through
def test_fuse_wbf_expand_px_opt_in_and_default_noop():
    srcs = {
        "s1": {"a": [_box(10, 10, 30, 30, 0.9)]},
        "s2": {"a": [_box(12, 12, 32, 32, 0.8)]},
    }
    base = bf.fuse_wbf(srcs, iou_thr=0.5, weights={"s1": 1.0, "s2": 1.0})
    same = bf.fuse_wbf(srcs, iou_thr=0.5, weights={"s1": 1.0, "s2": 1.0}, expand_px=0)
    assert same == base

    sizes = {"a": (50, 50)}
    grown = bf.fuse_wbf(
        srcs, iou_thr=0.5, weights={"s1": 1.0, "s2": 1.0}, expand_px=3, image_sizes=sizes
    )
    assert len(grown["a"]) == len(base["a"]) == 1
    assert grown["a"][0]["conf"] == pytest.approx(base["a"][0]["conf"])
    assert grown["a"][0]["xyxy"] == pytest.approx(
        [
            base["a"][0]["xyxy"][0] - 3,
            base["a"][0]["xyxy"][1] - 3,
            base["a"][0]["xyxy"][2] + 3,
            base["a"][0]["xyxy"][3] + 3,
        ]
    )
    # clipping at the border
    edge = bf.fuse_wbf(
        {"s1": {"a": [_box(2, 2, 48, 48, 0.9)]}},
        weights={"s1": 1.0},
        expand_px=5,
        image_sizes={"a": (50, 50)},
    )
    assert edge["a"][0]["xyxy"] == pytest.approx([0, 0, 50, 50])


def test_fuse_union_nms_and_fuse_dispatch_expand_px():
    srcs = {"s1": {"a": [_box(10, 10, 30, 30, 0.9)]}}
    base = bf.fuse_union_nms(srcs, weights={"s1": 1.0})
    grown = bf.fuse_union_nms(srcs, weights={"s1": 1.0}, expand_px=2, image_sizes={"a": (40, 40)})
    assert grown["a"][0]["xyxy"] == pytest.approx([8, 8, 32, 32])
    assert base["a"][0]["xyxy"] == pytest.approx([10, 10, 30, 30])

    via_fuse = bf.fuse(
        srcs, method="wbf", weights={"s1": 1.0}, expand_px=2, image_sizes={"a": (40, 40)}
    )
    assert via_fuse["a"][0]["xyxy"] == pytest.approx([8, 8, 32, 32])


# --------------------------------------------------------- fuse_sources config
def _single_source():
    return [
        {
            "name": "s1",
            "label": "s1",
            "family": "test",
            "kind": "local_endpoint",
            "weight": 1.0,
            "enabled": True,
            "excluded": False,
        }
    ]


def test_fuse_sources_reads_post_expand_px_default(tmp_path):
    cfg = _cfg(tmp_path, defaults={"post_expand_px": 3}, sources=_single_source())
    preds = {"s1": {"a": [_box(10, 10, 30, 30, 0.9)]}}
    sizes = {"a": (100, 100)}
    out = bf.fuse_sources(preds, config_path=cfg, image_sizes=sizes)
    assert out["a"][0]["xyxy"] == pytest.approx([7, 7, 33, 33])

    # explicit arg overrides the config value
    out0 = bf.fuse_sources(preds, config_path=cfg, expand_px=0, image_sizes=sizes)
    assert out0["a"][0]["xyxy"] == pytest.approx([10, 10, 30, 30])
    out1 = bf.fuse_sources(preds, config_path=cfg, expand_px=1, image_sizes=sizes)
    assert out1["a"][0]["xyxy"] == pytest.approx([9, 9, 31, 31])

    # config clipping: box near border is clipped to the image
    edge = {"s1": {"a": [_box(1, 1, 98, 98, 0.9)]}}
    oute = bf.fuse_sources(edge, config_path=cfg, image_sizes=sizes)
    assert oute["a"][0]["xyxy"] == pytest.approx([0, 0, 100, 100])


def test_fuse_sources_post_expand_px_absent_or_zero_is_noop(tmp_path):
    preds = {"s1": {"a": [_box(10, 10, 30, 30, 0.9)]}}
    for defaults in ({}, {"post_expand_px": 0}, {"post_expand_px": 0.0}):
        cfg = _cfg(tmp_path, defaults=defaults, sources=_single_source())
        out = bf.fuse_sources(preds, config_path=cfg, image_sizes={"a": (100, 100)})
        assert out["a"][0]["xyxy"] == pytest.approx([10, 10, 30, 30])


def test_fuse_sources_union_nms_honours_expand_px(tmp_path):
    cfg = _cfg(tmp_path, defaults={"method": "union_nms", "post_expand_px": 2}, sources=_single_source())
    out = bf.fuse_sources(
        {"s1": {"a": [_box(10, 10, 30, 30, 0.9)]}}, config_path=cfg, image_sizes={"a": (100, 100)}
    )
    assert out["a"][0]["xyxy"] == pytest.approx([8, 8, 32, 32])


# ---------------------------------------------------------------- live config
def test_checked_in_config_keeps_expansion_off():
    cfg = bf.load_config()
    assert float(cfg["defaults"].get("post_expand_px", 0.0)) == 0.0
    assert bf.DEFAULT_POST_EXPAND_PX == 0.0
    assert bf.DEFAULT_DEFAULTS["post_expand_px"] == 0.0
